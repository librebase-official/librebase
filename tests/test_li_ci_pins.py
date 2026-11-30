"""CI pin table must match workflow checkouts (docs are source of truth)."""
from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LICONTAINER_WF = ROOT / ".github/workflows/licontainer-build.yml"


class TestLiCiPins(unittest.TestCase):
    def test_resolve_li_container_lidb_lis_pins(self) -> None:
        for dep in ("li-container", "lidb", "lis"):
            sha = subprocess.check_output(
                ["python3", "scripts/resolve-li-ci-pin.py", dep],
                cwd=ROOT,
                text=True,
            ).strip()
            self.assertEqual(len(sha), 40, dep)
            self.assertRegex(sha, r"^[0-9a-f]{40}$", dep)

    def test_licontainer_workflow_matches_li_container_pin(self) -> None:
        text = LICONTAINER_WF.read_text(encoding="utf-8")
        doc_pin = subprocess.check_output(
            ["python3", "scripts/resolve-li-ci-pin.py", "li-container"],
            cwd=ROOT,
            text=True,
        ).strip()
        m = re.search(
            r"LI_CONTAINER_SHA:\s*\$\{\{\s*steps\.li_container_pin\.outputs\.sha\s*\}\}",
            text,
        )
        self.assertIsNotNone(
            m,
            "licontainer-build.yml must pass resolved pin as LI_CONTAINER_SHA",
        )
        m_cache = re.search(
            r"key:\s*li-container-\$\{\{\s*steps\.li_container_pin\.outputs\.sha\s*\}\}",
            text,
        )
        self.assertIsNotNone(
            m_cache,
            "licontainer cache key must include resolved li-container pin",
        )
        m_resolve = re.search(
            r"resolve-li-ci-pin\.py li-container",
            text,
        )
        self.assertIsNotNone(m_resolve, "workflow must resolve li-container pin from docs")
        self.assertEqual(len(doc_pin), 40)


if __name__ == "__main__":
    unittest.main()