# IT3100 (OOP) Final Publication, Rights & Staging Report — Exam Studio v1.3.0 RC2

- **Generated (UTC):** `2026-12-09T21:45:00Z` (RC2 Wave R2)
- **Branch / Worktree:** `feature/oop-expansion` (baseline RC1 `f29ef86`, production `main` untouched)
- **Pipeline Script:** [`scripts/it3100_publish_materials.py`](../../../scripts/it3100_publish_materials.py)
- **Machine-Readable Manifest:** [`OOP-PUBLIC-MATERIAL-MANIFEST.json`](./OOP-PUBLIC-MATERIAL-MANIFEST.json)
- **Source-of-Truth Guarantee:** Raw source directory `Subjects/OOP IT3100/` (`56` files, `374.15 MiB`) remains **strictly read-only, untouched, and outside Git (`0` tracked files)**. All `19` generated PDF derivatives live strictly in git-ignored `.sanitized-materials/it3100/` (`0` copies inside `public/`).
- **Zero-PII Guarantee:** This report contains **0** raw emails, 8-digit student IDs (MSSV), Vietnamese mobile phone numbers, personal student/lecturer names, LMS tokens, Studocu downloader IDs, or local filesystem paths.

---

## 1. Executive Summary (`56` IT3100 Cataloged Files)

Under Exam Studio's v1.1/v1.2 baseline publication precedent (`docs/evidence/PUBLICATION-FINAL-REPORT.md`) combined with RC2 R2.3/R2.4 privacy and third-party rights ethics, every one of the 56 `IT3100` files was individually audited across text layers, PDF info metadata, XMP XML, `StructTreeRoot`, URI link annotations, form widgets, annotation `/T` author keys, embedded files, raw decompressed xref streams, Apple Vision OCR (`vi-VT` + `en-US`), and visual pixel inspection.

| Final RC2 Status | Count | Raw Size (MiB) | Staged Size (MiB) | Policy Basis |
| --- | ---: | ---: | ---: | --- |
| **`APPROVED_PUBLIC`** (total canonical HUST IT3100 PDFs) | **37** | **261.26** | **189.15** | Canonical HUST slides (12/12), exercise deck (1), past/mock/sample/written exams (24); **100% verified 0 PII** & **<= 20 MiB** (`max = 19.17 MiB`) |
| — `raw_clean` (`piiStatus: CLEAN`) | 18 | 150.70 | 150.70 | 10 official HUST slides (`<= 25 MiB`) + 8 clean HUST past/mock exams (visual/OCR verified 0 PII, 0 author meta, 0 sensitive links) |
| — `optimized_derivative` (`piiStatus: CLEAN`) | 2 | 91.57 | 15.88 | `it3100-mat-002` (`46.92 -> 9.06 MiB`) & `it3100-mat-011` (`44.65 -> 6.82 MiB`): bitmap-only optimization, **100% vector text & page count preserved** |
| — `image_pdf_derivative` (`piiStatus: REDACTED_VERIFIED`) | 7 | 1.37 | 1.51 | 6 clean HUST exam JPGs (`m017,018,020,021,032,047`, EXIF/ICC/Photoshop stripped) + 1 permanently raster-redacted JPG (`m019`, handwritten PII wiped) -> single-page PDFs |
| — `redacted_derivative` (`piiStatus: REDACTED_VERIFIED`) | 4 | 7.38 | 8.15 | True pixel redaction (`m026` handwritten PII p.1; `m034` 18/18 MOOC URL footers) & metadata MSSV scrub (`m027`, `m029`) |
| — `sanitized_derivative` (`piiStatus: REDACTED_VERIFIED`) | 6 | 10.25 | 4.67 | Author metadata, XMP, `StructTreeRoot`, internal MOOC/MS Forms links, and 67 annotation `/T` keys scrubbed (`m016,023,035,036,045,049`) |
| **`DUPLICATE_ALIAS`** (not staged twice) | **1** | 0.29 | 0.00 | `it3100-mat-028` exact SHA-256 alias of `it3100-mat-029` (UI resolves automatically to sanitized `m029`) |
| **`LOCAL_ONLY`** (permanently excluded) | **8** | 78.80 | 0.00 | 7 redundant near-duplicates/wrappers (`m013,025,037,038 [53.69 MiB],039,040,041`) + `m052` (UIT VNU-HCM off-syllabus C++ + cover PII) |
| **`PENDING_OWNER_REVIEW`** (explicit PO decision queue) | **2** | 14.33 | 0.00 | `m024` (117 live exam-room camera photos showing MOOC URL bars & desk ID sheets, 0 pack refs) + `m044` (external PTIT / commercial Scribd) |
| **`HOLD_PRIVACY`** (commercial platform + PII / third-party watermarks) | **8** | 10.89 | 0.00 | Non-duplicate Studocu downloads with downloader emails on every page (`m014,015` HUST; `m050` HCMUT; `m051` TDTU; `m053–056` UET-VNU carrying `TailieuVNU.com` watermarks) |
| **TOTAL** | **56** | **374.15** | **189.15** | **0 open-license claims; 0 copyright watermarks stripped; 0 broken `sourceRefs`** |

