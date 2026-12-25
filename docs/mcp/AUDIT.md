# Librebase MCP audit (2026-10-18)

## Surfaces (three different servers)

| Surface | Transport | Audience | Tool count (approx.) |
| --- | --- | --- | --- |
| **Hosted** `data-studio-ui/app/api/mcp/route.ts` | Streamable HTTP `POST /api/mcp` | Production agents (Cursor remote MCP) | **22** |
| **Python stdio bridge** `mcp/librebase_mcp` | `python3 -m librebase_mcp` from a **repo checkout** (PyPI `librebase-mcp` / `uvx` prep — not published yet) | Proxies hosted `tools/list` + `tools/call` | **same as hosted** |
| **Node stdio bridge** `packages/mcp` | `node packages/mcp/src/server.js` from a **repo checkout** (`@librebase/mcp` on npm — not published yet) | Proxies hosted MCP | **same as hosted** |
| **Node dev harness** `packages/mcp-dev-harness` (private) | stdio | Local dev, parity matrix, Supabase-shaped stubs | **30+** (different names) |

**Canonical product API for agents:** hosted HTTP at `{SITE_URL}/api/mcp`, discovered via `GET /.well-known/mcp.json`.

The Node package is a **developer harness**, not the same contract as production. Do not point user-facing docs at `packages/mcp` paths on a contributor machine.

## Hosted tool catalog (source of truth)

Org / projects / runtime:

- `org_whoami`, `project_list`, `project_create`
- `auth_provider_list`, `auth_provider_upsert`
- `instance_list`, `instance_get`, `instance_create`, `instance_launch`, `instance_stop`
- `member_list`, `member_invite`, `member_update_role`
- `host_list`, `host_create`

Device flow (no MCP key on `tools/list` / `auth_start` / `auth_poll`):

- `auth_start`, `auth_poll` → browser approval at `/mcp/authorize`

KMS secrets (org-scoped key; values must not be echoed to the model):

- `key_list`, `key_create`, `key_get`, `key_decrypt`, `key_rotate`, `key_update`, `key_delete`

**Not implemented on hosted MCP today:** `migration_apply`, `sql_execute`, `table_list`, `migration_list` (these appeared in marketing/handoff copy but are not in `route.ts`).

**OSS connectors (Batch 1+):** per-connector tools (`datev_read`, `m365_write_prepare`, …) are **not** in `hosted-mcp-tools.ts`. Hosted `tools/list` merges them from `hosted-mcp-connector-tools.ts` only when `GET /org/v1/mcp/connectors` reports an active org connection (requires Bearer on `tools/list` to include connector tools).

## Stdio bridges

`packages/mcp` and `mcp/librebase_mcp` are thin proxies — no local tool catalog. Run them only from a Librebase repository checkout until LIB-150 publishes PyPI/npm packages. Auth: `LIBREBASE_MCP_TOKEN` (deprecated alias: `LIBREBASE_MCP_KEY`) or device flow (`auth_start` / `auth_poll`) via the hosted server.

## Auth & security (hosted)

- Protected calls: `Authorization: Bearer lb_mcp_*` or `lb_agt_*`.
- Public without key: `initialize`, `notifications/initialized`, `tools/list`, `tools/call` for `auth_start` / `auth_poll`.
- Rate limit: 30 req/min per IP (in-memory).
- Usage logged to admin API `POST /org/v1/mcp/usage` (best-effort).
- Requires **Admin API enabled**; otherwise `503 { "error": "Admin API disabled" }` (local Studio default without admin).

## Discovery & docs

- `GET /.well-known/mcp.json` — public, CORS `*`, points at hosted URL and `llms.txt`.
- `GET /api/mcp` — server metadata when admin enabled.
- `GET /for-agents`, `GET /llms.txt` — human/agent onboarding.

## Cursor / Cloud Agent wiring

Repo `.cursor/mcp.json` points at production with a placeholder bearer. Cursor MCP discovery **fails** until a real `lb_mcp_…` key is set (or OAuth device flow is used per agent client). In this cloud run, the `librebase` MCP namespace reports **tool discovery error** for that reason.

**Recommended Cursor config (hosted, no pasted key):**

```json
{
  "mcpServers": {
    "librebase": {
      "url": "https://app.librebase.xyz/api/mcp",
      "auth": {
        "authorization_server": "https://app.librebase.xyz/.well-known/oauth-authorization-server",
        "scopes": ["mcp"]
      }
    }
  }
}
```

Cursor opens a browser card; you **Continue with Google** (or GitHub) on `/mcp/authorize` and approve. The resulting `lb_agt_*` token is stored by Cursor — not typed into settings.

Console-issued keys work as `LIBREBASE_MCP_TOKEN` for local stdio when you skip device flow.

### Issuing or rotating a console MCP key

1. **Studio (recommended):** org admin → `/admin` → **MCP key** → **Generate new key** (revokes the previous active key).
2. **API:** `POST /org/v1/orgs/{orgId}/mcp-keys/rotate` with `Authorization: Bearer <session JWT>` (caller must have admin role on that org). Response: `{ "mcpKey": "lb_mcp_…" }` (shown once).
3. **New org:** `POST /org/v1/setup` includes an initial `mcpKey` in the JSON body.

Store the token in `LIBREBASE_MCP_TOKEN` (or Cursor env for stdio). Do not commit tokens to the repo.

## Branding / UX

- `/mcp/authorize` uses auth shell; should show bird wordmark (same as login).
- `/for-agents` updated to list real hosted tools only.

## Recommended follow-ups

1. **Parity:** Port `auth_*` + `key_*` to Python stdio, or generate tool defs from one shared manifest.
2. **SQL/migrations:** Either implement `migration_apply` / `sql_execute` on hosted MCP or remove from all handoff/marketing strings.
3. **CI:** Smoke test `tools/list` against route when admin fixture is up.
4. **Rename/clarify** `packages/mcp` README as “dev harness” to avoid confusion with `mcp/librebase_mcp`.
