# Exam Studio v1.1 — Swarm B Content Completion Plan

- **Branch:** `feature/content-completion` (baseline commit `498a842`)
- **Worktree (sole write root):** `/Users/huy/.gemini/antigravity/worktrees/Exam Web/content_completion_swarm`
- **Main repo (strictly read-only, macOS NFD `o\u0302`):** `/Users/huy/Documents/Web ôn thi/Exam Web`
- **Scope:** Content-only across `it3190`, `it3180`, `it3120` (no edits to UI, CSS, core engines, Dexie/persistence, Zod schemas, or `PUBLICATION-MANIFEST.json` promotions to `APPROVED_PUBLIC`).
- **Machine-readable baseline:** [CONTENT-BASELINE.json](./CONTENT-BASELINE.json)
- **Live wave tracker:** [CONTENT-PROGRESS.json](./CONTENT-PROGRESS.json)

---

## 1. Verified Baseline (`498a842`)

| Subject | Unique Q (Src/Gen) | VER | PROV | CONF | UNVER | Non-VER | Exams (C/P/E) | Lessons (SC) | Flashcards | Sheets / Entries | Mats |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: | :---: | ---: | :---: | ---: |
| `it3190` | 140 (122/18) | 125 | 10 | 4 | 1 | 15 | 5 (0/5/0) | 14 (42) | 72 | 2 / 63 | 20 |
| `it3180` | 723 (723/0) | 683 | 11 | 6 | 23 | 40 | 17 (13/4/0) | 16 (48) | 81 | 3 / 39 | 83 |
| `it3120` | 322 (317/5) | 131 | 136 | 11 | 44 | 191 | 18 (11/5/2) | 14 (28) | 80 | 2 / 27 | 38 |
| **TOTAL** | **1,185 (1,162/23)** | **939** | **157** | **21** | **68** | **246** | **40 (24/14/2)** | **44 (118)** | **233** | **7 / 129** | **141** |

