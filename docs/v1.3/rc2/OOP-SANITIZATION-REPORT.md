# IT3100 (OOP) Sanitization, True Redaction & Large-PDF Optimization Report — RC2

- **Generated (UTC):** `2026-12-09T21:45:00Z`
- **Reproducible Pipeline:** [`scripts/it3100_publish_materials.py`](../../../scripts/it3100_publish_materials.py)
- **Derivative Directory (gitignored):** `.sanitized-materials/it3100/` (`19` verified PDF derivatives + `remediation-index.json` in `.sanitized-materials/` and `.sanitized-materials/it3100/`)
- **Raw Source Preservation:** `Subjects/OOP IT3100/` accessed strictly read-only (`0` writes, moves, renames, or deletes).
- **Zero-PII Guarantee:** Zero raw personal names, emails, 8-digit MSSVs, phone numbers, internal URL tokens, or local filesystem paths are logged in this report.

---

## 1. Summary of All `19` Generated IT3100 Derivatives

| Pipeline | Count | Material IDs | Method | Post-Save Automated & OCR PII Hits |
| --- | ---: | --- | --- | :---: |
| **A. Large-PDF Optimization (`< 20 MiB`)** | 2 | `m002`, `m011` | Embedded bitmap downsampling (`max_dim=1280`, 4:4:4 JPEG q=84 for opaque slides / 256-color palette PNG for genuine alpha), 100% vector text & page count preserved, metadata scrubbed | **0** |
| **B. True Permanent Pixel Redaction** | 3 | `m019`, `m026`, `m034` | `m019`: Pillow direct pixel overwrite + EXIF/ICC/Photoshop strip → 1p PDF; `m026` & `m034`: PyMuPDF `add_redact_annot(..., fill=(1,1,1))` + `apply_redactions(images=PDF_REDACT_IMAGE_PIXELS)` | **0** *(20/20 pages re-OCR'd via Apple Vision)* |
| **C. Metadata / MSSV / Link / `/T` Scrubbing** | 8 | `m016`, `m023`, `m027`, `m029`, `m035`, `m036`, `m045`, `m049` | Scrubbed info dict (`Author`, `Title`), XMP XML, `StructTreeRoot`, sensitive URI link annotations (`study.soict.ai`, `go.microsoft.com`), and 67 `/T` annotation author titles; verified 0 residual bytes across all decompressed xref streams | **0** |
| **D. Clean HUST JPG → Single-Page PDF** | 6 | `m017`, `m018`, `m020`, `m021`, `m032`, `m047` | Pillow `exif_transpose` + pixel copy into fresh RGB image (0 EXIF/ICC/Photoshop chunks) → A4-width single-page PDF (`%PDF-`) | **0** |
| **TOTAL DERIVATIVES** | **19** | | All saved fresh (`garbage=4, deflate=True, clean=True`), all `<= 20 MiB` | **0 / 19** |

---

## 2. Large-PDF Optimization Results (`R2.5` — Target `< 20 MiB`)

Both oversized HUST IT3100 official lecture slide decks (`m002` at `46.92 MiB` and `m011` at `44.65 MiB`) contained ~`42–44 MiB` of bloated PowerPoint-exported 2500–3170px bitmap PNGs paired with redundant grayscale SMask streams, while all vector fonts, Java syntax text, and UML vector paths accounted for only `~2.7 MiB`.

| Material ID | Pages (Before → After) | Text Layer Chars (Before → After) | Raw Size | Optimized Size | Size Reduction | Images Processed | Visual Crispness QA |
| --- | :---: | :---: | ---: | ---: | ---: | :---: | :---: |
| `it3100-mat-002` (`Bai 02 - Java & UML`) | **98 → 98** | **26,419 → 26,419** *(100% exact)* | `46.92 MiB` (`49,197,209 B`) | **`9.06 MiB`** (`9,501,242 B`) | **-80.7%** | 179/179 | **VISUAL_PASS** (`p.15`, `p.78` verified crisp text, diagrams & logos) |
| `it3100-mat-011` (`Bai 11 - JavaFX`) | **101 → 101** | **31,879 → 31,879** *(100% exact)* | `44.65 MiB` (`46,817,287 B`) | **`6.82 MiB`** (`7,154,766 B`) | **-84.7%** | 142/142 | **VISUAL_PASS** (`p.20`, `p.65` verified crisp JavaFX code & Eclipse UI) |

- **No page splitting needed:** Both decks sit comfortably below `10 MiB` (`< 50%` of the `20 MiB` target and `< 40%` of Cloudflare's `25 MiB` cap), preserving exact 1:1 page numbering for all `36` question/lesson `sourceRefs` pointing to `m002` and `m011`.

---

## 3. Permanent Pixel Redaction & Post-Redaction Vision OCR (`m019`, `m026`, `m034`)

All pixel redactions permanently overwrite underlying bitmap pixel buffers (NOT removable overlay rectangles). Every redacted page (`20` pages total) was re-scanned sequentially with native Apple Vision OCR (`VNRecognizeTextRequest`, `vi-VT` + `en-US`) AND visually inspected via rendered PNGs in `.extracted/it3100/pub-verify/`.

| Material ID | Pages | Redacted Regions (Normalized) | Method | Post-Redaction Vision OCR | Visual QA |
| --- | ---: | --- | --- | :---: | :---: |
| `it3100-mat-019` (`cuối kì 20172.jpg` → PDF) | 1 → 1 | Student info box (`x=10.5–70.5%, y=5.5–11.2%`) + signature box (`x=76.5–95.0%, y=6.6–10.4%`) | Direct Pillow RGB pixel wipe `(255,255,255)` + strip ICC/Photoshop → 1p PDF | **1/1p, 0 hits** | **VISUAL_PASS** (`ĐỀ THI 20172` & all stems intact) |
| `it3100-mat-026` (`cuối kì 20231.pdf`) | 2 → 2 | p.1: top peeking paper edge (`y=0–6.8%`), student Name/MSSV/STT box (`x=10.5–62.5%, y=8.8–14.8%`), signature box (`x=70–81.5%, y=10.4–15.2%`) | PyMuPDF `add_redact_annot` + `apply_redactions(images=PDF_REDACT_IMAGE_PIXELS)` | **1/1p, 0 hits** | **VISUAL_PASS** (`ĐỀ THI K66` & UML diagram intact; p.2 verified clean) |
| `it3100-mat-034` (`thi thử 20222.pdf`) | 18 → 18 | p.1–18: bottom internal `https://soict.daotao.ai/...` MOOC URL footer strip (`y=87.5–92.0%`; body text ends `<= 86.0%` on all 18p) | PyMuPDF `add_redact_annot` + `apply_redactions(images=PDF_REDACT_IMAGE_PIXELS)` | **18/18p, 0 hits** | **VISUAL_PASS** (`p.1`, `p.18` spotless margin, 0 clipped text) |

---

## 4. Metadata, Link & Annotation-Author Sanitization (`8` HUST PDFs)

| Material ID | `sourceKind` | Pages | Raw → Out (KiB) | Specific Remediations Applied | Xref Stream Seed Hits After |
| --- | --- | ---: | :---: | --- | :---: |
| `it3100-mat-027` | `redacted_derivative` | 95 | 5,588 → 5,498 | Scrubbed student full name & 8-digit MSSV from PDF `Author`, XMP XML, `StructTreeRoot`; visually verified image-only `p.75, p.80` clean | **0** |
| `it3100-mat-029` | `redacted_derivative` | 36 | 299 → 257 | Scrubbed student full name & 8-digit MSSV from PDF `Author`, XMP XML, `StructTreeRoot` (serves alias `m028` too) | **0** |
| `it3100-mat-016` | `sanitized_derivative` | 58 | 908 → 663 | Scrubbed PDF `Author`, `Subject`, XMP XML & `StructTreeRoot` | **0** |
| `it3100-mat-023` | `sanitized_derivative` | 17 | 1,044 → 778 | Deleted 4 internal `study.soict.ai` URI link annotations + scrubbed metadata/XMP/`StructTreeRoot` | **0** |
| `it3100-mat-035` | `sanitized_derivative` | 170 | 7,846 → 2,734 | Deleted 4 `go.microsoft.com/fwlink` MS Forms links + scrubbed `producer`/metadata/`StructTreeRoot` | **0** |
| `it3100-mat-036` | `sanitized_derivative` | 7 | 494 → 417 | Scrubbed personal `Author`, XMP, `StructTreeRoot` AND stripped `/T` author title from all **67/67** annotations (preserving study highlights) | **0** |
| `it3100-mat-045` | `sanitized_derivative` | 2 | 30 → 30 | Scrubbed PDF `Author` & metadata | **0** |
| `it3100-mat-049` | `sanitized_derivative` | 1 | 181 → 174 | Scrubbed lecturer initials `Author`, `Title`, XMP & `StructTreeRoot` | **0** |

---

## 5. Clean HUST JPG → Single-Page PDF Conversions (`6` Files) & `18` `raw_clean` Deep Sweep

- **6 Clean HUST JPG → PDF Derivatives (`m017`, `m018`, `m020`, `m021`, `m032`, `m047`):** Visually verified on contact sheet (`jpgs-6clean.png`) — 0 handwritten student names or MSSVs (`m032` contains only mathematical scratch notes). Stripped all EXIF (`m017, m032`), ICC, and Photoshop (`m021`) metadata chunks before embedding into single-page PDFs (`79–584 KiB` each, `%PDF-` verified).
- **18 `raw_clean` HUST PDFs (`m001,003–010,012,022,030,031,033,042,043,046,048`):** Deep-swept across extracted text, URI links, annotations, widgets, embedded files, info metadata, and XMP (`0` hits). All 21 scanned Moodle frames of `m022`, all 5 pages of `m033` (blank printed `MSSV:` / `Họ và tên:` boxes), and both pages of `m048` were visually audited clean.
- **Privacy Catch on `it3100-mat-024` (Prevented Leak):** Visual inspection of `p.63` caught a live exam-room camera photo showing BOTH a browser URL bar (`activate_block_id=block-v1:SoICT+Exam2022-2+IT3100...`) AND a printed exam-desk attendance/ID sheet (`MSSV`/`Mã HP`) visible under the keyboard. Because `m024` has **0 pack references**, it was conservatively held as `PENDING_OWNER_REVIEW` (recommending `LOCAL_ONLY`) rather than published.
