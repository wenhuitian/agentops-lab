from __future__ import annotations

from typing import Any

from backend.app.tools.provider import RunDataProviderInvalidResponse


class MockRunDataProvider:
    """Deterministic, explicitly non-production run data source for local tests."""

    name = "mock"

    def get_run(self, *, project_id: int, run_id: int) -> dict[str, Any]:
        return {
            "run_id": run_id,
            "project_id": project_id,
            "run_key": f"mock-run-{run_id:03d}",
            "status": "completed",
            "scenario": "timeout" if run_id % 3 == 1 else "gateway" if run_id % 3 == 2 else "evaluator",
            "source": "mock.fixture",
        }

    def get_trial(self, *, project_id: int, run_id: int, trial_id: int) -> dict[str, Any]:
        return {
            "trial_id": trial_id,
            "run_id": run_id,
            "project_id": project_id,
            "status": "failed" if trial_id % 2 else "completed",
            "attempt": trial_id,
            "source": "mock.fixture",
        }

    def get_logs(self, *, project_id: int, run_id: int, limit: int) -> dict[str, Any]:
        scenario = self.get_run(project_id=project_id, run_id=run_id)["scenario"]
        messages = {
            "timeout": ["model request elapsed_ms=31000 timeout_seconds=30"],
            "gateway": ["gateway response status=503 upstream_unavailable"],
            "evaluator": ["evaluator error=invalid_judge_response trial=1"],
        }
        return {"run_id": run_id, "project_id": project_id, "entries": messages[scenario][:limit], "source": "mock.fixture"}

    def compare_runs(self, *, project_id: int, base_run_id: int, candidate_run_id: int) -> dict[str, Any]:
        if base_run_id == candidate_run_id:
            raise RunDataProviderInvalidResponse("比较两个不同的 Run 才有意义")
        return {
            "project_id": project_id,
            "base_run_id": base_run_id,
            "candidate_run_id": candidate_run_id,
            "differences": ["status", "latency_ms", "error_class"],
            "source": "mock.fixture",
        }
