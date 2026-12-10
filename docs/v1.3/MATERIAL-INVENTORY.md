# Material Inventory — IT3100 Lập trình hướng đối tượng (Phase O1)

- **Generated (UTC):** `2026-12-09T18:40:43Z`
- **Subject:** `it3100` — **IT3100** Lập trình hướng đối tượng (*Object-Oriented Programming*)
- **Source Folder (STRICTLY READ-ONLY, outside Git):** `Subjects/OOP IT3100/` (located in main workspace `Exam Web/Subjects/OOP IT3100/`; zero original files moved, renamed, edited, or deleted)
- **Extracted Text & OCR Cache (gitignored):** `.extracted/it3100/` (`text/` + `ocr/` + `raw_scan.json`, ignored via `.gitignore` line 58)
- **Machine-Readable Inventory:** [`MATERIAL-INVENTORY.json`](./MATERIAL-INVENTORY.json)
- **Inspection Tools:** `/opt/anaconda3/bin/python3` (`PyMuPDF/fitz` + `Pillow`) + macOS native `Swift` (`PDFKit` + `Vision` `VNRecognizeTextRequest` `.accurate`, `vi-VT` + `en-US`, single sequential process on 20 scanned/image files / 97 pages)

## 1. Executive Summary

| Metric | Value |
| --- | ---: |
| Total non-junk files | **56** (`49` PDF + `7` JPG; 3 `.DS_Store` ignored) |
| Unique files (post SHA-256 dedup) | **55** (`1` exact duplicate alias: `it3100-mat-028` → `it3100-mat-029`) |
| Total size (all / unique) | **374.15 MiB** (`392,327,556` B) / **373.86 MiB** (`392,021,843` B) |
| Total pages (all / unique) | **2,086** / **2,050** |
| Corrupt / encrypted PDFs | **0 / 0** (all 56 files opened cleanly) |
| Files exceeding Cloudflare 25 MiB limit | **3** (`it3100-mat-002` 46.92 MiB, `it3100-mat-011` 44.65 MiB, `it3100-mat-038` 53.69 MiB) |
| macOS NFD Unicode paths | **25 / 56** |
| Verified institution breakdown (all / unique) | **HUST:** `47` (`46` unique), **External Univ:** `8`, **Unknown (likely HUST):** `1` |
| Official lecture chapters verified | **12 / 12** (all 12 slides `Bai 01`–`Bai 12` present and readable) |
| Publication status (default-deny) | `APPROVED_PUBLIC: 0`, `PENDING_OWNER_REVIEW: 37`, `HOLD_PRIVACY: 17`, `LOCAL_ONLY: 1`, `DUPLICATE_ALIAS: 1` |
| PII status | `CLEAN: 27`, `NEEDS_MANUAL_REVIEW: 11`, `REDACTION_REQUIRED: 18` |

## 2. Breakdown by Document Category (9-Category OOP Taxonomy)

| Category | All Files | Unique Files | Repo `contentClassification` Mapping |
| --- | ---: | ---: | --- |
| 1. Official lecture slides (`1_OFFICIAL_LECTURE_SLIDES`) | 12 | 12 | `SLIDE` |
| 2. HUST past exams (`2_HUST_PAST_EXAMS`) | 14 | 13 | `MIDTERM_EXAM`, `ORIGINAL_FINAL_EXAM` |
| 3. HUST mock exams (`3_HUST_MOCK_EXAMS`) | 3 | 3 | `SAMPLE_EXAM` |
| 4. Question banks (`4_QUESTION_BANKS`) | 3 | 3 | `LMS_QUIZ`, `SAMPLE_EXAM` |
| 5. Theory summaries (`5_THEORY_SUMMARIES`) | 1 | 1 | `SUMMARY_NOTES` |
| 6. Java exercises (`6_JAVA_EXERCISES`) | 1 | 1 | `EXERCISE_OR_LAB` |
| 7. Written-answer exams (`7_WRITTEN_ANSWER_EXAMS`) | 14 | 14 | `MIDTERM_EXAM`, `ORIGINAL_FINAL_EXAM`, `SAMPLE_EXAM` |
| 8. External university materials (`8_EXTERNAL_UNIVERSITY_MATERIALS`) | 8 | 8 | `MIDTERM_EXAM`, `ORIGINAL_FINAL_EXAM`, `SAMPLE_EXAM`, `SUMMARY_NOTES` |
| 9. Unclassified (`9_UNCLASSIFIED`) | 0 | 0 | — |
| **TOTAL** | **56** | **55** | |

## 3. Breakdown by Source Institution (Verified Content vs. Folder Placement)

