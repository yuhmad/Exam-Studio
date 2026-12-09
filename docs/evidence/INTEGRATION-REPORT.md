# Exam Studio v1.1 — Wave F0 Integration Report

- **Date (UTC):** `2026-12-09`
- **Owner:** `integration-lead` (Wave F0 — Preflight & Safe Integration)
- **Integration Branch:** `release/v1.1.0-integration` (branched from `main` @ `4f47293`, merged `feature/content-completion` @ `697030d` via `--no-ff`)
- **Merge Base (v1.0.0):** `498a8423e2ec6121e1603823ba8fa905500a3286`
- **Status:** `PASS` — **0 merge conflicts**, **0 code overrides needed**, **7/7 verification checks exit `0`**
- **Companion Evidence:**
  - [GIT-INTEGRATION-EVIDENCE.md](./GIT-INTEGRATION-EVIDENCE.md)
  - [CONTENT-FINAL-SUMMARY.json](./CONTENT-FINAL-SUMMARY.json)
  - Swarm A UX summary: [UX-REDESIGN-SUMMARY.md](./UX-REDESIGN-SUMMARY.md) (byte-identical to `/Users/huy/Desktop/Exam-Studio-v1.1-UX-Redesign-Review.zip`)
  - Swarm B integration notes: [CONTENT-INTEGRATION-NOTES.md](../swarm-b/CONTENT-INTEGRATION-NOTES.md) (27/27 pack JSONs byte-identical to `/Users/huy/Desktop/Exam-Studio-v1.1-Content-Completion-Review.zip`)

---

## 1. Safety & Preservation Summary

| Requirement | Verified State |
| --- | --- |
| Strictly read-only raw sources (`CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`, DB Studio refs) | Untouched (`0` raw PDFs/docs staged or tracked) |
| Existing user Vite dev process (`PID 70476`) | Preserved running (`node .../node_modules/.bin/vite`) |
| `main` branch & `feature/content-completion` branch | Untouched at `4f47293` and `697030d` respectively |
| Worktree B (`/Users/huy/.gemini/antigravity/worktrees/Exam Web/content_completion_swarm`) | Verified clean (`git status --short` empty) at `697030d`, kept intact |
| Preservation checkpoints created | `checkpoint/v1.1-swarm-a-ux` (branch) + `checkpoint-v1.1-swarm-a-ux` (tag) → `4f47293`; `checkpoint/v1.1-swarm-b-content` (branch) + `checkpoint-v1.1-swarm-b-content` (tag) → `697030d` (alongside existing v1.0.0 ref `498a842`) |
| 8 untracked Swarm A logs in `logs/workers/` | Untouched, unstashed, uncommitted (`exams-mock`, `home-overview`, `library-pdf`, `practice-core`, `qa-auditor`, `review-notes`, `settings-guide`, `study-theory`) |
| Disjoint merge ownership | Swarm A touched `49` files; Swarm B touched `101` files; **`0` overlapping files**; **`0` overlap** with the 8 untracked Swarm A logs |
| `logs/workers/integration-lead.log` | Written and kept untracked |

---

## 2. Conflict Resolution Table

| File | Conflict Reason | Resolution Strategy | Side Chosen |
| --- | --- | --- | --- |
| *(none — 0 files)* | `498a842..4f47293` (49 UI/UX/E2E files) and `498a842..697030d` (101 content/figure/docs/test/log files) are completely disjoint | Automatic 3-way merge (`git merge --no-ff --no-commit feature/content-completion`) | Clean union: `84 A`, `17 M`, `0 U` |

Note on `logs/workers/`: Swarm B (`697030d`) already tracked 17 Swarm B worker logs (`integrator.log`, `ml-*.log`, `se-*.log`, `sad-*.log`, `reviewer-*.log`, `theory-editor.log`). Those merged cleanly alongside the v1.0.0 tracked logs without touching Swarm A's 8 untracked logs.

---

## 3. Exact Post-Merge Content Inventory (Expected vs Actual)

Recounted directly from merged `public/packs/{it3190,it3180,it3120}/*.json` and `public/figures/` on `release/v1.1.0-integration` using `/opt/anaconda3/bin/python3`.

### 3.1 Aggregate Totals

