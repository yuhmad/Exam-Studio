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


---

## Wave R1 Live Evidence Update (2026-12-09)

- **Preview URL:** `https://exam-studio-sync-preview.exam-studio.workers.dev` (Worker Version `697862ff-7e64-4ecb-a231-0031daed9619`, Cloudflare account `S***@icloud.com's Account (...026e)`)
- **Commit Baseline:** `d741da4` (`feature/cloud-sync`)
- **Preview D1 Anonymous Aggregate Counts (no user rows or PII inspected):** `users = 2`, `sessions = 2`, `devices = 3`, `active_records = 9`, `tombstones = 0`, `size_after = 143,360` bytes.
- **Environment Separation Note:** Preview (`exam-studio-sync-preview.exam-studio.workers.dev`, D1 `exam-studio-sync-preview-db`) and Production (`exam-studio.exam-studio.workers.dev`, D1 `exam-studio-sync-db`) run on **completely separate origins and isolated D1 databases**. Test records created during Preview validation do **not** migrate automatically into Production.

| # | Wave R1 Criterion | Automated Status | Live Preview Status | Evidence Reference |
| ---: | --- | --- | --- | --- |
| 1 | Login / Logout (Google OIDC + session teardown) | `PASS (AUTOMATED)` | `PASS (OWNER CONFIRMED)` | Owner confirmed live Google Login works on Preview (`2026-12-09 22:30+07`); token probe `invalid_grant` HTTP 400 (`outcome: "ok"`); Playwright live button `{ visible: true, enabled: true, errors: 0 }`; D1 aggregate `users=2, sessions=2`; `worker-auth.test.ts` (26/26 PASS) & `cloud-sync.spec.ts` (8/8 PASS). |
| 2 | Guest → Account migration (v1.1.0 non-destructive) | `PASS (AUTOMATED)` | `MANUAL_CONFIRMATION_PENDING` | `data-migration-v11.test.ts` (5/5 PASS) & `cloud-sync.spec.ts` test `01–04` (`04-migration-dialog.png`). |
| 3 | 2-device sync (initial pull / bootstrap) | `PASS (AUTOMATED)` | `MANUAL_CONFIRMATION_PENDING` | Preview D1 shows aggregate `devices=3, active_records=9` across 2 users (no explicit owner step-by-step confirmation logged yet); `sync-scenarios.test.ts` (S3) & `cloud-sync.spec.ts` test `08` (2 isolated `BrowserContext`s). |
| 4 | Bidirectional sync (merge & non-resurrection) | `PASS (AUTOMATED)` | `MANUAL_CONFIRMATION_PENDING` | `sync-scenarios.test.ts` (S4, S5, S20). Real phone ↔ laptop two-way check not yet reported by owner. |
| 5 | Offline changes (durable outbox & flush) | `PASS (AUTOMATED)` | `MANUAL_CONFIRMATION_PENDING` | `sync-scenarios.test.ts` (S6) & `cloud-sync.spec.ts` test `07` (`context.setOffline(true)`). |
| 6 | Retry idempotency (no duplicates on dropped response) | `PASS (AUTOMATED)` | `MANUAL_CONFIRMATION_PENDING` | `worker-sync.test.ts` & `sync-scenarios.test.ts` (S7, S8). |
| 7 | Account isolation (Account A ↔ Guest ↔ Account B) | `PASS (AUTOMATED)` | `MANUAL_CONFIRMATION_PENDING` | `worker-sync.test.ts`, `sync-scenarios.test.ts` (S10–S12), `cloud-sync.spec.ts` test `09` (`09-account-switching.png`), `ACCOUNT-ISOLATION-REPORT.md`. |
| 8 | Session expiration (`401` → `reauth_required`, outbox intact) | `PASS (AUTOMATED)` | `MANUAL_CONFIRMATION_PENDING` | `worker-auth.test.ts` (7d idle / 14d absolute), `sync-scenarios.test.ts` (S9), `cloud-sync.spec.ts` test `13`. |
| 9 | Data export (downloadable JSON, zero `provider_sub` / `token_hash`) | `PASS (AUTOMATED)` | `MANUAL_CONFIRMATION_PENDING` | `worker-sync.test.ts`, `sync-scenarios.test.ts` (S17), `cloud-sync.spec.ts` test `13`. |
| 10 | Account deletion (`DELETE_MY_CLOUD_DATA`, cross-device revoke) | `PASS (AUTOMATED)` | `MANUAL_CONFIRMATION_PENDING` | `worker-sync.test.ts`, `sync-scenarios.test.ts` (S18), `cloud-sync.spec.ts` test `13`. |
| 11 | Historical Mock exam frozen snapshots | `PASS (AUTOMATED)` | `MANUAL_CONFIRMATION_PENDING` | `worker-sync.test.ts` (immutable `submitted` snapshot), `sync-scenarios.test.ts` (S14 incl. divergent `--conflict-<deviceShort8>` clone). |

