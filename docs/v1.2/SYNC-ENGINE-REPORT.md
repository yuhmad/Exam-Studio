# Sync Engine & Data Migration Implementation Report — Exam Studio v1.2.0

- **Branch:** `feature/cloud-sync`
- **Owner:** `sync-dev` (Wave S4 + Wave S5)
- **Shared Contract:** `shared/sync-contract.ts` (`SYNC_PROTOCOL_VERSION = 1`, untouched)
- **Strict Scope:** `it3190`, `it3180`, `it3120` only. `customPdfs` and `readingProgress` records with `isCustomPdf === true` never enter `_syncOutbox`, network payloads, or cloud migration batches.

---

## 1. Files Delivered

| File | Responsibility |
| --- | --- |
| [syncTypes.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/src/storage/syncTypes.ts) | Public sync & migration types (`StorageNamespace`, `SyncStatusCode`, `PracticeAttemptRecord`, `SyncOutboxEntry`, `SyncMetaEntry`, `SyncEntityMetaEntry`, `SyncTombstoneEntry`, `SyncConflictEntry`, `MigrationJournalEntry`, `GuestDataCounts`, `GuestDataSummary`, `MigrationDecision`, `MigrationResult`, `SyncEngineSnapshot`, `LogoutMode`) plus priority/table mappings and `makeSyncEntityId`. |
| [syncDevice.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/src/storage/syncDevice.ts) | Random `DEVICE_ID_REGEX`-compliant device identity persisted under `exam-studio:device-id` (with in-memory fallback), Web Crypto `sha256HexBrowser` with pure-JS FIPS 180-4 `sha256HexSync` fallback, `SHA-256('es-user:' + userId)` 24-hex namespace hashing (`acct:<hex24>` → `exam_studio_acct_<hex24>`), strict validated namespace hint storage (`exam-studio:active-namespace`, zero email/raw `userId`), and per-hash migration decision helpers. |
| [outboxMiddleware.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/src/storage/outboxMiddleware.ts) | Dexie 4 DBCore middleware (`examStudioSyncOutbox`) expanding `readwrite` transactions touching any synced table to include `_syncOutbox`, `_syncMeta`, `_syncTombstones`, `_syncEntityMeta` (plus `practiceAttempts` when `questionProgress` is touched). Coalesces mutations atomically by `[entityType+entityKey]`, scopes suppression via `WeakSet` over Dexie `Transaction` and `DBCoreTransaction` (`runWithSuppressedOutbox`), maintains strictly monotonic per-DB HLC state, and fires outbox mutation listeners only on transaction `complete`. |
| [syncMerge.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/src/storage/syncMerge.ts) | Pure deterministic merge implementations for all 13 entity types matching `docs/v1.2/SYNC-CONFLICT-POLICY.md`, reusing `rateFlashcard()` from `src/core/engine/flashcards.ts` for concurrent SM-2 replay. Includes `mergeEntityRecord`, `computeDraftDivergence`, `computeAttemptSnapshotDigest`, `combineDistinctNotes`, `normalizeMistakeHistory`, `canonicalStringify`, `toWirePayloadWithMeta`, and `fromWirePayloadToLocal`. |
| [syncApi.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/src/storage/syncApi.ts) | Typed same-origin (`credentials: 'same-origin'`) HTTP client with `SyncApiError`, strict `zod` v4 response validation, `Retry-After` parsing, `X-Exam-Studio-Sync: 1` + `Content-Type: application/json` on `POST`/`DELETE`, `AbortSignal` propagation, optional `keepalive`, and injectable `fetchImpl`. |
| [syncEngine.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/src/storage/syncEngine.ts) | `CloudSyncEngine` orchestrating resumable bootstrap, dynamically packed push batches (`<= 50` mutations and `<= 512 KiB` UTF-8 JSON), idempotent in-flight deletion guard (`idempotencyKey` equality check), bounded conflict re-merge (default 3 rounds), future HLC drift rebase against `serverTimeMs`, contiguous-rev pull skip optimization, incremental pull (`hasMore` pagination), `410 CURSOR_EXPIRED` non-destructive forced merge-bootstrap (`includeTombstones=1`), `401` → `reauth_required` preserving local outbox, `429`/`503`/`QUOTA_EXCEEDED` → `quota_limited` with jittered exponential backoff capped at 300s, offline detection, zero idle polling, `navigator.locks` tab serialization, `BroadcastChannel('exam-studio-sync-v1')` notifications (`notifyNamespaceChanged`, `notifySessionEnded`), conflict listing/resolution, lazy 180-day tombstone compaction, and calm Vietnamese `userMessage` strings. |
| [migration.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/src/storage/migration.ts) | Read-only `inspectGuestData` with deterministic syncable digest (excluding custom PDFs), `checkGuestMigrationNeeded`, resumable idempotent state-machine `runGuestToAccountMigration` (`init` → `backup_saved` → `merging` → `enqueued` → `completed`) with inline `<= 8 MiB` pre-migration JSON snapshot (7-day retention on superseded completed entries), deterministic `mig:` idempotency keys, `resumeInterruptedMigrationIfAny`, `getLatestPreMigrationBackup`, and `exportGuestBackupForDownload`. |
| [db.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/src/storage/db.ts) | Keeps `version(1)` 13-store schema verbatim and adds strictly additive `version(2)` stores (`practiceAttempts`, `_syncOutbox`, `_syncMeta`, `_syncEntityMeta`, `_syncTombstones`, `_syncConflicts`, `_migrationJournal`) with zero bulk rewrite on upgrade. Adds namespace switching helpers, `runWithoutSyncOutbox`, `setOutboxMutationListener`, and transparent `db` `Proxy` (with internal unwrap symbol so `WeakMap`-backed helpers work identically on `db` and unwrapped instances). Guest DB defaults to `enableSyncOutbox: false` (pure passthrough). |
| [index.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/src/storage/index.ts) | Barrel re-exports for `db`, `backup`, `syncTypes`, `syncDevice`, `syncMerge`, `syncApi`, `syncEngine`, and `migration`. |

