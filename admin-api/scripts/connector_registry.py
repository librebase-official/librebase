"""Pluggable OSS connector registry and MCP tool catalog (Batch 1 — adapters stubbed for Batch 2)."""
from __future__ import annotations

import json
from typing import Any, Callable, Mapping, Protocol

from connectors import ConnectorError

HttpJsonFn = Callable[[str, str, dict[str, str], bytes | None], dict[str, Any]]
_http_json: HttpJsonFn | None = None

# Issue refs: #69 DATEV, #70 M365, #71 Assfinet, #72 Personio, #73 GxP eQMS/DMS, #74 TMS/WMS
CONNECTOR_KINDS = frozenset(
    {"datev", "m365", "assfinet", "personio", "gxp_eqms", "tms_wms"}
)

CONNECTOR_LABELS: dict[str, str] = {
    "datev": "DATEV",
    "m365": "Microsoft 365",
    "assfinet": "Assfinet",
    "personio": "Personio",
    "gxp_eqms": "GxP eQMS/DMS",
    "tms_wms": "TMS/WMS intake",
}


class ConnectorAdapter(Protocol):
    kind: str

    def test_connection(
        self,
        config: Mapping[str, Any],
        credentials_plain: str | None,
    ) -> dict[str, Any]:
        ...

    def read(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        query: Mapping[str, Any],
    ) -> dict[str, Any]:
        ...

    def write(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        operation: str,
        payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        ...


class StubConnectorAdapter:
    """Batch 1 placeholder — Batch 2 replaces per-kind adapters."""

    def __init__(self, kind: str) -> None:
        self.kind = kind

    def test_connection(
        self,
        config: Mapping[str, Any],
        credentials_plain: str | None,
    ) -> dict[str, Any]:
        return {
            "ok": True,
            "connectorKind": self.kind,
            "message": "stub test ok (adapter ships in Batch 2)",
            "configKeys": sorted(config.keys()),
            "credentialsPresent": bool(credentials_plain),
        }

    def read(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        query: Mapping[str, Any],
    ) -> dict[str, Any]:
        return {
            "connectorKind": self.kind,
            "mode": "read_stub",
            "query": dict(query),
            "configKeys": sorted(config.keys()),
            "credentialsPresent": bool(credentials_plain),
        }

    def write(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        operation: str,
        payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        return {
            "connectorKind": self.kind,
            "mode": "write_stub",
            "operation": operation,
            "payload": dict(payload),
            "externalRef": f"stub-{self.kind}-{operation}",
        }


_ADAPTERS: dict[str, ConnectorAdapter] = {
    kind: StubConnectorAdapter(kind) for kind in CONNECTOR_KINDS
}


def get_connector_adapter(kind: str) -> ConnectorAdapter:
    adapter = _ADAPTERS.get(kind)
    if not adapter:
        raise ConnectorError(
            f"unknown connector kind: {kind}",
            code="unknown_connector",
            hint=f"Use one of: {sorted(CONNECTOR_KINDS)}",
            status=400,
        )
    return adapter


def parse_config(raw: Any) -> dict[str, Any]:
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return dict(raw)
    if isinstance(raw, str):
        if not raw.strip():
            return {}
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ConnectorError(
                "config must be a JSON object",
                code="invalid_config",
                status=400,
            ) from exc
        if not isinstance(parsed, dict):
            raise ConnectorError("config must be a JSON object", code="invalid_config", status=400)
        return parsed
    raise ConnectorError("config must be a JSON object", code="invalid_config", status=400)


def mcp_tools_for_connector_kind(kind: str) -> list[dict[str, Any]]:
    label = CONNECTOR_LABELS.get(kind, kind)
    return [
        {
            "name": f"{kind}_read",
            "description": f"Read/query {label} (org connector must be active). Audited.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "object", "description": "Connector-specific read parameters"},
                },
            },
            "_connectorKind": kind,
        },
        {
            "name": f"{kind}_write_prepare",
            "description": (
                f"Prepare an audited write to {label}; creates an approval record. "
                "Execute only after human approval."
            ),
            "inputSchema": {
                "type": "object",
                "required": ["botId", "operation", "payload"],
                "properties": {
                    "botId": {"type": "string"},
                    "operation": {"type": "string"},
                    "payload": {"type": "object"},
                },
            },
            "_connectorKind": kind,
        },
        {
            "name": f"{kind}_write_execute",
            "description": (
                f"Execute an approved {label} write draft (mutating). "
                "Requires approval hash match."
            ),
            "inputSchema": {
                "type": "object",
                "required": ["botId", "draftId"],
                "properties": {
                    "botId": {"type": "string"},
                    "draftId": {"type": "string"},
                },
            },
            "_connectorKind": kind,
        },
    ]


def all_connector_mcp_tools_for_kinds(kinds: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for kind in sorted(kinds):
        if kind not in CONNECTOR_KINDS:
            continue
        out.extend(mcp_tools_for_connector_kind(kind))
    return out


def strip_connector_mcp_internals(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for tool in tools:
        item = {k: v for k, v in tool.items() if not k.startswith("_")}
        cleaned.append(item)
    return cleaned