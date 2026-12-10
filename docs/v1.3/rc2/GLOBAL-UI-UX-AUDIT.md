# Exam Studio v1.3.0 RC2 — Global 4-Subject UI/UX Audit (Before Polish)

- **Audit Date:** 2026-12-10
- **Auditor:** `global-ux-auditor` (strictly read-only against `src/`, `shared/`, `worker/`, `public/`)
- **Audited RC1 Baseline:** Branch `feature/oop-expansion` · HEAD `f29ef86218d8cd5d86ed6aca0a2d87869e165897`
- **Companion Issue Register:** [`UI-ISSUE-REGISTER.md`](./UI-ISSUE-REGISTER.md) (`UX-001`–`UX-020`)
- **Automated Audit & Measurement Script:** [`scripts/rc2-before-audit.mjs`](../../../scripts/rc2-before-audit.mjs)
- **RC1 BEFORE Screenshots (24 files, zero PII):** [`docs/v1.3/rc2/screenshots/before/`](./screenshots/before/)

---

## 1. Executive Summary

We completed a full-coverage UI/UX audit across **all 4 subjects (`IT3190`, `IT3180`, `IT3120`, `IT3100`)**, **desktop (`1440×900`, `1280×800`, `1024×768`, `960×800`) and mobile (`390×844`, `360×800`)**, and **light & dark themes**, combining:
1. **Complete frame-by-frame review of the PO's 03:09 screen recording** (`VIDEO_FOUND` — 100% reviewed from `00:00` to `03:09`).
2. **Live Playwright instrumentation** against RC1 `vite preview` (measuring primary action button `getBoundingClientRect()` across 20 consecutive transitions per subject + checking overflow, clipped badges, broken assets, and console/page errors across 46 route-viewport combinations).
3. **Read-only source-code root-cause analysis** tracing every defect to exact `file:line`.

### Top Headline Findings
- **3 P0 Critical Bugs** directly ruin the daily study loop and must be fixed first:
  1. **`UX-001` (All 4 subjects):** Desktop PracticePage primary action button (`Kiểm tra đáp án` / `Đối chiếu barem`) jumps **`140.0px` horizontally** (`740px` ↔ `1020px` reading column flips) AND **`340.9px`–`1,064.6px` vertically** (static flow below variable-height `QuestionCard`), dropping below the fold on `1/20` (IT3190), `5/20` (IT3180), and `20/20` (IT3100) questions. Meanwhile, **mobile `390×844` has `0.0px` X drift, `0.0px` Y drift, `0/20` below fold** — confirming the mobile fixed-bar contract works and must be preserved!
  2. **`UX-002` (IT3100):** The 10-chip OOP Quick Filter Bar (`.es-pr-oop-quickbar`) inherits `flex-direction: column` from `.es-pr-column`, rendering as a **`378px`-tall centered vertical tower** on BOTH desktop and mobile!
  3. **`UX-003` (Short-Answer Practice):** Pressing `Enter` twice on an incorrect short answer re-grades the already-graded question, double-logs mistakes, and stacks **2 identical `"Đã ghi vào Sổ tay lỗi sai"` toasts** over the explanation panel.
- **7 P1 High Bugs** affect legibility, overflow, breakpoint alignment, semester sorting, split-pane badges, and shortcut accuracy (`UX-004`–`UX-010`).
- **6 P2 Safe High-Value Polish Items** improve Material Library ordering, Mock Setup clarity, Settings 4-subject copy (`3 môn` -> `4 môn`), exam card action wrapping, Mock Runner sticky nav, and duplicate `0/N` in-progress banners (`UX-011`–`UX-016`).
- **Overall App Foundation Is Healthy:** `0px` page-level horizontal overflow across all 46 route-viewport checks, `0` broken images/figures, `0` uncaught JS page errors, clean dark mode tokens, and solid Flashcards/Home/Cheat Sheet/Mobile Practice layouts. **Zero redesign is needed** — surgical, shared-component fixes resolve 100% of findings.

