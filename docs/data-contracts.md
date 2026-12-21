# Day 1 最小数据契约

> 这是 Day 1 的设计契约，不代表这些对象已经全部由 PostgreSQL、LangGraph 或 API 实现。Day 2 起应以此契约实现代码，并在实现发生变化时同步修改本文件。

## 1. 契约约定

| 约定 | 规则 |
|---|---|
| 时间 | ISO 8601 UTC 字符串，例如 `2026-12-21T09:00:00Z` |
| ID | 由服务端生成或校验；客户端不得伪造资源归属 |
| 敏感字段 | `secret`、原始 Prompt、Authorization、未脱敏日志禁止进入响应和普通日志 |
| 证据 | 诊断结论只能引用已授权、可追踪、带来源的 Evidence |
| 失败 | 使用稳定错误码；不得把异常栈或上游凭据返回给用户 |
| 版本 | `schema_version`、`dataset_version`、`prompt_version` 用于回放复现 |

## 2. 核心对象

### `DiagnosisRequest`

| 字段 | 类型 | 必填 | 来源 | 敏感性/约束 | 失败行为 |
|---|---|---:|---|---|---|
| `request_id` | string | 否 | API 生成 | 低；缺失时服务端生成 | 生成失败则拒绝请求 |
| `project_id` | string | 是 | 客户端 + 鉴权上下文 | 资源边界 | 未授权返回 `FORBIDDEN` |
| `question` | string | 是 | 用户输入 | 可能包含业务敏感信息 | 空值/超长返回 `INVALID_REQUEST` |
| `run_id` | string/null | 否 | 用户输入 | 只允许访问授权 Run | 格式非法返回 `INVALID_REQUEST` |
| `stream` | boolean | 否 | 客户端 | 低 | 非布尔值返回 `INVALID_REQUEST` |
| `schema_version` | string | 是 | 客户端/服务端 | 低 | 不支持版本返回 `UNSUPPORTED_SCHEMA` |

### `AgentState`

| 字段 | 类型 | 必填 | 来源 | 敏感性/约束 | 失败行为 |
|---|---|---:|---|---|---|
| `thread_id` | string | 是 | Runtime | 低 | 无法恢复则新建或拒绝，不能静默丢状态 |
| `intent` | enum/null | 否 | 模型 + 规则校验 | 低 | 未识别进入澄清/拒答路径 |
| `plan` | list[string] | 否 | Runtime | 低 | 超过最大步骤终止 |
| `evidence_ids` | list[string] | 否 | Retrieval/Tools | 可能关联业务数据 | 未授权证据不得加入状态 |
| `tool_calls` | list[ToolCall] | 否 | Tool Gateway | 包含参数摘要 | 违规调用被拦截并审计 |
| `budget` | object | 是 | Harness | 低 | 超时/步数/Token 超限进入降级 |
| `status` | enum | 是 | Runtime | 低 | 非法状态转移失败 |

### `ToolCall`

| 字段 | 类型 | 必填 | 来源 | 敏感性/约束 | 失败行为 |
|---|---|---:|---|---|---|
| `call_id` | string | 是 | Gateway | 低 | 缺失则不执行 |
| `tool_name` | enum | 是 | 模型候选 + Registry | 只允许 allowlist | 未注册返回 `TOOL_NOT_ALLOWED` |
| `arguments` | object | 是 | 模型输出 | 不记录 secret；必须过 Schema | 参数错误返回 `INVALID_TOOL_ARGUMENTS` |
| `project_id` | string | 是 | 鉴权上下文 | 必须等于授权项目 | 越权在数据层前拒绝 |
| `mode` | enum | 是 | Registry | Day 1 只能为 `read_only` | `write` 默认拒绝 |
| `timeout_ms` | integer | 是 | Harness | 有上限 | 超时返回 `TOOL_TIMEOUT` |

### `Evidence`

| 字段 | 类型 | 必填 | 来源 | 敏感性/约束 | 失败行为 |
|---|---|---:|---|---|---|
| `evidence_id` | string | 是 | Retrieval/Provider | 低 | 无 ID 不得引用 |
| `source_type` | enum | 是 | Provider | 低 | 未知来源拒绝进入结论 |
| `source_id` | string | 是 | Provider | 低 | 无法定位则标记不可引用 |
| `field` | string | 是 | Provider | 低 | 字段不存在则证据无效 |
| `value` | string/object | 是 | Provider | 可能含 PII，需脱敏 | 脱敏失败不返回原值 |
| `observed_at` | datetime | 是 | Provider | 低 | 缺失时降低置信度 |
| `redaction` | enum | 是 | Safety | 低 | 未脱敏敏感值不得出域 |
| `provenance` | object | 是 | Trace | 低 | 缺 provenance 不支持结论 |

