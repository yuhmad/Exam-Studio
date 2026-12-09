# Materials Sanitization, True Redaction & Conversion Report (Waves P2.2–P2.6)

- **Generated (UTC):** `2026-12-09T12:36:07Z` · **Branch:** `release/v1.1.0-integration` (base `c765a27`)
- **Source-of-Truth Guarantee:** Raw directories (`CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`) were accessed **strictly read-only** (`0` files moved, renamed, edited, or deleted).
- **Derivative Storage:** All `25` generated PDFs and `remediation-index.json` live strictly inside git-ignored `.sanitized-materials/` (zero copies written into `public/` or `dist/`). `docs/content/PUBLICATION-MANIFEST.json` remains untouched (`0/141` auto-approved).
- **Redaction & Non-Probe Guarantee:** Zero raw personal PII (emails, 8-digit MSSVs, phone numbers, student/lecturer names, StuDocu downloaders, private/tokenized URLs) appears in this report or in stdout logs. **Zero** discovered LMS/MOOC/form URLs or tokens were fetched, opened, or probed.
- **M1 Pro OCR Engine:** Native Apple Vision `VNRecognizeTextRequest` (`recognitionLevel = .accurate`, languages `["en-US", "vi-VT"]`, compiled `ocr_boxes`), executed strictly **single-process sequential** (`511` source pages scanned pre-remediation: `489` primary + `22` targeted extra pages on `it3180-mat-074` & `it3190-mat-016`; `83` redacted/sanitized pages re-checked post-remediation → **`0` surviving hits**).

## 1. Executive Summary

| Workstream | Scope | Outcome | Derivatives Created | Failed / Partial | Post-Check PII/URL Hits |
| --- | ---: | --- | ---: | ---: | ---: |
| **Wave P2.2** — Unique `NEEDS_MANUAL_REVIEW` PDFs | 22 | `17` sanitized into `.sanitized-materials/` + `5` scanned PDFs OCR-verified clean (no change needed) | **17** | 0 | **0** |
| **Wave P2.3** — Redactable `HOLD_PRIVACY` PDFs | 7 | `7 / 7` true-redacted (text + pixel + URI links + metadata/XMP + `StructTreeRoot` where needed), exact page counts preserved | **7** | 0 | **0** |
| **Wave P2.4** — `it3120-mat-019` vs `it3120-mat-038` | 1 | Kept **`LOCAL_ONLY` / DO NOT PUBLISH** (student handwritten work p.3–14); verified 14-row page mapping to clean 2-page `it3120-mat-038` (`0` pack content refs) | 0 | 0 *(excluded)* | N/A |
| **Wave P2.5** — Duplicate alias `it3180-mat-069` → `it3180-mat-060` | 1 | Byte-identical & SHA-256-identical (`623,986 B`); served by sanitized `.sanitized-materials/it3180-mat-060.pdf` (no duplicate staged) | 0 *(reuses `mat-060`)* | 0 | **0** |
| **Wave P2.6** — Offline DOCX→PDF `it3120-mat-013` | 1 | `0` PII in XML/metadata/media (`0` images); converted 100% offline via `textutil` + headless Chrome `--no-pdf-header-footer` + metadata scrub (`1` page, `51,616 B`) | **1** | 0 | **0** |
| **109 `CLEAN` PDFs** — Deep text/link/annot/metadata sweep | 109 | `0` emails, `0` non-date 8-digit MSSVs, `0` VN phones, `0` LMS/MOOC/LAN URLs, `0` embedded files, `0` widgets, `0` titled annotations | 0 | 0 | **0** |
| **Total** | **141** | **`25 / 25` derivatives passed (`100%` `<= 25 MiB`, max `17.79 MiB`)** | **25** | **0** | **0** |

## 2. Wave P2.3 — True Redaction of the `7` Redactable `HOLD_PRIVACY` PDFs

Every page of all `7` files (`154` pages total) was inspected across **text layer, clickable URI links, annotations, PDF info dictionary, XMP XML metadata, embedded files, and sequential Apple Vision OCR** (including in-memory cross-page seed-token search for extracted local parts/MSSVs/name tokens so variant occurrences on non-flagged pages could not be missed). Redactions used PyMuPDF `add_redact_annot(..., fill=(1,1,1))` + `apply_redactions(images=PDF_REDACT_IMAGE_PIXELS, graphics=PDF_REDACT_LINE_ART_NONE)` and were saved fresh with `garbage=4, deflate=True, clean=True, linear=False`. Post-save checks verified extracted text, links, annotation `/T` keys, metadata/XMP, embedded files, **raw file bytes & every decompressed xref object/stream**, and Vision OCR re-scan on every redacted page.

| Material ID | Pages (orig→out) | Size MiB (orig→out) | Redacted Pages | Actions Applied (redacted summary) | Re-OCR Pages / Hits | Stream/Text/Meta Hits | Out `sha256[:8]` | Status |
| --- | :---: | :---: | --- | --- | :---: | :---: | :---: | :---: |
| `it3190-mat-019` | 13→13 | 0.71→0.61 | 13 pages (1..13) | true text+pixel redaction (28 boxes across 13 pages); removed hidden top-edge watermark stream literal (13 streams); deleted 185 internal/portal/social URI link annotations; scrubbed document & XMP metadata; rewrote clean PDF (garbage=4, deflate=True) | 13 / 0 | 0 | `10a439a9` | **PASS** |
| `it3190-mat-020` | 16→16 | 1.88→0.53 | 1 | true text+pixel redaction (1 boxes across 1 pages); deleted 2 internal/portal/social URI link annotations; scrubbed document & XMP metadata; rewrote clean PDF (garbage=4, deflate=True) | 1 / 0 | 0 | `6cb3cf40` | **PASS** |
| `it3180-mat-066` | 25→25 | 1.32→3.02 | 1, 9, 12 | true text+pixel redaction (3 boxes across 3 pages); scrubbed document & XMP metadata; rewrote clean PDF (garbage=4, deflate=True) | 3 / 0 | 0 | `4fb67fd4` | **PASS** |
| `it3180-mat-072` | 61→61 | 3.13→2.98 | 1, 30, 31 | true text+pixel redaction (6 boxes across 3 pages); scrubbed document & XMP metadata; rewrote clean PDF (garbage=4, deflate=True) | 3 / 0 | 0 | `88b329d8` | **PASS** |
| `it3180-mat-078` | 3→3 | 0.28→0.28 | 1, 2, 3 | true text+pixel redaction (9 boxes across 3 pages); removed hidden top-edge watermark stream literal (3 streams); scrubbed document & XMP metadata; rewrote clean PDF (garbage=4, deflate=True) | 3 / 0 | 0 | `d0389980` | **PASS** |
| `it3120-mat-001` | 10→10 | 0.71→0.83 | 3 | true text+pixel redaction (5 boxes across 1 pages); scrubbed document & XMP metadata; rewrote clean PDF (garbage=4, deflate=True); removed StructTreeRoot / stripped PDF /T annot author keys & orphaned inline URI action dicts | 1 / 0 | 0 | `b4cd941d` | **PASS** |
| `it3120-mat-035` | 26→26 | 2.76→2.12 | 20 pages (1..23) | true text+pixel redaction (40 boxes across 20 pages); deleted 92 internal/portal/social URI link annotations; scrubbed document & XMP metadata; rewrote clean PDF (garbage=4, deflate=True) | 20 / 0 | 0 | `bde44c91` | **PASS** |

