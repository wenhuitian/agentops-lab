# Day 3：数据持久化、鉴权和资源授权

## 今日目标

把 Day 2 的 HTTP 骨架接上一个可迁移、可测试、可授权的最小持久化切片：用户、项目、项目成员和评测 Run。今天不实现 JWT、多租户生产隔离或复杂后台权限，但必须让“谁能访问哪个项目”成为后端强制执行的规则。

## 理论知识

### 1. Schema migration

数据库 Schema 是代码的一部分。Alembic migration 记录从空库到目标结构的可重复演进，不能依赖手工建表或应用启动时静默 `create_all()` 代替生产迁移。

### 2. 认证与授权

- 认证（Authentication）回答“请求者是谁”；
- 授权（Authorization）回答“这个主体能访问什么资源”；
- Day 3 采用 `Authorization: Bearer <API Key>` 的最小服务端认证；
- 项目成员关系是资源级授权依据，前端隐藏按钮不构成安全边界。

### 3. 最小权限和纵深防御

API 路由先做身份认证，Service/Repository 再检查项目成员关系。后续 Function Calling 工具网关还要重复做授权，不能因为模型调用来自内部代码就跳过权限检查。

## 技术选型与取舍

| 能力 | 选择 | 取舍 |
|---|---|---|
| ORM | SQLAlchemy 2.x | 类型化模型和查询复用；不把 SQL 散落在路由中 |
| 迁移 | Alembic | 版本化 Schema；必须显式执行迁移 |
| 本地数据库 | SQLite | 零安装快速复现；生产契约仍按 PostgreSQL 设计 |
| 认证 | 环境变量注入的 Bearer API Key | 适合当前服务到服务原型；Day 3 不伪造完整 JWT/OIDC 能力 |
| 授权 | ProjectMember 资源级 RBAC | 先覆盖 owner/admin/editor/viewer，暂不实现复杂策略引擎 |

## 当前 ER 图（已实现最小切片）

```text
User 1 ───< ProjectMember >─── 1 Project 1 ───< Run
  │                              │
  └──────── owner_user_id ───────┘
```

目标 ER 仍会继续扩展到 Trial、Log、Evidence、Conversation 和 Trace；今天只实现后续 Agent 诊断必需的身份、项目和 Run 访问边界。

## 动手实践

已完成：

- SQLAlchemy 模型：`User`、`Project`、`ProjectMember`、`Run`；
- Alembic `0001_initial` migration；
- `DATABASE_URL` 和 `AUTH_API_KEYS` 配置；
- Bearer API Key 认证；
- `/api/v1/projects`；
- `/api/v1/projects/{project_id}`；
- `/api/v1/projects/{project_id}/runs`；
- 成员级项目授权和 401/403/404 统一错误；
- 本地安全 Demo 数据初始化脚本；
- 未授权、授权成功、越权和不存在资源测试。

## 本地操作

```bash
cd /Users/tianwenhui/agentops-lab
source /tmp/agentops-day2-venv/bin/activate
pip install -e '.[dev]'
export DATABASE_URL='sqlite:///./data/agentops.db'
alembic upgrade head
python scripts/bootstrap_day3.py
export AUTH_API_KEYS='demo-alice:local-demo-key'
uvicorn backend.app.main:app --reload
```

调用示例：

```bash
curl -H 'Authorization: Bearer local-demo-key' \
  http://127.0.0.1:8000/api/v1/projects

curl -H 'Authorization: Bearer local-demo-key' \
  http://127.0.0.1:8000/api/v1/projects/1/runs
```

## 验收标准

- `alembic upgrade head` 可以从空 SQLite 数据库重复执行；
- API Key 不写入代码或 Git，缺少认证返回 401；
- 授权用户只能看到自己的项目和 Run；
- 非成员访问已存在项目返回 403；
- 不存在项目返回 404；
- `/api/v1/meta` 将当前能力声明为 `local-persistence-only`，并列出 `project-access`、`run-access`；
- 错误响应包含稳定 `code`、`message` 和 `request_id`；
- `pytest`、Ruff 和 Day 1 回归验收通过；
- 文档明确 SQLite 只是本地适配，未宣称 PostgreSQL 生产部署或 JWT/OIDC 已完成。

## 面试准备

### Q1：认证和授权有什么区别？

认证解决“你是谁”，授权解决“你能做什么”。本项目先通过 Bearer API Key 得到主体，再通过 ProjectMember 关系判断主体是否能访问项目和 Run。

### Q2：为什么不能只在前端隐藏资源？

前端是不可信边界，攻击者可以直接调用 API。授权必须在后端强制执行，并在后续工具网关再次校验，形成纵深防御。

### Q3：为什么要使用 migration，而不是应用启动时 `create_all()`？

`create_all()` 只能描述当前状态，不能表达 Schema 变更历史、回滚和多人协作顺序。migration 能被 CI、部署和审计重复执行。

### Q4：SQLite 和 PostgreSQL 的边界是什么？

SQLite 用于本地零依赖复现；生产要验证 PostgreSQL 的事务、并发、索引、连接池和迁移行为。当前 SQLite 测试不能被描述成 PostgreSQL 线上验证。

## Day 3 实际记录

- 日期：2026-12-21
- 实际用时：本轮未单独计时；完成 SQLAlchemy 模型、Alembic migration、认证授权 API、自动化测试、本地 HTTP Smoke Test 和文档补齐，不虚构工时
- 今日完成文件/代码：`backend/app/db/`、`backend/app/auth.py`、`backend/app/repositories/project.py`、`backend/app/services/project.py`、`backend/app/schemas/project.py`、`migrations/`、`alembic.ini`、`scripts/bootstrap_day3.py`、`backend/tests/test_projects.py`；更新配置、系统 readiness、README 和学习手册
- 验收命令和真实输出：Ruff `All checks passed!`；pytest `10 passed, 1 warning`；Alembic 从空库 `upgrade head` 成功，`current` 为 `0001_initial (head)`，`downgrade base` 后再次 `upgrade head` 成功；HTTP Smoke Test 验证 `/health` 200、`/ready` 200、未认证项目接口 401、认证项目列表和 Run 列表 200
- 实际掌握的概念：认证与授权分离、ProjectMember 资源级 RBAC、最小权限、Alembic revision、SQLite 本地适配、readiness 对迁移状态的判断、API 层和 Service 层的授权边界
- 一个设计取舍：使用环境变量注入的 Bearer API Key 完成服务到服务最小认证，不伪造 JWT/OIDC；使用 SQLite 做本地零安装适配，但文档明确 PostgreSQL 生产行为尚未验证
- 一个失败或阻塞：首次 Ruff 检查发现 FastAPI Depends 风格、import 顺序和脚本可执行位问题，已修复并重新通过；没有遗留阻塞
- Mock/离线/本地/部署/线上边界：已验证本地 SQLite migration、离线授权测试和本机 HTTP；没有 PostgreSQL 实例、JWT/OIDC、真实用户体系、生产数据库部署或线上流量证据
- 明天开始前必须补齐：进入 Day 4 前，需要准备 ModelProvider 抽象、Prompt registry、结构化诊断输出和 SSE 事件契约