- **Source coverage ledger:** 141 files (140 unique after 12p `DUPLICATE_ALIAS` `it3180-mat-069` → `it3180-mat-060`; 4,000 unique pages / 4,012 gross pages); 132 actionable unique files → **85.6% full** (104 `EXTRACTED` + 9 `ESSAY_OR_RUBRIC_REFERENCE`), **95.5% touched** (+ 13 `PARTIALLY_EXTRACTED`), **6 `NOT_YET_EXTRACTED`**.
- **Publication manifest:** 132 `PENDING_OWNER_REVIEW`, 8 `HOLD_PRIVACY` (`it3190-mat-019`, `it3190-mat-020`, `it3180-mat-066`, `it3180-mat-072`, `it3180-mat-078`, `it3120-mat-001`, `it3120-mat-019`, `it3120-mat-035`), 1 `DUPLICATE_ALIAS`, **0 `APPROVED_PUBLIC`**.
- **Baseline gates:** `validate-content.mjs` PASS (0 errors, 0 warnings, 0 broken refs, 0 contaminations); `audit_content_quality.mjs` PASS (0 errors, 0 warnings, 5 info: 2 `PDFTEX_KERNING_CANDIDATE`, 3 `UNUSED_FIGURES`; 4,954 KaTeX expressions, 0 errors; 460 figures on disk / 23.84 MiB).
- **Notable sub-count notes (all 19 Lead Reviewer top-level numbers match):**
  1. `sad-verifier-a` Partition A total is **96** (`ch-01,03,04,07,08,09,10`), with exact split **74P / 5C / 17U** (`ch-08` contains 1 `UNVERIFIED`: `it3120-q-tt232-005`, omitted from brief #8's 16U sum). Partition B (`ch-05,06`) is **95** (**62P / 6C / 27U**).
  2. All 5 IT3190 `OriginalExam` objects are `PARTIAL`, while the ledger shows 4 `PARTIALLY_EXTRACTED` because `it3190-mat-019` has `expectedCandidateQuestions = 39` (`39/39 >= 0.80`).
  3. All 7 cheat sheets across all 3 subjects omit top-level `chapterId` (using `group.topicId` instead), so `CONTENT-SUMMARY.json` reports `cheatSheetEntries: 0` per chapter uniformly due to `scripts/generate-content-reports.mjs:589` — not an IT3190 data omission.
  4. Non-positional option IDs exist (`it3120-q-ck242k5-016` has `opt-a, opt-c, opt-b, opt-d`; 7 IT3180 `true_false` items have `opt-false, opt-true`; 2 IT3190 items have `opt-a..opt-g`).

---

## 2. Task Ownership Map (12 Active Agents)

*(Passive `monitor` is excluded from implementation roster.)*

| Worker | Wave | Exclusive Output Paths | Scope | Reviewer |
| --- | :---: | --- | --- | --- |
| `integrator` | B0, B5, B7 | `docs/swarm-b/*`, `.work/swarm-b/{baseline-packs,queues,scripts,source-cache-index.json}`, wave B5 `public/packs/*`, wave B7 regenerated reports, `logs/workers/integrator.log` | Baseline, isolated `node_modules`, queues, `check_patch.py`, cross-worker dedup & merge, `answerContractVersion` bumps, full validation & handover | Coordinator |
| `ml-verifier` | B2+B3 | `.work/swarm-b/patches/ml-verifier/question-updates.json`, `scripts/verify_math_it3190_v11.py`, `public/figures/it3190/v11-mv-*`, `logs/workers/ml-verifier.log` | 15 non-VER IT3190 Qs (10P/4C/1U) + high-risk & math sweep of 125 baseline VER Qs | `reviewer-ml-se` |
| `ml-extractor` | B1 | `.work/swarm-b/patches/ml-extractor/{source-extraction.json,exam-audit.md}`, `public/figures/it3190/v11-ext-*`, `logs/workers/ml-extractor.log` | All 20 IT3190 files; deep audit of `mat-015..020` (incl. 40p map for `mat-017`) | `reviewer-ml-se` |
| `se-verifier` | B2+B3 | `.work/swarm-b/patches/se-verifier/question-updates.json`, `public/figures/it3180/v11-sv-*`, `logs/workers/se-verifier.log` | 40 non-VER IT3180 Qs (11P/6C/23U), incl. 15 `mat-071` diagram recoveries | `reviewer-ml-se` |
| `se-extractor-a` | B1 | `.work/swarm-b/patches/se-extractor-a/{source-extraction.json,mat061-candidate-audit.json,extraction-report.md}`, `public/figures/it3180/v11-sea-*`, `logs/workers/se-extractor-a.log` | IT3180 `mat-061` (~445 candidate audit), `mat-035`, `mat-043`, `mat-068`, `mat-074`, plus gap-check of near-dups/`EXTRACTED` exams | `reviewer-ml-se` |
| `se-extractor-b` | B1 | `.work/swarm-b/patches/se-extractor-b/{source-extraction.json,dedup-audit.json,extraction-report.md}`, `.work/swarm-b/ocr/it3180-mat-072.json` (if needed), `public/figures/it3180/v11-seb-*`, `logs/workers/se-extractor-b.log` | IT3180 `NOT_YET_EXTRACTED` `mat-062`, `mat-066` (`HOLD_PRIVACY`), `mat-072` (`HOLD_PRIVACY`), `mat-075` | `reviewer-ml-se` |
| `sad-verifier-a` | B2+B3 | `.work/swarm-b/patches/sad-verifier-a/{question-updates.json,batch-*.json,chunk-*.json}`, `public/figures/it3120/v11-va-*`, `logs/workers/sad-verifier-a.log` | 96 non-VER IT3120 Qs in `ch-01,03,04,07,08,09,10` (74P/5C/17U) | `reviewer-sad` |
| `sad-verifier-b` | B2+B3 | `.work/swarm-b/patches/sad-verifier-b/{question-updates.json,chunk-1-ch05.json,chunk-2-ch06.json}`, `public/figures/it3120/v11-vb-*`, `logs/workers/sad-verifier-b.log` | 95 non-VER IT3120 Qs in `ch-05,06` (62P/6C/27U) | `reviewer-sad` |
| `sad-extractor` | B1 | `.work/swarm-b/patches/sad-extractor/{source-extraction.json,candidate-audit.json,extraction-report.md}`, `public/figures/it3120/v11-ext-*`, `logs/workers/sad-extractor.log` | All 38 IT3120 files; deep audit of `mat-015,017,020,023,027,029` + low-count check | `reviewer-sad` |
| `theory-editor` | B4 | `.work/swarm-b/patches/theory-editor/{theory-updates.json,theory-audit-report.md}`, `logs/workers/theory-editor.log` | Surgical QA across 44 lessons, 7 cheat sheets (129 entries), 233 flashcards, 118 self-checks | `reviewer-ml-se` |
| `reviewer-ml-se` | B6 | `.work/swarm-b/reviews/review-{baseline-ml-se,ml-verifier,ml-extractor,se-verifier,se-extractor-a,se-extractor-b,theory-editor}.json`, `logs/workers/reviewer-ml-se.log` | Independent read-only review of baseline IT3190/IT3180 `VERIFIED` sample + 6 author patches | `integrator` / Coordinator |
| `reviewer-sad` | B6 | `.work/swarm-b/reviews/review-{baseline-sad,sad-verifier-a,sad-verifier-b,sad-extractor}.json`, `logs/workers/reviewer-sad.log` | Independent read-only review of baseline IT3120 `VERIFIED` sample + 3 author patches | `integrator` / Coordinator |

**Queue files:**
- `.work/swarm-b/queues/non-verified-it3190.json` (15)
- `.work/swarm-b/queues/non-verified-it3180.json` (40)
- `.work/swarm-b/queues/non-verified-it3120-a.json` (96)
- `.work/swarm-b/queues/non-verified-it3120-b.json` (95)

---

## 3. Patch & Validation Contract

1. **Verifiers (`question-updates.json` and incremental chunk files):**
   - Keys: `worker`, `subjectId`, `generatedAt`, optional `newFigures` / `verifiedSpotCheckSummary`, `updates[]`.
   - Each update entry: `id`, `action` (`UPDATE | KEEP`), `oldStatus`, `newStatus`, `oldCorrectOptionIds`, `newCorrectOptionIds`, `answerChanged`, `patch` (exact `QuestionSchema` fields to overwrite on the baseline object), `evidence` (`hierarchyTier`, `citations[{materialId,page,quoteOrFact}]`, `externalSources`, `independentSolveSummary`, `scriptRef`, `changeReason`, `remainingBlocker`, `resolutionCondition`, `explanationOrHintUpgraded`).
2. **Extractors (`source-extraction.json`):**
   - Keys: `worker`, `subjectId`, `generatedAt`, `materialDispositions[]`, `newQuestions[]`, `newQuestionEvidence`, `existingQuestionRefAdditions[]`, `examUpdates[]`, `newFigures[]` (plus optional `mat017PageMap`, `theoryCitationNotes`, `newContexts[]`).
   - Deterministic ID prefixes to avoid collisions:
     - `ml-extractor`: `it3190-q-ck221-...` (unused)
     - `se-extractor-a`: `it3180-q-m{61,68,74,35,43}v11-<3d>`
     - `se-extractor-b`: `it3180-q-m{62,66,72,75}v11-<3d>`
     - `sad-extractor`: `it3120-q-m{15,17,20,23,27,29,...}v11-<3d>`
   - **Never** add `GENERATED_PRACTICE` to `OriginalExam.questionOrder`.
3. **Theory editor (`theory-updates.json`):**
   - Keys: `worker`, `generatedAt`, `auditSummary`, `subjects.{it3190,it3180,it3120}.{lessonUpdates,cheatsheetUpdates,flashcardUpdates,newFlashcards,removedFlashcardIds}`.
4. **Hard schema invariants (`src/core/schemas/content.schema.ts`):**
   - Inside pack fields (`patch.sourceRefs`, `newQuestions[].sourceRefs`, `answerProvenance.primarySource`, `figureRef.sourceRef`, `competingAnswers[]`), use **`pdfPage`** (1-based int bounded by `pageCount`), **NOT** `page`. `evidenceType` is required on `SourceReference`.
   - `CONFLICTING` and `UNVERIFIED` **must** set `correctOptionIds: []`. `CONFLICTING` **must** supply `answerProvenance.competingAnswers` (`length >= 2`).
   - `VERIFIED` forbids `answerProvenance.basis` of `NO_KEY_AVAILABLE` / `CONFLICTING_SOURCES`; single-answer items must use `single_choice` (avoid `VERIFIED` `multiple_choice` with 1 key).
   - Provide full `optionExplanations` keyed by exact `option.id`, 3 strictly ascending non-spoiler `hints` (`1 -> 2 -> 3`), zero hardcoded option letters (`A`–`F`), valid KaTeX (`throwOnError: true`), zero unescaped JSON LaTeX control chars (`\f`, `\b`, `\t`), and **zero raw PII** (8-digit MSSV, VN phones, non-example emails, LMS tokens/watermarks, student names).
5. **Pre-submission check (run before pinging reviewer):**
   ```bash
   /opt/anaconda3/bin/python3 .work/swarm-b/scripts/check_patch.py <path-to-patch.json>
   # Optional partition completeness check:
   /opt/anaconda3/bin/python3 .work/swarm-b/scripts/check_patch.py <path-to-patch.json> --check-queue .work/swarm-b/queues/<queue>.json
   ```
6. **Review handoff gate:** `integrator` merges **only** patches whose corresponding `.work/swarm-b/reviews/review-<worker>.json` has `"overallStatus": "APPROVED"`.
7. **Versioning in Wave B5:** `integrator` increments `answerContractVersion` (`+1`) on any question whose `correctOptionIds`, `verificationStatus`, `questionType`, or option IDs change, bumps `contentVersion` to `"1.1.0"` on touched/new questions, updates `manifest.counts` + `packVersion`, and keeps `originalExamRefs` ↔ `exam.questionOrder` synchronized.

---

## 4. Wave B0 → B7 Milestones

- **Wave B0 (Done):** Worktree & source-read-only verified, isolated CoW `node_modules` cloned, baseline validators green, baseline snapshot + SHA-256 + `.work/` cache index + 4 queues + `check_patch.py` published.
- **Waves B1–B4 (Active in parallel):** 4 extractors (B1), 4 verifiers (B2+B3), and 1 theory editor (B4) emit isolated patches and figure crops; no shared writes to `public/packs/`.
- **Wave B6 (Active rolling):** `reviewer-ml-se` and `reviewer-sad` audit baseline `VERIFIED` high-risk samples first, then independently review incoming chunks/patches (100% of promotions to `VERIFIED`, answer flips, math, recovered diagrams, new `VERIFIED` Qs, material dispositions, and factual theory edits).
- **Wave B5 (On approval):** `integrator` applies approved patches deterministically, cross-deduplicates extractors (`se-extractor-a` ↔ `se-extractor-b` and intra-subject), updates `exams.json`, `lessons.json`, `cheatsheets.json`, `flashcards.json`, `contexts.json`, and `manifest.json`, and updates `CONTENT-PROGRESS.json`.
- **Wave B7 (Final gate):** Copy read-only `.work/ocr/summary.json` and `.work/parsed/parse-summary.json` if needed for ledger continuity, run `validate-content.mjs`, `audit_content_quality.mjs`, `update_coverage_ledger.py`, `generate-content-reports.mjs`, typecheck/tests/build (`tsc`, `vitest`, `vite build` as instructed, <=2 heavy local procs), write final before/after delta & handover docs under `docs/swarm-b/`, verify clean PII & `PUBLICATION-MANIFEST.json` (`0 APPROVED_PUBLIC`), and await coordinator commit instruction.
