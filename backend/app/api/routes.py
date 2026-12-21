from fastapi import APIRouter, Request, Response

from backend.app.schemas.system import HealthResponse, MetaResponse, ReadinessResponse
from backend.app.services.system import SystemService

router = APIRouter()


def get_system_service(request: Request) -> SystemService:
    return request.app.state.system_service


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health(request: Request) -> HealthResponse:
    return HealthResponse(**get_system_service(request).health())


@router.get("/ready", response_model=ReadinessResponse, tags=["system"])
def ready(request: Request, response: Response) -> ReadinessResponse:
    service = get_system_service(request)
    is_ready, checks = service.readiness()
    if not is_ready:
        response.status_code = 503
    return ReadinessResponse(
        status="ready" if is_ready else "not_ready",
        service=service.settings.service_name,
        version=service.settings.app_version,
        checks=checks,
        request_id=request.state.request_id,
    )


@router.get("/api/v1/meta", response_model=MetaResponse, tags=["system"])
def meta(request: Request) -> MetaResponse:
    return MetaResponse(**get_system_service(request).meta())