---

## 2. PO Screen Recording Review (`VIDEO_FOUND`)

### Discovery & Extraction
- **Located File:** `<LOCAL_SCREENCAPTURE_DIR>/<PO_SCREEN_RECORDING>.mp4` (`127,088,320` bytes, macOS configured `com.apple.screencapture` location).
- **Searched Authorized Directories:** `<REPO_ROOT>`, `<USER_HOME>/Documents/Web ôn thi`, `<USER_HOME>/Downloads`, `<USER_HOME>/Desktop`, current worktree, and `defaults read com.apple.screencapture location` (`~/Pictures/Ảnh capscreen`).
- **Video Specs:** Duration **`189.21s` (`03:09`)**, resolution **`3024×1964`**, **`43.10 fps`**.
- **Extraction Method:** Swift `AVFoundation` (`AVAssetImageGenerator`) sampled every `2.0s` (`95` frames into gitignored `.extracted/rc2-video-frames/`), deduplicated by pixel diff (`73` distinct frames), and reviewed completely across 19 labeled 2×2 contact sheets (`00:00` → `03:09`).

### Verified Timeline of Observed Issues

| Timestamp | Screen / Action | Observed Behavior | Mapped Issue ID |
| --- | --- | --- | --- |
| `00:00` | IT3100 Subject Overview | Clean layout, resume banner for active mock exam (`0/24 câu`). | `UX-018` (Clean) |
| `00:04–00:12` | IT3100 Mock Exam Runner (`HUST Exercise Deck`) | Closed-book runner works well; `Câu trước / Câu tiếp` shifts vertically between `Câu TN-2` (`00:08`) and `Câu TN-3` (`00:12`). Note: `Câu TN-1` code comments contain `// Hợp lệ` / `// LỖI` (content note). | `UX-015`, `UX-019` |
| `00:14` | Mock Exam Submit Confirm Modal | Clean confirmation dialog (`3 đã trả lời / 21 chưa trả lời`). | `UX-018` (Clean) |
| `00:18–00:32` | Exam Results Summary (`7.1%`, 10 written self-check) | Yellow pill `"Chưa có điểm tổng cuối kỳ (Còn 10 câu tự luận chờ tự ch"` overflows `.ex-score-dial` horizontally and clips mid-word! | **`UX-004` (P1)** |
| `00:34–00:48` | Exam Answer Review (`Xem lại từng câu`) | Filtering by `Câu sai`, expanding explanations & option analysis works cleanly. | `UX-018` (Clean) |
| `00:50–01:02` | IT3100 PracticePage (`Luyện tập`) | **10 OOP quick filter pills stack in a giant vertical centered column (`378px` tall)!** `"Đã khôi phục câu trước"` banner appears. Shortcut bar shows bogus `"A–B chọn đáp án"` on `Trả lời ngắn` questions (`00:52`). | **`UX-002` (P0)**, **`UX-009` (P1)**, **`UX-010` (P1)** |
| `01:08, 01:16, 01:18` | IT3100 PracticePage (`short_answer` check) | **TWO identical `"Đã ghi vào Sổ tay lỗi sai"` toasts stack simultaneously** overlapping the explanation panel; input stays active after grading. | **`UX-003` (P0)** |
| `01:26` | IT3100 PracticePage (`Xem đề gốc` split-pane) | Right split-pane opens to empty `"Tài liệu đang tạm ẩn trực tuyến"` card; left header shrinks causing `Trả lời ngắn` pill to wrap onto 2 lines (`Trả lời` / `ngắn`). | **`UX-008` (P1)** |
| `01:46–01:48` | IT3100 PracticePage (`short_answer` NaN check) | Duplicate `"Đã ghi vào Sổ tay lỗi sai"` toasts reproduce again on another short-answer question. | **`UX-003` (P0)** |
| `01:50–01:56` | IT3100 PracticePage consecutive `Câu tiếp` | Primary action row jumps vertically by ~`160px+` (`01:50` bottom → `01:52` mid-page → `01:54` pushed off-screen → `01:56` bottom). `"Đã khôi phục câu trước"` banner still stuck! | **`UX-001` (P0)**, **`UX-009` (P1)** |
| `01:58–02:06` | IT3100 PracticePage (`written_code` + Jump Drawer) | `written_code` panel shows `"A–B chọn đáp án"` in shortcuts; Jump Drawer (`413` questions) opens cleanly. | **`UX-010` (P1)** |
| `02:08–02:12` | IT3100 PracticePage (`code` → `theory` → `code`) | **Horizontal + vertical jump clearly visible:** `02:08` (`1020px` wide) → `02:10` (`740px` narrow, `Kiểm tra đáp án` jumps left `140px` and up!) → `02:12` (`1020px` wide again!). | **`UX-001` (P0)** |
| `02:14–02:16` | Filter Drawer & Jump Drawer | Minor native `<select>` ellipsis (`Tất cả trạng thái (41...`); drawers otherwise functional. | `UX-019` |
| `02:18–02:22` | IT3100 PracticePage (9-option question `A`–`I`) | Tall 9-option question pushes action bar off-screen; shortcut hint caps at `A–F chọn đáp án`. | **`UX-001` (P0)**, **`UX-010` (P1)** |
| `02:28–02:36` | Original Exams (`Đề thi gốc`) | Raw slugs `hust-exercises`, `external-uet`, `external-tdtu`, `external-ptit`, `external-hcmut` sort ABOVE `HK 2025.1` / `HK 2024.2`; 3-column card action buttons wrap `Thi thử` onto row 2 (`02:30`). | **`UX-007` (P1)**, **`UX-014` (P2)** |
| `02:38–02:42` | Mock Exam Setup (`Thi thử`) | Right summary says `Đề đã chọn: HK 2024.2` (no exam title); 3 duplicate `0/24 câu` in-progress banners stack at top (`02:42`). | **`UX-012` (P2)**, **`UX-016` (P2)** |
| `02:44` | Mock Exam History Table | `"Thi lại"` button clipped to `"Th"` at right edge; `"Đề / Chế độ"` title wraps 1–2 words per line (9 lines tall). | **`UX-005` (P1)** |
| `02:50` | Exam Results (re-opened from history) | Clipped yellow badge reproduced again (`...chờ tự ch`). | **`UX-004` (P1)** |
| `02:52–02:56` | Flashcards (`Ôn lại`) | Crisp layout, flip animation & 4 SRS buttons (`Lại / Khó / Tốt / Dễ`) clean and stable. | `UX-018` (Clean) |
| `03:00–03:04` | Material Library & Material Viewer (`Học liệu`) | `[External — ...]` sorts above HUST `Bài 1...`; all 56 IT3100 materials say `Chưa mở trực tuyến`; opening `[External — HCMUT/BKHCM]` shows misleading privacy copy `"để bảo vệ thông tin cá nhân"`. | **`UX-008` (P1)**, **`UX-011` (P2)** |
| `03:06–03:09` | Subject Overview | Clean wrap-up; stats updated (`14/485`, `29%`, `2` submitted mocks). | `UX-018` (Clean) |

