# Day 2：FastAPI 工程骨架与基础 CI

## 今日目标

把 Day 1 的设计契约落成一个可启动、可测试、可诊断的 HTTP 服务骨架。今天不实现 Agent、真实模型、数据库或 Redis，但要建立后续实现可以复用的工程边界。

## 理论知识

### 1. API / Service / Repository 分层

- API 层只负责 HTTP 协议、状态码和请求上下文；
- Service 层负责用例编排和业务语义；
- Repository 层负责数据访问或基础设施检查；
- 这样可以在 Day 3 替换 PostgreSQL，在 Day 4 替换 ModelProvider，而不把依赖散落到路由里。

### 2. Liveness 与 Readiness

- `/health` 是 liveness：进程还活着即可返回成功，不应该因为外部依赖短暂故障导致重启风暴；
- `/ready` 是 readiness：当前实例是否适合接收流量，必须检查当前阶段真正需要的依赖；
- Day 2 只把配置和 Mock 数据视为已实现的必需检查，模型、Redis、Qdrant 明确标记为 `skipped`，不虚报接入状态。

### 3. 统一错误响应

错误至少包含：

```json
{
  "error": {
    "code": "HTTP_404",
    "message": "请求资源不存在",
    "request_id": "...",
    "details": {}
  }
}
```

禁止将 Python 堆栈、API Key、上游原始凭据或未脱敏日志返回给客户端。

### 4. request_id 的作用

`request_id` 用于把一次 HTTP 请求、日志、后续 Agent Trace 和用户反馈串起来。客户端可以传入合法的 `X-Request-ID`，服务端必须校验格式；缺失或非法时生成新的 UUID，并在响应头和错误体中返回。

## 技术选型与取舍

| 能力 | 选择 | 取舍 |
|---|---|---|
| Web | FastAPI | 类型契约、依赖注入和 OpenAPI 友好 |
| 配置 | Pydantic Settings | 环境变量和 `.env` 统一解析，密钥不进入代码 |
| 测试 | pytest + TestClient | 直接测试 API 契约，Day 3 再增加鉴权和持久化夹具 |
| Lint | Ruff | 单工具覆盖 Python 常见静态检查 |
| CI | GitLab CI | 先做 lint/test 两个最小门禁 |
| 日志 | 标准库 logging + request_id | Day 13 再接 OTel/指标系统 |

## 设计思路

```text
HTTP Request
  -> RequestIdMiddleware
  -> API Router
  -> SystemService
  -> SystemRepository（只读检查）
  -> Pydantic Response
  -> X-Request-ID
```

错误链路：

```text
路由/校验/依赖异常
  -> 统一 Exception Handler
  -> 稳定 code + message + request_id
  -> 不暴露堆栈和敏感信息
```

## 动手实践

已完成：

- `Settings` 和 `.env.example`；
- `/health`；
- `/ready`；
- `/api/v1/meta`；
- API / Service / Repository / Schema 分层；
- `X-Request-ID` 中间件；
- 统一 HTTP 404、请求校验和内部错误响应；
- 结构化基础日志；
- pytest API 契约测试；
- GitLab CI lint/test 配置。

## 验收命令

```bash
cd /Users/tianwenhui/agentops-lab
python3 -m pip install -e '.[dev]'
python3 -m ruff check backend scripts
python3 -m pytest -q
git diff --check
```

本地运行：

```bash
uvicorn backend.app.main:app --reload
```

然后检查：

```bash
curl -i http://127.0.0.1:8000/health
curl -i http://127.0.0.1:8000/ready
curl -i http://127.0.0.1:8000/api/v1/meta
curl -i -H 'X-Request-ID: manual-day2-001' http://127.0.0.1:8000/not-found
```

## 验收标准

