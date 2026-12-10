# Exam Studio v1.3.0 RC2 — UI/UX Issue Register

- **Audit Date:** 2026-12-10
- **Auditor:** `global-ux-auditor`
- **Audited Baseline:** Branch `feature/oop-expansion`, RC1 HEAD `f29ef86218d8cd5d86ed6aca0a2d87869e165897`
- **Evidence Sources:**
  1. **PO Screen Recording (FOUND & REVIEWED IN FULL):** `<LOCAL_SCREENCAPTURE_DIR>/<PO_SCREEN_RECORDING>.mp4` (`189.21s` / `03:09`, `3024×1964`, `43.1 fps`, 95 frames extracted every 2s via Swift `AVFoundation` into `.extracted/rc2-video-frames/`, 73 distinct transitions reviewed across 19 contact sheets).
  2. **Live Playwright Audit & Measurements:** `scripts/rc2-before-audit.mjs` against local `vite preview` (`127.0.0.1:4183`) across all 4 subjects (`it3190`, `it3180`, `it3120`, `it3100`), desktop (`1440×900`, `1280×800`, `1024×768`, `960×800`) + mobile (`390×844`, `360×800`), light & dark themes, plus 24 BEFORE screenshots in `docs/v1.3/rc2/screenshots/before/`.
  3. **Read-Only Source Code Audit:** `src/features/practice/`, `src/features/exams/`, `src/features/library/`, `src/features/account/`, `src/components/`, `src/app/layout.css`, `src/styles/tokens.css`.

---

## Summary Counts & RC2 Close-Out Status

| Category / Severity | Count | Issue IDs | RC2 Status |
| --- | ---: | --- | --- |
| **P0 — Critical (Must Fix in RC2)** | **3** | `UX-001`, `UX-002`, `UX-003` | **3 / 3 `FIXED_AND_VERIFIED`** |
| **P1 — High (Must Fix in RC2)** | **7** | `UX-004`, `UX-005`, `UX-006`, `UX-007`, `UX-008`, `UX-009`, `UX-010` | **7 / 7 `FIXED_AND_VERIFIED`** |
| **P2 — Medium (Safe High-Value Polish)** | **6** | `UX-011`, `UX-012`, `UX-013`, `UX-014`, `UX-015`, `UX-016` | **6 / 6 `FIXED_AND_VERIFIED`** |
| **Actionable Total (`REPRODUCED_BUG` + `UX_IMPROVEMENT`)** | **16** | `12 REPRODUCED_BUG`, `4 UX_IMPROVEMENT` | **16 / 16 `FIXED_AND_VERIFIED`** |
| **Non-Actionable / Contract Guardrails** | **4** | `UX-017`–`UX-020` (`2 VALID_EXISTING_BEHAVIOR`, `1 COSMETIC_PREFERENCE`, `1 NOT_REPRODUCED`) | **4 / 4 `VERIFIED_INTACT` / `CLOSED_NO_CHANGE`** |

### RC2 Close-Out Verification Index (`UX-001` – `UX-020`)

