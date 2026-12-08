# Source Audit & Byte-Level Inventory — Exam Studio v1.0 (W0-SRC)

- **Generated (UTC):** `2026-12-08T20:42:28Z`
- **Mode:** Strictly READ-ONLY (zero files moved, renamed, edited, or deleted inside source folders)
- **Inspectors:** `scripts/pdf_inspect.swift` (macOS native `PDFKit`) + `/opt/anaconda3/bin/python3` (`PyMuPDF/fitz` cross-check, 0 page mismatches) + macOS `Vision` OCR probe (`vi-VT`/`en-US`, `.accurate`) on sample scanned pages
- **Archives (`.zip`/`.rar`/`.7z`):** `0` found
- **Machine-readable artifacts:** [`SOURCE-INVENTORY.json`](./SOURCE-INVENTORY.json), [`SOURCE-COVERAGE-LEDGER.json`](./SOURCE-COVERAGE-LEDGER.json), [`PUBLICATION-MANIFEST.json`](../content/PUBLICATION-MANIFEST.json)

## 1. Tổng quan theo học phần

| Subject | Folder | Total Files | Unique | Exact Dups (Bytes Saved) | Total Size | PDF Pages (Unique) | FULL_TEXT (files / p) | PARTIAL_TEXT (files / p) | SCANNED (files / p) | Est. OCR Pages | Corrupt / Enc |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **IT3190** | `ML&DM IT3190/` | 20 | 20 | 0 (0 B) | 55.13 MiB | 573 (573) | 16 / 499 | 1 / 13 | 3 / 61 | 74 | 0 / 0 |
| **IT3180** | `CNPM IT3180/` | 83 | 82 | 1 (609.4 KiB) | 150.05 MiB | 2638 (2626) | 74 / 1659 | 5 / 851 | 4 / 128 | 240 | 0 / 0 |
| **IT3120** | `PTTKHT IT3120/` | 38 | 38 | 0 (0 B) | 40.21 MiB | 801 (801) | 33 / 694 | 3 / 61 | 1 / 46 | 63 | 0 / 0 |
| **TOTAL** | **3 folders** | **141** | **140** | **1 (609.4 KiB)** | **245.39 MiB** | **4012 (4000)** | **123 / 2852** | **9 / 925** | **8 / 235** | **377** | **0 / 0** |

> Note: Non-PDF file count = **1** (`PTTKHT IT3120/Slide/NoiDungBaoCaoBTL.docx`, 15.1 KB, 44 non-empty paragraphs). Largest file = **18.61 MiB** (`CNPM IT3180/Đáp án quiz hàng tuần.pdf`, under Cloudflare Workers Static Assets 25 MiB limit).

## 2. Phân loại nội dung (đếm trên tệp **unique** = 140)

| Content Classification | IT3190 | IT3180 | IT3120 | Total Unique | Duplicate Aliases |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ORIGINAL_FINAL_EXAM` | 5 | 7 | 15 | **27** | 0 |
| `SAMPLE_EXAM` | 0 | 5 | 7 | **12** | 0 |
| `MIDTERM_EXAM` | 1 | 2 | 1 | **4** | 1 |
| `LMS_QUIZ` | 0 | 4 | 1 | **5** | 0 |
| `QUIZ_ANSWER_KEY` | 0 | 3 | 0 | **3** | 0 |
| `ANSWER_KEY` | 0 | 2 | 0 | **2** | 0 |
| `SLIDE` | 13 | 38 | 12 | **63** | 0 |
| `EXERCISE_OR_LAB` | 0 | 21 | 0 | **21** | 0 |
| `SYLLABUS_OR_ADMIN` | 1 | 0 | 2 | **3** | 0 |
| **TOTAL** | **20** | **82** | **38** | **140** | **1** |

- **Related HUST course codes found inside source packs (all syllabus-aligned, kept in scope):**
  - `IT3191E` (English-track ML&DM): `it3190-mat-018` (`Học máy - cuối kì 20222.pdf`, verified via Vision OCR p1).
  - `IT4082` / `IT4082E` (Kỹ thuật phần mềm — shares HUST BDP-ELearning modules with IT3180): `it3180-mat-060`/`069`, `061`, `063`, `076`, `078`.
  - `IT3120E`: `it3120-mat-025` (`Thi-it3120E-2k4hk1-pub`).
- **Midterm exams found inside exam folders (4 unique files + 1 dup):** `it3190-mat-020`, `it3180-mat-060` (dup `069`), `it3180-mat-068`, `it3120-mat-029`. Tagged `MIDTERM_EXAM` for supplementary concept practice only (no standalone midterm mode in Exam Studio v1.0).

## 3. Trùng lặp SHA-256 & Near-duplicates / Bản gộp

### 3.1 Exact SHA-256 duplicate (1 cặp — tiết kiệm 609.4 KiB / 623,986 bytes)

| Canonical ID | Canonical Path | Duplicate Alias ID | Duplicate Alias Path | Size | SHA-256 (16 hex) |
| --- | --- | --- | --- | ---: | --- |
| `it3180-mat-060` | `CNPM IT3180/Tổng hợp quiz/Công-nghệ-phần-mềm-giữa-kì-20242.pdf` | `it3180-mat-069` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - giữa kì 20242.pdf` | 609.4 KiB | `a71e4d298d65fe41…` |