> **Important audit finding:** `exams/OtherSchool/` contains **13 files**, of which **4 files (`it3100-mat-045`, `046`, `047`, `048`) are verified HUST exams** misplaced in that folder, **1 file (`it3100-mat-049`)** has no explicit school header but closely matches HUST format, and **8 files (`it3100-mat-044`, `050`–`056`)** are confirmed external universities (PTIT, HCMUT, TDTU, UIT VNU-HCM, UET VNU-Hanoi).

| Verified Institution | Code | Files (All) | Files (Unique) | Programming Lang | Material IDs |
| --- | --- | ---: | ---: | --- | --- |
| ĐH Bách khoa Hà Nội (HUST / SoICT) | `HUST` | 47 | 46 | Java | `m001`, `m002`, `m003`, `m004`, `m005`, `m006`, `m007`, `m008`, … (+39) |
| Chưa rõ tiêu đề trường (tương đồng cao HUST) | `UNKNOWN_LIKELY_HUST` | 1 | 1 | Java | `m049` |
| ĐH Công nghệ — ĐHQG Hà Nội (UET-VNU) | `EXTERNAL_UET_VNU` | 4 | 4 | Java | `m053`, `m054`, `m055`, `m056` |
| Học viện CNBCVT (PTIT — INT1332) | `EXTERNAL_PTIT` | 1 | 1 | Java | `m044` |
| ĐH Bách khoa — ĐHQG TP.HCM (HCMUT) | `EXTERNAL_HCMUT` | 1 | 1 | Java | `m050` |
| ĐH Tôn Đức Thắng (TDTU) | `EXTERNAL_TDTU` | 1 | 1 | Java | `m051` |
| ĐH CNTT — ĐHQG TP.HCM (UIT-VNUHCM) | `EXTERNAL_UIT_VNUHCM` | 1 | 1 | C++ | `m052` |

## 4. Full 56-File Inventory Table

