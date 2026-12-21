from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from backend.app.tools.provider import (
    RunDataProviderInvalidResponse,
    RunDataProviderUnavailable,
)


class HttpRunDataProvider:
    """HTTP contract adapter; not connected to a real Benchflow instance in Day 6."""

    name = "http"

    def __init__(self, base_url: str, *, timeout_seconds: float = 5.0, opener: Callable[..., Any] | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._opener = opener or urllib.request.urlopen

    def _get(self, path: str) -> dict[str, Any]:
        request = urllib.request.Request(f"{self.base_url}{path}", headers={"Accept": "application/json"})
        try:
            response = self._opener(request, timeout=self.timeout_seconds)
            raw = response.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise RunDataProviderUnavailable("HTTP data provider unavailable") from exc
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RunDataProviderInvalidResponse("HTTP provider returned invalid JSON") from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), dict):
            raise RunDataProviderInvalidResponse("HTTP provider response must contain object data")
        return payload["data"]

    def get_run(self, *, project_id: int, run_id: int) -> dict[str, Any]:
        return self._get(f"/projects/{project_id}/runs/{run_id}")

    def get_trial(self, *, project_id: int, run_id: int, trial_id: int) -> dict[str, Any]:
        return self._get(f"/projects/{project_id}/runs/{run_id}/trials/{trial_id}")

    def get_logs(self, *, project_id: int, run_id: int, limit: int) -> dict[str, Any]:
        return self._get(f"/projects/{project_id}/runs/{run_id}/logs?limit={limit}")

    def compare_runs(self, *, project_id: int, base_run_id: int, candidate_run_id: int) -> dict[str, Any]:
        return self._get(f"/projects/{project_id}/runs/compare?base_run_id={base_run_id}&candidate_run_id={candidate_run_id}")
