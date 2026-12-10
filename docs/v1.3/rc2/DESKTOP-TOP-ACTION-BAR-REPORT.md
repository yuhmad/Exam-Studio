# Exam Studio v1.3.0 RC2 — Desktop Sticky TOP Action Bar Report (`UX-001`, `UX-006`)

- **Author:** `frontend-engineer`
- **Date:** 2026-12-10
- **Scope:** Shared `PracticePage` action bar (`src/features/practice/PracticePage.tsx` + `src/features/practice/practice.css`), applied uniformly across all 4 subjects (`IT3190`, `IT3180`, `IT3120`, `IT3100`).
- **Policy Reference:** Master Prompt §9.1 & `docs/v1.3/rc2/UI-ISSUE-REGISTER.md` (`UX-001`, `UX-006`, `UX-017`).

---

## 1. Architectural Contract (Desktop vs Mobile)

| Viewport | Layout Mode | Positioning | DOM Anchor | Requirement |
| --- | --- | --- | --- | --- |
| **Desktop (`>= 960px`)** | **Sticky TOP Action Bar** | `position: sticky; top: 8px; z-index: var(--z-sticky);` | Inside `.es-pr-stage .es-pr-column`, immediately below the fixed-height compact practice header (and IT3100 single-row quickbar) and **directly ABOVE** optional banners & `<QuestionCard>` stem/content. | `actionBar.bottom <= stem.top`, `ΔX <= 2px`, `ΔY <= 2px`, `belowFold === 0/20` |
| **Mobile (`< 960px`)** | **Fixed Bottom Action Bar (Preserved Verbatim)** | `position: fixed; bottom: calc(var(--mobile-nav-height) + env(safe-area-inset-bottom)); left: 0; right: 0;` | Single shared `[data-testid="practice-action-bar"]` node styled via `@media (max-width: 959px)`. | `ΔX = 0.0px`, `ΔY = 0.0px`, `belowFold === 0/20`, safe-area insets & touch targets intact |

### Single-Source-of-Truth & Anti-Double-Submit Guarantees
- **One DOM node, zero duplicate toolbars:** `PracticePage.tsx` renders a single `{practiceActionRow}` (`data-testid="practice-action-bar"`) without passing a duplicate `actionSlot` to `<QuestionCard>`. Desktop (`>= 960px`) and mobile (`< 960px`) style the same element cleanly at the exact `960px` / `959px` breakpoint boundary (matching `src/app/layout.css:883`, fixing `UX-006`).
- **Zero vertical/horizontal drift:**
  1. Unified `.es-pr-column` and `.es-pr-column--wide` to a single consistent desktop `max-width: 900px` (eliminating the `740px ↔ 1020px` `140.0px` horizontal jump on every wide/narrow question transition). Inside desktop split-pane mode (`.es-pr-page--split-open .es-pr-column`), `max-width: none` lets the column fill its pane with `min-w-0` and `0.0px` drift across transitions.
  2. Fixed desktop button min-widths (`.es-pr-btn--primary-check { min-width: 158px; white-space: nowrap; }` and `.es-pr-btn--next { min-width: 102px; white-space: nowrap; }`) prevent CTA label changes (`Kiểm tra đáp án` ↔ `Đối chiếu barem` ↔ `Đã kiểm tra`) from shifting neighboring buttons.
  3. Conditional banners (`roadmapDay`, `sessionRestoreBanner`) render **below** `[data-testid="practice-action-bar"]`, and `sessionRestoreBanner` auto-dismisses on question navigation (`UX-009`), ensuring zero Y-shift of the action bar.
  4. On compact desktop widths (`960px–1120px`) or when the desktop PDF split-pane is open (`.es-pr-page--split-open`), secondary actions (`Câu trước`, `Xem đề gốc`, `Đánh dấu`) compact/hide their text labels or yield priority so the bar stays strictly single-row (`flex-wrap: nowrap; min-height: 52px;`).
  5. Desktop `Xem đề gốc` and `Đánh dấu` controls live inside `.es-pr-actions__desktop-only` in the sticky top bar; on mobile (`< 959px`) those desktop-only slots hide while `.es-pr-header-actions--mobile` preserves mobile header controls inside `QuestionCard`.
  6. Switching questions while scrolled down (`window.scrollY > stageTop`) smoothly scrolls the question stage back into view below the sticky top bar (`stageTopRef`) so the next question stem is immediately readable.

