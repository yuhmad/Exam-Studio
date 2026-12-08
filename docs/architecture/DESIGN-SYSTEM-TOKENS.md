# Design System Tokens & Layout Architecture (`W0-DBS`)

- **Reference Source:** `/Users/huy/Documents/CSDL/Database-exam-sql-lab` (`HEAD 2d96c0e6`, byte-identical on `src/` to `v1.0.0` tag commit `10c6359e`)
- **Secondary Comparison:** `/Users/huy/Documents/CSDL/Database-exam-main` (`HEAD 2a723e26`, `v0.1.0` legacy Obsidian palette)
- **CSS Footprint Audited (`sql-lab`):** `5,290` lines across 5 stylesheets (`tokens.css`: 155, `base.css`: 136, `components.css`: 2,234, `layout.css`: 2,483, `print.css`: 282)

---

## 1. DB Studio CSS Custom Properties Inventory

Extracted verbatim from `src/styles/tokens.css:1-155`.

### 1.1 Color & Elevation Tokens — Ivory Light vs Ivory Dark

| CSS Variable | Ivory Light (`:root, [data-theme='ivory']`, `tokens.css:6-67`) | Ivory Dark (`[data-theme='ivory-dark'], [data-theme='obsidian']`, `tokens.css:69-130`) | Notes / Measured Contrast |
| :--- | :--- | :--- | :--- |
| `color-scheme` | `light` | `dark` | Aligns native form controls & scrollbars |
| **Core Surfaces & Ink** | | | |
| `--bg-canvas` | `#F5F4EF` | `#151716` | Warm paper / warm charcoal page background |
| `--bg-surface` | `#FFFEFB` | `#1C1F1D` | Cards, sidebar, topbar, workspace panes |
| `--bg-subtle` | `#EFECE3` | `#232724` | Secondary pills, hover fills, muted callouts |
| `--bg-elevated` | `#FFFEFB` | `#202421` | Dialogs, drawers, lightboxes |
| `--bg-code` | `#F1EFE7` | `#181B19` | Code blocks & inline code chips |
| `--text-primary` | `#242824` | `#EDF0EB` | Light on canvas: **13.58:1**; Dark on canvas: **15.66:1** |
| `--text-secondary` | `#6B706A` | `#B0B9B2` | Light on surface: **5.02:1**; Dark on surface: **8.26:1** |
| `--text-muted` | `#828780` | `#869189` | **Audit finding:** Light `#828780` on `#FFFEFB` is **3.64:1** (below WCAG AA 4.5:1 for normal text!). Dark is **5.09:1**. Darken in Exam Studio (`§5.1`). |
| `--border-default` | `#E2E3DA` | `#2D332F` | Default 1px structural hairline |
| `--border-strong` | `#C9CBC0` | `#3E4741` | Hover borders, scrollbar thumbs, dashed empty states |
| **Brand Accent (DB Studio Forest Green)** | | | |
| `--accent` | `#37664E` | `#315E4B` | Button fills, active borders (`#FFFEFB` on `#37664E` = **6.56:1**; on `#315E4B` = **7.35:1**) |
| `--accent-hover` | `#2C523F` | `#3D735C` | Primary CTA hover |
| `--accent-fg` | `#FFFEFB` | `#FFFEFB` | Text/icon on `--accent` fill |
| `--accent-text` | `#37664E` | `#80B69B` | Links & accent labels on surface (Dark `#80B69B` on `#1C1F1D` = **7.19:1**) |
| `--accent-tint` | `#E8F0EB` | `#22352B` | Active nav item & selected card tint |
| `--accent-border` | `#B9CEBF` | `#3E6B56` | Active nav & selected card border |
| **Semantic Status** | | | |
| `--success-fg` | `#185830` | `#6EE7A0` | Correct / verified / completed |
| `--success-bg` | `#DCEFE2` | `rgba(34, 197, 94, 0.22)` | |
| `--success-border` | `#4D9668` | `rgba(74, 222, 128, 0.65)` | |
| `--error-fg` | `#8E1F19` | `#FDA4AF` | Incorrect / danger / urgent timer (`<= 1m`) |
| `--error-bg` | `#FCE2DF` | `rgba(239, 68, 68, 0.22)` | |
| `--error-border` | `#D46A62` | `rgba(248, 113, 113, 0.65)` | |
| `--warning-fg` | `#7B4C08` | `#FCD34D` | Warning / timer `<= 5m` / answer marking notice |
| `--warning-bg` | `#FBF0D4` | `rgba(245, 158, 11, 0.20)` | |
| `--warning-border` | `#D9A043` | `rgba(251, 191, 36, 0.60)` | |
| `--missed-fg` | `#92400E` | `#FDBA74` | MCQ correct option missed by user |
| `--missed-bg` | `#FEF0D9` | `rgba(249, 115, 22, 0.22)` | |
| `--missed-border` | `#D97706` | `rgba(251, 146, 60, 0.65)` | |
| `--blank-fg` | `#4B5563` | `#CBD5E1` | Unanswered / blank tile |
| `--blank-bg` | `#EEF0F3` | `rgba(148, 163, 184, 0.16)` | |
| `--blank-border` | `#B5BCC4` | `rgba(148, 163, 184, 0.45)` | |
| `--infra-fg` | `#334E68` | `#A3B8CC` | Infrastructure / system notice |
| `--infra-bg` | `#E8EEF4` | `rgba(100, 130, 160, 0.20)` | |
| `--infra-border` | `#627D98` | `rgba(148, 175, 204, 0.55)` | |
| `--info-fg` | `#344D7D` | `#9EB1EA` | Info badge / active focus / in-progress |
| `--info-bg` | `#E6ECF8` | `rgba(158, 177, 234, 0.16)` | |
| `--info-border` | `#99AEDB` | `rgba(158, 177, 234, 0.45)` | |
| **Focus, Overlays & Diagram Matte** | | | |
| `--focus-ring` | `#37664E` | `#80B69B` | `2px solid`, `outline-offset: 2px` (`base.css:95-98`) |
| `--backdrop` | `rgba(36, 40, 36, 0.28)` | `rgba(8, 10, 9, 0.66)` | Dialog / drawer / lightbox scrim |
| `--shadow-overlay` | `0 8px 24px rgba(36, 40, 36, 0.08)` | `0 12px 32px rgba(0, 0, 0, 0.44)` | Floating elevation only; flat border-driven surfaces elsewhere |
| `--visual-paper-bg` | `#FAF8F3` | `#FAF8F3` | **Deliberately stays warm white in Dark mode** so dark-ink scans & SVG diagrams remain crisp |
| `--visual-paper-border` | `#D5D2C6` | `#D5D2C6` | Matches paper matte frame |

