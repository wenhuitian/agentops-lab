# Day 1 验收手册

## 验收结论应该是什么

Day 1 验收的是**工程定义是否完整、边界是否可证明、数据和评测契约是否可复现**，不是验收完整 Agent。

通过后可以准确表述：

> 已完成 AgentOps Lab 的需求澄清、范围收敛、架构、数据契约、评测方案、风险清单和 Mock 回放种子，可以从 Day 2 开始按契约实现 API。

不能表述：

- 已完成 LangGraph Agent；
- 已完成真实模型运行；
- 已完成 RAG、工具网关或生产部署；
- 已证明线上效果或生产级 SLO。

## 一键验收

```bash
cd /Users/tianwenhui/agentops-lab
python3 scripts/verify_day1.py
```

脚本会检查：

1. Day 1 文档、数据契约、网站草稿是否齐全；
2. JSON/JSONL 是否可解析；
3. 是否至少有 10 条回放用例，且字段完整；
4. 是否覆盖超时、网关、评测器和拒答场景；
5. Mock Run/Trial/Log/Docs 是否非空并覆盖核心故障；
6. 架构和评测文档是否明确 Harness、只读、拒答和离线边界；
7. 文本文件中是否出现常见 Token、私钥模式。

## 分层验收

### A. 结构验收

人工打开并回答：

- 一句话能否说清“为谁解决什么问题”？
- 为什么只做三类故障，而不是十类？
- 哪些操作永远不允许 Agent 直接执行？
- API、Runtime、Tool Gateway、RAG、Provider、Worker、Observability 各自负责什么？

证据文件：

- `README.md`
- `docs/day-01.md`
- `docs/architecture.md`
- `docs/data-contracts.md`

### B. 证据链验收

随机抽查 `case_011`、`case_012`、`case_013`：

- `case_011` 是否要求 Run 错误类型、网关 request_id 等证据？
- `case_012` 是否要求 Trial 评测器错误和 request_id 等证据？
- `case_013` 是否明确证据不足必须拒答？
- 结论是否能回到 Mock Run/Trial/Log 的具体记录？

证据文件：

- `data/evaluation_cases.jsonl`
- `data/mock_runs.json`
- `data/mock_trials.json`
- `data/mock_logs.json`
- `docs/evaluation-plan.md`

### C. 评测边界验收

必须能解释：

- 主评测对象是完整 Agent 链路，不是只看模型文字；
- 运行 Harness 控制一次执行的状态、预算、权限和降级；
- 评测 Harness 批量回放并评分、归因和做回归门禁；
- Harbor 不是必需依赖，属于 Day 10 以后可选扩展；
- 没有真实流量时只能叫离线回放/离线对照实验，不能叫线上 A/B。

证据文件：

- `docs/evaluation-plan.md`
- `docs/learning-playbook-15-days.md`

### D. 工程卫生验收

```bash
git diff --check
python3 scripts/verify_day1.py
git status --short
```

必须满足：

- 命令退出码为 0；
- 无凭据、私钥、真实内部日志或未脱敏敏感数据；
- 只把当前已完成的设计和 Mock 结果写成事实；
- `git status` 中的变更均属于 Day 1 交付物。

## Day 1 通过门槛

| 类别 | 必须通过 |
|---|---|
| 文档 | 需求、架构、数据契约、评测、风险、网站草稿齐全 |
| 数据 | JSON/JSONL 可解析，至少 10 条用例，覆盖核心场景 |
| 证据 | 核心结论有证据字段；证据不足有拒答样例 |
| 边界 | Mock/离线/本地/部署/线上事实分开 |
| 安全 | 工具只读、写操作默认拒绝、无凭据泄漏 |
| 工程卫生 | `git diff --check` 和验收脚本均为 0 |
| 交接 | Day 2 可以直接从契约实现 API，而不是重新讨论范围 |

## 失败时怎么处理

- 验收脚本失败：先修复脚本报告的文件、字段或数据问题，再重新执行；
- 证据不足：补充 Mock Log/Trial/EvalCase，不要用模型猜测补齐；
- 设计冲突：在 `docs/day-01-status.md` 记录取舍，不要默改范围；
- 真实模型不可用：不影响 Day 1，通过 Mock 契约验收即可；
- Harbor 未接入：不影响 Day 1，通过项目内评测 Harness 设计验收即可。
