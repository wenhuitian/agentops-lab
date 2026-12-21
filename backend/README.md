# Backend

Day 2 实现了 FastAPI 工程骨架：

- `backend/app/api/`：HTTP 路由和协议层；
- `backend/app/services/`：系统用例服务；
- `backend/app/repositories/`：只读基础设施检查；
- `backend/app/schemas/`：Pydantic 响应契约；
- `backend/app/middleware.py`：`X-Request-ID` 注入和回传；
- `backend/app/errors.py`：统一错误响应；
- `backend/app/config.py`：环境变量配置；
- `backend/app/logging_config.py`：结构化基础日志。

当前 `/ready` 只检查 Day 2 已实现的配置和 Mock 数据，不把 Redis、Qdrant 或真实模型伪装成已接入依赖。

Day 3 persistence/auth additions:

- `backend/app/db/`：SQLAlchemy models and session factory;
- `backend/app/auth.py`：environment-injected Bearer API Key authentication;
- `backend/app/repositories/project.py` and `backend/app/services/project.py`：resource-level project authorization;
- `migrations/`：Alembic schema migration;
- `/api/v1/projects` and `/api/v1/projects/{project_id}/runs`：authenticated project/run reads.

Local SQLite is only a development adapter. PostgreSQL behavior, JWT/OIDC, and production deployment are not claimed as verified in Day 3.


Day 4 model/SSE additions:

- `backend/app/llm/`：ModelProvider、MockProvider、OpenAI-compatible adapter、Prompt Registry 和结构化输出；
- `backend/app/services/diagnosis.py`：项目授权后的只读诊断服务；
- `POST /api/v1/projects/{project_id}/diagnosis/stream`：SSE 诊断事件流。

Day 4 默认使用 MockProvider。OpenAI-compatible HTTP adapter 仅完成接口契约，未声称真实模型或线上服务已验证。
