# Publication Rights, Privacy & Staging Review — IT3100 (Phase O1)

- **Generated (UTC):** `2026-12-09T18:40:43Z`
- **Policy:** **Default-deny** (aligned with `docs/content/PUBLICATION-REVIEW.md` and `scripts/stage-static-materials.mjs`). Zero `IT3100` files are auto-approved (`APPROVED_PUBLIC = 0`, `APPROVED_OPEN_LICENSE = 0`). Raw source directory `Subjects/OOP IT3100/` stays **strictly read-only, outside Git, and unuploaded** until explicit Product Owner authorization and privacy remediation.
- **Zero Raw PII Guarantee:** All emails, 8-digit student IDs (HUST & UIT), handwritten names, Studocu downloader IDs, and URL query tokens are strictly omitted from this report and from `MATERIAL-INVENTORY.json`.

## 1. Summary Matrix

| Publication Status | PII Status | Count | Total Size (MiB) | Required Action Before Public Deploy |
| --- | --- | ---: | ---: | --- |
| `HOLD_PRIVACY` | `REDACTION_REQUIRED` | **17** | 28.07 | **BLOCKED:** Redact PII (Studocu footers / handwritten header / PDF metadata MSSV / UIT cover) + confirm rights (or supersede with clean canonical / keep `LOCAL_ONLY`) |
| `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | **10** | 34.21 | Strip PDF author metadata / internal MOOC URLs / audit screenshot pixels + confirm rights |
| `PENDING_OWNER_REVIEW` | `CLEAN` | **27** | 257.90 | Confirm owner distribution rights (+ compress 2 slides `>25 MiB` + convert JPG→PDF if hosted) |
| `LOCAL_ONLY` | `NEEDS_MANUAL_REVIEW` | **1** | 53.69 | **DO NOT DEPLOY:** Oversized `53.69 MiB` (>25 MiB limit) + near-duplicate of `it3100-mat-024` |
| `DUPLICATE_ALIAS` | `REDACTION_REQUIRED` | **1** | 0.29 | **DO NOT DEPLOY:** Exact SHA-256 duplicate alias of `it3100-mat-029` |
| **TOTAL** | | **56** | **374.15** | **0 auto-approved; 0 whole-document open licenses found** |

## 2. Cloudflare Workers Static Assets Constraints (25 MiB Limit & Format)

Existing `scripts/stage-static-materials.mjs` enforces `<= 25 MiB` (`26,214,400` bytes) and `%PDF-` magic header per publicly hosted file:

- **3 PDFs EXCEED 25 MiB (CRITICAL staging blocker unless remediated):**
  1. `it3100-mat-002` (`Bai 02 - Co ban ve Java va UML.pdf`, **46.92 MiB**, 98p) — official Chapter 2 slide deck. **Action:** Generate an image-downsampled PDF derivative under `.sanitized-materials/` (`<= 20 MiB`) if approved for public hosting.
  2. `it3100-mat-011` (`Bai 11 - JavaFX.pdf`, **44.65 MiB**, 101p) — official Chapter 11 slide deck. **Action:** Generate an image-downsampled PDF derivative under `.sanitized-materials/` (`<= 20 MiB`) if approved for public hosting.
  3. `it3100-mat-038` (`oop.pdf`, **53.69 MiB**, 117p) — bloated Print-to-PDF duplicate of `it3100-mat-024` (`14.28 MiB`). **Action:** Permanently `LOCAL_ONLY` — never stage or upload.
- **7 Non-PDF Image Files (`.jpg`):** `it3100-mat-017`, `018`, `019` (`HOLD_PRIVACY`), `020`, `021`, `032`, `047`. Require lossless JPG→PDF wrapper derivative under `.sanitized-materials/` (and raster redaction for `m019`) if approved for Original Exam Viewer.
- **Estimated Clean Staging Footprint (if HUST canonicals are later approved):** ~31–34 unique HUST PDFs (excluding 8 redundant copies + 8 external university files), estimated `~190–215 MiB` after compressing `m002` & `m011` below `20 MiB` each — well within Cloudflare Free Tier 20,000-file cap (`+~34` files = `< 0.2%` of quota).

## 3. `HOLD_PRIVACY` Queue — Redaction Required (17 Unique Files + 1 Duplicate Alias)

| ID | Institution | Path | Size | PII Flag Types (Redacted) | Recommended Disposition |
| --- | --- | --- | ---: | --- | --- |
| `it3100-mat-013` | `HUST` | `OOP IT3100/exams/HUST/CuoiKy20221.pdf` | 0.46 MiB | `internal_lms_or_mooc_url`, `personal_or_other_email`, `studocu_brand_mention`, `studocu_downloader_footer`, `studocu_link_annotation`, `studocu_watermark_id` | BLOCKED: Strip Studocu cover + 33 downloader email/ID footers + 18 internal MOOC URLs (or supersede with clean canonical it3100-mat-023). |
| `it3100-mat-014` | `HUST` | `OOP IT3100/exams/HUST/DeGiuaKyOOP20231_rumor.pdf` | 0.18 MiB | `metadata_author_present`, `personal_or_other_email`, `studocu_brand_mention`, `studocu_downloader_footer`, `studocu_link_annotation`, `studocu_watermark_id` | BLOCKED: Strip Studocu cover + 11 downloader email/ID footers + PDF author metadata before any public release. |
| `it3100-mat-015` | `HUST` | `OOP IT3100/exams/HUST/LiThuyetTongHop1.pdf` | 1.72 MiB | `metadata_author_present`, `metadata_mssv`, `personal_or_other_email`, `studocu_brand_mention`, `studocu_downloader_footer`, `studocu_link_annotation`, `studocu_watermark_id` | BLOCKED: Strip Studocu cover + 30 downloader email/ID footers + PDF author metadata (contains 8-digit student ID). |
| `it3100-mat-019` | `HUST` | `OOP IT3100/exams/HUST/OOP - cuối kì 20172.jpg` | 0.07 MiB | `scanned_image_student_name_and_mssv_2013` | BLOCKED: Raster-redact handwritten student full name, class, and 8-digit MSSV (2013xxxx) at top header before any public hosting. |
| `it3100-mat-026` | `HUST` | `OOP IT3100/exams/HUST/OOP - cuối kì 20231.pdf` | 0.39 MiB | `scanned_image_student_name_and_mssv` | BLOCKED: Raster-redact handwritten student full name, 8-digit MSSV, and STT on page 1 header before any public staging. |
| `it3100-mat-027` | `HUST` | `OOP IT3100/exams/HUST/OOP - cuối kì 20232.pdf` | 5.46 MiB | `metadata_author_present`, `metadata_mssv` | BLOCKED: Strip PDF author/XMP metadata (contains 8-digit student ID) + check 4 image-only pages before public staging. |
| `it3100-mat-028` | `HUST` | `OOP IT3100/exams/HUST/OOP - cuối kì 20241 (1).pdf` | 0.29 MiB | `metadata_author_present`, `metadata_mssv` | DO NOT UPLOAD / DO NOT EXTRACT: Exact SHA-256 byte-for-byte duplicate of it3100-mat-029 (also contains 8-digit student ID in PDF author metadata). |
| `it3100-mat-029` | `HUST` | `OOP IT3100/exams/HUST/OOP - cuối kì 20241.pdf` | 0.29 MiB | `metadata_author_present`, `metadata_mssv` | BLOCKED: Strip PDF author/XMP metadata (contains 8-digit student ID) before public staging + confirm owner rights. |
| `it3100-mat-039` | `HUST` | `OOP IT3100/exams/HUST/TestCuoiKy.pdf` | 2.88 MiB | `metadata_author_present`, `ocr_detected_studocu_downloader`, `ocr_detected_studocu_email`, `personal_or_other_email`, `studocu_brand_mention`, `studocu_downloader_footer`, `studocu_link_annotation`, `studocu_watermark_id` | BLOCKED: Studocu downloader emails on all 18 pages + near-duplicate of clean full-text it3100-mat-023. Recommend LOCAL_ONLY / supersede with it3100-mat-023. |
| `it3100-mat-040` | `HUST` | `OOP IT3100/exams/HUST/TNoOOP2(chcogiai).pdf` | 0.24 MiB | `metadata_author_present`, `personal_or_other_email`, `studocu_brand_mention`, `studocu_downloader_footer`, `studocu_link_annotation`, `studocu_watermark_id` | BLOCKED: Studocu cover + 8 downloader email/ID footers + author metadata; exact content duplicate of cleaner it3100-mat-036. Recommend supersede with it3100-mat-036. |
| `it3100-mat-041` | `HUST` | `OOP IT3100/exams/HUST/TNoOOP3(Mooc&CoPhanTichChiTiet).pdf` | 4.67 MiB | `metadata_author_present`, `metadata_mssv`, `personal_or_other_email`, `studocu_brand_mention`, `studocu_downloader_footer`, `studocu_link_annotation`, `studocu_watermark_id` | BLOCKED: Studocu cover + 96 downloader email/ID footers + PDF author metadata (8-digit student ID). Recommend supersede with sanitized it3100-mat-027. |
| `it3100-mat-050` | `EXTERNAL_HCMUT` | `OOP IT3100/exams/OtherSchool/TNo_ĐềCuongBKHCM.pdf` | 4.63 MiB | `metadata_author_present`, `ocr_detected_studocu_downloader`, `ocr_detected_studocu_email`, `personal_or_other_email`, `studocu_brand_mention`, `studocu_downloader_footer`, `studocu_link_annotation`, `studocu_watermark_id` | BLOCKED: Studocu cover + 60 downloader email/ID footers + PDF author metadata + external university source. Recommend LOCAL_ONLY. |
| `it3100-mat-051` | `EXTERNAL_TDTU` | `OOP IT3100/exams/OtherSchool/TNoOOP1.pdf` | 0.35 MiB | `metadata_author_present`, `personal_or_other_email`, `studocu_brand_mention`, `studocu_downloader_footer`, `studocu_link_annotation`, `studocu_watermark_id` | BLOCKED: Studocu cover + 13 downloader email/ID footers + PDF author metadata + external university source. Recommend LOCAL_ONLY. |
| `it3100-mat-052` | `EXTERNAL_UIT_VNUHCM` | `OOP IT3100/exams/OtherSchool/ÔnCkiDHQG_HCM.pdf` | 2.72 MiB | `metadata_author_present`, `personal_or_other_email`, `studocu_brand_mention`, `studocu_downloader_footer`, `studocu_link_annotation`, `studocu_watermark_id`, `uit_student_name_and_mssv_cover` | BLOCKED: Student full name + UIT 8-digit student ID (2052xxxx) on p.2 cover + 123 Studocu downloader email/ID footers + PDF author metadata + C++ (out-of-language for Java IT3100). Recommend LOCAL_ONLY. |
| `it3100-mat-053` | `EXTERNAL_UET_VNU` | `OOP IT3100/exams/OtherSchool/ĐềThiUET1.pdf` | 0.82 MiB | `metadata_author_present`, `ocr_detected_studocu_downloader`, `ocr_detected_studocu_email`, `personal_or_other_email`, `studocu_brand_mention`, `studocu_downloader_footer`, `studocu_link_annotation`, `studocu_watermark_id` | BLOCKED: Studocu cover + 4 downloader email/ID footers + PDF author metadata + TailieuVNU.com watermark + external UET source. Recommend LOCAL_ONLY. |
| `it3100-mat-054` | `EXTERNAL_UET_VNU` | `OOP IT3100/exams/OtherSchool/ĐềThiUET2.pdf` | 1.25 MiB | `ocr_detected_studocu_downloader`, `ocr_detected_studocu_email`, `personal_or_other_email`, `studocu_brand_mention`, `studocu_downloader_footer`, `studocu_link_annotation`, `studocu_watermark_id` | BLOCKED: Studocu cover + 4 downloader email/ID footers + TailieuVNU.com watermark + external UET source. Recommend LOCAL_ONLY. |
| `it3100-mat-055` | `EXTERNAL_UET_VNU` | `OOP IT3100/exams/OtherSchool/ĐềThiUET3.pdf` | 1.22 MiB | `ocr_detected_studocu_downloader`, `ocr_detected_studocu_email`, `personal_or_other_email`, `studocu_brand_mention`, `studocu_downloader_footer`, `studocu_link_annotation`, `studocu_watermark_id` | BLOCKED: Studocu cover + 3 downloader email/ID footers + TailieuVNU.com watermark + 61 MuPDF xref errors + external UET source. Recommend LOCAL_ONLY. |
| `it3100-mat-056` | `EXTERNAL_UET_VNU` | `OOP IT3100/exams/OtherSchool/ĐềThiUET4.pdf` | 0.73 MiB | `metadata_author_present`, `ocr_detected_studocu_downloader`, `ocr_detected_studocu_email`, `personal_or_other_email`, `studocu_brand_mention`, `studocu_downloader_footer`, `studocu_link_annotation`, `studocu_watermark_id` | BLOCKED: Studocu cover + 4 downloader email/ID footers + PDF author metadata + TailieuVNU.com watermark + external UET source. Recommend LOCAL_ONLY. |

## 4. `PENDING_OWNER_REVIEW` — Manual Privacy/Metadata Check (10 Files) & Clean (27 Files)

### 4.1 `NEEDS_MANUAL_REVIEW` (10 files + 1 `LOCAL_ONLY` `m038`)

| ID | Institution | Path | Flags | Required Action |
| --- | --- | --- | --- | --- |
| `it3100-mat-016` | `HUST` | `OOP IT3100/exams/HUST/OOP - bài tập tổng hợp.pdf` | `metadata_author_present` | Strip PDF author metadata + verify 4 image-only diagram slides + confirm owner distribution rights. |
| `it3100-mat-022` | `HUST` | `OOP IT3100/exams/HUST/OOP - cuối kì 20211.pdf` | `unreviewed_screenshot_pixels_privacy_check` | Visually inspect all 21 Moodle screenshot pages for browser tabs/usernames before public staging + confirm owner rights. |
| `it3100-mat-023` | `HUST` | `OOP IT3100/exams/HUST/OOP - cuối kì 20221.pdf` | `internal_lms_or_mooc_url` | Strip 4 internal MOOC print-footer URLs before public staging + confirm owner rights. |
| `it3100-mat-024` | `HUST` | `OOP IT3100/exams/HUST/OOP - cuối kì 20222-đã nén.pdf` | `url_query_token` | Strip 1 URL query token + spot-check camera photo pixels for student faces/IDs/screens before public staging + confirm owner rights. |
| `it3100-mat-025` | `HUST` | `OOP IT3100/exams/HUST/OOP - cuối kì 20222.pdf` | `unreviewed_screenshot_pixels_privacy_check` | Near-duplicate raw scan of it3100-mat-024 (117/117 aligned pages); recommend LOCAL_ONLY / do not duplicate-deploy alongside it3100-mat-024. |
| `it3100-mat-034` | `HUST` | `OOP IT3100/exams/HUST/OOP - thi thử kì 20222.pdf` | `unreviewed_screenshot_pixels_privacy_check` | Visually inspect 18 screenshot pages for browser chrome/user profile icons before public staging + confirm owner rights. |
| `it3100-mat-036` | `HUST` | `OOP IT3100/exams/HUST/OOP - đề mẫu kì 20202.pdf` | `metadata_author_present` | Strip PDF author metadata + confirm owner distribution rights. |
| `it3100-mat-038` | `HUST` | `OOP IT3100/exams/HUST/oop.pdf` | `metadata_author_present`, `url_query_token` | DO NOT DEPLOY (53.69 MiB > 25 MiB Cloudflare limit + near-duplicate of it3100-mat-024 + author metadata + URL query token). Keep LOCAL_ONLY. |
| `it3100-mat-044` | `EXTERNAL_PTIT` | `OOP IT3100/exams/OtherSchool/932205579-Bộ-100-Cau-Hỏi-Trắc-Nghiệm-On-Tập-Mon-Lập-Trinh-Hướng-Đối-Tượng.pdf` | `metadata_author_present` | External university + Scribd source: strip PDF author metadata; recommend LOCAL_ONLY unless copyright cleared (use only for supplementary Java OOP practice tagged External). |
| `it3100-mat-045` | `HUST` | `OOP IT3100/exams/OtherSchool/OOP - cuối kì 20192.pdf` | `metadata_author_present` | Strip PDF author metadata + confirm owner distribution rights. |
| `it3100-mat-049` | `UNKNOWN_LIKELY_HUST` | `OOP IT3100/exams/OtherSchool/OOP - đề minh hoạ.pdf` | `metadata_author_present` | Strip PDF author metadata + confirm institution/owner distribution rights. |

### 4.2 Commercial Platform & External Copyright Risk Summary
- **Studocu downloads (`13` files):** `m013`, `014`, `015`, `039`, `040`, `041`, `050`, `051`, `052`, `053`, `054`, `055`, `056` — all carry Studocu cover pages, `lOMoARcPSD|...` watermark IDs, and personal downloader emails on every page. **Strong recommendation:** For the 4 HUST near-duplicates (`m013`, `m039`, `m040`, `m041`), keep `LOCAL_ONLY` and use the clean non-Studocu canonicals (`m023`, `m036`, `m027`) instead; for the 7 external Studocu files (`m050`–`m056`), keep `LOCAL_ONLY` due to third-party university copyright + Studocu ToS.
- **Scribd download (`1` file):** `it3100-mat-044` (`932205579-Bộ-100-Cau-Hỏi...pdf`, PTIT `INT1332`) — recommend `LOCAL_ONLY` (external university + Scribd origin).
- **TailieuVNU.com watermark (`4` files):** `it3100-mat-053`..`056` (UET-VNU) — third-party watermarked scans; recommend `LOCAL_ONLY`.

## 5. Full 56-File Owner Review Checklist

| ID | Status | PII | Size | Institution | Original File | Planned Object Key | Owner Sign-off |
| --- | --- | --- | ---: | --- | --- | --- | :---: |
| `it3100-mat-001` | `PENDING_OWNER_REVIEW` | `CLEAN` | 15.30 MiB | `HUST` | `Bai 01 - Tong quan OOP.pdf` | `materials/it3100/it3100-mat-001-f2c098a3.pdf` | [ ] |
| `it3100-mat-002` | `PENDING_OWNER_REVIEW` | `CLEAN` | 46.92 MiB | `HUST` | `Bai 02 - Co ban ve Java va UML.pdf` | `materials/it3100/it3100-mat-002-692c9cf7.pdf` | [ ] |
| `it3100-mat-003` | `PENDING_OWNER_REVIEW` | `CLEAN` | 12.49 MiB | `HUST` | `Bai 03 - Truu tuong hoa va Dong goi.pdf` | `materials/it3100/it3100-mat-003-f5c7a8a4.pdf` | [ ] |
| `it3100-mat-004` | `PENDING_OWNER_REVIEW` | `CLEAN` | 12.66 MiB | `HUST` | `Bai 04 - Khoi tao va su dung doi tuong.pdf` | `materials/it3100/it3100-mat-004-79755893.pdf` | [ ] |
| `it3100-mat-005` | `PENDING_OWNER_REVIEW` | `CLEAN` | 19.17 MiB | `HUST` | `Bai 05 - Cac ky thuat xay dung lop va su dung DT.pdf` | `materials/it3100/it3100-mat-005-3e7ebf3e.pdf` | [ ] |
| `it3100-mat-006` | `PENDING_OWNER_REVIEW` | `CLEAN` | 13.69 MiB | `HUST` | `Bai 06 - Ket tap va ke thua.pdf` | `materials/it3100/it3100-mat-006-4eab08ab.pdf` | [ ] |
| `it3100-mat-007` | `PENDING_OWNER_REVIEW` | `CLEAN` | 18.09 MiB | `HUST` | `Bai 07 - Mot so ky thuat trong ke thua.pdf` | `materials/it3100/it3100-mat-007-4ea66457.pdf` | [ ] |
| `it3100-mat-008` | `PENDING_OWNER_REVIEW` | `CLEAN` | 10.74 MiB | `HUST` | `Bai 08 - Da hinh.pdf` | `materials/it3100/it3100-mat-008-b50e06d8.pdf` | [ ] |
| `it3100-mat-009` | `PENDING_OWNER_REVIEW` | `CLEAN` | 18.81 MiB | `HUST` | `Bai 09 - Lap trinh tong quat.pdf` | `materials/it3100/it3100-mat-009-0e969d0e.pdf` | [ ] |
| `it3100-mat-010` | `PENDING_OWNER_REVIEW` | `CLEAN` | 15.30 MiB | `HUST` | `Bai 10 - Ngoai le va xu ly ngoai le.pdf` | `materials/it3100/it3100-mat-010-3ddbf73c.pdf` | [ ] |
| `it3100-mat-011` | `PENDING_OWNER_REVIEW` | `CLEAN` | 44.65 MiB | `HUST` | `Bai 11 - JavaFX.pdf` | `materials/it3100/it3100-mat-011-4eaf3cb1.pdf` | [ ] |
| `it3100-mat-012` | `PENDING_OWNER_REVIEW` | `CLEAN` | 17.27 MiB | `HUST` | `Bai 12 - Bieu do lop.pdf` | `materials/it3100/it3100-mat-012-55a0e6a0.pdf` | [ ] |
| `it3100-mat-013` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 0.46 MiB | `HUST` | `CuoiKy20221.pdf` | `materials/it3100/it3100-mat-013-5d95c95a.pdf` | [ ] |
| `it3100-mat-014` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 0.18 MiB | `HUST` | `DeGiuaKyOOP20231_rumor.pdf` | `materials/it3100/it3100-mat-014-e1e4e46f.pdf` | [ ] |
| `it3100-mat-015` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 1.72 MiB | `HUST` | `LiThuyetTongHop1.pdf` | `materials/it3100/it3100-mat-015-8330961e.pdf` | [ ] |
| `it3100-mat-016` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 0.89 MiB | `HUST` | `OOP - bài tập tổng hợp.pdf` | `materials/it3100/it3100-mat-016-283fe62b.pdf` | [ ] |
| `it3100-mat-017` | `PENDING_OWNER_REVIEW` | `CLEAN` | 0.08 MiB | `HUST` | `OOP - cuối kì 20161.jpg` | `materials/it3100/it3100-mat-017-575cdcdb.pdf (requires JPG->PDF derivative)` | [ ] |
| `it3100-mat-018` | `PENDING_OWNER_REVIEW` | `CLEAN` | 0.07 MiB | `HUST` | `OOP - cuối kì 20162.jpg` | `materials/it3100/it3100-mat-018-2ae0b68a.pdf (requires JPG->PDF derivative)` | [ ] |
| `it3100-mat-019` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 0.07 MiB | `HUST` | `OOP - cuối kì 20172.jpg` | `materials/it3100/it3100-mat-019-314c0bab.pdf (requires JPG->PDF derivative)` | [ ] |
| `it3100-mat-020` | `PENDING_OWNER_REVIEW` | `CLEAN` | 0.49 MiB | `HUST` | `OOP - cuối kì 20182.jpg` | `materials/it3100/it3100-mat-020-27736460.pdf (requires JPG->PDF derivative)` | [ ] |
| `it3100-mat-021` | `PENDING_OWNER_REVIEW` | `CLEAN` | 0.05 MiB | `HUST` | `OOP - cuối kì 20201.jpg` | `materials/it3100/it3100-mat-021-d128905f.pdf (requires JPG->PDF derivative)` | [ ] |
| `it3100-mat-022` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 2.51 MiB | `HUST` | `OOP - cuối kì 20211.pdf` | `materials/it3100/it3100-mat-022-6e3b9d92.pdf` | [ ] |
| `it3100-mat-023` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 1.02 MiB | `HUST` | `OOP - cuối kì 20221.pdf` | `materials/it3100/it3100-mat-023-9f6cc608.pdf` | [ ] |
| `it3100-mat-024` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 14.28 MiB | `HUST` | `OOP - cuối kì 20222-đã nén.pdf` | `materials/it3100/it3100-mat-024-73122213.pdf` | [ ] |
| `it3100-mat-025` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 13.52 MiB | `HUST` | `OOP - cuối kì 20222.pdf` | `materials/it3100/it3100-mat-025-e25f0c53.pdf` | [ ] |
| `it3100-mat-026` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 0.39 MiB | `HUST` | `OOP - cuối kì 20231.pdf` | `materials/it3100/it3100-mat-026-dd0c588b.pdf` | [ ] |
| `it3100-mat-027` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 5.46 MiB | `HUST` | `OOP - cuối kì 20232.pdf` | `materials/it3100/it3100-mat-027-eafd0134.pdf` | [ ] |
| `it3100-mat-028` | `DUPLICATE_ALIAS` | `REDACTION_REQUIRED` | 0.29 MiB | `HUST` | `OOP - cuối kì 20241 (1).pdf` | `materials/it3100/it3100-mat-028-f08cf044.pdf` | [ ] |
| `it3100-mat-029` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 0.29 MiB | `HUST` | `OOP - cuối kì 20241.pdf` | `materials/it3100/it3100-mat-029-f08cf044.pdf` | [ ] |
| `it3100-mat-030` | `PENDING_OWNER_REVIEW` | `CLEAN` | 0.56 MiB | `HUST` | `OOP - cuối kì 20242.pdf` | `materials/it3100/it3100-mat-030-bc61b0f5.pdf` | [ ] |
| `it3100-mat-031` | `PENDING_OWNER_REVIEW` | `CLEAN` | 0.10 MiB | `HUST` | `OOP - cuối kì phần tự luận các kì.pdf` | `materials/it3100/it3100-mat-031-bd894d51.pdf` | [ ] |
| `it3100-mat-032` | `PENDING_OWNER_REVIEW` | `CLEAN` | 0.12 MiB | `HUST` | `OOP - giữa kì 20161.jpg` | `materials/it3100/it3100-mat-032-59df10aa.pdf (requires JPG->PDF derivative)` | [ ] |
| `it3100-mat-033` | `PENDING_OWNER_REVIEW` | `CLEAN` | 0.99 MiB | `HUST` | `OOP - giữa kì 20232.pdf` | `materials/it3100/it3100-mat-033-2cf7915e.pdf` | [ ] |
| `it3100-mat-034` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 1.24 MiB | `HUST` | `OOP - thi thử kì 20222.pdf` | `materials/it3100/it3100-mat-034-432710c4.pdf` | [ ] |
| `it3100-mat-035` | `PENDING_OWNER_REVIEW` | `CLEAN` | 7.66 MiB | `HUST` | `OOP - ôn tập.pdf` | `materials/it3100/it3100-mat-035-98462592.pdf` | [ ] |
| `it3100-mat-036` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 0.48 MiB | `HUST` | `OOP - đề mẫu kì 20202.pdf` | `materials/it3100/it3100-mat-036-b7b8a00d.pdf` | [ ] |
| `it3100-mat-037` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.05 MiB | `HUST` | `OOP-thầy-Thành.pdf` | `materials/it3100/it3100-mat-037-16535edc.pdf` | [ ] |
| `it3100-mat-038` | `LOCAL_ONLY` | `NEEDS_MANUAL_REVIEW` | 53.69 MiB | `HUST` | `oop.pdf` | `materials/it3100/it3100-mat-038-34bdb995.pdf` | [ ] |
| `it3100-mat-039` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 2.88 MiB | `HUST` | `TestCuoiKy.pdf` | `materials/it3100/it3100-mat-039-6d26d517.pdf` | [ ] |
| `it3100-mat-040` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 0.24 MiB | `HUST` | `TNoOOP2(chcogiai).pdf` | `materials/it3100/it3100-mat-040-e6ce43cf.pdf` | [ ] |
| `it3100-mat-041` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 4.67 MiB | `HUST` | `TNoOOP3(Mooc&CoPhanTichChiTiet).pdf` | `materials/it3100/it3100-mat-041-aebf87d4.pdf` | [ ] |
| `it3100-mat-042` | `PENDING_OWNER_REVIEW` | `CLEAN` | 0.41 MiB | `HUST` | `Đề 2 13_01 kem dap an.pdf` | `materials/it3100/it3100-mat-042-1bc3d246.pdf` | [ ] |
| `it3100-mat-043` | `PENDING_OWNER_REVIEW` | `CLEAN` | 0.24 MiB | `HUST` | `Đề 6 14_01 kem dap an.pdf` | `materials/it3100/it3100-mat-043-b59f7fa6.pdf` | [ ] |
| `it3100-mat-044` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 0.05 MiB | `EXTERNAL_PTIT` | `932205579-Bộ-100-Cau-Hỏi-Trắc-Nghiệm-On-Tập-Mon-Lập-Trinh-Hướng-Đối-Tượng.pdf` | `materials/it3100/it3100-mat-044-ce8c2acf.pdf` | [ ] |
| `it3100-mat-045` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 0.03 MiB | `HUST` | `OOP - cuối kì 20192.pdf` | `materials/it3100/it3100-mat-045-f4796134.pdf` | [ ] |
| `it3100-mat-046` | `PENDING_OWNER_REVIEW` | `CLEAN` | 0.37 MiB | `HUST` | `OOP - cuối kì 20202.pdf` | `materials/it3100/it3100-mat-046-bf3c31a9.pdf` | [ ] |
| `it3100-mat-047` | `PENDING_OWNER_REVIEW` | `CLEAN` | 0.49 MiB | `HUST` | `OOP - giữa kì 20222.jpg` | `materials/it3100/it3100-mat-047-e6f2393d.pdf (requires JPG->PDF derivative)` | [ ] |
| `it3100-mat-048` | `PENDING_OWNER_REVIEW` | `CLEAN` | 0.13 MiB | `HUST` | `OOP - giữa kì 20261.pdf` | `materials/it3100/it3100-mat-048-b236c292.pdf` | [ ] |
| `it3100-mat-049` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 0.18 MiB | `UNKNOWN_LIKELY_HUST` | `OOP - đề minh hoạ.pdf` | `materials/it3100/it3100-mat-049-7d19796d.pdf` | [ ] |
| `it3100-mat-050` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 4.63 MiB | `EXTERNAL_HCMUT` | `TNo_ĐềCuongBKHCM.pdf` | `materials/it3100/it3100-mat-050-26a53f40.pdf` | [ ] |
| `it3100-mat-051` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 0.35 MiB | `EXTERNAL_TDTU` | `TNoOOP1.pdf` | `materials/it3100/it3100-mat-051-a040d7ae.pdf` | [ ] |
| `it3100-mat-052` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 2.72 MiB | `EXTERNAL_UIT_VNUHCM` | `ÔnCkiDHQG_HCM.pdf` | `materials/it3100/it3100-mat-052-b4811d69.pdf` | [ ] |
| `it3100-mat-053` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 0.82 MiB | `EXTERNAL_UET_VNU` | `ĐềThiUET1.pdf` | `materials/it3100/it3100-mat-053-dc8de9f7.pdf` | [ ] |
| `it3100-mat-054` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 1.25 MiB | `EXTERNAL_UET_VNU` | `ĐềThiUET2.pdf` | `materials/it3100/it3100-mat-054-09b33975.pdf` | [ ] |
| `it3100-mat-055` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 1.22 MiB | `EXTERNAL_UET_VNU` | `ĐềThiUET3.pdf` | `materials/it3100/it3100-mat-055-70c0dafb.pdf` | [ ] |
| `it3100-mat-056` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 0.73 MiB | `EXTERNAL_UET_VNU` | `ĐềThiUET4.pdf` | `materials/it3100/it3100-mat-056-c59cdb5f.pdf` | [ ] |
