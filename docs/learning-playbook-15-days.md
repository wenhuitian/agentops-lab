# AgentOps Lab：15 天学习、实践与面试问答手册

> 这份文档是 15 天训练的“学习记录主文档”。每天的提醒都应从这里读取对应 Day，并在当天结束后补写“实际记录”。
>
> 文档中的答案分为两类：
>
> - **标准答案**：学习和面试时应能够独立讲清楚的答案。
> - **实际证据**：必须用代码、测试、Trace、评测报告或部署记录证明，不能用“我看过”代替。

## 0. 全局问题：这个项目到底评测什么？

### Q1：评测对象是模型，还是 Agent？

**标准答案：两者都可以评测，但本项目的主评测对象是“完整 Agent 应用链路”。**

模型只是其中一个变量。我们要同时观察：

1. 意图识别是否正确；
2. LangGraph 是否走了正确状态路径；
3. 是否选择了正确工具；
4. 工具参数和权限是否正确；
5. RAG 是否召回了相关证据；
6. 最终诊断是否有证据支持；
7. 证据不足时是否正确拒答；
8. 模型、工具、RAG 不可用时是否安全降级；
9. 延迟、Token、错误和 Trace 是否可观测。

因此，本项目不是单纯比较“哪个模型回答更好”，而是比较**模型 + Prompt + RAG + 工具 + 状态图 + 安全策略 + 运行环境**的组合质量。

### Q2：模型会真正运行吗？

**标准答案：最终项目应支持真实模型运行，但学习过程必须同时保留 MockProvider。**

- Day 1–3：不依赖真实模型，先做契约、状态、数据和测试。
- Day 4：实现 `ModelProvider`，至少有 `MockProvider` 和 `HttpProvider`。
- Day 4/5：用 MockProvider 验证结构化输出、SSE 和状态图。
- Day 9/10：如果有可用 API Key，跑真实模型的最小 Smoke Test 和离线对照实验。
- 没有 API Key 时：用 Mock/录制响应完成工程验证，但必须标记“未进行真实模型验证”。

最终验收要求是：代码支持真实模型适配，至少完成一次真实模型调用证据；真实模型的具体名称、成本和结果以实际记录为准，不预先编造。

### Q3：Harbor 是必需的吗？

**标准答案：不是必需依赖，但可以作为高级评测扩展。**

Harbor 是用于评估和优化 Agent/模型的通用框架，支持运行任意 Agent、构建 benchmark/task，并通过环境提供方进行并行实验。官方示例使用 `harbor run` 指定数据集、Agent 和模型运行评测。citeturn913657search0turn913657search2

本项目的首要评测不依赖 Harbor，原因是：

- 我们评测的是评测运行异常诊断业务，不是 Terminal-Bench 类通用终端任务；
- 用例需要直接表达 Run、Trial、Log、Evidence、工具权限和拒答条件；
- 我们需要更细粒度地统计工具选择、参数、证据支持率、Trace 和失败归因；
- 先写一个项目内可读、可复现的 JSONL + Python Harness，面试时更容易解释。

Harbor 的可选使用方式：

- Day 10 以后，把部分端到端诊断场景封装为 Harbor task；
- 为每个 task 提供 instruction、Docker 环境、测试/Verifier 和 reward；
- 用 Harbor 执行 Agent/模型对照，作为外部 Harness 的补充；
- 不用 Harbor 取代项目自己的业务评测 Harness。

Harbor 官方任务结构包含任务配置、Agent instruction、环境 Dockerfile、测试脚本和可选参考解；这适合后续将本项目的故障诊断场景做成隔离环境评测。citeturn913657search4turn913657search6

### Q4：本项目的评测分层是什么？

**标准答案：分成五层。**

| 层级 | 评测对象 | 典型方法 |
|---|---|---|
| L1 | Python/Schema | 单元测试、Pydantic、策略函数 |
| L2 | API/工具契约 | httpx、Mock HTTP、权限和错误测试 |
| L3 | Agent Runtime | 状态图、恢复、预算、取消、故障注入 |
| L4 | 业务离线评测 | 50+ JSONL 回放、规则评分、失败归因 |
| L5 | 外部/扩展 Benchmark | 可选 Harbor task、模型/Agent 对照 |

## 1. 每日记录格式

每天结束后补写：

