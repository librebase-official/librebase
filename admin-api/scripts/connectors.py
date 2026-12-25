"""OSS connector framework — shared types, errors, audit, approval hashing (Batch 1)."""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Mapping

_SECRET_KEY_RE = re.compile(
    r"(password|secret|token|credential|api[_-]?key|access[_-]?key|private[_-]?key)",
    re.IGNORECASE,
)


class ConnectorError(Exception):
    """Structured connector failure surfaced to HTTP/MCP callers."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "connector_error",
        hint: str | None = None,
        retryable: bool = False,
        status: int = 400,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.hint = hint
        self.retryable = retryable
        self.status = status

    def to_response(self) -> dict[str, Any]:
        body: dict[str, Any] = {
            "error": str(self),
            "code": self.code,
            "retryable": self.retryable,
        }
        if self.hint:
            body["hint"] = self.hint
        return body


def connector_error_from_unknown(exc: BaseException) -> ConnectorError:
    return ConnectorError(
        str(exc),
        code="internal_error",
        hint="Retry once; contact support if it persists.",
        retryable=True,
        status=500,
    )


def redact_payload(value: Any) -> Any:
    """Remove credential-shaped keys before persisting audit payloads."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            if _SECRET_KEY_RE.search(str(k)):
                out[k] = "[redacted]"
            else:
                out[k] = redact_payload(v)
        return out
    if isinstance(value, list):
        return [redact_payload(v) for v in value]
    return value


def canonical_json(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def write_payload_hash(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json(payload).encode()).hexdigest()


def write_approval_payload(
    *,
    connector_kind: str,
    operation: str,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    return {
        "connectorKind": connector_kind,
        "operation": operation,
        "payload": redact_payload(dict(payload)),
    }


def append_connector_audit(
    db: Any,
    *,
    log_id: str,
    org_id: str,
    connector_kind: str,
    direction: str,
    action: str,
    created_at: str,
    connector_id: str | None = None,
    actor_id: str | None = None,
    payload: Mapping[str, Any] | None = None,
    payload_hash: str | None = None,
    approval_id: str | None = None,
    result_code: str | None = None,
    result_hint: str | None = None,
    result_retryable: bool | None = None,
) -> None:
    payload_json = None
    if payload is not None:
        payload_json = canonical_json(redact_payload(dict(payload)))
    db.execute(
        "INSERT INTO connector_audit_log "
        "(id, org_id, connector_id, connector_kind, direction, action, actor_id, "
        "payload_json, payload_hash, approval_id, result_code, result_hint, "
        "result_retryable, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            log_id,
            org_id,
            connector_id,
            connector_kind,
            direction,
            action,
            actor_id,
            payload_json,
            payload_hash,
            approval_id,
            result_code,
            result_hint,
            1 if result_retryable else 0 if result_retryable is not None else None,
            created_at,
        ),
    )