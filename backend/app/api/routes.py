import json
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.app.auth import Principal, get_current_principal
from backend.app.db.session import get_db_session
from backend.app.errors import AppError
from backend.app.schemas.diagnosis import DiagnosisRequest
from backend.app.schemas.project import ProjectResponse, RunResponse
from backend.app.schemas.system import HealthResponse, MetaResponse, ReadinessResponse
from backend.app.services.project import ProjectService
from backend.app.services.system import SystemService

router = APIRouter()


def get_system_service(request: Request) -> SystemService:
    return request.app.state.system_service


def get_diagnosis_service(request: Request):  # type: ignore[no-untyped-def]
    return request.app.state.diagnosis_service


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


project_service = ProjectService()


@router.get("/api/v1/projects", response_model=list[ProjectResponse], tags=["projects"])
def list_projects(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[Session, Depends(get_db_session)],
) -> list[ProjectResponse]:
    del request
    return [ProjectResponse(**item) for item in project_service.list_projects(session, principal)]


@router.get("/api/v1/projects/{project_id}", response_model=ProjectResponse, tags=["projects"])
def get_project(
    project_id: int,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[Session, Depends(get_db_session)],
) -> ProjectResponse:
    return ProjectResponse(**project_service.get_project(session, project_id, principal))


@router.get("/api/v1/projects/{project_id}/runs", response_model=list[RunResponse], tags=["projects"])
def list_project_runs(
    project_id: int,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[Session, Depends(get_db_session)],
) -> list[RunResponse]:
    return [
        RunResponse(**item)
        for item in project_service.list_runs(session, project_id, principal)
    ]



def _sse(event: str, data: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post(
    "/api/v1/projects/{project_id}/diagnosis/stream",
    response_class=StreamingResponse,
    tags=["diagnosis"],
)
def stream_diagnosis(
    project_id: int,
    payload: DiagnosisRequest,
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[Session, Depends(get_db_session)],
) -> StreamingResponse:
    service = get_diagnosis_service(request)
    service.ensure_run_access(session, project_id, payload.run_id, principal)
    request_id = request.state.request_id

    def events() -> Iterator[str]:
        yield _sse(
            "start",
            {
                "request_id": request_id,
                "project_id": project_id,
                "run_id": payload.run_id,
                "prompt_version": payload.prompt_version,
            },
        )
        try:
            result, model_response, prompt_version = service.diagnose(
                session=session,
                project_id=project_id,
                run_id=payload.run_id,
                principal=principal,
                question=payload.question,
                prompt_version=payload.prompt_version,
            )
            metadata = service.response_metadata(model_response, prompt_version)
            yield _sse("model.output", {"provider": metadata["provider"], "model": metadata["model"]})
            yield _sse("result", {"result": result.model_dump(), "model": metadata})
            yield _sse("done", {"status": "completed"})
        except AppError as exc:
            yield _sse("error", {"code": exc.code, "message": exc.message})
            yield _sse("done", {"status": "failed"})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
