"""OSS connector adapters (Batch 2) — DATEV, M365, Assfinet, Personio, GxP, TMS/WMS."""
from __future__ import annotations

import json
from typing import Any, Mapping

from connector_http import (
    auth_headers_bearer,
    http_json,
    parse_json_response,
    upstream_base,
)
from connectors import ConnectorError


def _parse_credentials(credentials_plain: str | None) -> dict[str, Any]:
    if not credentials_plain:
        return {}
    try:
        parsed = json.loads(credentials_plain)
    except json.JSONDecodeError as exc:
        raise ConnectorError(
            "stored credentials are not valid JSON",
            code="invalid_credentials",
            status=400,
        ) from exc
    if not isinstance(parsed, dict):
        raise ConnectorError(
            "stored credentials must be a JSON object",
            code="invalid_credentials",
            status=400,
        )
    return parsed


def _require_op(query: Mapping[str, Any]) -> str:
    op = query.get("operation") or query.get("op")
    if not op:
        raise ConnectorError(
            "operation required in query",
            code="missing_operation",
            hint="MCP tools set operation automatically.",
            status=400,
        )
    return str(op)


class DatevConnectorAdapter:
    kind = "datev"

    def test_connection(
        self,
        config: Mapping[str, Any],
        credentials_plain: str | None,
    ) -> dict[str, Any]:
        creds = _parse_credentials(credentials_plain)
        base = upstream_base(dict(config))
        if not base:
            return {
                "ok": True,
                "connectorKind": self.kind,
                "message": "config-only test (set apiBaseUrl or mockBaseUrl for live probe)",
                "transport": "datevconnect",
            }
        url = f"{base}/health"
        token = str(creds.get("accessToken") or creds.get("access_token") or "")
        headers = auth_headers_bearer(token) if token else {"Accept": "application/json"}
        result = http_json("GET", url, headers)
        parse_json_response(result)
        return {"ok": True, "connectorKind": self.kind, "transport": "datevconnect"}

    def read(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        query: Mapping[str, Any],
    ) -> dict[str, Any]:
        op = _require_op(query)
        creds = _parse_credentials(credentials_plain)
        cfg = dict(config)
        base = upstream_base(cfg)
        if not base:
            raise ConnectorError(
                "apiBaseUrl or mockBaseUrl required in connector config",
                code="missing_config",
                status=400,
            )
        token = str(creds.get("accessToken") or creds.get("access_token") or "")
        headers = auth_headers_bearer(token) if token else {"Accept": "application/json"}
        tenant = cfg.get("tenantId") or cfg.get("tenant")

        if op == "list_documents":
            path = f"{base}/documents"
            if tenant:
                path += f"?tenantId={tenant}"
            data = parse_json_response(http_json("GET", path, headers))
            return {"connectorKind": self.kind, "documents": data, "transport": "datevconnect"}

        if op == "get_document":
            doc_id = query.get("documentId") or query.get("id")
            if not doc_id:
                raise ConnectorError(
                    "documentId required",
                    code="missing_document_id",
                    status=400,
                )
            path = f"{base}/documents/{doc_id}"
            data = parse_json_response(http_json("GET", path, headers))
            return {"connectorKind": self.kind, "document": data}

        if op == "search_documents":
            q = query.get("q") or query.get("query") or ""
            path = f"{base}/documents/search?q={urllib_parse_quote(str(q))}"
            data = parse_json_response(http_json("GET", path, headers))
            return {"connectorKind": self.kind, "results": data}

        raise ConnectorError(f"unknown read operation: {op}", code="unknown_operation", status=400)

    def write(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        operation: str,
        payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        creds = _parse_credentials(credentials_plain)
        cfg = dict(config)
        base = upstream_base(cfg)
        token = str(creds.get("accessToken") or creds.get("access_token") or "")
        headers = {**auth_headers_bearer(token), "Content-Type": "application/json"} if token else {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

        if operation in ("presort", "prepare_presort", "pre_sort"):
            if not base:
                raise ConnectorError("apiBaseUrl required", code="missing_config", status=400)
            body = json.dumps(dict(payload), separators=(",", ":")).encode()
            data = parse_json_response(
                http_json("POST", f"{base}/documents/presort", headers, body)
            )
            return {"connectorKind": self.kind, "operation": operation, "result": data}

        if operation in ("dms_export", "dms_export_fallback"):
            export_base = cfg.get("dmsExportBaseUrl") or base
            if not export_base:
                raise ConnectorError(
                    "dmsExportBaseUrl or apiBaseUrl required for DMS export",
                    code="missing_config",
                    status=400,
                )
            body = json.dumps(dict(payload), separators=(",", ":")).encode()
            data = parse_json_response(
                http_json("POST", f"{str(export_base).rstrip('/')}/export", headers, body)
            )
            return {
                "connectorKind": self.kind,
                "operation": operation,
                "transport": "dms_export_fallback",
                "result": data,
            }

        raise ConnectorError(
            f"unknown write operation: {operation}",
            code="unknown_operation",
            status=400,
        )


def urllib_parse_quote(s: str) -> str:
    from urllib.parse import quote

    return quote(s, safe="")


class M365ConnectorAdapter:
    kind = "m365"

    def _graph_base(self, config: Mapping[str, Any]) -> str:
        return str(
            config.get("graphBaseUrl") or config.get("mockBaseUrl") or upstream_base(dict(config))
            or "https://graph.microsoft.com/v1.0"
        ).rstrip("/")

    def test_connection(
        self,
        config: Mapping[str, Any],
        credentials_plain: str | None,
    ) -> dict[str, Any]:
        creds = _parse_credentials(credentials_plain)
        token = str(creds.get("accessToken") or creds.get("access_token") or "")
        if not token:
            return {
                "ok": True,
                "connectorKind": self.kind,
                "message": "credentials present but no accessToken (OAuth token expected)",
                "tenantId": config.get("tenantId"),
            }
        base = self._graph_base(config)
        url = f"{base}/me" if "mock" in base.lower() or config.get("mockBaseUrl") else f"{base}/me"
        data = parse_json_response(http_json("GET", url, auth_headers_bearer(token)))
        return {
            "ok": True,
            "connectorKind": self.kind,
            "tenantId": config.get("tenantId"),
            "probe": data,
        }

    def read(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        query: Mapping[str, Any],
    ) -> dict[str, Any]:
        op = _require_op(query)
        creds = _parse_credentials(credentials_plain)
        token = str(creds.get("accessToken") or creds.get("access_token") or "")
        if not token:
            raise ConnectorError(
                "accessToken required in sealed credentials",
                code="missing_credentials",
                status=401,
            )
        base = self._graph_base(config)
        headers = auth_headers_bearer(token)
        delta = query.get("deltaLink") or query.get("delta")

        if op == "list_files":
            drive_id = query.get("driveId") or "default"
            path = f"{base}/drives/{drive_id}/root/children"
            if delta:
                path = str(delta)
            data = parse_json_response(http_json("GET", path, headers))
            return {
                "connectorKind": self.kind,
                "files": data,
                "deltaSupported": True,
            }

        if op == "get_file":
            item_id = query.get("itemId") or query.get("id")
            drive_id = query.get("driveId") or "default"
            if not item_id:
                raise ConnectorError("itemId required", code="missing_item_id", status=400)
            path = f"{base}/drives/{drive_id}/items/{item_id}"
            data = parse_json_response(http_json("GET", path, headers))
            return {"connectorKind": self.kind, "file": data}

        if op == "search_mail":
            q = query.get("q") or query.get("query") or ""
            path = f"{base}/me/messages?$search={urllib_parse_quote(f'"{q}"')}"
            data = parse_json_response(http_json("GET", path, headers))
            return {"connectorKind": self.kind, "messages": data}

        if op == "list_teams_messages":
            team_id = query.get("teamId")
            channel_id = query.get("channelId")
            if not team_id or not channel_id:
                raise ConnectorError(
                    "teamId and channelId required",
                    code="missing_teams_ids",
                    status=400,
                )
            path = f"{base}/teams/{team_id}/channels/{channel_id}/messages"
            data = parse_json_response(http_json("GET", path, headers))
            return {"connectorKind": self.kind, "messages": data}

        raise ConnectorError(f"unknown read operation: {op}", code="unknown_operation", status=400)

    def write(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        operation: str,
        payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        creds = _parse_credentials(credentials_plain)
        token = str(creds.get("accessToken") or creds.get("access_token") or "")
        if not token:
            raise ConnectorError("accessToken required", code="missing_credentials", status=401)
        base = self._graph_base(config)
        headers = {**auth_headers_bearer(token), "Content-Type": "application/json"}
        body = json.dumps(dict(payload), separators=(",", ":")).encode()

        if operation in ("send_mail", "send_message"):
            data = parse_json_response(http_json("POST", f"{base}/me/sendMail", headers, body))
            return {"connectorKind": self.kind, "operation": operation, "result": data}

        if operation in ("post_teams_message", "teams_post"):
            team_id = payload.get("teamId")
            channel_id = payload.get("channelId")
            if not team_id or not channel_id:
                raise ConnectorError(
                    "teamId and channelId required in payload",
                    code="missing_teams_ids",
                    status=400,
                )
            path = f"{base}/teams/{team_id}/channels/{channel_id}/messages"
            msg_body = {k: v for k, v in payload.items() if k not in ("teamId", "channelId")}
            data = parse_json_response(
                http_json("POST", path, headers, json.dumps(msg_body, separators=(",", ":")).encode())
            )
            return {"connectorKind": self.kind, "operation": operation, "result": data}

        raise ConnectorError(f"unknown write operation: {operation}", code="unknown_operation", status=400)


class AssfinetConnectorAdapter:
    kind = "assfinet"

    def _transport_mode(self, config: Mapping[str, Any]) -> str:
        mode = str(config.get("transportMode") or config.get("transport") or "api").lower()
        if mode in ("api", "bipro", "csv"):
            return mode
        return "api"

    def test_connection(
        self,
        config: Mapping[str, Any],
        credentials_plain: str | None,
    ) -> dict[str, Any]:
        mode = self._transport_mode(config)
        base = upstream_base(dict(config))
        creds = _parse_credentials(credentials_plain)
        api_key = str(creds.get("apiKey") or creds.get("api_key") or "")
        if base and mode == "api":
            headers = auth_headers_bearer(api_key) if api_key else {"Accept": "application/json"}
            parse_json_response(http_json("GET", f"{base}/health", headers))
        return {
            "ok": True,
            "connectorKind": self.kind,
            "transportMode": mode,
        }

    def read(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        query: Mapping[str, Any],
    ) -> dict[str, Any]:
        op = _require_op(query)
        mode = self._transport_mode(config)
        base = upstream_base(dict(config))
        creds = _parse_credentials(credentials_plain)
        api_key = str(creds.get("apiKey") or creds.get("api_key") or "")

        if mode == "csv" and not base:
            raise ConnectorError(
                "csv transport requires exportPath or apiBaseUrl in config",
                code="missing_config",
                status=400,
            )

        headers = auth_headers_bearer(api_key) if api_key else {"Accept": "application/json"}

        if op == "list_contracts":
            data = self._fetch_mode(base, mode, "contracts", headers)
            return {"connectorKind": self.kind, "transportMode": mode, "contracts": data}

        if op == "get_contract":
            cid = query.get("contractId") or query.get("id")
            if not cid:
                raise ConnectorError("contractId required", code="missing_contract_id", status=400)
            data = self._fetch_mode(base, mode, f"contracts/{cid}", headers)
            return {"connectorKind": self.kind, "transportMode": mode, "contract": data}

        if op == "list_claims":
            data = self._fetch_mode(base, mode, "claims", headers)
            return {"connectorKind": self.kind, "transportMode": mode, "claims": data}

        raise ConnectorError(f"unknown read operation: {op}", code="unknown_operation", status=400)

    def _fetch_mode(
        self,
        base: str,
        mode: str,
        resource: str,
        headers: dict[str, str],
    ) -> Any:
        if mode == "csv":
            path = f"{base}/export/{resource}.csv"
            result = http_json("GET", path, headers)
            return parse_json_response(result)
        if mode == "bipro":
            path = f"{base}/bipro/{resource}"
            return parse_json_response(http_json("GET", path, headers))
        path = f"{base}/{resource}"
        return parse_json_response(http_json("GET", path, headers))

    def write(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        operation: str,
        payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        mode = self._transport_mode(config)
        if operation.startswith("prepare_"):
            return {
                "connectorKind": self.kind,
                "transportMode": mode,
                "operation": operation,
                "draft": dict(payload),
                "status": "draft_only",
                "externalRef": f"assfinet-draft-{operation}",
            }
        raise ConnectorError(
            "assfinet mutating API calls must use prepare_* operations",
            code="write_not_supported",
            status=400,
        )


class PersonioConnectorAdapter:
    kind = "personio"

    def test_connection(
        self,
        config: Mapping[str, Any],
        credentials_plain: str | None,
    ) -> dict[str, Any]:
        creds = _parse_credentials(credentials_plain)
        base = str(config.get("apiBaseUrl") or upstream_base(dict(config)) or "https://api.personio.de/v1").rstrip(
            "/"
        )
        token = str(creds.get("apiToken") or creds.get("token") or "")
        if token and config.get("mockBaseUrl"):
            parse_json_response(http_json("GET", f"{base}/company/employees", auth_headers_bearer(token)))
        return {"ok": True, "connectorKind": self.kind, "apiBaseUrl": base, "readOnly": True}

    def read(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        query: Mapping[str, Any],
    ) -> dict[str, Any]:
        op = _require_op(query)
        creds = _parse_credentials(credentials_plain)
        base = str(config.get("apiBaseUrl") or upstream_base(dict(config)) or "https://api.personio.de/v1").rstrip(
            "/"
        )
        token = str(creds.get("apiToken") or creds.get("token") or "")
        if not token:
            raise ConnectorError("apiToken required", code="missing_credentials", status=401)
        headers = auth_headers_bearer(token)

        if op == "list_employees":
            data = parse_json_response(http_json("GET", f"{base}/company/employees", headers))
            return {"connectorKind": self.kind, "employees": data}

        if op == "get_employee":
            eid = query.get("employeeId") or query.get("id")
            if not eid:
                raise ConnectorError("employeeId required", code="missing_employee_id", status=400)
            data = parse_json_response(http_json("GET", f"{base}/company/employees/{eid}", headers))
            return {"connectorKind": self.kind, "employee": data}

        if op == "list_documents":
            eid = query.get("employeeId")
            path = f"{base}/company/documents"
            if eid:
                path += f"?employee_id={urllib_parse_quote(str(eid))}"
            data = parse_json_response(http_json("GET", path, headers))
            return {"connectorKind": self.kind, "documents": data}

        raise ConnectorError(f"unknown read operation: {op}", code="unknown_operation", status=400)

    def write(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        operation: str,
        payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        raise ConnectorError(
            "Personio connector is read-only in v1",
            code="write_not_supported",
            hint="Use read tools only.",
            status=403,
        )


class GxpEqmsConnectorAdapter:
    kind = "gxp_eqms"

    def test_connection(
        self,
        config: Mapping[str, Any],
        credentials_plain: str | None,
    ) -> dict[str, Any]:
        base = upstream_base(dict(config))
        creds = _parse_credentials(credentials_plain)
        if base:
            token = str(creds.get("apiToken") or creds.get("token") or "")
            headers = auth_headers_bearer(token) if token else {"Accept": "application/json"}
            parse_json_response(http_json("GET", f"{base}/health", headers))
        return {"ok": True, "connectorKind": self.kind, "auditEveryRead": True}

    def read(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        query: Mapping[str, Any],
    ) -> dict[str, Any]:
        op = _require_op(query)
        base = upstream_base(dict(config))
        if not base:
            raise ConnectorError("apiBaseUrl or mockBaseUrl required", code="missing_config", status=400)
        creds = _parse_credentials(credentials_plain)
        token = str(creds.get("apiToken") or creds.get("token") or "")
        headers = auth_headers_bearer(token) if token else {"Accept": "application/json"}

        if op == "list_documents":
            data = parse_json_response(http_json("GET", f"{base}/documents", headers))
            return {"connectorKind": self.kind, "documents": data, "auditedRead": True}

        if op == "get_document":
            doc_id = query.get("documentId") or query.get("id")
            if not doc_id:
                raise ConnectorError("documentId required", code="missing_document_id", status=400)
            data = parse_json_response(http_json("GET", f"{base}/documents/{doc_id}", headers))
            return {"connectorKind": self.kind, "document": data, "auditedRead": True}

        if op == "search_records":
            q = query.get("q") or query.get("query") or ""
            data = parse_json_response(
                http_json("GET", f"{base}/records/search?q={urllib_parse_quote(str(q))}", headers)
            )
            return {"connectorKind": self.kind, "records": data, "auditedRead": True}

        raise ConnectorError(f"unknown read operation: {op}", code="unknown_operation", status=400)

    def write(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        operation: str,
        payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        raise ConnectorError(
            "GxP eQMS connector is read-only",
            code="write_not_supported",
            status=403,
        )


class TmsWmsConnectorAdapter:
    kind = "tms_wms"

    def test_connection(
        self,
        config: Mapping[str, Any],
        credentials_plain: str | None,
    ) -> dict[str, Any]:
        base = upstream_base(dict(config))
        if base:
            creds = _parse_credentials(credentials_plain)
            token = str(creds.get("apiToken") or creds.get("token") or "")
            headers = auth_headers_bearer(token) if token else {"Accept": "application/json"}
            parse_json_response(http_json("GET", f"{base}/health", headers))
        return {"ok": True, "connectorKind": self.kind}

    def read(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        query: Mapping[str, Any],
    ) -> dict[str, Any]:
        op = _require_op(query)
        base = upstream_base(dict(config))
        if not base:
            raise ConnectorError("apiBaseUrl or mockBaseUrl required", code="missing_config", status=400)
        creds = _parse_credentials(credentials_plain)
        token = str(creds.get("apiToken") or creds.get("token") or "")
        headers = auth_headers_bearer(token) if token else {"Accept": "application/json"}

        if op == "extract_transport_document":
            body = json.dumps(
                {k: v for k, v in query.items() if k not in ("operation", "op")},
                separators=(",", ":"),
            ).encode()
            data = parse_json_response(
                http_json("POST", f"{base}/intake/extract", headers, body)
            )
            return {"connectorKind": self.kind, "extraction": data}

        if op == "list_intake_jobs":
            data = parse_json_response(http_json("GET", f"{base}/intake/jobs", headers))
            return {"connectorKind": self.kind, "jobs": data}

        if op == "get_intake_job":
            job_id = query.get("jobId") or query.get("id")
            if not job_id:
                raise ConnectorError("jobId required", code="missing_job_id", status=400)
            data = parse_json_response(http_json("GET", f"{base}/intake/jobs/{job_id}", headers))
            return {"connectorKind": self.kind, "job": data}

        raise ConnectorError(f"unknown read operation: {op}", code="unknown_operation", status=400)

    def write(
        self,
        *,
        config: Mapping[str, Any],
        credentials_plain: str | None,
        operation: str,
        payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        if operation not in ("push_intake_job", "push"):
            raise ConnectorError(
                f"unknown write operation: {operation}",
                code="unknown_operation",
                status=400,
            )
        base = upstream_base(dict(config))
        creds = _parse_credentials(credentials_plain)
        token = str(creds.get("apiToken") or creds.get("token") or "")
        headers = auth_headers_bearer(token) if token else {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        push_mode = str(config.get("pushMode") or "rest").lower()
        body = json.dumps(dict(payload), separators=(",", ":")).encode()
        last_error: ConnectorError | None = None
        max_attempts = int(config.get("pushMaxRetries") or 3)
        for attempt in range(max_attempts):
            try:
                if push_mode == "edi" and config.get("ediEndpoint"):
                    url = str(config["ediEndpoint"]).rstrip("/") + "/push"
                elif push_mode == "csv":
                    url = f"{base}/intake/push.csv"
                else:
                    url = f"{base}/intake/push"
                data = parse_json_response(http_json("POST", url, headers, body))
                return {
                    "connectorKind": self.kind,
                    "operation": operation,
                    "pushMode": push_mode,
                    "attempt": attempt + 1,
                    "result": data,
                }
            except ConnectorError as exc:
                last_error = exc
                if not exc.retryable:
                    raise
        if last_error:
            raise last_error
        raise ConnectorError("push failed", code="push_failed", retryable=True, status=502)


_ADAPTERS = {
    "datev": DatevConnectorAdapter(),
    "m365": M365ConnectorAdapter(),
    "assfinet": AssfinetConnectorAdapter(),
    "personio": PersonioConnectorAdapter(),
    "gxp_eqms": GxpEqmsConnectorAdapter(),
    "tms_wms": TmsWmsConnectorAdapter(),
}


def adapter_for_kind(kind: str) -> Any:
    return _ADAPTERS[kind]