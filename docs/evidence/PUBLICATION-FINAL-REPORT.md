# Final Publication & Privacy Release Report — Exam Studio v1.1.0

- **Release Timestamp / Owner Authorization:** `2026-12-09T20:00:00+07:00` (`OWNER_APPROVED_2026-12-09`)
- **Integration Branch / Pre-Publication Checkpoint:** `release/v1.1.0-integration` (pre-publication checkpoint `checkpoint/v1.1.0-pre-publication` @ `c765a27`)
- **Deployment Target:** Cloudflare Workers Static Assets — **Option B+ (Free Tier, `$0`, no R2/D1/KV)**, Worker name **`exam-studio`**
- **Source-of-Truth Guarantee:** Raw course directories (`CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`) remain strictly read-only, untouched, and excluded from Git (`0` tracked files). `.sanitized-materials/` (`25` remediated derivative PDFs) is git-ignored with `0` copies inside `public/`.
- **Redaction Guarantee:** This report contains **`0`** raw emails, 8-digit MSSVs, Vietnamese mobile phone numbers, personal names, LMS tokens/attempt URLs, StuDocu fingerprint tokens, or local filesystem paths.

---

## 1. Executive Summary (`141` Manifest Entries / `140` Unique Files)

| Metric | Count | Size (Bytes) | Size (MiB) | Notes |
| --- | ---: | ---: | ---: | --- |
| Total manifest entries | **141** | 257,310,725 *(raw)* | 245.39 *(raw)* | `140` unique files + `1` exact SHA-256 duplicate alias |
| **`APPROVED_PUBLIC` — total unique PDFs staged** | **139** | **245,969,066** *(staged)* | **234.57** *(staged)* | Down `-6.21 MiB` from `252,480,368 B` (`240.78 MiB`) raw; all `<= 25 MiB` |
| — `raw_clean` (`piiStatus: CLEAN`) | **114** | 159,966,722 | 152.56 | `109` baseline `CLEAN` PDFs (PyMuPDF deep-swept) + `5` scanned PDFs cleared by sequential Apple Vision OCR |
| — `sanitized_derivative` (`piiStatus: REDACTED_VERIFIED`) | **17** | 75,343,458 | 71.85 | `NEEDS_MANUAL_REVIEW` PDFs stripped of private URLs/tokens, print headers, watermarks, links & metadata |
| — `redacted_derivative` (`piiStatus: REDACTED_VERIFIED`) | **7** | 10,613,653 | 10.12 | True text+pixel redaction on all `7` redactable `HOLD_PRIVACY` PDFs (raw originals blocked & excluded) |
| — `docx_pdf_derivative` (`piiStatus: REDACTED_VERIFIED`) | **1** | 45,233 | 0.04 | `it3120-mat-013` converted 100% offline to 1-page UTF-8 NFC A4 PDF (`Be Vietnam Pro`), metadata scrubbed |
| **`APPROVED_OPEN_LICENSE`** | **0** | 0 | 0.00 | Honest licensing: `0/141` whole-document open licenses (see §4) |
| **`LOCAL_ONLY` (excluded / replaced)** | **1** | 4,206,371 *(raw)* | 4.01 *(raw)* | `it3120-mat-019` (handwritten student work p.3–14; replaced by `it3120-mat-038`; `0` pack refs) |
| **`DUPLICATE_ALIAS` (canonical mapping, not staged twice)** | **1** | 623,986 *(raw)* | 0.60 *(raw)* | `it3180-mat-069` → `it3180-mat-060` (`materials/it3180/it3180-mat-060-82021218.pdf`; `0` pack refs) |
| **`PENDING_OWNER_REVIEW` remaining** | **0** | 0 | 0.00 | All `141` entries have explicit Product Owner disposition |
| **Largest staged static file** | **1** | **18,659,256** | **17.79** | `materials/it3180/it3180-mat-064-47422620.pdf` (`71.2%` of Cloudflare `25 MiB` cap) |

### 1.1 Per-Subject Public Material Breakdown