---

## 2. Wave S0 Audit Findings Addressed

1. **Stale `updatedAt` restores (`BookmarksPage` Undo):** `outboxMiddleware` unconditionally mints a fresh monotonic `tickHlc()` via `mintDatabaseHlc()` on every write and delete instead of trusting `record.updatedAt`, clearing obsolete local tombstones while inheriting `baseServerRev` from `_syncEntityMeta` / `_syncTombstones` / `_syncOutbox`.
2. **Non-spread fresh object-literal `put()` calls:** All per-entity sync causality metadata (`fieldClocks`, `completionStateHlc`, `scheduleHlc`, `taskClocks`, `removedTaskIds`, `pageBookmarkClocks`, `removedPageBookmarkKeys`, `legacyAttemptBaseline`, `recentAttemptIds`, `legacyWrongBaseline`, `statusHlc`, `noteHlc`, `reviewLog`, `legacyReviewBaseline`) lives in the dedicated `_syncEntityMeta` sidecar table and is semantically diffed against the prior row inside the same atomic `readwrite` transaction. Learning tables stay in clean v1.1.0 shape.
3. **Inconsistent `mistakes.history` ordering:** `normalizeMistakeHistory()` (used across middleware emit, wire normalization, hydration, and `mergeMistake`) and `saveExamAttemptAtomic()` sort descending by `timestamp`, tie-break ascending by `attemptKey`, deduplicate by `attemptKey`, and slice to `30`.
4. **Atomic DBCore transaction expansion & suppression isolation:** `transaction(tables, mode, options)` injects `_syncOutbox`, `_syncMeta`, `_syncTombstones`, and `_syncEntityMeta` (plus `practiceAttempts` when `questionProgress` is opened) for unsuppressed `readwrite` writes. Remote sync and migration writes use `runWithoutSyncOutbox()`, scoped via `WeakSet` on Dexie `Transaction` / `DBCoreTransaction` so concurrent user writes are never dropped.
5. **Local-only data isolation:** `customPdfs` is outside `DEXIE_TABLE_TO_ENTITY_TYPE`; `readingProgress` rows with `isCustomPdf === true` are excluded on `add`, `put`, `delete`, `deleteRange`/`.clear()`, remote apply, forced reconcile, and guest migration. `readingProgress.zoomPercent`-only edits and `appSettings` device-local edits (`theme`, `fontSize`, `compactMode`, `lastVisitedRoute`, `lastSubjectId`, `schemaNoticeDismissed`) enqueue zero outbox entries and are preserved when hydrating remote updates.
6. **Non-destructive guest DB & singleton `app_settings` clear:** Guest `exam_studio_v1` does not install the middleware. Clearing `appSettings` (e.g., via `resetAllData()`) on an account DB emits `op: 'upsert'` resetting only shared `examDates` and `dailyMinutes` with fresh `fieldClocks` (never `op: 'delete'`, which `SyncMutationInputSchema` forbids).

---

## 3. Subtle Behavioral Notes

