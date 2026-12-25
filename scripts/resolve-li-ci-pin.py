#!/usr/bin/env python3
"""Resolve lidb/lis/lic CI pins from docs/li-dependency-pins.md."""
from __future__ import annotations

import re
import sys
from pathlib import Path

PINS_DOC = Path(__file__).resolve().parents[1] / "docs" / "li-dependency-pins.md"
SHA_ROW = re.compile(
    r"^\|\s*\*\*(?P<dep>lidb|lis)\*\*\s*\|[^|]*\|\s*`(?P<sha>[0-9a-f]{40})`\s*\|",
    re.I | re.M,
)
LIC_ROW = re.compile(
    r"^\|\s*\*\*lic\*\*\s*\|[^|]*\|\s*`v(?P<ver>[0-9.]+)`\s*\(`(?P<sha>[0-9a-f]{12})`\)\s*\|",
    re.I | re.M,
)


def resolve(dep: str) -> str:
    text = PINS_DOC.read_text(encoding="utf-8")
    key = dep.lower()
    if key == "lic":
        m = LIC_ROW.search(text)
        if not m:
            raise SystemExit(f"could not parse lic version pin from CI pins table in {PINS_DOC}")
        return m.group("ver").lower()
    for m in SHA_ROW.finditer(text):
        if m.group("dep").lower() == key:
            return m.group("sha").lower()
    raise SystemExit(f"could not parse {dep} pin from CI pins table in {PINS_DOC}")


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in ("lic", "lidb", "lis"):
        raise SystemExit("usage: resolve-li-ci-pin.py <lic|lidb|lis>")
    print(resolve(sys.argv[1]))


if __name__ == "__main__":
    main()