| Metric | Expected Baseline | Actual Merged | Delta | Source / Notes |
| --- | ---: | ---: | ---: | --- |
| Total questions | 1,607 | **1,607** | `0` | 1,584 source-derived + 23 `GENERATED_PRACTICE` |
| — `VERIFIED` | 1,507 | **1,507** (`93.78%`) | `0` | Rounded `93.8%` in Swarm B summary |
| — `PROVISIONAL` | 67 | **67** | `0` | 67/67 have non-empty `correctOptionIds` |
| — `CONFLICTING` | 14 | **14** | `0` | 14/14 have `correctOptionIds: []` |
| — `UNVERIFIED` | 19 | **19** | `0` | 19/19 have `correctOptionIds: []` |
| Exams / quizzes total | 42 | **42** | `0` | `29 COMPLETE`, `11 PARTIAL`, `2 EXCERPT` |
| Full (`COMPLETE`) exams | 29 | **29** | `0` | Includes `it3180-exam-20252-review197` (`197` Q, `NO_KEY`) |
| Lessons | 44 | **44** | `0` | `118/118` `selfCheckQuestionIds` are `VERIFIED` |
| Flashcards | 245 | **245** | `0` | IT3190 77, IT3180 84, IT3120 84 |
| Cheat Sheet entries | 131 | **131** | `0` | Across 7 sheets (IT3190 2/63, IT3180 3/39, IT3120 2/29) |
| Figures on disk (`public/figures/`) | 500 | **500** (`26.70 MiB`) | `0` | `28,001,698` bytes (+40 `v11-*` PNGs); `0` broken refs; 174 unreferenced legacy files retained |
| v1.0.0 (`498a842`) question IDs preserved | 1,185 | **1,185** (`100%`) | `0` | `0` deleted, `0` renamed; `+422` new v1.1 questions |
| Source coverage — full (v1.1 ledger) | 93.9% | **93.9%** | `0` | `docs/swarm-b/SOURCE-COVERAGE-LEDGER-FINAL.json` (`124/132` actionable) |
| Source coverage — touched (v1.1 ledger) | 100.0% | **100.0%** | `0` | `132/132` actionable (`141` total rows) |
| Source coverage — `NOT_YET_EXTRACTED` (v1.1 ledger) | 0 | **0** | `0` | `8 PARTIALLY_EXTRACTED` remain (5 IT3190, 1 IT3180, 2 IT3120) |
| Source coverage — legacy v1.0 audit ledger (`docs/audit/SOURCE-COVERAGE-LEDGER.json`) | *(stale v1.0)* | `85.6%` full / `95.5%` touched / `6 NOT_YET` | **-8.3pp / -4.5pp / +6** | **Expected delta:** untouched by Swarm B (`2026-12-08T22:07:34Z`) to keep 0 shared-doc conflicts |

### 3.2 Breakdown by Subject

| Subject | Pack Ver | Q (`v1.0 → v1.1`) | `VERIFIED` (`%`) | `P / C / U` | Source / Gen | Exams (`C/P/E`) | Lessons (Self-Checks) | Flashcards | Cheat Sheets (Entries) | Figures (`MiB`) | Coverage Full / Touched (v1.1) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | ---: | :---: | :---: | :---: |
| `it3190` | `1.1.0` | `140 → 141` (+1) | `135` (`95.74%`) | `3 / 2 / 1` | `123 / 18` | `5` (`0/5/0`) | `14` (`42/42 V`) | 77 | `2` (`63`) | `11` (`1.43`) | `73.7% / 100.0%` |
| `it3180` | `1.1.0` | `723 → 1,003` (+280) | `943` (`94.02%`) | `38 / 6 / 16` | `1,003 / 0` | `19` (`15/4/0`) | `16` (`48/48 V`) | 84 | `3` (`39`) | `168` (`9.26`) | `98.7% / 100.0%` |
| `it3120` | `1.1.0` | `322 → 463` (+141) | `429` (`92.66%`) | `26 / 6 / 2` | `458 / 5` | `18` (`14/2/2`) | `14` (`28/28 V`) | 84 | `2` (`29`) | `321` (`16.01`) | `94.1% / 100.0%` |
| **TOTAL** | `1.1.0` | **`1,185 → 1,607` (+422)** | **`1,507` (`93.78%`)** | **`67 / 14 / 19`** | **`1,584 / 23`** | **`42` (`29/11/2`)** | **`44` (`118/118 V`)** | **245** | **`7` (`131`)** | **`500` (`26.70`)** | **`93.9% / 100.0%`** |

