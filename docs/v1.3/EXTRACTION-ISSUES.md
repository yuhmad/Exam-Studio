# Extraction Issues, OCR Quality & Ingestion Guardrails — IT3100 (Phase O1)

- **Generated (UTC):** `2026-12-09T18:40:43Z`
- **Extracted Cache Location (gitignored):**
  - Text layer exports (49 PDFs, PII-redacted): `.extracted/it3100/text/it3100-mat-XXX.txt`
  - Apple Vision OCR exports (20 files / 97 pages, `vi-VT` + `en-US` `.accurate`, PII-redacted): `.extracted/it3100/ocr/it3100-mat-XXX.json`
  - Raw technical scan telemetry: `.extracted/it3100/raw_scan.json`

## 1. Critical Extraction Issues Ranked by Impact

### Issue 1 (HIGH): PowerPoint ToUnicode Ligature Corruption in All 12 Official Lecture Slides (`m001`–`m012`)
- **Observation:** Direct PyMuPDF extraction on all 12 official HUST slide decks (`Slide/Bai 01`–`Bai 12`) reveals systematic PowerPoint Calibri/Arial ligature CMap errors where `ti`, `tt`, `fi`, `st` sequences decode into symbols such as `$`, `%`, `/`, `=`, `<`, `(`, `,`, `4`, `E`:
  - Examples verified: `Mục tiêu` → `Mục $êu` (`m007`) / `Mục %êu` (`m008`, `m010`); `tĩnh` → `=nh` (`m008`); `upcasting` → `upcas/ng` (`m008`); `collection` → `collec<on` (`m009`); `tiện ích` → `Eện ích` (`m005`); `https` → `h4ps` (`m011`); `Phân tích` → `Phân ,ch` / `Phân (ch` (`m012`).
- **Mitigation for Phase O2/O3:** Never copy raw slide text verbatim into lessons, flashcards, or cheat sheets without running a ligature normalization + Vietnamese spellcheck pass (and spot-checking Java code/UML diagrams visually against rendered slide pages).

### Issue 2 (HIGH): Hidden Vector-Highlight Answer Encoding in `it3100-mat-030` (`OOP - cuối kì 20242.pdf`)
- **Observation:** `it3100-mat-030` (8 pages, Obsidian PDF export, 25 final exam questions) contains **no** text-layer answer markers (`A/B/C/D` letters are omitted; options are plain text lines), yet PyMuPDF `page.get_drawings()` reveals **yellow highlight rectangles** (`fill RGB ≈ (1.0, 0.94, 0.4)`) overlaid behind selected options.
- **Mitigation for Phase O3:** Extract candidate answer rects via `page.get_drawings()` bbox intersection with option text spans — AND independently verify every Java snippet via `javac`/`java` because highlight markings are student-authored (`COMMUNITY_OR_STUDENT`).

### Issue 3 (HIGH): Oversized PDFs Exceeding 25 MiB Cloudflare Static Asset Cap (`m002`, `m011`, `m038`)
- **Observation:** 3 PDFs exceed the hard `25 MiB` (`26,214,400` B) Cloudflare Workers Static Assets per-file limit:
  - `it3100-mat-002` (`Bai 02 - Co ban ve Java va UML.pdf`, **46.92 MiB**) — high-res embedded slide bitmaps.
  - `it3100-mat-011` (`Bai 11 - JavaFX.pdf`, **44.65 MiB**) — 16+ full-slide GUI/Scene Builder screenshots.
  - `it3100-mat-038` (`oop.pdf`, **53.69 MiB**) — bloated Print-to-PDF duplicate of `it3100-mat-024` (`14.28 MiB`).
- **Mitigation:** Keep `m038` permanently `LOCAL_ONLY`. For `m002` and `m011`, create image-compressed PDF derivatives (`<= 20 MiB`) in `.sanitized-materials/` if approved for public Original Material Viewer staging.

### Issue 4 (HIGH): C++ Language Mismatch in `it3100-mat-052` (`ÔnCkiDHQG_HCM.pdf`)
- **Observation:** `it3100-mat-052` (123 pages, UIT VNU-HCM) uses **C++** (`578` C++ syntax hits: `#include`, `std::`, `cout`, `virtual`, `delete`, pointers vs `1` Java hit).
- **Mitigation:** Strictly exclude C++-specific syntax/memory/destructor questions from `IT3100` (Java).