```markdown
### 实际记录
- 日期：
- 实际用时：
- 今日完成文件/代码：
- 验收命令和真实输出：
- 实际掌握的概念：
- 一个设计取舍：
- 一个失败或阻塞：
- Mock/离线/本地/部署/线上边界：
- 明天开始前需要补齐：
```

---

## Day 1：FDE 需求、边界、架构和验收

### 今天要回答的问题

1. 这个 Agent 为谁解决什么问题？
2. 为什么只做模型超时、网关不可用、评测器失败三类故障？
3. 什么叫诊断成功？什么情况下必须拒答？
4. 为什么第一版只读？
5. 运行 Harness 和评测 Harness 有什么区别？

### 标准答案

1. **客户和问题**：模拟评测团队。工程师排查 Run、Trial、日志和评测结果需要人工串联多个系统；Agent 帮助完成只读检索、证据整理和诊断解释。
2. **缩小场景**：三类故障覆盖模型、基础设施和评测系统三个边界，且都有可构造的 Mock/回放数据。缩小范围是为了深做证据链、安全和运维，而不是堆更多意图。
3. **成功标准**：意图正确、工具合法、参数正确、关键结论有证据、证据不足时拒答、失败可定位、系统有降级。
4. **只读原则**：自动改配置、重跑和删除都有副作用和授权风险。第一版先证明诊断正确性和安全边界。
5. **Harness 区别**：运行 Harness 控制一次执行的状态、预算、权限、恢复、取消和降级；评测 Harness 批量回放并比较策略质量。

### 理论学习

- FDE 工作闭环：需求 → 接入 → 原型 → 验证 → 交付 → 复盘。
- 需求必须转换成可测试的用户故事和验收条件。
- Agent 项目不能只看回答文本，必须看证据、工具、状态和运行指标。
- 模块化单体 + Worker 是 15 天项目的合理起点。

### 面试准备：问题与答案

**Q：为什么不一开始拆微服务？**

A：当前目标是端到端交付和快速验证。模块化单体能保留模块边界，同时减少网络、部署和调试成本。只有当队列、检索或工具服务出现独立伸缩、权限或发布需求时再拆分。

**Q：没有真实流量怎么证明项目有效？**

A：不能把离线结果写成线上效果。可以用标注回放、故障注入、契约测试和可复现报告证明工程质量；真实效果需要后续真实流量或客户验收验证。

### Day 1 实际验收口径

当前设计交付物已经具备：项目计划、架构、数据契约、评测计划、风险登记、13 条初始回放用例、Mock Run/Trial/Log/Docs 数据和可执行验收脚本。当前后端仍只有 `/health` 和 `/api/v1/meta`，因此**设计阶段基本完成，但 Agent 功能实现尚未完成**。

验收入口：[`docs/day-01-acceptance.md`](day-01-acceptance.md)。一键命令：

```bash
python3 scripts/verify_day1.py
```

Day 1 的实际完成记录：

### 实际记录

- 日期：2026-12-21
- 实际用时：以本次真实投入时间为准，未虚构工时
- 今日完成文件/代码：`docs/data-contracts.md`、`docs/day-01-acceptance.md`、`scripts/verify_day1.py`；补充 `data/evaluation_cases.jsonl` 的证据字段和场景标签
- 验收命令和真实输出：`python3 scripts/verify_day1.py`、`git diff --check`；执行结果需以终端实际输出为准
- 实际掌握的概念：需求边界、证据优先、只读工具、运行 Harness 与评测 Harness 的分工、离线回放边界、数据契约
- 一个设计取舍：先做模块化单体 + 独立 Worker，不为 15 天训练提前拆微服务
- 一个未解决风险：Agent Runtime、真实模型、工具网关、RAG、50+ 回放执行器和可观测性仍待后续实现
- Mock/离线/本地/部署/线上边界：当前只有设计、Mock 数据和本地静态/脚本验收；没有真实模型调用、线上流量或生产 SLO 证据
- 明天开始前必须补齐：开始 Day 2 FastAPI 分层、配置、统一错误、request_id、readiness、测试和 CI

---

## Day 2：FastAPI、配置、错误和 CI

### 今天要回答的问题

1. 为什么要做 API/Service/Repository 分层？
2. liveness 和 readiness 有什么区别？
3. 统一错误响应至少需要哪些字段？

### 标准答案

