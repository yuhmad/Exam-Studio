# Global Math / LaTeX Rendering Audit (Wave F3.2 — v1.1.0)

- **Branch:** `release/v1.1.0-integration` (base merge commit `05edfb4`)
- **Date:** 2026-12-09
- **Renderer:** Single unified `src/components/MathText.tsx` (`katex@0.19.1`, `throwOnError: false`, `trust: false`, `strict: false`). No duplicate math renderer was introduced.

---

## 1. Product Owner Repro Areas (IT3190)

App routing uses `BrowserRouter` (no hash segment). Both reported broken symbol tables live in lesson **`it3190-les-01-ml-intro-overfitting`** (`it3190-ch-01`):

- **Route URL:** `/subject/it3190/knowledge/it3190-les-01-ml-intro-overfitting` (anchor `#sec-formulas`)
  1. **Điều kiện quá khớp của giả thuyết h so với g** (`card-1`) — `variables[].symbol`: `h, g`, `\operatorname{error}_{\text{train}}`, `\operatorname{error}_{\text{test}}`.
  2. **Nguyên lý điều chuẩn tổng quát (Regularized Objective)** (`card-2`) — `variables[].symbol`: `\mathcal{L}_{\text{train}}(w)`, `\Omega(w)`, `\lambda \ge 0`.
- **Bonus catch in the same lesson:** `definitions[].symbol` stored `D = {x_i}` without escaped braces (`\{ \}`), which KaTeX silently treats as grouping delimiters (`D = x_i`). Escaped to `D = \{x_i\}` so visible set braces are rendered accurately.

---

## 2. Root Causes Identified

1. **RC-1 (Primary — `src/features/knowledge/LessonDetailPage.tsx:718, 802`):** Structured symbol fields `formula.variables[].symbol` (`125/125` undelimited pure LaTeX across IT3190/IT3180/IT3120) and `definition.symbol` (`26/26` undelimited pure math in IT3190) were passed directly to `<MathText text={...} inline />` without `$...$` delimiters (unlike `formula.latex`, which called `wrapDisplayLatex()`). Because `MathText` intentionally requires explicit delimiters, KaTeX never invoked on those table cells.
   - **Critical UML safety constraint:** All `32/32` `definition.symbol` entries in IT3120 are plain-text UML notation chips (e.g. `<<stereotype>>`, `{nhãn = giá trị}`, `[guard]`, `Con ──▷ Cha (nét liền, tam giác rỗng)`, `+ rútTiền(sốTiền : double) : boolean`). Blindly wrapping every `definition.symbol` would corrupt IT3120 UML badges.
2. **RC-2 (Unwrapped JSX heading/label slots):**
   - `src/features/knowledge/LessonDetailPage.tsx:784` (`formula.name`) — rendered raw text, leaking valid `$k$` and `$n$` on 2 IT3180 lessons (`it3180-les-15-testing-whitebox-sqa`, `it3180-les-16-blackbox-maintenance`).
   - `src/features/knowledge/LessonDetailPage.tsx:715, 807` (`def.term`, `v.unit`) — hardened with `<MathText inline />`.
   - `src/features/cheatsheet/CheatSheetPage.tsx` (`entry.title`, `tableData.caption`) — wrapped with `<MathText inline />` (covers `it3190-cs-m-50`: `Sinh $C_k$ từ $F_{k-1}$ (Join + Prune)`).
   - `src/features/knowledge/KnowledgePage.tsx:635, 646` (`lesson.summary`, `def.term`) — wrapped with `<MathText inline />` (covers `it3190-les-14-association-rules-apriori` summary).
   - `src/features/practice/QuestionCard.tsx:223, 863` (`tableData.title`, `sharedContext.title`) — hardened with `<MathText inline />`.
   - All other learner surfaces containing math (`PracticePage`, `OriginalExamDetailPage`, `MockExamRunnerPage` via shared `QuestionCard`; hints at `PracticePage:3091` & `OriginalExamDetailPage:1038`; `FlashcardsPage`; `MistakesPage`; `BookmarksPage`; Lesson self-check) already used `MathText`.
3. **RC-3 (Duplicated `wrapDisplayLatex` gap):** Local copies in `LessonDetailPage.tsx` and `CheatSheetPage.tsx` returned `\[...\]` strings unchanged even though `MathText.tsx` previously parsed only `$...$` and `$$...$$`. Consolidated into exported helpers in `src/components/MathText.tsx` (`wrapDisplayLatex`, `isMathDefinitionSymbol`, `wrapMathSymbol`) plus standalone single-line `\[...\]` block support in `parseBlocks()`.
4. **RC-4 (Targeted source pack authoring defects):**