- 服务无 API Key 也能启动；
- `/health` 返回 200，并且不依赖 Redis/Qdrant/模型；
- `/ready` 返回当前真实检查结果，未实现依赖不伪装成 `ok`；
- 所有响应都有 `X-Request-ID`；
- 404 等错误具有稳定的 `code`、`message` 和 `request_id`；
- 测试和 Ruff 通过；
- CI 至少包含 lint 和 test；
- 配置、业务逻辑、路由和基础设施检查没有全部堆在 `main.py`；
- 文档明确 Day 2 仍是 API 骨架，不是完整 Agent。

## 面试准备

### Q1：为什么 `/health` 和 `/ready` 要分开？

`/health` 用于判断进程是否存活，失败时通常触发重启；`/ready` 用于判断实例能否接流量，失败时应该从服务发现或负载均衡摘除。把两者混用会导致依赖短暂故障时重启所有实例。

### Q2：为什么不能把业务逻辑都写在路由函数中？

路由函数应该关注协议和依赖注入。业务逻辑堆在路由里会导致难以测试、难以替换数据源，也会让 Agent、数据库和外部 Provider 的边界混乱。

### Q3：为什么要统一错误响应？

前端、日志平台和自动化评测需要稳定地识别错误。固定 `code` 和 `request_id` 能降低排障成本；用户消息和内部异常细节要分离，避免泄漏实现和敏感数据。

### Q4：request_id 和 trace_id 是一回事吗？

不是。`request_id` 通常标识一次入口请求；`trace_id` 标识跨服务、跨异步任务的完整链路。Day 2 先建立 request_id，Day 13 再扩展到 Trace。

### Q5：配置中为什么不能把 API Key 写死？

代码和 Git 历史会长期留存，密钥一旦提交就可能扩散。配置应通过环境变量、Secret Manager 或 Keychain 注入，仓库只保留空值示例。

## Day 2 实际记录

- 日期：2026-12-21
- 实际用时：本轮未单独计时；完成了实现、自动化测试、本地 HTTP Smoke Test、文档补齐和 Git 提交准备，不虚构工时
- 今日完成文件/代码：`backend/app/api/routes.py`、`backend/app/config.py`、`backend/app/errors.py`、`backend/app/logging_config.py`、`backend/app/middleware.py`、`backend/app/repositories/system.py`、`backend/app/schemas/system.py`、`backend/app/services/system.py`；更新 `backend/app/main.py`、`backend/tests/test_health.py`、`.env.example`、`backend/README.md`
- 验收命令和真实输出：`ruff check --no-cache backend scripts` → `All checks passed!`；`pytest -q -p no:cacheprovider` → `5 passed, 1 warning`；`python3 scripts/verify_day1.py` → `Day 1 acceptance result: PASS`；`git diff --check` → 通过；本地 Uvicorn Smoke Test 的 `/health`、`/ready`、`/api/v1/meta` 返回 200，未知路径返回统一 404
- 实际掌握的概念：API/Service/Repository 分层、liveness/readiness、Pydantic Settings、request_id 与错误关联、统一异常边界、结构化日志、契约测试与 lint/test CI
- 一个设计取舍：`/health` 只证明进程存活；`/ready` 只报告当前真正实现的配置和 Mock 数据检查，模型 Provider 明确标记为 `skipped`，不把未接入的 Redis/Qdrant/模型伪装成可用
- 一个失败或阻塞：系统默认 Python 为 3.9.6，而项目要求 Python >=3.12；因此使用 `/tmp/agentops-day2-venv` 的 Python 3.12.15 完成测试。`TestClient` 还出现上游 Starlette/httpx 弃用警告，但不影响 5 个测试通过，后续可单独升级兼容依赖
- Mock/离线/本地/部署/线上边界：本日只完成本地 API 骨架、Mock 数据检查和本地 HTTP 验证；没有真实模型调用、LangGraph、数据库、Redis、Qdrant、生产部署、真实流量或生产 SLO 证据
- 明天开始前必须补齐：进入 Day 3 前，需要在本地 Python 3.12 环境复现安装命令，并准备 PostgreSQL 数据模型、迁移、认证和资源授权的最小垂直切片