*(Note: Individual sub-row MiB sums differ slightly by rounding; exact byte total of all 37 approved IT3100 staged PDFs is `198,338,315 B` = `189.15 MiB`.)*

---

## 2. Combined 4-Subject Staging & Cloudflare Free Tier Budget

Verified via `node scripts/stage-static-materials.mjs --dry-run` (integrating Wave R1's worktree-aware root discovery):

| Subject | Cataloged | `APPROVED_PUBLIC` | `DUPLICATE_ALIAS` | `LOCAL_ONLY` | `PENDING_OWNER_REVIEW` | `HOLD_PRIVACY` | Staged PDFs (MiB) | Max Single File (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `it3190` *(baseline untouched)* | 20 | 20 | 0 | 0 | 0 | 0 | 51.77 | 5.26 |
| `it3180` *(baseline untouched)* | 83 | 82 | 1 | 0 | 0 | 0 | 148.18 | 17.79 |
| `it3120` *(baseline untouched)* | 38 | 37 | 0 | 1 | 0 | 0 | 34.63 | 5.06 |
| `it3100` *(RC2 new)* | 56 | **37** | 1 | 8 | 2 | 8 | **189.15** | **19.17** (`m005`) |
| **TOTAL (4 Subjects)** | **197** | **176** | **2** | **9** | **2** | **8** | **423.72** | **19.17 <= 25.00** |

- **Cloudflare Workers Static Assets Free Tier Compliance:**
  - Single-file limit: **`19.17 MiB <= 25.00 MiB`** (`76.7%` of limit; `5.83 MiB` safety margin).
  - Static asset file count: `740` app/pack/figure assets + `176` approved PDFs = **`~916 / 20,000`** files (**`4.58%`** of Free Plan cap).
  - Zero `LOCAL_ONLY`, `PENDING_OWNER_REVIEW`, `HOLD_PRIVACY`, `DUPLICATE_ALIAS`, or raw unredacted derivative originals ever enter `dist/`.

---

## 3. Publication Rights Ethics, Baseline Precedent & Derived Content Audit

### 3.1 Honest Legal Basis & Comparison with v1.1/v1.2 Precedent
1. **No Open-License Claim:** **`0 / 56`** IT3100 files carry a whole-document open license. All 37 approved entries retain `distributionRights: "UNKNOWN_REQUIRES_OWNER_CONFIRMATION"` and `ownerAuthorization.basis: "OWNER_EXPLICIT_PUBLIC_RELEASE_AUTHORIZATION_NO_OPEN_LICENSE"`, matching the exact v1.1/v1.2 schema (`docs/evidence/PUBLICATION-FINAL-REPORT.md` §5).
2. **Conservative Treatment of Commercial Platforms & Third-Party Watermarks (R2.3):**
   - In v1.1, 3 HUST Studocu exam files (`it3190-mat-016/019`, `it3180-mat-078`) were only published after explicit line-item Product Owner sign-off (`OWNER_APPROVED_2026-12-09`) because they were sole HUST exam sources.
   - For IT3100 RC2, **zero** Studocu, Scribd, or `TailieuVNU.com`-watermarked files were auto-approved and **zero** copyright watermarks were stripped:
     - 4 HUST Studocu near-duplicates (`m013, m039, m040, m041`) are permanently superseded by their clean non-Studocu HUST canonicals (`m023, m036, m027`) and marked `LOCAL_ONLY`.
     - 2 standalone HUST Studocu files with `0` pack references (`m014, m015`) remain `HOLD_PRIVACY` pending explicit Product Owner decision in [`OOP-MATERIALS-OWNER-REVIEW.md`](./OOP-MATERIALS-OWNER-REVIEW.md).
     - All 8 external-university files (`m044` PTIT/Scribd, `m050` HCMUT/Studocu, `m051` TDTU/Studocu, `m052` UIT C++, `m053–056` UET-VNU `TailieuVNU.com` + Studocu) are strictly excluded from public hosting (`1 LOCAL_ONLY`, `1 PENDING_OWNER_REVIEW`, `6 HOLD_PRIVACY`).

### 3.2 Copyright & Usage Check on Extracted Questions, Figures & Explanations
- **Extracted Questions (`485` total in `public/packs/it3100/questions.json`):**
  - `285` HUST-canonical questions (`100%` of HUST `sourceRefs` now resolve to live `APPROVED_PUBLIC` HUST slides/exams — **`765/765`** HUST `sourceRefs` active, **`0` broken**).
  - `200` supplementary external-university Java OOP practice questions (`203` `sourceRefs` pointing to `m044, m050, m051, m053–056`): cleanly separated and tagged as external supplementary drills (`it3100-exam-ext-*`); raw external/watermarked PDFs remain non-public (`PENDING_OWNER_REVIEW` / `HOLD_PRIVACY`), and the UI renders a truthful non-404 restricted chip without exposing any raw PDF or PII.
  - Zero raw PII (emails, 8-digit MSSVs, student names, Studocu IDs, internal tokens) in any question stem, explanation, or lesson (verified by `npm run validate:content` — `0` errors, `0` warnings).
- **Extracted Figures (`public/figures/it3100/`):** **`0`** cropped PNG figures are hosted for IT3100 (all Java snippets are native formatted text code blocks and UML diagrams are clean structured markdown/text descriptions), eliminating third-party cropped-image copyright or pixel-PII risk.
- **Authored Explanations, Lessons (`13`), Flashcards (`126`), and Cheat Sheets (`3`):** Newly authored original Vietnamese instructional explanations and javac-verified Java traces grounded in HUST IT3100 syllabus concepts, citing `materialId` + verified `pdfPage` ranges (`0` out-of-range page refs across `968` total `sourceRefs`).

---

## 4. Full 56-File Final RC2 Disposition Registry

| ID | Status | PII Status | Source Kind | Institution | Pages | Raw → Staged (MiB) | Public Object Key (`r2ObjectKey`) |
| --- | --- | --- | --- | --- | ---: | :---: | --- |
| `it3100-mat-001` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 50 | 15.30 → 15.30 | `materials/it3100/it3100-mat-001-f2c098a3.pdf` |
| `it3100-mat-002` | `APPROVED_PUBLIC` | `CLEAN` | `optimized_derivative` | HUST | 98 | **46.92 → 9.06** | `materials/it3100/it3100-mat-002-3eae197e.pdf` |
| `it3100-mat-003` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 46 | 12.49 → 12.49 | `materials/it3100/it3100-mat-003-f5c7a8a4.pdf` |
| `it3100-mat-004` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 51 | 12.66 → 12.66 | `materials/it3100/it3100-mat-004-79755893.pdf` |
| `it3100-mat-005` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 81 | 19.17 → 19.17 | `materials/it3100/it3100-mat-005-3e7ebf3e.pdf` |
| `it3100-mat-006` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 53 | 13.69 → 13.69 | `materials/it3100/it3100-mat-006-4eab08ab.pdf` |
| `it3100-mat-007` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 71 | 18.09 → 18.09 | `materials/it3100/it3100-mat-007-4ea66457.pdf` |
| `it3100-mat-008` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 39 | 10.74 → 10.74 | `materials/it3100/it3100-mat-008-b50e06d8.pdf` |
| `it3100-mat-009` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 70 | 18.81 → 18.81 | `materials/it3100/it3100-mat-009-0e969d0e.pdf` |
| `it3100-mat-010` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 63 | 15.30 → 15.30 | `materials/it3100/it3100-mat-010-3ddbf73c.pdf` |
| `it3100-mat-011` | `APPROVED_PUBLIC` | `CLEAN` | `optimized_derivative` | HUST | 101 | **44.65 → 6.82** | `materials/it3100/it3100-mat-011-13f6dee5.pdf` |
| `it3100-mat-012` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 71 | 17.27 → 17.27 | `materials/it3100/it3100-mat-012-55a0e6a0.pdf` |
| `it3100-mat-013` | `LOCAL_ONLY` | `REDACTION_REQUIRED` | excluded | HUST (Studocu dup `m023`) | 33 | 0.46 → — | *(excluded; canonical `m023`)* |
| `it3100-mat-014` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | held | HUST (Studocu) | 11 | 0.18 → — | *(held — Studocu + emails)* |
| `it3100-mat-015` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | held | HUST (Studocu) | 30 | 1.72 → — | *(held — Studocu + emails + MSSV)* |
| `it3100-mat-016` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `sanitized_derivative` | HUST | 58 | 0.89 → 0.65 | `materials/it3100/it3100-mat-016-2f482437.pdf` |
| `it3100-mat-017` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `image_pdf_derivative` | HUST | 1 | 0.08 → 0.09 | `materials/it3100/it3100-mat-017-1e3733c5.pdf` |
| `it3100-mat-018` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `image_pdf_derivative` | HUST | 1 | 0.07 → 0.09 | `materials/it3100/it3100-mat-018-defc5bc7.pdf` |
| `it3100-mat-019` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `image_pdf_derivative` | HUST (redacted) | 1 | 0.07 → 0.10 | `materials/it3100/it3100-mat-019-a37e884b.pdf` |
| `it3100-mat-020` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `image_pdf_derivative` | HUST | 1 | 0.49 → 0.57 | `materials/it3100/it3100-mat-020-6c5affa0.pdf` |
| `it3100-mat-021` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `image_pdf_derivative` | HUST | 1 | 0.05 → 0.08 | `materials/it3100/it3100-mat-021-637510ea.pdf` |
| `it3100-mat-022` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 21 | 2.51 → 2.51 | `materials/it3100/it3100-mat-022-6e3b9d92.pdf` |
| `it3100-mat-023` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `sanitized_derivative` | HUST | 17 | 1.02 → 0.76 | `materials/it3100/it3100-mat-023-b1195d6a.pdf` |
| `it3100-mat-024` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | held | HUST (camera photos) | 117 | 14.28 → — | *(held — exam-room photos/URL bars)* |
| `it3100-mat-025` | `LOCAL_ONLY` | `NEEDS_MANUAL_REVIEW` | excluded | HUST (dup `m024`) | 117 | 13.52 → — | *(excluded; raw scan dup of `m024`)* |
| `it3100-mat-026` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `redacted_derivative` | HUST (redacted) | 2 | 0.39 → 1.44 | `materials/it3100/it3100-mat-026-de4a1701.pdf` |
| `it3100-mat-027` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `redacted_derivative` | HUST (redacted) | 95 | 5.46 → 5.37 | `materials/it3100/it3100-mat-027-f3633483.pdf` |
| `it3100-mat-028` | `DUPLICATE_ALIAS` | `REDACTION_REQUIRED` | `duplicate_alias` | HUST (alias `m029`) | 36 | 0.29 → — | *(resolves to `it3100-mat-029`)* |
| `it3100-mat-029` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `redacted_derivative` | HUST (redacted) | 36 | 0.29 → 0.25 | `materials/it3100/it3100-mat-029-4c9fc860.pdf` |
| `it3100-mat-030` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 8 | 0.56 → 0.56 | `materials/it3100/it3100-mat-030-bc61b0f5.pdf` |
| `it3100-mat-031` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 4 | 0.10 → 0.10 | `materials/it3100/it3100-mat-031-bd894d51.pdf` |
| `it3100-mat-032` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `image_pdf_derivative` | HUST | 1 | 0.12 → 0.13 | `materials/it3100/it3100-mat-032-45b78efe.pdf` |
| `it3100-mat-033` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 5 | 0.99 → 0.99 | `materials/it3100/it3100-mat-033-2cf7915e.pdf` |
| `it3100-mat-034` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `redacted_derivative` | HUST (redacted) | 18 | 1.24 → 1.09 | `materials/it3100/it3100-mat-034-9e42df24.pdf` |
| `it3100-mat-035` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `sanitized_derivative` | HUST | 170 | 7.66 → 2.67 | `materials/it3100/it3100-mat-035-9e4f3966.pdf` |
| `it3100-mat-036` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `sanitized_derivative` | HUST | 7 | 0.48 → 0.41 | `materials/it3100/it3100-mat-036-687fd255.pdf` |
| `it3100-mat-037` | `LOCAL_ONLY` | `CLEAN` | excluded | HUST (dup `m033`) | 5 | 1.05 → — | *(excluded; canonical `m033`)* |
| `it3100-mat-038` | `LOCAL_ONLY` | `NEEDS_MANUAL_REVIEW` | excluded | HUST (>25 MiB dup) | 117 | 53.69 → — | *(excluded; >25 MiB dup of `m024`)* |
| `it3100-mat-039` | `LOCAL_ONLY` | `REDACTION_REQUIRED` | excluded | HUST (Studocu dup `m023`) | 18 | 2.88 → — | *(excluded; canonical `m023`)* |
| `it3100-mat-040` | `LOCAL_ONLY` | `REDACTION_REQUIRED` | excluded | HUST (Studocu dup `m036`) | 8 | 0.24 → — | *(excluded; canonical `m036`)* |
| `it3100-mat-041` | `LOCAL_ONLY` | `REDACTION_REQUIRED` | excluded | HUST (Studocu dup `m027`) | 96 | 4.67 → — | *(excluded; canonical `m027`)* |
| `it3100-mat-042` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 8 | 0.41 → 0.41 | `materials/it3100/it3100-mat-042-1bc3d246.pdf` |
| `it3100-mat-043` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 7 | 0.24 → 0.24 | `materials/it3100/it3100-mat-043-b59f7fa6.pdf` |
| `it3100-mat-044` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | held | EXTERNAL_PTIT (Scribd) | 21 | 0.05 → — | *(held — external PTIT / Scribd)* |
| `it3100-mat-045` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `sanitized_derivative` | HUST | 2 | 0.03 → 0.03 | `materials/it3100/it3100-mat-045-8ac57856.pdf` |
| `it3100-mat-046` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 4 | 0.37 → 0.37 | `materials/it3100/it3100-mat-046-bf3c31a9.pdf` |
| `it3100-mat-047` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `image_pdf_derivative` | HUST | 1 | 0.49 → 0.55 | `materials/it3100/it3100-mat-047-b6c88f63.pdf` |
| `it3100-mat-048` | `APPROVED_PUBLIC` | `CLEAN` | `raw_clean` | HUST | 2 | 0.13 → 0.13 | `materials/it3100/it3100-mat-048-b236c292.pdf` |
| `it3100-mat-049` | `APPROVED_PUBLIC` | `REDACTED_VERIFIED` | `sanitized_derivative` | HUST (sample) | 1 | 0.18 → 0.17 | `materials/it3100/it3100-mat-049-ba4d006d.pdf` |
| `it3100-mat-050` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | held | EXTERNAL_HCMUT (Studocu) | 60 | 4.63 → — | *(held — external + Studocu emails)* |
| `it3100-mat-051` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | held | EXTERNAL_TDTU (Studocu) | 13 | 0.35 → — | *(held — external + Studocu emails)* |
| `it3100-mat-052` | `LOCAL_ONLY` | `REDACTION_REQUIRED` | excluded | EXTERNAL_UIT (C++) | 123 | 2.72 → — | *(excluded — off-syllabus C++ + PII)* |
| `it3100-mat-053` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | held | EXTERNAL_UET (TailieuVNU) | 4 | 0.82 → — | *(held — watermark + Studocu emails)* |
| `it3100-mat-054` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | held | EXTERNAL_UET (TailieuVNU) | 4 | 1.25 → — | *(held — watermark + Studocu emails)* |
| `it3100-mat-055` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | held | EXTERNAL_UET (TailieuVNU) | 3 | 1.22 → — | *(held — watermark + Studocu + xref errs)* |
| `it3100-mat-056` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | held | EXTERNAL_UET (TailieuVNU) | 4 | 0.73 → — | *(held — watermark + Studocu emails)* |

---

## 5. Verification Gates Executed (Fresh Evidence)

| Gate / Command | Exit Code | Key Output |
| --- | :---: | --- |
| `/opt/anaconda3/bin/python3 scripts/it3100_publish_materials.py --reuse-optimized --update-manifests` | **0** | 19/19 derivatives verified (`piiHitsAfter=0`), 18/18 `raw_clean` verified, 20/20 redacted pages Vision OCR re-checked (`0` hits), `968` `sourceRefs` checked (`0` broken) |
| `npm run validate:content` | **0** | `PASS — 0 error(s), 0 warning(s), 0 broken source link(s), 0 exam contamination(s)` across 2,092 Q / 60 exams / 57 lessons / 197 materials |
| `node scripts/compare-baseline-manifest.mjs` | **0** | `PASS — subjects=it3190,it3180,it3120 packFiles=27/27 questions=1607 verified=1507 approvedPdfs=139`, `stableIdsChecked=2186`, `failures=0` |
| `node scripts/stage-static-materials.mjs --dry-run` | **0** | `inspected=197 eligible=176 (423.72 MiB, max=19.17 MiB) refused=19 errors=0` (`raw_clean=132 sanitized=23 redacted=11 docx_pdf=1 optimized=2 image_pdf=7`) |
| `.gitignore` check (`git check-ignore -v .sanitized-materials/it3100/it3100-mat-002.pdf`) | **0** | Matched `.gitignore:61:.sanitized-materials/` (0 derivative or raw PDFs tracked in Git) |

> **QA Note for Wave R8 (`qa-integration-engineer`):** `tests/unit/swarm-b-content-regression.test.ts:254` (v1.1 test `(h)`) currently asserts `manifest.materials.length === 141` across all rows without scoping to the 3 baseline subjects (`it3190`, `it3180`, `it3120`). Recommend updating that test filter to baseline subjects (or validating the 4-subject `197` / `176 APPROVED_PUBLIC` contract) during Wave R8 test updates.
