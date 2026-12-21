from __future__ import annotations

import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EvidenceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1, max_length=160)
    quote: str = Field(min_length=1, max_length=2000)
    relevance: str = Field(min_length=1, max_length=500)


class DiagnosisResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["diagnosis.v1"]
    status: Literal["diagnosed", "needs_more_evidence", "refused"]
    summary: str = Field(min_length=1, max_length=1000)
    root_cause: str | None = Field(default=None, max_length=300)
    confidence: float = Field(ge=0, le=1)
    evidence: list[EvidenceItem] = Field(default_factory=list, max_length=20)
    next_actions: list[str] = Field(default_factory=list, max_length=10)
    refusal_reason: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_refusal(self) -> DiagnosisResult:
        if self.status == "refused" and not self.refusal_reason:
            raise ValueError("refused result requires refusal_reason")
        if self.status == "diagnosed" and not self.root_cause:
            raise ValueError("diagnosed result requires root_cause")
        return self


class StructuredOutputError(ValueError):
    """Raw model output cannot be trusted as a DiagnosisResult."""


def _strip_code_fence(raw_text: str) -> str:
    text = raw_text.strip()
    match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else text


def parse_diagnosis(raw_text: str) -> DiagnosisResult:
    try:
        payload = json.loads(_strip_code_fence(raw_text))
    except json.JSONDecodeError as exc:
        raise StructuredOutputError("模型输出不是合法 JSON") from exc
    try:
        return DiagnosisResult.model_validate(payload)
    except ValueError as exc:
        raise StructuredOutputError("模型输出不符合 diagnosis.v1 契约") from exc
