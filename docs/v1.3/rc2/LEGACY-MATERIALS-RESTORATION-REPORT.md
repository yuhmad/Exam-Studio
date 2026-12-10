# Exam Studio v1.3.0 RC2 — Legacy Materials Restoration Report (Wave R1)

- **Worker:** `legacy-materials`
- **Branch / Base HEAD:** `feature/oop-expansion` (`f29ef86218d8cd5d86ed6aca0a2d87869e165897`)
- **Date:** 2026-12-10
- **Status:** **PASS (Local Staging 139/139 Verified; Live Preview HTTP Verification Pending Wave R9 Redeploy)**
- **Machine-Readable Verification Ledger:** `docs/v1.3/rc2/LEGACY-PDF-VERIFICATION-RESULTS.json`

---

## 1. Executive Summary

All **139/139** approved baseline PDFs across the 3 legacy subjects (`IT3190`, `IT3180`, `IT3120`) have been restored into `dist/materials/` with **100% byte-for-byte SHA-256 parity** against the v1.2.0 production build (`139/139` matches), **0 missing files**, **0 corrupted headers**, **0 files exceeding 25 MiB**, and **0 unapproved/restricted files staged**.

| Metric | RC1 Preview (Broken) | v1.2.0 Production (`main`) | RC2 Local Restored (`dist/`) | Cloudflare Free Limit |
| --- | ---: | ---: | ---: | ---: |
| Total static assets in `dist/` | `740` | `870` | **`879`** (`740` RC1 + `139` PDFs) | `20,000` (4.4%) |
| Total `dist/` size | `45.48 MiB` | `277.16 MiB` | **`280.05 MiB`** | — |
| Staged approved baseline PDFs | **`0` / `139`** | `139` / `139` | **`139` / `139`** | — |
| Staged PDF total size | `0.00 MiB` | `234.57 MiB` | **`234.57 MiB`** (`245,969,066 B`) | — |
| Largest single asset | `5.73 MiB` (`packs/it3180/questions.json`) | `17.79 MiB` (`it3180-mat-064`) | **`17.79 MiB`** (`it3180-mat-064`) | `25.00 MiB` |
| Unapproved / `LOCAL_ONLY` / `DUPLICATE_ALIAS` staged | `0` | `0` | **`0`** | `0` (strict) |

---

## 2. Root Cause Analysis (R1.2)

RC1 preview (`exam-studio-oop-preview`) shipped `740` files (`45.48 MiB`, `0` staged PDFs) instead of `879` files (`280.05 MiB`, `139` staged baseline PDFs) due to **four compounding causes**:

1. **Staging script was not invoked after `vite build` (`emptyOutDir: true`) during RC1 build & preview deploy:**
   - `vite.config.ts` sets `build.emptyOutDir = true`, wiping `dist/` on every `npm run build`.
   - `package.json` had no `stage:materials` or `build:with-materials` script coupling build + staging + verification.
   - RC1 preview deployed the bare `vite build` output (`740` files, `45.48 MiB`), leaving `dist/materials/` absent (`0` PDFs).
2. **Git worktree isolation vs. main repository root (`.sanitized-materials/` and raw sources live outside the worktree):**
   - RC1 was built inside an isolated Git worktree (`oop_expansion_it3100`), whereas gitignored raw subject folders and `.sanitized-materials/` (25 verified legacy derivatives + `remediation-index.json`) reside in the main repository root.
   - `scripts/stage-static-materials.mjs` resolved both raw sources and `.sanitized-materials/` strictly against `process.cwd()` with no `git rev-parse --git-common-dir` discovery and no `--source-root` / `--sanitized-root` configuration.
