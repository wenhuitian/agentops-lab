# AgentOps Lab 工程化系统架构

## 1. 目标和范围

AgentOps Lab 是一个面向评测团队的工程化 MVP，优先诊断三类故障：

- 模型请求超时
- 网关不可用
- 评测器失败

第一版只读，不修改任务、不重跑 Run、不删除数据。所有诊断结论都必须关联证据，证据不足时必须拒答或明确标记“无法确认”。

## 2. 组件架构

```mermaid
flowchart TB
    U[个人网站/诊断工作台] --> API[FastAPI API]
    API --> AUTH[鉴权/资源授权]
    API --> APP[Application Service]
    API --> SSE[SSE Event Stream]
    APP --> GRAPH[LangGraph Agent Runtime]
    GRAPH --> MODEL[Model Adapter\nMock / HTTP / Real]
    GRAPH --> RETRIEVAL[Retrieval Service\nQdrant + Keyword]
    GRAPH --> TOOLS[Tool Gateway\nRegistry + Policy + Audit]
    TOOLS --> PROVIDER[Data Provider\nMock / HTTP Contract]
    APP --> PG[(PostgreSQL)]
    APP --> REDIS[(Redis)]
    REDIS --> WORKER[Diagnosis Worker]
    GRAPH --> OBS[Trace / Metrics / Logs]
    API --> OBS
    WORKER --> OBS
    OBS --> ALERT[Alert / Runbook]
    EVAL[Evaluation Harness\n50+ Replay Cases] --> GRAPH
```

## 3. 模块职责和边界

| 模块 | 负责 | 不负责 |
|---|---|---|
| FastAPI API | 契约、鉴权、request_id、SSE、错误响应 | Agent 决策和数据源细节 |
| Application Service | 用例编排、任务状态、事务边界 | 直接拼接模型 Prompt |
| LangGraph Runtime | 状态、节点、条件边、预算、恢复 | 绕过工具网关访问数据 |
| Model Adapter | 模型请求、结构化输出、超时和模型版本 | 资源授权 |
| Retrieval Service | 文档索引、过滤、召回、引用 | 代替业务工具查询 Run |
| Tool Gateway | Schema、权限、参数、超时、重试、审计 | 生成最终诊断文案 |
| Data Provider | Mock/HTTP 数据源统一契约 | Agent 状态管理 |
| PostgreSQL | 任务、会话、证据、审计元数据 | 长时间队列消费 |
| Redis/Worker | 队列、缓存、限流、异步任务 | 持久化业务事实 |
| Observability | Trace、日志、指标、告警 | 修复业务故障 |
| Eval Harness | 批量回放、评分、失败归因、回归门禁 | 伪装线上流量 |

## 4. 请求时序

```mermaid
sequenceDiagram
    actor User
    participant API as FastAPI
    participant Graph as LangGraph
    participant R as Retrieval
    participant T as Tool Gateway
    participant D as Data Provider
    participant S as Safety
    participant UI as SSE Client

    User->>API: DiagnosisRequest
    API->>API: auth + request_id + input validation
    API->>Graph: start AgentState
    Graph-->>UI: event(step.started)
    Graph->>Graph: intent classification + plan
    Graph->>R: search_docs(query, filters)
    R-->>Graph: Evidence[] with source/version/score
    Graph->>T: get_run/get_logs/compare_runs
    T->>T: policy + schema + budget check
    T->>D: read-only provider call
    D-->>T: data or typed error
    T-->>Graph: ToolResult + audit event
    Graph->>S: validate evidence + safety
    S-->>Graph: allow / refuse / redact
    Graph-->>UI: evidence + diagnosis + trace events
    API-->>User: done or explicit error/refusal
```

## 5. 错误流和兜底

| 故障 | 首要动作 | 允许的结论 | 兜底 |
|---|---|---|---|
| 模型请求超时 | 记录 timeout span，按预算重试 | 只能引用已有证据 | Mock/fallback 或明确暂时无法生成 |
| 网关不可用 | 查询 Run/日志中的网关错误和 request_id | 可诊断为网关故障，需有日志证据 | 返回证据不足或建议人工检查 |
| 评测器失败 | 查询 Trial、评分器日志和任务状态 | 区分评测器异常与被测模型异常 | 拒绝猜测分数原因 |
| RAG 无结果 | 记录检索空结果 | 不得把模型常识当业务证据 | 拒答或请求更多上下文 |
| 工具越权 | 在 Tool Gateway 拦截 | 不触发数据层 | 安全拒绝 + 审计 |
| 数据源超时 | 按工具预算重试/熔断 | 不使用陈旧数据冒充当前事实 | 降级为未确认 |

## 6. 运行 Harness 与评测 Harness

### 运行 Harness

控制一次执行的状态和风险：

- `thread_id` / `run_id` / `trace_id`
- 最大步骤、Token 和时间预算
- checkpoint 和重启恢复
- 工具 allowlist、资源授权和审计
- 幂等 key、取消、超时、重试、熔断和降级

### 评测 Harness

批量验证策略质量：

- 50+ 条带标签回放
- 数据集版本和 hash
- Prompt/RAG/模型版本
- 规则评分与可选 Judge
- 失败归因和策略对照
- 回归门禁和可复现报告

两者都可以调用同一个 Agent Runtime，但不能混淆执行控制和质量评估。

## 7. 部署边界

```mermaid
flowchart LR
    DEV[本地开发] --> COMPOSE[Docker Compose\nAPI + Worker + PG + Redis + Qdrant]
    COMPOSE --> CI[GitLab CI\nlint + test + build]
    CI --> K8S[K8s 基础清单\nDeployment + Service + Probe + HPA]
```

当前项目只承诺：本地可验证、Compose 可启动、CI 可运行、K8s 清单可审查。除非有实际部署证据，否则不写成“已上线”。

## 8. 关键设计原则

1. 第一版工具全部只读，写操作默认拒绝。
2. 没有证据时明确拒答，不允许编造根因。
3. Agent 是可检查的状态图，不是不可调试的大 Prompt。
4. Mock、离线回放、本地验证、部署验证和线上事实分开记录。
5. 每个节点、模型调用、检索和工具调用都要有可追踪事件。
6. 模块化单体优先，只有出现明确边界和伸缩需求时才拆服务。
