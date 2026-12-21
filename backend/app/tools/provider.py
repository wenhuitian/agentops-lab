from __future__ import annotations

from typing import Any, Protocol


class RunDataProviderError(RuntimeError):
    """Base class for data-source failures."""


class RunDataProviderUnavailable(RunDataProviderError):
    pass


class RunDataProviderInvalidResponse(RunDataProviderError):
    pass


class RunDataProvider(Protocol):
    name: str
    def get_run(self, *, project_id: int, run_id: int) -> dict[str, Any]: ...
    def get_trial(self, *, project_id: int, run_id: int, trial_id: int) -> dict[str, Any]: ...
    def get_logs(self, *, project_id: int, run_id: int, limit: int) -> dict[str, Any]: ...
    def compare_runs(self, *, project_id: int, base_run_id: int, candidate_run_id: int) -> dict[str, Any]: ...
