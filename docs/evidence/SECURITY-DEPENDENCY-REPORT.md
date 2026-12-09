# Security & Dependency Remediation Report (Wave F3.1 — v1.1.0)

- **Branch:** `release/v1.1.0-integration` (base merge commit `05edfb4`)
- **Date:** 2026-12-09
- **Owner:** `math-remediation`

---

## 1. Production Dependency Audit — Before vs After

### Before (`package.json`: `"zod": "^3.24.4"`, resolved `zod@3.25.76`)
- Command: `npm audit --omit=dev --json`
- Result: **`1` vulnerability (`1 high`, `0 critical`, `0 moderate`, `0 low`)** across `19` prod dependencies (`481` total tree metadata entries).
- Advisory details:
  - **Package:** `zod@3.25.76` (direct runtime dependency)
  - **Advisory ID:** [`GHSA-mrhx-c7xc-m3w5`](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5) (npm source `1243066`)
  - **Severity:** `high` — CVSS **7.5** (`CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H`), **CWE-770**
  - **Title:** *Zod can exhaust memory while validating oversized constrained collections*
  - **Affected range:** `<4.6.6` (latest patched release: `4.6.7`)
  - **Runtime call sites:** `src/core/schemas/content.schema.ts`, `src/core/schemas/backup.schema.ts`, `src/core/engine/packLoader.ts`, `src/storage/backup.ts` (type-only in `src/core/types/content.ts`; none in `scripts/` or `tests/`).

### Action Taken (No `--force`)
1. Ran targeted upgrade: `npm install zod@^4.6.7` (resolved `zod@4.6.7` at root; transitive `wrangler@4.172.0 > miniflare@5.20261207.0 > zod@4.6.6` is already patched).
2. Updated `src/core/schemas/content.schema.ts:31` from Zod v3 `z.string().datetime({ offset: true })` to Zod v4 `z.iso.datetime({ offset: true })` while preserving the existing ISO-8601 regex fallback.
3. Verified all `z.record(key, value)` calls already supply 2 arguments and all validation consumers (`src/core/engine/packLoader.ts`, `src/storage/backup.ts`) already read `.error.issues` (no deprecated `.errors` reads).
4. **Pending 1-line type-signature follow-up (outside Wave F3 file ownership):** `src/core/engine/packLoader.ts:168` uses the removed Zod v3 generic parameter `z.ZodType<PackShardTypeMap[K], z.ZodTypeDef, unknown>` (`tsc --noEmit` reports 3 errors in that file only). Per `#17`/`#18` file-ownership isolation (`packLoader.ts` owned by `cloudflare-pub` during Wave F5), this line was NOT touched here; replace line 168 with:
   ```ts
   [K in PackShardName]: z.ZodType<PackShardTypeMap[K], unknown>;
   ```
   > **Intermediate finding — resolved:** Fixed in commit `887922a` (Wave F5 completion) and verified `npm run typecheck` exit `0` at `c765a27` (`checkpoint-v1.1.0-pre-publication`). For the final Wave P6.2 dependency security audit (including full CVSS/CWE/chain analysis of dev-only `vitest@3.2.7` advisories), see [`SECURITY-FINAL-REPORT.md`](./SECURITY-FINAL-REPORT.md).

### After (`package.json`: `"zod": "^4.6.7"`, resolved `zod@4.6.7`)
- Command: `npm audit --omit=dev --json` → **exit `0`**
- Result: **`0` vulnerabilities** (`0 critical`, `0 high`, `0 moderate`, `0 low`, `0 info`).
- Dependency tree (`npm ls zod`):
  - Root: `zod@4.6.7`
  - Transitive (dev-only): `wrangler@4.172.0 > miniflare@5.20261207.0 > zod@4.6.6`
- Runtime schema/backup unit tests executed on `zod@4.6.7`:
  - `tests/unit/content-integrity.test.ts` — `22/22` PASS
  - `tests/unit/storage.test.ts` — `8/8` PASS
  - `tests/unit/swarm-b-content-regression.test.ts` — `8/8` PASS
  - `tests/unit/utils.test.ts` — `33/33` PASS

---

## 2. Transparent Disclosure — Dev-Only Audit Findings (`npm audit --json`)

Per coordinator decision (`#18`), `vitest@3.2.7` and `@vitest/ui@3.2.7` were **intentionally left unchanged** (dev-only test runner, never bundled into production `dist/` or Cloudflare Workers Static Assets; upgrading requires semver-major jump to `vitest@5.1.2`).

| Package (dev-only) | Severity | Vulnerable Range | Advisories | Fix Available |
| --- | --- | --- | --- | --- |
| `tinypool` | critical | `<=2.1.1` | `GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr` | `vitest@5.1.2` (major) |
| `vitest` | critical | `0.0.95 - 4.1.10` | `GHSA-82fw-gwwq-j7x9` + transitive `tinypool`, `@vitest/mocker`, `@vitest/ui` | `vitest@5.1.2` (major) |
| `@vitest/mocker` | moderate | `<=4.1.11` | `GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8` | `vitest@5.1.2` (major) |
| `@vitest/ui` | moderate | `2.1.0-beta.1 - 4.1.10` | transitive `vitest` | `@vitest/ui@5.1.2` (major) |

Total full-tree (`prod + dev`) audit count: **`4` (`2 critical`, `0 high`, `2 moderate`, `0 low`)** — all strictly confined to local `devDependencies`.

---

## 3. Content Pack PII & Secret Hygiene Validator Hardening

Extended `scripts/validate-content.mjs` (consolidating Wave F6 `#13` rules under a single owner, keeping zero external runtime dependencies):
- `PII_STUDENT_ID`: standalone non-`YYYYMMDD` 8-digit HUST-style student IDs (`2000xxxx`–`2026xxxx`) in addition to the existing `PII_STUDENT_ID_LIST` (`>=3` consecutive).
- `PII_PHONE_VN`: Vietnamese mobile/subscriber phone patterns (`0[35789]...` / `+84...`).
- `PII_LMS_TOKEN`: StuDocu downloader watermark token (`lOMoARcPSD`) and Moodle `attempt=<id>&cmid=<id>` / `sesskey=<token>` URL query strings.
- `LOCAL_PATH_LEAK`: local paths (`/Users/`, `/home/<user>/`, `<drive>:\Users\`) and raw read-only source folder prefixes (`CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`) outside the inventory `materials.json*.relativePath` field.
- Cleaned the 1 existing raw source folder mention in `public/packs/it3120/questions.json` (`it3120-q-ck242k5-008.answerProvenance.verificationNotes`).
- Verified `npm run validate:content` → **`PASS — 0 error(s), 0 warning(s)`** across all 3 subjects (`1,607` questions, `42` exams, `44` lessons, `245` flashcards, `7` cheat sheets, `141` materials).