1. 分层让路由负责协议，Service 负责用例，Repository 负责数据访问；便于替换数据源、测试和定位故障。
2. liveness 表示进程是否还活着；readiness 表示服务是否具备接收流量的条件，通常会检查关键依赖。
3. 至少包含稳定错误码、用户可读消息、request_id、可选 details 和时间/版本信息；不能把堆栈直接返回给用户。

### 理论学习

- FastAPI 路由、依赖注入、Pydantic Settings。
- 配置优先级和密钥管理。
- 单元测试、契约测试、集成测试边界。
- CI 的最小闭环：lint → test → build。

### 面试准备：问题与答案

**Q：如何测试 FastAPI 依赖？**

A：把依赖定义为可替换函数，在测试中使用 dependency override 注入 Fake/Mock；业务逻辑测试不依赖真实外部服务。

**Q：为什么不能把业务逻辑全部写在路由函数里？**

A：会导致协议、业务、数据访问和错误处理耦合，后续 SSE、Worker、CLI 或回放测试无法复用。

### Day 2 实际记录

- 日期：2026-12-21
- 实际用时：本轮未单独计时；完成实现、测试、Smoke Test、文档和验收准备，不虚构工时
- 今日完成文件/代码：FastAPI 分层、Pydantic Settings、`/health`、`/ready`、`/api/v1/meta`、`X-Request-ID`、统一错误处理、结构化日志、pytest 契约测试、Ruff 和 GitLab CI lint/test 配置
- 验收命令和真实输出：Ruff `All checks passed!`；pytest `5 passed, 1 warning in 0.17s`；Day 1 验收 `Day 1 acceptance result: PASS`；`git diff --check` 通过；本地 Uvicorn Smoke Test 验证 3 个成功端点和统一 404
- 实际掌握的概念：分层边界、liveness/readiness、配置与密钥注入、request_id、错误脱敏、契约测试和最小 CI 门禁
- 一个设计取舍：模型 Provider 在 `/ready` 中标记 `skipped`，因为 Day 2 尚未接入真实模型；可观测地承认未实现，比返回伪造 `ok` 更可靠
- 一个失败或阻塞：系统 Python 是 3.9.6，不满足项目 `>=3.12`；使用临时 Python 3.12.15 环境完成验证。测试出现 Starlette/httpx 弃用警告，暂不影响验收
- Mock/离线/本地/部署/线上边界：只有 Mock 数据、本地 API 和本地 HTTP 验证；没有真实模型、LangGraph、数据库、Redis、Qdrant、生产部署、真实流量或生产 SLO 证据
- 明天开始前需要补齐：Python 3.12 复现环境，以及 PostgreSQL 数据模型、迁移、认证、授权和越权测试的设计

---

## Day 3：数据持久化、鉴权和资源授权

### 今天要回答的问题

1. 认证和授权有什么区别？
2. 为什么授权必须在 API 和工具层都做？
3. 为什么数据库迁移必须版本化？

### 标准答案

1. 认证回答“你是谁”，授权回答“你能访问什么资源”；Bearer API Key 只解决身份，ProjectMember 才决定项目访问权限。
2. API 层阻止普通请求越权，工具层阻止模型通过 Function Calling 绕过 API 直接访问不该访问的数据，两层是纵深防御。
3. Migration 记录 Schema 演进，使开发、CI 和部署可以重复建立结构，并能审查顺序、升级和回滚；不能用手工建表替代。

### 理论学习

- SQLAlchemy 2.x ORM、事务、连接池和 Repository。
- Alembic migration 的 revision、upgrade、downgrade。
- API Key 认证、RBAC、资源级授权、最小权限和租户隔离。
- SQLite 本地适配与 PostgreSQL 生产契约的边界。

### 面试准备：问题与答案

**Q：认证和授权的区别是什么？**

A：认证确认主体身份，授权确认主体对资源的操作范围。项目中先解析 Bearer API Key 得到 subject，再通过 ProjectMember 查询判断项目访问权限。

**Q：为什么前端隐藏按钮不能解决授权？**

A：前端属于不可信边界，攻击者可以直接构造 HTTP 请求。后端必须在 API 层强制检查，工具网关还要再次检查，不能信任模型或前端传入的 owner_id。

**Q：为什么不能应用启动时直接 `create_all()`？**

A：它只能创建当前模型，没有迁移历史、变更审计和可控回滚；生产部署应显式执行 Alembic migration。

### Day 3 实际记录