### Concise 5-Step Physical Phone Bidirectional Sync Check (`MANUAL_CONFIRMATION_PENDING`)

Before claiming real-device Safari/mobile sync confirmation (macOS headless WebKit 27.2 crashes on `newPage()` under macOS `26.0.1`), complete these 5 quick steps on a physical iPhone (Safari) or Android phone (Chrome) paired with a laptop:

1. **Sign in on both devices** using the same Google account and verify the account popover displays `Đã đồng bộ`.
2. **Laptop → Phone:** Bookmark 1 question in `IT3190`, tap **Đồng bộ ngay** on laptop, refresh/open `IT3190 → Ôn lại → Đã lưu` on phone, and confirm the bookmark appears.
3. **Phone → Laptop (Offline toggle):** Turn on Airplane Mode on phone, remove or add a second bookmark note, confirm the popover shows `Đang ngoại tuyến` and the edit survives a reload, then disable Airplane Mode and sync; confirm laptop reflects the exact change without resurrecting deleted items.
4. **Account switch check:** Sign out on phone (choose **Đăng xuất và giữ trên máy này**), confirm Guest view shows `0` account records; optionally sign into a second Google account and confirm zero record bleed.
5. **Safari cookie & PDF spot-check:** Open one original exam PDF and reload the signed-in tab to verify the `__Host-es_session` `SameSite=Lax` cookie persists cleanly.

---

## Production Closure Live Evidence Update (`2026-12-09`)

- **Production URL:** `https://exam-studio.exam-studio.workers.dev` (Worker `exam-studio`, active Version ID `5b3da42c-1053-4ae9-9798-91326261f137`, no redeploy needed).
- **Production D1 (`exam-studio-sync-db`, `APAC` / `HKG`, `0.1702 ms`) Anonymous Aggregate Counts (zero PII rows queried):**
  - `users = 1` · `sessions = 1` · `devices = 1`
  - `active_records = 29` · `tombstones = 0` · `oauth_states = 0` · `idempotency_rows = 29` · `size_after = 188,416` bytes (increased cleanly from `131,072` bytes baseline).
- **Verified Live on Production:**
  - Interactive Google Login succeeded (Product Owner confirmed `2026-12-09 23:17+07`; corroborated by `users = 1, sessions = 1, oauth_states = 0`).
  - Live single-device Cloud Sync push succeeded with 1:1 idempotency tracking (`active_records = 29`, `idempotency_rows = 29`, `0` residual OAuth state rows).
- **Remaining Real-Device & Public Sign-In Gaps (Reported Honestly):**
  - **Second physical device production sync (iPhone Safari / Android Chrome ↔ MacBook):** **`PENDING_SECOND_DEVICE_PROD_CHECK`** (production D1 currently has `devices = 1`; automated multi-device sync `27/27` + Playwright `8/8` pass, and Preview previously recorded aggregate `devices = 3`, but a step-by-step two-way physical phone test on production has not yet been explicitly confirmed by the Product Owner).
  - **Non-Test-user Google account check:** **`IN_PRODUCTION_PENDING_NON_TEST_USER_CHECK`** (OAuth app is `In production`, but `users = 1` on production; not marked `Public Google Login: PASS` until confirmed with an account outside the former `Test users` list).
  - **Engine coverage limits:** Headless Playwright WebKit `27.2` on `macOS 26.0.1` remains `BLOCKED_IN_HEADLESS_WEBKIT_ENV`; Edge/Windows remains `NOT_AVAILABLE_IN_MACOS_ENV`.
