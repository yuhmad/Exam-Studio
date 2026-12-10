# Exam Studio v1.3.0 RC2 — Question Layout & Study Ergonomics Report (`UX-001`, `UX-002`, `UX-003`, `UX-008`, `UX-009`, `UX-010`, `UX-015`)

- **Author:** `frontend-engineer`
- **Date:** 2026-12-10
- **Scope:** Shared question-rendering and study-flow components (`PracticePage.tsx`, `practice.css`, `ShortAnswerInput.tsx`, `MockExamRunnerPage.tsx`, `exams.css`, `MaterialViewerPage.tsx`).

---

## 1. Unified Question Reading Column (`UX-001`)
- **Problem:** `isWideQuestion` toggled `.es-pr-column--wide` between `740px` (`--reading-max-width`) and `1020px` (`--reading-wide-max-width`) per question, causing `140.0px` horizontal shifts on `1440×900` and `1280×800` across all 4 subjects whenever moving between plain MCQ and code/figure questions.
- **Fix:** Unified `.es-pr-column` and `.es-pr-column--wide` in `src/features/practice/practice.css` to a single balanced reading width (`max-width: 900px`) on standard desktop viewports while retaining `max-width: none` inside split-pane mode (`.es-pr-page--split-open .es-pr-column`).
- **Result:** Measured column width across 20 consecutive transitions on `1440×900` is strictly `[900]` (zero width toggles) across all 4 subjects (`IT3100`, `IT3190`, `IT3180`, `IT3120`), and `[768]` on `1024×768`. Code blocks (`CodeBlockView`), KaTeX expressions, and tables remain inside `overflow-x: auto` containers with `min-w-0`.

---

## 2. IT3100 Quick Filter Bar Horizontal Strip (`UX-002`)
- **Problem:** `.es-pr-oop-quickbar` shared the `.es-pr-column` class (`flex-direction: column`) without overriding `flex-direction: row`, collapsing all 10 OOP quick filter chips into a `378px`-tall centered vertical tower (10 rows) that pushed the question stem off the top half of desktop and mobile screens.
- **Fix:** Added explicit `flex-direction: row; justify-content: flex-start; flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none;` to `.es-pr-oop-quickbar` and `flex-shrink: 0; white-space: nowrap;` to `.es-pr-oop-quickchip` in `src/features/practice/practice.css`.
- **Verification:**
  - `1440×900`: `flexDirection: "row"`, `height: 36px` (down from `378px`, **-90.5% height**).
  - `1280×800` & `1024×768`: `flexDirection: "row"`, `height: 36px`.
  - Mobile `390×844`: `flexDirection: "row"`, `height: 36px`, `0px` page horizontal overflow.

---

## 3. Short-Answer Double-Submit & Duplicate Mistake Toast Guard (`UX-003`)
- **Problem:** Pressing `Enter` twice in a single-line `short_answer` input re-invoked `handleCheckAnswer`, incrementing mistake counts twice and stacking duplicate `"Đã ghi vào Sổ tay lỗi sai"` toasts.
- **Fixes:**
  1. Added `checkingAnswerRef` + `if (gradeByQ[q.id] || checkingAnswerRef.current) return;` guard in `handleCheckAnswer` (`src/features/practice/PracticePage.tsx`, allowing `written_code` self-check toggling).
  2. Guarded `Enter` in `src/components/ShortAnswerInput.tsx` with `!gradeResult` so already-graded inputs ignore repeat `Enter` until the user edits their answer (which clears `gradeByQ[q.id]`) or clicks retry.
  3. Added stable deduplication ID `id: 'es-practice-mistake-logged'` to `pushToast` in `PracticePage.tsx`.
- **Verification:** Live Playwright test filling a wrong short answer and pressing `Enter` twice confirms `doubleEnterToastCount === 1`.

---

## 4. Question Header Pills, Session Restore Banner & Shortcut Bar (`UX-008`, `UX-009`, `UX-010`)
- **`UX-008` (Type pill wrapping + `LOCAL_ONLY` copy):**
  - Added `white-space: nowrap; flex-shrink: 0;` to `.es-qc-type-pill` (`src/features/practice/practice.css`) so labels like `Trả lời ngắn` never split across two lines in split-pane mode.
  - Updated `LOCAL_ONLY` copy in `src/features/library/MaterialViewerPage.tsx` to accurately describe local-storage/copyright policy instead of misleading PII text (`hasFalsePiiText: false, hasLocalPolicyText: true`). Privacy wording remains strictly on `HOLD_PRIVACY` / `REDACTION_REQUIRED`.
- **`UX-009` (Sticky session restore banner):**
  - Added `setSessionRestoreBanner(false);` inside `handleSelectQuestion` (`PracticePage.tsx`) so the `"Đã khôi phục câu trước"` banner displays upon returning to Practice and dismisses automatically once the user navigates to another question.
- **`UX-010` (Keyboard shortcut accuracy):**
  - Conditionally rendered choice shortcut hints only when `activeRenderedOptions.length >= 2`. On `short_answer` and `written_code`, the shortcut bar no longer renders bogus `"A–B chọn đáp án"`; instead it displays `"Enter kiểm tra đáp án"` (single-line short answer) or `"Tab thụt lề · Esc thoát ô"` (written code).
  - Enabled number keys `1`–`9` in `PracticePage.tsx` keyboard handler (preserving `H` for Hints) and displayed `1–N chọn đáp án` when a question has more than 6 options.
  - Live Playwright check on `?type=short_answer`: `shortcutText = "Enter kiểm tra đáp án ← → chuyển câu H gợi ý B đánh dấu Z tập trung"`, `hasBogusAB: false`.

---

## 5. Mock Exam Runner Sticky Question Navigation (`UX-015`)
- **Problem:** During active mock exams on desktop, `.ex-q-actions` (`Câu trước | Câu X/N | Câu tiếp`) stayed in static flow below long code/written questions.
- **Fix:** Added `ex-runner` class to the active runner container in `src/features/exams/MockExamRunnerPage.tsx` and scoped desktop sticky bottom docking (`position: sticky; bottom: 0; z-index: var(--z-sticky);`) to `.ex-runner .ex-q-actions` under `@media (min-width: 960px) and (min-height: 621px)` in `src/features/exams/exams.css` (leaving `OriginalExamDetailPage` full-scroll layout unaffected).
- **Verification:** Live Playwright runner check confirms `getComputedStyle(document.querySelector('.ex-runner .ex-q-actions')).position === "sticky"`.