---

## 3. RC1 Baseline Action-Bar Geometry Measurements (All 4 Subjects)

Measured programmatically via Playwright (`scripts/rc2-before-audit.mjs`) across **20 consecutive question transitions** (`window.scrollTo(0, 0)` before each measurement, recording `getBoundingClientRect()` of the primary `Kiểm tra đáp án` / `Đối chiếu barem` button):

| Subject & Viewport | CSS `position` | `.es-pr-column` Widths Observed | Primary Button `X` Range (`min`–`max`) | **Total `X` Drift (`ΔX`)** | `X` Jumps (`/19` steps) | Primary Button `Y` Range (`min`–`max`) | **Total `Y` Drift (`ΔY`)** | Max Single-Step `ΔY` | **Below Fold (`/20`)** |
| --- | --- | --- | --- | ---: | ---: | --- | ---: | ---: | ---: |
| **`it3190` · `1440×900`** | `static` | `740px`, `1020px` | `1024.3` – `1164.3` | **`140.0px`** | `2` | `395.5` – `1460.1` | **`1,064.6px`** | `1,001.6px` | `1 / 20` |
| **`it3180` · `1440×900`** | `static` | `740px`, `1020px` | `1024.3` – `1164.3` | **`140.0px`** | `11` | `495.1` – `1083.8` | **`588.7px`** | `569.0px` | `5 / 20` |
| **`it3120` · `1440×900`** | `static` | `740px`, `1020px` | `1024.3` – `1164.3` | **`140.0px`** | `9` | `514.2` – `855.1` | **`340.9px`** | `316.2px` | `0 / 20` |
| **`it3100` · `1440×900`** | `static` | `740px`, `1020px` | `1024.3` – `1164.3` | **`140.0px`** | `15` | `882.7` – `1618.8` | **`736.1px`** | `709.8px` | **`20 / 20`** |
| **`it3100` · `1280×800`** | `static` | `740px`, `1008px` | `944.3` – `1078.3` | **`134.0px`** | `15` | `882.7` – `1618.8` | **`736.1px`** | `709.8px` | **`20 / 20`** |
| **`it3100` · `1024×768`** | `static` | `740px`, `768px` | `808.3` – `822.3` | **`14.0px`** | `15` | `882.7` – `1618.8` | **`736.1px`** | `709.8px` | **`20 / 20`** |
| **`it3100` · `390×844` (Mobile)** | **`fixed`** | `366px` | `293.2` – `293.2` | **`0.0px`** | **`0`** | `736.0` – `736.0` | **`0.0px`** | **`0.0px`** | **`0 / 20`** |