### Notable Extra Findings Caught & Remediated Beyond v1.0 Manifest Flags
- **`it3180-mat-066` (25 scanned pages):** v1.0 manifest flagged only `p.1`; full 25-page sequential Vision OCR + cross-page seed-token hunt caught **3 pages** carrying the scanned student name + 8-digit MSSV in the left margin (**`p.1`, `p.9`, `p.12`** — `p.24` labels are blank template instructions). All 3 boxes were pixel-redacted well clear of question text (`0` Vision OCR survival).
- **`it3190-mat-019` (13 pages) & `it3120-mat-035` (26 pages):** Beyond vector MSSV & HUST SIS email blocks (`p.1` on `mat-019`; `20` pages on `mat-035`: `1–6, 8, 10–12, 14–23`), also removed hidden `0–1 pt` top-edge `lOMoARcPSD` stream markers + bottom StuDocu footers on `mat-019` (`p.1–13`) and deleted **`185`** (`mat-019`) + **`92`** (`mat-035`) internal `soict.daotao.ai` URI link annotations. Verified `0` sidebar avatar images.
- **`it3180-mat-072` (61 pages):** Redacted `p.1` student HUST SIS email, `p.30` blank Quilgo ID form field header, and `p.31` lecturer name line + SoICT email; scrubbed email/author from document info & XMP metadata. Assigned neutral ASCII-safe public key **`materials/it3180/it3180-mat-072-88b329d8.pdf`** containing zero lecturer name.
- **`it3120-mat-001` (10 pages):** Initial post-save decompressed xref scan caught `xref=80` (`StructTreeRoot` `/ActualText` & `/Alt`) still retaining the lecturer's redacted email domain even after `apply_redactions()` cleared visible slide 3 text (`txt=0`). Stripped catalog `StructTreeRoot`, ran `doc.scrub()`, rewrote with `garbage=4`, and confirmed `streamSecretHitsAfter = 0`, `streamMarkerHitsAfter = 0`. Slide 3 heading and department line remain intact; lecturer name, email, and VN phone removed.
- **`it3190-mat-020` (16 pages):** Redacted `p.1` Microsoft Forms signed-in greeting line; verified case-sensitive whole-word occurrence of the extracted greeting name appears strictly on `p.1` (`[1]`); deleted `2` `go.microsoft.com` links and scrubbed metadata.
- **`it3180-mat-078` (3 pages):** Redacted `p.1–3` StuDocu `Downloaded by` + personal Gmail footer and hidden top-edge `lOMoARcPSD` watermark.
- **Unredactable / `PARTIAL_REDACT_NEEDS_LOCAL_ONLY` count among the 7:** **`0`** (all `7/7` cleanly pixel- and stream-redacted without harming exam content; independent human/QA visual spot-check of rendered PNGs is listed in Section 7).

## 3. Wave P2.2 — `22` Unique `NEEDS_MANUAL_REVIEW` PDFs

### 3.1 `17` Sanitized Derivatives (`.sanitized-materials/<materialId>.pdf`)

