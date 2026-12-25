"""OSS connector framework — admin API, KMS sealing, approvals, MCP tool listing."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "admin-api" / "scripts"


def load_server():
    spec = importlib.util.spec_from_file_location("admin_server", SCRIPTS / "admin_server.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _default_mock_http(method: str, url: str, headers: dict, body: bytes | None) -> dict:
    return {"status": 200, "headers": {}, "body": {"ok": True}, "raw": b'{"ok":true}'}


class TestConnectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = load_server()
        cls._tmp = tempfile.TemporaryDirectory()

        cls._connector_http = sys.modules["connector_http"]
        cls._connector_http.set_http_json(_default_mock_http)

        from kms.server import KmsHandler
        from kms.store import KmsStore

        cls.kms_db = KmsStore(Path(cls._tmp.name) / "kms.db")
        KmsHandler.db = cls.kms_db
        KmsHandler.service_role = "kms-role"
        cls.kms = ThreadingHTTPServer(("127.0.0.1", 0), KmsHandler)
        cls.kms_port = cls.kms.server_address[1]
        Thread(target=cls.kms.serve_forever, daemon=True).start()

        cls.db = cls.mod.LiorgDb(Path(cls._tmp.name) / "org.db")
        cls.mod.LiorgHandler.db = cls.db
        cls.mod.LiorgHandler.jwt_secret = "connector-secret"
        os.environ["LIBREBASE_KMS_URL"] = f"http://127.0.0.1:{cls.kms_port}"
        os.environ["LIBREBASE_KMS_SERVICE_ROLE"] = "kms-role"

        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), cls.mod.LiorgHandler)
        cls.port = cls.httpd.server_address[1]
        Thread(target=cls.httpd.serve_forever, daemon=True).start()

        req = urllib.request.Request(
            f"http://127.0.0.1:{cls.port}/org/v1/setup",
            data=json.dumps(
                {"name": "ConnOrg", "ownerEmail": "owner@conn.test", "password": "hunter2hunter2"}
            ).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as r:
            resp = json.loads(r.read())
            cls.org_id = resp["orgId"]
            cls.owner_token = resp["token"]
            cls.mcp_key = resp["mcpKey"]

        bot_req = cls._request(
            "POST",
            f"/org/v1/orgs/{cls.org_id}/bots",
            {"name": "Bridge", "profile": "office"},
            cls.owner_token,
        )
        cls.bot_id = bot_req[1]["id"]

        cls.member_user_id = cls.mod.new_id("user")
        now = cls.mod.utc_now()
        cls.db.execute(
            "INSERT INTO users (id, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (
                cls.member_user_id,
                "member@conn.test",
                cls.mod.hash_password("hunter2hunter2"),
                now,
            ),
        )
        cls.db.execute(
            "INSERT INTO members (org_id, user_id, role, created_at) VALUES (?, ?, ?, ?)",
            (cls.org_id, cls.member_user_id, "member", now),
        )
        login_req = urllib.request.Request(
            f"http://127.0.0.1:{cls.port}/org/v1/auth/login",
            data=json.dumps({"email": "member@conn.test", "password": "hunter2hunter2"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(login_req) as r:
            cls.member_token = json.loads(r.read())["token"]

    @classmethod
    def tearDownClass(cls) -> None:
        cls._connector_http.set_http_json(None)
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.kms.shutdown()
        cls.kms.server_close()
        cls.db.close()
        cls.kms_db.close()
        os.environ.pop("LIBREBASE_KMS_URL", None)
        os.environ.pop("LIBREBASE_KMS_SERVICE_ROLE", None)
        cls._tmp.cleanup()

    @classmethod
    def _request(cls, method: str, path: str, body: dict | None, token: str):
        data = None if body is None else json.dumps(body).encode()
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
        req = urllib.request.Request(
            f"http://127.0.0.1:{cls.port}{path}",
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode()
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                payload = {"error": raw}
            return exc.code, payload

    def test_member_cannot_connect(self) -> None:
        code, payload = self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/connectors",
            {
                "connectorKind": "datev",
                "credentials": {"apiKey": "x"},
                "config": {"tenant": "t"},
            },
            self.member_token,
        )
        self.assertEqual(code, 403)
        self.assertIn("error", payload)

    def test_connect_test_list_disconnect_never_returns_secrets(self) -> None:
        code, conn = self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/connectors",
            {
                "connectorKind": "datev",
                "label": "DATEV prod",
                "credentials": {"clientId": "c", "clientSecret": "top-secret"},
                "config": {"tenant": "acme"},
            },
            self.owner_token,
        )
        self.assertEqual(code, 200)
        self.assertEqual(conn["connectorKind"], "datev")
        self.assertEqual(conn["status"], "active")
        dumped = json.dumps(conn)
        self.assertNotIn("top-secret", dumped)
        self.assertNotIn("credentials_enc", dumped)
        self.assertNotIn("credentialsEnc", dumped)
        self.assertNotIn("kmsKeyId", dumped)

        code, listed = self._request(
            "GET",
            f"/org/v1/orgs/{self.org_id}/connectors",
            None,
            self.owner_token,
        )
        self.assertEqual(code, 200)
        self.assertEqual(len(listed), 1)
        self.assertNotIn("top-secret", json.dumps(listed))

        code, test = self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/connectors/datev/test",
            {},
            self.owner_token,
        )
        self.assertEqual(code, 200)
        self.assertTrue(test.get("ok"))

        code, _disc = self._request(
            "DELETE",
            f"/org/v1/orgs/{self.org_id}/connectors/datev",
            None,
            self.owner_token,
        )
        self.assertEqual(code, 200)
        self.assertEqual(_disc["status"], "disconnected")

    def test_read_audited_and_error_shape_when_disconnected(self) -> None:
        self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/connectors",
            {
                "connectorKind": "personio",
                "credentials": {"token": "p-token"},
                "config": {"mockBaseUrl": "https://personio.mock/v1"},
            },
            self.owner_token,
        )
        code, result = self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/connectors/personio/read",
            {"query": {"operation": "list_employees"}},
            self.owner_token,
        )
        self.assertEqual(code, 200)
        self.assertEqual(result.get("connectorKind"), "personio")

        rows = self.db.fetchall(
            "SELECT * FROM connector_audit_log WHERE org_id = ? AND connector_kind = ?",
            (self.org_id, "personio"),
        )
        self.assertGreaterEqual(len(rows), 2)
        self.assertTrue(any(r["direction"] == "read" for r in rows))

        self._request(
            "DELETE",
            f"/org/v1/orgs/{self.org_id}/connectors/personio",
            None,
            self.owner_token,
        )
        code, err = self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/connectors/personio/read",
            {"query": {}},
            self.owner_token,
        )
        self.assertEqual(code, 404)
        self.assertEqual(err.get("code"), "connector_not_connected")
        self.assertIn("retryable", err)

    def test_write_requires_approval_hash(self) -> None:
        self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/connectors",
            {
                "connectorKind": "m365",
                "credentials": {"accessToken": "ms-token"},
                "config": {"mockBaseUrl": "https://graph.mock/v1.0"},
            },
            self.owner_token,
        )
        code, draft = self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/bots/{self.bot_id}/connectors/m365/writes/prepare",
            {"operation": "send_mail", "payload": {"subject": "Audit"}},
            self.owner_token,
        )
        self.assertEqual(code, 201)
        draft_id = draft["id"]
        self.assertEqual(draft["approvalState"], "pending")

        code, blocked = self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/bots/{self.bot_id}/connectors/writes/{draft_id}/execute",
            {},
            self.owner_token,
        )
        self.assertEqual(code, 403)
        self.assertEqual(blocked.get("code"), "not_approved")

        apr_id = draft["approvalId"]
        self.db.execute(
            "UPDATE approvals SET state = 'approved', resolved_at = ?, resolved_by = ? WHERE id = ?",
            (self.mod.utc_now(), self.member_user_id, apr_id),
        )
        code, executed = self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/bots/{self.bot_id}/connectors/writes/{draft_id}/execute",
            {},
            self.owner_token,
        )
        self.assertEqual(code, 200)
        self.assertFalse(executed.get("idempotent"))
        self.assertEqual(executed.get("connectorKind"), "m365")

        _, draft2 = self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/bots/{self.bot_id}/connectors/m365/writes/prepare",
            {"operation": "send_mail", "payload": {"subject": "Audit 2"}},
            self.owner_token,
        )
        draft2_id = draft2["id"]
        self.db.execute(
            "UPDATE approvals SET state = 'approved', resolved_at = ?, resolved_by = ? WHERE id = ?",
            (self.mod.utc_now(), self.member_user_id, draft2["approvalId"]),
        )
        self.db.execute(
            "UPDATE connector_write_drafts SET payload_json = ? WHERE id = ?",
            ('{"mutated": true}', draft2_id),
        )
        code, mismatch = self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/bots/{self.bot_id}/connectors/writes/{draft2_id}/execute",
            {},
            self.owner_token,
        )
        self.assertEqual(code, 409)
        self.assertEqual(mismatch.get("code"), "approval_hash_mismatch")

    def test_mcp_active_connector_kinds(self) -> None:
        self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/connectors",
            {
                "connectorKind": "assfinet",
                "credentials": {"apiKey": "a"},
                "config": {"mockBaseUrl": "https://assfinet.mock"},
            },
            self.owner_token,
        )
        headers = {"Authorization": f"Bearer {self.mcp_key}"}
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/org/v1/mcp/connectors",
            headers=headers,
            method="GET",
        )
        with urllib.request.urlopen(req) as resp:
            payload = json.loads(resp.read())
        self.assertIn("assfinet", payload["activeConnectorKinds"])

    def test_datev_write_blocked_until_approved(self) -> None:
        self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/connectors",
            {
                "connectorKind": "datev",
                "credentials": {"accessToken": "d"},
                "config": {"mockBaseUrl": "https://datev.mock"},
            },
            self.owner_token,
        )
        code, draft = self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/bots/{self.bot_id}/connectors/datev/writes/prepare",
            {"operation": "presort", "payload": {"documentId": "doc-1"}},
            self.owner_token,
        )
        self.assertEqual(code, 201)
        code, blocked = self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/bots/{self.bot_id}/connectors/writes/{draft['id']}/execute",
            {},
            self.owner_token,
        )
        self.assertEqual(code, 403)
        self.assertEqual(blocked.get("code"), "not_approved")

    def test_gxp_every_read_audited(self) -> None:
        self._request(
            "POST",
            f"/org/v1/orgs/{self.org_id}/connectors",
            {
                "connectorKind": "gxp_eqms",
                "credentials": {"apiToken": "g"},
                "config": {"mockBaseUrl": "https://gxp.mock"},
            },
            self.owner_token,
        )
        before = len(
            self.db.fetchall(
                "SELECT id FROM connector_audit_log WHERE org_id = ? AND connector_kind = ? AND direction = 'read'",
                (self.org_id, "gxp_eqms"),
            )
        )
        for op in ("list_documents", "get_document", "search_records"):
            q = {"operation": op}
            if op == "get_document":
                q["documentId"] = "d1"
            if op == "search_records":
                q["q"] = "batch"
            code, _ = self._request(
                "POST",
                f"/org/v1/orgs/{self.org_id}/connectors/gxp_eqms/read",
                {"query": q},
                self.owner_token,
            )
            self.assertEqual(code, 200, op)
        after = len(
            self.db.fetchall(
                "SELECT id FROM connector_audit_log WHERE org_id = ? AND connector_kind = ? AND direction = 'read'",
                (self.org_id, "gxp_eqms"),
            )
        )
        self.assertEqual(after - before, 3)


class TestConnectorUnits(unittest.TestCase):
    def test_redact_and_error_response(self) -> None:
        connectors = load_module("connectors", SCRIPTS / "connectors.py")
        redacted = connectors.redact_payload(
            {"clientSecret": "x", "nested": {"access_token": "y"}, "ok": 1}
        )
        self.assertEqual(redacted["clientSecret"], "[redacted]")
        self.assertEqual(redacted["nested"]["access_token"], "[redacted]")
        err = connectors.ConnectorError(
            "nope",
            code="test_code",
            hint="try later",
            retryable=True,
            status=418,
        )
        body = err.to_response()
        self.assertEqual(body["code"], "test_code")
        self.assertEqual(body["hint"], "try later")
        self.assertTrue(body["retryable"])


class TestHostedConnectorMcpTools(unittest.TestCase):
    def test_connector_tools_hidden_without_active_kind(self) -> None:
        registry = ROOT / "data-studio-ui" / "lib" / "hosted-mcp-connector-tools.ts"
        text = registry.read_text(encoding="utf-8")
        self.assertIn("connectorMcpToolsForKinds", text)
        self.assertIn("list_datev_documents", text)
        self.assertIn("resolveConnectorToolRoute", text)
        route = (ROOT / "data-studio-ui" / "app" / "api" / "mcp" / "route.ts").read_text(
            encoding="utf-8"
        )
        self.assertIn("hostedMcpToolsForToken", route)
        self.assertIn("connectorMcpToolsForKinds", route)
        self.assertIn("resolveConnectorToolRoute", route)
        hosted = (ROOT / "data-studio-ui" / "lib" / "hosted-mcp-tools.ts").read_text()
        self.assertNotIn("list_datev_documents", hosted)

    def test_mcp_tools_only_for_connected_kind(self) -> None:
        if str(SCRIPTS) not in sys.path:
            sys.path.insert(0, str(SCRIPTS))
        import connector_mcp_catalog

        all_tools = connector_mcp_catalog.all_connector_mcp_tools_for_kinds(["datev"])
        names = {t["name"] for t in all_tools}
        self.assertIn("list_datev_documents", names)
        self.assertNotIn("list_m365_files", names)


if __name__ == "__main__":
    unittest.main()