# Technical Remediation Report (Wave F3 — v1.1.0)

- **Branch:** `release/v1.1.0-integration` (base merge commit `05edfb4`)
- **Date:** 2026-12-09
- **Scope:** Wave F3.1 (Dependency Security), Wave F3.2 (Global Math / LaTeX Rendering), Wave F3.3 (Learner-Facing Text & Metadata Hygiene), plus consolidated content-pack math & PII validation.
- **Companion reports:** `docs/evidence/SECURITY-DEPENDENCY-REPORT.md`, `docs/evidence/MATH-RENDERING-AUDIT.md`.

---

## 1. Summary of Changes by Area

### F3.1 — Dependency Security
- Upgraded `zod` from `^3.24.4` (`3.25.76`) to `^4.6.7` (`4.6.7`) via `npm install zod@^4.6.7` (no `--force`), clearing `GHSA-mrhx-c7xc-m3w5` (`high`, CVSS 7.5, CWE-770). Production audit (`npm audit --omit=dev --json`) is now **`0 vulnerabilities`**.
- Updated `IsoDateTimeSchema` in `src/core/schemas/content.schema.ts:31` to `z.iso.datetime({ offset: true })` (keeping ISO-8601 regex fallback).
- Preserved dev-only `vitest@3.2.7` / `@vitest/ui@3.2.7` untouched per coordinator directive (`#18`) with full disclosure in `SECURITY-DEPENDENCY-REPORT.md`.

### F3.2 — Global Math / LaTeX Rendering
- Extended `src/components/MathText.tsx` (single shared renderer; no duplicate KaTeX pipelines):
  - Added standalone single-line `\[...\]` display block handling in `parseBlocks()`.
  - Exported `wrapDisplayLatex(latex)` (normalizing bare, `$...$`, `$$...$$`, and `\[...\]` into `$$...$$`).
  - Exported `isMathDefinitionSymbol(symbol)` and `wrapMathSymbol(symbol, 'formula-variable' | 'definition-symbol')`, wrapping structured math symbols while strictly keeping IT3120 UML notation chips (`32/32`), code escapes, file paths, plain acronyms, and Vietnamese prose outside `\text{...}` verbatim.
- Updated `src/features/knowledge/LessonDetailPage.tsx` to reuse `wrapDisplayLatex` & `wrapMathSymbol` (`v.symbol`, `def.symbol`) and wrapped `def.term`, `formula.name` (fixes 2 live IT3180 `$k$`/`$n$` leaks), and `v.unit` in `<MathText inline />`.
- Updated `src/features/knowledge/KnowledgePage.tsx` to wrap `lesson.summary` and `def.term` in `<MathText inline />`.
- Updated `src/features/cheatsheet/CheatSheetPage.tsx` (preserving Wave F2 chapter `<select>` counts) to reuse `wrapDisplayLatex` from `MathText.tsx` and wrap `entry.title` and `tableData.caption` in `<MathText inline />`.
- Updated `src/features/practice/QuestionCard.tsx` (preserving Wave F2 verification verdict labels) to wrap `tableData.title` and `sharedContext.title` in `<MathText inline />`.
- Applied minimal, targeted JSON patches (0 changes to `correctOptionIds`, `verificationStatus`, `manifest.json` counts, or `scripts/build_*.py`):
  - `public/packs/it3190/lessons.json`: `D = {x_i}` → `D = \{x_i\}` (`it3190-les-01-ml-intro-overfitting`); `F_{k-1} × F_{k-1}` → `$F_{k-1} \times F_{k-1}$` (`it3190-les-14-association-rules-apriori` summary).
  - `public/packs/it3190/chapters.json`: `F_{k-1} × F_{k-1}` → `$F_{k-1} \times F_{k-1}$` (`it3190-tp-apriori-cars` summary).
  - `public/packs/it3190/cheatsheets.json`: `Sinh C_k từ F_{k-1} (Join + Prune)` → `Sinh $C_k$ từ $F_{k-1}$ (Join + Prune)` (`it3190-cs-m-50` title).
  - `public/packs/it3190/questions.json`: removed stray `;\quad ` outside `$...$` in `8` `calculationSteps[]` entries across `5` questions (`it3190-q-ck211-018` [1–3], `it3190-q-gk261-002` [0], `it3190-q-gk261-024` [0, 2], `it3190-q-gk261-034` [2], `it3190-q-gen-009` [0]).
  - `public/packs/it3180/lessons.json`: backticked `` `\ge 11` `` → `$\ge 11$` (`it3180-les-16-blackbox-maintenance` `examples[0].analysis`).
  - `public/packs/it3120/questions.json`: fixed truncated mid-LaTeX unbalanced `$` in `it3120-q-gen-003.explanation.correctReasoning`.

### F3.3 — Learner-Facing Text & Metadata Hygiene
- Hardened `sanitizeStudentText()` in `src/core/utils/studentText.ts` (preserving Wave F2 `VERIFICATION_LABELS` and `UNCERTAIN_VERIFICATION_COPY` verbatim):
  - Added `maskProtectedMathAndFences()` so fenced code blocks, `$$...$$`, and Pandoc-valid `$...$` spans are never altered during prose sanitization.
  - Added stripping for `verify_math*.py`, literal private-use Unicode escapes (`\uf116`), and internal `it31xx-mat-###` / `it31xx-q-*` identifiers in prose while preserving slide titles and page references.
