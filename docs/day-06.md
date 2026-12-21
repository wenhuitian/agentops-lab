# Day 6：Function Calling、工具网关和 Mock/HTTP Provider

日期：2026-12-21

## 今日目标

把 Day 5 的状态图接到受控的只读工具边界：模型/Agent 只能提出结构化工具意图，Tool Gateway 负责 allowlist、参数校验、主体与 project/Run 资源授权、超时、错误分类、审计和证据包装。

本日完成的最小工具为：

- `get_run`：读取 Run 元数据；
- `get_trial`：读取 Trial 状态；
- `get_logs`：读取 Run 日志摘要；
- `compare_runs`：比较两个 Run 的差异。

第一版明确不支持重跑、修改配置、删除数据和任何生产写操作。

## 理论知识

### 1. Function Calling 不是执行权限

Function Calling 只表示模型输出了一个结构化的工具调用意图；它不是权限系统、不是 SQL 防火墙，也不是幂等系统。服务端仍必须校验工具名、Schema、调用主体、project/Run 资源范围、只读等级、预算和结果安全性。

### 2. 为什么需要 Tool Gateway

如果 Agent 直接持有数据库或上游服务客户端，模型输出就可能绕过授权、构造任意查询或泄露敏感字段。Gateway 是唯一执行边界，Provider 只负责适配数据源，不能自行决定租户权限。

### 3. Provider 契约和数据事实边界

`RunDataProvider` 抽象了 `get_run/get_trial/get_logs/compare_runs`。`MockRunDataProvider` 用于稳定的本地契约和回归测试；`HttpRunDataProvider` 只验证 HTTP JSON 契约。本日没有接入真实 Benchflow 或线上流量，Mock 结果不能写成真实故障证据。

### 4. 错误分类决定兜底策略

本日稳定错误码：

```text
TOOL_NOT_FOUND
TOOL_NOT_ALLOWED
TOOL_INVALID_ARGUMENTS
TOOL_FORBIDDEN
TOOL_TIMEOUT
TOOL_PROVIDER_UNAVAILABLE
TOOL_PROVIDER_INVALID_RESPONSE
TOOL_EXECUTION_FAILED
```

参数错误、未授权和不存在工具不应重试；超时/Provider 暂时不可用后续可接重试、熔断或降级；非法响应必须阻止结果进入诊断上下文。

## 技术选型

| 能力 | 实现 | 取舍 |
|---|---|---|
| Schema | Pydantic `extra=forbid` | 拒绝未知字段，禁止模型拼任意参数 |
| Registry | `ToolDefinition` + `ToolRegistry` | 工具元数据、输入模型、只读等级和 handler 集中管理 |
| 执行边界 | `ToolGateway` | 统一 allowlist、授权、超时、错误和审计 |
| 数据源 | `RunDataProvider` Protocol | Mock/HTTP 可替换，Agent 不绑定实现 |
| Trace | `ToolCallTrace` + Agent `trace` | 记录 trace_id、工具、状态、耗时、Provider 和错误码 |
| Agent 集成 | LangGraph `select_tools -> tool_call` | 只执行固定的有界工具计划，不做无限自主循环 |

## 设计思路

```text
API Bearer 认证
  -> Project/Run 授权
  -> LangGraph plan/select_tools
  -> ToolGateway allowlist
  -> Pydantic 参数校验
  -> project/Run 资源范围校验
  -> Provider（Mock 或 HTTP 契约）
  -> ToolResult(data + evidence + provider + trace_id)
  -> diagnose / validate / SSE
```

工具返回的 `evidence` 至少包含 `source`、`scope` 和可追踪的摘要。模型只能消费 Gateway 生成的结果；不能直接访问 Provider、数据库、任意 URL 或文件路径。

## 动手实践

新增代码：

