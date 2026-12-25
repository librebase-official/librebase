#!/usr/bin/env bash
# Verify all librebase + licontainer .li sources with lic check (v0.4.0+).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO="$(cd "$ROOT/.." && pwd)"
LIC="${LIC:-}"
if [[ -z "$LIC" && -n "${LIC_ROOT:-}" && -x "${LIC_ROOT}/bin/lic" ]]; then
  LIC="${LIC_ROOT}/bin/lic"
fi
if [[ -z "$LIC" ]] && command -v lic >/dev/null 2>&1; then
  LIC="$(command -v lic)"
fi
if [[ -z "$LIC" || ! -x "$LIC" ]]; then
  echo "error: set LIC or LIC_ROOT (need lic >= 0.4.0 on PATH)" >&2
  exit 1
fi

mapfile -t LI_FILES < <(
  cat <<EOF
${REPO}/src/lib.li
${ROOT}/packages/li-container/src/seam.li
${ROOT}/packages/li-container/src/runerr.li
${ROOT}/packages/li-container/src/lib.li
${ROOT}/packages/li-container/src/bundle.li
${ROOT}/packages/li-container/src/state.li
${ROOT}/packages/li-container/li-tests/smoke/builds.li
${ROOT}/packages/li-container-run/src/runtime.li
${ROOT}/packages/li-container-run/src/main.li
${ROOT}/packages/li-container-run/li-tests/smoke/builds.li
${ROOT}/packages/li-container-run/li-tests/integration/busybox.li
${ROOT}/packages/li-container-cli/src/main.li
${ROOT}/packages/li-container-cli/li-tests/smoke/builds.li
${ROOT}/packages/li-container-cri/src/main.li
${ROOT}/packages/li-container-cri/li-tests/smoke/builds.li
${ROOT}/packages/li-containerd/src/main.li
${ROOT}/packages/li-containerd/li-tests/smoke/builds.li
${ROOT}/packages/li-container-img/src/lib.li
${ROOT}/packages/li-container-img/li-tests/smoke/builds.li
EOF
)

cd "$REPO"
fail=0
for f in "${LI_FILES[@]}"; do
  if [[ ! -f "$f" ]]; then
    echo "missing: $f" >&2
    fail=1
    continue
  fi
  rel="${f#"$REPO"/}"
  echo "lic check: $rel"
  if ! "$LIC" check "$f" --format=json 2>/dev/null | python3 -c "
import json, sys
d = json.load(sys.stdin)
errs = [x for x in d.get('diagnostics', []) if x.get('severity') == 'error']
if not d.get('ok', False) or errs:
    for e in errs:
        print(f\"  {e.get('code')}: {e.get('message')}\", file=sys.stderr)
    sys.exit(1)
"; then
    fail=1
    echo "FAIL: $rel" >&2
  fi
done

if [[ "$fail" -ne 0 ]]; then
  echo "licontainer lic check: FAILED" >&2
  exit 1
fi

echo "licontainer lic check: ok (${#LI_FILES[@]} files, lic=$("$LIC" --version 2>/dev/null || echo lic))"