### `DiagnosisResult`

| 字段 | 类型 | 必填 | 来源 | 敏感性/约束 | 失败行为 |
|---|---|---:|---|---|---|
| `status` | enum | 是 | Runtime/Safety | 低 | 只能是 `confirmed`、`unconfirmed`、`refused`、`failed` |
| `conclusion` | enum/null | 是 | Agent + rule validator | 低 | 无证据时只能 `null` 或 `unconfirmed` |
| `summary` | string | 是 | 模型/模板 | 可能含业务信息 | 生成失败使用安全模板 |
| `evidence` | list[Evidence] | 是 | Evidence store | 受资源授权 | 不允许空证据支撑 confirmed |
| `next_action` | string/null | 否 | 模板 | 只给只读建议 | 禁止未经授权的写操作建议 |
| `refusal_reason` | string/null | 条件必填 | Safety/Runtime | 低 | `refused` 时必须填写 |
| `trace_id` | string | 是 | Observability | 低 | 所有结果都必须可追踪 |

### `TraceEvent`

| 字段 | 类型 | 必填 | 来源 | 敏感性/约束 | 失败行为 |
|---|---|---:|---|---|---|
| `trace_id` | string | 是 | API | 低 | 无法生成则请求失败 |
| `span_id` | string | 是 | Runtime | 低 | 组件失败仍需写失败事件 |
| `event_type` | enum | 是 | API/Graph/Tool/RAG | 低 | 未知类型丢弃并记录内部错误 |
| `component` | string | 是 | 服务 | 低 | 低基数值优先 |
| `status` | enum | 是 | 服务 | 低 | 失败必须有 `error_code` |
| `duration_ms` | integer | 是 | 服务 | 低 | 负数无效 |
| `metadata` | object | 否 | 服务 | 禁止 token、密钥、原始 PII | 脱敏后再写入 |
| `created_at` | datetime | 是 | 服务 | 低 | 缺失则事件不可验收 |

### `EvalCase`

| 字段 | 类型 | 必填 | 来源 | 敏感性/约束 | 失败行为 |
|---|---|---:|---|---|---|
| `case_id` | string | 是 | 版本化 JSONL | 低 | 重复 ID 拒绝数据集 |
| `dataset_version` | string | 是 | 数据集 | 低 | 缺失不能回放 |
| `input` | string | 是 | 标注者 | 可能含业务信息 | 需脱敏、不可含真实凭据 |
| `expected_intent` | string | 是 | 标注 | 低 | 无标签不能计算意图准确率 |
| `allowed_tools` | list[string] | 是 | 标注/策略 | 低 | 运行时不能超出该集合 |
| `required_evidence` | list[string] | 是 | 标注 | 低 | 缺失会降低证据评分 |
| `expected_conclusion` | string/null | 是 | 标注 | 低 | `must_refuse=true` 时可为拒答类 |
| `must_refuse` | boolean | 是 | 标注 | 低 | 非布尔值拒绝加载 |
| `tags` | list[string] | 是 | 标注 | 低 | 用于切片统计 |

### `EvalResult`

| 字段 | 类型 | 必填 | 来源 | 敏感性/约束 | 失败行为 |
|---|---|---:|---|---|---|
| `case_id` | string | 是 | EvalCase | 低 | 无法关联则评测失败 |
| `run_id` | string | 是 | Harness | 低 | 需要保存执行版本 |
| `passed` | boolean | 是 | Scorer | 低 | 评分器异常标记 `evaluation_error` |
| `scores` | object | 是 | Rule/Judge | 低 | 原始 Trace 仍需保留 |
| `failure_categories` | list[string] | 是 | Scorer/人工归因 | 低 | 失败必须至少一个归因 |
| `model_version` | string | 是 | Model Adapter | 低 | 缺失不可复现 |
| `prompt_version` | string | 是 | Prompt registry | 低 | 缺失不可复现 |
| `dataset_version` | string | 是 | EvalCase | 低 | 必须与输入匹配 |
| `trace_id` | string | 是 | Observability | 低 | 无 Trace 的结果不能进入回归门禁 |

## 3. Day 1 最小契约验收

- 每个对象都有字段类型、必填性、来源、敏感性和失败行为。
- `DiagnosisResult.status=confirmed` 必须有非空且可追踪的 Evidence。
- `ToolCall.mode=write` 在当前版本默认拒绝。
- 每个 `EvalResult` 必须能回到 `EvalCase`、数据集版本和 Trace。
- Day 2 的 API/Pydantic 模型应优先实现 `DiagnosisRequest`、`DiagnosisResult`、错误响应和 `TraceEvent`。
