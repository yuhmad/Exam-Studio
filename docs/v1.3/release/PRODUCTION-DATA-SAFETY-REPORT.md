# Production Data Safety Report — Exam Studio v1.3.0

- **Production D1 Database:** `exam-studio-sync-db`
- **Verification Date (UTC):** `2026-12-10T00:15Z`
- **Privacy Guarantee:** Zero user PII, emails, profiles, cookies, secrets, or individual answers read or exported. Only aggregate table `COUNT(*)` metadata queried.

## 1. Schema & Protocol Invariants (Wave F1.1)

| Layer | v1.2.0 Baseline | v1.3.0 Deployed | Migration Required? |
| --- | :---: | :---: | :---: |
| Client IndexedDB (`DB_SCHEMA_VERSION`) | `2` | `2` | None (additive fields only) |
| Local JSON Backup (`BACKUP_SCHEMA_VERSION`) | `1` | `2` (`upgradeV1ToV2()`) | Backward-compatible import; fail-closed on v1.2 |
| D1 Schema (`migrations/0001_init.sql`) | `1` migration applied | `1` migration applied | None (`No migrations to apply!`; `subject_id TEXT`, no `CHECK`) |
| Sync Protocol (`SYNC_PROTOCOL_VERSION`) | `1` | `1` | None (capability-negotiated via `X-Exam-Studio-Sync-Caps`) |
| Cloud Sync App Version | `1.2.0` | `1.3.0` | Verified live on `/api/health` |
| OAuth Secret Names on `exam-studio` | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Untouched (never echoed or overwritten) |

## 2. Pre-Deploy vs Post-Deploy Non-PII Aggregate D1 Counts

| Table | Pre-Deploy (`v1.2.0`, `5b3da42c`) | Post-Deploy (`v1.3.0`, `62c53de7`) | Delta |
| --- | ---: | ---: | ---: |
| `d1_migrations` | `1` | `1` | `0` |
| `users` | `1` | `1` | `0` |
| `user_devices` | `3` | `3` | `0` |
| `user_sync_state` | `1` | `1` | `0` |
| `sync_records` | `37` | `37` | `0` |
| `sync_records` (`subject_id = 'it3100'`) | `0` | `0` | `0` |
| `sessions` | `2` | `2` | `0` |

## 3. Existing Tables Verified Present

`['_cf_KV', 'd1_migrations', 'oauth_states', 'rate_limits', 'sessions', 'sync_idempotency', 'sync_records', 'user_devices', 'user_sync_state', 'users']`

## 4. Safety Verdict

**PASS** — Zero destructive operations, zero D1 rows lost/mutated, zero schema breakage, zero production credentials altered. Rollback compatibility analysis (including the critical `it3100_rows > 0` forward-hotfix rule) is documented in `V1.3-ROLLBACK-RUNBOOK.md`.