---

## 2. Live Playwright Before vs After Geometry Benchmark

Measured via headless Google Chrome against production `vite preview` (`dist/`) over `20` consecutive `Câu tiếp` transitions per subject/viewport (and `10` consecutive transitions in split-pane mode):

| Subject & Viewport | RC1 Baseline `ΔX` | RC2 `ΔX` | RC1 Baseline `ΔY` | RC2 `ΔY` | Position | `barTop` (initial / scrolled) | Above Stem | Below Fold |
| --- | ---: | ---: | ---: | ---: | --- | --- | ---: | ---: |
| **`IT3100` `1440×900`** | `140.0 px` | **`0.0 px`** | `736.1 px` | **`0.0 px`** | `sticky` | `104.0 px` / **`8.0 px`** (at `scrollY=320`) | **`20/20`** | **`0/20`** (was `20/20`) |
| **`IT3190` `1440×900`** | `140.0 px` | **`0.0 px`** | `1,064.6 px` | **`0.0 px`** | `sticky` | `58.0 px` | **`20/20`** | **`0/20`** (was `1/20`) |
| **`IT3180` `1440×900`** | `140.0 px` | **`0.0 px`** | `588.7 px` | **`0.0 px`** | `sticky` | `58.0 px` | **`20/20`** | **`0/20`** (was `5/20`) |
| **`IT3120` `1440×900`** | `140.0 px` | **`0.0 px`** | `340.9 px` | **`0.0 px`** | `sticky` | `58.0 px` | **`20/20`** | **`0/20`** |
| **`IT3100` `1280×800`** | `140.0 px` | **`0.0 px`** | `>700 px` | **`0.0 px`** | `sticky` | `104.0 px` | **`20/20`** | **`0/20`** |
| **`IT3190` `1280×800`** | `140.0 px` | **`0.0 px`** | `>700 px` | **`0.0 px`** | `sticky` | `58.0 px` | **`20/20`** | **`0/20`** |
| **`IT3100` `1024×768`** | `>0 px` | **`0.0 px`** | `>500 px` | **`0.0 px`** | `sticky` | `104.0 px` | **`20/20`** | **`0/20`** |
| **`IT3190` Split-Pane `1440×900`** | `variable` | **`0.0 px`** | `variable` | **`0.0 px`** | `sticky` | inside pane | **`10/10`** | **`0/10`** |
| **`IT3100` Mobile `390×844`** | `0.0 px` | **`0.0 px`** | `0.0 px` | **`0.0 px`** | `fixed` (bottom) | `729.0 px` | N/A (mobile bottom) | **`0/20`** |
| **`IT3190` Mobile `390×844`** | `0.0 px` | **`0.0 px`** | `0.0 px` | **`0.0 px`** | `fixed` (bottom) | `729.0 px` | N/A (mobile bottom) | **`0/20`** |

### Exact `960×800` Breakpoint Verification (`UX-006`)
- **RC1 Baseline:** `sidebarVisible=true`, `actionsPosition="fixed"`, `actionsLeft=0`, `overlapsSidebar=true`.
- **RC2 Result:** `barPos="sticky"`, `sidebarRight=208`, `barLeft=232`, **`overlapsSidebar=false`**, `pageOverflowX=0`.

---

## 3. Non-Regression Checks
- **No overlap with global chrome:** On desktop (`>= 960px`), `.es-topbar` is hidden (`display: none`) and `.es-sidebar` occupies the left column (`208px`), so `position: sticky; top: 8px;` stays strictly within the question reading column without covering the sidebar, PDF split-pane, or question stem.
- **Closed-book Mock Exam Runner untouched:** `MockExamRunnerPage` does not mount `PracticePage`'s check bar and remains strictly closed-book (no check button or hints before submission).
- **Mobile (`< 960px`) preserved verbatim:** Fixed bottom bar at `barTop = 729px`, `ΔX = 0.0px`, `ΔY = 0.0px`, `belowFold = 0/20`, safe-area padding and mobile bottom navigation intact.

---

## 4. Independent QA Quantitative Verification (`docs/v1.3/rc2/ACTION-BAR-POSITION-TESTS.json`)

