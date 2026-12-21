# AgentOps Lab：评测运行异常诊断 Agent

> 一个面向 FDE 能力的 15 天工程化 LLM Agent 交付项目：从需求澄清、原型、评测到部署验收。

## 项目简介

AgentOps Lab 面向大模型评测运行场景：以评测团队作为模拟客户，优先诊断模型请求超时、网关不可用、评测器失败三类故障。Agent 自动完成意图识别、知识检索、多步规划、只读工具调用、证据整理、诊断生成、安全校验和前端流式展示。

这个项目不是只做一个聊天 Demo，而是刻意覆盖工程化 FDE 的完整交付工作流：

```text
需求定义 → Agent 编排 → RAG → 工具调用 → 评测 Harness → A/B 实验
→ 安全控制 → 稳定性 → 可观测性 → Docker/K8s → 网站展示
```

## 当前阶段

- [x] Day 1：FDE 需求澄清、边界、架构和验收设计
- [x] Day 2：FastAPI 工程骨架与基础 CI
- [x] Day 3：数据持久化、鉴权和资源授权
- [x] Day 4：模型适配、Prompt、结构化输出与 SSE
- [x] Day 5：LangGraph 状态图、检查点和恢复
- [x] Day 6：Function Calling、工具网关和 Mock/HTTP Provider
- [ ] Day 7：RAG 基础与证据对象
- [ ] Day 8：高级 RAG、上下文工程和诊断工作台 MVP
- [ ] Day 9：运行 Harness 与 50+ 回放评测基线
- [ ] Day 10：假说—实验—验证与 Prompt/RAG 对照
- [ ] Day 11：队列、幂等、超时、重试、熔断与降级
- [ ] Day 12：安全、隐私、审计和内容校验
- [ ] Day 13：可观测性、Trace、指标和告警演练
- [ ] Day 14：容器化、CI/CD、K8s 和部署排障
- [ ] Day 15：独立验收、交付演示、网站发布和复盘

## 项目边界

第一版只做只读诊断，暂不自动修改配置、重跑任务、删除数据或执行生产写操作。所有模拟数据、实验指标和线上/本地验证边界都会在文档中明确标注。

## 预期技术栈

- Python 3.12+
- FastAPI / Pydantic / pytest
- LangGraph
- Qdrant 或 pgvector
- Redis
- Docker Compose
- Prometheus / OpenTelemetry
- GitLab CI
- Kubernetes 基础资源清单

## 学习与面试手册

每天的理论问题、标准答案、实践问题、面试问答、评测说明和实际记录统一维护在 [`docs/learning-playbook-15-days.md`](docs/learning-playbook-15-days.md)。Day 1 的完成度审计见 [`docs/day-01-status.md`](docs/day-01-status.md)，验收步骤见 [`docs/day-01-acceptance.md`](docs/day-01-acceptance.md)。

## 目录

```text
agentops-lab/
├── backend/                 # FastAPI 和 Agent 服务
├── data/                    # 可版本化的 Mock 数据和评测用例
├── docs/                    # 架构、评测、15 天计划和网站文案
├── frontend/                # 前端演示契约和后续实现位置
├── k8s/                     # Kubernetes 基础部署清单
├── scripts/                 # 回放、评测和本地辅助脚本
├── docker-compose.yml
├── Dockerfile
└── .gitlab-ci.yml
```

## 本地运行

Day 6 已完成 FastAPI 工程骨架、SQLite/Alembic 持久化、Bearer API Key 认证、项目级授权、ModelProvider 契约、Prompt Registry、结构化诊断输出、SSE、LangGraph 状态图、MemorySaver checkpoint、只读 Tool Gateway、Mock/HTTP Provider、工具超时/错误分类和执行预算测试。当前使用 MockProvider 与进程内 MemorySaver；真实模型、真实 Benchflow 数据源、PostgreSQL 持久化 checkpoint、Redis、Qdrant 和生产部署仍未验证。

```bash
cd ~/agentops-lab
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn backend.app.main:app --reload
```

## 安全说明

模型 API Key、GitHub Token、数据库密码等敏感信息不得写入仓库。使用 `.env` 或本地 Keychain，并只提交 `.env.example`。

## 工程化边界

第一版采用模块化单体 FastAPI + 独立 Worker，规划 PostgreSQL、Redis、Qdrant 和 LangGraph。运行 Harness 与评测 Harness 分开建设：前者保障单次执行的状态、权限、预算、取消、重试和降级，后者负责 50+ 条离线回放、评分、失败归因和回归门禁。

当前项目没有真实生产流量。所有 Mock、离线回放、本地验证、部署验证和线上事实会在文档与网站中明确区分。