### 3.3 Source-Reference Count Method Note

- `questions.json` contains **`3,342`** raw `sourceRefs[]` entries (`469` IT3190, `1,990` IT3180, `883` IT3120) and `0` questions with empty `sourceRefs`.
- Unique `(questionId, materialId)` pairs across `sourceRefs`, `answerProvenance.sourceRefs`, and `originalExamRefs`: **`2,870`** (`394` IT3190, `1,752` IT3180, `724` IT3120).
- `docs/swarm-b/SOURCE-COVERAGE-LEDGER-FINAL.json` `totalQuestionLinks` (sum of per-material `extractedQuestionCount`, including exam-level material links): **`3,069`** (`396` IT3190, `1,798` IT3180, `875` IT3120).

---

## 4. v1.0.0 (`498a842`) Compatibility & Answer Changes

- **Preserved IDs:** `1,185 / 1,185` (`0` missing, `0` renamed).
- **New v1.1 questions (`+422`):** `360 VERIFIED`, `58 PROVISIONAL`, `4 CONFLICTING`, `0 UNVERIFIED` (+1 IT3190, +280 IT3180, +141 IT3120).
- **Status transitions among baseline questions:**
  - Promotions to `VERIFIED` (`211`): `152 PROVISIONAL->VERIFIED`, `45 UNVERIFIED->VERIFIED`, `14 CONFLICTING->VERIFIED`.
  - Other updates (`5`): `4 UNVERIFIED->PROVISIONAL`, `1 UNVERIFIED->CONFLICTING`.
  - Downgrades from `VERIFIED` (`3`):
    - `it3180-q-m67-017`: `VERIFIED → CONFLICTING` (`['opt-b'] → []`, `answerContractVersion: 2`)
    - `it3180-q-lms-185`: `VERIFIED → CONFLICTING` (`['opt-c'] → []`, `answerContractVersion: 2`)
    - `it3120-q-ck242k5-008`: `VERIFIED → UNVERIFIED` (`['opt-b', 'opt-c'] → []`, `answerContractVersion: 2`)
- **Correct-answer changes (`105` baseline questions: `2` IT3190, `11` IT3180, `92` IT3120):**
  - **`0` `VERIFIED → VERIFIED` answer flips.**
  - Transitions: `45 UNVERIFIED->VERIFIED`, `39 PROVISIONAL->VERIFIED`, `14 CONFLICTING->VERIFIED`, `4 UNVERIFIED->PROVISIONAL`, `2 VERIFIED->CONFLICTING`, `1 VERIFIED->UNVERIFIED`.
  - **`105 / 105` (`100%`)** received `answerContractVersion: 2` (`220` total baseline questions bumped `1 → 2`: `10` IT3190, `23` IT3180, `187` IT3120), integrating directly with `detectAnswerContractStaleness()` in `src/core/engine/grading.ts`.
- **Legacy duplicate pairs:** `16` exact duplicate pairs remain intentionally retained for ID compatibility (flagged as `WARN` by `audit_content_quality.mjs`, `16/16 VERIFIED`, `keyParity: true`), indexed in [DUPLICATE-ALIAS-MAP.json](../swarm-b/DUPLICATE-ALIAS-MAP.json).

---

## 5. Pack Sync, Schema Compatibility & Publication Manifest

