# Original Exam Viewer Report — Exam Studio v1.1 (Wave F1)

- **Branch:** `release/v1.1.0-integration` (base commit `05edfb4`)
- **Owner:** `exam-viewer` (Wave F1 — inline original exam / source PDF comparison)
- **Scope:** Strictly `it3190`, `it3180`, `it3120`. Zero raw course folders mutated; zero git commits created.

---

## 1. DB Studio Patterns Reused (Read-Only Reference Audit)

Extracted proven UX/resilience patterns from `/Users/huy/Documents/CSDL/Database-exam-sql-lab` and `/Users/huy/Documents/CSDL/Database-exam-main` without importing DB Studio chrome, preserving Exam Studio v1.1's calm Learning-first UI:

| Pattern | DB Studio Source (read-only) | Exam Studio v1.1 Adoption |
| --- | --- | --- |
| Accessible resizable vertical split handle | `Database-exam-sql-lab/src/components/ui/ResizablePanels.tsx` | `SourceViewerSplitLayout.tsx` — `role="separator"`, `aria-orientation="vertical"`, `aria-valuemin/valuemax/valuenow`, `setPointerCapture`, `pointerup`/`pointercancel`, `col-resize` + `user-select: none` body lock, `ArrowLeft`/`ArrowRight` (`±2%`, `Shift` `±5%`), `Home` and double-click reset. Added `useEffect` unmount cleanup (`dragCleanupRef`) to fix the mid-drag unmount body-style leak found during audit. |
| Viewport-aware width clamping & numeric persistence | `Database-exam-sql-lab/src/lib/layoutPreferences.ts` | `src/core/engine/sourceViewer.ts` — finite parsing + clamping constrained by both percentage bounds (`28%–72%`) and pixel minimums (`minLeftPx = 380`, `minRightPx = 380`). Persists **only** width ratio buckets (`wide` vs `compact`) under `exam-studio.sourceViewerSplit.v1`; panel `isOpen` is strictly ephemeral React state initialized to `false` on every session. |
| Honest provenance separation, exam lock & answer-key notice | `OriginalSourcePanel.tsx`, `sourceProvenance.ts` | `resolveQuestionSources()` & `resolveGuardedMaterialAccess()` — separates real exams from `ADAPTED_SOURCE`/`GENERATED_PRACTICE`, enforces exam lock **before** calling `resolveMaterialAccess()`, deduplicates multi-source entries, and displays a calm non-spoiler pre-check notice when a referenced PDF may contain embedded answers (`REG-015`). Dropped DB Studio's open-in-new-tab default and bulky metadata accordion in favor of a single compact button + inline viewer. |
| Overlay focus management & `Escape` dismissal | `Overlay.tsx` (`Drawer`) | Saves `document.activeElement` before opening and restores focus with `focus({ preventScroll: true })` on close. `Escape` yields cleanly to `PdfViewer` search bar and native/CSS fallback fullscreen before closing the panel. |
| Anti-regression guards (`REG-001`–`REG-020`) | `docs/architecture/DB-STUDIO-REGRESSIONS.md` | Fixed single-tree wrapper (`{children}` always in `.es-sv-shell > .es-sv-main`) so toggling closed/split/overlay or resizing never unmounts `QuestionCard` or drops selected answer, draft, scratchpad, hints, bookmark, note, or scroll position. Added `> * { flex-shrink: 0 }` in vertical flex scroll areas (`REG-001`), `min-width: 0; min-height: 0` (`REG-004`/`REG-007`), `overscroll-behavior-y: auto` in desktop split vs `contain` strictly on mobile overlay (`REG-006`), shared ref-counted `data-es-scroll-locks` (`src/core/utils/scrollLock.ts`), and strict SHA-256 verification on local IndexedDB PDF matching (`REG-019`). |

---

## 2. Source Button Semantics & Merged Pack Coverage (1,607 Questions)

Implemented centrally in `src/core/engine/sourceViewer.ts` (`resolveQuestionSources` / `resolveSourceTriggerLabel`) and rendered by `src/components/SourceTriggerButton.tsx` (`data-source-trigger=""`, single-line `nowrap`, no `badge`/`pill` class names so `AC-12` stays unaffected):