| ID | Relative Path | MIME / Size | Pages | Lang / Prog | Institution | Sem | Category / Class | Text Layer | Answers | Dup Group | PII / Pub Status |
| --- | --- | --- | ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| `it3100-mat-001` | `OOP IT3100/Slide/Bai 01 - Tong quan OOP.pdf` | PDF · 15.30 MiB | 50 | vi+en / Java | `HUST` | — | Cat.1 / `SLIDE` | `PARTIAL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-002` | `OOP IT3100/Slide/Bai 02 - Co ban ve Java va UML.pdf` | PDF · 46.92 MiB ⚠️>25M | 98 | vi+en / Java | `HUST` | — | Cat.1 / `SLIDE` | `PARTIAL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-003` | `OOP IT3100/Slide/Bai 03 - Truu tuong hoa va Dong goi.pdf` | PDF · 12.49 MiB | 46 | vi+en / Java | `HUST` | — | Cat.1 / `SLIDE` | `PARTIAL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-004` | `OOP IT3100/Slide/Bai 04 - Khoi tao va su dung doi tuong.pdf` | PDF · 12.66 MiB | 51 | vi+en / Java | `HUST` | — | Cat.1 / `SLIDE` | `PARTIAL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-005` | `OOP IT3100/Slide/Bai 05 - Cac ky thuat xay dung lop va su dung DT.pdf` | PDF · 19.17 MiB | 81 | vi+en / Java | `HUST` | — | Cat.1 / `SLIDE` | `PARTIAL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-006` | `OOP IT3100/Slide/Bai 06 - Ket tap va ke thua.pdf` | PDF · 13.69 MiB | 53 | vi+en / Java | `HUST` | — | Cat.1 / `SLIDE` | `PARTIAL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-007` | `OOP IT3100/Slide/Bai 07 - Mot so ky thuat trong ke thua.pdf` | PDF · 18.09 MiB | 71 | vi+en / Java | `HUST` | — | Cat.1 / `SLIDE` | `PARTIAL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-008` | `OOP IT3100/Slide/Bai 08 - Da hinh.pdf` | PDF · 10.74 MiB | 39 | vi+en / Java | `HUST` | — | Cat.1 / `SLIDE` | `PARTIAL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-009` | `OOP IT3100/Slide/Bai 09 - Lap trinh tong quat.pdf` | PDF · 18.81 MiB | 70 | vi+en / Java | `HUST` | — | Cat.1 / `SLIDE` | `PARTIAL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-010` | `OOP IT3100/Slide/Bai 10 - Ngoai le va xu ly ngoai le.pdf` | PDF · 15.30 MiB | 63 | vi+en / Java | `HUST` | — | Cat.1 / `SLIDE` | `PARTIAL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-011` | `OOP IT3100/Slide/Bai 11 - JavaFX.pdf` | PDF · 44.65 MiB ⚠️>25M | 101 | vi+en / Java | `HUST` | — | Cat.1 / `SLIDE` | `PARTIAL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-012` | `OOP IT3100/Slide/Bai 12 - Bieu do lop.pdf` | PDF · 17.27 MiB | 71 | vi+en / Java | `HUST` | — | Cat.1 / `SLIDE` | `PARTIAL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-013` | `OOP IT3100/exams/HUST/CuoiKy20221.pdf` | PDF · 0.46 MiB | 33 | vi+en / Java | `HUST` | 20221 | Cat.2 / `ORIGINAL_FINAL_EXAM` | `PARTIAL_TEXT` | `NONE` | `ndup-it3100-20221-mooc` (pref `m023`) | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-014` | `OOP IT3100/exams/HUST/DeGiuaKyOOP20231_rumor.pdf` | PDF · 0.18 MiB | 11 | vi+en / Java | `HUST` | 20231 | Cat.7 / `MIDTERM_EXAM` | `FULL_TEXT` | `COMMUNITY_OR_STUDENT` | `ndup-it3100-midterm-written-overlap` | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-015` | `OOP IT3100/exams/HUST/LiThuyetTongHop1.pdf` | PDF · 1.72 MiB | 30 | vi+en / Java | `HUST` | — | Cat.5 / `SUMMARY_NOTES` | `FULL_TEXT` | `COMMUNITY_OR_STUDENT` | — | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-016` | `OOP IT3100/exams/HUST/OOP - bài tập tổng hợp.pdf` | PDF · 0.89 MiB | 58 | vi+en / Java | `HUST` | — | Cat.6 / `EXERCISE_OR_LAB` | `PARTIAL_TEXT` | `NONE` | `ndup-it3100-20192-exercise-overlap` | `NEEDS_MANUAL_REVIEW` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-017` | `OOP IT3100/exams/HUST/OOP - cuối kì 20161.jpg` | JPG · 0.08 MiB | 1 | vi+en / Java | `HUST` | 20161 | Cat.7 / `ORIGINAL_FINAL_EXAM` | `NON_PDF` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-018` | `OOP IT3100/exams/HUST/OOP - cuối kì 20162.jpg` | JPG · 0.07 MiB | 1 | vi+en / Java | `HUST` | 20162 | Cat.7 / `ORIGINAL_FINAL_EXAM` | `NON_PDF` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-019` | `OOP IT3100/exams/HUST/OOP - cuối kì 20172.jpg` | JPG · 0.07 MiB | 1 | vi+en / Java | `HUST` | 20172 | Cat.7 / `ORIGINAL_FINAL_EXAM` | `NON_PDF` | `NONE` | — | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-020` | `OOP IT3100/exams/HUST/OOP - cuối kì 20182.jpg` | JPG · 0.49 MiB | 1 | vi+en / Java | `HUST` | 20182 | Cat.7 / `ORIGINAL_FINAL_EXAM` | `NON_PDF` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-021` | `OOP IT3100/exams/HUST/OOP - cuối kì 20201.jpg` | JPG · 0.05 MiB | 1 | vi+en / Java | `HUST` | 20201 | Cat.7 / `ORIGINAL_FINAL_EXAM` | `NON_PDF` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-022` | `OOP IT3100/exams/HUST/OOP - cuối kì 20211.pdf` | PDF · 2.51 MiB | 21 | vi+en / Java | `HUST` | 20211 | Cat.2 / `ORIGINAL_FINAL_EXAM` | `SCANNED_IMAGE_ONLY` | `NONE` | — | `NEEDS_MANUAL_REVIEW` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-023` | `OOP IT3100/exams/HUST/OOP - cuối kì 20221.pdf` | PDF · 1.02 MiB | 17 | vi+en / Java | `HUST` | 20221 | Cat.2 / `ORIGINAL_FINAL_EXAM` | `FULL_TEXT` | `NONE` | `ndup-it3100-20221-mooc` | `NEEDS_MANUAL_REVIEW` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-024` | `OOP IT3100/exams/HUST/OOP - cuối kì 20222-đã nén.pdf` | PDF · 14.28 MiB | 117 | vi+en / Java | `HUST` | 20222 | Cat.2 / `ORIGINAL_FINAL_EXAM` | `PARTIAL_TEXT` | `NONE` | `ndup-it3100-20222-mooc-triplet` | `NEEDS_MANUAL_REVIEW` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-025` | `OOP IT3100/exams/HUST/OOP - cuối kì 20222.pdf` | PDF · 13.52 MiB | 117 | vi+en / Java | `HUST` | 20222 | Cat.2 / `ORIGINAL_FINAL_EXAM` | `SCANNED_IMAGE_ONLY` | `NONE` | `ndup-it3100-20222-mooc-triplet` (pref `m024`) | `NEEDS_MANUAL_REVIEW` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-026` | `OOP IT3100/exams/HUST/OOP - cuối kì 20231.pdf` | PDF · 0.39 MiB | 2 | vi+en / Java | `HUST` | 20231 | Cat.7 / `ORIGINAL_FINAL_EXAM` | `SCANNED_IMAGE_ONLY` | `NONE` | — | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-027` | `OOP IT3100/exams/HUST/OOP - cuối kì 20232.pdf` | PDF · 5.46 MiB | 95 | vi+en / Java | `HUST` | 20232 | Cat.4 / `SAMPLE_EXAM` | `PARTIAL_TEXT` | `COMMUNITY_OR_STUDENT` | `ndup-it3100-20232-mooc-analysis` | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-028` | `OOP IT3100/exams/HUST/OOP - cuối kì 20241 (1).pdf` | PDF · 0.29 MiB | 36 | vi+en / Java | `HUST` | 20241 | Cat.2 / `ORIGINAL_FINAL_EXAM` | `FULL_TEXT` | `COMMUNITY_OR_STUDENT` | EXACT→`it3100-mat-029` | `REDACTION_REQUIRED` / `DUPLICATE_ALIAS` |
| `it3100-mat-029` | `OOP IT3100/exams/HUST/OOP - cuối kì 20241.pdf` | PDF · 0.29 MiB | 36 | vi+en / Java | `HUST` | 20241 | Cat.2 / `ORIGINAL_FINAL_EXAM` | `FULL_TEXT` | `COMMUNITY_OR_STUDENT` | `exact-it3100-20241` | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-030` | `OOP IT3100/exams/HUST/OOP - cuối kì 20242.pdf` | PDF · 0.56 MiB | 8 | vi+en / Java | `HUST` | 20242 | Cat.2 / `ORIGINAL_FINAL_EXAM` | `FULL_TEXT` | `COMMUNITY_OR_STUDENT` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-031` | `OOP IT3100/exams/HUST/OOP - cuối kì phần tự luận các kì.pdf` | PDF · 0.10 MiB | 4 | vi+en / Java | `HUST` | 20242-20251 | Cat.7 / `ORIGINAL_FINAL_EXAM` | `FULL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-032` | `OOP IT3100/exams/HUST/OOP - giữa kì 20161.jpg` | JPG · 0.12 MiB | 1 | vi+en / Java | `HUST` | 20161 | Cat.7 / `MIDTERM_EXAM` | `NON_PDF` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-033` | `OOP IT3100/exams/HUST/OOP - giữa kì 20232.pdf` | PDF · 0.99 MiB | 5 | vi+en / Java | `HUST` | 20232 | Cat.2 / `MIDTERM_EXAM` | `SCANNED_IMAGE_ONLY` | `NONE` | `ndup-it3100-20232-midterm` | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-034` | `OOP IT3100/exams/HUST/OOP - thi thử kì 20222.pdf` | PDF · 1.24 MiB | 18 | vi+en / Java | `HUST` | 20222 | Cat.3 / `SAMPLE_EXAM` | `SCANNED_IMAGE_ONLY` | `NONE` | — | `NEEDS_MANUAL_REVIEW` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-035` | `OOP IT3100/exams/HUST/OOP - ôn tập.pdf` | PDF · 7.66 MiB | 170 | vi+en / Java | `HUST` | — | Cat.4 / `LMS_QUIZ` | `FULL_TEXT` | `NONE` | `ndup-it3100-forms-superset` | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-036` | `OOP IT3100/exams/HUST/OOP - đề mẫu kì 20202.pdf` | PDF · 0.48 MiB | 7 | vi+en / Java | `HUST` | 20202 | Cat.3 / `SAMPLE_EXAM` | `FULL_TEXT` | `NONE` | `ndup-it3100-20202-sample` | `NEEDS_MANUAL_REVIEW` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-037` | `OOP IT3100/exams/HUST/OOP-thầy-Thành.pdf` | PDF · 1.05 MiB | 5 | vi+en / Java | `HUST` | 20232 | Cat.2 / `MIDTERM_EXAM` | `SCANNED_IMAGE_ONLY` | `NONE` | `ndup-it3100-20232-midterm` (pref `m033`) | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-038` | `OOP IT3100/exams/HUST/oop.pdf` | PDF · 53.69 MiB ⚠️>25M | 117 | vi+en / Java | `HUST` | 20222 | Cat.2 / `ORIGINAL_FINAL_EXAM` | `FULL_TEXT` | `NONE` | `ndup-it3100-20222-mooc-triplet` (pref `m024`) | `NEEDS_MANUAL_REVIEW` / `LOCAL_ONLY` |
| `it3100-mat-039` | `OOP IT3100/exams/HUST/TestCuoiKy.pdf` | PDF · 2.88 MiB | 18 | vi+en / Java | `HUST` | 20221 | Cat.2 / `ORIGINAL_FINAL_EXAM` | `PARTIAL_TEXT` | `NONE` | `ndup-it3100-20221-mooc` (pref `m023`) | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-040` | `OOP IT3100/exams/HUST/TNoOOP2(chcogiai).pdf` | PDF · 0.24 MiB | 8 | vi+en / Java | `HUST` | 20202 | Cat.3 / `SAMPLE_EXAM` | `FULL_TEXT` | `NONE` | `ndup-it3100-20202-sample` (pref `m036`) | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-041` | `OOP IT3100/exams/HUST/TNoOOP3(Mooc&CoPhanTichChiTiet).pdf` | PDF · 4.67 MiB | 96 | vi+en / Java | `HUST` | 20232 | Cat.4 / `SAMPLE_EXAM` | `PARTIAL_TEXT` | `COMMUNITY_OR_STUDENT` | `ndup-it3100-20232-mooc-analysis` (pref `m027`) | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-042` | `OOP IT3100/exams/HUST/Đề 2 13_01 kem dap an.pdf` | PDF · 0.41 MiB | 8 | vi+en / Java | `HUST` | 20251 | Cat.2 / `ORIGINAL_FINAL_EXAM` | `FULL_TEXT` | `EMBEDDED_IN_QUIZ` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-043` | `OOP IT3100/exams/HUST/Đề 6 14_01 kem dap an.pdf` | PDF · 0.24 MiB | 7 | vi+en / Java | `HUST` | 20251 | Cat.2 / `ORIGINAL_FINAL_EXAM` | `FULL_TEXT` | `EMBEDDED_IN_QUIZ` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-044` | `OOP IT3100/exams/OtherSchool/932205579-Bộ-100-Cau-Hỏi-Trắc-Nghiệm-On-Tập-Mon-Lập-Trinh-Hướng-Đối-Tượng.pdf` | PDF · 0.05 MiB | 21 | vi+en / Java | `EXTERNAL_PTIT` | — | Cat.8 / `SAMPLE_EXAM` | `FULL_TEXT` | `COMMUNITY_OR_STUDENT` | — | `NEEDS_MANUAL_REVIEW` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-045` | `OOP IT3100/exams/OtherSchool/OOP - cuối kì 20192.pdf` | PDF · 0.03 MiB | 2 | vi / Java | `HUST` | 20192 | Cat.7 / `ORIGINAL_FINAL_EXAM` | `FULL_TEXT` | `NONE` | `ndup-it3100-20192-exercise-overlap` (pref `m016`) | `NEEDS_MANUAL_REVIEW` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-046` | `OOP IT3100/exams/OtherSchool/OOP - cuối kì 20202.pdf` | PDF · 0.37 MiB | 4 | en / Java | `HUST` | 20202 | Cat.7 / `ORIGINAL_FINAL_EXAM` | `FULL_TEXT` | `NONE` | — | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-047` | `OOP IT3100/exams/OtherSchool/OOP - giữa kì 20222.jpg` | JPG · 0.49 MiB | 1 | vi+en / Java | `HUST` | 20222 | Cat.7 / `MIDTERM_EXAM` | `NON_PDF` | `NONE` | `ndup-it3100-midterm-written-overlap` (pref `m014`) | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-048` | `OOP IT3100/exams/OtherSchool/OOP - giữa kì 20261.pdf` | PDF · 0.13 MiB | 2 | vi+en / Java | `HUST` | 20261 | Cat.7 / `MIDTERM_EXAM` | `SCANNED_IMAGE_ONLY` | `NONE` | `ndup-it3100-midterm-written-overlap` (pref `m014`) | `CLEAN` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-049` | `OOP IT3100/exams/OtherSchool/OOP - đề minh hoạ.pdf` | PDF · 0.18 MiB | 1 | vi / Java | `UNKNOWN_LIKELY_HUST` | — | Cat.7 / `SAMPLE_EXAM` | `FULL_TEXT` | `NONE` | — | `NEEDS_MANUAL_REVIEW` / `PENDING_OWNER_REVIEW` |
| `it3100-mat-050` | `OOP IT3100/exams/OtherSchool/TNo_ĐềCuongBKHCM.pdf` | PDF · 4.63 MiB | 60 | vi+en / Java | `EXTERNAL_HCMUT` | — | Cat.8 / `SAMPLE_EXAM` | `PARTIAL_TEXT` | `NONE` | — | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-051` | `OOP IT3100/exams/OtherSchool/TNoOOP1.pdf` | PDF · 0.35 MiB | 13 | vi+en / Java | `EXTERNAL_TDTU` | — | Cat.8 / `SAMPLE_EXAM` | `FULL_TEXT` | `COMMUNITY_OR_STUDENT` | — | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-052` | `OOP IT3100/exams/OtherSchool/ÔnCkiDHQG_HCM.pdf` | PDF · 2.72 MiB | 123 | vi+en / C++ | `EXTERNAL_UIT_VNUHCM` | — | Cat.8 / `SUMMARY_NOTES` | `FULL_TEXT` | `COMMUNITY_OR_STUDENT` | — | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-053` | `OOP IT3100/exams/OtherSchool/ĐềThiUET1.pdf` | PDF · 0.82 MiB | 4 | vi+en / Java | `EXTERNAL_UET_VNU` | 2020-2021-HK1 | Cat.8 / `ORIGINAL_FINAL_EXAM` | `PARTIAL_TEXT` | `COMMUNITY_OR_STUDENT` | — | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-054` | `OOP IT3100/exams/OtherSchool/ĐềThiUET2.pdf` | PDF · 1.25 MiB | 4 | vi+en / Java | `EXTERNAL_UET_VNU` | 2022-2023-HK1 | Cat.8 / `ORIGINAL_FINAL_EXAM` | `PARTIAL_TEXT` | `COMMUNITY_OR_STUDENT` | — | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-055` | `OOP IT3100/exams/OtherSchool/ĐềThiUET3.pdf` | PDF · 1.22 MiB | 3 | vi+en / Java | `EXTERNAL_UET_VNU` | 2020-2021-HK1 | Cat.8 / `MIDTERM_EXAM` | `PARTIAL_TEXT` | `COMMUNITY_OR_STUDENT` | — | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |
| `it3100-mat-056` | `OOP IT3100/exams/OtherSchool/ĐềThiUET4.pdf` | PDF · 0.73 MiB | 4 | vi+en / Java | `EXTERNAL_UET_VNU` | 2022-2023-HK2 | Cat.8 / `ORIGINAL_FINAL_EXAM` | `PARTIAL_TEXT` | `COMMUNITY_OR_STUDENT` | — | `REDACTION_REQUIRED` / `HOLD_PRIVACY` |