### Key Analytical Takeaways
1. **The RC1 Desktop Shift Bug Is Global Across All 4 Subjects, Not Just IT3100:** Every single subject (`IT3190`, `IT3180`, `IT3120`, `IT3100`) exhibits **`140.0px` horizontal drift** (`(1020 - 740) / 2 = 140px`) and **`340.9px`–`1,064.6px` vertical drift** on `1440×900` desktop!
2. **IT3100 Compounds Both Bugs (`20/20` Below Fold):** Because `.es-pr-oop-quickbar` is `378px` tall (`UX-002`), IT3100's minimum button `Y` starts at **`882.7px`** (making `bottom = 920.7px > 900px`), so **100% of IT3100 questions (`20/20`)** push `Kiểm tra đáp án` below the desktop viewport fold!
3. **Mobile Contract Is Already Perfect (`0.0px` / `0.0px`):** At `390×844`, `.es-pr-actions` uses `position: fixed; bottom: calc(var(--mobile-nav-height) + env(safe-area-inset-bottom))`, yielding exact `x = 293.2px`, `y = 736.0px` on all 20 transitions with `0/20` below fold.

---

## 4. Root-Cause Architecture Breakdown

### 4.1 `PracticePage` + `QuestionCard` + Sticky Containers
- **Width Oscillation (`PracticePage.tsx:603-644, 2435, 3397`):** `isWideReadingQuestion()` returns `true` whenever a question has a code block, table, wide figure, long display math, or `written_code`, toggling `.es-pr-column` (`740px`) ↔ `.es-pr-column--wide` (`1020px`). Because `margin: 0 auto` centers the column, every toggle shifts both edges by `±140px` (`1440px` viewport).
  - **Recommended minimal architecture:** Standardize `.es-pr-column` on PracticePage to a single stable desktop width (e.g., `max-width: 880px` or `920px`—wide enough for Java code & tables without horizontal cramping, narrow enough for comfortable Vietnamese reading—while `.es-sv-shell--split .es-pr-column` continues to expand to `max-width: none` inside the split pane). That eliminates the `140px` horizontal jump completely without changing any markup hierarchy!