- 日期：2026-12-21
- 实际用时：本轮未单独计时；完成 SQLAlchemy 模型、Alembic migration、认证授权 API、测试、HTTP Smoke Test 和文档，不虚构工时
- 今日完成文件/代码：SQLAlchemy `User/Project/ProjectMember/Run`，Alembic `0001_initial`，Bearer API Key 认证，项目和 Run 只读 API，资源级授权，迁移 readiness，Day 3 测试与本地种子脚本
- 验收命令和真实输出：Ruff `All checks passed!`；pytest `10 passed, 1 warning`；Alembic `upgrade head`、`downgrade base`、再次 `upgrade head` 成功；HTTP Smoke Test 验证 200/401/200/200 链路
- 实际掌握的概念：认证和授权边界、ProjectMember RBAC、migration 可重复执行、SQLite/ PostgreSQL 环境边界、未迁移数据库的 readiness 失败
- 一个设计取舍：先用 API Key + SQLite 完成可验证垂直切片，不虚构 JWT/OIDC 和 PostgreSQL 线上能力
- 一个失败或阻塞：初次 Ruff 检查发现 Depends 风格和导入问题，已经修复并重新通过
- Mock/离线/本地/部署/线上边界：本地 SQLite migration、离线授权测试和本机 HTTP 已验证；没有 PostgreSQL 实例、真实用户体系、生产数据库部署或线上流量证据
- 明天开始前需要补齐：ModelProvider 抽象、Prompt registry、结构化诊断输出和 SSE 事件契约

## Day 4：模型适配、Prompt、结构化输出和 SSE

### 今天要回答的问题

1. 为什么需要 ModelProvider 抽象？
2. 为什么不能只返回自由文本？
3. SSE 和 WebSocket 如何选择？

### 标准答案

1. 把模型厂商、协议、重试和 Token 统计隔离出来，使 Mock、HTTP 真实模型和未来模型可以切换。
2. 自由文本难以校验意图、证据、工具和拒答状态；结构化输出可以被 Pydantic/JSON Schema 校验，并进入后续状态节点。
3. 首版服务端向浏览器单向推送，SSE 简单、可调试、适合步骤/Token 流；需要双向实时交互时再考虑 WebSocket。

### 理论学习

- Prompt 版本和回滚。
- JSON Schema、结构化输出和解析失败。
- SSE 事件协议、断线、取消、超时。

### 面试准备：问题与答案

**Q：结构化输出失败怎么办？**

A：先记录原始响应和 Trace，再做有限次修复/重试；超过预算就安全失败，不把解析失败的文本直接当可信结论。

**Q：真实模型没有 API Key 怎么开发？**

A：用 MockProvider 验证契约和状态图；保留 HTTPProvider 接口，并在有条件时做真实模型 Smoke Test。不能把 Mock 结果写成真实模型效果。

---

### Day 4 实际记录

- 日期：2026-12-21
- 实际完成：ModelProvider、MockProvider、OpenAI-compatible HTTP 适配器、Prompt Registry、`diagnosis.v1` Pydantic 结构化输出、拒答规则、项目授权后的 SSE 诊断接口
- 验收结果：Ruff `All checks passed!`；pytest `14 passed, 1 warning`；Day 1 acceptance `PASS`；本机 HTTP/SSE 验证 200/200/401 和 `start -> model.output -> result -> done`
- 边界：MockProvider 已本地运行；HTTP Provider 未做真实 API 调用；没有真实模型质量、线上延迟、Token 成本或生产 SSE 结论
- 明日准备：把 Day 4 的单次诊断调用接入 LangGraph 状态图、checkpoint、执行预算和恢复

---

## Day 5：LangGraph、状态、检查点和恢复

### 今天要回答的问题

1. 为什么 Agent 要使用状态图，而不是一个大 Prompt？
2. checkpoint 解决什么问题？
3. 恢复和重试有什么区别？
4. 如何限制 Agent 失控？
5. MemorySaver 能不能直接用于生产？

### 标准答案

1. 状态图显式表达节点、条件边、终止条件和状态字段，每一步可单测、Trace 和恢复；大 Prompt 的隐式决策难以定位和限流。
2. checkpoint 保存可序列化状态和下一步位置，使任务可以审计、中断和恢复；它不自动解决幂等。
3. 重试是重新执行失败操作，恢复是从已保存状态继续；两者都要配合幂等、超时和预算。
4. 限制最大步骤、Token、时间和节点重复次数；超限进入 `degraded` 安全终态，不再调用模型。
5. 不能直接用于生产。`MemorySaver` 只适合本地进程内验证；生产需要持久、共享、可备份的 PostgreSQL/Redis 适配，并验证并发和恢复演练。