> **Historical Note (`Database-exam-main` v0.1.0):** `main/src/styles/tokens.css:54-99` used a cool purple dark theme (`[data-theme='obsidian']`, `--bg-canvas: #101114`, `--accent: #A49AF5`) and lacked `--accent-text`, `--missed-*`, `--blank-*`, `--infra-*`, and `--visual-paper-*`. DB Studio v1.0.0 deliberately retired Obsidian purple in WP5 (`docs/PROGRESS.md:380-381`) in favor of **Ivory Dark** for visual unity & contrast consistency. **Do NOT revive `#A49AF5`.**

### 1.2 Typography, Scale, Radii & Shell Dimensions (`tokens.css:132-155`, `base.css:7-76`)

| Token | Value | Usage & Loaded Weights (`src/main.tsx:4-13`) |
| :--- | :--- | :--- |
| `--font-sans` | `'Be Vietnam Pro', system-ui, -apple-system, sans-serif` | Body UI,Vietnamese diacritics (`400`, `500`, `600`, `700`). Root `16px`, `line-height: 1.68`. |
| `--font-serif` | `'Lora', Georgia, serif` | Headings (`h1`–`h3`, `letter-spacing: -0.015em`), brand title, topbar title (`500`, `600`, `700`). |
| `--font-mono` | `'JetBrains Mono', ui-monospace, SFMono-Regular, monospace` | Code, counters, timers, metadata, question numbers (`400`, `500`, `600`). Default `0.875rem`. |
| `--text-xs` | `0.75rem` (`12px`) | Badges, hints, captions, section labels |
| `--text-sm` | `0.84375rem` (`13.5px`) | Sidebar links, buttons, inputs, compact cards |
| `--text-base` | `0.96875rem` (`15.5px`) | Reading prose, question prompts (`line-height: 1.72` in `.math-prose`) |
| `--text-lg` | `1.125rem` (`18px`) | `h3` (`line-height: 1.35`) |
| `--text-xl` | `1.375rem` (`22px`) | `h2` (`line-height: 1.30`) |
| `--text-2xl` | `1.75rem` (`28px`) | `h1` (`line-height: 1.25`) |
| `--radius-sm` | `4px` | Inline code, day chips, tags, compact links |
| `--radius-md` | `6px` | Buttons, inputs, section blocks, cards, split panels |
| `--radius-lg` | `8px` | Modals, lightboxes |
| `--header-height` | `56px` | Fixed desktop & sticky mobile topbar |
| `--sidebar-width` | `220px` (`196px` at `<= 1180px`) | Desktop left navigation sidebar |
| `--sidebar-collapsed-width` | `52px` | Desktop icon-only collapsed rail |
| `--rail-width` | `60px` | Compact question rail base token |

