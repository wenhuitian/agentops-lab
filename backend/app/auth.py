import hashlib
import hmac
from dataclasses import dataclass

from fastapi import HTTPException, Request


@dataclass(frozen=True)
class Principal:
    subject: str


def _configured_api_keys(raw: str) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for item in raw.split(","):
        item = item.strip()
        if not item or ":" not in item:
            continue
        subject, secret = item.split(":", 1)
        if subject.strip() and secret:
            pairs.append((subject.strip(), secret))
    return pairs


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status_code=401,
        detail=message,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_principal(request: Request) -> Principal:
    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise _unauthorized("需要 Authorization: Bearer <api-key>")

    token_digest = hashlib.sha256(token.encode("utf-8")).digest()
    for subject, configured_secret in _configured_api_keys(request.app.state.settings.auth_api_keys):
        configured_digest = hashlib.sha256(configured_secret.encode("utf-8")).digest()
        if hmac.compare_digest(token_digest, configured_digest):
            return Principal(subject=subject)
    raise _unauthorized("API Key 无效或已失效")
