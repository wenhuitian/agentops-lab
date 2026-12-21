from __future__ import annotations


class ToolExecutionError(RuntimeError):
    """Stable, user-safe error emitted by the Tool Gateway."""

    def __init__(self, code: str, message: str, *, details: object | None = None) -> None:
        self.code = code
        self.message = message
        self.details = details
        super().__init__(message)


TOOL_ERROR_CODES = {
    "TOOL_NOT_FOUND",
    "TOOL_NOT_ALLOWED",
    "TOOL_INVALID_ARGUMENTS",
    "TOOL_FORBIDDEN",
    "TOOL_TIMEOUT",
    "TOOL_PROVIDER_UNAVAILABLE",
    "TOOL_PROVIDER_INVALID_RESPONSE",
    "TOOL_EXECUTION_FAILED",
}
