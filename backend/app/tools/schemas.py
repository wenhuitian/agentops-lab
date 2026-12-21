from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GetRunInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: int = Field(gt=0)


class GetTrialInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: int = Field(gt=0)
    trial_id: int = Field(gt=0)


class GetLogsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: int = Field(gt=0)
    limit: int = Field(default=20, ge=1, le=100)


class CompareRunsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base_run_id: int = Field(gt=0)
    candidate_run_id: int = Field(gt=0)


class Evidence(BaseModel):
    source: str
    scope: str
    quote: str
    observed_at: str | None = None


class ToolResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: str
    status: str
    data: dict[str, Any]
    evidence: list[Evidence]
    provider: str
    trace_id: str


class ToolCallTrace(BaseModel):
    model_config = ConfigDict(extra="forbid")
    trace_id: str
    tool: str
    status: str
    duration_ms: float
    provider: str | None = None
    error_code: str | None = None
    arguments: dict[str, Any] = Field(default_factory=dict)