### Issue 5 (MEDIUM): Unrevealed Answers in 387-Question MS Forms Bank (`it3100-mat-035`) & No-Key MOOC Exams (`m022`, `m023`, `m024`, `m034`)
- **Observation:** `it3100-mat-035` (`OOP - ôn tập.pdf`, 170 pages) concatenates `P1` (`198` questions) + `P2` (`189` questions) = **387 questions**, submitted blank (`Điểm: 0/198` and `0/189`) with **no** green answer checkmarks (`hasAnswers: NONE`). Similarly, `m022` (20211), `m023` (20221), `m024` (20222), and `m034` (20222 mock) are timed exam captures with results hidden.
- **Mitigation:** In Phase O3, use `javac`/`java` execution verification for all Java code-output/compilation questions and official HUST slide citations (`m001`–`m012`) for theory questions; mark any ambiguous/missing-code item as `PROVISIONAL` or `UNVERIFIED` (never fabricate `VERIFIED`).

### Issue 6 (MEDIUM): Low-Resolution / Blurry Scans & Camera-Photo OCR Noise
| Material ID | Filename | Issue | Vision OCR Conf | Required Action in Phase O3 |
| --- | --- | --- | ---: | --- |
| `it3100-mat-017` | `OOP - cuối kì 20161.jpg` | Low-res (80 KB) paper photo; Java code badly garbled by OCR | 0.889 | Visual inspection before transcribing |
| `it3100-mat-021` | `OOP - cuối kì 20201.jpg` | Very small (55 KB) low-contrast photo; Java identifiers noisy | 0.921 | Visual verification of Bài 1 code & Bài 2 spec |
| `it3100-mat-024` | `OOP - cuối kì 20222-đã nén.pdf` | Camera photos of laptop screens; embedded OCR misses operators (`==`, `;`, `{}`) + 4 image-only pages | embedded | Cross-check code snippets against `m024`/`m025` rendered images + `m035` clean text |
| `it3100-mat-032` | `OOP - giữa kì 20161.jpg` | Slightly skewed/blurry midterm code-trace photo | 0.908 | Visual verification if included as supplementary |
| `it3100-mat-034` | `OOP - thi thử kì 20222.pdf` | Dense MOOC browser UI + tiny monospace code font across 18 pages | **0.736** | Re-render code regions at 300 DPI or cross-match against clean text in `m035` |
| `it3100-mat-048` | `OOP - giữa kì 20261.pdf` | Page 1 clean written exam, Page 2 blurry MCQ photo (heavy Vietnamese garbling) | 0.814 | Usable for p.1 written; visual verification needed for p.2 MCQs |
| `it3100-mat-050` | `TNo_ĐềCuongBKHCM.pdf` | 59 image-only pages (5 sampled in O1, 54 un-OCR'd); External HCMUT | 0.906 (5p) | Only OCR remaining 54p if external supplementary pool is explicitly requested |

### Issue 7 (LOW–MEDIUM): PDF Structural Warnings, Grid Typos, Misplaced Folder, & macOS NFD Paths
- **MuPDF structural warnings (3 files — all still open and extract cleanly):**
  - `it3100-mat-055` (`ĐềThiUET3.pdf`): 61 `format error: cannot find object in xref` warnings (PDFKit + Vision OCR succeeded cleanly, conf `0.987`).
  - `it3100-mat-030` (`OOP - cuối kì 20242.pdf`): 5 `premature end of data in flate filter` warnings (full text + vector highlights extracted cleanly).
  - `it3100-mat-037` (`OOP-thầy-Thành.pdf`): 2 `premature end of data in flate filter` warnings (superseded by clean `it3100-mat-033`).
- **Answer-key grid formatting quirks (`it3100-mat-042` & `it3100-mat-043`):** Page 1 of `m042` (`Đề 2 13_01 kem dap an.pdf`) contains minor cell typos/multi-select separators (`__`, `I`, `A | D`, `D F F`, `_`) and prints header `ĐỀ THI GIỮA KỲ` despite the `13/01`–`14/01` final-exam dates. Phase O3 MUST independently verify all 80 questions via `javac` + slides rather than blindly trusting the table.
- **Folder misplacement (`4` files):** `it3100-mat-045`, `046`, `047`, `048` live inside `exams/OtherSchool/` on disk, even though content proves they are **HUST** exams. Keep original disk paths untouched (READ-ONLY) and use verified `sourceInstitution: "HUST"` from `MATERIAL-INVENTORY.json`.
- **macOS NFD Unicode paths (`25 / 56` files):** Filenames with Vietnamese diacritics (`cuối kì`, `giữa kì`, `đề mẫu`, `ôn tập`, `ĐềThiUET...`) are stored in NFD on APFS. All scripts MUST resolve paths via NFC/NFD-agnostic lookup and emit NFC strings into JSON packs.

## 2. Complete Scan / OCR Status Table (All 20 Image & Scanned Files Processed in Phase O1)

| Material ID | Filename | Type | Total Pages | OCR Pages (O1) | OCR Chars | Avg Conf | Remaining Un-OCR'd Pages |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `it3100-mat-017` | `OOP - cuối kì 20161.jpg` | `JPG` | 1 | 1 | 2,506 | 0.889 | 0 |
| `it3100-mat-018` | `OOP - cuối kì 20162.jpg` | `JPG` | 1 | 1 | 3,196 | 1.000 | 0 |
| `it3100-mat-019` | `OOP - cuối kì 20172.jpg` | `JPG` | 1 | 1 | 2,592 | 0.982 | 0 |
| `it3100-mat-020` | `OOP - cuối kì 20182.jpg` | `JPG` | 1 | 1 | 2,145 | 1.000 | 0 |
| `it3100-mat-021` | `OOP - cuối kì 20201.jpg` | `JPG` | 1 | 1 | 3,430 | 0.921 | 0 |
| `it3100-mat-022` | `OOP - cuối kì 20211.pdf` | `PDF` | 21 | 21 | 9,538 | 0.966 | 0 |
| `it3100-mat-025` | `OOP - cuối kì 20222.pdf` | `PDF` | 117 | 4 | 2,631 | 0.945 | 113 |
| `it3100-mat-026` | `OOP - cuối kì 20231.pdf` | `PDF` | 2 | 2 | 5,023 | 0.990 | 0 |
| `it3100-mat-032` | `OOP - giữa kì 20161.jpg` | `JPG` | 1 | 1 | 1,838 | 0.908 | 0 |
| `it3100-mat-033` | `OOP - giữa kì 20232.pdf` | `PDF` | 5 | 5 | 7,795 | 0.994 | 0 |
| `it3100-mat-034` | `OOP - thi thử kì 20222.pdf` | `PDF` | 18 | 18 | 19,174 | 0.736 | 0 |
| `it3100-mat-037` | `OOP-thầy-Thành.pdf` | `PDF` | 5 | 5 | 7,799 | 0.993 | 0 |
| `it3100-mat-039` | `TestCuoiKy.pdf` | `PDF` | 18 | 17 | 16,716 | 0.923 | 0 |
| `it3100-mat-047` | `OOP - giữa kì 20222.jpg` | `JPG` | 1 | 1 | 2,538 | 0.924 | 0 |
| `it3100-mat-048` | `OOP - giữa kì 20261.pdf` | `PDF` | 2 | 2 | 3,490 | 0.814 | 0 |
| `it3100-mat-050` | `TNo_ĐềCuongBKHCM.pdf` | `PDF` | 60 | 5 | 3,840 | 0.906 | 54 |
| `it3100-mat-053` | `ĐềThiUET1.pdf` | `PDF` | 4 | 3 | 5,298 | 1.000 | 0 |
| `it3100-mat-054` | `ĐềThiUET2.pdf` | `PDF` | 4 | 3 | 5,511 | 0.981 | 0 |
| `it3100-mat-055` | `ĐềThiUET3.pdf` | `PDF` | 3 | 2 | 5,275 | 0.987 | 0 |
| `it3100-mat-056` | `ĐềThiUET4.pdf` | `PDF` | 4 | 3 | 4,171 | 0.990 | 0 |