- **`clearGuestAfterMerge` timing in `runGuestToAccountMigration`:** Because `runGuestToAccountMigration` has no network/engine dependency, optional clearing of syncable rows in `guestDb` executes immediately *after* the atomic `accountDb` transaction commits the merged records, deterministic `mig:` outbox mutations, inline `<= 8 MiB` backup JSON, and `state = 'enqueued'` journal marker. If interrupted between `enqueued` and `completed`, `resumeInterruptedMigrationIfAny` completes the cleanup and transitions the journal to `completed` without duplicating merges. `customPdfs`, `readingProgress` rows with `isCustomPdf === true`, and guest UI theme/font preferences are always left untouched.
- **Immutable delete conflict termination:** If a server returns `conflict` on an `op: 'delete'` mutation whose `baseServerRev` already matches `serverRecord.serverRev` with `!serverRecord.deleted`, `CloudSyncEngine` honors the authoritative server record and clears that outbox entry to prevent infinite retries.
- **Open draft conflicts:** When two offline devices select different `selectedOptionIds` under the same `answerContractVersion`, the local active draft stays intact, the divergence is persisted in `_syncConflicts`, and push for that key pauses until `resolveDraftConflict(conflictId, 'keep_local' | 'use_remote' | 'combine_notes')` is called. Open conflict keys are also protected from pruning during `410 CURSOR_EXPIRED` forced merge-bootstrap.
- **Double-offline closed `exam_attempt`:** Identical `(status, normalized answers)` converge onto `remote` without cloning. Divergent closed submissions retain `remote` under the original `attemptId`, clone `local` under `buildConflictAttemptId(attemptId, deviceShort8)` (title suffixed cleanly within 240 chars) queued with `baseServerRev: 0` at `CLOSED_EXAM_ATTEMPT` priority, and record a notice in `_syncConflicts`.

---

## 4. Verification Evidence

- `npx tsc --noEmit` → exit `0` (0 errors across `src/` including parallel Wave S6 `src/app/AccountSyncContext.tsx` and `src/features/account/*`).
- `npx eslint --max-warnings=0 src/storage` → exit `0` (0 errors, 0 warnings).
- `npm run test -- tests/unit/storage.test.ts` → exit `0` (`1 passed`, `8/8` tests passed).
- In-memory runtime smoke verification via Vite SSR loader against `fake-indexeddb` (`Dexie` 4.4.7):
  - `verify-sync.mjs`: FIPS 180-4 SHA-256 vectors (`sha256HexSync` & `sha256HexBrowser`), device ID & `acct:<hex24>` namespace formatting, lossless Dexie `v1 → v2` upgrade, guest passthrough (0 outbox rows), Bookmark add/delete/stale-`updatedAt` Undo monotonic HLC, `appSettings` local-only filtering & field clocks, `customPdfs` + `isCustomPdf: true` + `zoomPercent`-only exclusion, non-spread `lessonProgress` `completionStateHlc` preservation & explicit uncheck, synthetic `practice_attempt` event emission on `questionProgress` write, `mistakes.history` descending normalization with `attemptKey` tie-break, `SyncMutationInputSchema` validation of all emitted outbox rows, concurrent `runWithoutSyncOutbox` vs user write isolation, `resetAllData()` `app_settings` upsert reset & custom PDF silence, commutative flashcard SM-2 replay, `question_progress` baseline counter convergence (`5 + 2 + 1 = 8`), divergent closed `exam_attempt` clone, `CloudSyncEngine` bootstrap + push in-flight re-edit preservation + `410 CURSOR_EXPIRED` forced reconcile + `401` `reauth_required` outbox preservation, and guest-to-account migration (backup, `mig:` deterministic key, `clearGuestAfterMerge` keeping `customPdfs` and custom `readingProgress`) → `ALL_SYNC_ENGINE_SMOKE_CHECKS_PASSED`.
  - `verify-sync-extended.mjs`: transparent `db` Proxy isolation across Guest / Account A / Account B + `runWithoutSyncOutbox(db, ...)` proxy unwrapping, commutativity & idempotency of `mergeAppSettings`, `mergeRoadmapPlan`, `mergeReadingProgress` (+ `zoomPercent` retention), `mergeLessonProgress`, `mergeIssueReport`, `mergeBookmark`, end-to-end `question_draft` conflict + `resolveDraftConflict('combine_notes')`, `429` `quota_limited` with `Retry-After`, automatic future HLC drift rebase, non-spread `flashcardProgress` `reviewLog` accumulation, `roadmapPlans` uncheck `removedTaskIds`, and `resumeInterruptedMigrationIfAny` from `'merging'` + idempotent re-run (`alreadyCompleted: true`) → `ALL_EXTENDED_SYNC_CHECKS_PASSED`.

---

## 5. Wave R3 Addendum — Client Quota Protection Audit & Hardening

Zero changes were made to conflict-resolution semantics, user history preservation, or 180-day tombstone retention.

### 5.1. Safe Client Optimizations Applied

