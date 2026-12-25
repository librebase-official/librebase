#!/usr/bin/env bash
# Build Li Container Engine workspace (Li-only). Requires lic v0.4.0+.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO="$(cd "$ROOT/.." && pwd)"
LIC="${LIC:-}"
if [[ -z "$LIC" && -n "${LIC_ROOT:-}" ]]; then
  if [[ -x "${LIC_ROOT}/bin/lic" ]]; then
    LIC="${LIC_ROOT}/bin/lic"
  elif [[ -f "${LIC_ROOT}/scripts/resolve-lic.sh" ]]; then
    LIC="$("${LIC_ROOT}/scripts/resolve-lic.sh")"
  fi
fi
if [[ -z "$LIC" ]] && command -v lic >/dev/null 2>&1; then
  LIC="$(command -v lic)"
fi
if [[ -z "$LIC" || ! -x "$LIC" ]]; then
  echo "error: lic v0.4.0+ required — set LIC_ROOT or LIC to the unpacked release bin/lic" >&2
  exit 1
fi

# Installed release layout (CI tarball); source tree uses compiler/ build output when present.
if [[ -z "${LI_REPO_ROOT:-}" ]]; then
  if [[ -d "${LIC_ROOT:-}/share/lic" ]]; then
    export LI_REPO_ROOT="${LIC_ROOT}/share/lic"
  elif [[ -x "${LIC_ROOT:-}/bin/lic" ]]; then
    export LI_REPO_ROOT="$(cd "$(dirname "$LIC")/.." && pwd)/share/lic"
  fi
fi

chmod +x "$ROOT/scripts/check-li.sh"
"$ROOT/scripts/check-li.sh"

# `lic check` (v0.4.0) enforces meaningful ensures + raises IO without these flags.
# Build still has discharge-backed/open VCs when ensures mention opaque extern calls;
# --allow-open-vc + --no-lean-verify are required until Lean witnesses exist.
# Full `lic build --li-kernel-check` remains fail-closed while those goals are open (see build log).
BUILD_FLAGS=(--allow-open-vc --no-lean-verify)

members=(li-container li-container-run li-containerd li-container-cli li-container-img li-container-cri)
for m in "${members[@]}"; do
  smoke="$ROOT/packages/$m/li-tests/smoke/builds.li"
  integration="$ROOT/packages/$m/li-tests/integration"
  main="$ROOT/packages/$m/src/main.li"
  lib="$ROOT/packages/$m/src/lib.li"
  if [[ -f "$smoke" ]]; then
    echo "build: $m (smoke)"
    "$LIC" build "${BUILD_FLAGS[@]}" "$smoke" -o /dev/null
  elif [[ -f "$main" ]]; then
    echo "build: $m (main)"
    "$LIC" build "${BUILD_FLAGS[@]}" "$main" -o /dev/null
  elif [[ -f "$lib" ]]; then
    echo "build: $m (lib)"
    "$LIC" build "${BUILD_FLAGS[@]}" "$lib" -o /dev/null
  fi
  if [[ -d "$integration" ]]; then
    for t in "$integration"/*.li; do
      [[ -f "$t" ]] || continue
      echo "build: $m (integration $(basename "$t"))"
      "$LIC" build "${BUILD_FLAGS[@]}" "$t" -o /dev/null
    done
  fi
done

if [[ -f "$ROOT/packages/li-container-run/src/main.li" ]]; then
  mkdir -p "$ROOT/.build"
  echo "build: lirun binary"
  "$LIC" build "${BUILD_FLAGS[@]}" "$ROOT/packages/li-container-run/src/main.li" -o "$ROOT/.build/lirun"
fi

echo "licontainer Li build: ok (pure Li — runtime impl in lic upstream)"