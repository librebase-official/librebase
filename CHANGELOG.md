# Changelog

## Unreleased

### 2026-12-25

- Staging metadata store moved from Postgres (`postgres:16-alpine`) to **lidb**: OSS `admin-api` accepts `LIBREBASE_LIDB_URL` (HTTP supervisor or local embed), staging compose and `deploy/deploy-staging.py` wire a `lidb` service, and hardcoded staging secrets were removed in favor of `.env.staging` (see `deploy/compose/.env.staging.example`). OLTP compare workflow unchanged (Postgres baseline only).
- Pinned `lic` to `v0.4.0` (`8299b11753ea`) with SHA-256 verified CI downloads, and renewed all 19 `.li` contracts for the v0.4.0 rules ([#110](https://github.com/librebase-official/librebase/pull/110), `04549645`).
- Added `vX.Y.Z` tags on version bump in `version-bump.yml`, documented the self-hosting upgrade path in `docs/self-hosting.md` (#89), and prepared npm and PyPI MCP package metadata (#91, #92) ([#119](https://github.com/librebase-official/librebase/pull/119), `81ae7a9b`).
- Added the Apache-2.0 root `LICENSE` and wired it into `mcp/pyproject.toml` and `packages/mcp/package.json` ([#120](https://github.com/librebase-official/librebase/pull/120), `5d357f91`).
- Added the shared connector framework: KMS-sealed org credentials, org-admin connect, test and disconnect endpoints, an approval gate, an audit log, and dynamic MCP tool exposure ([#121](https://github.com/librebase-official/librebase/pull/121), `31a68c52`).
- Added all six connector adapters with mocked HTTP tests and dynamic MCP tools: DATEV (#69), Microsoft 365 (#70), Assfinet (#71), Personio (#72), GxP eQMS/DMS (#73) and TMS/WMS intake (#74) ([#122](https://github.com/librebase-official/librebase/pull/122), `e00963b3`).
- Created tags `npm-v0.1.51` and `mcp-py-v0.1.51` on `7e5a2cbd`. Both publish runs failed because PyPI and npm trusted publishing is not set up yet, so neither package is published.
- REST array filters for `cs`, `cd`, `ov`, and `eq`, and HTTP 400 from `/v1/sql` when lidb is unavailable ([#123](https://github.com/librebase-official/librebase/pull/123), `594eb0f`).
- Bumped **lidb** CI pin to `4abcb2ce394b169d728b06d66f5b2d4ca9b8a1e1` (GitLab `main`, pipeline 292). Added `scripts/checkout-li-gitlab.sh`, GitLab checkout for OLTP compare, and a `lidb-sql-regression` job that runs `lidb_native_catalog_exec_test` and `tests/test_lidb_sql_issue93.py`. Closes [#93](https://github.com/librebase-official/librebase/issues/93).

- **MCP env:** `LIBREBASE_MCP_TOKEN` is the canonical stdio-bridge bearer env var. `LIBREBASE_MCP_KEY` remains supported as a deprecated alias (token wins when both are set; one-line stderr warning when only the old name is used). Public agent docs (`llms.txt`, `/.well-known/mcp.json`, `/for-agents`) document `LIBREBASE_MCP_TOKEN` and hosted `Authorization: Bearer` auth.
- SDD `wave-a-native-io`: all Wave A contracts hard-gated (no soft skips); live 6/6 pass — [docs/release-notes/2026-07-30-wave-a-native-io-sdd.md](docs/release-notes/2026-07-30-wave-a-native-io-sdd.md)
- Librebase Admin API in-repo (`admin-api/`) — product management backend
- Studio `/setup` and `/admin` routes
- `@librebase/cli` and `@librebase/mcp` packages
- Capability matrix + parity plan docs
- Rename operator client from liorg → Librebase Admin branding