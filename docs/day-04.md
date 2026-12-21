# Day 4：模型适配、Prompt、结构化输出和 SSE

## 今日目标

把 Day 3 的项目授权切片连接到一个可替换的模型契约：上层业务只依赖 `ModelProvider`，Prompt 通过版本化 Registry 管理，模型输出必须通过 `diagnosis.v1` Pydantic 校验，前端通过 SSE 接收可审计的诊断事件。

今天的实现是**本地 MockProvider 驱动的工程化契约**。没有真实模型 API Key 时可以完整开发和回归；不能把 Mock 结果描述成真实模型效果。

## 理论知识

### 1. ModelProvider 抽象

Provider 负责协议、模型名、HTTP 超时、原始响应和 Token 元数据；诊断服务负责 Prompt、解析、授权和业务边界。这样可以在不改业务代码的情况下切换 Mock 或 OpenAI-compatible HTTP Provider。

### 2. Prompt Registry

Prompt 是需要版本控制的运行时配置，不应散落在路由和业务代码中。每次模型调用记录 `prompt_name`/`prompt_version`，才能做回放、对照实验和回滚。

### 3. 结构化输出

自由文本不能直接进入后续 Agent 状态。先解析 JSON，再通过 Pydantic 校验枚举、置信度、证据和拒答字段；失败时返回 `MODEL_OUTPUT_INVALID`，不把未验证文本当作结论。

### 4. SSE

首版诊断是服务端向浏览器单向推送，因此使用 `text/event-stream`。事件契约是：

```text
start -> model.output -> result -> done
```

失败时：

```text
start -> error -> done(status=failed)
```

## 技术选型

| 能力 | 选择 | Day 4 边界 |
|---|---|---|
| 模型适配 | `ModelProvider` Protocol | MockProvider 已验证；HTTP Provider 只有契约代码，未做线上调用 |
| Prompt | `PromptRegistry` + `run_diagnosis@v1` | 支持显式版本查找，后续再接数据库/配置中心 |
| 输出 | Pydantic `DiagnosisResult` | `diagnosis.v1`，拒答必须有 `refusal_reason` |
| 流式 | FastAPI `StreamingResponse` + SSE | 只做服务端推送，不实现 WebSocket |
| 运行数据 | Day 3 SQLite Run 和项目授权 | 证据仍是本地演示摘要，不是完整日志检索 |

## 已实现接口

```text
POST /api/v1/projects/{project_id}/diagnosis/stream
```

请求：

```json
{
  "run_id": 1,
  "question": "为什么模型请求超时？",
  "prompt_version": "v1"
}
```

SSE 结果事件中的 `result`：

```json
{
  "schema_version": "diagnosis.v1",
  "status": "diagnosed",
  "summary": "...",
  "root_cause": "模型请求超时",
  "confidence": 0.86,
  "evidence": [],
  "next_actions": [],
  "refusal_reason": null
}
```

## 动手实践

新增核心文件：

- `backend/app/llm/provider.py`：Provider 契约、MockProvider、OpenAI-compatible HTTP 适配器；
- `backend/app/llm/prompts.py`：版本化 Prompt Registry；
- `backend/app/llm/schemas.py`：结构化诊断对象和解析器；
- `backend/app/services/diagnosis.py`：授权、Prompt 渲染、Provider 调用和结构化校验；
- `backend/app/schemas/diagnosis.py`：HTTP 请求模型；
- `backend/tests/test_day4_model_sse.py`：SSE、拒答、越权和非法输出测试。

本地调用：

```bash
curl -N -X POST \
  -H 'Authorization: Bearer local-demo-key' \
  -H 'Content-Type: application/json' \
  -d '{"run_id":1,"question":"为什么模型请求超时？"}' \
  http://127.0.0.1:8000/api/v1/projects/1/diagnosis/stream
```

## 验收标准

- Provider 通过统一契约调用，业务代码不直接依赖某家模型 SDK；
- Prompt 通过 `run_diagnosis@v1` 查找并记录版本；
- MockProvider 可以稳定生成 timeout、gateway、evaluator 和 refusal 四类结果；
- 诊断结果必须通过 Pydantic 结构化校验；
- 非法 JSON 或缺少必需字段不能成为诊断结论；
- SSE 返回 `start/model.output/result/done` 事件序列；
- 未认证、非成员和不存在 Run 不能触发模型调用；
- `pytest`、Ruff 和 Day 1 回归验收通过；
- 文档明确 Mock、本地、HTTP Provider 和线上模型边界。

## 面试准备：问题与答案

### Q1：为什么需要 ModelProvider 抽象？

A：把厂商协议、认证、超时、Token 元数据和原始响应隔离出来。业务层只关心统一的 `ModelRequest/ModelResponse`，便于 Mock 回归、HTTP 适配、故障替换和成本统计。

### Q2：结构化输出失败怎么办？

A：记录请求 ID、Provider、Prompt 版本和原始响应摘要，先做有限的格式修复或重试；超过预算必须安全失败，不能把自由文本直接当可信诊断。当前 Day 4 先做严格拒绝，修复/重试属于后续运行 Harness。

### Q3：SSE 和 WebSocket 怎么选？

A：诊断首版是服务端向浏览器单向推送，SSE 通过 HTTP、易调试、适合事件流；只有需要客户端与服务端双向持续交互时才选择 WebSocket。

### Q4：真实模型没有 API Key 怎么开发？

A：MockProvider 先验证接口、状态和输出契约；保留 OpenAI-compatible HTTP Provider，之后用脱敏配置做独立 Smoke Test。必须把 Mock 结果、离线结果和真实模型结果分开记录。

## Day 4 实际记录

- 日期：2026-12-21
- 完成：ModelProvider Protocol、MockProvider、OpenAI-compatible HTTP 适配器、Prompt Registry、`diagnosis.v1` 结构化输出、拒答校验、项目授权后的 SSE 诊断接口
- 验收输出：Ruff `All checks passed!`；pytest `14 passed, 1 warning`
- 覆盖测试：超时诊断、范围外问题拒答、项目不存在、非法模型 JSON/字段拒绝、Day 1 回归
- 本地 HTTP 事实：迁移后的临时 SQLite + Uvicorn 已验证 `/health` 200、`/ready` 200、未认证诊断 401；授权 SSE 返回 `start -> model.output -> result -> done`，`provider=mock`、`model=mock-diagnosis-v1`
- 当前边界：MockProvider 已运行；OpenAI-compatible Provider 只有适配代码，未连接真实模型；没有真实模型质量、Token 成本、线上延迟或生产 SSE 稳定性结论
- 设计取舍：Day 4 不引入 LangGraph 和工具调用，先把“模型协议—Prompt—结构化结果—流式传输”做成可测试垂直切片，Day 5 再接状态图和恢复
- 下一步：进入 Day 5，使用 LangGraph（或等价状态图）实现有状态诊断流程、checkpoint、执行预算和恢复边界
