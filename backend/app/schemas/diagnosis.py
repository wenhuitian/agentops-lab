from typing import Literal

from pydantic import BaseModel, Field

from backend.app.llm.schemas import DiagnosisResult


class DiagnosisRequest(BaseModel):
    run_id: int = Field(gt=0)
    question: str = Field(min_length=1, max_length=1000)
    prompt_version: str = Field(default="v1", pattern=r"^v[0-9]+$")
    thread_id: str | None = Field(default=None, min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    max_steps: int = Field(default=10, ge=1, le=20)
    token_budget: int = Field(default=4000, ge=1, le=100_000)
    timeout_seconds: float = Field(default=30.0, gt=0, le=300)
    include_trace: bool = False


class DiagnosisResponse(BaseModel):
    result: DiagnosisResult
    model: dict[str, object]


class SseEnvelope(BaseModel):
    event: Literal["start", "model.output", "result", "error", "done"]
    data: dict[str, object]


class ToolExecuteRequest(BaseModel):
    tool: str = Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    arguments: dict[str, object] = Field(default_factory=dict)
    trace_id: str | None = Field(default=None, min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