### 1.3 Audit Finding: Undefined CSS Variables in DB Studio

A static scan across `Database-exam-sql-lab/src/**/*.{css,ts,tsx}` detected **3 undefined CSS custom properties** referenced without fallbacks:

| Undefined Token | Occurrences | Locations | Intended Token |
| :--- | ---: | :--- | :--- |
| `--accent-primary` | 3 | `src/App.tsx:1242,1249`, `SettingsScreen.tsx:494` | `--accent` |
| `--border-subtle` | 11 | `src/App.tsx:1241`, `FinalTheoryWorkspace.tsx:857`, `SettingsScreen.tsx:322,345,379,517,538,579,...` | `--border-default` |
| `--font-display` | 3 | `src/styles/components.css:1102`, `src/features/sql-mock-exam/sqlMockExam.css:284,305` | `--font-serif` |

*(Dynamic inline vars `--exam-nav-width` and `--sql-mock-nav-width` always provide fallbacks like `var(--exam-nav-width, 248px)`.)*  
**Exam Studio Rule:** Add a Vitest test scanning every `var(--...)` in `src/` against defined tokens (allowing only explicit documented runtime-injected layout vars with fallbacks).

---

## 2. KaTeX, Scrollbar, Motion & Button Metrics

- **KaTeX Readability (`src/styles/base.css:115-127`, `src/styles/layout.css:221-275`):**
  - `.katex { font-size: 1.04em; }`
  - `.katex-display` & `.math-block-wrap`: `max-width: 100%; overflow-x: auto; overflow-y: hidden; overscroll-behavior-x: contain; padding: 0.25rem 0;`
  - `.math-prose-line`: `max-width: 100%; overflow-x: auto; overflow-y: hidden; overflow-wrap: anywhere;`
  - Trailing inline punctuation after `$math$` is wrapped in `<span style={{ whiteSpace: 'nowrap' }}>` (`MathText.tsx:71-87`) so periods/commas never wrap onto an orphan line.