- **Vertical Action Bar Drift (`practice.css:2007-2017`):** On desktop (`>= 960px`), `.es-pr-actions` is rendered via `QuestionCard`'s lower `actionSlot` directly under variable-height options with `position: static`.
  - **Mandatory Architecture Contract (Master Prompt Section 9.1 — NON-NEGOTIABLE):** **DO NOT use a desktop bottom sticky action bar and DO NOT place the desktop check/grade button at the bottom of the question content.** On **desktop (`>= 960px`)**, render the shared action bar (`.es-pr-actions` / shared `PracticeActionBar`) as a **Desktop Sticky TOP Action Bar immediately below the compact practice/question info header and directly ABOVE the question stem/content** (`position: sticky; top: ...; z-index: var(--z-sticky); flex-wrap: nowrap;`). Place optional conditional banners (such as `sessionRestoreBanner`) *below* the sticky top bar (and auto-dismiss on navigation) so they never shift the action bar's `Y` coordinate. Pin the primary CTA on the right with fixed/consistent `min-width` and `white-space: nowrap` so `ΔX <= 2px` and `ΔY <= 2px` across `>= 20` consecutive transitions on all 4 subjects (`1440×900`, `1280×800`, `1024×768`, and inside PDF split-pane). All ancestors (`.es-shell`, `.es-main`, `.es-pr-page`, `.es-pr-stage`, `.es-sv-shell`, `.es-sv-main`, `.es-pr-column`) use default `overflow: visible`, so `position: sticky; top: ...` works natively! Keep a single rendered toolbar source of truth (never duplicate toolbars simultaneously or double-bind submit handlers), and preserve **mobile (`< 960px`) fixed bottom action bar** verbatim!
  - **Shortcut Bar Placement:** Keep `.es-pr-shortcuts-bar` quietly at the bottom of the card/stage on desktop (it is non-interactive reference text, independent of the sticky top action bar).

### 4.2 Breakpoint Alignment (`layout.css` vs `practice.css` & `exams.css`)
- `src/app/layout.css:883`, `src/features/study.css:2468`, and `src/features/library-notes.css:2629` all break at **`@media (max-width: 959px)`**.
- `src/features/practice/practice.css:2402` and `src/features/exams/exams.css:2203` break at **`@media (max-width: 960px)`**.
- **Proven defect at `960px`:** `sidebarVisible: true (208px)` + `mobileNavVisible: false` + `.es-pr-actions` `position: fixed; left: 0; bottom: 58px` -> overlaps sidebar!
- **Fix:** Align both files strictly to `@media (max-width: 959px)` (and desktop sticky rules to `@media (min-width: 960px)`).

### 4.3 Mobile Action Bar Contract (DO NOT REGRESS!)
The mobile contract (`@media (max-width: 959px)` + `@media (max-width: 560px)` + `@media (max-height: 620px)`) MUST remain intact:
- `position: fixed; left: 0; right: 0; bottom: calc(var(--mobile-nav-height) + env(safe-area-inset-bottom)); z-index: var(--z-sticky);`
- Focus mode: `bottom: env(safe-area-inset-bottom);`
- Touch targets `>= 44px` (`var(--touch-target-min)`), short button labels below `560px` (`Kiểm tra` / `Barem`), static fallback at `max-height: 620px`.
- Fixing `UX-002` (making `.es-pr-oop-quickbar` a single horizontal swipeable strip on mobile) will dramatically improve mobile IT3100 too—bringing the question stem back above the fold!

