"""Pluggable OSS connector registry and MCP tool catalog (Batch 2)."""
from __future__ import annotations

import json
from typing import Any, Mapping, Protocol

from connector_adapters import adapter_for_kind
from connector_mcp_catalog import (
    all_connector_mcp_tools_for_kinds,
    mcp_tools_for_connector_kind,
    strip_connector_mcp_internals,
)
from connectors import ConnectorError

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


def get_connector_adapter(kind: str) -> ConnectorAdapter:
    kind = kind.strip().lower()
    if kind not in CONNECTOR_KINDS:
        raise ConnectorError(
            f"unknown connector kind: {kind}",
            code="unknown_connector",
            hint=f"Use one of: {sorted(CONNECTOR_KINDS)}",
            status=400,
        )
    return adapter_for_kind(kind)  # type: ignore[return-value]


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


__all__ = [
    "CONNECTOR_KINDS",
    "CONNECTOR_LABELS",
    "ConnectorAdapter",
    "all_connector_mcp_tools_for_kinds",
    "get_connector_adapter",
    "mcp_tools_for_connector_kind",
    "parse_config",
    "strip_connector_mcp_internals",
]