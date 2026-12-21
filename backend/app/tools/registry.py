from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from backend.app.tools.provider import RunDataProvider
from backend.app.tools.schemas import (
    CompareRunsInput,
    GetLogsInput,
    GetRunInput,
    GetTrialInput,
)

ToolHandler = Callable[[RunDataProvider, int, BaseModel], dict[str, Any]]


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    input_model: type[BaseModel]
    read_only: bool
    required_scopes: tuple[str, ...]
    timeout_seconds: float
    handler: ToolHandler


def _get_run(provider: RunDataProvider, project_id: int, payload: BaseModel) -> dict[str, Any]:
    return provider.get_run(project_id=project_id, run_id=payload.run_id)


def _get_trial(provider: RunDataProvider, project_id: int, payload: BaseModel) -> dict[str, Any]:
    return provider.get_trial(project_id=project_id, run_id=payload.run_id, trial_id=payload.trial_id)


def _get_logs(provider: RunDataProvider, project_id: int, payload: BaseModel) -> dict[str, Any]:
    return provider.get_logs(project_id=project_id, run_id=payload.run_id, limit=payload.limit)


def _compare_runs(provider: RunDataProvider, project_id: int, payload: BaseModel) -> dict[str, Any]:
    return provider.compare_runs(
        project_id=project_id,
        base_run_id=payload.base_run_id,
        candidate_run_id=payload.candidate_run_id,
    )


class ToolRegistry:
    def __init__(self, definitions: list[ToolDefinition] | None = None) -> None:
        self._definitions = {item.name: item for item in definitions or default_tool_definitions()}

    def get(self, name: str) -> ToolDefinition | None:
        return self._definitions.get(name)

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._definitions))


def default_tool_definitions() -> list[ToolDefinition]:
    return [
        ToolDefinition("get_run", "读取 Run 元数据", GetRunInput, True, ("run:read",), 2.0, _get_run),
        ToolDefinition("get_trial", "读取 Trial 状态", GetTrialInput, True, ("trial:read",), 2.0, _get_trial),
        ToolDefinition("get_logs", "读取 Run 日志摘要", GetLogsInput, True, ("logs:read",), 3.0, _get_logs),
        ToolDefinition("compare_runs", "比较两个 Run 的差异", CompareRunsInput, True, ("run:read",), 3.0, _compare_runs),
    ]