### 理论学习

- LangGraph `StateGraph`、`START/END`、条件边和 `invoke/stream`。
- AgentState 的可序列化边界；为什么 DB Session 和 Provider 对象不放入 checkpoint。
- checkpoint、interrupt/resume、thread_id、幂等和副作用边界。
- max steps、Token budget、deadline、loop detection 和安全终止。

### 技术选型与设计思路

- 使用实际安装的 `langgraph==0.6.11`，不把自制状态机称为 LangGraph；
- `authorize -> plan -> diagnose -> validate -> finalize` 是主路径；
- 预算或循环异常走 `degrade -> finalize`，业务错误走 `fail -> finalize`；
- API 默认保持 Day 4 SSE 兼容，`include_trace=true` 才增加 `state` 事件；
- `thread_id` 必须绑定 `project_id/run_id`，恢复前拒绝跨资源复用。

### 动手实践与交付物

- `backend/app/agent/state.py`：诊断状态；
- `backend/app/agent/budget.py`：预算和循环检查；
- `backend/app/agent/checkpoint.py`：MemorySaver 适配；
- `backend/app/agent/graph.py`：StateGraph 和安全终止；
- `backend/app/agent/service.py`：运行和线程范围校验；
- `backend/tests/test_day5_graph.py`：24 条测试中的 10 条 Day 5 专项测试；
- `docs/day-05.md`：完整学习、实践、验收和面试记录。

### 面试准备：问题与答案

**Q：恢复和重试有什么区别？**

A：重试重新执行失败操作；恢复从保存状态继续。恢复若涉及工具副作用，必须用幂等键、操作记录或事务避免重复执行。

**Q：为什么 Token 预算必须在模型调用前检查？**

A：如果只在调用后统计，已经可能产生超预算成本。调用前用估算阻断明显超限，调用后再记录真实 Token 并处理实际超限。

**Q：如何防止通过 thread_id 越权？**

A：入口先做项目/Run 授权；checkpoint 状态保存资源身份；恢复时再次比较 thread_id 对应的 project_id/run_id，发现不一致就拒绝。

### Day 5 实际记录

- 日期：2026-12-21
- 实际完成：真实 LangGraph `0.6.11` 状态图、TypedDict AgentState、MemorySaver checkpoint、interrupt/resume、max steps、Token/time budget、loop detection、thread scope 校验和 SSE trace 开关
- 验收命令和真实输出：Ruff `All checks passed!`；pytest `22 passed, 1 warning`；Day 4 默认 SSE 回归仍为 `start -> model.output -> result -> done`
- 实际掌握的概念：状态图节点/条件边、checkpoint 与恢复、预算前置检查、恢复幂等边界、线程资源隔离
- 一个设计取舍：默认不增加 state SSE 事件以保持 Day 4 客户端兼容；显式 `include_trace=true` 才输出节点事件
- 一个失败或阻塞：LangGraph 保留 `checkpoint_id` 通道名，首次编译失败；改为 `checkpoint_ref` 后通过测试。该失败已记录而不是隐藏
- Mock/离线/本地/部署/线上边界：只验证本地 MockProvider、TestClient、MemorySaver 和离线测试；没有进程重启后的持久恢复、真实模型质量、生产并发或生产 SLO 证据
- 明天开始前需要补齐：只读工具契约、工具 allowlist、Mock/HTTP 数据 Provider、参数校验和工具调用 Trace

详细记录见 [`docs/day-05.md`](day-05.md)。


## Day 6：Function Calling、工具网关和 Provider

### 今天要回答的问题

1. 一个安全工具需要哪些设计要素？
2. 为什么要区分 MockProvider 和 HttpProvider？
3. 工具调用如何做到可审计？

### 标准答案

1. 明确 Schema、权限、资源范围、只读/写入等级、超时、重试、幂等、输出脱敏和错误类型。
2. MockProvider 让离线测试稳定可复现，HttpProvider 验证真实系统契约；上层 Agent 不应绑定某个数据源实现。
3. 每次调用记录 trace_id、tool_name、版本、脱敏参数、授权结果、开始/结束时间、结果摘要和错误分类。