3. **PO reorganized raw subject directories under `Subjects/`:**
   - In the main repository root, the PO moved `CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`, and `OOP IT3100/` into `<main-repo>/Subjects/<folder>`.
   - `docs/content/PUBLICATION-MANIFEST.json` retains stable relative paths (`ML&DM IT3190/Slide/L0-intro.pdf`, etc.), while the previous `resolveReadOnlySource()` only checked `<cwd>/<folder>` directly and rejected any nested `Subjects/` layout.
4. **Hygiene gate blind spot (`check-dist-hygiene.mjs`):**
   - RC1 ran `node scripts/check-dist-hygiene.mjs --dir dist --json` **without** `--allow-approved-materials`, which explicitly treats `0` PDFs as passing (`approvedPdfs=0`).
   - Even with `--allow-approved-materials`, `scripts/check-dist-hygiene.mjs` previously checked `dist/` against `PUBLIC-ASSET-MANIFEST.json` but did **not** enforce reverse completeness against `docs/content/PUBLICATION-MANIFEST.json` (that 100% of `APPROVED_PUBLIC` / `APPROVED_OPEN_LICENSE` rows exist in `dist/materials/`).
5. **Missing `VITE_MATERIALS_BASE_URL="/"` at Vite build time (caught during Wave R9.3 live PDF.js UI smoke):**
   - `src/core/engine/packLoader.ts` (`readDefaultEnv()` / `resolveMaterialAccess()`) reads `import.meta.env.VITE_MATERIALS_BASE_URL` (compile-time injected by Vite) and intentionally fails closed to `MATERIALS_HOST_NOT_CONFIGURED` (`"Tài liệu chưa mở trực tuyến"`) when it is empty.
   - Because `build:with-materials` initially called `npm run build` without `VITE_ENABLE_LOCAL_MATERIALS=false VITE_MATERIALS_BASE_URL=/`, all `176/176` staged PDFs returned HTTP `200`/`206` directly on Cloudflare while the browser UI blocked PDF.js from fetching them.
   - Fixed by setting `VITE_ENABLE_LOCAL_MATERIALS=false VITE_MATERIALS_BASE_URL=/` directly in `package.json`'s `build:with-materials` script AND adding a fail-closed bundle guard in `scripts/check-dist-hygiene.mjs` under `--allow-approved-materials` that inspects the built `dist/assets/*.js` chunk containing `MATERIALS_HOST_NOT_CONFIGURED` to assert `VITE_MATERIALS_BASE_URL` is injected as a non-empty safe path/URL and `VITE_ENABLE_LOCAL_MATERIALS` is not `"true"`.

---

## 3. Implementation Summary (R1.3)

### 3.1 `scripts/lib/material-roots.mjs` (new, pure Node ESM, zero hard-coded user paths)
- Automatic Git worktree root discovery via `git rev-parse --git-common-dir` (resolving `<worktree>` and `<main-repo>`).
- Configuration precedence:
  - Raw source roots: CLI `--source-root` > env `EXAM_STUDIO_SOURCE_ROOT` > auto-discovered `[<worktree>, <main-repo>]`.
  - Sanitized derivative roots: CLI `--sanitized-root` > env `EXAM_STUDIO_SANITIZED_ROOT` > auto-discovered `[<worktree>/.sanitized-materials, <main-repo>/.sanitized-materials]` (**worktree takes priority** so newly generated IT3100 derivatives in `<worktree>/.sanitized-materials/it3100/` resolve ahead of main repo while all 25 legacy derivatives in `<main-repo>/.sanitized-materials/` resolve seamlessly).
  - Explicit CLI/env overrides disable auto-fallback so negative fail-closed tests and isolated CI runs never leak across roots.
- Resolves raw materials under **both** `<sourceRoot>/Subjects/<subjectDir>/...` (preferred) and `<sourceRoot>/<subjectDir>/...` (legacy flat layout), accepting manifest `relativePath` with or without a leading `Subjects/` prefix — **zero mutations to the 141 baseline rows in `docs/content/PUBLICATION-MANIFEST.json`**.
- Full macOS APFS Unicode NFD/NFC normalization (`findChildNoSymlink`) with strict `realpathSync` confinement and symlink rejection.
- Auto-discovers `remediation-index.json` across sanitized roots (main repo loaded first, worktree overrides).