## 5. SHA-256 Digest Registry (First 16 Hex — Full 64-Char in JSON)

| Material ID | Original Filename | Size (Bytes) | SHA-256 (16 hex) | Extraction Method |
| --- | --- | ---: | --- | --- |
| `it3100-mat-001` | `Bai 01 - Tong quan OOP.pdf` | 16,038,805 | `f2c098a30e79682c…` | `PYMUPDF_TEXT_PLUS_LIGATURE_NORMALIZE` |
| `it3100-mat-002` | `Bai 02 - Co ban ve Java va UML.pdf` | 49,197,209 | `692c9cf7797b0f76…` | `PYMUPDF_TEXT_PLUS_LIGATURE_NORMALIZE` |
| `it3100-mat-003` | `Bai 03 - Truu tuong hoa va Dong goi.pdf` | 13,098,717 | `f5c7a8a4f9e9c350…` | `PYMUPDF_TEXT_PLUS_LIGATURE_NORMALIZE` |
| `it3100-mat-004` | `Bai 04 - Khoi tao va su dung doi tuong.pdf` | 13,273,783 | `79755893dffc6fab…` | `PYMUPDF_TEXT_PLUS_LIGATURE_NORMALIZE` |
| `it3100-mat-005` | `Bai 05 - Cac ky thuat xay dung lop va su dung DT.pdf` | 20,100,736 | `3e7ebf3ee1738417…` | `PYMUPDF_TEXT_PLUS_LIGATURE_NORMALIZE` |
| `it3100-mat-006` | `Bai 06 - Ket tap va ke thua.pdf` | 14,357,211 | `4eab08ab20a0cf8a…` | `PYMUPDF_TEXT_PLUS_LIGATURE_NORMALIZE` |
| `it3100-mat-007` | `Bai 07 - Mot so ky thuat trong ke thua.pdf` | 18,963,519 | `4ea66457d674bb99…` | `PYMUPDF_TEXT_PLUS_LIGATURE_NORMALIZE` |
| `it3100-mat-008` | `Bai 08 - Da hinh.pdf` | 11,257,232 | `b50e06d8a349ede8…` | `PYMUPDF_TEXT_PLUS_LIGATURE_NORMALIZE` |
| `it3100-mat-009` | `Bai 09 - Lap trinh tong quat.pdf` | 19,721,263 | `0e969d0e5e92ea30…` | `PYMUPDF_TEXT_PLUS_LIGATURE_NORMALIZE` |
| `it3100-mat-010` | `Bai 10 - Ngoai le va xu ly ngoai le.pdf` | 16,042,565 | `3ddbf73c6b70ff4b…` | `PYMUPDF_TEXT_PLUS_LIGATURE_NORMALIZE` |
| `it3100-mat-011` | `Bai 11 - JavaFX.pdf` | 46,817,287 | `4eaf3cb1e6d6ea63…` | `PYMUPDF_TEXT_PLUS_LIGATURE_NORMALIZE` |
| `it3100-mat-012` | `Bai 12 - Bieu do lop.pdf` | 18,108,114 | `55a0e6a013c40176…` | `PYMUPDF_TEXT_PLUS_LIGATURE_NORMALIZE` |
| `it3100-mat-013` | `CuoiKy20221.pdf` | 486,812 | `5d95c95a3fe5143e…` | `PYMUPDF_TEXT` |
| `it3100-mat-014` | `DeGiuaKyOOP20231_rumor.pdf` | 184,176 | `e1e4e46f20cb09d4…` | `PYMUPDF_TEXT` |
| `it3100-mat-015` | `LiThuyetTongHop1.pdf` | 1,801,697 | `8330961ea1f52d10…` | `PYMUPDF_TEXT` |
| `it3100-mat-016` | `OOP - bài tập tổng hợp.pdf` | 929,262 | `283fe62bc7c00e2a…` | `PYMUPDF_TEXT` |
| `it3100-mat-017` | `OOP - cuối kì 20161.jpg` | 80,525 | `575cdcdbbbcf24ce…` | `VISION_OCR_AND_VISUAL_REVIEW` |
| `it3100-mat-018` | `OOP - cuối kì 20162.jpg` | 74,248 | `2ae0b68ad835484c…` | `VISION_OCR_AND_VISUAL_REVIEW` |
| `it3100-mat-019` | `OOP - cuối kì 20172.jpg` | 76,627 | `314c0babce23f090…` | `VISION_OCR_AND_VISUAL_REVIEW` |
| `it3100-mat-020` | `OOP - cuối kì 20182.jpg` | 513,846 | `277364601d3d597d…` | `VISION_OCR_AND_VISUAL_REVIEW` |
| `it3100-mat-021` | `OOP - cuối kì 20201.jpg` | 55,442 | `d128905fa53a98ee…` | `VISION_OCR_AND_VISUAL_REVIEW` |
| `it3100-mat-022` | `OOP - cuối kì 20211.pdf` | 2,634,661 | `6e3b9d921e6d5e6e…` | `VISION_OCR_FULL_21P` |
| `it3100-mat-023` | `OOP - cuối kì 20221.pdf` | 1,069,098 | `9f6cc6088772a758…` | `PYMUPDF_TEXT` |
| `it3100-mat-024` | `OOP - cuối kì 20222-đã nén.pdf` | 14,976,123 | `73122213e541a461…` | `PYMUPDF_TEXT_PLUS_VISUAL_VERIFY` |
| `it3100-mat-025` | `OOP - cuối kì 20222.pdf` | 14,179,539 | `e25f0c5392f356fb…` | `SKIP_DUPLICATE_USE_MAT_024` |
| `it3100-mat-026` | `OOP - cuối kì 20231.pdf` | 409,112 | `dd0c588ba9679704…` | `VISION_OCR_FULL_2P` |
| `it3100-mat-027` | `OOP - cuối kì 20232.pdf` | 5,722,256 | `eafd01340b3deef8…` | `PYMUPDF_TEXT` |
| `it3100-mat-028` | `OOP - cuối kì 20241 (1).pdf` | 305,713 | `f08cf044b2171378…` | `SKIP_EXACT_DUPLICATE` |
| `it3100-mat-029` | `OOP - cuối kì 20241.pdf` | 305,713 | `f08cf044b2171378…` | `PYMUPDF_TEXT` |
| `it3100-mat-030` | `OOP - cuối kì 20242.pdf` | 587,121 | `bc61b0f5d3bc105b…` | `PYMUPDF_TEXT_PLUS_VECTOR_HIGHLIGHT` |
| `it3100-mat-031` | `OOP - cuối kì phần tự luận các kì.pdf` | 102,162 | `bd894d51b4723181…` | `PYMUPDF_TEXT` |
| `it3100-mat-032` | `OOP - giữa kì 20161.jpg` | 122,727 | `59df10aaa43d7483…` | `VISION_OCR_AND_VISUAL_REVIEW` |
| `it3100-mat-033` | `OOP - giữa kì 20232.pdf` | 1,043,217 | `2cf7915e840687cd…` | `VISION_OCR_FULL_5P` |
| `it3100-mat-034` | `OOP - thi thử kì 20222.pdf` | 1,303,753 | `432710c4be7d26de…` | `VISION_OCR_FULL_18P` |
| `it3100-mat-035` | `OOP - ôn tập.pdf` | 8,033,858 | `984625923547d2cf…` | `PYMUPDF_TEXT_PLUS_CODE_IMAGE_CHECK` |
| `it3100-mat-036` | `OOP - đề mẫu kì 20202.pdf` | 505,642 | `b7b8a00d9901de48…` | `PYMUPDF_TEXT` |
| `it3100-mat-037` | `OOP-thầy-Thành.pdf` | 1,103,680 | `16535edce91d154f…` | `SKIP_DUPLICATE_USE_MAT_033` |
| `it3100-mat-038` | `oop.pdf` | 56,299,959 | `34bdb995c23ff899…` | `SKIP_DUPLICATE_USE_MAT_024` |
| `it3100-mat-039` | `TestCuoiKy.pdf` | 3,017,942 | `6d26d51705910dc8…` | `SKIP_DUPLICATE_USE_MAT_023` |
| `it3100-mat-040` | `TNoOOP2(chcogiai).pdf` | 255,721 | `e6ce43cf641629fd…` | `SKIP_DUPLICATE_USE_MAT_036` |
| `it3100-mat-041` | `TNoOOP3(Mooc&CoPhanTichChiTiet).pdf` | 4,894,709 | `aebf87d44bae30e1…` | `SKIP_DUPLICATE_USE_MAT_027` |
| `it3100-mat-042` | `Đề 2 13_01 kem dap an.pdf` | 433,665 | `1bc3d246defa7a68…` | `PYMUPDF_TEXT` |
| `it3100-mat-043` | `Đề 6 14_01 kem dap an.pdf` | 252,901 | `b59f7fa6ad2c1c47…` | `PYMUPDF_TEXT` |
| `it3100-mat-044` | `932205579-Bộ-100-Cau-Hỏi-Trắc-Nghiệm-On-Tập-Mon-Lập-Trinh-Hướng-Đối-Tượng.pdf` | 54,054 | `ce8c2acf0e96a24f…` | `PYMUPDF_TEXT` |
| `it3100-mat-045` | `OOP - cuối kì 20192.pdf` | 30,503 | `f479613470922822…` | `PYMUPDF_TEXT` |
| `it3100-mat-046` | `OOP - cuối kì 20202.pdf` | 386,761 | `bf3c31a9e56690cd…` | `PYMUPDF_TEXT` |
| `it3100-mat-047` | `OOP - giữa kì 20222.jpg` | 516,706 | `e6f2393dd601b9c6…` | `VISION_OCR_FULL_1P` |
| `it3100-mat-048` | `OOP - giữa kì 20261.pdf` | 140,377 | `b236c292e48d5c25…` | `VISION_OCR_FULL_2P` |
| `it3100-mat-049` | `OOP - đề minh hoạ.pdf` | 185,558 | `7d19796da1a09e6b…` | `PYMUPDF_TEXT` |
| `it3100-mat-050` | `TNo_ĐềCuongBKHCM.pdf` | 4,851,784 | `26a53f40a07419e1…` | `VISION_OCR_NEEDED_59P` |
| `it3100-mat-051` | `TNoOOP1.pdf` | 366,185 | `a040d7ae16a25fe3…` | `PYMUPDF_TEXT` |
| `it3100-mat-052` | `ÔnCkiDHQG_HCM.pdf` | 2,849,742 | `b4811d697d51708e…` | `PYMUPDF_TEXT` |
| `it3100-mat-053` | `ĐềThiUET1.pdf` | 856,078 | `dc8de9f71205b718…` | `VISION_OCR_FULL_3P` |
| `it3100-mat-054` | `ĐềThiUET2.pdf` | 1,315,653 | `09b33975e8c7934b…` | `VISION_OCR_FULL_3P` |
| `it3100-mat-055` | `ĐềThiUET3.pdf` | 1,274,371 | `70c0dafb293489b7…` | `VISION_OCR_FULL_2P` |
| `it3100-mat-056` | `ĐềThiUET4.pdf` | 761,436 | `c59cdb5f04b74859…` | `VISION_OCR_FULL_3P` |