- **Scrollbars (`base.css:101-113`):** `8px × 8px`, transparent track, `var(--border-strong)` thumb with `4px` radius.
- **Reduced Motion (`base.css:129-136`):** Global `@media (prefers-reduced-motion: reduce)` clamps transitions/animations to `0.01ms`.
- **Touch Target Audit (`components.css:26-35`, `layout.css:86,377,2013`):**
  - `.ui-btn--sm` = `30px` height; `.ui-btn--md` = `36px`; `.sidebar-link` = `36px`; `.day-chip` = `min-height: 36px`; `.mobile-bottom-nav` = `56px + safe-area`.
  - **Exam Studio Improvement:** Under `@media (pointer: coarse)` or `<= 768px`, raise interactive buttons/chips/tabs to **`min-height: 40px`–`44px`** so mobile thumb taps pass modern touch ergonomics without bloating dense desktop toolbars.

---

## 3. Breakpoints & Responsive Architecture

| Breakpoint | Source | Behavior |
| :--- | :--- | :--- |
| `<= 1280px` (JS) | `src/App.tsx:210,384` | Sets `isConstrainedViewport = true` -> auto-collapses sidebar to `52px` when user preference is `'auto'`. |
| `<= 1180px` | `layout.css:1648` | Shrinks `--sidebar-width` from `220px` to `196px`; tightens `.workspace-pane` padding. |
| `<= 960px` | `layout.css:1658`, `components.css:1871`, `FinalTheoryWorkspace.tsx:129` | **Primary Desktop -> Document-Scroll Pivot.** Unlocks `.app-shell` from `height: 100dvh; overflow: hidden` to `height: auto; min-height: 100dvh; overflow: visible`. Topbar becomes `position: sticky; top: 0; z-index: 30`. Split panels stack vertically (`.split-responsive { flex-direction: column }`), Practice uses mobile 3-tab switcher (`Đề bài` / `Trả lời` / `Gợi ý`), Knowledge sidebar hides behind mobile TOC drawer, `.exam-review-workspace` becomes `1fr` with `height: auto`. |
| `>= 901px` | `layout.css:604` | Desktop enhancements for docked exam workspace. |
| `<= 820px` | `components.css:1596` | Stacks review answer comparison grid. |
| `<= 768px` | `layout.css:1915` | Hides desktop `.app-sidebar`; shows `.mobile-menu-btn` + `248px` slide-out drawer (`z-index: 70`); pins `.mobile-bottom-nav` (`56px + env(safe-area-inset-bottom)`, `z-index: 50`); adds `padding-bottom: calc(64px + safe-area)` to `.app-content`; hides topbar status badge; forces `.cheat-sheet-grid--2` to `1fr`. |
| `<= 768px && max-height <= 620px` | `layout.css:2042` | **Unsticks** `.workspace-sticky-actions` & `.mock-exam-live-bar` to `position: static` so short landscape/soft-keyboard viewports aren't consumed by sticky bars. |
| `<= 680px` | `layout.css:2202,2401` | Stacks compact library header controls. |
| `<= 520px` | `layout.css:2052` | Hides `.topbar-btn-label` text so topbar buttons fit icon-only without wrapping. |

---

## 4. Core Layout Invariants to Preserve in Exam Studio

1. **Bounded Desktop Shell (`> 960px`):**
   - `.app-shell` = `display: flex; height: 100dvh; overflow: hidden;`.
   - Every flex/grid ancestor of a scrollable pane **MUST** set `min-width: 0; min-height: 0;` (`layout.css:126-127,170`, `components.css:546-547`).
   - `.app-content` scrolls for editorial pages (Dashboard, Roadmap, Mistakes, Settings, Guide); `.app-content--workspace` sets `overflow: hidden; display: flex; flex-direction: column;` so inner panes scroll independently.
