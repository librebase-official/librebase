# Changelog

## Unreleased

### 2026-12-25

- Bumped **lidb** CI pin to `4abcb2ce394b169d728b06d66f5b2d4ca9b8a1e1` (GitLab `main`, pipeline 292). Added `scripts/checkout-li-gitlab.sh`, GitLab checkout for OLTP compare, and a `lidb-sql-regression` job that runs `lidb_native_catalog_exec_test` and `tests/test_lidb_sql_issue93.py`. Closes [#93](https://github.com/librebase-official/librebase/issues/93).

- **MCP env:** `LIBREBASE_MCP_TOKEN` is the canonical stdio-bridge bearer env var. `LIBREBASE_MCP_KEY` remains supported as a deprecated alias (token wins when both are set; one-line stderr warning when only the old name is used). Public agent docs (`llms.txt`, `/.well-known/mcp.json`, `/for-agents`) document `LIBREBASE_MCP_TOKEN` and hosted `Authorization: Bearer` auth.
- SDD `wave-a-native-io`: all Wave A contracts hard-gated (no soft skips); live 6/6 pass — [docs/release-notes/2026-07-30-wave-a-native-io-sdd.md](docs/release-notes/2026-07-30-wave-a-native-io-sdd.md)
- Librebase Admin API in-repo (`admin-api/`) — product management backend
- Studio `/setup` and `/admin` routes
- `@librebase/cli` and `@librebase/mcp` packages
- Capability matrix + parity plan docs
- Rename operator client from liorg → Librebase Admin branding