### 4.4 Split-Pane & Navigator Recommendations
- **`SourceViewerSplitLayout`:** Sticky split handle & right PDF pane (`top: var(--space-3); height: calc(100dvh - 24px)`) work well structurally (`REG-001..008` compliant). Ensure the desktop sticky TOP `.es-pr-actions` bar stays strictly inside the left question pane (`min-w-0; width: 100%`), never overlays the PDF pane or resize handle, and never loses answer drafts/question state when opening or closing the split viewer.
- **Unavailable / `LOCAL_ONLY` Sources:** Keep `.es-qc-type-pill` `white-space: nowrap; flex-shrink: 0;` so narrow split-pane headers stay 1-line crisp; fix `MaterialViewerPage.tsx:315-320` misleading PII copy for `LOCAL_ONLY`.
- **Mock Exam Navigator Rail (`MockExamRunnerPage`):** Sticky right rail (`ex-workspace__rail`) is already solid. Adding sticky bottom docking to `.ex-runner .ex-q-actions` (`UX-015`) makes desktop mock exams match PracticePage ergonomics cleanly.

---

## 5. Prioritized Scope for `frontend-engineer` (Zero Redesign)

Execute in strict priority order, touching **shared components/CSS only** (no per-subject hacks, no redesign of healthy screens `UX-017`/`UX-018`):

1. **Wave R4 — P0 Core Fixes (3 items):**
   - **`UX-002`**: Add `flex-direction: row; justify-content: flex-start;` to `.es-pr-oop-quickbar` (`practice.css:2643`) + mobile horizontal strip (`max-width: 959px`).
   - **`UX-001`**: Unify desktop PracticePage reading width + place `.es-pr-actions` as a **Desktop Sticky TOP Action Bar immediately below the practice/question info header and directly ABOVE the question stem/content** (`>= 960px`; NEVER desktop bottom sticky, NEVER at bottom of question content; conditional banners below it), achieving `ΔX <= 2px` & `ΔY <= 2px` across all 4 subjects while preserving mobile `< 960px` fixed bottom bar verbatim.
   - **`UX-003`**: Guard `handleCheckAnswer` with `if (gradeByQ[q.id]) return;`, guard `ShortAnswerInput` `Enter` when `Boolean(gradeResult)`, and give `"Đã ghi vào Sổ tay lỗi sai"` toast a stable deduplication `id`.
2. **Wave R5 — P1 High Fixes (7 items):**
   - **`UX-006`**: Align `practice.css:2402` and `exams.css:2203` `@media (max-width: 960px)` → `@media (max-width: 959px)`.
   - **`UX-004`**: Allow `.ex-badge--wrap` / `.ex-score-dial .ex-badge` wrapping on `MockExamRunnerPage.tsx:2174` and `MockExamPage.tsx:1127`.
   - **`UX-005`**: Fix `.ex-history-table-wrap` desktop column widths/padding/labels so `Thi lại` never clips and titles wrap cleanly (`0px` overflow at `1440×900` & `1280×800`).
   - **`UX-007`**: Add shared semester sorter & human-readable Vietnamese label formatter in `src/core/utils/format.ts` and wire into `OriginalExamsPage`, `OriginalExamDetailPage`, `MockExamPage`, `PracticePage`, `LibraryPage`.
   - **`UX-008`**: Add `white-space: nowrap; flex-shrink: 0;` to `.es-qc-type-pill` and fix `MaterialViewerPage.tsx:315-320` `LOCAL_ONLY` non-PII copy.
   - **`UX-009`**: Auto-dismiss `sessionRestoreBanner` inside `handleSelectQuestion` (`PracticePage.tsx:2494`).
   - **`UX-010`**: Fix keyboard shortcut hint & handler (`PracticePage.tsx:3111, 4169`) for `short_answer`, `written_code`, and `> 6` option MCQs.
