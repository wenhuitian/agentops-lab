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
