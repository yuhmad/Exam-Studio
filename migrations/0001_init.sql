-- Exam Studio v1.2.0 — Initial Cloudflare D1 Cloud Sync Schema
-- Matches docs/v1.2/CLOUD-SYNC-ARCHITECTURE.md §4 (pure SQLite DDL only).
-- Strict 3-subject scope: it3190, it3180, it3120 (enforced via shared/sync-contract.ts).

-- Users (internal opaque UUID; never use email as PK)
CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,
  provider TEXT NOT NULL DEFAULT 'google',
  provider_sub TEXT NOT NULL,
  email TEXT NOT NULL,
  email_verified INTEGER NOT NULL CHECK (email_verified IN (0, 1)),
  display_name TEXT,
  avatar_url TEXT,
  created_at_ms INTEGER NOT NULL,
  updated_at_ms INTEGER NOT NULL,
  UNIQUE (provider, provider_sub)
);

-- Short-lived single-use OIDC PKCE + state + nonce records (TTL 10 min)
CREATE TABLE IF NOT EXISTS oauth_states (
  state_hash TEXT PRIMARY KEY,
  code_verifier TEXT NOT NULL,
  nonce TEXT NOT NULL,
  return_to TEXT NOT NULL,
  device_id TEXT,
  expires_at_ms INTEGER NOT NULL,
  created_at_ms INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_oauth_states_expires ON oauth_states (expires_at_ms);

-- Opaque SHA-256 hashed server-side sessions
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  device_id TEXT,
  user_agent_short TEXT,
  created_at_ms INTEGER NOT NULL,
  last_seen_at_ms INTEGER NOT NULL,
  idle_expires_at_ms INTEGER NOT NULL,
  expires_at_ms INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions (user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions (expires_at_ms);

-- Registered client devices per user (metadata only, for account export/diagnostics)
CREATE TABLE IF NOT EXISTS user_devices (
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  device_id TEXT NOT NULL,
  label TEXT,
  first_seen_at_ms INTEGER NOT NULL,
  last_seen_at_ms INTEGER NOT NULL,
  PRIMARY KEY (user_id, device_id)
);

-- Per-user monotonic revision watermark
CREATE TABLE IF NOT EXISTS user_sync_state (
  user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  current_rev INTEGER NOT NULL DEFAULT 0 CHECK (current_rev >= 0),
  min_valid_rev INTEGER NOT NULL DEFAULT 0 CHECK (min_valid_rev >= 0),
  active_record_count INTEGER NOT NULL DEFAULT 0 CHECK (active_record_count >= 0),
  approx_bytes INTEGER NOT NULL DEFAULT 0 CHECK (approx_bytes >= 0),
  last_compacted_at_ms INTEGER,
  updated_at_ms INTEGER NOT NULL
);

-- Unified entity + tombstone table
CREATE TABLE IF NOT EXISTS sync_records (
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  entity_type TEXT NOT NULL,
  entity_key TEXT NOT NULL,
  subject_id TEXT,
  deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
  is_immutable INTEGER NOT NULL DEFAULT 0 CHECK (is_immutable IN (0, 1)),
  payload_json TEXT,
  payload_bytes INTEGER NOT NULL DEFAULT 0,
  server_rev INTEGER NOT NULL CHECK (server_rev >= 1),
  hlc TEXT NOT NULL,
  schema_version INTEGER NOT NULL DEFAULT 1,
  updated_by_device_id TEXT NOT NULL,
  updated_at_ms INTEGER NOT NULL,
  deleted_at_ms INTEGER,
  PRIMARY KEY (user_id, entity_type, entity_key)
);
CREATE INDEX IF NOT EXISTS idx_sync_records_pull ON sync_records (user_id, server_rev);
CREATE INDEX IF NOT EXISTS idx_sync_records_tombstone ON sync_records (user_id, deleted, deleted_at_ms);

-- Push idempotency ledger (lazy-pruned after 7 days)
CREATE TABLE IF NOT EXISTS sync_idempotency (
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  idempotency_key TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_key TEXT NOT NULL,
  status TEXT NOT NULL,
  server_rev INTEGER,
  created_at_ms INTEGER NOT NULL,
  PRIMARY KEY (user_id, idempotency_key)
);
CREATE INDEX IF NOT EXISTS idx_sync_idempotency_created ON sync_idempotency (user_id, created_at_ms);

-- Lightweight fixed-window rate limit buckets (key = hashed IP or userId + route class)
CREATE TABLE IF NOT EXISTS rate_limits (
  bucket_key TEXT PRIMARY KEY,
  window_start_ms INTEGER NOT NULL,
  count INTEGER NOT NULL CHECK (count >= 0)
);
CREATE INDEX IF NOT EXISTS idx_rate_limits_window ON rate_limits (window_start_ms);