| Issue ID | Severity | Classification | Status | Key Verification Evidence (`#59`, `#63`, Automated Gates & Visual Artifacts) |
| --- | --- | --- | --- | --- |
| **`UX-001`** | P0 | `REPRODUCED_BUG` | **`FIXED_AND_VERIFIED`** | `ACTION-BAR-POSITION-TESTS.json` (`17/17` series, `310` transitions, `allSeriesPassed=true`): Desktop `1440×900`/`1280×800`/`1024×768` × 4 subjects & split-pane **`ΔX=0.0px`, `ΔY=0.0px`, `aboveStem=100%`, `belowFold=0`, `scrolledBarTop=8px`**; Mobile `390×844`/`360×800` preserved fixed-bottom (`ΔX=0.0px`, `ΔY=0.0px`). `screenshots/before/08,09` → `screenshots/after/08,09,15,16,26`; `recordings/desktop-top-action-bar-acceptance.webm` (`1.7M`) & `mobile-bottom-action-bar-acceptance.webm` (`295K`). |
| **`UX-002`** | P0 | `REPRODUCED_BUG` | **`FIXED_AND_VERIFIED`** | `ACTION-BAR-POSITION-TESTS.json` (`extraChecks.breakpoint960`): `quickbarFlexDir="row"`, `quickbarHeight=36px` (down from `378px` 10-row tower). `screenshots/before/07,15,16` → `screenshots/after/07-it3100-practice-desktop-1440-quickbar-fixed.png`, `15`, `16`, `26`. |
| **`UX-003`** | P0 | `REPRODUCED_BUG` | **`FIXED_AND_VERIFIED`** | `ACTION-BAR-POSITION-TESTS.json` (`extraChecks.scrollAndToggle`): `doubleEnterMistakeToastCount=1` (down from `2`); `handleCheckAnswer` + `ShortAnswerInput` Enter guard + dedup toast ID verified in `tests/e2e/rc2-global-ux.spec.ts`. `screenshots/before/11` → `screenshots/after/11-it3100-practice-short-answer-expanded-expl.png`. |
| **`UX-004`** | P1 | `REPRODUCED_BUG` | **`FIXED_AND_VERIFIED`** | `.ex-badge--wrap` & `.ex-score-dial .ex-badge` wrapping verified (`overflowPx=0` on desktop Exam Results & mobile Mock Setup, down from `+57px` / `+201px`). `screenshots/before/18` → `screenshots/after/18-it3100-mock-exam-results-clean-badge.png`. |
| **`UX-005`** | P1 | `REPRODUCED_BUG` | **`FIXED_AND_VERIFIED`** | `.ex-history-table-wrap` fits `948/948` (`overflowPx=0`, down from `+37px`) at `1440×900` & `1280×800`; `Thi lại` fully visible. `screenshots/before/19` → `screenshots/after/19-it3100-mock-exam-history-table-clean.png`. |
| **`UX-006`** | P1 | `REPRODUCED_BUG` | **`FIXED_AND_VERIFIED`** | `ACTION-BAR-POSITION-TESTS.json` (`extraChecks.breakpoint960`): at `960×800`, `barPosition="sticky"`, `barLeft=232`, `sidebarRight=208`, `overlapsSidebar=false`, `overflowX=0`. |
| **`UX-007`** | P1 | `REPRODUCED_BUG` | **`FIXED_AND_VERIFIED`** | Shared `compareSemestersDesc` & `formatSemesterLabel` (`src/core/utils/format.ts`): `HK 2025.1` first, `0` raw slugs (`hust-exercises`, `external-*`) visible (`tests/e2e/rc2-global-ux.spec.ts`). `screenshots/before/17` → `screenshots/after/17-it3100-original-exams-semester-sort.png`. |
| **`UX-008`** | P1 | `REPRODUCED_BUG` | **`FIXED_AND_VERIFIED`** | `.es-qc-type-pill` `nowrap` 1-line crisp; live staged PDF split-pane loads `5/5` subjects HTTP `200 application/pdf` (`%PDF-`); `MaterialViewerPage` `LOCAL_ONLY` shows accurate non-PII copy (`hasFalsePiiText=false`). `screenshots/before/13` → `screenshots/after/13-it3100-practice-split-pane-live-pdf.png`, `25-it3100-material-viewer-withheld-local-only.png`. |
| **`UX-009`** | P1 | `REPRODUCED_BUG` | **`FIXED_AND_VERIFIED`** | `sessionRestoreBanner` renders below sticky top action bar (`ΔY=0px`) and auto-dismisses on question navigation (`PracticePage.tsx`), verified in `tests/e2e/rc2-global-ux.spec.ts` (#59, #63). |
| **`UX-010`** | P1 | `REPRODUCED_BUG` | **`FIXED_AND_VERIFIED`** | Shortcut hint hides bogus `A–B chọn đáp án` on `short_answer`/`written_code` (`hasBogusAB=false`) and supports `1–9` preserving `H` for Hints (`tests/e2e/rc2-global-ux.spec.ts`). `screenshots/after/11,12`. |
| **`UX-011`** | P2 | `UX_IMPROVEMENT` | **`FIXED_AND_VERIFIED`** | HUST-first Library sort (`Bài 1..3` lectures before `[External — ...]`) verified on `/subject/it3100/library` (`tests/e2e/rc2-global-ux.spec.ts`). `screenshots/before/20,21` → `screenshots/after/20-it3100-library-materials.png`, `21-it3190-library-materials.png`. |
| **`UX-012`** | P2 | `REPRODUCED_BUG` | **`FIXED_AND_VERIFIED`** | Mock Exam Setup `"Đề đã chọn"` renders full cleaned selected exam title instead of raw semester (`#59`, `tests/e2e/rc2-global-ux.spec.ts`). |
| **`UX-013`** | P2 | `REPRODUCED_BUG` | **`FIXED_AND_VERIFIED`** | `AccountSettingsSection.tsx` updated from `(3 môn)` to `(4 môn)` (`#59`, `#63`). `screenshots/before/24` → `screenshots/after/24-settings-account-desktop.png`. |
| **`UX-014`** | P2 | `UX_IMPROVEMENT` | **`FIXED_AND_VERIFIED`** | Original Exam 3-column cards single-row footer (`rowCount=1`) and Stats `.table-scroll` `overflowPx=0` at `1440×900` (`#59`, `tests/e2e/rc2-global-ux.spec.ts`). `screenshots/after/17`. |
| **`UX-015`** | P2 | `UX_IMPROVEMENT` | **`FIXED_AND_VERIFIED`** | Desktop `.ex-runner .ex-q-actions` sticky nav verified in closed-book Mock Exam Runner without exposing hints/explanations/check buttons (`#59`, `tests/e2e/rc2-global-ux.spec.ts`). |
| **`UX-016`** | P2 | `UX_IMPROVEMENT` | **`FIXED_AND_VERIFIED`** | Duplicate untouched `0`-answered `in_progress` mock attempts deduplicated (`inProgressBanners=1`) while preserving attempts with `>= 1` answer (`#59`, `tests/e2e/rc2-global-ux.spec.ts`). |
| **`UX-017`** | Guardrail | `VALID_EXISTING_BEHAVIOR` | **`VERIFIED_INTACT`** | Mobile fixed-bottom contract preserved verbatim: `ACTION-BAR-POSITION-TESTS.json` (`390×844` `it3100`/`it3190` × 20, `360×800` `it3100` × 10): `ΔX=0.0px`, `ΔY=0.0px`, `belowFold=0`; `recordings/mobile-bottom-action-bar-acceptance.webm` (`295K`), `screenshots/after/16,26`. |
| **`UX-018`** | Guardrail | `VALID_EXISTING_BEHAVIOR` | **`VERIFIED_INTACT`** | Home, Overview, Flashcards, Cheat Sheet, Dark Mode preserved cleanly with zero redesign (`screenshots/after/01,02,03,14,22,23`, `npm run check:tokens` EXIT 0, `tests/e2e/it3100-oop.spec.ts` `8/8 PASS`). |
| **`UX-019`** | Note | `COSMETIC_PREFERENCE` | **`CLOSED_NO_CHANGE`** | Documented out-of-scope cosmetic/content observations; RC1 pack immutability preserved (`compare-baseline-manifest.mjs` EXIT 0, `validate:content` EXIT 0). |
| **`UX-020`** | Guardrail | `NOT_REPRODUCED` | **`VERIFIED_INTACT`** | Confirmed `0px` page horizontal overflow across all 6 viewports (`1440×900`, `1280×800`, `1024×768`, `960×800`, `390×844`, `360×800`), `0` broken images, `0` console/page/404 errors, `0` Guest `/api/sync/*` calls (`#63`, `tests/e2e/rc2-global-ux.spec.ts` `4/4 PASS`). |

---

## Detailed Register (`UX-001` – `UX-020`)

### UX-001 — PracticePage desktop primary action bar shifts wildly on both X and Y axes and drops below fold
- **Source:** Video `01:50`, `01:52`, `01:54`, `01:56`, `02:08`, `02:10`, `02:12`, `02:18`, `02:20`, `02:22` | Playwright 4-subject drift benchmark (`scripts/rc2-before-audit.mjs`) | Code audit
- **Classification:** `REPRODUCED_BUG`
- **Severity:** **P0**
- **Screen / Page:** PracticePage (`/subject/:subjectId/practice`)
- **Subject(s):** ALL 4 (`it3190`, `it3180`, `it3120`, `it3100`)
- **Repro steps:**
  1. Open `/subject/it3190/practice`, `/subject/it3180/practice`, `/subject/it3120/practice`, or `/subject/it3100/practice` on desktop (`1440×900` or `1280×800`).
  2. Click `Câu tiếp` across 20 consecutive questions and record `getBoundingClientRect()` of `Kiểm tra đáp án` / `Đối chiếu barem` and `Câu tiếp`.
- **Actual behavior:**
  - At `1440×900`: Primary button X shifts by **`140.0px`** (`x = 1024.3px` ↔ `1164.3px`) on ALL 4 subjects because `.es-pr-column` flips between `740px` (`--reading-max-width`) and `1020px` (`--reading-wide-max-width`) per question (`2–15` horizontal jumps per 20 transitions).
  - Primary button Y shifts by **`340.9px` – `1,064.6px`** (`it3120`: `340.9px`, `it3180`: `588.7px`, `it3100`: `736.1px`, `it3190`: `1,064.6px`), and falls completely below the fold on tall questions (`1/20` IT3190, `5/20` IT3180, `20/20` IT3100).
  - Evidence screenshots: `08-it3100-practice-short-q-actionbar.png` vs `09-it3100-practice-long-code-q-actionbar.png`.
- **Expected behavior:** Per Master Prompt Section 9.1 (NON-NEGOTIABLE):
  - **Desktop (`>= 960px`):** Primary action bar (`.es-pr-actions` / shared `PracticeActionBar`) sits as a **Desktop Sticky TOP Action Bar immediately below the compact practice/question info header and directly ABOVE the question stem/content** (NEVER a desktop bottom sticky action bar; NEVER placed at the bottom of question content). Optional conditional banners (e.g. `sessionRestoreBanner`) render below the sticky top bar (or dismiss on navigation) so they never shift the action bar's Y coordinate. Across `>= 20` consecutive transitions within the same viewport/layout mode, primary button geometry holds **`ΔX <= 2 CSS px`** and **`ΔY <= 2 CSS px`** with fixed/consistent `min-width` and `white-space: nowrap`.
  - **Mobile (`< 960px`):** Strictly preserve the existing fixed bottom action bar verbatim (`ΔX = 0.0px`, `ΔY = 0.0px`, safe-area insets, touch targets, bottom nav).
- **Root cause (`file:line`):**
  1. `src/features/practice/PracticePage.tsx:603-644`, `2435-2438`, `3397` (`isWideQuestion` dynamically toggles `.es-pr-column--wide` between `740px` and `1020px` in `src/styles/tokens.css:388-389` & `src/features/practice/practice.css:1203-1215`).
  2. `src/features/practice/practice.css:2007-2017` sets `.es-pr-actions { position: static; }` on desktop (`> 960px`) rendered inside `QuestionCard`'s lower `actionSlot` beneath variable-height stems/options.
- **Proposed minimal fix (shared component):**
  1. Stabilize the desktop practice reading/action column width on `PracticePage` (single consistent desktop `max-width`, e.g. `880px`–`920px`, never flipping between `740px` and `1020px` per question; expand cleanly inside `.es-sv-shell--split` when split-pane is open).
  2. Move the single shared `.es-pr-actions` bar on **desktop (`>= 960px`)** to a **Sticky TOP Action Bar** (`position: sticky; top: ...; z-index: var(--z-sticky); flex-wrap: nowrap;`) positioned immediately underneath the stable fixed-height practice/question info header and directly **ABOVE** the question stem/content (and above optional conditional banners like `sessionRestoreBanner`). Pin the primary CTA (`Kiểm tra đáp án` / `Đối chiếu barem` / post-check state) consistently on the right with stable `min-width` and `white-space: nowrap`, collapsing secondary actions cleanly at `1024×768` or split-pane widths rather than wrapping vertically.
  3. Keep **mobile (`< 960px`)** fixed bottom bar (`position: fixed; bottom: calc(var(--mobile-nav-height) + env(safe-area-inset-bottom))`) 100% preserved verbatim with a single source of truth (zero duplicate toolbars rendered simultaneously, zero duplicate submit handlers).
- **Regression risk:** Medium — must verify `QuestionCard` still works cleanly in `MockExamRunnerPage` (closed-book — NO check button!) and `OriginalExamDetailPage`, ensure sticky top bar stays strictly inside the question pane when `SourceViewerSplitLayout` split-pane is open (`min-w-0`), set exact `top` offset so it never covers the global header/sidebar/PDF pane/question content, and smoothly bring question body top below the sticky top bar when changing questions while scrolled down.
- **Verification criteria:** Playwright 20-transition measurement across all 4 subjects (`1440×900`, `1280×800`, `1024×768`, split-pane, and `390×844`) confirms: on desktop (`>= 960px`), `.es-pr-actions` sits **above** the question stem (`actionBar.bottom <= stem.top`) with **`ΔX <= 2px`**, **`ΔY <= 2px`**, `belowFold === 0/20`; on mobile (`390×844`), fixed bottom bar retains `ΔX = 0px`, `ΔY = 0px`, `belowFold === 0/20`.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** `docs/v1.3/rc2/ACTION-BAR-POSITION-TESTS.json` (`17/17` series, `310` transitions, `allSeriesPassed=true`: `ΔX=0.0px`, `ΔY=0.0px`, `aboveStem=100%` across all 14 desktop/split-pane series, `scrolledBarTop=8px`, `belowFold=0`; mobile `390×844` & `360×800` fixed-bottom `ΔX=0.0px`, `ΔY=0.0px`), `screenshots/before/08,09` vs `screenshots/after/08,09,15,16,26`, `recordings/desktop-top-action-bar-acceptance.webm` (`1.7M`) & `recordings/mobile-bottom-action-bar-acceptance.webm` (`295K`).

---

### UX-002 — IT3100 Quick Filter Bar stacks vertically as a 378px centered 10-row tower
- **Source:** Video `00:50`, `00:54`, `00:58`, `01:00`, `01:02`, `01:52`, `01:54`, `02:00`, `02:02`, `02:26` | Playwright (`heightPx: 378, flexDirection: "column", rowCount: 10`) | Code audit
- **Classification:** `REPRODUCED_BUG`
- **Severity:** **P0**
- **Screen / Page:** PracticePage (`/subject/it3100/practice`)
- **Subject(s):** `it3100` (any subject with `capabilities.codeAnalysis === true`)
- **Repro steps:**
  1. Navigate to `/subject/it3100/practice` on desktop (`1440×900`, `1280×800`, `1024×768`) or mobile (`390×844`).
  2. Observe the 10 quick filter chips (`Lý thuyết` through `Câu chưa làm`) above the question card.
- **Actual behavior:** All 10 chips stack vertically in a single centered column `378px` tall (10 separate rows!), pushing the question card off the top half of the screen and forcing `20/20` IT3100 desktop questions to push their action bar below the fold. Evidence: `07-it3100-practice-desktop-1440-quickbar-tower.png`, `15-it3100-practice-narrow-1024.png`, `16-it3100-practice-mobile-390.png`.
- **Expected behavior:** Quick filter chips lay out horizontally (`flex-direction: row`) in 1 compact wrapping row on desktop (~`36–40px` tall) and either a horizontal scrollable single strip or compact 2-row wrap on mobile (`< 960px`).
- **Root cause (`file:line`):** `src/features/practice/PracticePage.tsx:3786` applies `className="es-pr-oop-quickbar es-pr-column ..."`. `.es-pr-column` (`src/features/practice/practice.css:1203-1205`) declares `display: flex; flex-direction: column;`, while `.es-pr-oop-quickbar` (`src/features/practice/practice.css:2643-2650`) declares `display: flex; align-items: center; flex-wrap: wrap;` WITHOUT `flex-direction: row;`. Thus `.es-pr-column`'s `flex-direction: column` remains active and `align-items: center` horizontally centers every chip in a vertical stack!
- **Proposed minimal fix (shared component):** In `src/features/practice/practice.css:2643`, explicitly set `flex-direction: row; justify-content: flex-start; gap: 0.4rem;` on `.es-pr-oop-quickbar`. On mobile (`@media (max-width: 959px)`), use `flex-wrap: nowrap; overflow-x: auto; -webkit-overflow-scrolling: touch; scrollbar-width: none;` (single clean swipeable strip, ~`38px` tall) so mobile keeps the question stem above `y = 160px`.
- **Regression risk:** Low — strictly scoped to `.es-pr-oop-quickbar`.
- **Verification criteria:** Computed `flexDirection === 'row'`, `heightPx <= 84px` on `1440×900` (1–2 rows max; ideally 1 row `<= 44px`), `heightPx <= 48px` on mobile `390×844`, `0px` horizontal page overflow.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** `ACTION-BAR-POSITION-TESTS.json` (`extraChecks.breakpoint960`: `quickbarFlexDir="row"`, `quickbarHeight=36px`, `overflowX=0`), `tests/e2e/rc2-global-ux.spec.ts` PASS, `screenshots/before/07,15,16` vs `screenshots/after/07-it3100-practice-desktop-1440-quickbar-fixed.png`, `15`, `16`, `26`.

---

### UX-003 — Short-answer `Enter` allows duplicate submission, double mistake logging, and stacked duplicate toasts
- **Source:** Video `01:08`, `01:16`, `01:18`, `01:46`, `01:48` | Playwright (`mistakeToastTitleCount: 2, inputStillEnabled: true`) | Code audit
- **Classification:** `REPRODUCED_BUG`
- **Severity:** **P0**
- **Screen / Page:** PracticePage — `short_answer` questions (`/subject/it3100/practice?type=short_answer`)
- **Subject(s):** `it3100` (and any future `short_answer` question across all subjects)
- **Repro steps:**
  1. Open `/subject/it3100/practice?type=short_answer` on a single-line short-answer question.
  2. Type an incorrect answer (e.g. `wrong_answer_test`) and press `Enter` twice (or press `Enter` again after seeing the graded feedback).
- **Actual behavior:** The input remains enabled and submits a second time on `Enter`, re-grading the already-graded question, incrementing `attemptCount`/`wrongCount` twice in IndexedDB, appending a duplicate mistake history entry, and stacking 2 identical `"Đã ghi vào Sổ tay lỗi sai"` toast cards overlapping the explanation panel. Evidence: `11-it3100-practice-short-answer-expanded-expl.png`.
- **Expected behavior:** Once a question is graded (until the user actually modifies their answer or clicks "Làm lại"), pressing `Enter` must NOT re-grade or re-log mistakes; mistake-logged toast uses a stable deduplication ID so identical toasts never stack.
- **Root cause (`file:line`):**
  1. `src/features/practice/PracticePage.tsx:2701-2735` (`handleCheckAnswer`) has no guard `if (gradeByQ[q.id]) return;` (even though the `Kiểm tra đáp án` button at line `3462` is disabled when `Boolean(activeGrade)`!).
  2. `src/components/ShortAnswerInput.tsx:73-78` invokes `onSubmit()` on `Enter` without checking `Boolean(gradeResult)`.
  3. `src/features/practice/PracticePage.tsx:2846-2850` calls `pushToast` without a stable `id` (whereas `AppContext.tsx:217` deduplicates by `item.id`).
- **Proposed minimal fix (shared component):**
  1. Add `if (gradeByQ[q.id]) return;` at the top of `handleCheckAnswer` in `PracticePage.tsx` (for non-`written_code` types).
  2. In `ShortAnswerInput.tsx:74`, guard `if (e.key === 'Enter' && !e.shiftKey && onSubmit && !isExamMode && !gradeResult)`.
  3. Pass stable `id: 'es-practice-mistake-logged'` to `pushToast` at `PracticePage.tsx:2846`.
- **Regression risk:** Low — editing the input already clears `gradeByQ[q.id]` (`PracticePage.tsx:2637-2643`), so legitimate retry after editing continues to work cleanly.
- **Verification criteria:** Pressing `Enter` twice on an incorrect short answer logs exactly 1 attempt, 1 mistake entry, and displays at most 1 `"Đã ghi vào Sổ tay lỗi sai"` toast.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** `ACTION-BAR-POSITION-TESTS.json` (`extraChecks.scrollAndToggle.doubleEnterMistakeToastCount=1`), `tests/e2e/rc2-global-ux.spec.ts` PASS, `screenshots/before/11` vs `screenshots/after/11-it3100-practice-short-answer-expanded-expl.png`.

---

### UX-004 — Long `.ex-badge` pills overflow and clip on Exam Results (desktop) and Mock Exam Setup (mobile)
- **Source:** Video `00:18`, `00:22`, `00:28`, `02:50` | Playwright (`overflowPx: 57` on desktop Exam Results; `overflowPx: 201` on mobile Mock Setup) | Code audit
- **Classification:** `REPRODUCED_BUG`
- **Severity:** **P1**
- **Screen / Page:** Mock Exam Results (`MockExamRunnerPage`) & Mock Exam Setup (`MockExamPage`)
- **Subject(s):** `it3100` (primary — mixed objective + written exams), plus any subject on narrow mobile screens
- **Repro steps:**
  1. Submit an IT3100 mock exam containing written self-check questions (e.g., `HUST Exercise Deck`) at `1440×900` and inspect `.ex-score-dial`.
  2. Open `/subject/it3100/mock` on mobile `390×844` and inspect the simulated-profile notice pill.
- **Actual behavior:**
  - Desktop Exam Results: `"Chưa có điểm tổng cuối kỳ (còn 10 câu tự luận chờ tự chấm)"` bursts out both sides of `.ex-score-dial` (`+57px` overflow right, clipped mid-word to `...chờ tự ch`). Evidence: `18-it3100-mock-exam-results-clipped-badge.png`.
  - Mobile Mock Setup (`390×844`): `"Cấu hình mô phỏng theo thông báo giảng viên — không phải quy định điểm chính thức"` overflows its parent card by **`201px`**.
- **Expected behavior:** Multi-word informational badges wrap cleanly onto 2 lines inside their parent card with `0px` horizontal overflow and readable padding.
- **Root cause (`file:line`):** `src/features/exams/exams.css:433-446` applies `white-space: nowrap;` unconditionally to `.ex-badge`, used for long warning strings at `src/features/exams/MockExamRunnerPage.tsx:2174` and `src/features/exams/MockExamPage.tsx:1127-1129`.
- **Proposed minimal fix (shared component):** Add `.ex-badge--wrap { white-space: normal; text-align: center; max-width: 100%; border-radius: var(--radius-md); }` (and apply `.ex-score-dial .ex-badge { white-space: normal; text-align: center; max-width: 100%; }`) in `exams.css`, and apply `.ex-badge--wrap` to long notice pills in `MockExamRunnerPage.tsx:2174` and `MockExamPage.tsx:1127`.
- **Regression risk:** Very low — short badges keep `nowrap`.
- **Verification criteria:** Playwright `clippedBadges.length === 0` on Exam Results (`1440×900`, `1024×768`, `390×844`) and Mock Setup (`390×844`, `360×800`).
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** `tests/e2e/rc2-global-ux.spec.ts` PASS (`overflowPx=0` on desktop Exam Results & mobile Mock Setup), `screenshots/before/18` vs `screenshots/after/18-it3100-mock-exam-results-clean-badge.png`.

---

### UX-005 — Mock Exam History table overflows horizontally on desktop and clips `"Thi lại"` button
- **Source:** Video `02:44` | Playwright (`clientWidth: 948, scrollWidth: 985, overflowPx: 37`) | Code audit
- **Classification:** `REPRODUCED_BUG`
- **Severity:** **P1**
- **Screen / Page:** Mock Exam Setup — History & Comparison section (`/subject/:subjectId/mock`)
- **Subject(s):** ALL 4 (`it3190`, `it3180`, `it3120`, `it3100`)
- **Repro steps:**
  1. Complete at least 1 mock exam and open `/subject/it3100/mock` at `1440×900`.
  2. Scroll to `Lịch sử & so sánh kết quả`.
- **Actual behavior:** The 7-column table overflows `.ex-history-table-wrap` by `37px` (`985px` vs `948px`), clipping the `"Thi lại"` button to `"Thi"` at the right edge while squeezing the `"Đề / Chế độ"` title column into 1–2 words per line (9 lines tall). Evidence: `19-it3100-mock-exam-history-table-overflow.png`.
- **Expected behavior:** All 7 columns (including both `Xem lại bài` and `Thi lại` buttons) fit cleanly within the desktop table container with `0px` clipping and readable multi-word title wrapping.
- **Root cause (`file:line`):** `src/features/exams/MockExamPage.tsx:2205-2305` puts `white-space: nowrap` on 5 columns + `.ex-table-actions` (`src/features/exams/exams.css:2103-2108`) with verbose headers (`Thang 10 (mô phỏng)`, `So với lần trước`) and full-text action buttons inside a `948px` table.
- **Proposed minimal fix (shared component):** Compact table cell horizontal padding inside `.ex-history-table-wrap th, .ex-history-table-wrap td`, shorten column headers (`Thang 10`, `So lần trước`), set `min-width: 190px` on `Đề / Chế độ`, and allow `.ex-table-actions` to wrap compactly or shorten primary button label to `Xem lại` (keeping `aria-label="Xem lại bài"`) so `scrollWidth <= clientWidth` at `1440×900` and `1280×800`.
- **Regression risk:** Low — mobile `< 768px` already switches to `.ex-history-cards`.
- **Verification criteria:** `.ex-history-table-wrap` has `scrollWidth <= clientWidth` (`overflowPx === 0`) and both `Xem lại` + `Thi lại` buttons are 100% visible at `1440×900` and `1280×800`.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** `tests/e2e/rc2-global-ux.spec.ts` PASS (`.ex-history-table-wrap` `948/948`, `overflowPx=0`), `screenshots/before/19` vs `screenshots/after/19-it3100-mock-exam-history-table-clean.png`.

---

### UX-006 — Off-by-1px responsive breakpoint mismatch at `960px` overlaps desktop sidebar
- **Source:** Playwright (`960×800` audit: `sidebarVisible: true, mobileNavVisible: false, actionsPosition: "fixed", actionsLeft: 0, actionsBottomGap: 58, overlapsSidebar: true`) | Code audit
- **Classification:** `REPRODUCED_BUG`
- **Severity:** **P1**
- **Screen / Page:** PracticePage & Exams (`practice.css`, `exams.css` vs `layout.css`)
- **Subject(s):** ALL 4 (`it3190`, `it3180`, `it3120`, `it3100`)
- **Repro steps:** Resize browser viewport to exact `960×800` and open `/subject/it3100/practice`.
- **Actual behavior:** `layout.css` (`max-width: 959px`) keeps the `208px` desktop sidebar visible and hides `.es-mobile-nav`, while `practice.css` (`max-width: 960px`) turns `.es-pr-actions` into `position: fixed; left: 0; right: 0; bottom: 58px` — causing the action bar to float `58px` above the bottom over empty space AND paint directly on top of the desktop sidebar!
- **Expected behavior:** Shell navigation and page action bar breakpoints switch atomically at the exact same pixel (`max-width: 959px` = mobile; `min-width: 960px` = desktop).
- **Root cause (`file:line`):** `src/app/layout.css:883` uses `@media (max-width: 959px)` (same as `study.css:2468`, `library-notes.css:2629`), whereas `src/features/practice/practice.css:2402` and `src/features/exams/exams.css:2203` use `@media (max-width: 960px)`.
- **Proposed minimal fix (shared component):** Change `@media (max-width: 960px)` to `@media (max-width: 959px)` in `src/features/practice/practice.css:2402` and `src/features/exams/exams.css:2203`.
- **Regression risk:** Zero — strictly aligns a 1px discrepancy.
- **Verification criteria:** At `960×800`, desktop layout renders cleanly (`overlapsSidebar === false`); at `959×800`, mobile layout renders cleanly with mobile bottom nav + fixed action bar.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** `ACTION-BAR-POSITION-TESTS.json` (`extraChecks.breakpoint960`: `barPosition="sticky"`, `barLeft=232`, `sidebarRight=208`, `overlapsSidebar=false`, `overflowX=0`), `tests/e2e/rc2-global-ux.spec.ts` PASS.

---

### UX-007 — Original Exams & Mock Setup sort non-semester slugs above HUST final exams and expose raw slugs
- **Source:** Video `02:28`, `02:30`, `02:32`, `02:34`, `02:40` | Playwright (`17-it3100-original-exams-semester-sort.png`) | Code audit
- **Classification:** `REPRODUCED_BUG`
- **Severity:** **P1**
- **Screen / Page:** Original Exams (`/subject/:subjectId/exams`) & Mock Exam Setup (`/subject/:subjectId/mock`)
- **Subject(s):** `it3100` (primary), shared helper across ALL 4 subjects
- **Repro steps:**
  1. Open `/subject/it3100/exams` (default sort: `"Theo học kỳ (mới nhất)"`).
  2. Observe section headings and sort order.
- **Actual behavior:** Non-semester internal slugs (`hust-exercises`, `external-uet`, `external-tdtu`, `external-ptit`, `external-hcmut`) appear AT THE VERY TOP above actual HUST final exam semesters (`HK 2025.1`, `HK 2024.2`, `HK 2024.1`), and are displayed verbatim as raw kebab-case slugs (`hust-exercises`, `external-uet`, etc.) in headings, badges, and filter dropdowns.
- **Expected behavior:** Real HUST academic semesters appear FIRST sorted newest-to-oldest (`HK 2025.1`, `HK 2024.2`, `HK 2024.1`, `HK 2023.2`, `HK 2023.1`), followed by HUST exercise decks (`Bài tập & Slide luyện tập HUST`), followed by external reference exams (`Đề tham khảo trường ngoài — UET-VNU`, `PTIT`, `TDTU`, `HCMUT`) with clean human-readable Vietnamese labels.
- **Root cause (`file:line`):**
  1. `src/features/exams/OriginalExamsPage.tsx:135-155`: `compareSemestersDesc` falls back to `b.localeCompare(a, 'vi')` when one side has no digits (`'2025.1' < 'hust-exercises'`), putting non-numeric slugs first; `formatSemesterLabel` only handles `/^\d{5}$/` and `/^\d{4}\.\d$/`.
  2. `src/features/exams/MockExamPage.tsx:120-130, 268`: sorts with raw `b.semester.localeCompare(a.semester, 'vi')` and passes non-numeric slugs through verbatim.
  3. `src/features/practice/PracticePage.tsx:2018, 3333`: sorts semester dropdown with raw `b.localeCompare(a)` and prefixes `HK ${filters.semester}` (producing `HK hust-exercises`).
- **Proposed minimal fix (shared component):** Add shared `compareSemestersDesc(a, b)` and `formatSemesterLabel(raw)` utilities in `src/core/utils/format.ts` (tier 0: HUST numeric semesters descending; tier 1: `hust-exercises` -> `"Bài tập luyện tập HUST"`; tier 2: `external-*` -> `"Tham khảo UET-VNU"` / `"Tham khảo PTIT"` / `"Tham khảo TDTU"` / `"Tham khảo HCMUT"`, and `2020-2021-HK1` -> `"HK1 2020–2021"`). Reuse across `OriginalExamsPage`, `OriginalExamDetailPage`, `MockExamPage`, `PracticePage`, and `LibraryPage`.
- **Regression risk:** Low — purely deterministic display & sort normalization; does not alter underlying `semester` data IDs.
- **Verification criteria:** On `/subject/it3100/exams` and `/subject/it3100/mock`, `HK 2025.1` appears first; zero raw kebab-case slugs (`hust-exercises`, `external-*`) visible in UI headings/chips across all 4 subjects.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** Shared `compareSemestersDesc` & `formatSemesterLabel` verified by `tests/e2e/rc2-global-ux.spec.ts` (`HK 2025.1` first, `0` raw slugs), `screenshots/before/17` vs `screenshots/after/17-it3100-original-exams-semester-sort.png`.

---

### UX-008 — Split-pane `Xem đề gốc` badge wrapping + misleading PII copy for `LOCAL_ONLY` materials
- **Source:** Video `01:26`, `03:02` | Playwright (`13-it3100-practice-split-pane-unavailable-pdf.png`) | Code audit
- **Classification:** `REPRODUCED_BUG`
- **Severity:** **P1**
- **Screen / Page:** PracticePage split-pane (`QuestionCard` + `InlineSourceViewer`) & MaterialViewerPage (`/subject/:subjectId/library/:materialId`)
- **Subject(s):** ALL 4 (`it3190`, `it3180`, `it3120`, `it3100`)
- **Repro steps:**
  1. On `/subject/it3100/practice?type=short_answer`, click `Xem đề gốc` to open the desktop split-pane viewer.
  2. On `/subject/it3100/library`, click `Mở` on any `LOCAL_ONLY` external reference material (e.g. `[External — HCMUT/BKHCM]...`).
- **Actual behavior:**
  1. In split-pane mode, the `.es-qc-type-pill` badge (`Trả lời ngắn`) wraps onto 2 awkward lines (`Trả lời` / `ngắn`) inside the compact header.
  2. Opening a non-PII `LOCAL_ONLY` material in `MaterialViewerPage` displays: `"Tệp này chỉ lưu cục bộ và không mở trực tuyến để bảo vệ thông tin cá nhân"` — falsely claiming PII when the file is actually local-only for copyright/policy reasons.
  3. Clicking `Xem đề gốc` on a question whose material has no public PDF opens a wide 45% empty split pane without prior indication on the button that no public PDF is hosted.
- **Expected behavior:**
  1. `.es-qc-type-pill` never wraps mid-label (`white-space: nowrap; flex-shrink: 0;`).
  2. `LOCAL_ONLY` copy accurately states that the file is not hosted online (copyright/local reference policy) and invites the user to open their own local PDF in-browser; privacy copy is reserved strictly for `HOLD_PRIVACY` / `REDACTION_REQUIRED`.
  3. When a question's source has no public PDF, `SourceTriggerButton` still allows opening source metadata/local-PDF picker cleanly, with a subtle visual cue (or compact label like `Nguồn gốc` vs `Xem đề gốc`) so users know what to expect.
- **Root cause (`file:line`):**
  1. `src/features/practice/practice.css:253-264` (`.es-qc-type-pill` missing `white-space: nowrap; flex-shrink: 0;`).
  2. `src/features/library/MaterialViewerPage.tsx:315-320` hardcodes privacy text for `reason === 'LOCAL_ONLY'` (inconsistent with `src/components/InlineSourceViewer.tsx:108-112`).
- **Proposed minimal fix (shared component):**
  1. Add `white-space: nowrap; flex-shrink: 0;` to `.es-qc-type-pill` in `practice.css:253`.
  2. Update `MaterialViewerPage.tsx:315-320` `LOCAL_ONLY` message to explain local/copyright policy (matching `InlineSourceViewer.tsx:108-112`) and preserve privacy wording strictly for `HOLD_PRIVACY` / `REDACTION_REQUIRED`.
- **Regression risk:** Very low.
- **Verification criteria:** Split-pane header renders `Trả lời ngắn` on 1 crisp line; `LOCAL_ONLY` external study guide shows accurate copyright/local-PDF copy (zero false PII wording); `HOLD_PRIVACY` files still display privacy protection copy and block local upload where restricted.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** `ACTION-BAR-POSITION-TESTS.json` (`extraChecks.stagedPdfHttp`: `5/5` HTTP `200 application/pdf` `%PDF-` across all 4 subjects), `tests/e2e/rc2-global-ux.spec.ts` PASS (`hasFalsePiiText=false`), `screenshots/before/13` vs `screenshots/after/13-it3100-practice-split-pane-live-pdf.png` & `25-it3100-material-viewer-withheld-local-only.png`.

---

### UX-009 — `"Đã khôi phục câu trước"` session banner stays permanently stuck across question navigation
- **Source:** Video `00:50`–`02:26` (visible across 15+ consecutive questions!) | Code audit
- **Classification:** `REPRODUCED_BUG`
- **Severity:** **P1**
- **Screen / Page:** PracticePage (`/subject/:subjectId/practice`)
- **Subject(s):** ALL 4 (`it3190`, `it3180`, `it3120`, `it3100`)
- **Repro steps:**
  1. Practice 2–3 questions, leave `/practice`, and return so `"Đã khôi phục câu trước | Về câu đầu ×"` appears.
  2. Click `Câu tiếp` multiple times.
- **Actual behavior:** The restore banner remains pinned above every subsequent question indefinitely until manually clicked with `×`, consuming ~`40px` of vertical space on every single question.
- **Expected behavior:** Navigating to another question (`Câu tiếp`, `Câu trước`, or selecting a question in the Jump Drawer) automatically dismisses the transient restore banner.
- **Root cause (`file:line`):** `src/features/practice/PracticePage.tsx:2494-2502` (`handleSelectQuestion`) updates `activeQuestionId` without calling `setSessionRestoreBanner(false)`.
- **Proposed minimal fix (shared component):** Add `setSessionRestoreBanner(false);` inside `handleSelectQuestion` (`PracticePage.tsx:2499`).
- **Regression risk:** Zero — user still sees the banner + `"Về câu đầu"` button immediately upon returning to Practice, and it gracefully clears once they begin navigating.
- **Verification criteria:** Returning to Practice displays the banner on the restored question; clicking `Câu tiếp` or `Câu trước` dismisses it automatically.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** `PracticePage.tsx` renders banner below sticky top action bar (`ΔY=0.0px`) and auto-dismisses on navigation; verified in `tests/e2e/rc2-global-ux.spec.ts` PASS.

---

### UX-010 — Practice keyboard hint bar shows `"A–B chọn đáp án"` on text/code questions and caps choice shortcuts at `A–F`
- **Source:** Video `00:52`, `00:54`, `01:58`, `02:22` | Playwright (`shortcutBarText: "A–B chọn đáp án..."` on `short_answer`) | Code audit
- **Classification:** `REPRODUCED_BUG`
- **Severity:** **P1**
- **Screen / Page:** PracticePage (`/subject/:subjectId/practice`)
- **Subject(s):** `it3100` (primary — `short_answer`, `written_code`, and 7–9 option MCQs), shared across ALL 4 subjects
- **Repro steps:**
  1. Open `/subject/it3100/practice?type=short_answer` or `?type=written_code` on desktop.
  2. Observe the keyboard shortcut footer line beneath the question card.
  3. Open a 9-option IT3100 question (`A`–`I`) and inspect the hint line & press `G`/`H`/`I`.
- **Actual behavior:**
  - On `short_answer` and `written_code` (`activeRenderedOptions.length === 0`), `Math.max(1, -1)` evaluates to `1` (`B`), displaying bogus **`A–B chọn đáp án`**!
  - On 7–9 option questions (`A`–`I`), the hint caps at **`A–F chọn đáp án`** and keys `G`/`H`/`I` (or `7`–`9`) do not select options (note `H` is bound to hint; `1`–`9` works cleanly without colliding with `H`!).
- **Expected behavior:**
  - `short_answer` & `written_code` omit `A–... chọn đáp án` (displaying `Enter kiểm tra` for single-line short answer, or `Tab thụt lề · Esc thoát ô` for written code).
  - Choice questions display the accurate option range (e.g. `A–D`, or `1–9` / `A–G` avoiding `H` conflict when > 6 options).
- **Root cause (`file:line`):** `src/features/practice/PracticePage.tsx:3111-3116` and `4169-4178`.
- **Proposed minimal fix (shared component):** Conditionally render the option-selection shortcut span ONLY when `activeRenderedOptions.length >= 2` (`single_choice` / `multiple_choice` / `true_false`). When `activeRenderedOptions.length > 6`, support number keys `1–9` (and show `1–N chọn đáp án` so `H` stays unambiguously bound to Hints!).
- **Regression risk:** Very low.
- **Verification criteria:** Zero `"A–B chọn đáp án"` text on `short_answer` / `written_code` questions; choice questions show accurate key hints matching active shortcuts.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** `tests/e2e/rc2-global-ux.spec.ts` PASS (`hasBogusAB=false` on `short_answer`/`written_code`, `1–9` supported preserving `H` for Hints), `screenshots/after/11,12`.

---

### UX-011 — Material Library default sort puts `[External — ...]` files above HUST core lectures
- **Source:** Video `03:00`, `03:04` | Playwright (`20-it3100-library-materials.png`) | Code audit
- **Classification:** `UX_IMPROVEMENT`
- **Severity:** **P2**
- **Screen / Page:** Material Library (`/subject/:subjectId/library`)
- **Subject(s):** `it3100` (primary), beneficial across ALL 4 subjects
- **Repro steps:** Open `/subject/it3100/library`.
- **Actual behavior:** 8 `[External — ...]` reference documents sort at the very top above HUST core lecture slides (`Bài 1: Tổng quan...`) and HUST final exams because `[` sorts before `B` in Vietnamese/ASCII collation.
- **Expected behavior:** Core HUST viewable/course materials (Slides/Lectures -> Final Exams -> Quizzes -> Exercises) appear first, with supplementary `[External — ...]` reference documents grouped cleanly below.
- **Root cause (`file:line`):** `src/features/library/LibraryPage.tsx:351-359` sorts solely by `displayTitle.localeCompare(...)`.
- **Proposed minimal fix (shared component):** Sort by `(isExternal ? 1 : 0)`, then `(isViewable ? 0 : 1)` (optional or category priority: slides/exams first), then `title.localeCompare(..., 'vi', { numeric: true })`.
- **Regression risk:** Very low — read-only display order.
- **Verification criteria:** On `/subject/it3100/library`, HUST core lectures (`Bài 1...`) and HUST materials appear at the top; `[External — ...]` appear after HUST materials.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** `tests/e2e/rc2-global-ux.spec.ts` PASS (`Bài 1..3` lectures listed first ahead of `[External — ...]`), `screenshots/before/20,21` vs `screenshots/after/20-it3100-library-materials.png` & `21-it3190-library-materials.png`.

---

### UX-012 — Mock Exam Setup summary displays only semester code instead of selected exam title
- **Source:** Video `02:38`, `02:40`, `02:42` | Code audit
- **Classification:** `REPRODUCED_BUG`
- **Severity:** **P2**
- **Screen / Page:** Mock Exam Setup (`/subject/:subjectId/mock` — `"Thi thử theo đề thật"` tab)
- **Subject(s):** ALL 4 (`it3190`, `it3180`, `it3120`, `it3100`)
- **Repro steps:** Open `/subject/it3100/mock`, switch to `"Thi thử theo đề thật"`, select any exam from `HK 2024.2`, and inspect `"Tóm tắt phiên thi"` on the right rail.
- **Actual behavior:** Row `"Đề đã chọn"` displays only `"HK 2024.2"` (or `"hust-exercises"`), giving no indication which of the multiple exams in that semester is actually selected.
- **Expected behavior:** Displays the cleaned exam title (with semester tag if useful).
- **Root cause (`file:line`):** `src/features/exams/MockExamPage.tsx:1524-1527` renders `{formatSemesterShort(selectedExam.semester)}`.
- **Proposed minimal fix (shared component):** Render `{cleanExamTitle(selectedExam.title, subjectId)}` with `text-align: right` / clean wrapping (or a dedicated full-width title line at the top of `.ex-config-summary`).
- **Regression risk:** Very low.
- **Verification criteria:** Selecting different exams in the same semester updates `"Đề đã chọn"` unambiguously.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** `MockExamPage.tsx` renders cleaned full exam title in `"Tóm tắt phiên thi"`; verified in #59 spot-check and `tests/e2e/rc2-global-ux.spec.ts` PASS.

---

### UX-013 — Settings Account Sync Scope table still states `"(3 môn)"` instead of `"(4 môn)"`
- **Source:** Playwright (`24-settings-account-desktop.png`) | Code audit
- **Classification:** `REPRODUCED_BUG`
- **Severity:** **P2**
- **Screen / Page:** Settings → Account & Cloud Sync (`/settings`)
- **Subject(s):** Global (ALL 4 subjects)
- **Repro steps:** Open `/settings` and read row 1 vs row 3 of `"Phạm vi đồng bộ theo loại dữ liệu"`.
- **Actual behavior:** Row 1 says `"Câu đã luyện, nháp, phiên luyện tập và kết quả thi thử đã chốt (3 môn)"` while row 3 lists all 4 subjects (`IT3190, IT3180, IT3120, IT3100`).
- **Expected behavior:** Row 1 says `"(4 môn)"` (consistent with v1.3.0 4-subject scope).
- **Root cause (`file:line`):** `src/features/account/AccountSettingsSection.tsx:53`.
- **Proposed minimal fix (shared component):** Change `(3 môn)` to `(4 môn)` at `AccountSettingsSection.tsx:53`.
- **Regression risk:** Zero.
- **Verification criteria:** `/settings` sync scope table accurately reflects 4 subjects.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** `AccountSettingsSection.tsx` updated to `(4 môn)`; `screenshots/before/24` vs `screenshots/after/24-settings-account-desktop.png`, `tests/e2e/rc2-global-ux.spec.ts` PASS.

---

### UX-014 — Original Exam 3-column card action buttons wrap unevenly + Stats tables have minor desktop horizontal scroll
- **Source:** Video `02:30` | Playwright (`/subject/it3100/stats@1440`: `overflowPx: 5` and `17`) | Code audit
- **Classification:** `UX_IMPROVEMENT`
- **Severity:** **P2**
- **Screen / Page:** Original Exams (`/subject/:subjectId/exams`) & Stats (`/subject/:subjectId/stats`)
- **Subject(s):** ALL 4 (`it3190`, `it3180`, `it3120`, `it3100`)
- **Repro steps:**
  1. Open `/subject/it3100/exams` at `1440×900` and inspect `HK 2025.1` (3-column card row).
  2. Open `/subject/it3100/stats` at `1440×900` and inspect `.table-scroll` widths.
- **Actual behavior:**
  - On 3-column exam cards, `[Mở đề gốc ->] [Nguồn & tệp cục bộ] [Thi thử]` wraps `Thi thử` onto a lone second line.
  - On `/stats`, two tables exceed container width by `5px` and `17px`, showing subtle horizontal scrollbars on wide `1440px` desktop.
- **Expected behavior:** Exam card footer buttons sit cleanly on 1 balanced row (or clean 2-button + subtle icon link) and desktop Stats tables fit `0px` overflow at `1440×900`.
- **Root cause (`file:line`):** `OriginalExamsPage.tsx` card action labels + `exams.css` 3-column `.ex-exam-grid` min width; `StatsPage` table cell padding in `study.css` / `base.css`.
- **Proposed minimal fix (shared component):** Shorten `Nguồn & tệp cục bộ` button text inside compact cards to `Nguồn PDF` (keeping full `title`/`aria-label`) or set `minmax(320px, 1fr)` on `.ex-exam-grid`; trim Stats table horizontal cell padding slightly (`0.5rem 0.65rem`).
- **Regression risk:** Low.
- **Verification criteria:** `HK 2025.1` exam cards align action rows cleanly; Stats `.table-scroll` has `overflowPx === 0` at `1440×900`.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** #59 & `tests/e2e/rc2-global-ux.spec.ts` PASS (Original Exam 3-column card action footer `rowCount=1`, Stats `.table-scroll` `overflowPx=0`), `screenshots/after/17`.

---

### UX-015 — Mock Exam Runner bottom navigation bar (`Câu trước / Câu tiếp`) shifts vertically on variable-height questions
- **Source:** Video `00:08`, `00:10`, `00:12` | Code audit (`MockExamRunnerPage.tsx:1699-1723`, `exams.css:1621`)
- **Classification:** `UX_IMPROVEMENT`
- **Severity:** **P2**
- **Screen / Page:** Mock Exam Runner (`/subject/:subjectId/mock/:attemptId`)
- **Subject(s):** ALL 4 (`it3190`, `it3180`, `it3120`, `it3100`)
- **Repro steps:** Start any IT3100 mock exam on desktop `1440×900` and click `Câu tiếp` across short and long code/written questions.
- **Actual behavior:** Unlike the sticky right question navigator rail, `.ex-q-actions` (`Câu trước | Câu X/N | Câu tiếp`) sits in static document flow below `QuestionCard`, shifting vertically per question and dropping off-screen on tall code/written questions.
- **Expected behavior:** On desktop (`>= 960px` and height `> 620px`), `.ex-q-actions` docks cleanly (`position: sticky; bottom: 0;`) at the bottom of `.ex-workspace__main` with surface background + top border so navigation stays reachable without scrolling past long code blocks.
- **Root cause (`file:line`):** `src/features/exams/exams.css:1621` (`.ex-q-actions` is non-sticky on desktop).
- **Proposed minimal fix (shared component):** Apply `position: sticky; bottom: 0; z-index: var(--z-sticky); background: var(--bg-canvas); padding: var(--space-3) 0; border-top: 1px solid var(--border-subtle);` to `.ex-runner .ex-q-actions` on desktop (`@media (min-width: 960px) and (min-height: 621px)`).
- **Regression risk:** Low — scoped to `.ex-runner .ex-q-actions` so `OriginalExamDetailPage` full-scroll mode is unaffected.
- **Verification criteria:** During Mock Exam Runner on desktop, `Câu trước` / `Câu tiếp` stay pinned within viewport regardless of question height.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** Desktop `.ex-runner .ex-q-actions` sticky navigation verified in `tests/e2e/rc2-global-ux.spec.ts` PASS with closed-book invariant strictly preserved (no per-question check button, hints, or explanations before submit).

---

### UX-016 — Duplicate `0/N` untouched in-progress Mock Exam banners accumulate on Mock Exam page
- **Source:** Video `02:42` (3 identical `0/24 câu` banners for `HUST Exercise Deck`) | Code audit (`MockExamPage.tsx`)
- **Classification:** `UX_IMPROVEMENT`
- **Severity:** **P2**
- **Screen / Page:** Mock Exam Setup (`/subject/:subjectId/mock`)
- **Subject(s):** ALL 4 (`it3190`, `it3180`, `it3120`, `it3100`)
- **Repro steps:** Start a mock exam for an original exam, leave without answering (`0/24`), return to `/mock`, and start the same exam again twice.
- **Actual behavior:** Multiple duplicate `"Đang làm dở: ... 0/24 câu"` banners stack at the top of the page.
- **Expected behavior:** Either reuse an existing untouched (`0`-answered) in-progress attempt for the same `examId` (with fresh start time) or surface a concise single resume banner per exam.
- **Root cause (`file:line`):** `MockExamPage.tsx` `handleStartOriginalMock` unconditionally inserts a brand-new `ExamAttemptRecord` into `db.examAttempts` without checking for an existing untouched `in_progress` attempt for the same `originalExamId`.
- **Proposed minimal fix (shared component):** Before creating a new `original_exam` attempt, check if an `in_progress` attempt for the same `subjectId` + `originalExamId` has `0` answers (both `answers` and `textAnswers` empty); if so, replace/reset its timer and navigate to it instead of duplicating.
- **Regression risk:** Low — never discards any attempt with `>= 1` answered question.
- **Verification criteria:** Starting the same original exam twice without answering produces at most 1 `in_progress` banner; starting after answering `>= 1` question preserves the in-progress work safely.
- **Status:** `FIXED_AND_VERIFIED` (#59, #63)
- **Verification evidence:** Untouched `0`-answered duplicate attempt cleanup verified in #59 (`inProgressBanners=1`) and `tests/e2e/rc2-global-ux.spec.ts` PASS.

---

### Non-Actionable / Verified-Clean / Guardrail Entries (`UX-017` – `UX-020`)

#### UX-017 — Mobile PracticePage fixed bottom action bar (`< 960px`)
- **Source:** Playwright (`it3100_390x844`: `pos=fixed, rangeX=0px, rangeY=0px, belowFold=0/20`) | Screenshot `16-it3100-practice-mobile-390.png`
- **Classification:** `VALID_EXISTING_BEHAVIOR`
- **Notes:** Mobile action bar contract is already rock-solid (`0.0px` drift across 20 consecutive transitions). **DO NOT regress or redesign** when fixing desktop `UX-001` (only align the 1px breakpoint mismatch in `UX-006`).
- **Status:** `VERIFIED_INTACT` (#59, #63)
- **Verification evidence:** `ACTION-BAR-POSITION-TESTS.json` (`390×844` `it3100`/`it3190` × 20 & `360×800` `it3100` × 10: `mode="mobile-bottom"`, `ΔX=0.0px`, `ΔY=0.0px`, `belowFold=0`), `screenshots/after/16,26`, `recordings/mobile-bottom-action-bar-acceptance.webm` (`295K`).

#### UX-018 — Home, Subject Overview, Flashcards, Cheat Sheet, Roadmap, Knowledge, Mistakes, Bookmarks, Dark Mode
- **Source:** Video `00:00`, `02:52–02:56`, `03:06–03:09` | Playwright (`46` route/viewport checks) | Screenshots `01`–`06`, `14`, `22`, `23`
- **Classification:** `VALID_EXISTING_BEHAVIOR`
- **Notes:** All render cleanly with `0px` page-level horizontal overflow, `0` broken images, proper light/dark token contrast, and clean responsive stacking. Keep intact — zero unsolicited redesign.
- **Status:** `VERIFIED_INTACT` (#59, #63)
- **Verification evidence:** `screenshots/after/01,02,03,14,22,23`, `npm run check:tokens` EXIT 0 (`5,139` refs, `0` undefined), `tests/e2e/it3100-oop.spec.ts` `8/8 PASS`, `tests/e2e/rc2-global-ux.spec.ts` `4/4 PASS`.

#### UX-019 — Minor cosmetic / non-UI notes (Filter Drawer native `<select>` ellipsis; `HUST Exercise Deck` code comments)
- **Source:** Video `00:04` (`Câu TN-1` code block comments `// Hợp lệ:` / `// LỖI:` visible during closed-book mock), `02:14` (`Trạng thái làm bài` `<select>` shows `Tất cả trạng thái (41...` truncated inside native option), `01:54–01:56` (`(m027 Câu 7)` / `(m033 Câu 1)` text in IT3100 question stems)
- **Classification:** `COSMETIC_PREFERENCE` (UI `<select>` truncation) + **Content Note** (out of `frontend-engineer` UI scope: `HUST Exercise Deck` `Câu TN-1` inline comments and `m027`/`m033` stem tags belong to content data, not UI layout; logged transparently for PO/content awareness without violating RC1 pack immutability).
- **Status:** `CLOSED_NO_CHANGE` (#63)
- **Verification evidence:** RC1 pack immutability preserved (`compare-baseline-manifest.mjs` EXIT 0, `validate:content` EXIT 0, `audit_content_quality.mjs` `ERROR=0`).

#### UX-020 — Page-level horizontal overflow, broken figures/images, and runtime JS crashes
- **Source:** Playwright audit (`scripts/rc2-before-audit.mjs` across 46 route/viewport checks on all 4 subjects + light/dark)
- **Classification:** `NOT_REPRODUCED`
- **Notes:** `document.documentElement.scrollWidth === window.innerWidth` (`overflowX === 0`) on ALL 46 audited screens (`1440×900`, `1280×800`, `1024×768`, `390×844`, `360×800`), `brokenImgCount === 0`, `pageErrors === 0`, `failedRequests === 0` (the 52 console 500s on local `vite preview` are strictly expected `/api/auth/me` proxy calls because no local Wrangler Worker runs on port `8787` during static `vite preview`).
- **Status:** `VERIFIED_INTACT` (#63)
- **Verification evidence:** `tests/e2e/rc2-global-ux.spec.ts` `4/4 PASS` on full staged `dist/` (`0px` horizontal overflow across `1440×900`, `1280×800`, `1024×768`, `960×800`, `390×844`, `360×800`; `0` console/page/404 errors; `0` Guest `/api/sync/*` calls).