Xác minh độc lập bởi `qa-integration-engineer` qua `tests/e2e/rc2-global-ux.spec.ts` trên bản build RC2 đầy đủ `176` PDF đã stage (`npm run build:with-materials`): **`17 / 17` chuỗi kiểm đo (`310` chuyển câu liên tiếp) đạt `allSeriesPassed: true`**, mọi chuỗi đều đạt **`ΔX = 0.0 px`** và **`ΔY = 0.0 px`** (ngưỡng yêu cầu `<= 2.0 px`).

| Subject | Viewport | Mode | Transitions | `ΔX` | `ΔY` | `aboveStem` | `belowFold` | `clipped` | `overlapped` | `dupBar` | Page `overflowX` |
| --- | --- | --- | :---: | ---: | ---: | :---: | :---: | :---: | :---: | :---: | ---: |
| `it3190` | `1440×900` | `desktop-top` | 20 | `0.0 px` | `0.0 px` | `20/20` | `0` | `0` | `0` | `0` | `0 px` |
| `it3180` | `1440×900` | `desktop-top` | 20 | `0.0 px` | `0.0 px` | `20/20` | `0` | `0` | `0` | `0` | `0 px` |
| `it3120` | `1440×900` | `desktop-top` | 20 | `0.0 px` | `0.0 px` | `20/20` | `0` | `0` | `0` | `0` | `0 px` |
| `it3100` | `1440×900` | `desktop-top` | 20 | `0.0 px` | `0.0 px` | `20/20` | `0` | `0` | `0` | `0` | `0 px` |
| `it3190` | `1280×800` | `desktop-top` | 20 | `0.0 px` | `0.0 px` | `20/20` | `0` | `0` | `0` | `0` | `0 px` |
| `it3180` | `1280×800` | `desktop-top` | 20 | `0.0 px` | `0.0 px` | `20/20` | `0` | `0` | `0` | `0` | `0 px` |
| `it3120` | `1280×800` | `desktop-top` | 20 | `0.0 px` | `0.0 px` | `20/20` | `0` | `0` | `0` | `0` | `0 px` |
| `it3100` | `1280×800` | `desktop-top` | 20 | `0.0 px` | `0.0 px` | `20/20` | `0` | `0` | `0` | `0` | `0 px` |
| `it3190` | `1024×768` | `desktop-top` | 20 | `0.0 px` | `0.0 px` | `20/20` | `0` | `0` | `0` | `0` | `0 px` |
| `it3180` | `1024×768` | `desktop-top` | 20 | `0.0 px` | `0.0 px` | `20/20` | `0` | `0` | `0` | `0` | `0 px` |
| `it3120` | `1024×768` | `desktop-top` | 20 | `0.0 px` | `0.0 px` | `20/20` | `0` | `0` | `0` | `0` | `0 px` |
| `it3100` | `1024×768` | `desktop-top` | 20 | `0.0 px` | `0.0 px` | `20/20` | `0` | `0` | `0` | `0` | `0 px` |
| `it3190` | `1440×900` | `desktop-split-pane` | 10 | `0.0 px` | `0.0 px` | `10/10` | `0` | `0` | `0` | `0` | `0 px` |
| `it3100` | `1440×900` | `desktop-split-pane` | 10 | `0.0 px` | `0.0 px` | `10/10` | `0` | `0` | `0` | `0` | `0 px` |
| `it3100` | `390×844` | `mobile-bottom` (`fixed`) | 20 | `0.0 px` | `0.0 px` | N/A | `0` | `0` | `0` | `0` | `0 px` |
| `it3190` | `390×844` | `mobile-bottom` (`fixed`) | 20 | `0.0 px` | `0.0 px` | N/A | `0` | `0` | `0` | `0` | `0 px` |
| `it3100` | `360×800` | `mobile-bottom` (`fixed`) | 10 | `0.0 px` | `0.0 px` | N/A | `0` | `0` | `0` | `0` | `0 px` |

- **Toggle & Scroll Stability (`IT3100` `1440×900`):** `beforeToggle (1111, 112)` → `afterHint (1111, 112)` → `afterExplain (1111, 112)` (`0.0 px` drift); sau khi cuộn `scrollY = 320px`: `scrolledBarTop = 8.0 px`; `doubleEnterMistakeToastCount = 1`.
- **Breakpoint `960×800`:** `barPosition = sticky`, `barLeft = 232`, `sidebarRight = 208`, `overlapsSidebar = false`, `quickbarFlexDir = row`, `quickbarHeight = 36 px`, `overflowX = 0`.