### 3.2 Near-duplicates & Merged Supersets (khác SHA-256, cần chống trùng câu hỏi ở Wave 2)

| Group ID | Subject | Relationship | Preferred ID | Member IDs | Details |
| --- | --- | --- | --- | --- | --- |
| `ndup-it3180-weekly-quiz` | `it3180` | `RECOMPRESSED_NEAR_DUPLICATE` | `it3180-mat-064` | `it3180-mat-064`, `it3180-mat-073` | Both are 275-page exports of BL-IT3180-157489 weekly Moodle quizzes (same export timestamp 9/23/25 7:00 PM; avg word Jaccard 0.8703). it3180-mat-064 (18.61 MiB / 19.51 MB, Pdftools SDK, 235,619 chars, 22 pages <40 chars) has higher fidelity than it3180-mat-073 (10.06 MiB / 10.55 MB, iLovePDF re-compressed, 209,845 chars, 42 pages <40 chars). |
| `ndup-it3180-lms-quiz-cross-course` | `it3180` | `PARTIAL_OVERLAP_COMPLEMENTARY` | `it3180-mat-064` | `it3180-mat-064`, `it3180-mat-061` | 35 shared weekly Quiz IDs across BL-IT3180 (064) and BL-IT4082 (061), but complementary text layers: 064 has Ch.1 & Ch.3 in text (Ch.9 as images), whereas 061 has Ch.9 in text (Ch.3 as images). Deduplicate per question in Wave 2. |
| `ndup-it3180-20191-20201-merged` | `it3180` | `MERGED_SUPERSET` | `it3180-mat-082` | `it3180-mat-082`, `it3180-mat-083`, `it3180-mat-065`, `it3180-mat-081` | Both 7-page PDFs (it3180-mat-065 & it3180-mat-081) are merged compilations of standalone it3180-mat-082 (20191 Đề 1, 4p) + it3180-mat-083 (20201 Đề 2, 3p). |
| `ndup-it3120-20221-merged` | `it3120` | `MERGED_SUPERSET_AND_REEXPORT` | `it3120-mat-022` | `it3120-mat-022`, `it3120-mat-015`, `it3120-mat-016`, `it3120-mat-017` | oosad-pp2-1 (1).pdf (276 KB) and oosad-pp2-1.pdf (254 KB) have identical extracted text (4,283 chars). cuối kì 20221.pdf (8p, 8,576 chars) is the exact merged PDF of oosad-pp2-1 (p1–4, Đề Lẻ) + oosad-pp2-2 (p5–8, Đề Chẵn). |
| `ndup-it3120-20202-exam-plus-scan` | `it3120` | `CLEAN_SUBSET_OF_PII_FILE` | `it3120-mat-038` | `it3120-mat-038`, `it3120-mat-019` | Pages 1–2 of it3120-mat-019 are text-identical to clean standalone it3120-mat-038 (without the 12 pages of student handwritten exam photos containing PII). |

## 4. Danh sách PDF cần OCR (`SCANNED_IMAGE_ONLY` & `PARTIAL_TEXT`)