- `backend/app/tools/schemas.py`：工具输入、Evidence、ToolResult、ToolCallTrace；
- `backend/app/tools/registry.py`：工具注册和只读工具定义；
- `backend/app/tools/gateway.py`：唯一执行边界、超时和错误映射；
- `backend/app/tools/provider.py`：Provider Protocol 和故障类型；
- `backend/app/tools/mock_provider.py`：本地确定性数据；
- `backend/app/tools/http_provider.py`：HTTP JSON 契约适配器；
- `backend/app/tools/audit.py`：审计参数脱敏；
- `backend/app/agent/graph.py`：工具选择、调用、有界队列和 Trace；
- `POST /api/v1/projects/{project_id}/runs/{run_id}/tools/execute`：受认证的工具契约接口。

执行命令：

```bash
/tmp/agentops-day2-venv/bin/ruff check --no-cache backend/app backend/tests
/tmp/agentops-day2-venv/bin/pytest -q -p no:cacheprovider
python3 scripts/verify_day1.py
git diff --check
```

## 验收标准

- [x] 四个只读工具都能返回结构化数据和 Evidence；
- [x] 不存在工具、allowlist 外工具、非法参数、跨项目/Run 调用均被 Gateway 拦截；
- [x] Provider unavailable、非法响应、超时和执行异常有稳定错误码；
- [x] Agent 通过 Gateway 调用工具，工具结果进入状态和 Trace；
- [x] 工具参数和审计记录不泄露 Secret/Token 等敏感字段；
- [x] Day 4 SSE 默认事件和 Day 5 checkpoint/预算回归保持通过；
- [x] HTTP Provider 的 JSON envelope 契约有本地测试；
- [x] Ruff、Pytest、Day 1 acceptance、`git diff --check` 通过。

## 实际验收记录

```text
Ruff: All checks passed!
Pytest: 34 passed, 1 warning
```

新增测试覆盖：

1. 四个只读工具的正常调用和 Evidence；
2. 工具不存在、非法参数、allowlist 和资源越权；
3. Provider unavailable 与超时；
4. HTTP Provider JSON 契约；
5. LangGraph 工具节点和工具 Trace；
6. 工具 API 的认证、Run 授权和错误响应；
7. Day 1～Day 5 回归。

## 今天需要回答的问题与面试答案

### Q1：Function Calling 和普通 API 调用有什么区别？

**答：** Function Calling 是模型输出结构化的工具调用意图，但不是权限系统或执行系统。服务端必须校验工具名称、参数、主体、资源范围和风险等级，再由 Tool Gateway 执行。

### Q2：为什么不能让模型直接访问数据库？

**答：** 模型输出不可信，直接访问数据库会造成越权、注入、数据泄露和不可审计。模型只能请求受控工具，Gateway 负责参数校验、资源授权、超时、审计和结果脱敏。

### Q3：工具权限应该放在哪里？

**答：** API 入口做用户和项目授权；Tool Gateway 做工具 allowlist、参数和资源授权；Provider 只负责数据访问。权限不能只依赖 Prompt，也不能只依赖前端。

### Q4：工具调用失败如何分类？

**答：** 至少区分参数错误、未授权、工具不存在、Provider 不可用、超时、非法响应和业务执行失败。不同类别决定是否重试、是否降级以及如何反馈用户。

### Q5：工具调用如何保证幂等？

**答：** Day 6 只读工具天然副作用较小；后续写工具必须有幂等键、请求记录、状态机或事务。不能因为模型重复发起调用就重复产生外部副作用。

### Q6：Mock Provider 有什么价值？

**答：** Mock Provider 用于验证接口契约、权限、错误处理、状态转移和回归测试，但不代表真实数据质量或真实线上延迟。必须把 Mock、离线、部署和线上结果分开记录。

## 边界与下一步

- 已验证：本地 Mock Provider、HTTP JSON 契约、Tool Gateway、LangGraph 工具节点、TestClient API、权限拦截、超时分类和 33 条本地测试；
- 未验证：真实 Benchflow 数据源、真实模型工具选择、生产级共享工具执行器、跨进程 checkpoint、真实线上流量和生产 SLO；
- Day 7：实现 RAG 基础、版本化知识文档、检索 Evidence、引用和证据不足拒答。
