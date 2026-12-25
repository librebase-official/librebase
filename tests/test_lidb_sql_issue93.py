"""Regression tests for librebase-official/librebase#93 (lidb LIB-198).

Covers column-vs-column WHERE comparisons across JOIN, COUNT(*) honoring WHERE,
and GROUP BY aggregates. Skips when lidb-engine is not on PATH or LIDB_ENGINE.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "scripts"
sys.path.insert(0, str(SCRIPTS))

import lidb_supervisor as sup

ISSUE93_LIDB_PIN = "4abcb2ce394b169d728b06d66f5b2d4ca9b8a1e1"


def _embed_available() -> bool:
    if os.environ.get("LIDB_ENGINE", "").strip() and Path(os.environ["LIDB_ENGINE"]).is_file():
        return True
    if sup.shutil.which("lidb-engine"):
        return True
    for candidate in ("/usr/local/bin/lidb-engine", "/opt/li/lidb/build/lidb-engine"):
        if Path(candidate).is_file():
            return True
    return False


EMBED_AVAILABLE = _embed_available()
SKIP_REASON = "lidb-engine not available (set LIDB_ENGINE or install lidb-engine)"


@unittest.skipUnless(EMBED_AVAILABLE, SKIP_REASON)
class TestLidbSqlIssue93(unittest.TestCase):
    """Exec-json repro for GitHub issue #93 / lidb LIB-198."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.mkdtemp(prefix="lidb-issue93-")
        self._orig_data = sup._DATA_DIR
        self._orig_embed = sup._EMBED
        sup._DATA_DIR = self._tmpdir
        sup._EMBED = None
        self.assertTrue(sup.ensure_database())

    def tearDown(self) -> None:
        sup._DATA_DIR = self._orig_data
        sup._EMBED = self._orig_embed
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    def _seed_hosts_instances(self) -> None:
        ddl = [
            "CREATE TABLE IF NOT EXISTS h (id TEXT, org_id TEXT)",
            "CREATE TABLE IF NOT EXISTS i (id TEXT, hid TEXT, org_id TEXT, amt TEXT)",
        ]
        for sql in ddl:
            r = sup.execute_sql(sql)
            self.assertTrue(r["ok"], r)
        rows = [
            ("INSERT INTO h (id, org_id) VALUES ('h1', 'o1')", []),
            ("INSERT INTO h (id, org_id) VALUES ('h2', 'o2')", []),
            ("INSERT INTO i (id, hid, org_id, amt) VALUES ('i1', 'h1', 'o1', '3')", []),
            ("INSERT INTO i (id, hid, org_id, amt) VALUES ('i2', 'h1', 'o9', '4')", []),
            ("INSERT INTO i (id, hid, org_id, amt) VALUES ('i3', 'h2', 'o2', '5')", []),
            ("INSERT INTO i (id, hid, org_id, amt) VALUES ('i4', 'h2', 'o7', '6')", []),
        ]
        for sql, params in rows:
            r = sup.execute_sql(sql, params)
            self.assertTrue(r["ok"], r)

    def test_join_where_col_neq_excludes_matching_org_ids(self) -> None:
        self._seed_hosts_instances()
        sql = (
            "SELECT i.id AS iid FROM h JOIN i ON h.id = i.hid "
            "WHERE h.org_id <> i.org_id"
        )
        r = sup.execute_sql(sql)
        self.assertTrue(r["ok"], r)
        ids = sorted(row["iid"] for row in r["rows"])
        self.assertEqual(ids, ["i2", "i4"])

    def test_count_star_with_where_on_join(self) -> None:
        self._seed_hosts_instances()
        sql = (
            "SELECT COUNT(*) AS n FROM h JOIN i ON h.id = i.hid "
            "WHERE h.org_id <> i.org_id"
        )
        r = sup.execute_sql(sql)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["rows"][0]["n"], "2")

    def test_group_by_aggregate_over_join(self) -> None:
        self._seed_hosts_instances()
        sql = (
            "SELECT h.org_id AS org, COUNT(*) AS n, SUM(i.amt) AS s "
            "FROM h JOIN i ON h.id = i.hid "
            "GROUP BY h.org_id ORDER BY org"
        )
        r = sup.execute_sql(sql)
        self.assertTrue(r["ok"], r)
        by_org = {row["org"]: row for row in r["rows"]}
        self.assertEqual(by_org["o1"]["n"], "2")
        self.assertEqual(by_org["o1"]["s"], "7")
        self.assertEqual(by_org["o2"]["n"], "2")
        self.assertEqual(by_org["o2"]["s"], "11")


class TestLidbPinIssue93(unittest.TestCase):
    def test_ci_lidb_pin_matches_issue93_fix(self) -> None:
        sha = subprocess.check_output(
            ["python3", "scripts/resolve-li-ci-pin.py", "lidb"],
            cwd=REPO,
            text=True,
        ).strip()
        self.assertEqual(sha, ISSUE93_LIDB_PIN)


if __name__ == "__main__":
    unittest.main()