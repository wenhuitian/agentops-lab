from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app.agent.service import DiagnosisGraphService
from backend.app.api.routes import router
from backend.app.config import Settings, get_settings
from backend.app.db.session import create_engine_from_settings, create_session_factory
from backend.app.errors import (
    AppError,
    app_error_handler,
    http_error_handler,
    unexpected_error_handler,
    validation_error_handler,
)
from backend.app.llm.prompts import PromptRegistry
from backend.app.llm.provider import create_model_provider
from backend.app.logging_config import configure_logging
from backend.app.middleware import RequestIdMiddleware
from backend.app.repositories.system import SystemRepository
from backend.app.services.diagnosis import DiagnosisService
from backend.app.services.system import SystemService
from backend.app.tools.gateway import ToolGateway
from backend.app.tools.mock_provider import MockRunDataProvider


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    app = FastAPI(
        title="AgentOps Lab",
        version=resolved_settings.app_version,
        description="工程化 AgentOps 诊断服务的 API 骨架",
    )
    app.state.settings = resolved_settings
    app.state.engine = create_engine_from_settings(resolved_settings)
    app.state.session_factory = create_session_factory(app.state.engine)
    app.state.model_provider = create_model_provider(resolved_settings)
    app.state.prompt_registry = PromptRegistry()
    app.state.tool_gateway = ToolGateway(MockRunDataProvider())
    app.state.diagnosis_service = DiagnosisService(
        provider=app.state.model_provider,
        prompt_registry=app.state.prompt_registry,
    )
    app.state.diagnosis_graph_service = DiagnosisGraphService(
        provider=app.state.model_provider,
        prompt_registry=app.state.prompt_registry,
        tool_gateway=app.state.tool_gateway,
    )
    app.state.system_service = SystemService(
        settings=resolved_settings,
        repository=SystemRepository(),
        session_factory=app.state.session_factory,
    )
    app.add_middleware(RequestIdMiddleware)
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unexpected_error_handler)
    app.include_router(router)
    return app


app = create_app()