1. **Semantic no-op write suppression (`src/storage/outboxMiddleware.ts`):**
   - Added `omitUpdatedAt()` and `sortedUniqueStrings()` comparisons whenever `prevRow !== undefined` (brand-new inserts and delete → Undo recreates where `prevRow === undefined` continue minting a fresh monotonic `tickHlc()` unconditionally).
   - `lessonProgress`: suppresses `scrollPosition`-only writes and rapid same-session `lastViewedAt` ticks (`< LESSON_VIEW_SYNC_MIN_GAP_MS = 5 min`) when `openedAt` and `completedAt` are unchanged (covering `LessonDetailPage.tsx` view-recording re-puts on lesson revisit without dropping completion toggles or `>= 5 min` revisits).
   - `roadmapPlan`: skips unchanged schedule + order-insensitive `completedTaskIds` set equality.
   - `mistake`: skips unchanged semantic content after `normalizeMistakeHistory()` ordering.
   - `questionProgress`, `flashcardProgress`, `practiceAttempt`, and default entities (`bookmark`, `questionDraft`, `practiceSession`, `examAttempt`, `issueReport`): skip re-`put`s where only `updatedAt` changed. (`appSettings` local-only fields, `readingProgress.zoomPercent`-only updates, `isCustomPdf: true`, and `customPdfs` remain suppressed as before.)
2. **Non-JSON Cloudflare quota & error `1027` classification (`src/storage/syncApi.ts`):**
   - `requestJson()` reads response text once, parses JSON if present, and for non-JSON error responses matches a bounded 2 KiB snippet against `CLOUDFLARE_QUOTA_BODY_RE` (error `1027` / daily request or D1 row limit phrasing) and maps HTTP `503`/`507` fallback codes to `QUOTA_EXCEEDED` without ever placing raw HTML into `SyncApiError.message` or UI messages.
3. **Active backoff window enforcement & `QUOTA_EXCEEDED` floor (`src/storage/syncEngine.ts`):**
   - Tracks `backoffUntilMs` and `backoffStatus` (`'quota_limited' | 'error'`).
   - `QUOTA_EXCEEDED` (including HTTP `503` and Cloudflare `1027` HTML responses) enforces a minimum `60,000 ms` floor escalating exponentially with equal jitter (50%–100%) up to `900,000 ms` (15 min), while honoring larger `Retry-After` headers up to `3,600,000 ms` (1 hr). Transient errors and `429 RATE_LIMITED` continue using `2,000 ms` base up to `300,000 ms` (still honoring `Retry-After`).
   - `notifyLocalMutation()`, `scheduleDebounce()`, `handleOnline()`, `handleVisibilityChange()` (both hidden `keepalive` flush and visible catch-up), and automatic `syncNow()` reasons (`debounced_mutation`, `visibility`, `online`, `coalesced`, `retry`) never fire premature HTTP calls while `Date.now() < backoffUntilMs`; local writes remain durably saved and coalesced in `_syncOutbox` while `retryTimer` remains armed. Explicit user-driven triggers (`manual`, `pre_logout`, `login`) still execute on demand and reset backoff upon success.
   - Added early return on `this.stopped` inside `executeSyncCycle()`'s `catch` path to avoid reading a closing IndexedDB instance during teardown/account switch.

### 5.2. Audit Confirmation (Remaining R3 Criteria)

- Debounce coalescing (`5,000 ms`, `1,000 ms` for closed mock exam submit): confirmed — 20 consecutive MCQ writes + 5 repeated draft edits coalesce to `41` outbox entries sent in **1** `POST /api/sync/push` request.
- No full-DB sync per question, zero idle `setInterval` polling, bounded pagination (`<= 50` push / `<= 512 KiB` body, `<= 100` pull), `navigator.locks` leader serialization, and loop-free `BroadcastChannel('exam-studio-sync-v1')` `sync_completed` handling verified.

### 5.3. Wave R3 Verification Evidence

- Suite added: `tests/integration/quota-protection.test.ts` (**6 / 6 PASS** — semantic no-op suppression across entities + Bookmark Undo, 20-MCQ burst single-batch coalescing, real `createWorkerHandler` D1 daily write limit `503 QUOTA_EXCEEDED` backoff blocking 15 subsequent MCQ writes + exponential escalation + `Retry-After: 480`, non-JSON Cloudflare `429` HTML `1027` classification & automatic zero-duplicate recovery, reload durability during quota outage, and loop-free cross-tab `sync_completed` broadcast).
- `npm run typecheck:app` → exit `0` (0 errors).
- `npx eslint --max-warnings=0 src/storage tests/integration/quota-protection.test.ts` → exit `0` (0 errors, 0 warnings).
- `npx vitest run tests/integration/quota-protection.test.ts tests/integration/sync-scenarios.test.ts tests/integration/data-migration-v11.test.ts tests/unit/storage.test.ts` → exit `0` (**4 files, 33 / 33 PASS**, 0 unhandled errors, 2.28s).

