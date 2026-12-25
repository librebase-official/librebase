"""CI pin table must match licontainer workflow (docs are source of truth)."""
from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LICONTAINER_WF = ROOT / ".github/workflows/licontainer-build.yml"


class TestLiCiPins(unittest.TestCase):
    def test_resolve_lic_lidb_lis_pins(self) -> None:
        lic_ver = subprocess.check_output(
            ["python3", "scripts/resolve-li-ci-pin.py", "lic"],
            cwd=ROOT,
            text=True,
        ).strip()
        self.assertEqual(lic_ver, "0.4.0")
        for dep in ("lidb", "lis"):
            sha = subprocess.check_output(
                ["python3", "scripts/resolve-li-ci-pin.py", dep],
                cwd=ROOT,
                text=True,
            ).strip()
            self.assertEqual(len(sha), 40, dep)
            self.assertRegex(sha, r"^[0-9a-f]{40}$", dep)

    def test_licontainer_workflow_matches_lic_pin(self) -> None:
        text = LICONTAINER_WF.read_text(encoding="utf-8")
        doc_ver = subprocess.check_output(
            ["python3", "scripts/resolve-li-ci-pin.py", "lic"],
            cwd=ROOT,
            text=True,
        ).strip()
        self.assertIn(f'LIC_VERSION: "{doc_ver}"', text)
        self.assertIn("lic-0.4.0-linux-amd64.tar.gz", text)
        self.assertIn("sha256sum -c", text)
        self.assertNotIn("LI_CONTAINER_DEPLOY_TOKEN", text)
        self.assertNotIn("continue-on-error: true", text)


if __name__ == "__main__":
    unittest.main()