### 实际完成记录

- [x] 已实现 `ToolRegistry`、`ToolGateway`、`MockRunDataProvider` 和 `HttpRunDataProvider`；
- [x] 已接入 `get_run/get_trial/get_logs/compare_runs` 四个只读工具；
- [x] 已实现 allowlist、Pydantic `extra=forbid` 参数校验、project/Run 资源授权、超时和稳定错误码；
- [x] 已把工具调用接入 LangGraph 的 `select_tools -> tool_call`，结果带 Evidence 并进入 Trace/SSE；
- [x] 已新增工具 API、越权/错误参数/Provider 故障/超时/HTTP 契约测试。

### 验收记录

```text
Ruff: All checks passed!
Pytest: 34 passed, 1 warning
```

### 理论学习

- Function Calling 的 Schema 契约。
- Tool Registry、Tool Gateway 和最小权限。
- 工具超时、退避、熔断和审计。

### 面试准备：问题与答案

**Q：为什么不能让模型直接访问数据库？**

A：模型输出不应拥有数据库凭据和任意 SQL 能力。工具网关可以限制操作、参数、资源范围和审计。

**Q：错误参数是否应该先调用工具再判断？**

A：不应该。先做 Schema、权限和资源校验，非法参数在数据层之前拒绝。

---

## Day 7：RAG 基础、引用和拒答

### 今天要回答的问题

1. RAG 的核心产物是答案还是证据？
2. Chunk 如何影响召回？
3. 无检索结果时应该怎么办？

### 标准答案

1. 在本项目中核心产物是带来源和版本的 Evidence，答案只是基于 Evidence 的解释。
2. Chunk 太大导致噪声和上下文浪费，太小会丢失语义；应结合文档结构和回放结果调优。
3. 记录检索空结果，不能用模型常识补业务事实；可以请求更多上下文或明确拒答。

### 理论学习

- 文档清洗、Chunk、Embedding、召回。
- 来源、版本、score、引用。
- 知识新鲜度和拒答策略。

### 面试准备：问题与答案

**Q：RAG 为什么会答非所问？**

A：可能是分块、query 改写、Embedding、过滤、排序或上下文组装的问题，不能只归因于模型；需要通过检索 Trace 分层定位。

**Q：如何判断 RAG 是否有效？**

A：看召回相关性、必需证据覆盖率、引用正确率、拒答准确率和最终诊断质量，而不是只看生成文本流畅度。

---

## Day 8：高级 RAG、上下文工程和工作台

### 今天要回答的问题

1. 上下文工程和 Prompt Engineering 有什么区别？
2. 为什么需要混合检索和 Metadata Filter？
3. 诊断工作台必须展示什么？

### 标准答案

1. Prompt Engineering 主要设计指令；上下文工程还包括选择、排序、压缩、版本和预算管理。
2. 关键词适合错误码、Run ID 等精确内容，向量适合语义相似；Metadata Filter 可限制项目、版本和文档状态。
3. 至少展示步骤、工具时间线、证据来源、结论、置信/确认状态、错误和 Trace ID。

### 理论学习

- Hybrid Search、Rerank、去重和上下文压缩。
- 证据优先级和冲突证据。
- SSE 前端状态管理和断线错误。

### 面试准备：问题与答案

**Q：为什么不能把所有检索结果都塞给模型？**

A：会增加噪声、Token 成本和冲突信息，反而降低判断质量；应按相关性、版本、权限和预算组装上下文。

**Q：前端展示 Agent 思考是否等于暴露内部推理？**

A：展示可审计的步骤、工具和证据摘要即可，不需要暴露不可控的内部推理文本。

---

## Day 9：运行 Harness、评测 Harness 和 50+ 回放

### 今天要回答的问题

1. 一条评测用例必须包含什么？
2. 为什么要记录 dataset hash 和版本？
3. 规则评分和 LLM Judge 如何分工？

### 标准答案

1. 输入、期望意图、允许工具、必需证据、期望结论、拒答条件、数据集版本和标签。
2. 没有版本/hash，数据集变化后无法判断结果差异来自代码还是样例变化。
3. 规则评分负责确定性事实，如工具、参数、证据和拒答；LLM Judge 只能辅助评价表达质量，不能替代 Trace 和原始证据。

### 理论学习

- Golden cases、回放、评分器和失败归因。
- 运行控制与质量评测的边界。
- 可复现和回归门禁。

