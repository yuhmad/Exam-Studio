# Data Migration Test Report — Exam Studio v1.1.0 → v1.2.0

- **Branch:** `feature/cloud-sync`
- **Suite:** [data-migration-v11.test.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/tests/integration/data-migration-v11.test.ts)
- **Harness:** Genuine raw Dexie `version(1)` IndexedDB fixture (verbatim 13-store v1.1.0 schema) on `fake-indexeddb`, upgraded in place by `ExamStudioDatabase` (`version(2)`), synced against the real `createWorkerHandler` + `node:sqlite` D1 initialized from `migrations/0001_init.sql` (synthetic account `alice@example.com` / `sub-alice-001` with ephemeral RS256 OIDC JWT verification).

## Results Summary

- **Command:** `npx vitest run tests/integration/sync-scenarios.test.ts tests/integration/data-migration-v11.test.ts tests/unit/storage.test.ts`
- **`data-migration-v11.test.ts`:** **5 / 5 PASS** (2.05s combined suite run across 3 test files, 27 / 27 total).

| Scenario | Test Case | Status | Verified Assertions |
| --- | --- | --- | --- |
| v1 → v2 + S2 | Non-destructive v1.1.0 → v2 upgrade & first-time Guest → Account A merge into real D1 | PASS | `verno === 2`, 0 guest outbox rows, all 13 legacy stores retained losslessly (`customPdfs` binary `Blob` + closed mock `snapshot` `officialAccuracyPercent = 75` byte-identical + `answerContractVersion = 1` draft). `inspectGuestData()` counts exact `14` syncable records across `['it3190', 'it3180', 'it3120']` (excluding `customPdfsLocalOnly: 1`, `17` bytes). Pre-migration inline snapshot and downloadable backup parse strictly under `BackupPayloadV1Schema`. All `14` enqueued entries carry deterministic `mig:` idempotency keys, normalize `mistakes.history` descending (`['legacy-k2', 'legacy-k1']`), exclude `pdf-local-01`, `theme`, and `zoomPercent`. With `clearGuestAfterMerge: true`, guest syncable total drops to `0` while `customPdfs`, `readingProgress` (`isCustomPdf: true`), and guest `theme: 'dark'` stay intact. All `14` records sync cleanly to D1 (`COUNT(*) = 14`). |
| S15 | Existing cloud account + guest data (`keep_separate` and `merge`) | PASS | `keep_separate`: `mergedRecords = 0`, `preservedCloudRecords = 1`, `enqueuedMutations = 0`, `guestCleared = false`, guest retains all `14` records, subsequent `checkGuestMigrationNeeded().needed === false`. `merge`: preserves distinct cloud bookmark (`it3190:it3190-q-cloud-only`), combines distinct notes on shared bookmark (`it3120:it3120-q-05`), preserves `attemptCount = 4` (no double-count to `8`) on matching cloud-bootstrapped `questionProgress`, keeps single untouched frozen closed `exam_attempt`, deduplicates overlapping mistake history to `['cloud-k3', 'legacy-k2', 'legacy-k1']` (`wrongCount = 3`, not `4`). |
| S16 (`backup_saved`) | Interrupted migration resume from `backup_saved` | PASS | `checkGuestMigrationNeeded()` reports `{ interrupted: true, needed: false }`. `resumeInterruptedMigrationIfAny()` completes `14` records with `attemptCount = 4`, `wrongCount = 2`, `reviewCount = 3`. Repeat call returns `alreadyCompleted: true` with identical counts. |
| S16 (`merging`) | Interrupted migration resume from `merging` | PASS | Resumes cleanly to `14` syncable records with zero double-counting; subsequent `resumeInterruptedMigrationIfAny()` returns `null`; repeat `runGuestToAccountMigration()` returns `alreadyCompleted: true`. |
| S16 (`enqueued`) | Interrupted migration resume from `enqueued` (`clearGuestAfterMerge: true`) | PASS | Finishes pending cleanup of guest syncable rows (`totalSyncableRecords === 0`) without re-merging duplicates into `accountDb` and preserves `guestDb.customPdfs` (`pdf-local-01`). |

## Regression Companion

- Existing v1.1.0 storage & backup tests ([storage.test.ts](file://<home>/Documents/Web%20%C3%B4n%20thi/exam-studio-cloud-sync/tests/unit/storage.test.ts)): **8 / 8 PASS**.

## Notes

- Pre-existing cloud rows in S15 are seeded via `runWithoutSyncOutbox()` to mirror genuine cloud-bootstrapped records rather than fresh local user writes that synthesize new `practice_attempt` deltas.
- Scope note: these are automated in-memory integration tests against `fake-indexeddb` and SQLite D1 semantics. Final verification in a real browser upgrade from deployed v1.1.0 IndexedDB should follow `docs/v1.2/OWNER-ACTION-REQUIRED.md` before production rollout.
