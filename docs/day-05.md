# Day 5：LangGraph 状态图、checkpoint、预算与恢复

日期：2026-12-21

## 今日目标

把 Day 4 的“一次 Provider 调用”升级为可测试、可观测、可恢复的状态图。今天不提前引入 Function Calling、RAG、队列或生产持久化；只完成 Agent Runtime 的最小工程闭环。

## 理论知识

### 1. 为什么用状态图，而不是一个大 Prompt？

状态图显式表达节点、条件边、终止条件和状态字段。每个节点可以单独测试、记录 Trace，并在 checkpoint 之后恢复。大 Prompt 把决策隐藏在文本里，难以定位是规划、模型、校验还是权限出了问题，也无法稳定限制循环和预算。

### 2. checkpoint 解决什么问题？

checkpoint 保存可序列化的 Agent 状态和下一步位置，使任务可以审计、中断、恢复和重放。它不是“自动解决幂等”的魔法：恢复前必须设计副作用边界和幂等键，否则重放可能重复执行工具或写操作。

### 3. 恢复和重试有什么区别？

重试是重新执行失败操作；恢复是从已经保存的状态继续执行。重试适合瞬时错误，恢复适合进程中断或人工暂停。两者都要配合幂等、超时和预算，不能无限重试。

### 4. 如何限制 Agent 失控？

本日实现四类硬限制：最大步骤数、Token 预算、时间预算和节点重复检测。超过限制后进入 `degraded` 安全终态，不再调用模型，并通过稳定错误码返回原因。后续 Day 6/11/12 再补工具 allowlist、取消、重试、熔断和安全策略。

## 技术选型

| 能力 | 选择 | 取舍与边界 |
|---|---|---|
| 状态图 | LangGraph `StateGraph` | 使用实际安装的 `langgraph==0.6.11`，不自制等价状态机 |
| 状态 | `DiagnosisState` TypedDict | 只保存 JSON-like 数据；Session、Provider 对象不进入 checkpoint |
| checkpoint | `MemorySaver` | 只验证本地进程内 checkpoint 契约；进程重启后的持久恢复留给 PostgreSQL/Redis 适配 |
| 模型 | 已有 `ModelProvider` + `MockModelProvider` | 仍然不把 Mock 结果当真实模型效果 |
| 事件 | 原有 SSE + 可选 `include_trace=true` | 默认保持 Day 4 事件向后兼容；开启后增加 `state` 事件 |

## 状态图设计

```text
START
  -> authorize
  -> plan
  -> diagnose
  -> validate
  -> finalize
  -> END

任意节点预算失败 -> degrade -> finalize -> END
任意节点业务失败 -> fail -> finalize -> END
```

关键状态字段：

- `project_id/run_id/question/prompt_version`：任务身份与输入；
- `status/current_node/step_count`：运行状态；
- `max_steps/token_budget/deadline_at`：执行预算；
- `diagnosis/model_metadata`：经过结构化校验的结果和元数据；
- `error_code/error_message`：稳定失败原因；
- `thread_id/trace_id/trace`：恢复定位和节点审计；
- `visited_nodes`：重复节点检测。

## 动手实践

### 新增模块

- `backend/app/agent/state.py`：可 checkpoint 的 AgentState；
- `backend/app/agent/budget.py`：步骤、Token、时间和循环预算检查；
- `backend/app/agent/checkpoint.py`：`MemorySaver` 本地适配器；
- `backend/app/agent/graph.py`：StateGraph 节点、条件边和安全终止；
- `backend/app/agent/service.py`：thread_id、checkpoint 读取、线程资源范围校验；
- `backend/tests/test_day5_graph.py`：状态图和恢复测试。

### API 增量

`POST /api/v1/projects/{project_id}/diagnosis/stream` 继续兼容 Day 4 请求，并支持：

```json
{
  "run_id": 1,
  "question": "为什么模型请求超时？",
  "prompt_version": "v1",
  "thread_id": "demo-thread-001",
  "max_steps": 6,
  "token_budget": 4000,
  "timeout_seconds": 30,
  "include_trace": true
}
```

默认事件序列仍为：

```text
start -> model.output -> result -> done
```

`include_trace=true` 时会在结果前增加经过脱敏的 `state` 节点事件，只展示节点、状态、错误码和模型元数据，不输出不可控的内部推理文本。

## 验收标准

- [x] 使用真实 LangGraph `StateGraph`、`START/END` 和 `MemorySaver`；
- [x] 正常诊断进入 `diagnosed`，范围外问题进入 `refused`；
- [x] `max_steps` 超限进入 `degraded/MAX_STEPS_EXCEEDED`；
- [x] Token 预算不足时在调用 Provider 前终止，Provider 调用次数为 0；
- [x] 时间预算过期时不调用 Provider；
- [x] 重复节点被识别为 `LOOP_DETECTED`；
- [x] `interrupt_before=["diagnose"]` 后使用同一个 `thread_id` 可以恢复并完成；
- [x] 同一 thread_id 不能跨项目/Run 复用；
- [x] Day 4 SSE 默认事件序列保持兼容；
- [x] Ruff、pytest、Day 1 acceptance 和 `git diff --check` 通过。

## 实际验收记录

```text
LangGraph: 0.6.11
Ruff: All checks passed!
Pytest: 24 passed, 1 warning
```

测试覆盖：

1. 正常 diagnosed；
2. refusal；
3. 最大步数安全终止；
4. Token 预算在模型调用前阻断；
5. 时间预算阻断；
6. checkpoint 中断与同 thread_id 恢复；
7. thread_id 资源范围隔离；
8. 节点重复循环检测；
9. Day 3/Day 4 回归。

## 面试准备：问题与答案

### Q1：为什么 Agent 要用状态图？

**答：** 状态图把规划、模型、校验和终止条件显式化，每个节点可单测、Trace 和恢复。它比一个大 Prompt 更容易控制预算、定位故障和做版本演进。

### Q2：MemorySaver 能不能用于生产？

**答：** 不能直接这样宣称。它适合本地进程内验证 LangGraph checkpoint API；生产需要共享、持久化、可备份和可清理的存储，例如 PostgreSQL，并要验证并发、租户隔离、TTL 和恢复演练。

### Q3：为什么恢复后可能重复副作用？

**答：** checkpoint 只保存状态，不替外部系统提供 exactly-once。若工具调用已经成功但 checkpoint 尚未写入，恢复可能再次调用；因此要用幂等键、操作记录、工具事务或 outbox，并把只读和写操作分开。

### Q4：预算应该在哪里检查？

**答：** 至少在节点进入前检查硬预算，在模型/工具调用前检查预计成本，在调用完成后记录实际 Token 和耗时。超限时走明确的安全终止边，不继续调用或把不完整结果冒充成功。

### Q5：状态图如何和 API 授权配合？

**答：** API 入口先做项目和 Run 授权；状态中只记录主体和资源身份；恢复同一 thread_id 时再次核对项目/Run 范围，防止通过复用线程读取别的项目状态。工具层在 Day 6 还要再次做 allowlist 和资源授权。

## 边界与下一步

- 已验证：本地 MockProvider、LangGraph 状态图、进程内 MemorySaver、离线测试和 TestClient SSE；
- 未验证：真实模型质量、真实 Token 成本、真实日志检索、进程重启后的持久恢复、生产并发和生产 SLO；
- Day 6：接入只读工具协议、工具 allowlist、Mock/HTTP 数据 Provider 和工具调用 Trace。