### 3.2 `scripts/stage-static-materials.mjs`
- Integrated `scripts/lib/material-roots.mjs`; added `--source-root`, `--sanitized-root`, and multi-value `--subject it3190,it3180,it3120` support.
- Always prefers approved sanitized/redacted/optimized/converted derivatives over raw sources (never falls back to raw unredacted files).
- Supports future approved OOP (`it3100`) derivatives automatically (`optimized_derivative`, `image_pdf_derivative`, `sanitized_derivative`, `redacted_derivative`, nested `.sanitized-materials/it3100/*.pdf`).
- **Strict fail-closed enforcement:** exits non-zero if ANY `APPROVED_PUBLIC` / `APPROVED_OPEN_LICENSE` entry has an unsafe `piiStatus`, is a non-PDF without a PDF derivative, is missing from disk, fails `%PDF-` magic header check, exceeds `25 MiB`, fails SHA-256 verification, or diverges from its declared `r2ObjectKey`. Error output prints exact missing `materialId` and safe logical searched locations (`<worktree>`, `<main-repo>`, `<configured-root:...>`) without leaking absolute home directory paths.
- Preserves exact content-addressed URLs (`/materials/<subjectId>/<materialId>-<sha8>.pdf`) and keeps `PUBLIC-ASSET-MANIFEST.json` 100% free of local paths.

### 3.3 `scripts/check-dist-hygiene.mjs`
- Added `--subject` optional filter (defaults to all subjects when omitted).
- Strengthened `--allow-approved-materials` to require `PUBLIC-ASSET-MANIFEST.json` unconditionally and verify **100% reverse completeness** against `docs/content/PUBLICATION-MANIFEST.json`: every non-alias, non-replaced `APPROVED_PUBLIC` / `APPROVED_OPEN_LICENSE` entry must exist in `dist/materials/` with valid `%PDF-` header, size `<= 25 MiB`, matching byte size & SHA-256, and allowlisted `piiStatus`, while blocking any `LOCAL_ONLY` / `HOLD_PRIVACY` / `PENDING_OWNER_REVIEW` / `DUPLICATE_ALIAS` file.

### 3.4 `package.json`
Added release-safe npm scripts without altering existing `build`:
- `stage:materials:dry-run`: `node scripts/stage-static-materials.mjs --out-dir dist --dry-run`
- `stage:materials`: `node scripts/stage-static-materials.mjs --out-dir dist --clean --execute --confirm-rights`
- `check:dist:materials`: `node scripts/check-dist-hygiene.mjs --dir dist --allow-approved-materials`
- `build:with-materials`: `VITE_ENABLE_LOCAL_MATERIALS=false VITE_MATERIALS_BASE_URL=/ npm run build && npm run stage:materials && npm run check:dist:materials`

---

## 4. Verification Results (R1.4)

### 4.1 Per-Subject Legacy Staging Breakdown

| Subject | Manifest Rows | Approved Public Staged | Raw Clean | Sanitized/Redacted/Converted Derivatives | Excluded (Not Staged) | Staged Size (MiB) | v1.2.0 Dist Parity |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| `it3190` | 20 | **20 / 20** | 15 | 5 (3 sanitized + 2 redacted) | 0 | 53.68 | 20 / 20 |
| `it3180` | 83 | **82 / 82** | 70 | 12 (8 sanitized + 3 redacted + 1 docx→pdf) | 1 (`it3180-mat-069` `DUPLICATE_ALIAS` → `it3180-mat-060`) | 151.31 | 82 / 82 |
| `it3120` | 38 | **37 / 37** | 29 | 8 (6 sanitized + 2 redacted) | 1 (`it3120-mat-019` `LOCAL_ONLY`) | 29.58 | 37 / 37 |
| **Total** | **141** | **139 / 139** | **114** | **25** | **2** (`0` staged) | **234.57** | **139 / 139** |

