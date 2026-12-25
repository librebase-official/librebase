"""Admin API business logic for OSS connector routes (Batch 1)."""
from __future__ import annotations

import json
from typing import Any, Callable, Mapping

from connector_registry import (
    CONNECTOR_KINDS,
    CONNECTOR_LABELS,
    get_connector_adapter,
    parse_config,
)
from connectors import (
    ConnectorError,
    append_connector_audit,
    connector_error_from_unknown,
    redact_payload,
    write_approval_payload,
    write_payload_hash,
)

NewIdFn = Callable[[str], str]
UtcNowFn = Callable[[], str]
HashFn = Callable[[Mapping[str, Any]], str]
KmsSealFn = Callable[[str, str], tuple[str, str]]
KmsUnsealFn = Callable[[str, str], str]


def row_org_connector(row: Mapping[str, Any]) -> dict[str, Any]:
    config: dict[str, Any] = {}
    raw = row["config_json"] if "config_json" in row.keys() else "{}"
    if raw:
        try:
            parsed = json.loads(str(raw))
            if isinstance(parsed, dict):
                config = parsed
        except json.JSONDecodeError:
            pass
    return {
        "id": row["id"],
        "orgId": row["org_id"],
        "connectorKind": row["connector_kind"],
        "label": row["label"] if "label" in row.keys() else None,
        "status": row["status"],
        "config": config,
        "connectedAt": row["connected_at"] if "connected_at" in row.keys() else None,
        "disconnectedAt": row["disconnected_at"] if "disconnected_at" in row.keys() else None,
        "lastTestAt": row["last_test_at"] if "last_test_at" in row.keys() else None,
        "lastTestOk": bool(row["last_test_ok"]) if row["last_test_ok"] is not None else None,
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def row_connector_write_draft(row: Mapping[str, Any], approval: Mapping[str, Any] | None) -> dict[str, Any]:
    try:
        payload = json.loads(row["payload_json"])
    except json.JSONDecodeError:
        payload = {}
    out = {
        "id": row["id"],
        "orgId": row["org_id"],
        "botId": row["bot_id"],
        "connectorKind": row["connector_kind"],
        "connectorId": row["connector_id"],
        "operation": row["operation"],
        "payload": payload,
        "contentHash": row["content_hash"],
        "approvalId": row["approval_id"],
        "status": row["status"],
        "executedAt": row["executed_at"] if "executed_at" in row.keys() else None,
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
        "createdBy": row["created_by"] if "created_by" in row.keys() else None,
    }
    if approval is not None:
        out["approvalState"] = approval["state"]
    return out


def list_connectors(db: Any, org_id: str) -> list[dict[str, Any]]:
    rows = db.fetchall(
        "SELECT * FROM org_connectors WHERE org_id = ? ORDER BY connector_kind",
        (org_id,),
    )
    return [row_org_connector(r) for r in rows]


def list_active_connector_kinds(db: Any, org_id: str) -> list[str]:
    rows = db.fetchall(
        "SELECT connector_kind FROM org_connectors WHERE org_id = ? AND status = 'active' ORDER BY connector_kind",
        (org_id,),
    )
    return [str(r["connector_kind"]) for r in rows]


def _load_active_connector(db: Any, org_id: str, kind: str) -> Any:
    row = db.fetchone(
        "SELECT * FROM org_connectors WHERE org_id = ? AND connector_kind = ? AND status = 'active'",
        (org_id, kind),
    )
    if not row:
        raise ConnectorError(
            f"connector {kind} is not connected",
            code="connector_not_connected",
            hint="Org admin must connect this connector first.",
            status=404,
        )
    return row


def _unseal_credentials(
    row: Mapping[str, Any],
    kms_unseal: KmsUnsealFn | None,
) -> str | None:
    enc = row["credentials_enc"] if "credentials_enc" in row.keys() else None
    key_id = row["kms_key_id"] if "kms_key_id" in row.keys() else None
    if not enc or not key_id:
        return None
    if not kms_unseal:
        raise ConnectorError(
            "KMS not configured",
            code="kms_unavailable",
            hint="Set LIBREBASE_KMS_URL for credential unseal.",
            retryable=True,
            status=503,
        )
    try:
        return kms_unseal(str(key_id), str(enc))
    except RuntimeError as exc:
        raise ConnectorError(
            str(exc),
            code="kms_unseal_failed",
            retryable=True,
            status=502,
        ) from exc


def connect_connector(
    db: Any,
    org_id: str,
    body: dict[str, Any],
    utc_now: UtcNowFn,
    new_id: NewIdFn,
    kms_configured: Callable[[], bool],
    kms_seal: KmsSealFn,
    actor_id: str | None,
) -> tuple[int, dict[str, Any]]:
    kind = str(body.get("connectorKind", body.get("connector_kind", ""))).strip().lower()
    if kind not in CONNECTOR_KINDS:
        return 400, ConnectorError(
            f"connectorKind must be one of {sorted(CONNECTOR_KINDS)}",
            code="invalid_connector_kind",
            status=400,
        ).to_response()
    label = body.get("label")
    if label is not None:
        label = str(label).strip() or None
    config = parse_config(body.get("config"))
    credentials = body.get("credentials")
    credentials_enc = None
    kms_key_id = None
    if credentials is not None:
        if not kms_configured():
            return 503, ConnectorError(
                "KMS not configured (set LIBREBASE_KMS_URL)",
                code="kms_unavailable",
                retryable=True,
                status=503,
            ).to_response()
        try:
            cred_json = json.dumps(credentials, separators=(",", ":"))
        except (TypeError, ValueError):
            return 400, ConnectorError(
                "credentials must be JSON-serializable",
                code="invalid_credentials",
                status=400,
            ).to_response()
        try:
            credentials_enc, kms_key_id = kms_seal(org_id, cred_json)
        except RuntimeError as exc:
            return 502, ConnectorError(str(exc), code="kms_seal_failed", retryable=True, status=502).to_response()

    now = utc_now()
    existing = db.fetchone(
        "SELECT id FROM org_connectors WHERE org_id = ? AND connector_kind = ?",
        (org_id, kind),
    )
    config_json = json.dumps(config, separators=(",", ":"))
    if existing:
        if credentials_enc:
            db.execute(
                "UPDATE org_connectors SET label = ?, status = 'active', config_json = ?, "
                "credentials_enc = ?, kms_key_id = ?, connected_at = ?, disconnected_at = NULL, "
                "updated_at = ? WHERE org_id = ? AND connector_kind = ?",
                (label, config_json, credentials_enc, kms_key_id, now, now, org_id, kind),
            )
        else:
            db.execute(
                "UPDATE org_connectors SET label = ?, status = 'active', config_json = ?, "
                "connected_at = ?, disconnected_at = NULL, updated_at = ? "
                "WHERE org_id = ? AND connector_kind = ?",
                (label, config_json, now, now, org_id, kind),
            )
    else:
        row_id = new_id("ocon")
        db.execute(
            "INSERT INTO org_connectors "
            "(id, org_id, connector_kind, label, status, config_json, credentials_enc, kms_key_id, "
            "connected_at, disconnected_at, last_test_at, last_test_ok, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, 'active', ?, ?, ?, ?, NULL, NULL, NULL, ?, ?)",
            (
                row_id,
                org_id,
                kind,
                label,
                config_json,
                credentials_enc,
                kms_key_id,
                now,
                now,
                now,
            ),
        )
    row = db.fetchone(
        "SELECT * FROM org_connectors WHERE org_id = ? AND connector_kind = ?",
        (org_id, kind),
    )
    append_connector_audit(
        db,
        log_id=new_id("caud"),
        org_id=org_id,
        connector_id=row["id"],
        connector_kind=kind,
        direction="admin",
        action="connect",
        actor_id=actor_id,
        payload={"config": config, "label": label},
        result_code="ok",
        created_at=now,
    )
    return 200, row_org_connector(row)


def disconnect_connector(
    db: Any,
    org_id: str,
    kind: str,
    utc_now: UtcNowFn,
    new_id: NewIdFn,
    actor_id: str | None,
) -> tuple[int, dict[str, Any]]:
    kind = kind.strip().lower()
    row = db.fetchone(
        "SELECT * FROM org_connectors WHERE org_id = ? AND connector_kind = ?",
        (org_id, kind),
    )
    if not row:
        return 404, ConnectorError(
            "connector not found",
            code="connector_not_found",
            status=404,
        ).to_response()
    now = utc_now()
    db.execute(
        "UPDATE org_connectors SET status = 'disconnected', disconnected_at = ?, updated_at = ? "
        "WHERE id = ?",
        (now, now, row["id"]),
    )
    updated = db.fetchone("SELECT * FROM org_connectors WHERE id = ?", (row["id"],))
    append_connector_audit(
        db,
        log_id=new_id("caud"),
        org_id=org_id,
        connector_id=row["id"],
        connector_kind=kind,
        direction="admin",
        action="disconnect",
        actor_id=actor_id,
        result_code="ok",
        created_at=now,
    )
    return 200, row_org_connector(updated)


def test_connector(
    db: Any,
    org_id: str,
    kind: str,
    utc_now: UtcNowFn,
    new_id: NewIdFn,
    kms_unseal: KmsUnsealFn,
    actor_id: str | None,
) -> tuple[int, dict[str, Any]]:
    kind = kind.strip().lower()
    try:
        row = _load_active_connector(db, org_id, kind)
    except ConnectorError as exc:
        return exc.status, exc.to_response()
    config = parse_config(row["config_json"])
    try:
        cred_plain = _unseal_credentials(row, kms_unseal)
        adapter = get_connector_adapter(kind)
        result = adapter.test_connection(config, cred_plain)
    except ConnectorError as exc:
        now = utc_now()
        db.execute(
            "UPDATE org_connectors SET last_test_at = ?, last_test_ok = 0, updated_at = ? WHERE id = ?",
            (now, now, row["id"]),
        )
        append_connector_audit(
            db,
            log_id=new_id("caud"),
            org_id=org_id,
            connector_id=row["id"],
            connector_kind=kind,
            direction="admin",
            action="test",
            actor_id=actor_id,
            result_code=exc.code,
            result_hint=exc.hint,
            result_retryable=exc.retryable,
            created_at=now,
        )
        return exc.status, exc.to_response()
    except Exception as exc:  # noqa: BLE001
        err = connector_error_from_unknown(exc)
        return err.status, err.to_response()

    now = utc_now()
    db.execute(
        "UPDATE org_connectors SET last_test_at = ?, last_test_ok = 1, status = 'active', updated_at = ? "
        "WHERE id = ?",
        (now, now, row["id"]),
    )
    append_connector_audit(
        db,
        log_id=new_id("caud"),
        org_id=org_id,
        connector_id=row["id"],
        connector_kind=kind,
        direction="admin",
        action="test",
        actor_id=actor_id,
        result_code="ok",
        payload=result,
        created_at=now,
    )
    return 200, {"ok": True, "connectorKind": kind, "result": result}


def connector_read(
    db: Any,
    org_id: str,
    kind: str,
    query: dict[str, Any],
    utc_now: UtcNowFn,
    new_id: NewIdFn,
    kms_unseal: KmsUnsealFn,
    actor_id: str | None,
) -> tuple[int, dict[str, Any]]:
    kind = kind.strip().lower()
    try:
        row = _load_active_connector(db, org_id, kind)
        config = parse_config(row["config_json"])
        cred_plain = _unseal_credentials(row, kms_unseal)
        adapter = get_connector_adapter(kind)
        result = adapter.read(config=config, credentials_plain=cred_plain, query=query)
    except ConnectorError as exc:
        append_connector_audit(
            db,
            log_id=new_id("caud"),
            org_id=org_id,
            connector_kind=kind,
            direction="read",
            action="read",
            actor_id=actor_id,
            payload=redact_payload(query),
            result_code=exc.code,
            result_hint=exc.hint,
            result_retryable=exc.retryable,
            created_at=utc_now(),
        )
        return exc.status, exc.to_response()
    except Exception as exc:  # noqa: BLE001
        err = connector_error_from_unknown(exc)
        return err.status, err.to_response()

    now = utc_now()
    append_connector_audit(
        db,
        log_id=new_id("caud"),
        org_id=org_id,
        connector_id=row["id"],
        connector_kind=kind,
        direction="read",
        action="read",
        actor_id=actor_id,
        payload=redact_payload(query),
        result_code="ok",
        created_at=now,
    )
    return 200, result


def prepare_connector_write(
    db: Any,
    org_id: str,
    bot_id: str,
    kind: str,
    body: dict[str, Any],
    created_by: str,
    utc_now: UtcNowFn,
    new_id: NewIdFn,
    approval_payload_hash: HashFn,
) -> tuple[int, dict[str, Any]]:
    kind = kind.strip().lower()
    try:
        row = _load_active_connector(db, org_id, kind)
    except ConnectorError as exc:
        return exc.status, exc.to_response()
    operation = str(body.get("operation", "")).strip()
    if not operation:
        return 400, ConnectorError(
            "operation required",
            code="missing_operation",
            status=400,
        ).to_response()
    payload = body.get("payload") or {}
    if not isinstance(payload, dict):
        return 400, ConnectorError(
            "payload must be an object",
            code="invalid_payload",
            status=400,
        ).to_response()
    approval_payload = write_approval_payload(
        connector_kind=kind,
        operation=operation,
        payload=payload,
    )
    content_hash = write_payload_hash(approval_payload)
    phash = approval_payload_hash(approval_payload)
    now = utc_now()
    draft_id = new_id("cwd")
    approval_id = new_id("apr")
    payload_json = json.dumps(approval_payload, sort_keys=True, separators=(",", ":"))
    db.execute(
        "INSERT INTO approvals "
        "(id, org_id, bot_id, tool_name, payload_json, payload_hash, state, "
        "created_at, resolved_at, resolved_by, requested_by) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?)",
        (
            approval_id,
            org_id,
            bot_id,
            f"connector.{kind}.write",
            payload_json,
            phash,
            "pending",
            now,
            created_by,
        ),
    )
    db.execute(
        "INSERT INTO connector_write_drafts "
        "(id, org_id, bot_id, connector_kind, connector_id, operation, payload_json, "
        "content_hash, approval_id, status, executed_at, created_at, updated_at, created_by) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', NULL, ?, ?, ?)",
        (
            draft_id,
            org_id,
            bot_id,
            kind,
            row["id"],
            operation,
            json.dumps(redact_payload(payload), separators=(",", ":")),
            content_hash,
            approval_id,
            now,
            now,
            created_by,
        ),
    )
    draft_row = db.fetchone("SELECT * FROM connector_write_drafts WHERE id = ?", (draft_id,))
    approval = db.fetchone("SELECT * FROM approvals WHERE id = ?", (approval_id,))
    append_connector_audit(
        db,
        log_id=new_id("caud"),
        org_id=org_id,
        connector_id=row["id"],
        connector_kind=kind,
        direction="write",
        action="write_prepare",
        actor_id=created_by,
        payload=approval_payload,
        payload_hash=phash,
        approval_id=approval_id,
        result_code="ok",
        created_at=now,
    )
    return 201, row_connector_write_draft(draft_row, approval)


def execute_connector_write(
    db: Any,
    org_id: str,
    bot_id: str,
    draft_id: str,
    executed_by: str,
    utc_now: UtcNowFn,
    new_id: NewIdFn,
    approval_payload_hash: HashFn,
    kms_unseal: KmsUnsealFn,
) -> tuple[int, dict[str, Any]]:
    draft = db.fetchone(
        "SELECT * FROM connector_write_drafts WHERE org_id = ? AND bot_id = ? AND id = ?",
        (org_id, bot_id, draft_id),
    )
    if not draft:
        return 404, ConnectorError("write draft not found", code="draft_not_found", status=404).to_response()
    if draft["status"] == "executed":
        return 200, {
            "idempotent": True,
            "draftId": draft_id,
            "status": "executed",
            "executedAt": draft["executed_at"],
        }
    approval = db.fetchone("SELECT * FROM approvals WHERE id = ?", (draft["approval_id"],))
    if not approval:
        return 409, ConnectorError("approval missing", code="approval_missing", status=409).to_response()
    if approval["state"] != "approved":
        return 403, {
            **ConnectorError(
                "write draft not approved",
                code="not_approved",
                hint="Approve the linked approval in Studio or via API.",
                status=403,
            ).to_response(),
            "state": approval["state"],
        }
    try:
        payload = json.loads(draft["payload_json"])
    except json.JSONDecodeError:
        payload = {}
    approval_payload = write_approval_payload(
        connector_kind=draft["connector_kind"],
        operation=draft["operation"],
        payload=payload if isinstance(payload, dict) else {},
    )
    phash = approval_payload_hash(approval_payload)
    if phash != approval["payload_hash"] or write_payload_hash(approval_payload) != draft["content_hash"]:
        return 409, ConnectorError(
            "draft content changed since approval; re-approve required",
            code="approval_hash_mismatch",
            status=409,
        ).to_response()

    connector_row = db.fetchone("SELECT * FROM org_connectors WHERE id = ?", (draft["connector_id"],))
    if not connector_row or connector_row["status"] != "active":
        return 404, ConnectorError(
            "connector no longer active",
            code="connector_not_connected",
            status=404,
        ).to_response()

    kind = draft["connector_kind"]
    config = parse_config(connector_row["config_json"])
    try:
        cred_plain = _unseal_credentials(connector_row, kms_unseal)
        adapter = get_connector_adapter(kind)
        result = adapter.write(
            config=config,
            credentials_plain=cred_plain,
            operation=draft["operation"],
            payload=payload if isinstance(payload, dict) else {},
        )
    except ConnectorError as exc:
        append_connector_audit(
            db,
            log_id=new_id("caud"),
            org_id=org_id,
            connector_id=connector_row["id"],
            connector_kind=kind,
            direction="write",
            action="write_execute",
            actor_id=executed_by,
            approval_id=draft["approval_id"],
            result_code=exc.code,
            result_hint=exc.hint,
            result_retryable=exc.retryable,
            created_at=utc_now(),
        )
        return exc.status, exc.to_response()
    except Exception as exc:  # noqa: BLE001
        err = connector_error_from_unknown(exc)
        return err.status, err.to_response()

    now = utc_now()
    db.execute(
        "UPDATE connector_write_drafts SET status = 'executed', executed_at = ?, updated_at = ? WHERE id = ?",
        (now, now, draft_id),
    )
    append_connector_audit(
        db,
        log_id=new_id("caud"),
        org_id=org_id,
        connector_id=connector_row["id"],
        connector_kind=kind,
        direction="write",
        action="write_execute",
        actor_id=executed_by,
        approval_id=draft["approval_id"],
        payload=approval_payload,
        payload_hash=phash,
        result_code="ok",
        created_at=now,
    )
    return 200, {
        "draftId": draft_id,
        "connectorKind": kind,
        "operation": draft["operation"],
        "result": result,
        "idempotent": False,
    }


def connector_kind_label(kind: str) -> str:
    return CONNECTOR_LABELS.get(kind, kind)