1. **No usable PDF source** (empty `sourceRefs`, missing/dangling `materialId`, cross-subject ref, or non-PDF-only `.docx` such as `it3120-mat-013`) → returns `null`; button is **hidden completely** (no fake button, no fake provenance).
2. **Derived / authored question** (`ADAPTED_SOURCE` or `GENERATED_PRACTICE`) with a valid PDF reference → **`Xem tài liệu tham khảo`** (never labeled `Xem đề gốc`, even when citing an exam PDF).
3. **Original question** (`ORIGINAL_FINAL_EXAM`, `ORIGINAL_QUIZ`, `ORIGINAL_OTHER_SOURCE`):
   - Primary target is an exam/quiz classification (`ORIGINAL_FINAL_EXAM`, `MIDTERM_EXAM`, `SAMPLE_EXAM`, `LMS_QUIZ`, `QUIZ_ANSWER_KEY`, `ANSWER_KEY`) or exam evidence (`EXAM_PAPER`, `QUIZ`, `ANSWER_KEY`) → **`Xem đề gốc`**.
   - Primary target is a document/slide/textbook classification (`SLIDE`, `TEXTBOOK_OR_CHAPTER`, `SUMMARY_NOTES`, `EXERCISE_OR_LAB`, `SYLLABUS_OR_ADMIN`) or doc evidence (`SLIDE`, `SUMMARY`, `DIAGRAM`) → **`Xem tài liệu gốc`**.
   - Otherwise → **`Xem tài liệu tham khảo`**.

**Pre-check distribution across the 1,607 merged questions (`public/packs/`):**

| Subject | Questions | `Xem đề gốc` | `Xem tài liệu tham khảo` | `Xem tài liệu gốc` | Hidden | Multi-source (`>1` after dedup) | Duplicate `(materialId, pdfPage)` collapsed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `it3190` | 141 | 118 | 23 (`5` adapted + `18` generated) | 0 | 0 | 133 | 0 |
| `it3180` | 1,003 | 1,003 | 0 | 0 | 0 | 654 | 0 |
| `it3120` | 463 | 458 | 5 (`5` generated) | 0 | 0 | 234 | 80 |
| **Total** | **1,607** | **1,579** | **28** | **0** | **0** | **1,021** | **80** |

- **Canonicalization & non-PDF guard:** `DUPLICATE_ALIAS` entries redirect (with cycle guard) to `duplicateOf` prior to deduplication and access checks. Non-PDF files (`textLayerStatus === 'NON_PDF'` or dotless `extension !== 'pdf'`, e.g. `it3120-mat-013`) are excluded from PDF triggers and rejected by `resolveGuardedMaterialAccess()` with `reason: 'NON_PDF'`.
- **Pre-check spoiler protection (`REG-015`):** `includeAnswerProvenance` defaults to `false` prior to grading/reveal (suppressing extra `answerProvenance.primarySource` entries) and reorders non-`ANSWER_KEY` refs ahead of `ANSWER_KEY` refs. Opening an answer-bearing source pre-check shows a calm reminder without echoing any option letter.
- **No fabricated bounding-box highlights:** `PdfViewer.tsx` supports conditional `highlightBox` + `highlightPage` strictly validated by `isValidNormalizedBBox()`. Because `0 / 1,607` merged questions currently ship `bbox` coordinates (100% page-level provenance), zero fake highlight overlays are rendered.

---

## 3. Desktop Split-View, PDF.js Reuse & Mobile Fullscreen Reader