2. **Fixed Toolbar + Non-Shrinking Scroll Children (`AnswerPaneFrame`, `components.css:558-590`):**
   - Header (`WorkspaceActionToolbar`) sits **outside** the scroll container (`flex-shrink: 0`).
   - `.answer-pane-frame__scroll` uses **`> * { flex-shrink: 0; }`** — mandatory CSS invariant preventing Flexbox §4.5 automatic minimum size collapse (`H1-01`).
   - **Scroll Chaining:** Inner workspace scroll containers use `overscroll-behavior-y: auto` (NOT `contain`!) so trackpad/wheel momentum never locks at pane boundaries; reserve `overscroll-behavior: contain` strictly for modal backdrops, overlay drawers, and horizontal math/table scrolls (`overscroll-behavior-x: contain`).
3. **Viewport-Clamped Panel Resizing (`layoutPreferences.ts:38-48`):**
   - Side panels (question rail, active exam navigator, review navigator, knowledge drawer) clamp width to `min(maxWidth, viewportWidth - minWorkspaceRemaining)` (e.g. `minWorkspaceRemaining = 520px`) so saved desktop widths never crush the main pane when resizing to a smaller laptop window.
   - All drag splitters expose `role="separator"`, `aria-orientation`, `aria-valuemin/max/now`, `ArrowLeft`/`ArrowRight` (or `ArrowUp`/`ArrowDown`), `Home` + double-click reset.
4. **Anti-Jump Review Workspace (`components.css:1787-1843`):**
   - Wide container: `.page-container--review-wide { width: 100%; max-width: min(1680px, 100%); }` (`width: 100%` prevents shrink inside flex parents!).
   - Fixed desktop detail pane: `height: max(360px, calc(100dvh - 140px)); overflow-y: auto; scrollbar-gutter: stable; overflow-anchor: none;`.
   - Keeps navigator mounted on 0-match filters with unified empty state + `Xem tất cả câu hỏi`.
5. **Zoomable Diagram / UML Viewer (`components.css:2064-2156`):**
   - Preserve light matte (`--visual-paper-bg: #FAF8F3`) around `<img>`/`<svg>` figures in both Light and Dark themes.
   - Inline stage caps `max-height: 360px` (`220px` compact, `190px` MCQ option inline); modal lightbox unlocks full interactive pan + zoom (`50%–300%`, wheel/buttons/keyboard `+`/`-`/`0`/`Esc`).
6. **PDF.js Document Stage (Upgrading `.doc-viewer-shell`, `components.css:1405-1460`):**
   - Full-height flex column (`100dvh` on desktop, `overflow: hidden`) with sticky topbar (`flex-shrink: 0`: Back-to-question link, title, page `N/M` input, prev/next, zoom/Fit Width/Fit Page, search input + prev/next match, outline toggle, download if allowed) + optional collapsible left outline sidebar + scrollable canvas/text-layer viewport on `--bg-subtle` background (distinct from white PDF page shadow).
7. **Print Stylesheet for Cheat Sheets (`print.css:1-282`):**
   - `@page { size: A4 portrait; margin: 10mm; }`
   - Hide all navigation chrome, toolbars, buttons, split handles, modal backdrops, and `.no-print`.
   - Override `height: 100dvh` / `overflow: hidden` / `transform: scale(...)` to `display: block; height: auto; overflow: visible; transform: none;`.
   - Apply `break-inside: avoid; page-break-inside: avoid;` on every `.cheat-card` / diagram card, `break-after: avoid` on group headings, white `#ffffff` background, `#111111` ink, `10pt` body, `print-color-adjust: exact` for crisp subtle badges/KaTeX.

---

## 5. Exam Studio Visual Differentiation Plan

Exam Studio honors DB Studio's calm, high-trust **editorial-paper academic aesthetic** (Ivory Light & Ivory Dark, warm neutrals, flat crisp `1px` borders, serif headings + clean Vietnamese sans + sharp monospace, zero gimmicky gradients or glassmorphism) while establishing its own unmistakable **multi-subject brand identity**:

