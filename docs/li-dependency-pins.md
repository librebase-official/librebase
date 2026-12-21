# Li dependency pins (Librebase — lidb / lis)

**Last audit:** 2026-11-30  
**Rule:** Edit Li packages in sibling checkouts; bump pins here; flip matrix ✅ only after Wave A harness green. Do not vendor forks into librebase.  
**Post–Wave-A:** [parity-roadmap-v2](sdd/specs/parity-roadmap-v2/design.md) — new surface requires **self-hosted `lic` ≥ pin** ([wave-0](sdd/specs/parity-roadmap-v2/wave-0-lic-spine.md)).

## CI pins (GitHub Actions — full 40-char commit SHAs)

Public mirrors: `li-langverse/lidb`, `li-langverse/lis` on GitHub. **li-container** is fetched from GitLab read-only (`git-ro.lilangverse.xyz`). Workflows parse this table only (short SHAs fail checkout).

| Dep | Repository | Pin |
|-----|------------|-----|
| **li-container** | `git-ro.lilangverse.xyz/li-langverse/li-container` | `63ba8515c4b68cbdfa01135b00f5a6cffefafb17` |
| **lidb** | `li-langverse/lidb` | `675db587e0cc29955f3971fbad8a0df1bc7a01ba` |
| **lis** | `li-langverse/lis` | `274773779d80a564872dc5cf73c3a1e1d5325348` |

**licontainer:** [`.github/workflows/licontainer-build.yml`](../.github/workflows/licontainer-build.yml) shallow-fetches **li-container** at the pin above (deploy token secrets `LI_CONTAINER_DEPLOY_USER`, `LI_CONTAINER_DEPLOY_TOKEN`). Repo root matches former `lic` `packages/li-container` (includes `native/li_rt_container.c`). **lic** is not checked out for this workflow — only the self-hosted `lic` compiler on the runner/`LIC_ROOT` builds librebase `.li` packages.

## Sibling paths (dev / harness)

| Package | Default path | Env |
|---------|--------------|-----|
| **lic** (self-host) | `../li/lic-parity-w0` | `LIC_ROOT` / `LI_REPO_ROOT` |
| lidb | `../li/lidb` relative to librebase, or absolute below | `LIDB_ROOT` |
| lis | `../li/lis` | `PATH` (`lis` CLI) or `LIS_ROOT` |
| li-oauth | `../li-oauth` | lip later |
| li-edge | `../li-edge` | lip later |
| li-httpd | `../li/li-httpd` | lip / compose later |

**This machine (audit):**

| Dep | Absolute path | Git (branch @ SHA) | Notes |
|-----|---------------|--------------------|-------|
| **lic** | `C:\Users\Julian\Documents\Programming\li\lic-parity-w0` | `main` @ `1a466a6` | Wave 0 gate: stage0 build + `li-tests/self_host_parity/run_token_parity.sh` |
| **li-container** | GitLab `li-langverse/li-container` | `63ba8515c4b68cbdfa01135b00f5a6cffefafb17` | Same tree as lic `main` `f577dd4200301122ad177c7521664c6286c63280` `packages/li-container`; CI pin above |
| lidb | `C:\Users\Julian\Documents\Programming\li\lidb` | `main` @ `675db587e0cc29955f3971fbad8a0df1bc7a01ba` | Same as **CI pins** (OLTP hard gate) |
| lidb (PH-DB-7 footprint) | same checkout | `main` @ `675db587e0cc29955f3971fbad8a0df1bc7a01ba` | Lean RSS gate + `lidb-bench --profile librebase-lean` |
| lis | `C:\Users\Julian\Documents\Programming\li\lis` | `main` @ `274773779d80a564872dc5cf73c3a1e1d5325348` | Same as **CI pins** (HTTP compare when enabled) |
| li-oauth | `C:\Users\Julian\Documents\Programming\li-oauth` | `main` @ `92501c6` | OAuth scaffold |
| li-edge | `C:\Users\Julian\Documents\Programming\li-edge` | `main` @ `7ed02b5` | Merged to main: `scripts/invoke.py` real runtime (Wave 7); set `LI_EDGE_ROOT` or sibling auto-discover |
| li-httpd | `C:\Users\Julian\Documents\Programming\li\li-httpd` | `main` @ `3b7472e` | Compose stub: `deploy/edge/librebase.httpd.toml` |