- **Closed by default & subject-isolated:** `useSourceViewer()` starts with `isOpen = false` on every mount/new session and resets cleanly on `subjectId` change (`isOpen = false`, pinned refs cleared, pending IndexedDB lookup token invalidated).
- **Desktop/laptop resizable split (`containerWidth >= 840px && viewportWidth >= 960px`):** Covers both `1440×900` (`~1216px` main, `wide` bucket default `52%` left / `48%` right) and `1280×720` (`~1072px` main, `compact` bucket default `48%` left / `52%` right) while enforcing `>= 380px` per pane. Right pane is sticky (`height: calc(100dvh - 24px)`, unsticking safely below `max-height: 620px`). On `OriginalExamDetailPage`, `.ex-workspace__rail` stacks below the question while split is open so the prompt is never crushed.
- **Mobile & narrow-viewport fallback (`< 840px` container or `< 960px` viewport):** Renders a fullscreen dialog overlay (`position: fixed; inset: 0; height: 100dvh; z-index: calc(var(--z-modal) + 10)` — cleanly above `--z-mobile-nav: 50` and below `PdfViewer` fallback fullscreen `--z-lightbox: 120`) with `env(safe-area-inset-*)` padding, single **`Quay lại câu hỏi`** button, orientation/resize tracking, reference-counted body scroll lock, and `Escape` close.
- **Reused `PdfViewer.tsx` engine:** Keeps existing PDF.js canvas rendering, selectable `TextLayer`, diacritic-insensitive Vietnamese search, outline, zoom (`50%–250%`), fit-width (`ResizeObserver`), night-comfort dim toggle, native/CSS fullscreen, stale-token guards, and full resource disposal. Extensions added:
  - `pageJumpNonce` — powers the **`Về tr. N`** toolbar button and cross-question jump sync even when `initialPage` holds the same integer value.
  - Same-PDF switching keeps the same `source` URL string (or cached IndexedDB `CustomPdfRecord` reference) so `pdfjsLib.getDocument` is **not** reloaded when turning or switching pages inside the same PDF.
  - Switching active questions in single-question views (`PracticePage`, `OriginalExamDetailPage` `single` mode) syncs document/page immediately, or shows a truthful empty notice (`"Không có tài liệu PDF gốc cho câu này"`) if the new question lacks a usable PDF source (never leaving the prior question's PDF mounted). Switching `single → full` in `OriginalExamDetailPage` while open carries the active source into pinned state.
  - Multi-source questions expose a compact `<select>` inside the pinned desktop header bar (`.es-sv-pane-bar`, keeping the `×` close button strictly right-aligned with `flex-shrink: 0` at `380px`/`479px`/`556px` while `.es-pdf--compact .es-pdf__toolbar-controls` allows shrinking/wrapping via `flex: 0 1 auto; min-width: 0; max-width: 100%; flex-wrap: wrap` so fullscreen and `Về tr. N` never clip horizontally); mobile overlay retains its single `Quay lại câu hỏi` back button with the selector in `.es-sv-strip`.
  - `handleRootKeyDown()` calls `e.stopPropagation()` and `e.nativeEvent.stopPropagation()` on handled PDF navigation keys (`ArrowLeft`, `ArrowRight`, `PageUp`, `PageDown`, zoom, `Ctrl/Cmd+F`, search `Escape`) so focused PDF paging never triggers window-level question navigation shortcuts.

---

## 4. Integrated Surfaces & Closed-Book Mock Enforcement

1. **Practice (`src/features/practice/PracticePage.tsx` + `practice.css`):** Closed-default `SourceViewerSplitLayout` wrapping `.es-pr-stage`, compact `SourceTriggerButton` next to `Đánh dấu` inside `QuestionCard.headerActions`, `onOpenSource` wired on both `QuestionCard` and `QuestionInfoModal`, auto-syncing on `activeQuestion.id`.
2. **Original Exam Reader (`src/features/exams/OriginalExamDetailPage.tsx` + `exams.css`):** Single-question and full-paper modes share one `SourceViewerSplitLayout`; compact `SourceTriggerButton` and `onOpenSource` wired per question (auto-sync in `single`, pinned to clicked question/ref in `full`, rail stacked while split is open).
3. **Mock Exam Runner & Post-Submit Review (`src/features/exams/MockExamRunnerPage.tsx`):** Strictly closed-book (`REG-009`) — while `!attempt || isInProgress || resultTab !== 'review'`, `useSourceViewer({ locked: true })` suppresses all UI, closes immediately if transitioned to locked, and `resolveGuardedMaterialAccess()` returns `{ allowed: false, reason: 'EXAM_LOCKED', access: null }` before resolving any URL. Active exam `QuestionCard` (`mode="exam"`) exposes zero triggers and no `onOpenSource`. In the post-submit `review` tab, `SourceViewerSplitLayout` wraps `.ex-review-pane` with `SourceTriggerButton` + `onOpenSource` (and `includeAnswerProvenance: true`).
4. **Mistake Notebook (`src/features/mistakes/MistakesPage.tsx`):** `SourceViewerSplitLayout` wraps `.ln-q-list`, adding `SourceTriggerButton` inside `.rv-card__meta-right` and intercepting `SourceLinkChip` clicks so reviewing sources preserves active filters and unsaved personal note drafts.

*Note:* `QuestionCard.tsx` required **0 edits** because existing `headerActions` and `onOpenSource` props already supported clean inline interception.

---

## 5. Publication Gate & Local IndexedDB Upload Flow

- `InlineSourceViewer` strictly delegates online access to `resolveMaterialAccess()` via `resolveGuardedMaterialAccess()` — it never bypasses the gate, never leaks `relativePath`, `r2ObjectKey`, secrets, or PII notes, and relies on `PdfViewer`'s manual retry button (zero automatic infinite retry loops).
- **Local dev:** Loads allowed local workspace materials through existing `/local-materials/:materialId` Vite middleware (HTTP `206` Range).
- **Production / restricted mode (`mode === 'RESTRICTED'`):**
  - Automatically checks subject-scoped `db.customPdfs` using a stale-async token guard (`createStaleAsyncGuard()`) for an **exact `sha256` match** (never auto-binding by filename alone, preventing `REG-019` mismatches).
  - For non-privacy-held restricted materials (`PENDING_OWNER_REVIEW`, `DUPLICATE_ALIAS`, `MATERIALS_HOST_NOT_CONFIGURED`), displays a calm Vietnamese status notice with an inline **`Chọn PDF trên máy`** local-only picker (`%PDF-` magic header check, `<= 100 MiB`, SHA-256 verification, persisted strictly in browser IndexedDB via `saveCustomPdf` with `localOnly: true`, never uploaded). If SHA-256 differs from the referenced document, refuses silent false binding and displays an explicit warning offering a session-only preview or cancel. Also links to `routes.subjectLibrary(subjectId)`.
  - For `HOLD_PRIVACY` / `REDACTION_REQUIRED`, displays the calm privacy notice and Library link only (omits the inline file-binding picker).

---

## 6. `AC-11` Practice Above-Fold Interactive Slot Budget (`+1` Decision)

- Swarm A baseline on `/subject/it3190/practice?q=it3190-q-ck211-002` (`1440×900`) had `22` visible interactive elements above the fold (`sidebar = 11`, `main = 11`).
- Per coordinator decision (`#16`, **Option B**), the 1-click `Đánh dấu` button remains visible alongside the single compact `SourceTriggerButton` (`data-source-trigger=""`), moving total above-fold interactive count to **`23`** (`sidebar = 11`, `main = 12`: `22` non-source controls + `1` explicitly requested source viewer button).
- Header actions in compact Practice cards enforce `flex-wrap: nowrap; gap: 6px; height: 28px` (and tightened mobile padding at `<= 520px`, where `.es-pr-bookmark-label` is already icon-only) to avoid line wrapping and preserve closed-state stem position targets (`y <= 150px` desktop/laptop, `y <= 160px` mobile — subject to Phase 4 Playwright verification).

---

## 7. Files Created / Edited & Automated Verification

- **Created:**
  - `src/core/engine/sourceViewer.ts`
  - `src/core/utils/scrollLock.ts`
  - `src/components/sourceViewer.css`
  - `src/components/SourceTriggerButton.tsx`
  - `src/components/InlineSourceViewer.tsx`
  - `src/components/SourceViewerSplitLayout.tsx`
  - `tests/unit/source-viewer.test.ts`
  - `docs/evidence/ORIGINAL-EXAM-VIEWER-REPORT.md`
  - `logs/workers/exam-viewer.log` *(untracked)*
- **Edited:**
  - `src/components/PdfViewer.tsx`
  - `src/components/index.ts`
  - `src/features/practice/practice.css`
  - `src/features/exams/exams.css`
  - `src/features/practice/PracticePage.tsx`
  - `src/features/exams/OriginalExamDetailPage.tsx`
  - `src/features/exams/MockExamRunnerPage.tsx`
  - `src/features/mistakes/MistakesPage.tsx`
- **Verification run (all fresh on final edits):**
  - `npx --no-install vitest run tests/unit/source-viewer.test.ts` → **PASS** (`1/1` file, `9/9` tests, including full 1,607-question merged pack scan).
  - `node scripts/check-css-tokens.mjs --strict-fallbacks` → **PASS** (`4414` refs, `135` unique, `0` undefined).
  - `npx --no-install tsc --noEmit` → **PASS** (exit `0`, `0` errors).
  - `npx --no-install eslint <12 F1 TS/TSX files>` → **PASS** (exit `0`, `0` errors; `1` `react-refresh/only-export-components` warning on co-located `useSourceViewer` export in `SourceViewerSplitLayout.tsx`, matching `Toast.tsx`).
- **Deferred to Wave F4 QA:** Live Chromium & WebKit 27.2 E2E / visual screenshots (desktop split resize, same-PDF jump without network reload, mobile `390×844` / `375×667` fullscreen overlay, closed-book Mock mid-exam block, Practice closed-state `y` & `AC-11`, static `dist/` restricted publication state).