| Dimension | DB Studio v1.0.0 | Exam Studio v1.0.0 |
| :--- | :--- | :--- |
| **Brand Mark & Name** | `DB` square badge · `DB Studio` · `IT3090 / IT3290E` | `ES` monogram with double-page/corner hairline · `Exam Studio` · `Final Exam Edition` |
| **Shell Global Accent** | Forest Green (`#37664E` / `#80B69B`) | **Academic Oxford Slate-Teal** (`#264653` Light / `#89BFD2` Dark text) — distinct from DB Studio green while remaining serious, calm, and high-contrast |
| **Multi-Subject Signifier** | None (single subject) | Thin `3px` active-subject accent rail on sidebar header + subtle subject pill inside topbar & Subject Switcher; neutral global chrome on `/` Hub, `/settings`, `/guide` |
| **Semantic Honesty Badges** | `verified` / `pending` / `rejected` | Distinct, color+icon+text 4-tier verification tokens (`VERIFIED`, `PROVISIONAL`, `CONFLICTING`, `UNVERIFIED`) |
| **Typography & Readability** | `--text-muted: #828780` (3.64:1 fail on light) | Darkened `--text-muted: #666B65` (**5.40:1** AA pass) & `--text-secondary: #525851` for sharper academic contrast |
| **Mobile Ergonomics** | `30px` small buttons everywhere | `>= 40px` touch target minimum on coarse pointers / `<= 768px` |

### 5.1 Proposed Exam Studio Global & Per-Subject Accent Tokens (WCAG Verified)

All foreground/background pairs below were verified via WCAG 2.1 relative luminance calculation (all `>= 7.0:1` **AAA** for accents; `>= 5.4:1` **AA+** for muted text).