- Cleaned pack-level internal metadata artifacts:
  - `public/packs/it3180/questions.json`: cleaned `28` literal `\uf116` glyph escapes (`it3180-q-m72v11-001..009`), `1` raw `HOLD_PRIVACY` parenthetical (`it3180-q-m72v11-001`), and `1` internal `integrator Wave B5` workflow note (`it3180-q-lms-172`).
  - `public/packs/it3180/exams.json`: rewrote internal `HOLD_PRIVACY` / `publicationStatus` jargon and raw internal IDs in `it3180-exam-20211-final` (`gradingNote`, `missingQuestionNotes[]`) into calm Vietnamese learner copy.
  - `public/packs/it3120/questions.json`: removed raw source directory reference (`PTTKHT IT3120/`) and internal agent handles from `it3120-q-ck242k5-008.answerProvenance.verificationNotes`.
- Confirmed `0` user-visible stale `v1.0` strings in `src/pages|app|features|components/` and `index.html` (`package.json` `version: "1.0.0"` and `CONTENT_SCHEMA_VERSION = '1.0.0'` left intact per coordinator direction).
- Confirmed raw `question.id` in JSX is exposed only inside intentional bug-reporting / explicit "Mã câu hỏi" rows (`PracticePage.tsx:1588`, `IssueReportModal.tsx:312`).

### Validation & Regression Guardrails
- Extended `scripts/validate-content.mjs` (zero dependencies) with both F3.2 math hygiene checks and consolidated Wave F6 PII/path leak checks (`PII_STUDENT_ID`, `PII_PHONE_VN`, `PII_LMS_TOKEN`, `LOCAL_PATH_LEAK`).
- Added `tests/unit/math-rendering.test.tsx` (`10` regression tests covering KaTeX parity, PO IT3190 repros, `D = \{x_i\}`, all `125` formula variable symbols, all `26` IT3190 definition symbols, all `32` IT3120 UML definition symbols preserved verbatim, shell prompts/code/currency/paths/`\newline`/pipe tables, patched question texts, and `sanitizeStudentText`).

---

## 2. Verification Matrix & Follow-Ups

| Check | Outcome | Notes |
| --- | --- | --- |
| `npm audit --omit=dev --json` | PASS (`0` vulns) | `zod@4.6.7` clears `GHSA-mrhx-c7xc-m3w5` |
| `npm run validate:content` | PASS (`0` err, `0` warn) | All `1,607` Qs, `42` exams, `44` lessons, `245` cards, `7` sheets, `141` mats |
| `npx vitest run tests/unit/math-rendering.test.tsx` | PASS (`10/10`) | All F3.2 & F3.3 regression checks |
| Full-pack Node KaTeX sweep (`throwOnError: true`) | PASS (`0` err) | `109` `.latex` + `31` `$$` + `5,415` `$` + `125` `var.symbol` + `26` IT3190 `def.symbol` |
| Targeted unit suites on `zod@4.6.7` | PASS (`71/71`) | `swarm-b-content-regression` (8), `content-integrity` (22), `storage` (8), `utils` (33) |
| Targeted ESLint on F3 edited files | `0` errors | 3 pre-existing-pattern `react-refresh/only-export-components` warnings for helper exports in `src/components/MathText.tsx` |
| `npx tsc --noEmit` | 3 errors in `packLoader.ts` only | **`0` errors in all F3-owned files.** Unowned `src/core/engine/packLoader.ts:168` needs Zod v4 signature update (`z.ZodType<PackShardTypeMap[K], unknown>`). |

**Cross-worker follow-ups flagged to coordinator (not edited to honor strict file ownership):**
1. `src/core/engine/packLoader.ts:168` (owned by `cloudflare-pub` in `#17`): change `z.ZodType<PackShardTypeMap[K], z.ZodTypeDef, unknown>` → `z.ZodType<PackShardTypeMap[K], unknown>` for Zod v4 compatibility.
2. `tests/unit/components.test.tsx:115` (pre-existing test asserting v1.0 `StatusBadge` copy `'Tạm thời'` / `'Nguồn mâu thuẫn'` / `'Chưa xác minh'`): update to match Wave F2's approved Vietnamese labels (`'Đáp án tham khảo'`, `'Đáp án còn mâu thuẫn'`, `'Chưa đủ dữ kiện'`).

> **Intermediate findings — both resolved before `checkpoint-v1.1.0-pre-publication` (`c765a27`):**
> - Item 1 (`src/core/engine/packLoader.ts:168` `ZodTypeDef`) was fixed in commit `887922a`; subsequent integrated `npm run typecheck` passed with **`0` TS errors**.
> - Item 2 (`tests/unit/components.test.tsx:115` badge label assertions) was fixed in commit `3975dfe`; subsequent full `npm run test` passed with **`10/10` files, `139/139` tests**.
> - For the final Wave P6.2 dependency security audit (prod `0` vulns + detailed dev-only `vitest@3.2.7` risk assessment), see [`SECURITY-FINAL-REPORT.md`](./SECURITY-FINAL-REPORT.md).
