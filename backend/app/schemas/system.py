from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str


class ReadinessCheck(BaseModel):
    status: Literal["ok", "skipped", "error"]
    required: bool
    message: str


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    service: str
    version: str
    checks: dict[str, ReadinessCheck]
    request_id: str


class MetaResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project: str
    service: str
    version: str
    stage: str
    data_boundary: Literal["local-persistence-and-mock-model"]
    capabilities: list[str] = Field(default_factory=list)


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str
    details: object | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody
