"""Tests for scripts/librebase_api.py — REST filters and SQL stub behavior."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "scripts"
sys.path.insert(0, str(SCRIPTS))

import librebase_api as api  # noqa: E402

SERVICE_HEADERS = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {api.SERVICE_KEY}",
    "apikey": api.SERVICE_KEY,
}


class TestMatchFilterArrays(unittest.TestCase):
    def test_cs_matches_subset_not_unrelated(self):
        row_a = {"tags": ["a"]}
        row_b = {"tags": ["b"]}
        row_ab = {"tags": ["a", "b"]}
        spec = "tags=cs.{a}"
        self.assertTrue(api.match_filter(row_a, spec))
        self.assertFalse(api.match_filter(row_b, spec))
        self.assertTrue(api.match_filter(row_ab, spec))

    def test_cd_contained_by(self):
        spec = "tags=cd.{a,b,c}"
        self.assertTrue(api.match_filter({"tags": ["a"]}, spec))
        self.assertTrue(api.match_filter({"tags": ["a", "b"]}, spec))
        self.assertFalse(api.match_filter({"tags": ["a", "x"]}, spec))

    def test_ov_overlap(self):
        spec = "tags=ov.{a,x}"
        self.assertTrue(api.match_filter({"tags": ["a", "b"]}, spec))
        self.assertTrue(api.match_filter({"tags": ["x"]}, spec))
        self.assertFalse(api.match_filter({"tags": ["b", "c"]}, spec))

    def test_eq_array_literal(self):
        self.assertTrue(api.match_filter({"tags": ["a"]}, "tags=eq.{a}"))
        self.assertFalse(api.match_filter({"tags": ["b"]}, "tags=eq.{a}"))
        self.assertTrue(api.match_filter({"tags": ["a", "b"]}, "tags=eq.{a,b}"))
        self.assertFalse(api.match_filter({"tags": ["b", "a"]}, "tags=eq.{a,b}"))

    def test_cs_does_not_silently_match_all(self):
        """Unknown-array ops used to return True for every row."""
        row = {"tags": ["b"]}
        self.assertFalse(api.match_filter(row, "tags=cs.{a}"))


class TestLibrebaseApiHttp(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="librebase-api-test-")
        self._env_patch = mock.patch.dict(
            os.environ,
            {"LIBREBASE_ALLOW_INSECURE_DEFAULTS": "1"},
            clear=False,
        )
        self._env_patch.start()
        self._lidb_patch = mock.patch.object(api, "_get_lidb_engine", return_value=None)
        self._lidb_patch.start()
        self._exec_patch = mock.patch.object(api, "_exec_lidb_sql", return_value=None)
        self._exec_patch.start()

        api.Handler.store = api.Store(self.tmpdir)
        api.Handler.data_dir = self.tmpdir
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), api.Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.port}"

        self._seed_tagged_rows()

    def tearDown(self):
        self.server.shutdown()
        self._exec_patch.stop()
        self._lidb_patch.stop()
        self._env_patch.stop()
        import shutil

        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _seed_tagged_rows(self):
        body = json.dumps(
            [
                {"id": "r1", "tags": ["a"]},
                {"id": "r2", "tags": ["b"]},
            ]
        ).encode()
        req = urllib.request.Request(
            f"{self.base}/rest/v1/tagged",
            data=body,
            method="POST",
            headers=SERVICE_HEADERS,
        )
        urllib.request.urlopen(req).read()

    def _get_filtered_ids(self, query: str) -> list[str]:
        req = urllib.request.Request(
            f"{self.base}/rest/v1/tagged?{query}",
            headers=SERVICE_HEADERS,
        )
        rows = json.loads(urllib.request.urlopen(req).read())
        return sorted(r["id"] for r in rows)

    def test_rest_cs_filter_via_http(self):
        ids = self._get_filtered_ids("tags=cs.%7Ba%7D")
        self.assertEqual(ids, ["r1"])

    def test_rest_eq_array_via_http(self):
        ids = self._get_filtered_ids("tags=eq.%7Ba%7D")
        self.assertEqual(ids, ["r1"])

    def test_sql_stub_rejects_unsupported_without_lidb(self):
        body = json.dumps({"sql": "INSERT INTO tagged (id, tags) VALUES ('x', '{a}')"}).encode()
        req = urllib.request.Request(
            f"{self.base}/v1/sql",
            data=body,
            method="POST",
            headers=SERVICE_HEADERS,
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req)
        self.assertEqual(ctx.exception.code, 400)
        payload = json.loads(ctx.exception.read())
        self.assertEqual(payload.get("error"), "unsupported_sql")


if __name__ == "__main__":
    unittest.main()