```css
/* Exam Studio Base Extensions (layered over Ivory Light #F5F4EF/#FFFEFB & Ivory Dark #151716/#1C1F1D) */
:root,
[data-theme='ivory'] {
  /* Improved accessible neutral ink */
  --text-secondary: #525851;
  --text-muted: #666B65;          /* 5.40:1 on #FFFEFB (fixes DB Studio 3.64:1) */

  /* Global Brand Accent — Academic Oxford Slate (Hub / Settings / Guide) */
  --accent: #264653;              /* #FFFEFB on #264653 = 9.99:1 */
  --accent-hover: #1D3640;
  --accent-fg: #FFFEFB;
  --accent-text: #1E3A46;         /* 10.29:1 on #E6EFF2 */
  --accent-tint: #E6EFF2;
  --accent-border: #B2CBD4;
  --focus-ring: #264653;

  /* 4-Tier Verification Badges */
  --verify-verified-fg: #185830;
  --verify-verified-bg: #DCEFE2;
  --verify-verified-border: #4D9668;
  --verify-provisional-fg: #7B4C08;
  --verify-provisional-bg: #FBF0D4;
  --verify-provisional-border: #D9A043;
  --verify-conflicting-fg: #6B216E;     /* 8.61:1 on #F6E8F7 — distinct from error red */
  --verify-conflicting-bg: #F6E8F7;
  --verify-conflicting-border: #B97ABC;
  --verify-unverified-fg: #4B5563;
  --verify-unverified-bg: #EEF0F3;
  --verify-unverified-border: #B5BCC4;
}

[data-theme='ivory-dark'] {
  /* Global Brand Accent — Oxford Slate (Dark) */
  --accent: #285363;              /* #FFFEFB on #285363 = 8.30:1 */
  --accent-hover: #33687C;
  --accent-fg: #FFFEFB;
  --accent-text: #89BFD2;         /* 8.27:1 on #1C1F1D */
  --accent-tint: #1C2D33;         /* #9FD0E0 on tint = 8.54:1 */
  --accent-border: #3B6D80;
  --focus-ring: #89BFD2;

  /* 4-Tier Verification Badges (Dark) */
  --verify-verified-fg: #6EE7A0;
  --verify-verified-bg: rgba(34, 197, 94, 0.22);
  --verify-verified-border: rgba(74, 222, 128, 0.65);
  --verify-provisional-fg: #FCD34D;
  --verify-provisional-bg: rgba(245, 158, 11, 0.20);
  --verify-provisional-border: rgba(251, 191, 36, 0.60);
  --verify-conflicting-fg: #E2A6E5;     /* 8.57:1 on #1C1F1D */
  --verify-conflicting-bg: rgba(192, 112, 196, 0.20);
  --verify-conflicting-border: rgba(226, 166, 229, 0.58);
  --verify-unverified-fg: #CBD5E1;
  --verify-unverified-bg: rgba(148, 163, 184, 0.16);
  --verify-unverified-border: rgba(148, 163, 184, 0.45);
}

/* ---- Subtle Per-Subject Accent Overrides (never overwrite semantic status tokens!) ---- */

/* IT3190 — Machine Learning & Data Mining: Analytical Indigo */
[data-subject='it3190'] {
  --accent: #2E4A7D;              /* 8.71:1 */
  --accent-hover: #243B64;
  --accent-text: #263F6B;         /* 8.98:1 on tint */
  --accent-tint: #E8EEF7;
  --accent-border: #B4C4E0;
  --focus-ring: #2E4A7D;
}
[data-theme='ivory-dark'][data-subject='it3190'] {
  --accent: #304F87;              /* 8.03:1 */
  --accent-hover: #3B61A4;
  --accent-text: #95B4EB;         /* 7.92:1 on #1C1F1D */
  --accent-tint: #1D283B;         /* #A9C4F2 = 8.36:1 */
  --accent-border: #4366A1;
  --focus-ring: #95B4EB;
}

/* IT3180 — Software Engineering (CNPM): Editorial Deep Teal */
[data-subject='it3180'] {
  --accent: #1F5E5B;              /* 7.41:1 */
  --accent-hover: #174947;
  --accent-text: #184C4A;         /* 8.37:1 on tint */
  --accent-tint: #E5F1F0;
  --accent-border: #ABD0CE;
  --focus-ring: #1F5E5B;
}
[data-theme='ivory-dark'][data-subject='it3180'] {
  --accent: #22615E;              /* 7.08:1 */
  --accent-hover: #2B7874;
  --accent-text: #7EC7C2;         /* 8.58:1 on #1C1F1D */
  --accent-tint: #1A2F2E;         /* #94D6D1 = 8.59:1 */
  --accent-border: #387B77;
  --focus-ring: #7EC7C2;
}

/* IT3120 — Systems Analysis & Design (PTTKHT): Muted Plum-Slate */
[data-subject='it3120'] {
  --accent: #643B69;              /* 8.78:1 */
  --accent-hover: #4F2E53;
  --accent-text: #542F59;         /* 9.25:1 on tint */
  --accent-tint: #F2EAF3;
  --accent-border: #CFBAD2;
  --focus-ring: #643B69;
}
[data-theme='ivory-dark'][data-subject='it3120'] {
  --accent: #663D6B;              /* 8.52:1 */
  --accent-hover: #7C4B82;
  --accent-text: #CFA0D5;         /* 7.63:1 on #1C1F1D */
  --accent-tint: #2E2030;         /* #DCB4E1 = 8.54:1 */
  --accent-border: #7D5382;
  --focus-ring: #CFA0D5;
}
```

> **Usage Discipline:** Apply `[data-subject]` overrides **only** to active nav pills, primary buttons, left indicator hairlines (`3px`), selected tabs, progress fill bars, and focus rings. **Keep surfaces (`--bg-canvas`, `--bg-surface`, `--bg-subtle`) identical across all 3 subjects** so the app always feels cohesive and calm, and **never** use `--accent` for correctness grading (keep green/red/amber strictly semantic). On `IT3120` pages, differentiate `--verify-conflicting-*` badges via an explicit split-arrows icon (`GitCompareArrows`) + label `Mâu thuẫn nguồn` so Plum-Slate accent never confuses with `CONFLICTING` status.