| Surface / Field | IT3190 | IT3180 | IT3120 | Defect & Fix Applied |
| --- | ---: | ---: | ---: | --- |
| `lessons[].formulas[].variables[].symbol` | 84 (48 `\` cmd) | 33 (15 `\` cmd) | 8 (3 `\` cmd) | `125` undelimited pure LaTeX symbols → `wrapMathSymbol(v.symbol, 'formula-variable')` |
| `lessons[].definitions[].symbol` | 26 (15 `\` cmd) | 0 | 32* | `26` IT3190 math symbols → guarded `wrapMathSymbol(def.symbol, 'definition-symbol')` (`D = {x_i}` → `D = \{x_i\}`); *`32` IT3120 UML badges preserved verbatim |
| `lessons[].formulas[].name` | 0 | 2 | 0 | Missing `<MathText inline />` for `$k$` / `$n$` → wrapped in `LessonDetailPage.tsx` |
| `lessons[].examples[].analysis` | 0 | 1 | 0 | Backticked `` `\ge 11` `` (`it3180-les-16-blackbox-maintenance` `examples[0]`) → `$\ge 11$` |
| `questions[].explanation.calculationSteps[]` | 8 (5 Qs) | 0 | 0 | Stray `;\quad ` outside `$...$` (`it3190-q-ck211-018` [1–3], `gk261-002` [0], `gk261-024` [0, 2], `gk261-034` [2], `gen-009` [0]) → `; ` |
| `questions[].explanation.correctReasoning` | 0 | 0 | 1 | Truncated unbalanced `$` in `it3120-q-gen-003` (`$\text{NPV} = \sum \tex...`) → complete formula closed before `...` |
| `chapters[].topics[].summary` / `cheatsheets[].entries[].title` / `lessons[].summary` | 3 (1+1+1) | 0 | 0 | Bare `F_{k-1}` / `C_k` (`it3190-tp-apriori-cars`, `it3190-cs-m-50`, `it3190-les-14-association-rules-apriori`) → delimited + `<MathText inline />` |

---

## 3. Non-Math Syntax Explicitly Preserved Verbatim

- `32/32` IT3120 UML `definitions[].symbol` entries (`<<stereotype>>`, `[guard]`, `{nhãn = giá trị}`, box-drawing connectors, visibility prefixes, plain acronyms `UCP`/`DAM`).
- IT3180 shell command prompts (`$ git push origin [branch]`, `$ git status`, `$ git clone ...`, `$ git merge [branch]`).
- Currency literals (`$10`, `$10-$20`) and escaped dollar signs (`\$`).
- Fenced code blocks, inline backticked code containing backslashes/paths (e.g. `const p = "\frac{1}{2}";`, `C:\project\src\app.ts`), and `it3120-q-m20v11-026` meta-note quoting `'\newline'`.
- Markdown pipe tables containing conditional probability bars inside inline math (e.g. `| $P(A|B)$ | ... |`).

---

## 4. Automated Verification Completed in Wave F3

- **Full-pack KaTeX strict compilation (`katex@0.19.1`, `throwOnError: true, strict: false`):**
  - `109` `.latex` display fields
  - `31` `$$...$$` display math spans
  - `5,415` `$...$` inline math spans (`+6` newly delimited from `5,409` baseline)
  - `125` `formulas[].variables[].symbol` entries
  - `26` IT3190 `definitions[].symbol` entries
  - **Result:** **`0` KaTeX parse/render errors** across all 27 pack JSON shards.
- **Static content pack validator (`npm run validate:content`):**
  - Added `RAW_LATEX_OUTSIDE_MATH`, `UNBALANCED_MATH_DELIMITER`, `MATH_CONTROL_CHAR`, `LITERAL_GLYPH_ESCAPE`, `LATEX_WRAPPED_IN_BACKTICKS`, `NON_MATH_FORMULA_SYMBOL`, and `UNESCAPED_SYMBOL_BRACE` checks to `scripts/validate-content.mjs`.
  - **Result:** **`PASS — 0 error(s), 0 warning(s)`**.
- **Vitest regression suite (`npx vitest run tests/unit/math-rendering.test.tsx`):**
  - **`10/10` PASS** (`wrapDisplayLatex` & `\[...\]`/`$$...$$`/`$...$` parity, both PO IT3190 repro formulas, `D = \{x_i\}` visible curly braces, all `125/125` formula variable symbols, all `26/26` IT3190 definition symbols, all `32/32` IT3120 UML definition symbols preserved verbatim, shell prompts/code/currency/paths/`\newline`/pipe table preservation, patched IT3190 `calculationSteps` & IT3120 `gen-003`, `sanitizeStudentText` math preservation).

---

## 5. Before / After Evidence & Phase 4 Live DOM Scan

### BEFORE Snapshot (captured by `qa-release` at `05edfb4`, pre-F3)
- Route: `/subject/it3190/knowledge/it3190-les-01-ml-intro-overfitting`
- DOM baseline: `docs/evidence/screenshots-v11/before/before-math-dom.json` — `66` `.katex`, `0` `.katex-error`, **`5` raw-LaTeX plain-text hits** in `#sec-formulas` (`\operatorname{error}_{\text{train}}`, `\operatorname{error}_{\text{test}}`, `\mathcal{L}_{\text{train}}(w)`, `\Omega(w)`, `\lambda \ge 0`).
- Screenshots:
  - `docs/evidence/screenshots-v11/before/before-math-overfitting-1440-light.png` (`1440×900`, Light)
  - `docs/evidence/screenshots-v11/before/before-math-regularized-1440-light.png` (`1440×900`, Light)
  - `docs/evidence/screenshots-v11/before/before-math-symbols-1440-dark.png` (`1440×900`, Dark)
  - `docs/evidence/screenshots-v11/before/before-math-symbols-390-light.png` (`390×844`, Light)

### AFTER Live Playwright DOM Scan & Screenshots *(VERIFIED — Wave F3.4/F4 `qa-release`, `2026-12-09T11:43Z`)*

- **Engine & target:** Headless Chromium (`/Applications/Google Chrome.app` `159.0.8154.59`, Playwright `1.65.2`) against freshly built production `dist/` served on strict static server `http://127.0.0.1:4177` (zero dev middleware). Raw JSON saved to `docs/evidence/screenshots-v11/after/after-math-dom.json`.
- **Headline totals (`88` live pages/views scanned across all 3 subjects):**
  - Rendered KaTeX spans (`.katex`): **`2,811`**
  - KaTeX parse errors (`.katex-error`): **`0`**
  - KaTeX error fallback color spans (`#cc0000` / `rgb(204, 0, 0)`): **`0`**
  - Raw LaTeX command leaks outside `.katex` / `.katex-mathml` / `annotation` / `code` / `pre`: **`0`**
  - Unbalanced unescaped `$` delimiters in visible prose: **`0`**
  - Console / uncaught page / HTTP `>= 400` asset errors: **`0`**

| Surface | Views Scanned | `.katex` Nodes | `.katex-error` | `#cc0000` Fallback | Raw LaTeX Leaks | Unbalanced `$` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lessons (all 3 subjects, 100% coverage) | `44` | `1,748` | `0` | `0` | `0` | `0` |
| Knowledge index (all chapters expanded) | `3` | `1` | `0` | `0` | `0` | `0` |
| Cheat Sheets (all groups expanded) | `3` | `223` | `0` | `0` | `0` | `0` |
| Practice (patched + math-heavy sampled, hints + explanations open) | `29` | `375` | `0` | `0` | `0` | `0` |
| Flashcards (flipped back face) | `3` | `9` | `0` | `0` | `0` | `0` |
| Original Exams (full-paper view, 1/subject) | `3` | `36` | `0` | `0` | `0` | `0` |
| Mock Exam post-submit review (`IT3190`) | `1` | `361` | `0` | `0` | `0` | `0` |
| Mistake Notebook (`IT3190`, seeded) | `1` | `52` | `0` | `0` | `0` | `0` |
| Bookmarks (`IT3190`, seeded) | `1` | `6` | `0` | `0` | `0` | `0` |
| **Total** | **`88`** | **`2,811`** | **`0`** | **`0`** | **`0`** | **`0`** |

- **PO Repro Lesson (`/subject/it3190/knowledge/it3190-les-01-ml-intro-overfitting`):**
  - Rendered `.katex` count: **`66 → 76`** (`+10` newly typeset symbol cells; `16` inside `#sec-formulas`; `0` `.katex-error`).
  - Raw plain-text LaTeX hits inside `#sec-formulas`: **`5 → 0`** (and `5 → 0` across entire `main`).
  - All 5 PO-reported tokens verified inside `.katex annotation` (NOT plain text):
    - `\operatorname{error}_{\text{train}}`: **`true`**
    - `\operatorname{error}_{\text{test}}`: **`true`**
    - `\mathcal{L}_{\text{train}}(w)`: **`true`**
    - `\Omega(w)`: **`true`**
    - `\lambda \ge 0`: **`true`**
  - Escaped set braces `D = \{x_i\}` verified inside `.katex-html`: **`true`** (literal visible `{` and `}`, `"D={xi}"`).
  - Targeted patched Practice items scanned with hints & solutions opened (`it3190-q-ck211-018`, `it3190-q-gk261-002`, `it3190-q-gk261-024`, `it3190-q-gk261-034`, `it3190-q-gen-009`, `it3120-q-gen-003`, `it3120-q-m20v11-026`) + IT3180 `les-15`/`les-16`: **`0`** raw leaks, **`0`** unbalanced `$`.
- **Non-Math Preservation Verified Live:**
  - **IT3120 UML `definitions[].symbol`:** **`32 / 32`** preserved verbatim (present in `#sec-definitions` text, **`0`** mangled/wrapped inside `.katex`).
  - **IT3180 shell prompt spot-check (`it3180-q-lms-356`):** `"Mô tả phù hợp cho câu lệnh: $ git branch dev?"` rendered verbatim (`katexCountInStem: 0`, `katexErrors: 0`).
  - *(Note: `after-math-dom.json`'s lesson-only shell counter reads `0` because `$ git` prompts reside in `public/packs/it3180/questions.json`, subsequently verified live via `it3180-q-lms-356`.)*
- **Mobile Horizontal Scroll Safety (`it3190-les-01-ml-intro-overfitting`):**
  - `390×844`: `pageOverflowPx = 0`; all `3` `#sec-formulas .table-scroll` containers carry `overflow-x: auto` and fit cleanly (`clientWidth = 304px`, `scrollWidth = 304px`).
  - `375×667`: `pageOverflowPx = 0`; all `3` `#sec-formulas .table-scroll` containers carry `overflow-x: auto` and fit cleanly (`clientWidth = 289px`, `scrollWidth = 289px`).
- **Before vs After Screenshots & Pixel Diff (`docs/evidence/screenshots-v11/`):**

| Screenshot Pair (Before → After) | Size (px) | After Bytes | After SHA-256 (12) | Changed Pixels (`Δ > 8`) | Mean Abs Luma Diff | Status |
| --- | :---: | ---: | :---: | ---: | ---: | :---: |
| `before-math-overfitting-1440-light.png` → `after-math-overfitting-1440-light.png` | `1440×900` | `151,874` | `faa501495358` | `1.87%` | `2.09` | **PASS** *(visually spot-checked)* |
| `before-math-regularized-1440-light.png` → `after-math-regularized-1440-light.png` | `1440×900` | `187,326` | `f17125b7fb14` | `0.96%` | `1.06` | **PASS** |
| `before-math-symbols-1440-dark.png` → `after-math-symbols-1440-dark.png` | `1440×900` | `156,246` | `af75422be457` | `1.87%` | `2.05` | **PASS** |
| `before-math-symbols-390-light.png` → `after-math-symbols-390-light.png` | `390×844` | `63,619` | `f595ff30a62f` | `29.05%` | `12.39` | **PASS** *(compact KaTeX reduced vertical wrap)* |
| `after/after-math-it3120-uml-1440-light.png` (`it3120-les-07-class-relationships-ad`) | `1440×900` | `213,938` | `161a61106cfe` | — | — | **PASS** *(UML chips verbatim)* |

- [x] Live DOM raw-LaTeX scan summary (`0` `.katex-error`, `0` `#cc0000` fallback, `0` leaked raw LaTeX text nodes across `88` views / `2,811` `.katex` spans)
- [x] `docs/evidence/screenshots-v11/after/after-math-overfitting-1440-light.png`
- [x] `docs/evidence/screenshots-v11/after/after-math-regularized-1440-light.png`
- [x] `docs/evidence/screenshots-v11/after/after-math-symbols-1440-dark.png`
- [x] `docs/evidence/screenshots-v11/after/after-math-symbols-390-light.png`
- [x] `docs/evidence/screenshots-v11/after/after-math-it3120-uml-1440-light.png`
- [x] Confirmation of horizontal scroll safety on `#sec-formulas .table-scroll` at `390×844` (`304/304px`) and `375×667` (`289/289px`) with `0px` page overflow