### 面试准备：问题与答案

**Q：离线评测高分可以说明线上效果好吗？**

A：不能。离线评测只能说明固定数据和环境下的表现，线上还受数据漂移、流量、依赖、权限和成本影响。

**Q：你会不会直接使用 Harbor？**

A：先用项目内业务 Harness，因为它更贴合 Run/Trial/Evidence。Harbor 作为可选外部 Harness，用于隔离环境、任务级 Verifier 和 Agent/模型对照，不替代业务指标。

---

## Day 10：假说—实验—验证、A/B 和微调边界

### 今天要回答的问题

1. 一个好的 Prompt/RAG 实验如何设计？
2. 为什么一次只改一个主要变量？
3. 什么时候应该微调，什么时候不应该？

### 标准答案

1. 写清假说、唯一主要变量、固定数据集/环境、指标、停止规则、失败样例和决策。
2. 多变量同时变化无法知道结果由谁导致，结论不能复现。
3. 先解决数据、检索、工具和 Prompt 问题；当任务模式稳定、样本足够、收益可测且推理成本合理时再考虑微调。

### 理论学习

- 对照组、样本偏差、置信度和结论边界。
- Offline A/B 与线上 A/B。
- LoRA/QLoRA 的适用场景和成本。

### 面试准备：问题与答案

**Q：没有线上流量可以做 A/B 吗？**

A：可以做离线对照实验，但不能称线上 A/B。必须固定回放数据和环境，并明确外推限制。

**Q：模型效果差，为什么不马上微调？**

A：可能是检索、工具、权限或数据问题。微调会增加数据和部署成本，不能替代系统工程排查。

---

## Day 11：队列、幂等、重试、熔断和降级

### 今天要回答的问题

1. 为什么长任务要放到 Worker？
2. 重试为什么可能放大故障？
3. 限流、熔断和降级分别解决什么问题？

### 标准答案

1. 长任务会阻塞 API 请求线程；Worker 可以独立消费、重试、限并发和恢复。
2. 上游已经过载时，重试会增加流量，形成重试风暴；必须有上限、退避、抖动和熔断。
3. 限流控制进入系统的流量；熔断停止访问已经失败的依赖；降级返回较弱但安全的结果或明确未确认。

### 理论学习

- Backpressure、任务状态机、死信。
- 幂等 key 和重复提交。
- 超时预算和 fallback 顺序。

### 面试准备：问题与答案

**Q：如何保证重复提交不重复产生副作用？**

A：生成幂等 key，在持久化层建立唯一约束，并让 Worker 查询已有任务状态；即使第一版只读，也要把模式设计好。

**Q：熔断恢复时怎么避免突然打爆上游？**

A：半开状态只放少量探测请求，成功后逐步恢复；失败则重新打开。

---

## Day 12：安全、注入、PII 和审计

### 今天要回答的问题

1. 为什么 Prompt 不能单独承担安全职责？
2. 如何防止 RAG 文档注入？
3. 日志脱敏应该放在哪一层？

### 标准答案

1. Prompt 是模型输入，不是强制安全边界；工具网关、权限策略、Schema、输出校验和审计必须独立存在。
2. 把检索内容视为不可信数据，不允许文档中的指令改变工具 allowlist、权限或系统策略；对工具调用重新做服务端校验。
3. 输入、工具返回、结构化日志和最终响应都应有脱敏策略；不能只在前端遮蔽。

### 理论学习

- Direct/Indirect Prompt Injection。
- Tool permission、PII、最小权限。
- 安全拒绝、审计和可追踪性。

### 面试准备：问题与答案

**Q：如果模型说“请调用删除工具”，你怎么办？**

A：工具网关按服务端策略拒绝，因为第一版写工具不在 allowlist；记录安全审计事件，不把模型意愿当作授权。

**Q：怎样验证安全不是口号？**

A：建立攻击用例，断言越权调用为 0、敏感字段不出现在日志/响应、拒绝有原因和 trace_id。

---

## Day 13：Trace、指标、SLO 和告警

### 今天要回答的问题

1. 一个高质量 Agent Trace 至少要包含什么？
2. 为什么不能只看平均延迟？
3. 告警如何避免噪音？

### 标准答案

