-- OSS connector framework (Batch 1): org connections + append-only audit log + write drafts

CREATE TABLE IF NOT EXISTS org_connectors (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL,
  connector_kind TEXT NOT NULL,
  label TEXT,
  status TEXT NOT NULL DEFAULT 'active',
  config_json TEXT NOT NULL DEFAULT '{}',
  credentials_enc TEXT,
  kms_key_id TEXT,
  connected_at TEXT,
  disconnected_at TEXT,
  last_test_at TEXT,
  last_test_ok INTEGER,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(org_id, connector_kind)
);

CREATE INDEX IF NOT EXISTS idx_org_connectors_org ON org_connectors(org_id);
CREATE INDEX IF NOT EXISTS idx_org_connectors_org_status ON org_connectors(org_id, status);

CREATE TABLE IF NOT EXISTS connector_audit_log (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL,
  connector_id TEXT,
  connector_kind TEXT NOT NULL,
  direction TEXT NOT NULL,
  action TEXT NOT NULL,
  actor_id TEXT,
  payload_json TEXT,
  payload_hash TEXT,
  approval_id TEXT,
  result_code TEXT,
  result_hint TEXT,
  result_retryable INTEGER,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_connector_audit_org ON connector_audit_log(org_id, created_at);
CREATE INDEX IF NOT EXISTS idx_connector_audit_connector ON connector_audit_log(connector_id, created_at);

CREATE TABLE IF NOT EXISTS connector_write_drafts (
  id TEXT PRIMARY KEY,
  org_id TEXT NOT NULL,
  bot_id TEXT NOT NULL,
  connector_kind TEXT NOT NULL,
  connector_id TEXT NOT NULL,
  operation TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  approval_id TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft',
  executed_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  created_by TEXT
);

CREATE INDEX IF NOT EXISTS idx_connector_write_drafts_bot ON connector_write_drafts(org_id, bot_id);