| ID | Subject | Status | Pages | 0-Text Pages | OCR Est. | Answers | Path | Notes |
| --- | --- | --- | ---: | ---: | ---: | --- | --- | --- |
| `it3190-mat-015` | `it3190` | `SCANNED_IMAGE_ONLY` | 7 | 7 | **7** | `COMMUNITY_OR_STUDENT` | `ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20211.pdf` | 7 full-page image scans (44 embedded images). PDFKit yields 0 chars; PyMuPDF detects 1 short student… |
| `it3190-mat-016` | `it3190` | `PARTIAL_TEXT` | 13 | 0 | **13** | `COMMUNITY_OR_STUDENT` | `ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20212.pdf` | All 13 pages contain Moodle question screenshot images; text layer holds only typed student explanat… |
| `it3190-mat-017` | `it3190` | `SCANNED_IMAGE_ONLY` | 40 | 40 | **40** | `COMMUNITY_OR_STUDENT` | `ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20221.pdf` | 40 image-only Moodle screenshot pages (1 image/page), zero text layer. Student tick markings appear … |
| `it3190-mat-018` | `it3190` | `SCANNED_IMAGE_ONLY` | 14 | 14 | **14** | `NONE` | `ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20222.pdf` | 14 image-only pages (46 images). Header identifies related course code IT3191E (English-track ML&DM … |
| `it3180-mat-061` | `it3180` | `PARTIAL_TEXT` | 254 | 30 | **30** | `EMBEDDED_IN_QUIZ` | `CNPM IT3180/Tổng hợp quiz/Công-nghệ-phần-mềm-quiz-LMS-kì-20242-VN.pdf` | 254 pages: 224 full-text pages (~390 Moodle questions across 41 quizzes including Ch.9 Quiz 0901–090… |
| `it3180-mat-062` | `it3180` | `SCANNED_IMAGE_ONLY` | 35 | 35 | **35** | `EMBEDDED_IN_QUIZ` | `CNPM IT3180/Tổng hợp quiz/Quiz.pdf` | 35 image-only pages (58 embedded images), zero text layer. OCR confirms embedded 'Correct' result in… |
| `it3180-mat-064` | `it3180` | `PARTIAL_TEXT` | 275 | 22 | **22** | `EMBEDDED_IN_QUIZ` | `CNPM IT3180/Đáp án quiz hàng tuần.pdf` | 275 pages: 253 full-text pages (~455 Moodle questions across 42 quizzes including Ch.1 & Ch.3 in tex… |
| `it3180-mat-066` | `it3180` | `PARTIAL_TEXT` | 25 | 23 | **23** | `NONE` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - cuối kì 20211.pdf` | 25 pages: p1–23 are 0-char image screenshots requiring OCR; p24–25 are full-text official written fi… |
| `it3180-mat-070` | `it3180` | `SCANNED_IMAGE_ONLY` | 2 | 2 | **2** | `NONE` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - phần tự luận cuối kì 20231.pdf` | 2 image-only pages, zero text layer. Exam date 18/01/2024 falls in semester 20231 (OCR reads header … |
| `it3180-mat-073` | `it3180` | `PARTIAL_TEXT` | 275 | 22 | **22** | `EMBEDDED_IN_QUIZ` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz LMS.pdf` | Do not double-extract questions already taken from it3180-mat-064. |
| `it3180-mat-074` | `it3180` | `PARTIAL_TEXT` | 22 | 15 | **15** | `NONE` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - thi thử kì 20221.pdf` | 22 pages: p1–15 have 0 text chars (6 raster images + 9 vector-outlined path pages requiring raster O… |
| `it3180-mat-075` | `it3180` | `SCANNED_IMAGE_ONLY` | 88 | 88 | **88** | `UNKNOWN` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - ôn tập cuối kì 20252.pdf` | 88 full-page image scans, zero text layer. Full Vision OCR pass needed in Wave 2/3 to extract questi… |
| `it3180-mat-079` | `it3180` | `SCANNED_IMAGE_ONLY` | 3 | 3 | **3** | `OFFICIAL` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - đáp án phần tự luận cuối kì 20251.pdf` | 3 image-only pages, zero text layer. Vision OCR reads Vietnamese cleanly. |
| `it3120-mat-019` | `it3120` | `PARTIAL_TEXT` | 14 | 12 | **12** | `COMMUNITY_OR_STUDENT` | `PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20202.pdf` | 14 pages: p1–2 text exam + p3–14 handwritten student solution photos containing student full name, 8… |
| `it3120-mat-020` | `it3120` | `SCANNED_IMAGE_ONLY` | 46 | 46 | **46** | `COMMUNITY_OR_STUDENT` | `PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20211.pdf` | 46 full-page image scans. PDFKit yields 0 chars; PyMuPDF detects 1 typed student note on p25 (238 ch… |
| `it3120-mat-023` | `it3120` | `PARTIAL_TEXT` | 21 | 3 | **3** | `NONE` | `PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20222.pdf` | 21 pages: 18 searchable text pages + 3 image-only pages (p10, p11, p21 requiring OCR). Dated 28/07/2… |
| `it3120-mat-035` | `it3120` | `PARTIAL_TEXT` | 26 | 2 | **2** | `NONE` | `PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20242.pdf` | 26 pages: 24 searchable text pages + 1 image-only page (p9) + 1 blank page (p7). Contains 20 occurre… |

## 5. Tính toàn vẹn, Mã hóa & Bất thường Tên tệp / Metadata

- **Corrupt / unreadable files:** `0 / 141` (140/140 PDFs opened cleanly by both macOS `PDFKit` and `PyMuPDF/fitz`, 0 `is_repaired`, 0 `nil` pages, 0 encrypted/locked; 1/1 DOCX valid OOXML ZIP).
- **CoreGraphics stderr note:** Only benign font-mapping debug noise (`.notdef: no mapping`) under `CG_PDF_VERBOSE=1`; no structural damage.
- **macOS NFD Unicode paths:** **54 / 141** files live under macOS NFD decomposed paths (4 Vietnamese subdirectories: `Tổng hợp quiz`, `Đề thi`, `Đề thi cuối kì`, `Đề cuối kỳ`, plus 45 NFD filenames). Always normalize paths with `unicodedata.normalize('NFC', ...)` when indexing and map back to disk via NFD-aware lookup.
- **Filename mojibake:** `0` broken-encoding filenames. Minor naming quirks: `.doc.pdf` double extension (`it3180-mat-082`), `(1)` suffix (`it3180-mat-016`, `it3120-mat-015`), typos `DiscusstionAgile` (`it3180-mat-013`), `Maintaince` (`it3180-mat-051`), `quizz` (`it3180-mat-063`), `FUll` (`it3180-mat-081`), mixed `kì`/`kỳ`.
- **Internal PDF metadata anomalies:**
  - `it3180-mat-074`: PDF title contains TCVN3/Windows-1258 mojibake (`Tr¯c nghiÇm...`).
  - `it3120-mat-014`: pdfTeX title/author drops Vietnamese diacritics (`Nguyn Hu Ðc`).
  - `it3120-mat-001`..`007`, `009`, `010`: stale PowerPoint template title metadata (`Introduction to big data management and processing`).
- **Invisible text-layer characters:** `it3120-mat-019` and `it3120-mat-038` embed frequent `U+200C` (zero-width non-joiner) characters between words — strip `[\u200b\u200c\u200d\ufeff]` before parsing.
- **Non-text answer markings (CRITICAL for Wave 2):**
  - `it3180-mat-076` (`Corrected Mã đề: 1`, 94 MCQs): Auto-Multiple-Choice LaTeX filled vector checkboxes (must inspect PDF vector drawings/renders, not raw text).
  - `it3120-mat-027` (`cuối kì 20251`, 4/4 score): Moodle radio button selections rendered graphically.
  - `it3180-mat-074` (`thi thử 20221`, p1–15): 9 pages use outlined vector paths (`draw_only`, 0 text chars, 0 raster images) — require page rasterization before OCR.

## 6. Tóm tắt quét PII (đã ẩn danh hoàn toàn)

| Subject | `REDACTION_REQUIRED` (unique) | `NEEDS_MANUAL_REVIEW` (unique) | `CLEAN` (unique) | Duplicate Alias |
| --- | ---: | ---: | ---: | ---: |
| **IT3190** | **2** | 4 | 14 | 0 |
| **IT3180** | **3** | 12 | 67 | 1 |
| **IT3120** | **3** | 6 | 29 | 0 |
| **TOTAL** | **8** | **22** | **110** | **1** |

> **Zero raw emails, phone numbers, student IDs, names, or tokens are written in any audit report.** See [`docs/content/PUBLICATION-REVIEW.md`](../content/PUBLICATION-REVIEW.md) for the full 8-file `HOLD_PRIVACY` redaction queue and `NEEDS_MANUAL_REVIEW` checklist (including 2 scanned-image PII leaks caught via Vision OCR on `it3180-mat-066` p1 and `it3120-mat-019` p3!).

## 7. Khuyến nghị công cụ trích xuất cho Wave 2 / Wave 3

| Task | Recommended Tool (Already Installed, Zero Global Installs) | Why |
| --- | --- | --- |
| Searchable PDF text + layout + figure cropping | `/opt/anaconda3/bin/python3` (`PyMuPDF` / `fitz` + `Pillow`) | Instant extraction across 4,012 pages, extracts bounding boxes, vector drawings (AMC checkboxes in `it3180-mat-076`), radio buttons, and high-DPI UML/ML diagram crops. |
| Scanned / image-only / vector-outlined PDF OCR (**377** pages incl. 1 blank p7 in `it3120-mat-035`; **355** excl. `073` re-compression) | macOS native `Swift` + `PDFKit` + `Vision` (`VNRecognizeTextRequest`, `.accurate`, `["vi-VT", "en-US"]`) | Apple Silicon hardware-accelerated, verified accurate on Vietnamese diacritics in W0-SRC OCR probe (canonical locale on macOS 26 is `vi-VT`, per `AGENTS.md`), handles vector-outlined pages (`it3180-mat-074`) via `PDFPage.draw`, offline & free. |
| Standalone PDF inspection (no conda dependency) | `scripts/pdf_inspect.swift` (`swiftc` + `PDFKit`) | Zero external deps; works directly with default `/opt/miniconda3/bin/python3`. |
| DOCX parsing | Python stdlib `zipfile` + `xml.etree.ElementTree` (or macOS `textutil`) | Handles `NoiDungBaoCaoBTL.docx` cleanly with zero deps. |
| Math formulas & complex UML verification | Selective human/LLM review of cropped PNG figures rendered via `fitz` | Avoids OCR hallucination on matrix equations (IT3190) and UML arrows/multiplicities (IT3180/IT3120). |

## 8. Chỉ mục nhanh tệp đề thi / quiz / đáp án (54 tệp non-slide)

| ID | Subject | Class | Sem | Pages | Layer | Answers | PII | Filename |
| --- | --- | --- | --- | ---: | --- | --- | --- | --- |
| `it3190-mat-015` | `it3190` | `ORIGINAL_FINAL_EXAM` | 20211 | 7 | `SCANNED_IMAGE_ONLY` | `COMMUNITY_OR_STUDENT` | `NEEDS_MANUAL_REVIEW` | `Học máy - cuối kì 20211.pdf` |
| `it3190-mat-016` | `it3190` | `ORIGINAL_FINAL_EXAM` | 20212 | 13 | `PARTIAL_TEXT` | `COMMUNITY_OR_STUDENT` | `NEEDS_MANUAL_REVIEW` | `Học máy - cuối kì 20212.pdf` |
| `it3190-mat-017` | `it3190` | `ORIGINAL_FINAL_EXAM` | 20221 | 40 | `SCANNED_IMAGE_ONLY` | `COMMUNITY_OR_STUDENT` | `NEEDS_MANUAL_REVIEW` | `Học máy - cuối kì 20221.pdf` |
| `it3190-mat-018` | `it3190` | `ORIGINAL_FINAL_EXAM` | 20222 | 14 | `SCANNED_IMAGE_ONLY` | `NONE` | `NEEDS_MANUAL_REVIEW` | `Học máy - cuối kì 20222.pdf` |
| `it3190-mat-019` | `it3190` | `ORIGINAL_FINAL_EXAM` | 20242 | 13 | `FULL_TEXT` | `NONE` | `REDACTION_REQUIRED` | `Học máy - cuối kì 20242.pdf` |
| `it3190-mat-020` | `it3190` | `MIDTERM_EXAM` | 20261 | 16 | `FULL_TEXT` | `NONE` | `REDACTION_REQUIRED` | `Học máy - giữa kì 20261.pdf` |
| `it3180-mat-060` | `it3180` | `MIDTERM_EXAM` | 20242 | 12 | `FULL_TEXT` | `EMBEDDED_IN_QUIZ` | `NEEDS_MANUAL_REVIEW` | `Công-nghệ-phần-mềm-giữa-kì-20242.pdf` |
| `it3180-mat-061` | `it3180` | `LMS_QUIZ` | 20242 | 254 | `PARTIAL_TEXT` | `EMBEDDED_IN_QUIZ` | `NEEDS_MANUAL_REVIEW` | `Công-nghệ-phần-mềm-quiz-LMS-kì-20242-VN.pdf` |
| `it3180-mat-062` | `it3180` | `LMS_QUIZ` | — | 35 | `SCANNED_IMAGE_ONLY` | `EMBEDDED_IN_QUIZ` | `NEEDS_MANUAL_REVIEW` | `Quiz.pdf` |
| `it3180-mat-063` | `it3180` | `LMS_QUIZ` | 20242 | 20 | `FULL_TEXT` | `EMBEDDED_IN_QUIZ` | `NEEDS_MANUAL_REVIEW` | `quizz lms ck.pdf` |
| `it3180-mat-064` | `it3180` | `QUIZ_ANSWER_KEY` | 20242 | 275 | `PARTIAL_TEXT` | `EMBEDDED_IN_QUIZ` | `NEEDS_MANUAL_REVIEW` | `Đáp án quiz hàng tuần.pdf` |
| `it3180-mat-065` | `it3180` | `ORIGINAL_FINAL_EXAM` | 20191 | 7 | `FULL_TEXT` | `NONE` | `CLEAN` | `Công nghệ phần mềm - cuối kì 20191.pdf` |
| `it3180-mat-066` | `it3180` | `ORIGINAL_FINAL_EXAM` | 20211 | 25 | `PARTIAL_TEXT` | `NONE` | `REDACTION_REQUIRED` | `Công nghệ phần mềm - cuối kì 20211.pdf` |
| `it3180-mat-067` | `it3180` | `ORIGINAL_FINAL_EXAM` | 20221 | 19 | `FULL_TEXT` | `NONE` | `NEEDS_MANUAL_REVIEW` | `Công nghệ phần mềm - cuối kì 20221.pdf` |
| `it3180-mat-068` | `it3180` | `MIDTERM_EXAM` | 20231 | 7 | `FULL_TEXT` | `NONE` | `CLEAN` | `Công nghệ phần mềm - giữa kì 20231.pdf` |
| `it3180-mat-069` | `it3180` | `MIDTERM_EXAM` | 20242 | 12 | `FULL_TEXT` | `EMBEDDED_IN_QUIZ` | `NEEDS_MANUAL_REVIEW` | `Công nghệ phần mềm - giữa kì 20242.pdf` *(dup `it3180-mat-060`)* |
| `it3180-mat-070` | `it3180` | `ORIGINAL_FINAL_EXAM` | 20231 | 2 | `SCANNED_IMAGE_ONLY` | `NONE` | `NEEDS_MANUAL_REVIEW` | `Công nghệ phần mềm - phần tự luận cuối kì 20231.pdf` |
| `it3180-mat-071` | `it3180` | `QUIZ_ANSWER_KEY` | 20231 | 103 | `FULL_TEXT` | `EMBEDDED_IN_QUIZ` | `NEEDS_MANUAL_REVIEW` | `Công nghệ phần mềm - quiz 100 câu.pdf` |
| `it3180-mat-072` | `it3180` | `LMS_QUIZ` | 20211 | 61 | `FULL_TEXT` | `EMBEDDED_IN_QUIZ` | `REDACTION_REQUIRED` | `Công nghệ phần mềm - quiz cô Mai Anh.pdf` |
| `it3180-mat-073` | `it3180` | `QUIZ_ANSWER_KEY` | 20242 | 275 | `PARTIAL_TEXT` | `EMBEDDED_IN_QUIZ` | `NEEDS_MANUAL_REVIEW` | `Công nghệ phần mềm - quiz LMS.pdf` |
| `it3180-mat-074` | `it3180` | `SAMPLE_EXAM` | 20221 | 22 | `PARTIAL_TEXT` | `NONE` | `NEEDS_MANUAL_REVIEW` | `Công nghệ phần mềm - thi thử kì 20221.pdf` |
| `it3180-mat-075` | `it3180` | `SAMPLE_EXAM` | 20252 | 88 | `SCANNED_IMAGE_ONLY` | `UNKNOWN` | `NEEDS_MANUAL_REVIEW` | `Công nghệ phần mềm - ôn tập cuối kì 20252.pdf` |
| `it3180-mat-076` | `it3180` | `SAMPLE_EXAM` | — | 16 | `FULL_TEXT` | `OFFICIAL` | `CLEAN` | `Công nghệ phần mềm - ôn tập trắc nghiệm.pdf` |
| `it3180-mat-077` | `it3180` | `SAMPLE_EXAM` | 20242 | 5 | `FULL_TEXT` | `NONE` | `CLEAN` | `Công nghệ phần mềm - ôn tập tự luận.pdf` |
| `it3180-mat-078` | `it3180` | `ANSWER_KEY` | 20242 | 3 | `FULL_TEXT` | `OFFICIAL` | `REDACTION_REQUIRED` | `Công nghệ phần mềm - đáp án phần tự luận cuối kì 20242.pdf` |
| `it3180-mat-079` | `it3180` | `ANSWER_KEY` | 20251 | 3 | `SCANNED_IMAGE_ONLY` | `OFFICIAL` | `NEEDS_MANUAL_REVIEW` | `Công nghệ phần mềm - đáp án phần tự luận cuối kì 20251.pdf` |
| `it3180-mat-080` | `it3180` | `SAMPLE_EXAM` | 20252 | 10 | `FULL_TEXT` | `NONE` | `CLEAN` | `Công nghệ phần mềm - đề mẫu kì 20252.pdf` |
| `it3180-mat-081` | `it3180` | `ORIGINAL_FINAL_EXAM` | 20191 | 7 | `FULL_TEXT` | `NONE` | `CLEAN` | `FUll de thi.pdf` |
| `it3180-mat-082` | `it3180` | `ORIGINAL_FINAL_EXAM` | 20191 | 4 | `FULL_TEXT` | `NONE` | `CLEAN` | `IT3180-NM-CNPM-De-1-20191.doc.pdf` |
| `it3180-mat-083` | `it3180` | `ORIGINAL_FINAL_EXAM` | 20201 | 3 | `FULL_TEXT` | `NONE` | `CLEAN` | `IT3180-NM-CNPM-De-2-20201.pdf` |
| `it3120-mat-015` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20221 | 4 | `FULL_TEXT` | `NONE` | `CLEAN` | `oosad-pp2-1 (1).pdf` |
| `it3120-mat-016` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20221 | 4 | `FULL_TEXT` | `NONE` | `CLEAN` | `oosad-pp2-1.pdf` |
| `it3120-mat-017` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20221 | 4 | `FULL_TEXT` | `NONE` | `CLEAN` | `oosad-pp2-2.pdf` |
| `it3120-mat-018` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20181 | 5 | `FULL_TEXT` | `NONE` | `CLEAN` | `Phân tích thiết kế hệ thống - cuối kì 20181.pdf` |
| `it3120-mat-019` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20202 | 14 | `PARTIAL_TEXT` | `COMMUNITY_OR_STUDENT` | `REDACTION_REQUIRED` | `Phân tích thiết kế hệ thống - cuối kì 20202.pdf` |
| `it3120-mat-020` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20211 | 46 | `SCANNED_IMAGE_ONLY` | `COMMUNITY_OR_STUDENT` | `NEEDS_MANUAL_REVIEW` | `Phân tích thiết kế hệ thống - cuối kì 20211.pdf` |
| `it3120-mat-021` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20212 | 2 | `FULL_TEXT` | `NONE` | `CLEAN` | `Phân tích thiết kế hệ thống - cuối kì 20212.pdf` |
| `it3120-mat-022` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20221 | 8 | `FULL_TEXT` | `NONE` | `CLEAN` | `Phân tích thiết kế hệ thống - cuối kì 20221.pdf` |
| `it3120-mat-023` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20222 | 21 | `PARTIAL_TEXT` | `NONE` | `NEEDS_MANUAL_REVIEW` | `Phân tích thiết kế hệ thống - cuối kì 20222.pdf` |
| `it3120-mat-024` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20232 | 9 | `FULL_TEXT` | `OFFICIAL` | `CLEAN` | `Phân tích thiết kế hệ thống - cuối kì 20232.pdf` |
| `it3120-mat-025` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20241 | 8 | `FULL_TEXT` | `OFFICIAL` | `CLEAN` | `Phân tích thiết kế hệ thống - cuối kì 20241.pdf` |
| `it3120-mat-026` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20242 | 53 | `FULL_TEXT` | `EMBEDDED_IN_QUIZ` | `NEEDS_MANUAL_REVIEW` | `Phân tích thiết kế hệ thống - cuối kì 20242.pdf` |
| `it3120-mat-027` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20251 | 11 | `FULL_TEXT` | `EMBEDDED_IN_QUIZ` | `NEEDS_MANUAL_REVIEW` | `Phân tích thiết kế hệ thống - cuối kì 20251.pdf` |
| `it3120-mat-028` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20252 | 7 | `FULL_TEXT` | `OFFICIAL` | `CLEAN` | `Phân tích thiết kế hệ thống - cuối kì 20252.pdf` |
| `it3120-mat-029` | `it3120` | `MIDTERM_EXAM` | 20242 | 16 | `FULL_TEXT` | `NONE` | `CLEAN` | `Phân tích thiết kế hệ thống - giữa kì 20242.pdf` |
| `it3120-mat-030` | `it3120` | `SAMPLE_EXAM` | 20202 | 2 | `FULL_TEXT` | `NONE` | `CLEAN` | `Phân tích thiết kế hệ thống - thi thử kì 20202.pdf` |
| `it3120-mat-031` | `it3120` | `SAMPLE_EXAM` | 20212 | 4 | `FULL_TEXT` | `NONE` | `CLEAN` | `Phân tích thiết kế hệ thống - thi thử kì 20212.pdf` |
| `it3120-mat-032` | `it3120` | `SAMPLE_EXAM` | 20221 | 4 | `FULL_TEXT` | `NONE` | `CLEAN` | `Phân tích thiết kế hệ thống - thi thử kì 20221.pdf` |
| `it3120-mat-033` | `it3120` | `SAMPLE_EXAM` | 20232 | 3 | `FULL_TEXT` | `NONE` | `CLEAN` | `Phân tích thiết kế hệ thống - thi thử kì 20232.pdf` |
| `it3120-mat-034` | `it3120` | `SAMPLE_EXAM` | 20241 | 3 | `FULL_TEXT` | `NONE` | `CLEAN` | `Phân tích thiết kế hệ thống - thi thử kì 20241.pdf` |
| `it3120-mat-035` | `it3120` | `SAMPLE_EXAM` | 20242 | 26 | `PARTIAL_TEXT` | `NONE` | `REDACTION_REQUIRED` | `Phân tích thiết kế hệ thống - thi thử kì 20242.pdf` |
| `it3120-mat-036` | `it3120` | `LMS_QUIZ` | 20242 | 23 | `FULL_TEXT` | `EMBEDDED_IN_QUIZ` | `NEEDS_MANUAL_REVIEW` | `Phân tích thiết kế hệ thống - tổng ôn 1.pdf` |
| `it3120-mat-037` | `it3120` | `SAMPLE_EXAM` | 20242 | 8 | `FULL_TEXT` | `NONE` | `NEEDS_MANUAL_REVIEW` | `Phân tích thiết kế hệ thống - tổng ôn 2.pdf` |
| `it3120-mat-038` | `it3120` | `ORIGINAL_FINAL_EXAM` | 20202 | 2 | `FULL_TEXT` | `NONE` | `CLEAN` | `Thi-it3120-2k0hk2-2-1.pdf` |