| Subject | Total | `APPROVED_PUBLIC` | `raw_clean` (`CLEAN`) | `sanitized` (`REDACTED_VERIFIED`) | `redacted` (`REDACTED_VERIFIED`) | `docx_pdf` (`REDACTED_VERIFIED`) | `LOCAL_ONLY` | `DUPLICATE_ALIAS` | Staged (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `it3190` | 20 | **20** | 15 | 3 | 2 | 0 | 0 | 0 | 51.77 |
| `it3180` | 83 | **82** | 70 | 9 | 3 | 0 | 0 | 1 *(`mat-069`)* | 148.18 |
| `it3120` | 38 | **37** | 29 | 5 | 2 | 1 *(`mat-013`)* | 1 *(`mat-019`)* | 0 | 34.63 |
| **TOTAL** | **141** | **139** | **114** | **17** | **7** | **1** | **1** | **1** | **234.57** |

### 1.2 Group-Level Authorization Mapping (`G1–G8`)

| Group | Files | Disposition (`2026-12-09T20:00:00+07:00`) | Schema Status (`pubStatus` / `piiStatus`) |
| :---: | ---: | --- | --- |
| `G1` | 84 | Official HUST slides (63) & exercises/labs (21) — **Authorized** | `84` `APPROVED_PUBLIC` / `CLEAN` |
| `G2` | 25 | Official HUST printed/AMC/Google Docs exams & rubric (`it3180-mat-079` Vision OCR clean) — **Authorized** | `25` `APPROVED_PUBLIC` / `CLEAN` |
| `G3` | 13 | LMS/Moodle/MOOC/MS Forms quiz & attempt reviews — **Authorized (sanitized derivatives only)** | `13` `APPROVED_PUBLIC` / `REDACTED_VERIFIED` |
| `G4` | 8 | Student-captured exams & `1` StuDocu file (`it3190-mat-016`): `4` Vision OCR clean (`it3190-mat-017`, `it3180-mat-070`, `it3180-mat-075`, `it3120-mat-020`) + `4` sanitized derivatives — **Authorized** | `4` `CLEAN` + `4` `REDACTED_VERIFIED` (`APPROVED_PUBLIC`) |
| `G5` | 2 | `it3190-mat-001` (`raw_clean` PDF) + `it3120-mat-013` (offline DOCX→PDF derivative) — **Authorized** | `1` `CLEAN` + `1` `REDACTED_VERIFIED` (`APPROVED_PUBLIC`) |
| `G6` | 7 | Redactable `HOLD_PRIVACY` (`it3190-mat-019`, `it3190-mat-020`, `it3180-mat-066`, `it3180-mat-072`, `it3180-mat-078`, `it3120-mat-001`, `it3120-mat-035`) — **Authorized (true-redacted derivatives only)** | `7` `APPROVED_PUBLIC` / `REDACTED_VERIFIED` |
| `G7` | 1 | `it3120-mat-019` (student handwritten work & PII `p.3–14`) — **Excluded permanently**; replaced by `it3120-mat-038` (`p.1→p.1` & `p.2→p.2` Jaccard `1.000`, `0` pack refs) | `1` `LOCAL_ONLY` / `REDACTION_REQUIRED` |
| `G8` | 1 | `it3180-mat-069` (exact SHA-256 alias of `it3180-mat-060`) — **Canonical alias, not staged twice** | `1` `DUPLICATE_ALIAS` / `NEEDS_MANUAL_REVIEW` |

---

## 2. Remediated Derivative PDFs Registry (`25 / 25` `REDACTED_VERIFIED`, Round `2b`)

Every raw source SHA-256 for these `25` entries (plus `it3120-mat-019` and `it3180-mat-069`) is preserved in `docs/content/PUBLICATION-MANIFEST.json` and placed on `scripts/check-dist-hygiene.mjs`'s fail-closed `forbiddenRawShas` blocklist so an unredacted original can never be staged even if renamed.

| `materialId` | Group | `sourceKind` | Pages | Raw (MiB) | Staged (MiB) | Content-Addressed Public Key (`r2ObjectKey`) |
| --- | :---: | --- | ---: | ---: | ---: | --- |
| `it3190-mat-015` | `G4` | `sanitized_derivative` | 7 | 2.57 | 1.68 | `materials/it3190/it3190-mat-015-7d773726.pdf` |
| `it3190-mat-016` | `G4` | `sanitized_derivative` | 13 | 2.45 | 2.40 | `materials/it3190/it3190-mat-016-9794f0ef.pdf` |
| `it3190-mat-018` | `G4` | `sanitized_derivative` | 14 | 2.90 | 2.16 | `materials/it3190/it3190-mat-018-d77b9322.pdf` |
| `it3190-mat-019` | `G6` | `redacted_derivative` | 13 | 0.71 | 0.37 | `materials/it3190/it3190-mat-019-d8b41276.pdf` |
| `it3190-mat-020` | `G6` | `redacted_derivative` | 16 | 1.88 | 0.53 | `materials/it3190/it3190-mat-020-6cb3cf40.pdf` |
| `it3180-mat-060` | `G3` | `sanitized_derivative` | 12 | 0.60 | 0.44 | `materials/it3180/it3180-mat-060-82021218.pdf` |
| `it3180-mat-061` | `G3` | `sanitized_derivative` | 254 | 18.25 | 17.25 | `materials/it3180/it3180-mat-061-270cd89f.pdf` |
| `it3180-mat-062` | `G4` | `sanitized_derivative` | 35 | 5.19 | 5.21 | `materials/it3180/it3180-mat-062-350c14d3.pdf` |
| `it3180-mat-063` | `G3` | `sanitized_derivative` | 20 | 1.97 | 1.73 | `materials/it3180/it3180-mat-063-6b195156.pdf` |
| `it3180-mat-064` | `G3` | `sanitized_derivative` | 275 | 18.61 | 17.79 | `materials/it3180/it3180-mat-064-47422620.pdf` |
| `it3180-mat-066` | `G6` | `redacted_derivative` | 25 | 1.32 | 3.02 | `materials/it3180/it3180-mat-066-4fb67fd4.pdf` |
| `it3180-mat-067` | `G3` | `sanitized_derivative` | 19 | 1.29 | 0.90 | `materials/it3180/it3180-mat-067-55e0ac1e.pdf` |
| `it3180-mat-071` | `G3` | `sanitized_derivative` | 103 | 5.84 | 5.75 | `materials/it3180/it3180-mat-071-4078c762.pdf` |
| `it3180-mat-072` | `G6` | `redacted_derivative` | 61 | 3.13 | 2.98 | `materials/it3180/it3180-mat-072-2c85ebdf.pdf` *(neutral ASCII slug)* |
| `it3180-mat-073` | `G3` | `sanitized_derivative` | 275 | 10.06 | 10.09 | `materials/it3180/it3180-mat-073-cfbe1eef.pdf` |
| `it3180-mat-074` | `G3` | `sanitized_derivative` | 22 | 2.23 | 2.03 | `materials/it3180/it3180-mat-074-5c1b790f.pdf` |
| `it3180-mat-078` | `G6` | `redacted_derivative` | 3 | 0.28 | 0.27 | `materials/it3180/it3180-mat-078-1afc198c.pdf` |
| `it3120-mat-001` | `G6` | `redacted_derivative` | 10 | 0.71 | 0.83 | `materials/it3120/it3120-mat-001-b4cd941d.pdf` |
| `it3120-mat-013` | `G5` | `docx_pdf_derivative` | 1 | 0.01 | 0.04 | `materials/it3120/it3120-mat-013-0821a29a.pdf` *(offline `Be Vietnam Pro` A4)* |
| `it3120-mat-023` | `G3` | `sanitized_derivative` | 21 | 1.61 | 1.07 | `materials/it3120/it3120-mat-023-ec293b52.pdf` |
| `it3120-mat-026` | `G3` | `sanitized_derivative` | 53 | 1.73 | 1.43 | `materials/it3120/it3120-mat-026-ba690185.pdf` |
| `it3120-mat-027` | `G3` | `sanitized_derivative` | 11 | 0.43 | 0.36 | `materials/it3120/it3120-mat-027-e0316725.pdf` |
| `it3120-mat-035` | `G6` | `redacted_derivative` | 26 | 2.76 | 2.12 | `materials/it3120/it3120-mat-035-bde44c91.pdf` |
| `it3120-mat-036` | `G3` | `sanitized_derivative` | 23 | 1.15 | 1.05 | `materials/it3120/it3120-mat-036-60df350e.pdf` |
| `it3120-mat-037` | `G3` | `sanitized_derivative` | 8 | 0.56 | 0.49 | `materials/it3120/it3120-mat-037-623cfcf3.pdf` |

---

## 3. Derived Content Scope (`Option D1` — Unchanged)

Approved verbatim by the Product Owner (no questions edited/dropped, `it3180-q-m72v11-002` preserved verbatim, all `500` PNGs preserved untouched):
- **Questions:** **`1,607`** (`it3190`: `141`, `it3180`: `1,003`, `it3120`: `463`) — **`1,507 VERIFIED` (93.8%)**, `67 PROVISIONAL`, `14 CONFLICTING`, `19 UNVERIFIED` (`1,584` source-backed incl. `5` adapted + `23` `GENERATED_PRACTICE`; `0` `CONFLICTING`/`UNVERIFIED` with `correctOptionIds`; `1,185/1,185` v1.0.0 IDs preserved).
- **Exams / Quizzes:** **`42`** (`29 COMPLETE / 11 PARTIAL / 2 EXCERPT` in schema; `0` `GENERATED_PRACTICE` contamination).
- **Authored Study Assets:** **`44`** lessons (`118/118 VERIFIED` self-checks), **`245`** flashcards, **`7`** cheat sheets (`131` entries: `63` + `39` + `29`), **`3`** shared contexts.
- **Cropped Figures (`public/figures/`):** **`500`** PNGs (`26.70 MiB`: `326` actively referenced / `174` unreferenced), `0` non-rendering PNG text metadata chunks.

---

## 4. Privacy & Visual QA Evidence Summary

| Gate / Audit | Result | Evidence Document |
| --- | --- | --- |
| `109` baseline `CLEAN` PDFs PyMuPDF deep sweep | **`0`** PII, private URLs, embedded files, widgets, or titled annotations | [MATERIALS-REDACTION-REPORT.md](MATERIALS-REDACTION-REPORT.md) |
| `5` scanned `NEEDS_MANUAL_REVIEW` PDFs sequential Apple Vision OCR | **`0`** PII/URL/link/author hits (`raw_clean`: `it3190-mat-017`, `it3180-mat-070`, `it3180-mat-075`, `it3180-mat-079`, `it3120-mat-020`) | [MATERIALS-REDACTION-REPORT.md](MATERIALS-REDACTION-REPORT.md) |
| `25` remediated PDF derivatives (round `2b`) automated + OCR (`511` pre / `83` post) | **`25 / 25` `verificationPassed: true`**, `piiHitsAfter: 0`, `0` xref stream residuals, exact page counts preserved | [MATERIALS-REDACTION-REPORT.md](MATERIALS-REDACTION-REPORT.md), [MATERIAL-SOURCE-MAPPING.md](MATERIAL-SOURCE-MAPPING.md) |
| Independent visual QA of rendered derivative PDF pages (round `1` + `2` + `2b`) | **`62 / 62` uniquely inspected PNGs `VISUAL_PASS`** (`0` leaks, `0` `OVER_REDACTED`, `0` DOCX typography defects) | [MATERIALS-REDACTION-REPORT.md](MATERIALS-REDACTION-REPORT.md) |
| Independent visual QA of flagged-page cropped PNGs (`26` mandatory + `3` bonus) | **`29 / 29 VISUAL_CLEAN`** (`26/26` `it3180-mat-078` + `it3120-mat-035`, plus `v11-seb-m72-p28-cls-abcde.png` & `2` unref `it3190-mat-016` cards) | [FLAGGED-FIGURES-VISUAL-AUDIT.md](FLAGGED-FIGURES-VISUAL-AUDIT.md) |
| `6` `HOLD_PRIVACY`-only IT3180 `PROVISIONAL` questions (`m72v11-002/011/012/014/016/020`) | Standard SE/UML MCQs, **`0`** student/personal PII, emails, MSSVs, phones, or private URLs | [OWNER-AUTHORIZATION-REQUIRED.md](../deployment/OWNER-AUTHORIZATION-REQUIRED.md) §2.1 |
| Pack JSON PII & integrity gate (`npm run validate:content`) | **PASS — `0` errors, `0` warnings, `0` broken source links, `0` exam contaminations** | Wave P3B CLI run |
| Staging dry-run (`stage-static-materials.mjs --remediation-index ... --dry-run`) | **`ok: true` — `inspected=141`, `eligible=139` (`234.57 MiB`, max `17.79 MiB`), `duplicateAliases=1`, `refused=1` (`it3120-mat-019`), `errors=0`** | Wave P3B CLI run |

---

## 5. Honest Licensing & Legal Disclaimer (`OWNER_APPROVED_2026-12-09`)

- **No open-license claim:** **`0 / 141`** original materials carry a whole-document open-source / Creative Commons license (`it3190-mat-008` p.22 carries `CC BY 4.0` solely for a single embedded Wikimedia illustration). All `139` published entries retain `distributionRights: "UNKNOWN_REQUIRES_OWNER_CONFIRMATION"` and `ownerAuthorization.basis: "OWNER_EXPLICIT_PUBLIC_RELEASE_AUTHORIZATION_NO_OPEN_LICENSE"`.
- **StuDocu-sourced remediated documents (`3` files):** `it3190-mat-016` (`G4`), `it3190-mat-019` (`G6`), and `it3180-mat-078` (`G6`) have all downloader emails, identifiers, and StuDocu/Studeersnel watermarks removed (`piiHitsAfter: 0`, `VISUAL_PASS`), yet originated from StuDocu downloads; third-party platform ToS / copyright considerations remain governed by the Product Owner's explicit release authorization and takedown readiness (see [MAINTENANCE-GUIDE.md](../deployment/MAINTENANCE-GUIDE.md)).
- **No GitHub hosting of restricted PDFs:** Raw course directories and `.sanitized-materials/` remain strictly outside Git and must never be pushed to GitHub. Emergency single-file takedown from Cloudflare Workers Static Assets can be executed at any time via `docs/deployment/MAINTENANCE-GUIDE.md`.
- **Pre-deploy follow-up note:** `tests/unit/swarm-b-content-regression.test.ts:234-247` (test `(h)`) reflects the pre-authorization default-deny baseline asserting `0` `APPROVED_PUBLIC` entries in `PUBLICATION-MANIFEST.json`; update that assertion to match the authorized `139 APPROVED_PUBLIC / 1 LOCAL_ONLY / 1 DUPLICATE_ALIAS` contract before Wave P7 full Vitest runs.