Critical OCR discoveries on image pages inside Wave P2.2:
- **`it3190-mat-018` (14 scanned pages):** Text layer was empty, yet Vision OCR caught **image-embedded internal `soict.daotao.ai` browser print footers on all `14/14` pages** → pixel-redacted across `p.1–14` (`14/14` re-OCR verified `0` hits).
- **`it3180-mat-074` (22 pages):** Manifest flagged text-layer `fbclid=` URLs on `p.16–22`; expanding Vision OCR to `p.1–15` caught **image-embedded `study.soict.ai` footers on all `15/15` remaining pages** → pixel-redacted `p.1–15`, text-redacted `p.16–22`, deleted `5` URI links, scrubbed `author` metadata (`17` pages re-OCR verified `0` hits).
- **`it3120-mat-027` (11 pages) & `it3120-mat-036` (23 pages):** Caught scheme-less `attempt=/cmid=` internal quiz review footers (`bangoc.bk/mod/quiz/...` and private LAN `192.168.3.84/moodle/mod/quiz/...`) across every page → fully redacted (`11` + `23` boxes) + deleted `11` LAN URI links on `mat-036`.
- **`it3190-mat-016` (13 pages) & `it3120-mat-023` (21 pages):** In addition to StuDocu (`mat-016`) and `soict.daotao.ai` (`mat-023`) redactions, removed PDF `/T` annotation author dictionary keys (`1` + `23` annotations), stripped catalog `StructTreeRoot`, and cleared an orphaned inline `/A` portal URI dictionary (`xref=154` on `mat-023`). Preserved `3` benign public article citations (`quora.com`, `kdnuggets.com`, `aunalytics.com`) inside `mat-016` body text.
- **`it3180-mat-061` (254p), `it3180-mat-064` (275p), `it3180-mat-073` (275p):** Applied vector text-layer footer redaction (`PDF_REDACT_IMAGE_NONE` so unrelated embedded question JPEGs were not inflated) and deleted `1,116` / `1,134` / `1,134` LMS/social/`myaccount` URI links; **largest single asset dropped from `18.61 MiB` → `17.79 MiB`** (`7.21 MiB` headroom under Cloudflare's `25 MiB` static-asset limit).

| Material ID | Pages | Size MiB (orig→out) | Boxes | Links Deleted | `/T` Stripped | Residual Hits (txt/lnk/meta/stream) | Re-OCR | Out `sha256[:8]` | Status |
| --- | ---: | :---: | ---: | ---: | ---: | :---: | :---: | :---: | :---: |
| `it3120-mat-023` | 21 | 1.61→1.07 | 18 | 18 | 23 | 0 | 2p / 0 | `8d9864cb` | **PASS** |
| `it3120-mat-026` | 53 | 1.73→1.70 | 53 | 11 | 0 | 0 | text-only | `e6a1153e` | **PASS** |
| `it3120-mat-027` | 11 | 0.43→0.42 | 11 | 0 | 0 | 0 | text-only | `70956980` | **PASS** |
| `it3120-mat-036` | 23 | 1.15→1.14 | 23 | 11 | 0 | 0 | 2p / 0 | `656984f4` | **PASS** |
| `it3120-mat-037` | 8 | 0.56→0.55 | 8 | 8 | 0 | 0 | text-only | `f96c6743` | **PASS** |
| `it3180-mat-060` | 12 | 0.60→0.57 | 12 | 18 | 0 | 0 | 2p / 0 | `e2473584` | **PASS** |
| `it3180-mat-061` | 254 | 18.25→17.25 | 159 | 1116 | 0 | 0 | text-only | `270cd89f` | **PASS** |
| `it3180-mat-062` | 35 | 5.19→5.21 | 0 | 0 | 0 | 0 | text-only | `350c14d3` | **PASS** |
| `it3180-mat-063` | 20 | 1.97→1.93 | 20 | 17 | 0 | 0 | text-only | `145dfc3d` | **PASS** |
| `it3180-mat-064` | 275 | 18.61→17.79 | 253 | 1134 | 0 | 0 | text-only | `47422620` | **PASS** |
| `it3180-mat-067` | 19 | 1.29→1.23 | 19 | 5 | 0 | 0 | text-only | `dbdcfc1f` | **PASS** |
| `it3180-mat-071` | 103 | 5.84→5.75 | 103 | 2 | 0 | 0 | text-only | `4078c762` | **PASS** |
| `it3180-mat-073` | 275 | 10.06→10.09 | 253 | 1134 | 0 | 0 | text-only | `cfbe1eef` | **PASS** |
| `it3180-mat-074` | 22 | 2.23→2.17 | 22 | 5 | 0 | 0 | 17p / 0 | `050af826` | **PASS** |
| `it3190-mat-015` | 7 | 2.57→1.68 | 0 | 0 | 0 | 0 | text-only | `7d773726` | **PASS** |
| `it3190-mat-016` | 13 | 2.45→2.40 | 26 | 0 | 1 | 0 | 2p / 0 | `8be6b638` | **PASS** |
| `it3190-mat-018` | 14 | 2.90→2.16 | 14 | 0 | 0 | 0 | 14p / 0 | `d77b9322` | **PASS** |

### 3.2 `5` Scanned `NEEDS_MANUAL_REVIEW` PDFs Verified Clean (No Derivative Needed)

| Material ID | Pages | Size (MiB) | Low-Text Image Pages OCR'd | PII / URL / Watermark Hits | Author Meta | Links / Embedded | Recommended `piiStatus` |
| --- | ---: | ---: | ---: | :---: | :---: | :---: | :---: |
| `it3190-mat-017` | 40 | 2.22 | 40/40 | 0 | None | 0 / 0 | `CLEAN` |
| `it3180-mat-070` | 2 | 0.76 | 2/2 | 0 *(blank form labels only)* | None | 0 / 0 | `CLEAN` |
| `it3180-mat-075` | 88 | 4.04 | 88/88 | 0 *(blank form labels only)* | None | 0 / 0 | `CLEAN` |
| `it3180-mat-079` | 3 | 0.11 | 3/3 | 0 | None | 0 / 0 | `CLEAN` |
| `it3120-mat-020` | 46 | 5.06 | 45/46 | 0 *(1 p.25 FreeText, 0 PII/URL)* | None | 0 / 0 | `CLEAN` |

## 4. Wave P2.4 — Special Case `it3120-mat-019` vs Clean Exam `it3120-mat-038`

- **Decision:** Keep `it3120-mat-019` (`14` pages, `4,206,371 B` / `4.01 MiB`) strictly **`LOCAL_ONLY` / DO NOT PUBLISH** — contains student handwritten/annotated submissions and personal PII on `p.3, 6, 8, 9, 10, 13`.
- **Runtime Pack References (`public/packs/` & `public/figures/`):** **`0`** references to `it3120-mat-019` in `questions.json`, `exams.json`, `lessons.json`, `cheatsheets.json`, `flashcards.json`, `contexts.json`, or `public/figures/` (only its own catalog row inside `public/packs/it3120/materials.json`). `it3120-mat-038` (`2` pages, `75,873 B`, `CLEAN`, `0` PII) holds the identical clean blank exam sheet (`Câu 1–4 (*)` on `p.1`, `Câu 5 (*)` on `p.2`).
- **Full 14-row verified page-by-page mapping** is published in `docs/evidence/MATERIAL-SOURCE-MAPPING.md` §3 (`p.1 → mat-038 p.1` Jaccard `1.000`, `p.2 → mat-038 p.2` Jaccard `1.000`, `p.8–9` = PII-annotated duplicates of `mat-038 p.1–2` do NOT publish, `p.3–7` and `p.10–14` = `NO_EQUIVALENT` student work).

## 5. Wave P2.5 — Duplicate Alias `it3180-mat-069` → `it3180-mat-060`

- **Exact match confirmed:** both files are **`623,986 B`** (`0.60 MiB`) with identical SHA-256 **`a71e4d298d65fe41bcb08e279b840cc7008686d7fe6a657fbaa9a3f188c50b75`** (matching `PUBLICATION-MANIFEST.json`).
- **Canonical sanitization reuse:** `it3180-mat-060` itself required Wave P2.2 LMS URL/link sanitization → `.sanitized-materials/it3180-mat-060.pdf` (`600,310 B`, `sha256=e2473584d1fc2701fdf11a0bc0e79b1411b5f6703125b490a7336cafba05205e`) serves **both** `it3180-mat-060` and alias `it3180-mat-069` under single ASCII public key `materials/it3180/it3180-mat-060-e2473584.pdf`. Do NOT stage a separate copy for `it3180-mat-069`.
- **Pack references in `public/packs/it3180/`:** `it3180-mat-069` appears only in `materials.json` (its own alias entry; `0` question/exam/lesson/flashcard/cheatsheet refs); `it3180-mat-060` is referenced across `questions.json` (79), `flashcards.json` (2), `lessons.json` (1), `cheatsheets.json` (1), and `materials.json` (5).

## 6. Wave P2.6 — Offline DOCX→PDF Conversion (`it3120-mat-013`)

- **Original file:** `NoiDungBaoCaoBTL.docx` (`15,414 B`, `0` embedded media/images, `1,232` plain-text Vietnamese chars — standard 7-chapter project report outline, `0` Q/exam refs, `0` emails/MSSVs/phones/URLs; DOCX `core.xml` contained non-empty `creator`/`lastModifiedBy` tags).
- **Conversion pipeline (100% offline):** macOS `textutil -convert html` → stripped `<meta name="Author|Generator|CocoaVersion">` tags + injected `@page { size: A4; margin: 20mm 18mm; }` CSS → local Google Chrome `--headless=new --no-pdf-header-footer --print-to-pdf` → PyMuPDF `set_metadata({})` + `del_xml_metadata()` + `save(garbage=4, deflate=True, clean=True)`.
- **Result:** `.sanitized-materials/it3120-mat-013.pdf` — **`1` page**, **`51,616 B`** (`50.4 KiB`), `%PDF-1.4`, SHA-256 `92af90af1b6b6617a0c707cbbb714c60449f48d570650d8c7c2b52b8ed8fc101`, extracted text `1,232` chars with Vietnamese diacritics verified intact (`Đặt vấn đề`, `Phân tích nghiệp vụ`, `Kết luận`), `0` metadata keys, `0` XMP bytes, preview PNG rendered (`it3120-mat-013-p01.png`).

## 7. `109` `CLEAN` PDFs Deep Metadata / URI / Text Sanity Sweep

- Swept all `109` `CLEAN` PDFs (`110` `CLEAN` minus `it3120-mat-013.docx`) across page text, clickable URI links, annotations, form widgets, PDF info metadata, and XMP XML:
  - Emails, non-date 8-digit MSSVs, VN mobile phones, local paths (`/Users/`, `C:\Users\`, `file:///`): **`0`**
  - LMS/MOOC/LAN/portal/StuDocu/Quilgo/form URLs or query tokens (`attempt=`, `cmid=`, `sesskey=`, `fbclid=`): **`0`**
  - Embedded files / form widgets / annotation author `/T` titles: **`0 / 0 / 0`**
  - False-positive blank templates inspected & cleared: `6` printed exam headers (`it3180-mat-065/068/081/082/083`, `it3120-mat-031`) contained blank dotted `Họ tên:` / `Mã số sinh viên:` lines only; `it3120-mat-015` had `2` short `FreeText` annotations (`0` email/digits/URL); `6` PDFs carried untitled `Ink`/`Square` study marks (`annot_titles = 0`).
  - Non-empty PDF `Author` info field: present on `74 / 109` `CLEAN` PDFs (`0` contain emails, MSSVs, phones, or local paths). Retained raw clean derivatives untouched to keep SHA-256 parity with original slides; optional batch metadata strip can be performed later if owner prefers blank `Author` fields on lecture decks.

## 8. Verification Artifacts & Independent Visual QA Hand-Off

- **Machine-readable index:** `.sanitized-materials/remediation-index.json` (`25` entries, all `verificationPassed: true`, `piiHitsAfter: 0`, compatible with `scripts/stage-static-materials.mjs --remediation-index`).
- **Rendered verification PNGs (`53` valid PNGs, stored strictly outside repo in `exam-viewer` scratch dir `redact-verify/`):**
  - `100%` of redacted pages across all `7` `HOLD_PRIVACY` PDFs: `it3190-mat-019` (`p01–p13`, 13), `it3190-mat-020` (`p01`, 1), `it3180-mat-066` (`p01, p09, p12`, 3), `it3180-mat-072` (`p01, p30, p31`, 3), `it3180-mat-078` (`p01–p03`, 3), `it3120-mat-001` (`p03`, 1), `it3120-mat-035` (`p01–p06, p08, p10–p12, p14–p23`, 20) → **44 PNGs**.
  - Representative `NEEDS_MANUAL_REVIEW` sanitized pages (incl. pixel-redacted image footers): `it3190-mat-016-p01`, `it3190-mat-018-p01`, `it3190-mat-018-p14`, `it3180-mat-060-p01`, `it3180-mat-074-p01`, `it3180-mat-074-p16`, `it3120-mat-023-p01`, `it3120-mat-036-p01` → **8 PNGs**.
  - Offline DOCX→PDF conversion preview: `it3120-mat-013-p01` → **1 PNG**.
  - *(Full absolute scratch paths shared on the swarm board with `qa-release` for independent visual inspection without embedding local `/Users/` paths in tracked repo docs.)*


---

## 9. Independent Visual Verification (`53 / 53` Rendered Pages — Master Prompt §07.3 & §07.6)

- **Audited (UTC):** `2026-12-09T12:38–12:42Z` by `qa-release` via **7 independent, read-only parallel vision helpers** (`redact-vis-1`..`redact-vis-7`, 7–8 full-page PNGs each; all 7 terminated immediately after hand-off and verified `killed: true`), plus targeted raw-PDF PyMuPDF pixel checks and a 3× autocontrasted zoom check.
- **Zero-PII Hygiene:** No real personal names, emails, 8-digit MSSVs, phone numbers, downloader handles, or private URLs are recorded below.
- **Release Decision on Current `.sanitized-materials/` Derivatives:** **`REMEDIATION_REQUIRED`** before promoting affected files — independent visual QA caught **1 genuine real-PII leak** (`it3180-mat-072` lecturer `[NAME]` in the dark-red Beamer footer on `p.31`, repeating across **`p.31–61`**), **3 PDFs with residual StuDocu/Studeersnel platform footer stubs** (`0` personal PII), **3 browser print title header stubs** (incl. 1 three-letter suffix needing verification on `it3120-mat-036`), and **1 Vietnamese diacritic font-rendering defect** in the offline DOCX→PDF preview `it3120-mat-013-p01.png`. **`0 / 53` pages were over-redacted.**

### 9.1 Summary Tally (`53 / 53` PNGs Accounted For)

| Normalized Category | Severity | PNG Count | Files / Scope (incl. sibling pages found via pixel sweep) |
| --- | :---: | ---: | --- |
| `VISUAL_PASS` | — | **32** | `it3190-mat-020` (`p01`), `it3180-mat-066` (`p01, p09, p12`), `it3180-mat-072` (`p01, p30`), `it3180-mat-078` (`p02`), `it3120-mat-001` (`p03`), `it3120-mat-035` (`20/20` pages), `it3190-mat-018` (`p01, p14`), `it3180-mat-060` (`p01`), `it3180-mat-074` (`p01`) |
| `VISUAL_PASS` *(DOCX typography defect)* | Medium (UX) | **1** | `it3120-mat-013-p01.png` — privacy/print clean, but Vietnamese diacritic spacing glitched (`font-family` metric issue; extracted Unicode is already NFC) |
| `LEAK_FOUND` *(real personal PII)* | **HIGH (Blocker)** | **1** | `it3180-mat-072-p31.png` — full lecturer `[NAME]` (`len=15` text chars) in dark-red bottom-left Beamer footer (`x=10–23%, y=97–99%`); identical red footer bar repeats on **all `31` pages `p.31–61`** |
| `LEAK_FOUND` *(StuDocu/Studeersnel footer stub, 0 personal PII)* | Medium | **16** | `it3190-mat-019-p01..p13` (`13` pages; `815` dark px on `13/13`), `it3180-mat-078-p01` & `p03` (`2` pages; `4,744` dark px), `it3190-mat-016-p01` (`1` PNG; sibling sweep confirms `818` dark px on **all `13/13` pages**) |
| `LEAK_FOUND` *(top browser print title / suffix, 0 email/path/token)* | Low / Verify | **3** | `it3120-mat-036-p01.png` (3-letter uppercase Moodle site suffix — possible lecturer initials `[NAME]`, verify), `it3180-mat-074-p16.png` (bare MOOC root domain + timestamp), `it3120-mat-023-p01.png` (bare MOOC root domain + timestamp) |
| `OVER_REDACTED` | — | **0** | Confirmed `0 / 53` (initial `it3190-mat-018-p14.png` blank-body flag cleared via raw-PDF comparison: `raw=0.00%` vs `san=0.00%` dark pixels) |
| **Total** | — | **53** | `100%` independently inspected |

### 9.2 Triage Confirmations (Clearing Helper False Positives)

- **`it3190-mat-018-p14.png` (`OVER_REDACTED` → cleared to `VISUAL_PASS`):** Raw unsanitized scan vs sanitized derivative comparison across body band `y=21–94%` yielded **`raw = 0 / 682,550 (0.00%)`** vs **`san = 0 / 682,550 (0.00%)`** dark pixels (`< 245`). Only footer band `y=94–100%` changed (`6.87% → 0.09%`).
- **`it3190-mat-018-p01.png` (sliced line at `y=95.4%` → cleared to `VISUAL_PASS`):** Raw vs sanitized band `y=94–96%` is pixel-identical (`1,195 / 18,700 = 6.39%` on both) — native browser print page-break.
- **`it3180-mat-066-p01/p09/p12.png` (bottom-right mark `x=84–87%, y=76–80%` → cleared to `VISUAL_PASS`):** Top-left `[NAME]`/`[MSSV]` boxes are cleanly wiped. A 3× autocontrasted zoom crop of `p01` (`x=80–92%, y=74–84%`) confirmed ~10×8 LCD subpixels of monitor dust/smudge, not a legible watermark or ID.
- **`it3180-mat-072-p30.png` (cleared top card `y=4–19%` → confirmed `VISUAL_PASS`):** Raw top card (`y=0–22%`) verified `has_quilgo = True, has_question_mark = False, char_len = 185` (strictly Quilgo ID card, no exam question lost).
- **`it3120-mat-035` bare `Daotao.ai` wordmark (`14` navbar pages `p01, p02, p05, p06, p08, p10, p15–p22`):** Shows only the generic platform logo top-left (`x=5–19%, y=3–5%`) with zero subdomain, path, token, username, or avatar; recorded as `VISUAL_PASS` (strip-optional if uniform white navbar is preferred).

### 9.3 Per-File Independent Visual Verification Matrix (`53 / 53`)

| # | Verification PNG | Group | Status | Finding Summary (`0` real PII) |
| ---: | --- | --- | :---: | --- |
| 1 | `it3190-mat-019-p01.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: residual StuDocu i18n key (`messages.downloaded_by`, `0` personal PII/ID) at bottom-center `x=44–56%, y=98.5–99.4%`; margins/MSSV/email clean |
| 2 | `it3190-mat-019-p02.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: same StuDocu i18n key at `x=44–56%, y=98.5–99.4%` (`0` personal PII) |
| 3 | `it3190-mat-019-p03.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: same StuDocu i18n key at `x=44–56%, y=98.5–99.4%` (`0` personal PII) |
| 4 | `it3190-mat-019-p04.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: same StuDocu i18n key at `x=44–56%, y=98.5–99.4%` (`0` personal PII) |
| 5 | `it3190-mat-019-p05.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: same StuDocu i18n key at `x=44–56%, y=98.5–99.4%` (`0` personal PII) |
| 6 | `it3190-mat-019-p06.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: same StuDocu i18n key at `x=44–56%, y=98.5–99.4%` (`0` personal PII) |
| 7 | `it3190-mat-019-p07.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: same StuDocu i18n key at `x=44–56%, y=98.5–99.4%` (`0` personal PII) |
| 8 | `it3190-mat-019-p08.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: same StuDocu i18n key at `x=44–56%, y=98.5–99.5%` (`0` personal PII) |
| 9 | `it3190-mat-019-p09.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: same StuDocu i18n key at `x=44–56%, y=98.5–99.5%` (`0` personal PII) |
| 10 | `it3190-mat-019-p10.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: same StuDocu i18n key at `x=44–56%, y=98.5–99.5%` (`0` personal PII); ID3 table intact |
| 11 | `it3190-mat-019-p11.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: same StuDocu i18n key at `x=44–56%, y=98.5–99.5%` (`0` personal PII) |
| 12 | `it3190-mat-019-p12.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: same StuDocu i18n key at `x=44–56%, y=98.5–99.5%` (`0` personal PII); formulas intact |
| 13 | `it3190-mat-019-p13.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: same StuDocu i18n key at `x=44–56%, y=98.5–99.5%` (`0` personal PII) |
| 14 | `it3190-mat-020-p01.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | MS Forms greeting cleanly cleared; Q1–Q2 & margins spotless |
| 15 | `it3180-mat-066-p01.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | Top-left `[NAME]`/`[MSSV]` (`x=7–20%, y=24–26%`) cleared; Q1 intact; bottom-right smudge cleared via 3× zoom |
| 16 | `it3180-mat-066-p09.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | Top-left `[NAME]`/`[MSSV]` (`x=2–17%, y=19–22%`) cleared; Q8 intact; same monitor smudge cleared |
| 17 | `it3180-mat-066-p12.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | Top-left `[NAME]`/`[MSSV]` (`x=2–12%, y=15–17%`) cleared; Q10 intact; same monitor smudge cleared |
| 18 | `it3180-mat-072-p01.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | MS Forms respondent bar (`x=12–50%, y=7–11%`) cleanly cleared; Q1–Q3 readable |
| 19 | `it3180-mat-072-p30.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | Quilgo ID card (`x=5–95%, y=4–19%`) cleanly cleared; confirmed no exam question text in raw PDF |
| 20 | `it3180-mat-072-p31.png` | `HOLD_PRIVACY` | **`LEAK_FOUND`** | **HIGH:** full lecturer `[NAME]` (`15`-char text layer) survives in dark-red Beamer bottom-left footer (`x=10–23%, y=97–99%`; full bar `x=0–34%, y=95.5–100%`). Identical footer bar repeats on **all `31` pages `p.31–61`**. Body author line already cleared. |
| 21 | `it3180-mat-078-p01.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: Studeersnel/StuDocu platform footer banner `[WATERMARK]` (`x=29–71%, y=95–97.8%`) + 2 tiny unreadable ticks (`y=98%`; `0` name/email/ID); diagram intact |
| 22 | `it3180-mat-078-p02.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | Footer spotless (no banner/ticks); Component & Class diagrams and rubrics intact |
| 23 | `it3180-mat-078-p03.png` | `HOLD_PRIVACY` | `LEAK_FOUND` | Medium: same Studeersnel/StuDocu platform footer banner `[WATERMARK]` (`x=29–71%, y=95–97.8%`) + 2 tiny unreadable ticks (`y=98%`; `0` name/email/ID); rubric intact |
| 24 | `it3120-mat-001-p03.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | Lecturer `[NAME]`/`[EMAIL]`/`[PHONE]` cleanly removed; HUST/SOICT slide title & footer intact |
| 25 | `it3120-mat-035-p01.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; Câu 1 + 4 options intact *(benign bare `Daotao.ai` logo `x=5–19%, y=3–5%`, strip-optional)* |
| 26 | `it3120-mat-035-p02.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; Câu 2 + UML options intact *(same bare wordmark)* |
| 27 | `it3120-mat-035-p03.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; no top navbar; Câu 3 + use-case diagrams intact |
| 28 | `it3120-mat-035-p04.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; no top navbar; Câu 4 class diagram intact |
| 29 | `it3120-mat-035-p05.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; Câu 5 UML connectors intact *(same bare wordmark)* |
| 30 | `it3120-mat-035-p06.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; Câu 6 UML options intact *(same bare wordmark)* |
| 31 | `it3120-mat-035-p08.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; Câu 7 UML options intact *(same bare wordmark)* |
| 32 | `it3120-mat-035-p10.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; Câu 8 connector options intact *(same bare wordmark)* |
| 33 | `it3120-mat-035-p11.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; no navbar logo; Câu 9 + 4 class diagrams intact |
| 34 | `it3120-mat-035-p12.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; no navbar logo; Câu 10 OCL + object diagram intact |
| 35 | `it3120-mat-035-p14.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; no navbar logo; Câu 11 + checkboxes intact |
| 36 | `it3120-mat-035-p15.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; top-right blank; Câu 12 intact *(same bare top-left wordmark, conservatively noted by helper)* |
| 37 | `it3120-mat-035-p16.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; top-right blank; Câu 13 intact *(same bare top-left wordmark)* |
| 38 | `it3120-mat-035-p17.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; top-right blank; Câu 14 intact *(same bare top-left wordmark)* |
| 39 | `it3120-mat-035-p18.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; top-right blank; Câu 15 intact *(same bare top-left wordmark)* |
| 40 | `it3120-mat-035-p19.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; top-right blank; Câu 16 intact *(same bare top-left wordmark)* |
| 41 | `it3120-mat-035-p20.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; Câu 17 intact *(same bare top-left wordmark)* |
| 42 | `it3120-mat-035-p21.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; Câu 18 intact *(same bare top-left wordmark)* |
| 43 | `it3120-mat-035-p22.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; Câu 19 intact *(same bare top-left wordmark)* |
| 44 | `it3120-mat-035-p23.png` | `HOLD_PRIVACY` | `VISUAL_PASS` | `0` PII/URL/print line; header scrolled off; Câu 20 `[XOR]` diagram intact |
| 45 | `it3190-mat-016-p01.png` | `NEEDS_MANUAL_REVIEW` | `LEAK_FOUND` | Medium: residual StuDocu i18n footer stub `[WATERMARK]` (`x=42–58%, y=98–99%`; `0` handle/email/ID). Sibling pixel sweep confirms `818` dark px on **all `13/13` pages** (`p.1–13`). |
| 46 | `it3190-mat-018-p01.png` | `NEEDS_MANUAL_REVIEW` | `VISUAL_PASS` | `0` PII/URL (footer stripped); mid-line clip at `y=95.4%` matches raw PDF (`6.39%` = `6.39%`) |
| 47 | `it3190-mat-018-p14.png` | `NEEDS_MANUAL_REVIEW` | `VISUAL_PASS` | `0` PII/URL (footer dropped `6.87% → 0.09%`); blank body below `y=20.2%` matches raw PDF (`0.00%` = `0.00%`) |
| 48 | `it3180-mat-060-p01.png` | `NEEDS_MANUAL_REVIEW` | `VISUAL_PASS` | `0` PII/URL; bottom print URL & username removed; Q1–Q2 intact |
| 49 | `it3180-mat-074-p01.png` | `NEEDS_MANUAL_REVIEW` | `VISUAL_PASS` | `0` PII/URL/header/footer/watermark; content intact |
| 50 | `it3180-mat-074-p16.png` | `NEEDS_MANUAL_REVIEW` | `LEAK_FOUND` | Low: bare MOOC root domain `[URL]` in top-center browser print title (`x=63–71%, y=1.2–2.0%`) + timestamp (`x=3–11%, y=1.2–2.0%`); `0` personal PII/path/token; bottom URL stripped *(also bare top-left logo `x=5–18%, y=3.3–5.2%`)* |
| 51 | `it3120-mat-023-p01.png` | `NEEDS_MANUAL_REVIEW` | `LEAK_FOUND` | Low: bare MOOC root domain `[URL]` in top-center browser print title (`x=66–74%, y=1.2–2.0%`) + timestamp (`x=3–11%, y=1.2–2.0%`); `0` personal PII/path/token; bottom URL stripped |
| 52 | `it3120-mat-036-p01.png` | `NEEDS_MANUAL_REVIEW` | `LEAK_FOUND` | Low/Verify: 3-letter uppercase Moodle site suffix (possible lecturer initials `[NAME]`) in top-center print title (`x=63–67%, y=1.9–2.8%`) + timestamp (`x=4–12%, y=1.9–2.8%`); `0` URL path/student name; Q1 intact |
| 53 | `it3120-mat-013-p01.png` | `DOCX→PDF` | `VISUAL_PASS` *(LAYOUT_DEFECT)* | Privacy & print chrome clean (`0` PII, `0` `file://`/date/URL header/footer), **but** Vietnamese font-metric diacritic bug on lowercase `ề/ầ/ồ` (left-detached grave + collapsed trailing space across `x=9–54%, y=10–59%`, e.g. `đ ề`, `c ầu`, `đ ồlớp`, `ph ần`) & slightly right-shifted acute on `kế` (`y=35–47%`). Text is already NFC (`combining_marks=0`) — inject explicit Latin+Vietnamese sans/serif `font-family` (`Be Vietnam Pro` / `Helvetica Neue` / `Arial`) and re-render. |

### 9.4 Recommended Targeted Remediation BBoxes (Minimal Re-Pass)

1. **`it3180-mat-072.pdf` (`p.31–61`, HIGH — real PII):** Redact dark-red Beamer bottom-left author cell `x=0.00..0.34*W, y=0.955..1.000*H` (31 pages), then scrub + verify `0` text/stream hits and re-render sample `p.31`, `p.45`, `p.61`.
2. **`it3190-mat-019.pdf` (`p.1–13`, MEDIUM):** Extend bottom-center whiteout to `x=0.40..0.60*W, y=0.974..1.000*H` to remove residual `messages.downloaded_by` stub (`815` dark px → `0`).
3. **`it3190-mat-016.pdf` (`p.1–13`, MEDIUM):** Extend bottom-center whiteout to `x=0.40..0.60*W, y=0.974..1.000*H` (`818` dark px → `0`).
4. **`it3180-mat-078.pdf` (`p.1, p.3`, MEDIUM):** Extend bottom-center whiteout to `x=0.25..0.75*W, y=0.946..1.000*H` to wipe Studeersnel/StuDocu branding banner + 2 faint ticks (`4,744` dark px → `0`).
5. **`it3120-mat-036.pdf` (plus optional `it3180-mat-074` `p.16–22` & `it3120-mat-023` `p.1–21`, LOW):** Strip top browser print header line (`y=0.00..0.031*H`) to eliminate the 3-letter Moodle site suffix, bare root MOOC print title, and timestamps. *(Bare `Daotao.ai` top-left navbar logo `x=0.04..0.20*W, y=0.025..0.055*H` on `it3120-mat-035` is optional.)*
6. **`it3120-mat-013.pdf` (`p.1`, MEDIUM typography):** Re-run offline HTML→Chrome PDF conversion with explicit `font-family` (`Be Vietnam Pro` / `Arial` / `Helvetica Neue`) overriding `textutil`'s default font fallback so lowercase `ề/ầ/ồ/ế` kerning renders cleanly.

---

## 9.0 Round-2 Targeted Remediation Addendum (`exam-viewer`, post-`#70`)

- **Applied (UTC):** `2026-12-09T12:46:31Z` — addressed all `4` actionable items from independent 53/53 visual QA (Section 9 / `#70`), plus cleaned matching top browser-print headers across `6` sibling PDFs (`14` derivatives updated total; `0` raw files touched; `0` real PII echoed).
- **Remaining 4 large browser-print PDFs verified clean of header domains/initials (left untouched):** `it3180-mat-061`, `it3180-mat-064`, `it3180-mat-073` (`dom_found=0`, generic `Quiz <N>: Attempt review` titles only) and `it3180-mat-071` (`dom_found=0`, 2 generic course quiz titles only).

| Material ID | Round-2 Fix Applied | Automated Check | Old `sha8` → New `sha8` | New Bytes (MiB) | Refreshed PNG(s) |
| --- | --- | --- | :---: | ---: | --- |
| `it3180-mat-072` | true-redacted bottom-left Beamer footer bar (x=0.00..0.34, y=0.955..1.00) on all 31 slides (p.31–61) + stripped StructTreeRoot; 0 non-white px, 0 lecturer phrase/token hits across all 61 pages & streams | `max_nonwhite_px=0` (31/31), `txt=0`, `dist_tokens=0`, `stream=0` across all 61p | `88b329d8` → `2c85ebdf` | 3,119,978 (2.98) | `p31, p45, p61` |
| `it3190-mat-019` | true-redacted residual StuDocu messages.downloaded_by footer stub (x=0.38..0.62, y=0.974..1.00) on all 13/13 pages; 0 non-white px, 0 stream hits | `max_nonwhite_px=0` (13/13), `txt=0`, `stream=0` | `10a439a9` → `d8b41276` | 386,710 (0.37) | `p01, p13` *(all `p01–p13` refreshed)* |
| `it3190-mat-016` | true-redacted residual StuDocu messages.downloaded_by footer stub (x=0.38..0.62, y=0.974..1.00) on all 13/13 pages; 0 non-white px, 0 stream hits | `max_nonwhite_px=0` (13/13), `txt=0`, `stream=0` | `8be6b638` → `9794f0ef` | 2,520,176 (2.40) | `p01, p13` |
| `it3180-mat-078` | true-redacted Studeersnel/StuDocu platform banner & ticks (x=0.25..0.75, y=0.946..1.00) on p.1 & p.3; 0 non-white px, 0 stream hits | `max_nonwhite_px=0` (`p.1, p.3`), `txt=0`, `stream=0` | `d0389980` → `b3772932` | 288,442 (0.28) | `p01, p03` |
| `it3120-mat-036` | true-redacted top browser-print header lines (y<=0.032, 46 lines / 23p) | `remaining_top_headers=0`, `meta=[]`, `xmp=0` | `656984f4` → `60df350e` | 1,104,554 (1.05) | `p01` |
| `it3180-mat-074` | true-redacted top browser-print header lines (y<=0.022, 14 lines / 7p, p.16–22) | `remaining_top_headers=0`, `meta=[]`, `xmp=0` | `050af826` → `5c1b790f` | 2,130,286 (2.03) | `p16` |
| `it3120-mat-023` | true-redacted top browser-print header lines (y<=0.022, 36 lines / 18p) | `remaining_top_headers=0`, `meta=[]`, `xmp=0` | `8d9864cb` → `ec293b52` | 1,118,131 (1.07) | `p01` |
| `it3180-mat-067` | true-redacted top browser-print header lines (y<=0.022, 38 lines / 19p) | `remaining_top_headers=0`, `meta=[]`, `xmp=0` | `dbdcfc1f` → `55e0ac1e` | 946,198 (0.90) | `p01` |
| `it3120-mat-026` | true-redacted top browser-print header lines (y<=0.032, 106 lines / 53p) | `remaining_top_headers=0`, `meta=[]`, `xmp=0` | `e6a1153e` → `74ee74bf` | 1,497,051 (1.43) | `p01` |
| `it3120-mat-037` | true-redacted top browser-print header lines (y<=0.031, 16 lines / 8p) | `remaining_top_headers=0`, `meta=[]`, `xmp=0` | `f96c6743` → `e56aa1b1` | 509,942 (0.49) | `p01` |
| `it3120-mat-027` | true-redacted top browser-print header lines (y<=0.032, 22 lines / 11p) | `remaining_top_headers=0`, `meta=[]`, `xmp=0` | `70956980` → `e0316725` | 382,330 (0.36) | `p01` |
| `it3180-mat-060` | true-redacted top browser-print header lines (y<=0.022, 24 lines / 12p) | `remaining_top_headers=0`, `meta=[]`, `xmp=0` | `e2473584` → `82021218` | 465,687 (0.44) | `p01` *(canonical for `mat-069`)* |
| `it3180-mat-063` | true-redacted top browser-print header lines (y<=0.022, 40 lines / 20p) | `remaining_top_headers=0`, `meta=[]`, `xmp=0` | `145dfc3d` → `6b195156` | 1,815,082 (1.73) | `p01` |
| `it3120-mat-013` | rebuilt clean semantic UTF-8 NFC HTML directly from DOCX word/document.xml rendered in Be Vietnam Pro (1p A4, zero Times-Roman fallback kerning bugs) | `1` A4 page, `Be Vietnam Pro` embedded (`0` Times-Roman), NFC intact | `92af90af` → `0821a29a` | 45,233 (0.04) | `p01` |

- **Updated post-remediation totals:** `25` derivatives = `86,006,142 B` (**`82.02 MiB`**); `G1+G2+G5` = `140.51 MiB`; `G1–G5` = `224.45 MiB`; `G1–G6` = **`234.58 MiB`**, max **`17.79 MiB`** (`it3180-mat-064`).


## 9.1 Round-2 Independent Visual Re-Verification (`19 / 19` Refreshed PNGs — `qa-release`)

- **Audited (UTC):** `2026-12-09T12:47–12:49Z` by `qa-release` via **3 independent read-only parallel vision helpers** (`redact-r2-1`..`redact-r2-3`, shards `7+6+6 = 19` PNGs; all 3 terminated immediately and verified `killed: true`) plus independent PyMuPDF `150 DPI` zone pixel & text checks.
- **Original Round-1 Findings Status:** **`4 / 4` items (`13 / 13` targeted refreshed PNGs, `100%` of `7/7` `HOLD_PRIVACY` PDFs, and `it3120-mat-013` `Be Vietnam Pro` typography) — `VISUAL_PASS` (`0` surviving leaks, `0` over-redactions, `0` Vietnamese kerning defects).**
  - Independent PyMuPDF `150 DPI` checks (`dark < 245` / extracted text chars):
    - `it3180-mat-072` (`2c85ebdf`, `p.31–61`, `x=0.00..0.34, y=0.955..1.00`): **`0` dark px, `0` text chars across `31 / 31` pages**.
    - `it3190-mat-019` (`d8b41276`, `p.1–13`, `x=0.38..0.62, y=0.974..1.00`): **`0` dark px, `0` text chars across `13 / 13` pages**.
    - `it3190-mat-016` (`9794f0ef`, `p.1–13`, `x=0.38..0.62, y=0.974..1.00`): **`0` dark px, `0` text chars across `13 / 13` pages**.
    - `it3180-mat-078` (`b3772932`, `p.1, p.3`, `x=0.25..0.75, y=0.946..1.00`): **`0` dark px, `0` text chars** inside box *(cosmetic ~1px light-gray outer patch border seam at `x≈24.8%` & `x≈75.0%`, `y≈94.6–98.3%`; zero text/logo/PII)*.
    - `it3120-mat-013` (`0821a29a`, `1` A4 page, `45,233 B`): NFC `True` (`1,246` chars), embedded `BeVietnamPro-{Regular,SemiBold,Bold,Black}` (`0` `Times-Roman`), Vietnamese diacritics verified crisp.
- **Bonus Sibling Inspection (`6` extra `-p01` PNGs):** `4 / 6` **`VISUAL_PASS`**; **`2 / 6` minor NEW finding** — Moodle breadcrumb course-shortname `it3120-[NAME]` plain blue underlined text (**`0` clickable URI links**):
  - `it3120-mat-026` (`74ee74bf`): `3` pages (`p.1, p.19, p.37`; `[NAME]` suffix at `x=9.8–14.9%, y=13.4–14.6%` on `p.1`).
  - `it3120-mat-037` (`e56aa1b1`): `1` page (`p.1`; `[NAME]` suffix at `x=9.8–14.9%, y=12.0–13.0%`).

| # | Refreshed PNG | Scope | Round-2 Status | Summary (`0` real PII) |
| ---: | --- | --- | :---: | --- |
| 1 | `it3180-mat-072-p31.png` | `HOLD_PRIVACY` (R1 HIGH) | `VISUAL_PASS` | Bottom-left Beamer footer pure white, `0` `[NAME]` glyphs; middle/right footer (`1 / 31`) intact |
| 2 | `it3180-mat-072-p45.png` | `HOLD_PRIVACY` (R1 HIGH) | `VISUAL_PASS` | Bottom-left Beamer footer pure white, `0` `[NAME]` glyphs; Q14 UML diagram & `15 / 31` intact |
| 3 | `it3180-mat-072-p61.png` | `HOLD_PRIVACY` (R1 HIGH) | `VISUAL_PASS` | Bottom-left Beamer footer pure white, `0` `[NAME]` glyphs; Q30 UML diagram & `31 / 31` intact |
| 4 | `it3190-mat-019-p01.png` | `HOLD_PRIVACY` (R1 MED) | `VISUAL_PASS` | Bottom-center pure white, `0` StuDocu stub; nav grid `1–40` & questions intact |
| 5 | `it3190-mat-019-p13.png` | `HOLD_PRIVACY` (R1 MED) | `VISUAL_PASS` | Bottom-center pure white, `0` StuDocu stub; questions/options intact |
| 6 | `it3190-mat-016-p01.png` | `NEEDS_MANUAL_REVIEW` (R1 MED) | `VISUAL_PASS` | Bottom-center pure white, `0` StuDocu stub; Q1–Q3 & slide intact |
| 7 | `it3190-mat-016-p13.png` | `NEEDS_MANUAL_REVIEW` (R1 MED) | `VISUAL_PASS` | Bottom-center pure white, `0` StuDocu stub; Q40 & anonymous score intact |
| 8 | `it3180-mat-078-p01.png` | `HOLD_PRIVACY` (R1 MED) | `VISUAL_PASS` *(cosmetic)* | Interior pure white, `0` banner/logo/text/PII; diagram & `Trang 1` intact *(faint ~1px vertical hairline at outer edge `x≈24.8%, 75.0%`, strip-optional via `x=0.23..0.77`)* |
| 9 | `it3180-mat-078-p03.png` | `HOLD_PRIVACY` (R1 MED) | `VISUAL_PASS` *(cosmetic)* | Interior pure white, `0` banner/logo/text/PII; rubric & `Trang 3` intact *(same faint ~1px outer hairline at `x≈24.8%, 75.0%`)* |
| 10 | `it3120-mat-036-p01.png` | `NEEDS_MANUAL_REVIEW` (R1 LOW) | `VISUAL_PASS` | Top strip (`y=0–3.1%`) & bottom URL blank white; generic `it3120` breadcrumb & Q1 intact |
| 11 | `it3180-mat-074-p16.png` | `NEEDS_MANUAL_REVIEW` (R1 LOW) | `VISUAL_PASS` | Top strip & bottom URL blank white; right user slot blank *(benign bare `Daotao.ai` logo `y=3.4–5.1%`)* |
| 12 | `it3120-mat-023-p01.png` | `NEEDS_MANUAL_REVIEW` (R1 LOW) | `VISUAL_PASS` | Top strip & bottom URL blank white; nav grid `1–24` unclipped; benign 6-digit section codes only |
| 13 | `it3120-mat-013-p01.png` | `DOCX→PDF` (R1 MED UX) | `VISUAL_PASS` | Crisp A4 `Be Vietnam Pro` render; lowercase `ề/ầ/ồ/ế` diacritics & spacing clean; `0` print headers/footers; `0` PII |
| 14 | `it3180-mat-067-p01.png` | Sibling print header | `VISUAL_PASS` | Top strip & bottom URL blank white; `0` PII *(benign bare `Daotao.ai` logo)* |
| 15 | `it3120-mat-027-p01.png` | Sibling print header | `VISUAL_PASS` | Top strip & bottom URL blank white; Q1 intact; `0` PII |
| 16 | `it3180-mat-060-p01.png` | Sibling print header | `VISUAL_PASS` | Top strip & bottom URL blank white; default gray avatar only; generic HUST BK-LMS banner; non-personal 6-digit section code |
| 17 | `it3180-mat-063-p01.png` | Sibling print header | `VISUAL_PASS` | Top strip & bottom URL blank white; default gray avatar only; generic HUST BK-LMS banner; non-personal 6-digit section code |
| 18 | `it3120-mat-026-p01.png` | Sibling print header | `LEAK_FOUND` *(new, Low/Med)* | Top strip (`y=0–3.1%`) & bottom URL clean (`total_uri_links=0`), but blue Moodle breadcrumb course-shortname `it3120-[NAME]` appears at `x=9.8–14.9%, y=13.4–14.6%` (`p.1, p.19, p.37`). |
| 19 | `it3120-mat-037-p01.png` | Sibling print header | `LEAK_FOUND` *(new, Low/Med)* | Top strip (`y=0–3.1%`) & bottom URL clean (`total_uri_links=0`), but blue Moodle breadcrumb course-shortname `it3120-[NAME]` appears at `x=9.8–14.9%, y=12.0–13.0%` (`p.1` only). |

- **Aggregate Round-2 Status (`19 / 19`):** `17` `VISUAL_PASS` (incl. `13 / 13` original R1 remediation targets + `4 / 6` bonus siblings; `2` with cosmetic ~1px patch-edge hairline noted) · **`2`** `LEAK_FOUND` (new sibling Moodle breadcrumb `it3120-[NAME]` plain text, `0` URI links, strictly `4` pages total across `it3120-mat-026` [`p.1, 19, 37`] & `it3120-mat-037` [`p.1`]) · **`0`** `OVER_REDACTED`.

### Round-2b Micro-Pass Addendum (`exam-viewer`, `2026-12-09T12:54:27Z`)

- `it3120-mat-026` (`74ee74bf` → **`ba690185`**, `1,497,027 B`, `53p`): true-redacted plain-text Moodle breadcrumb suffix `-[NAME]` on `p.1, p.19, p.37` (generic `it3120 /` preserved; `0` suffix hits across all 53 pages, xref streams & raw bytes; `0` URI links; `0` px `<255` at `135/150 DPI`; refreshed `it3120-mat-026-p01.png`).
- `it3120-mat-037` (`e56aa1b1` → **`623cfcf3`**, `509,944 B`, `8p`): true-redacted plain-text Moodle breadcrumb suffix `-[NAME]` on `p.1` (generic `it3120 /` preserved; `0` suffix hits across all 8 pages, xref streams & raw bytes; `0` URI links; `0` px `<255` at `135/150 DPI`; refreshed `it3120-mat-037-p01.png`).
- `it3180-mat-078` (`b3772932` → **`1afc198c`**, `284,666 B`, `3p`): widened bottom-center redaction on `p.1` & `p.3` (`x=0.23..0.77, y=0.944..1.00`, removed stroked white patch vector; `0` px `<255` across `x=0.20..0.80, y=0.935..1.00` at `135/150/200 DPI` and PNG extrema `255..255`; `0` stub stream hits; `Trang 1/3` preserved; refreshed `it3180-mat-078-p01.png` & `it3180-mat-078-p03.png`).

### Round-2b Independent Visual QA Sign-Off (`qa-release`, `2026-12-09T12:55Z` — **`62 / 62 VISUAL_PASS`**)

- `it3120-mat-026-p01.png` (`ba690185`, sha matched): **`VISUAL_PASS`** — `it3120 / Đề thi kíp 3` clean, `-[NAME]` gone; independent check `bc_hits=[]` across `53/53` pages, `links=0`.
- `it3120-mat-037-p01.png` (`623cfcf3`, sha matched): **`VISUAL_PASS`** — `it3120 / ExamDemo / Preview` clean, `-[NAME]` gone; independent check `bc_hits=[]` across `8/8` pages, `links=0`.
- `it3180-mat-078-p01.png` (`1afc198c`, sha matched): **`VISUAL_PASS`** — bottom strip pure white (`0` banner, `0` ticks, `0` 1px outer seam; `nonwhite_lt255=0` at `150 DPI` across `x=0.20..0.80, y=0.935..1.00` on both `p.1` & `p.3`), diagram/rubric/`Trang 1` intact.
- **Final Combined Visual QA Verdict:** **`62 / 62` uniquely inspected PNGs `VISUAL_PASS`** (`0` surviving PII leaks, `0` residual watermarks/stubs, `0` print-header leaks, `0` `OVER_REDACTED`, `0` DOCX Vietnamese typography defects).
