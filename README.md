# AgentOps Lab：评测运行异常诊断 Agent

> 一个从理论、实践到落地的 15 天 LLM Agent 全链路实战项目。

## 项目简介

AgentOps Lab 面向大模型评测运行场景：用户输入一个 Run、Trial、请求日志或结果异常问题，Agent 自动完成意图识别、知识检索、多步规划、只读工具调用、证据整理、诊断生成、安全校验和前端流式展示。

这个项目不是只做一个聊天 Demo，而是刻意覆盖生产型智能体的完整工作流：

```text
需求定义 → Agent 编排 → RAG → 工具调用 → 评测 Harness → A/B 实验
→ 安全控制 → 稳定性 → 可观测性 → Docker/K8s → 网站展示
```

## 当前阶段

- [x] Day 1：业务范围、架构、指标和项目骨架
- [ ] Day 2：FastAPI 工程基础
- [ ] Day 3：LLM、结构化输出和 SSE
- [ ] Day 4：LangGraph 状态图
- [ ] Day 5：Function Calling 工具层
- [ ] Day 6：基础 RAG
- [ ] Day 7：高级 RAG 和上下文工程
- [ ] Day 8：前端流式展示
- [ ] Day 9：评测 Harness
- [ ] Day 10：Prompt/RAG A/B 实验
- [ ] Day 11：稳定性与异步任务
- [ ] Day 12：安全控制
- [ ] Day 13：可观测性与告警
- [ ] Day 14：容器化、CI/CD、K8s 和微调认知
- [ ] Day 15：全链路验收和个人网站展示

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

Day 1 只完成项目设计和数据骨架。后续依赖安装和服务启动命令会随着每天的实现更新。

```bash
cd ~/agentops-lab
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn backend.app.main:app --reload
```

## 安全说明

模型 API Key、GitHub Token、数据库密码等敏感信息不得写入仓库。使用 `.env` 或本地 Keychain，并只提交 `.env.example`。
