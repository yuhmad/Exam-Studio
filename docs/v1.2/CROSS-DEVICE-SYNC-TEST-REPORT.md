# Cross-Device Sync Integration Test Report — Exam Studio v1.2.0

- **Branch:** `feature/cloud-sync`
- **Suites:**
  - [sync-scenarios.test.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/tests/integration/sync-scenarios.test.ts) (S1, S3–S14, S17–S20)
  - [data-migration-v11.test.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/tests/integration/data-migration-v11.test.ts) (S2, S15, S16)
- **Architecture Under Test:** Production `CloudSyncEngine`, `ExamStudioDatabase` (v2 + Dexie 4 DBCore atomic outbox middleware), and `mergeEntityRecord` running over `fake-indexeddb` against the real `createWorkerHandler({ oidc, now })` wired to in-process cookie-jar `fetchImpl` and SQLite-backed D1 loaded verbatim from `migrations/0001_init.sql` (zero mocks of sync/merge/OCC SQL paths, synthetic accounts `alice@example.com` and `bob@example.com` only).

> [!IMPORTANT]
> **Automated vs. Physical Device Distinction:** All results below come from **automated multi-device integration tests** (isolated per-device Dexie instances, `deviceId`s, cookie jars, and injectable clock offsets sharing one SQLite D1 backend). They do **not** replace the final live **MacBook (Chrome/Safari) ↔ iPhone Safari / Android Chrome** manual check on the deployed preview URL documented in `docs/v1.2/OWNER-ACTION-REQUIRED.md`.

## Results Summary

- **Command:** `npx vitest run tests/integration/sync-scenarios.test.ts tests/integration/data-migration-v11.test.ts tests/unit/storage.test.ts`
- **Outcome:** **27 / 27 PASS** across 3 files (`sync-scenarios.test.ts`: **14 / 14**, `data-migration-v11.test.ts`: **5 / 5**, `storage.test.ts`: **8 / 8**).

