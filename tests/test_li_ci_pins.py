"""CI pin table must match workflow checkouts (docs are source of truth)."""
from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LICONTAINER_WF = ROOT / ".github/workflows/licontainer-build.yml"


class TestLiCiPins(unittest.TestCase):
    def test_resolve_lic_lidb_lis_pins(self) -> None:
        for dep in ("lic", "lidb", "lis"):
            sha = subprocess.check_output(
                ["python3", "scripts/resolve-li-ci-pin.py", dep],
                cwd=ROOT,
                text=True,
            ).strip()
            self.assertEqual(len(sha), 40, dep)
            self.assertRegex(sha, r"^[0-9a-f]{40}$", dep)

    def test_licontainer_workflow_matches_lic_pin(self) -> None:
        text = LICONTAINER_WF.read_text(encoding="utf-8")
        doc_pin = subprocess.check_output(
            ["python3", "scripts/resolve-li-ci-pin.py", "lic"],
            cwd=ROOT,
            text=True,
        ).strip()
        m = re.search(
            r"repository:\s*li-langverse/lic\s*\n(?:\s+.+\n)*?\s+ref:\s*([0-9a-f]{40})",
            text,
        )
        self.assertIsNotNone(m, "licontainer-build.yml must set ref: on li-langverse/lic checkout")
        self.assertEqual(
            m.group(1).lower(),
            doc_pin,
            "licontainer workflow ref must match docs/li-dependency-pins.md lic CI pin",
        )


if __name__ == "__main__":
    unittest.main()