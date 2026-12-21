from typing import Literal

from pydantic import BaseModel, Field

from backend.app.llm.schemas import DiagnosisResult


class DiagnosisRequest(BaseModel):
    run_id: int = Field(gt=0)
    question: str = Field(min_length=1, max_length=1000)
    prompt_version: str = Field(default="v1", pattern=r"^v[0-9]+$")


class DiagnosisResponse(BaseModel):
    result: DiagnosisResult
    model: dict[str, object]


class SseEnvelope(BaseModel):
    event: Literal["start", "model.output", "result", "error", "done"]
    data: dict[str, object]