| Scenario(s) | Coverage | Status | Key Verified Behavior |
| --- | --- | --- | --- |
| S1 | Guest mode isolation | PASS | Writes stay in `exam_studio_v1` with `0` outbox entries, `0` `fetch` calls, and `0` D1 queries. |
| S2 | First-time v1.1.0 Guest → Account A migration | PASS | Covered in `data-migration-v11.test.ts`; all 14 syncable items pushed to D1 cleanly. |
| S3 | Cross-device push/pull & local-only filtering | PASS | `questionProgress`, `practiceAttempts`, `bookmarks`, `lessonProgress`, `flashcardProgress`, `roadmapPlans`, public `readingProgress`, and shared `appSettings` sync Device A → Device B; `customPdfs`, `isCustomPdf: true` reading progress, `theme`/`fontSize`, and `zoomPercent` stay strictly local (and absent from D1 `payload_json`). |
| S4 | Concurrent multi-device practice, SM-2 & mistakes | PASS | Same & distinct questions preserve all 5 independent `practice_attempt` rows; `questionProgress` converges to `3` attempts (`2` correct, `1` wrong) on both devices; divergent offline flashcard reviews replay deterministically to byte-equal SM-2 records (`reviewCount = 3, againCount = 1`); oldest-first mistakes merge and normalize descending (`['att-b-1', 'att-a-2', 'att-a-1']`, both distinct notes kept). |
| S5 | Tombstone propagation & Bookmark Undo | PASS | Delete on B propagates to A and stays deleted across repeat sync cycles; Undo putting back the stale-`updatedAt` snapshot resurrects cleanly via freshly minted monotonic `tickHlc()`. |
| S6 | Offline queue & reconnect transitions | PASS | Offline edits accumulate durably in `_syncOutbox` (`2` items) and flush cleanly when `navigator.onLine` returns (`offline → syncing → synced`). |
| S7 | Dropped HTTP push response retry idempotency | PASS | Throwing network failure *after* Worker committed retries the same `idempotencyKey`s, receives `['duplicate', 'duplicate']` with unchanged `currentRev`, `attemptCount = 1`, and `1` `practice_attempt`. |
| S8 | Mid-flight `stop()` & concurrent live re-edit | PASS | `stop()` halts the pipeline immediately after an in-flight push resolves, retaining the newer pending edit (`idempotencyKey` changed) for a fresh reloaded `CloudSyncEngine` (note preserved across merge without silent loss). A live (non-stopped) concurrent re-edit during push preserves the newer `idempotencyKey`, advances `baseServerRev`, and delivers the exact latest text (`'live v2 exact'`) to Device B. |
| S9 | Mid-sync `401` session expiration | PASS | Revoking D1 sessions moves engine to `reauth_required` (`onSessionExpired` called once), keeps pending outbox untouched (`1` row), exposes calm Vietnamese `userMessage` (no raw HTTP/error code), and flushes after re-authentication. |
| S10–S12 | Logout pending guard & A ↔ Guest ↔ B switching | PASS | Detailed in [ACCOUNT-ISOLATION-REPORT.md](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/docs/v1.2/ACCOUNT-ISOLATION-REPORT.md). |
| S13 | Skewed device clocks (`-4m`, `+3m`, `+20m`) | PASS | `-4m` and `+3m` devices sync directly; `+20m` device encounters genuine Worker future-drift rejection (`status: 'rejected', errorCode: 'INVALID_REQUEST'`), automatically rebases its physical HLC clock onto `serverTimeMs`, retries, and converges across all devices. |
| S14 | Frozen mock exam snapshot, divergent clone & draft conflicts | PASS | Closed `submitted` snapshot (`officialAccuracyPercent = 75`, `answerContractVersion = 1`) stays byte-identical despite stale `in_progress` push (`revision: 3`). Double-offline divergent submission retains canonical attempt (`75%`) and syncs deterministic clone `att-it3190-final-2--conflict-exambb22` (`50%`) to both devices with dismissible conflict notice. Three divergent unsynced `question_draft` keys preserve local selections until resolved individually via `keep_local`, `use_remote`, and `combine_notes`. |
| S15–S16 | Existing cloud merge & crash/retry resume | PASS | Covered in `data-migration-v11.test.ts` (see `DATA-MIGRATION-TEST-REPORT.md`). |
| S17–S18 | Account export & deletion cascade | PASS | Export contains only Alice's active records and omits `provider_sub`, `token_hash`, raw `sub`, and Bob's records. `DELETE /api/account` with `DELETE_MY_CLOUD_DATA` removes Alice's cloud data, immediately drives Device B to `reauth_required` (`401`), and leaves Bob's export intact. |
| S19 | `429`, `503` D1 quota failure, and network recovery | PASS | `429 RATE_LIMITED` (with `Retry-After: 30`) and injected D1 quota exception (`503 QUOTA_EXCEEDED`) transition to `quota_limited`; network outage transitions to `error`; `nextRetryAt` backoff scheduled; calm Vietnamese `userMessage` leaks no status codes/SQL/exception strings; pending bookmark flushes once healthy. |
| S20 | Non-resurrection & 180-day `410 CURSOR_EXPIRED` | PASS | Unchecked roadmap task (`task-1`), removed PDF page bookmark (page `4`), and deleted bookmark (`it3190-q-old-del`) stay removed after advancing the clock `+181` days and compacting tombstones; stale Device B hits real `410`, executes forced merge-bootstrap (`includeTombstones=1`), drops the purged synced bookmark, and preserves + uploads its own unsynced offline bookmark (`it3180-q-b-offline`). |

## Engine Defect Discovered & Fixed During S7

- **Defect (`src/storage/syncEngine.ts`):** When `syncNow()` was invoked directly without `start()`, `this.stopController` was `null`, and loop iterations in `runBootstrap()`, `runPushPhase()` (including right after `await postSyncPush()`), `runPullPhase()`, and `executeSyncCycle()` did not re-check `this.stopped`. Calling `stop()` immediately after an HTTP push resolved allowed iteration 2 of `runPushPhase()` to keep pushing instead of stopping cleanly for reload/account-switch.
- **Fix:** Lazily allocate `this.stopController` inside `executeSyncCycle()` if absent and guard loop boundaries + post-`postSyncPush` continuation with `if (this.stopped) break/return`. Verified by S8 passing immediately.
