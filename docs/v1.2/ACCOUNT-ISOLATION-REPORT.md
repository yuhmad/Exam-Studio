# Account Isolation & Local Storage Boundary Report — Exam Studio v1.2.0

- **Branch:** `feature/cloud-sync`
- **Primary Test Evidence:** [sync-scenarios.test.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/tests/integration/sync-scenarios.test.ts) (S1, S3, S10–S12, S17, S18) and [data-migration-v11.test.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/tests/integration/data-migration-v11.test.ts) (S2, S15)
- **Synthetic Identities:** `alice@example.com` (`sub-alice-001`) and `bob@example.com` (`sub-bob-002`) — zero real accounts or secrets.

## Isolation Guarantees Verified

| Boundary | Mechanism | Verification Evidence | Result |
| --- | --- | --- | --- |
| IndexedDB database per namespace | Guest uses `exam_studio_v1`; signed-in accounts use `exam_studio_acct_<sha256_24('es-user:' + userId)>` (no email or raw `userId`/`sub` in DB name or `exam-studio:active-namespace`). | S1, S10–S12 asserted exact guest DB name `exam_studio_v1`, regex `/^exam_studio_acct_[0-9a-f]{24}$/`, and distinct DB names for Alice vs. Bob. | PASS |
| Transparent `db` `Proxy` & `liveQuery` switching | `switchToAccountDatabase()` closes any prior *different* account DB instance, detaches its outbox listener, switches the proxy target, and updates `activeNamespace`; `switchToGuestDatabase()` closes the account DB while preserving it on disk for `keep_local` logout. | S10–S12 switched `Alice → Guest → Bob → Alice`: Guest saw `0` of Alice's bookmarks/attempts; Bob saw `0` bookmarks and `observeClosedExamAttempts('it3190')` emitted `0` rows while Alice had a submitted `it3190` attempt. | PASS |
| Pending outbox isolation across logout / account switch | Each account database owns its own `_syncOutbox`, `_syncMeta`, `_syncEntityMeta`, `_syncTombstones`, `_syncConflicts`, and `_migrationJournal`. | S10–S12 left `it3190:it3190-q-alice-secret` queued (`1` row) in Alice's outbox before switching to Guest and signing in as Bob. Bob synced his own bookmark (`it3180:it3180-q-bob-only`); inspecting D1 `sync_records WHERE user_id = bobId` and Bob's `/api/account/export` showed **0** Alice keys. Re-opening Alice preserved the queued bookmark and flushed it cleanly (`0` pending after sync). | PASS |
| Cloud data export & secret omission | Server-side query strictly scoped to authenticated session `user_id`; public allowlisted profile only. | S17 confirmed Alice's export included exclusively `it3190:it3190-q-a` and contained no `provider_sub`, `token_hash`, raw `sub-alice-001`, or Bob records. | PASS |
| Account deletion blast radius | `DELETE /api/account` requires exact `DELETE_MY_CLOUD_DATA` confirmation and cascades strictly by `user_id`. | S18 deleted Alice's cloud data, confirmed Alice's second device immediately received `401` (`reauth_required`), and confirmed Bob's cloud export still contained `it3180:it3180-q-b`. | PASS |
| Local-only files & device presentation preferences | `customPdfs` excluded from middleware registry; `readingProgress` with `isCustomPdf: true` filtered on read/write/delete/`clear()`/migration; `zoomPercent` and `appSettings` presentation fields stripped by wire projections (`strict()` Zod schemas). | S3 and S2 verified private custom PDF binary blobs, custom PDF `readingProgress`, `theme`/`fontSize`, and `zoomPercent` stayed exclusively local and never appeared in `_syncOutbox` or D1 `payload_json`. | PASS |
| Subject isolation (`it3190` / `it3180` / `it3120`) | Per-subject indexing and scoped deletion in `resetSubjectData()`. | `tests/unit/storage.test.ts` (**8 / 8 PASS**). | PASS |

## Note on Browser Context Verification

- Multi-account DOM/route re-keying (`storageNamespace` React key) and cookie clearing across real Chromium contexts are verified separately by Wave S7 Phase 2 Playwright E2E (`tests/e2e/cloud-sync.spec.ts`).