- **`public/packs/` vs `src/data/`:** Runtime packs exist solely in `public/packs/{it3190,it3180,it3120}/*.json` (27 shards, all `schemaVersion: "1.0.0"`, `packVersion: "1.1.0"`, 3/3 `manifest.json` count blocks match shard arrays). `src/data/` holds only the unit-test fixture `src/data/fixtures/smoke-pack.ts` (`packVersion: "1.0.0-smoke"`) — no duplicate packs or drift.
- **ZIP B parity:** `27 / 27` pack JSON shards in `public/packs/` match `/Users/huy/Desktop/Exam-Studio-v1.1-Content-Completion-Review.zip` byte-for-byte (`0` SHA-256 mismatches).
- **Schema/contract audit (Swarm A UI ↔ Swarm B packs):**
  - `SubjectPackSchema` (`schemaVersion: "1.0.0"`) accepts 100% of merged packs (`content-integrity.test.ts` 22/22 PASS, `swarm-b-content-regression.test.ts` 8/8 PASS).
  - No hardcoded v1.0.0 question totals (`1185`, `939`, `723`, `322`) or coverage percentages (`85.6`, `95.5`) were found in `src/`.
  - `answerContractVersion` and `contentVersion` (`1.1.0`) are read dynamically across `grading.ts`, `mockExam.ts`, `PracticePage.tsx`, `LessonDetailPage.tsx`, `OriginalExamDetailPage.tsx`, `MockExamRunnerPage.tsx`, and `IssueReportModal.tsx`.
  - `exam.answerKeyStatus` (including `NO_KEY` on new `it3180-exam-20252-review197`) and `exam.completeness` are already handled via typed label maps and filter enums.
- **Non-blocking observations handed off to downstream waves (not edited in F0):**
  1. All 7 cheat sheets across the 3 subjects leave sheet-level `chapterId` unset (`0/7`), carrying chapter linkage via `groups[].topicId` (`39/39` groups: 15 IT3190, 16 IT3180, 8 IT3120) — relevant to Wave F2's Cheat Sheet chapter-stats task and `scripts/generate-content-reports.mjs:589`.
  2. `it3180-exam-20252-review197` (`197` MCQ from blank MS Form `it3180-mat-075`) has `completeness: "COMPLETE"`, `answerKeyStatus: "NO_KEY"`, with `170 VERIFIED` (slide/textbook proof) and `27 PROVISIONAL` — Wave F2 can clarify wording when displaying `NO_KEY` exams containing independently verified questions.
  3. Legacy v1.0 docs (`docs/audit/SOURCE-COVERAGE-LEDGER.json`, `docs/content/` generated reports, `README.md`, `docs/project-state.json`) remain at v1.0.0 snapshot values until release-doc refresh.
  4. `scripts/audit_content_quality.mjs:534,536` and `scripts/update_coverage_ledger.py:212` reference legacy `ctx.passage`/`ctx.sourceRef` instead of `ctx.body`/`ctx.sourceRefs[]` (already flagged in Swarm B notes §5).
- **`docs/content/PUBLICATION-MANIFEST.json` (`141` entries, `140` unique, all unique `< 25 MiB`):**
  - `PENDING_OWNER_REVIEW`: **`132`** (`110` clean, `22` needs manual privacy check)
  - `HOLD_PRIVACY`: **`8`**
  - `DUPLICATE_ALIAS`: **`1`**
  - `APPROVED_PUBLIC` / `approvedOpenLicense`: **`0`** (default-deny strictly preserved)

---

## 6. Verification Results

| Command | Exit | Key Output |
| --- | :---: | --- |
| `npm run typecheck` | `0` | `tsc --noEmit` clean (0 errors) |
| `npm run validate:content` | `0` | `PASS — 0 error(s), 0 warning(s), 0 broken source link(s), 0 exam contamination(s)` (1,607 unique Q, 1,584 source, 23 gen, 1,507 V / 67 P / 14 C / 19 U, 29/11/2 exams, 44 lessons, 245 cards, 7 sheets, 141 mats) |
| `node scripts/audit_content_quality.mjs` | `0` | `ERROR=0 \| WARN=16 \| INFO=3 \| KaTeX=5533 (err=0) \| Figures=500 (26.7 MiB)` |
| `npm run test` | `0` | `7 passed (7)` test files, `111 passed (111)` tests (`2.02s`) — includes `content-integrity.test.ts` (22) & `swarm-b-content-regression.test.ts` (8) |
| `npm run check:tokens` | `0` | `4322 refs (135 unique) across 12 CSS + 73 TS(X) files. Undefined: 0.` |
| `/opt/anaconda3/bin/python3 scripts/verify_math_it3190.py --self-test` | `0` | `ALL 13 FORMULA SUITES PASSED (0 failures)` |
| `/opt/anaconda3/bin/python3 scripts/verify_math_it3190_v11.py` | `0` | `30/30 PASS, 0 FAIL (all 27 scriptVerified covered)` |
