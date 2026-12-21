from backend.app.config import Settings
from backend.app.repositories.system import SystemRepository


class SystemService:
    def __init__(self, settings: Settings, repository: SystemRepository) -> None:
        self.settings = settings
        self.repository = repository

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
            "stage": "day-2-api-skeleton",
            "data_boundary": "mock-data-only",
            "capabilities": ["health", "readiness", "metadata"],
        }

    def readiness(self) -> tuple[bool, dict[str, dict[str, object]]]:
        mock_data_ok = self.repository.mock_data_available()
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
            "model_provider": {
                "status": "skipped",
                "required": self.settings.readiness_require_external,
                "message": "Day 2 尚未接入模型 Provider",
            },
        }
        ready = all(
            check["status"] == "ok"
            for check in checks.values()
            if check["required"]
        )
        return ready, checks
