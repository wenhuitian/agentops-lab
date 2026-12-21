from __future__ import annotations

import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from typing import Any

from pydantic import ValidationError

from backend.app.tools.audit import redact_mapping
from backend.app.tools.errors import ToolExecutionError
from backend.app.tools.provider import (
    RunDataProvider,
    RunDataProviderError,
    RunDataProviderInvalidResponse,
    RunDataProviderUnavailable,
)
from backend.app.tools.registry import ToolRegistry
from backend.app.tools.schemas import Evidence, ToolCallTrace, ToolResult


class ToolGateway:
    """The only supported execution boundary between an Agent and data tools."""

    def __init__(self, provider: RunDataProvider, registry: ToolRegistry | None = None, *, allowed_tools: set[str] | None = None) -> None:
        self.provider = provider
        self.registry = registry or ToolRegistry()
        self.allowed_tools = set(self.registry.names()) if allowed_tools is None else set(allowed_tools)
        self.audit_records: list[dict[str, Any]] = []

    def execute(
        self,
        name: str,
        arguments: dict[str, Any],
        *,
        principal_subject: str,
        project_id: int,
        run_id: int,
        allowed_project_id: int | None = None,
        allowed_run_id: int | None = None,
        granted_scopes: set[str] | None = None,
        trace_id: str | None = None,
    ) -> ToolResult:
        call_trace_id = trace_id or str(uuid.uuid4())
        started = time.perf_counter()
        definition = self.registry.get(name)
        if definition is None:
            raise self._error("TOOL_NOT_FOUND", f"工具不存在: {name}", name, call_trace_id, started, arguments)
        if name not in self.allowed_tools:
            raise self._error("TOOL_NOT_ALLOWED", f"工具未在 allowlist: {name}", name, call_trace_id, started, arguments)
        if not principal_subject:
            raise self._error("TOOL_FORBIDDEN", "缺少工具调用主体", name, call_trace_id, started, arguments)
        if allowed_project_id is not None and project_id != allowed_project_id:
            raise self._error("TOOL_FORBIDDEN", "工具调用超出项目授权范围", name, call_trace_id, started, arguments)
        if allowed_run_id is not None and run_id != allowed_run_id:
            raise self._error("TOOL_FORBIDDEN", "工具调用超出 Run 授权范围", name, call_trace_id, started, arguments)
        if granted_scopes is not None and not set(definition.required_scopes).issubset(granted_scopes):
            raise self._error("TOOL_FORBIDDEN", "工具调用缺少所需 scope", name, call_trace_id, started, arguments)
        try:
            parsed = definition.input_model.model_validate(arguments)
        except ValidationError as exc:
            raise self._error("TOOL_INVALID_ARGUMENTS", "工具参数校验失败", name, call_trace_id, started, arguments, details=exc.errors()) from exc
        self._record(name, call_trace_id, "started", started, arguments)
        executor = ThreadPoolExecutor(max_workers=1)
        future = executor.submit(definition.handler, self.provider, project_id, parsed)
        try:
            raw_data = future.result(timeout=definition.timeout_seconds)
        except FutureTimeoutError as exc:
            future.cancel()
            executor.shutdown(wait=False, cancel_futures=True)
            raise self._error("TOOL_TIMEOUT", "工具调用超时", name, call_trace_id, started, arguments) from exc
        except RunDataProviderUnavailable as exc:
            executor.shutdown(wait=False, cancel_futures=True)
            raise self._error("TOOL_PROVIDER_UNAVAILABLE", "工具数据源暂时不可用", name, call_trace_id, started, arguments) from exc
        except RunDataProviderInvalidResponse as exc:
            executor.shutdown(wait=False, cancel_futures=True)
            raise self._error("TOOL_PROVIDER_INVALID_RESPONSE", "工具数据源返回非法响应", name, call_trace_id, started, arguments) from exc
        except RunDataProviderError as exc:
            executor.shutdown(wait=False, cancel_futures=True)
            raise self._error("TOOL_EXECUTION_FAILED", "工具数据源执行失败", name, call_trace_id, started, arguments) from exc
        except Exception as exc:
            executor.shutdown(wait=False, cancel_futures=True)
            raise self._error("TOOL_EXECUTION_FAILED", "工具执行失败", name, call_trace_id, started, arguments) from exc
        else:
            executor.shutdown(wait=True, cancel_futures=True)
        if not isinstance(raw_data, dict):
            raise self._error("TOOL_PROVIDER_INVALID_RESPONSE", "工具返回值必须是对象", name, call_trace_id, started, arguments)
        evidence = [Evidence(source=str(raw_data.get("source", f"{self.provider.name}.{name}")), scope=f"project:{project_id}/run:{run_id}", quote=f"tool={name}; keys={','.join(sorted(raw_data.keys()))}")]
        self._record(name, call_trace_id, "ok", started, arguments, provider=self.provider.name)
        return ToolResult(tool=name, status="ok", data=raw_data, evidence=evidence, provider=self.provider.name, trace_id=call_trace_id)

    def _record(self, name: str, trace_id: str, status: str, started: float, arguments: dict[str, Any], *, provider: str | None = None, error_code: str | None = None) -> None:
        self.audit_records.append(ToolCallTrace(trace_id=trace_id, tool=name, status=status, duration_ms=round((time.perf_counter() - started) * 1000, 2), provider=provider, error_code=error_code, arguments=redact_mapping(arguments)).model_dump())

    def _error(self, code: str, message: str, name: str, trace_id: str, started: float, arguments: dict[str, Any], *, details: object | None = None) -> ToolExecutionError:
        self._record(name, trace_id, "error", started, arguments, error_code=code)
        return ToolExecutionError(code, message, details=details)