**lis tip note:** CI and dev use one full-SHA pin on `main` (see **CI pins**).

## Footprint / PH-DB-7 (64 MB aim)

| Check | Where | Pin / gate |
|-------|-------|------------|
| OLTP SQL hard gate | [`.github/workflows/oltp-compare.yml`](../.github/workflows/oltp-compare.yml) | lidb @ **`675db587e0cc29955f3971fbad8a0df1bc7a01ba`** (`engine_execjson`, `check_gate.py`) |
| Lean RSS ≤ 64 MB steady | lidb `scripts/smoke.sh` + `lidb-bench --profile librebase-lean` | lidb @ **`675db587e0cc29955f3971fbad8a0df1bc7a01ba`** (PH-DB-7 merged to main) |
| Honesty doc | [lidb `docs/footprint.md`](https://gitlab.lilangverse.xyz/li-langverse/lidb/-/blob/main/docs/footprint.md) | Targets are **aims** until PH-DB-7 CI publishes green RSS rows |
| Marketing unlock | [`benchmarks/oltp-compare/MARKETING_UNLOCK.md`](../benchmarks/oltp-compare/MARKETING_UNLOCK.md) | Requires measured RSS **or** keep “64 MB aim” copy forever |

**Linux-only:** PH-DB-7 RSS sampling uses `/proc` (or macOS `ps`) inside lidb — run on Ubuntu CI or Linux VM; Windows dev can document pin + workflow path without local green RSS. Registry-min **256 MB** gate remains the interim engineering ceiling per [product rules](../.cursor/rules/librebase-product.mdc).

## Harness requires ≥

Wave A (`scripts/parity_runner.py`) needs:

1. `LIDB_ROOT` pointing at a lidb tree that can embed / migrate
2. `lis` on `PATH` (or `LIS_ROOT`) + registry server (or `python routes/registry/server.py`)
3. `LI_PROFILE=librebase`, `LI_JWT_SECRET`, `LIBREBASE_PARITY_API` (default `http://127.0.0.1:54321`; use alternate port if OS-blocked)

Without Li: runner exits **0** with `status: skipped`, `reason: no_lidb` — not a production pass.

**Evidence (2026-08-10):** live run on merged main — **12 pass / 0 fail**, one honest skip (P-AUTH-04, GitHub OAuth — needs `PARITY_OAUTH=1` + live secrets). P-SQL-01, P-REST-01, P-AUTH-01..03, P-STO-01/02, P-FN-01 (li-edge), P-RLS-01, P-IO-01 (export/import), P-RT-01/02. API `:54321`, WS `:54323`. See [`tests/parity/last-report.json`](../tests/parity/last-report.json).

## Known follow-ups (honest, not v1 blockers)

Tracked in [parity-roadmap-v2](sdd/specs/parity-roadmap-v2/design.md):

| Contract | Wave | Note | Home |
|----------|------|------|------|
| Engine RLS | W1 | Policies still lis Python until engine claims | lidb |
| Native WAL changefeed rows | W2 | JSONL notify MVP for realtime | lis + lidb |
| Migrate POLICY / UNIQUE / multi-col | W3 | Allowlisted CREATE TABLE + single-col INDEX only | lidb |
| Li REST rewrite | W4 | Python `/rest/v1` MVP | lis |
| GoTrue `/auth/v1` + OAuth | W5 | `/v1/auth` only | lis + li-oauth |
| S3-shaped Storage | W6 | Filesystem MVP | lis |
| Edge real runtime | W7 | Done — li-edge invoke (not Deno) | li-edge |
| Pooler | W8 | Matrix ❌ or li-pool | li-pool |
| PITR / branching | W9 | Matrix ❌ or lidb | lidb |
| Billing entitlements | W10 | Studio/Admin gates | librebase |

## Process

1. Implement in Li repo → commit/PR there  
2. Update SHA in this file  
3. `python scripts/parity_runner.py` (with stack up) → matrix ✅ only on pass  