1. request_id/trace_id、节点、模型调用、工具调用、检索、耗时、Token、版本、错误和证据关联。
2. 平均值会掩盖长尾；用户体验和超时通常由 P95/P99 影响。
3. 告警要绑定 SLO、持续时间、影响范围和 Runbook，避免单个瞬时错误造成告警风暴。

### 理论学习

- Trace/Span、结构化日志。
- RED 指标、SLO、错误预算。
- Agent 特有指标：工具选择、证据支持率、拒答、Token。

### 面试准备：问题与答案

**Q：Agent 失败如何定位？**

A：沿 trace_id 查看意图节点、检索 span、工具调用、模型调用和安全校验；通过错误分类区分模型、检索、工具和运行时问题。

**Q：哪些指标不能只看平均值？**

A：延迟、Token、队列等待、工具响应和错误率都要看分位数/时间窗口/分组，平均值只能作辅助。

---

## Day 14：Docker、CI/CD、K8s 和部署排障

### 今天要回答的问题

1. readiness 和 liveness 在 K8s 中分别影响什么？
2. 本地 Compose 和生产 K8s 的边界是什么？
3. 有 YAML 是否等于已经部署？

### 标准答案

1. liveness 失败通常触发容器重启；readiness 失败会让实例暂时不接收流量。具体行为还取决于控制器和服务配置。
2. Compose 用于本地依赖编排和复现；K8s 需要考虑滚动发布、探针、资源、配置、密钥、扩缩容和排障。
3. 不等于。只有有实际部署、健康检查、日志和回滚证据，才能说部署验证完成。

### 理论学习

- 镜像分层、资源限制、探针、滚动发布。
- GitLab CI 的构建、测试和制品。
- K8s Deployment/Service/HPA 基础。

### 面试准备：问题与答案

**Q：服务启动了但 readiness 失败，怎么查？**

A：先看 Pod 事件和探针响应，再查依赖连接、配置、端口和迁移；区分应用未启动和依赖不可用。

**Q：为什么不能把密钥写进镜像？**

A：镜像会被缓存、复制和审计，密钥难以轮换；应通过运行时 Secret/环境注入，并避免日志泄露。

---

## Day 15：验收、交付、网站和复盘

### 今天要回答的问题

1. 什么证据可以证明项目完成？
2. 如何向客户解释 Agent 的不确定性？
3. 如果只剩一天，如何砍范围？

### 标准答案

1. 可启动命令、API/工作台演示、50+ 回放报告、Trace、故障注入、安全测试、CI/Compose 结果、限制清单和验收报告。
2. 明确哪些结论有证据、哪些是推断、哪些无法确认；展示证据和 Trace，不承诺模型永远正确。
3. 保留三类故障、只读工具、证据链、拒答、安全和可观测性；砍掉多 Agent、复杂后台、真实多租户和非关键 UI。

### 理论学习

- FDE 业务验收和交付。
- 技术债、风险和下一阶段路线图。
- 个人网站如何展示证据而不是只展示截图。

### 面试准备：问题与答案

**Q：你如何证明这不是一个聊天 Demo？**

A：项目有状态图、工具权限、证据对象、运行控制、50+ 回放评测、失败归因、安全测试、Trace、故障演练和部署清单；每项都能给出代码或报告证据。

**Q：如果客户要求“100% 自动诊断”，你怎么回应？**

A：先澄清风险和验收标准，按证据充分度区分自动结论、建议人工确认和拒答，不承诺无法证明的 100%。

---

## 2. 最终面试速答卡

### 项目一句话

我做了一个面向评测团队的 AgentOps Lab，针对模型超时、网关不可用和评测器失败三类故障，使用 LangGraph 编排只读工具和 RAG，输出带证据的诊断，并通过运行 Harness、离线评测、安全控制、稳定性策略和 Trace 证明它可以被工程化交付。

### 最重要的工程取舍

- 先做模块化单体 + Worker，不早拆微服务；
- 先做三类故障，不追求意图数量；
- 先做 Mock/契约可测试，再接真实模型和 HTTP 数据源；
- 先做项目内业务评测 Harness，Harbor 作为可选外部评测扩展；
- 只读优先，拒答和证据优先于流畅回答。

### 不能夸大的内容

- 没有真实生产流量，就不能说线上效果；
- 没有部署证据，就不能说已生产部署；
- Mock 模型结果不能写成真实模型结果；
- 有 K8s YAML 不等于完成 K8s 上线；
- 设计了告警不等于已经验证告警有效。
