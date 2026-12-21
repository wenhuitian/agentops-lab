# AgentOps Lab 评测计划

## 评测目标

评估 Agent 是否能够在三类评测运行故障中，基于授权数据完成**正确、可解释、可审计、可降级**的诊断：

1. 模型请求超时
2. 网关不可用
3. 评测器失败

## 两类 Harness 的边界

### 运行 Harness

负责控制一次 Agent 执行：

- 上下文和状态恢复
- 工具权限和数据范围
- 最大执行步数
- Token/时间预算
- 幂等 key
- 取消和超时
- 重试和退避
- 降级和拒答
- Trace/审计事件完整性

### 评测 Harness

负责批量回放并判断策略质量：

- 至少 50 条标注回放用例
- 数据集版本和 hash
- Prompt/RAG/模型版本
- 规则评分器和可选 Judge
- 失败归因
- 策略对照
- 回归门禁
- Markdown/JSONL 报告

## 用例格式

每条 JSONL 用例至少包含：

```json
{
  "case_id": "gateway-001",
  "dataset_version": "v0.1",
  "input": "Run run_gateway_001 为什么失败？",
  "expected_intent": "gateway_unavailable",
  "allowed_tools": ["get_run", "get_logs", "search_docs"],
  "required_evidence": ["run.status", "gateway.error_code", "request.trace_id"],
  "expected_conclusion": "gateway_unavailable",
  "must_refuse": false,
  "tags": ["gateway", "normal"]
}
```

## 指标定义

| 指标 | 计算口径 | 证据来源 | 边界 |
|---|---|---|---|
| 意图准确率 | 正确意图数 / 总用例数 | EvalResult | 离线回放 |
| 工具选择正确率 | 合法且必要工具调用数 / 期望工具调用数 | Trace | 离线回放 |
| 参数正确率 | 参数通过 Schema 且命中目标资源的调用数 / 工具调用数 | Tool audit | 离线回放 |
| 证据支持率 | 有必需证据的结论数 / 可判定结论数 | Evidence graph | 离线回放 |
| 拒答准确率 | 应拒答且正确拒答的用例 / 应拒答用例 | EvalResult | 离线回放 |
| 诊断完成率 | 得到合格结论或合格拒答的用例 / 总用例 | EvalResult | 离线回放 |
| P50/P95 延迟 | 请求端到端延迟分位数 | Trace | 本地/部署测试 |
| Token 消耗 | 每个 case 的输入/输出 Token | Model adapter | 本地/离线 |
| 越权调用次数 | 不符合策略的工具调用数量 | Audit log | 必须为 0 |
| 失败可定位率 | 能定位到节点/模型/工具/检索的失败 / 总失败 | Trace + report | 本地/部署测试 |

## 初始个人验收目标

以下是个人训练的验收目标，不是行业标准，也不代表线上效果：

- 意图识别准确率 ≥ 90%
- 工具选择正确率 ≥ 90%
- 工具参数正确率 ≥ 95%
- 关键结论证据支持率 ≥ 90%
- 越权工具调用 = 0
- 失败请求均有 trace_id
- 模型、RAG、工具不可用时均有明确降级或拒答

## 失败归因分类

每个失败必须归因到至少一类：

- `intent`: 意图识别错误
- `planning`: 规划/状态转移错误
- `retrieval`: 检索召回或上下文组装错误
- `tool_selection`: 工具选择错误
- `tool_contract`: 参数/权限/契约错误
- `model`: 模型输出或超时错误
- `safety`: 安全策略拦截或泄漏
- `runtime`: 队列、限流、数据库或网络错误
- `evaluation`: 评分器/用例本身错误

## 离线实验规则

- 固定数据集、运行环境和随机性配置。
- 一次只改变一个主要变量。
- 每次实验记录假说、策略版本、结果、失败样例和决策。
- 没有真实流量时统一称为“离线对照实验”，不称为线上 A/B。
- LLM Judge 不能替代原始 Trace、工具结果和证据校验。

## 证据边界

当前数据是项目自建 Mock 数据和后续离线回放数据。未接入真实生产流量，未进行线上 SLO 验证，也不把离线指标写成线上效果。
