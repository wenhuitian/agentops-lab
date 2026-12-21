from __future__ import annotations

from typing import Any

SENSITIVE_KEYS = ("token", "secret", "password", "api_key", "authorization", "cookie")


def redact_mapping(value: dict[str, Any]) -> dict[str, Any]:
    return {key: "[REDACTED]" if any(part in key.lower() for part in SENSITIVE_KEYS) else item for key, item in value.items()}