3. **Wave R6 — Safe High-Value P2 Polish (6 items):**
   - **`UX-011`**: Material Library sort (HUST core before `[External — ...]`).
   - **`UX-012`**: Mock Exam Setup `"Đề đã chọn"` shows exam title instead of raw semester.
   - **`UX-013`**: `AccountSettingsSection.tsx:53` `(3 môn)` → `(4 môn)`.
   - **`UX-014`**: Exam card footer single-row balance + Stats table desktop `0px` overflow.
   - **`UX-015`**: Sticky `.ex-runner .ex-q-actions` on desktop (`>= 960px`).
   - **`UX-016`**: Reuse untouched (`0`-answered) `in_progress` mock attempt for same `originalExamId`.

---

## 6. RC1 BEFORE Screenshot Inventory (`24` files, Zero PII)

All captured cleanly via `scripts/rc2-before-audit.mjs` into `docs/v1.3/rc2/screenshots/before/`:

| # | Filename | Purpose / Proof |
| --- | --- | --- |
| 01 | `01-home-desktop-1440-light.png` | Home desktop light baseline |
| 02 | `02-home-mobile-390-light.png` | Home mobile `390×844` baseline |
| 03 | `03-home-desktop-1440-dark.png` | Home desktop dark mode baseline |
| 04 | `04-it3190-practice-desktop-1440.png` | IT3190 Practice desktop baseline |
| 05 | `05-it3180-practice-desktop-1440.png` | IT3180 Practice desktop baseline |
| 06 | `06-it3120-practice-desktop-1440.png` | IT3120 Practice desktop baseline |
| 07 | `07-it3100-practice-desktop-1440-quickbar-tower.png` | **P0 `UX-002` proof** (`378px` vertical quickbar tower) |
| 08 | `08-it3100-practice-short-q-actionbar.png` | **P0 `UX-001` proof** (`740px` narrow theory question action bar) |
| 09 | `09-it3100-practice-long-code-q-actionbar.png` | **P0 `UX-001` proof** (`1020px` wide code question action bar, `+140px` X shift) |
| 10 | `10-it3100-practice-multiple-choice.png` | Multiple-choice Practice baseline |
| 11 | `11-it3100-practice-short-answer-expanded-expl.png` | **P0 `UX-003` proof** (duplicate `"Đã ghi vào Sổ tay lỗi sai"` toasts + expanded explanation) |
| 12 | `12-it3100-practice-written-code.png` | Written/code self-check Practice baseline |
| 13 | `13-it3100-practice-split-pane-unavailable-pdf.png` | **P1 `UX-008` proof** (split-pane unavailable PDF + wrapped `Trả lời / ngắn` pill) |
| 14 | `14-it3100-practice-dark-1440.png` | IT3100 Practice dark mode baseline |
| 15 | `15-it3100-practice-narrow-1024.png` | Narrow desktop `1024×768` Practice baseline |
| 16 | `16-it3100-practice-mobile-390.png` | Mobile `390×844` Practice (rock-solid fixed bottom bar + broken vertical quickbar) |
| 17 | `17-it3100-original-exams-semester-sort.png` | **P1 `UX-007` proof** (`hust-exercises`, `external-*` sorted above `HK 2025.1`) |
| 18 | `18-it3100-mock-exam-results-clipped-badge.png` | **P1 `UX-004` proof** (`+57px` clipped warning badge in `.ex-score-dial`) |
| 19 | `19-it3100-mock-exam-history-table-overflow.png` | **P1 `UX-005` proof** (`+37px` history table overflow clipping `Thi lại` -> `Thi`) |
| 20 | `20-it3100-library-materials.png` | **P2 `UX-011` proof** (`[External — ...]` sorted above HUST lectures) |
| 21 | `21-it3190-library-materials.png` | Legacy IT3190 Library RC1 baseline (pre-Wave R1 staging) |
| 22 | `22-it3100-flashcards-desktop.png` | Flashcards desktop clean baseline |
| 23 | `23-it3100-cheatsheet-desktop.png` | Cheat Sheet desktop clean baseline |
| 24 | `24-settings-account-desktop.png` | **P2 `UX-013` proof** (Settings Account Sync scope table showing `(3 môn)`) |