### 4.2 Executed Verification Commands & Observed Results

| # | Check | Command | Exit | Result |
| --- | --- | --- | ---: | --- |
| 1 | ESLint on touched scripts | `npx eslint scripts/lib/material-roots.mjs scripts/stage-static-materials.mjs scripts/check-dist-hygiene.mjs` | `0` | **PASS** — 0 errors, 0 warnings |
| 2 | Staging dry-run (auto-discovery) | `node scripts/stage-static-materials.mjs --out-dir dist --subject it3190,it3180,it3120 --dry-run` | `0` | **PASS** — `eligible=139 (234.57 MiB, max=17.79 MiB) refused=1 errors=0`, `worktree=true` |
| 3 | Negative fail-closed test (CLI empty roots) | `node scripts/stage-static-materials.mjs --out-dir dist --subject it3190,it3180,it3120 --source-root /tmp/exam-studio-empty-test --sanitized-root /tmp/exam-studio-empty-test --dry-run` | `1` | **PASS (Fail-Closed)** — `eligible=0 errors=139`, every missing `materialId` + searched paths reported |
| 4 | Negative fail-closed test (env var override) | `EXAM_STUDIO_SOURCE_ROOT=/tmp/nonexistent-root EXAM_STUDIO_SANITIZED_ROOT=/tmp/nonexistent-root node scripts/stage-static-materials.mjs --out-dir dist --subject it3190,it3180,it3120 --dry-run` | `1` | **PASS (Fail-Closed)** — `eligible=0 errors=139`, zero silent fallback to `<main-repo>` |
| 5 | Pre-staging hygiene negative test | `node scripts/check-dist-hygiene.mjs --dir dist --allow-approved-materials --subject it3190,it3180,it3120` | `1` | **PASS (Fail-Closed)** — `FAIL: 740/20000 files, 45.48 MiB, approvedPdfs=0/139` |
| 6 | Execute staging into `dist/materials/` | `node scripts/stage-static-materials.mjs --out-dir dist --subject it3190,it3180,it3120 --clean --execute --confirm-rights --manifest-out /tmp/rc2-r1-public-asset-manifest.json` | `0` | **PASS** — `139/139` staged (`234.57 MiB`, `0` errors) |
| 7 | Post-staging dist hygiene gate | `node scripts/check-dist-hygiene.mjs --dir dist --allow-approved-materials --subject it3190,it3180,it3120` | `0` | **PASS** — `879/20000 files, 280.05 MiB total, max=17.79 MiB, approvedPdfs=139/139`, 0 warnings, 0 failures |
| 8 | Baseline content non-regression | `node scripts/compare-baseline-manifest.mjs` | `0` | **PASS** — `packFiles=27/27`, `stableIdsChecked=2186`, `verifiedAnswersChecked=1507`, `approvedPdfs=139`, `failures=0` |

### 4.3 Readiness for Wave R2 (OOP Publication) & Wave R9 (Preview Redeploy)
- Once `oop-publication` finishes updating `it3100` entries in `docs/content/PUBLICATION-MANIFEST.json` and writing verified OOP derivatives to `<worktree>/.sanitized-materials/it3100/`, running `npm run build:with-materials` will automatically stage **139 legacy baseline PDFs + all newly approved IT3100 PDFs**, refresh `docs/evidence/PUBLIC-ASSET-MANIFEST.json`, and enforce `100%` completeness and hygiene before Wave R9 preview deployment.
- Every entry in `docs/v1.3/rc2/LEGACY-PDF-VERIFICATION-RESULTS.json` currently records `liveHttpStatus: "PENDING_REDEPLOY"` to be updated with live HTTP 200 + `Content-Type: application/pdf` verification during Wave R9.
