from backend.app.config import Settings
from backend.app.repositories.system import SystemRepository


class SystemService:
    def __init__(self, settings: Settings, repository: SystemRepository, session_factory=None) -> None:  # type: ignore[no-untyped-def]
        self.settings = settings
        self.repository = repository
        self.session_factory = session_factory

    def health(self) -> dict[str, str]:
        return {
            "status": "ok",
            "service": self.settings.service_name,
            "version": self.settings.app_version,
        }

    def meta(self) -> dict[str, object]:
        return {
            "project": "AgentOps Lab",
            "service": self.settings.service_name,
            "version": self.settings.app_version,
            "stage": "day-4-model-sse",
            "data_boundary": "local-persistence-and-mock-model",
            "capabilities": [
                "health",
                "readiness",
                "metadata",
                "project-access",
                "run-access",
                "model-provider-contract",
                "structured-diagnosis",
                "sse-diagnosis-stream",
            ],
        }

    def readiness(self) -> tuple[bool, dict[str, dict[str, object]]]:
        mock_data_ok = self.repository.mock_data_available()
        database_required = self.settings.readiness_require_database
        database_ok = (
            self.session_factory is not None
            and self.repository.database_available(self.session_factory)
        )
        checks: dict[str, dict[str, object]] = {
            "config": {
                "status": "ok",
                "required": True,
                "message": "基础配置已加载",
            },
            "mock_data": {
                "status": "ok" if mock_data_ok else "error",
                "required": True,
                "message": "Mock 数据文件可用" if mock_data_ok else "Mock 数据文件缺失",
            },
            "database": {
                "status": "ok" if database_ok else ("error" if database_required else "skipped"),
                "required": database_required,
                "message": "数据库连接和 users 表可用" if database_ok else (
                    "数据库尚未完成迁移" if database_required else "Day 3 默认不强制数据库 readiness"
                ),
            },
            "model_provider": {
                "status": "skipped",
                "required": self.settings.readiness_require_external,
                "message": "MockProvider 已加载；真实模型 Provider 尚未做线上验证",
            },
        }
        ready = all(
            check["status"] == "ok"
            for check in checks.values()
            if check["required"]
        )
        return ready, checks
