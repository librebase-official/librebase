"""Batch 2 OSS connector adapters — mocked upstream HTTP."""
from __future__ import annotations

import json
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "admin-api" / "scripts"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import connector_http  # noqa: E402
import connector_adapters  # noqa: E402
from connectors import ConnectorError  # noqa: E402


class MockHttpRouter:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.routes: dict[tuple[str, str], dict] = {}
        self._429_remaining: dict[str, int] = {}

    def register(self, method: str, path_suffix: str, status: int, body: object) -> None:
        self.routes[(method.upper(), path_suffix)] = {"status": status, "body": body, "headers": {}}

    def set_429_then_ok(self, method: str, path_suffix: str, body: object, retries: int = 1) -> None:
        self._429_remaining[f"{method.upper()} {path_suffix}"] = retries
        self.register(method, path_suffix, 200, body)

    def handle(self, method: str, url: str, headers: dict, body: bytes | None) -> dict:
        self.calls.append((method, url))
        for key, remaining in list(self._429_remaining.items()):
            m, suffix = key.split(" ", 1)
            if method.upper() == m and suffix in url:
                if remaining > 0:
                    self._429_remaining[key] = remaining - 1
                    return {
                        "status": 429,
                        "headers": {"retry-after": "0.05"},
                        "body": {"error": "throttled"},
                        "raw": b"{}",
                    }
        for (m, suffix), resp in self.routes.items():
            if method.upper() == m and (url.endswith(suffix) or suffix in url):
                return {
                    "status": resp["status"],
                    "headers": resp.get("headers", {}),
                    "body": resp["body"],
                    "raw": json.dumps(resp["body"]).encode(),
                }
        return {"status": 404, "headers": {}, "body": {"error": "not found"}, "raw": b"{}"}


class TestConnectorAdaptersBatch2(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.router = MockHttpRouter()
        connector_http.set_http_json(cls.router.handle)

    @classmethod
    def tearDownClass(cls) -> None:
        connector_http.set_http_json(None)

    def setUp(self) -> None:
        self.router.calls.clear()
        self.router.routes.clear()
        self.router._429_remaining.clear()

    def test_m365_429_retry_after(self) -> None:
        self.router.set_429_then_ok("GET", "/drives/default/root/children", {"value": []})
        adapter = connector_adapters.M365ConnectorAdapter()
        creds = json.dumps({"accessToken": "tok"})
        config = {"mockBaseUrl": "https://graph.mock.test/v1.0"}
        t0 = time.time()
        result = adapter.read(
            config=config,
            credentials_plain=creds,
            query={"operation": "list_files"},
        )
        elapsed = time.time() - t0
        self.assertIn("files", result)
        self.assertGreaterEqual(len(self.router.calls), 2)
        self.assertGreater(elapsed, 0.05)

    def test_assfinet_reports_transport_mode(self) -> None:
        adapter = connector_adapters.AssfinetConnectorAdapter()
        for mode, suffix in (
            ("api", "/contracts"),
            ("bipro", "/bipro/contracts"),
            ("csv", "/export/contracts.csv"),
        ):
            self.router.routes.clear()
            self.router.register("GET", suffix, 200, [{"id": "c1"}])
            with self.subTest(mode=mode):
                out = adapter.read(
                    config={"mockBaseUrl": "https://assfinet.mock", "transportMode": mode},
                    credentials_plain=json.dumps({"apiKey": "k"}),
                    query={"operation": "list_contracts"},
                )
                self.assertEqual(out["transportMode"], mode)

    def test_personio_write_rejected(self) -> None:
        adapter = connector_adapters.PersonioConnectorAdapter()
        with self.assertRaises(ConnectorError) as ctx:
            adapter.write(
                config={},
                credentials_plain="{}",
                operation="create",
                payload={},
            )
        self.assertEqual(ctx.exception.code, "write_not_supported")

    def test_gxp_marked_audited_read(self) -> None:
        self.router.register("GET", "/documents", 200, [{"id": "d1"}])
        adapter = connector_adapters.GxpEqmsConnectorAdapter()
        out = adapter.read(
            config={"mockBaseUrl": "https://gxp.mock"},
            credentials_plain=json.dumps({"apiToken": "t"}),
            query={"operation": "list_documents"},
        )
        self.assertTrue(out.get("auditedRead"))

    def test_tms_push_retries_on_retryable(self) -> None:
        adapter = connector_adapters.TmsWmsConnectorAdapter()
        calls: list[int] = []

        def flaky(method, url, headers, body):
            calls.append(1)
            if len(calls) < 3:
                return {"status": 503, "headers": {}, "body": {"error": "busy"}, "raw": b"{}"}
            return {
                "status": 200,
                "headers": {},
                "body": {"pushed": True},
                "raw": b'{"pushed":true}',
            }

        connector_http.set_http_json(flaky)
        try:
            out = adapter.write(
                config={"mockBaseUrl": "https://tms.mock", "pushMaxRetries": 3},
                credentials_plain="{}",
                operation="push_intake_job",
                payload={"jobId": "j1"},
            )
            self.assertEqual(out["operation"], "push_intake_job")
            self.assertEqual(len(calls), 3)
        finally:
            connector_http.set_http_json(self.router.handle)

    def test_datev_dms_export_fallback(self) -> None:
        self.router.register("POST", "/export", 200, {"exportId": "e1"})
        adapter = connector_adapters.DatevConnectorAdapter()
        out = adapter.write(
            config={"dmsExportBaseUrl": "https://dms.mock"},
            credentials_plain=json.dumps({"accessToken": "t"}),
            operation="dms_export",
            payload={"documentId": "d1"},
        )
        self.assertEqual(out["transport"], "dms_export_fallback")


class TestConnectorMcpCatalog(unittest.TestCase):
    def test_tool_routes_cover_required_names(self) -> None:
        import connector_mcp_catalog

        names = set(connector_mcp_catalog.CONNECTOR_MCP_TOOL_ROUTES)
        required = {
            "list_datev_documents",
            "get_datev_document",
            "search_datev_documents",
            "list_m365_files",
            "search_m365_mail",
            "list_teams_messages",
            "list_assfinet_contracts",
            "list_personio_employees",
            "list_gxp_documents",
            "extract_transport_document",
            "push_intake_job",
        }
        self.assertTrue(required.issubset(names))


if __name__ == "__main__":
    unittest.main()