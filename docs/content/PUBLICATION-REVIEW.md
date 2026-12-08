# Publication Rights & Privacy Review — Exam Studio v1.0

- **Generated (UTC):** `2026-12-08T20:42:28Z`
- **Policy:** Default-deny. Raw source directories (`ML&DM IT3190/`, `CNPM IT3180/`, `PTTKHT IT3120/`) stay **outside Git** and **unuploaded to Cloudflare/R2** until the repository owner confirms distribution rights and clears privacy holds.
- **Machine-readable manifest:** [`PUBLICATION-MANIFEST.json`](./PUBLICATION-MANIFEST.json)

## 1. Summary

| Publication Status | PII Status | Count | Action Before Public Deploy |
| --- | --- | ---: | --- |
| `APPROVED_OPEN_LICENSE` | `CLEAN` | **0** | None (0 files have a whole-document open license) |
| `HOLD_PRIVACY` | `REDACTION_REQUIRED` | **8** | **BLOCKED:** Must redact PII (text +/or raster pixels + metadata) AND confirm rights |
| `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | **22** | Strip internal LMS/form footer URLs / check scanned screenshot pixels + confirm rights |
| `PENDING_OWNER_REVIEW` | `CLEAN` | **110** | Owner copyright/distribution confirmation only |
| `DUPLICATE_ALIAS` | — | **1** | Do not upload (exact SHA-256 alias of `it3180-mat-060`) |
| **TOTAL** | | **141** | **140 unique files + 1 duplicate alias** |

> **Open-license verification note:** Full-text scan across all 4,012 PDF pages + 1 DOCX found **zero** whole-document open licenses. `ML&DM IT3190/Slide/L3-linear-regression.pdf` (p22) contains `CC BY 4.0` solely as a Wikimedia credit for one embedded diagram, so the slide deck remains `UNKNOWN_REQUIRES_OWNER_CONFIRMATION`.
> **Cloudflare size check:** All 140 unique files are `< 25 MiB` (largest is `18.61 MiB` / `19.51 MB`), though **Cloudflare R2** is still recommended over Workers Static Assets for approved PDFs (HTTP Range support, decoupled purge/takedown, smaller app deploys).

## 2. `HOLD_PRIVACY` — Redaction Required (8 unique files)

Raw personal data (emails, phone numbers, MSSVs, names, tokens) is **intentionally omitted** from this table.

| ID | Subject | Path | High-Severity Flag Types | Sample Pages | Required Remediation | Owner Sign-off |
| --- | --- | --- | --- | --- | --- | :---: |
| `it3190-mat-019` | `it3190` | `ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20242.pdf` | `student_email_hust_sis, student_id_mssv_8digit, studocu_downloader_footer, studocu_watermark_id` | See `piiSummary` in JSON | Mask student email + MSSV on p1; strip Studocu watermarks (p1–13). | [ ] |
| `it3190-mat-020` | `it3190` | `ML&DM IT3190/Đề thi cuối kì/Học máy - giữa kì 20261.pdf` | `form_user_greeting_name` | See `piiSummary` in JSON | Mask Microsoft Forms user greeting banner on p1. | [ ] |
| `it3180-mat-066` | `it3180` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - cuối kì 20211.pdf` | `scanned_image_student_name_and_mssv, unocrd_image_pages_privacy_check` | See `piiSummary` in JSON | Raster-redact Moodle Quiz navigation student name + MSSV on p1 (and audit p2–23 images). | [ ] |
| `it3180-mat-072` | `it3180` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz cô Mai Anh.pdf` | `student_email_hust_sis, lecturer_email_hust, metadata_email` | See `piiSummary` in JSON | Redact student email on p1; strip lecturer email from p31 & PDF metadata if public. | [ ] |
| `it3180-mat-078` | `it3180` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - đáp án phần tự luận cuối kì 20242.pdf` | `personal_email, studocu_downloader_footer, studocu_watermark_id` | See `piiSummary` in JSON | Remove Studocu downloader name/email footer & watermark on p1–3. | [ ] |
| `it3120-mat-001` | `it3120` | `PTTKHT IT3120/Slide/l00-Course Overview.pdf` | `vn_mobile_phone, lecturer_email_hust` | See `piiSummary` in JSON | Redact lecturer personal mobile phone number (and optionally email) on p3. | [ ] |
| `it3120-mat-019` | `it3120` | `PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20202.pdf` | `scanned_image_student_name_and_mssv, unocrd_image_pages_privacy_check` | See `piiSummary` in JSON | Replace with clean standalone `it3120-mat-038`; exclude/redact handwritten student answer photos (p3–14). | [ ] |
| `it3120-mat-035` | `it3120` | `PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - thi thử kì 20242.pdf` | `student_email_hust_sis, student_id_mssv_8digit, unocrd_image_pages_privacy_check` | See `piiSummary` in JSON | Mask student email + MSSV across all 20 flagged occurrences (and inspect image p9). | [ ] |

## 3. `PENDING_OWNER_REVIEW` — Manual Privacy Check Recommended

These files do not show confirmed emails/phones/MSSVs in their extracted text layers, but contain **internal LMS/MOOC/LAN print-footer URLs** (with `attempt=` / `cmid=` / `fbclid=`), **Studocu watermarks**, or **un-OCR'd screenshot pages** whose pixels must be checked before public upload.

| ID | Subject | Path | Flags |
| --- | --- | --- | --- |
| `it3190-mat-015` | `it3190` | `ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20211.pdf` | `unocrd_image_pages_privacy_check` |
| `it3190-mat-016` | `it3190` | `ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20212.pdf` | `unocrd_image_pages_privacy_check, studocu_downloader_footer, studocu_watermark_id` |
| `it3190-mat-017` | `it3190` | `ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20221.pdf` | `unocrd_image_pages_privacy_check` |
| `it3190-mat-018` | `it3190` | `ML&DM IT3190/Đề thi cuối kì/Học máy - cuối kì 20222.pdf` | `unocrd_image_pages_privacy_check` |
| `it3180-mat-060` | `it3180` | `CNPM IT3180/Tổng hợp quiz/Công-nghệ-phần-mềm-giữa-kì-20242.pdf` | `lms_url_with_attempt_or_token` |
| `it3180-mat-061` | `it3180` | `CNPM IT3180/Tổng hợp quiz/Công-nghệ-phần-mềm-quiz-LMS-kì-20242-VN.pdf` | `unocrd_image_pages_privacy_check, lms_url_with_attempt_or_token` |
| `it3180-mat-062` | `it3180` | `CNPM IT3180/Tổng hợp quiz/Quiz.pdf` | `unocrd_image_pages_privacy_check` |
| `it3180-mat-063` | `it3180` | `CNPM IT3180/Tổng hợp quiz/quizz lms ck.pdf` | `lms_url_with_attempt_or_token` |
| `it3180-mat-064` | `it3180` | `CNPM IT3180/Đáp án quiz hàng tuần.pdf` | `unocrd_image_pages_privacy_check, lms_url_with_attempt_or_token` |
| `it3180-mat-067` | `it3180` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - cuối kì 20221.pdf` | `internal_mooc_courseware_url` |
| `it3180-mat-070` | `it3180` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - phần tự luận cuối kì 20231.pdf` | `unocrd_image_pages_privacy_check` |
| `it3180-mat-071` | `it3180` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz 100 câu.pdf` | `lms_url_with_attempt_or_token` |
| `it3180-mat-073` | `it3180` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - quiz LMS.pdf` | `unocrd_image_pages_privacy_check, lms_url_with_attempt_or_token` |
| `it3180-mat-074` | `it3180` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - thi thử kì 20221.pdf` | `unocrd_image_pages_privacy_check, lms_url_with_attempt_or_token` |
| `it3180-mat-075` | `it3180` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - ôn tập cuối kì 20252.pdf` | `unocrd_image_pages_privacy_check` |
| `it3180-mat-079` | `it3180` | `CNPM IT3180/Đề thi/Công nghệ phần mềm - đáp án phần tự luận cuối kì 20251.pdf` | `unocrd_image_pages_privacy_check` |
| `it3120-mat-020` | `it3120` | `PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20211.pdf` | `unocrd_image_pages_privacy_check` |
| `it3120-mat-023` | `it3120` | `PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20222.pdf` | `unocrd_image_pages_privacy_check, internal_mooc_courseware_url` |
| `it3120-mat-026` | `it3120` | `PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20242.pdf` | `lms_url_with_attempt_or_token` |
| `it3120-mat-027` | `it3120` | `PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20251.pdf` | `lms_url_with_attempt_or_token` |
| `it3120-mat-036` | `it3120` | `PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - tổng ôn 1.pdf` | `lms_url_with_attempt_or_token` |
| `it3120-mat-037` | `it3120` | `PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - tổng ôn 2.pdf` | `lms_url_with_attempt_or_token` |

## 4. Full Publication Manifest (All 141 Files)

### IT3190 — Nhập môn Học máy và Khai phá dữ liệu

| ID | Status | PII | Size | Original File | Planned R2 Object Key | Decision |
| --- | --- | --- | ---: | --- | --- | :---: |
| `it3190-mat-001` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.86 MiB | `L0-intro.pdf` | `materials/it3190/46da039a459e-l0-intro.pdf` | [ ] |
| `it3190-mat-002` | `PENDING_OWNER_REVIEW` | `CLEAN` | 5.26 MiB | `L1-introduction.pdf` | `materials/it3190/b670f6994684-l1-introduction.pdf` | [ ] |
| `it3190-mat-003` | `PENDING_OWNER_REVIEW` | `CLEAN` | 3.90 MiB | `L1.2-data-mining.pdf` | `materials/it3190/f378407a6427-l1-2-data-mining.pdf` | [ ] |
| `it3190-mat-004` | `PENDING_OWNER_REVIEW` | `CLEAN` | 4.70 MiB | `L10-neural-network.pdf` | `materials/it3190/1969a7a0ab26-l10-neural-network.pdf` | [ ] |
| `it3190-mat-005` | `PENDING_OWNER_REVIEW` | `CLEAN` | 3.76 MiB | `L11-SVM.pdf` | `materials/it3190/18f621163dae-l11-svm.pdf` | [ ] |
| `it3190-mat-006` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.88 MiB | `L12-assoc-rules.pdf` | `materials/it3190/33ac547f428e-l12-assoc-rules.pdf` | [ ] |
| `it3190-mat-007` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.72 MiB | `L2-preprocess.pdf` | `materials/it3190/0569ead77887-l2-preprocess.pdf` | [ ] |
| `it3190-mat-008` | `PENDING_OWNER_REVIEW` | `CLEAN` | 3.62 MiB | `L3-linear-regression.pdf` | `materials/it3190/b146e5eacc28-l3-linear-regression.pdf` | [ ] |
| `it3190-mat-009` | `PENDING_OWNER_REVIEW` | `CLEAN` | 3.25 MiB | `L4-5-clustering.pdf` | `materials/it3190/5795b453e476-l4-5-clustering.pdf` | [ ] |
| `it3190-mat-010` | `PENDING_OWNER_REVIEW` | `CLEAN` | 2.37 MiB | `L6-model-assessment.pdf` | `materials/it3190/d25a23978149-l6-model-assessment.pdf` | [ ] |
| `it3190-mat-011` | `PENDING_OWNER_REVIEW` | `CLEAN` | 2.24 MiB | `L7-KNN.pdf` | `materials/it3190/d6504f12c824-l7-knn.pdf` | [ ] |
| `it3190-mat-012` | `PENDING_OWNER_REVIEW` | `CLEAN` | 3.48 MiB | `L8-random-forests.pdf` | `materials/it3190/e1c653c75339-l8-random-forests.pdf` | [ ] |
| `it3190-mat-013` | `PENDING_OWNER_REVIEW` | `CLEAN` | 2.07 MiB | `L9-prob-model.pdf` | `materials/it3190/5237a2eb31f8-l9-prob-model.pdf` | [ ] |
| `it3190-mat-014` | `PENDING_OWNER_REVIEW` | `CLEAN` | 2.29 MiB | `L9.1-pro-models-em.pdf` | `materials/it3190/d178bf308f9d-l9-1-pro-models-em.pdf` | [ ] |
| `it3190-mat-015` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 2.57 MiB | `Học máy - cuối kì 20211.pdf` | `materials/it3190/19f06a3370d1-hoc-may-cuoi-ki-20211.pdf` | [ ] |
| `it3190-mat-016` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 2.45 MiB | `Học máy - cuối kì 20212.pdf` | `materials/it3190/d8f4b2d59610-hoc-may-cuoi-ki-20212.pdf` | [ ] |
| `it3190-mat-017` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 2.22 MiB | `Học máy - cuối kì 20221.pdf` | `materials/it3190/8102413c1a3f-hoc-may-cuoi-ki-20221.pdf` | [ ] |
| `it3190-mat-018` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 2.90 MiB | `Học máy - cuối kì 20222.pdf` | `materials/it3190/b4d443d5d23f-hoc-may-cuoi-ki-20222.pdf` | [ ] |
| `it3190-mat-019` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 723.8 KiB | `Học máy - cuối kì 20242.pdf` | `materials/it3190/919936689a17-hoc-may-cuoi-ki-20242.pdf` | [ ] |
| `it3190-mat-020` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 1.88 MiB | `Học máy - giữa kì 20261.pdf` | `materials/it3190/d37ca8da6951-hoc-may-giua-ki-20261.pdf` | [ ] |

### IT3180 — Nhập môn Công nghệ phần mềm

| ID | Status | PII | Size | Original File | Planned R2 Object Key | Decision |
| --- | --- | --- | ---: | --- | --- | :---: |
| `it3180-mat-001` | `PENDING_OWNER_REVIEW` | `CLEAN` | 897.2 KiB | `IT3180-Pr01_Prj-C2_final.pdf` | `materials/it3180/bedf2de9b5b9-it3180-pr01-prj-c2-final.pdf` | [ ] |
| `it3180-mat-002` | `PENDING_OWNER_REVIEW` | `CLEAN` | 5.12 MiB | `IT3180-Pr02_Prj-C3_final.pdf` | `materials/it3180/3f5ee4a95834-it3180-pr02-prj-c3-final.pdf` | [ ] |
| `it3180-mat-003` | `PENDING_OWNER_REVIEW` | `CLEAN` | 644.1 KiB | `IT3180_0101_C1.1-Software_final.pdf` | `materials/it3180/982ada5f1af9-it3180-0101-c1-1-software-final.pdf` | [ ] |
| `it3180-mat-004` | `PENDING_OWNER_REVIEW` | `CLEAN` | 745.7 KiB | `IT3180_0102_C1.2-SoftwareEngineering_final.pdf` | `materials/it3180/e8f95a22e85b-it3180-0102-c1-2-softwareengineering-final.pdf` | [ ] |
| `it3180-mat-005` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.01 MiB | `IT3180_0103_C1.3-SERoles_final.pdf` | `materials/it3180/93cffdd46a27-it3180-0103-c1-3-seroles-final.pdf` | [ ] |
| `it3180-mat-006` | `PENDING_OWNER_REVIEW` | `CLEAN` | 757.9 KiB | `IT3180_0104_C1.4-SEProblems_final.pdf` | `materials/it3180/b92fe2a5d9e3-it3180-0104-c1-4-seproblems-final.pdf` | [ ] |
| `it3180-mat-007` | `PENDING_OWNER_REVIEW` | `CLEAN` | 824.7 KiB | `IT3180_0201_C2.1-Intro_final.pdf` | `materials/it3180/d3ec55b97fc4-it3180-0201-c2-1-intro-final.pdf` | [ ] |
| `it3180-mat-008` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1012.0 KiB | `IT3180_0202_C2.2-SoftwareProcess_final.pdf` | `materials/it3180/d4aa047005e4-it3180-0202-c2-2-softwareprocess-final.pdf` | [ ] |
| `it3180-mat-009` | `PENDING_OWNER_REVIEW` | `CLEAN` | 902.9 KiB | `IT3180_0203_C2.3-SoftwareProcessModels_final.pdf` | `materials/it3180/f94f2cdabd7d-it3180-0203-c2-3-softwareprocessmodels-final.pdf` | [ ] |
| `it3180-mat-010` | `PENDING_OWNER_REVIEW` | `CLEAN` | 848.3 KiB | `IT3180_0204_C2.4-Ex_final.pdf` | `materials/it3180/0d5fe67d7ce0-it3180-0204-c2-4-ex-final.pdf` | [ ] |
| `it3180-mat-011` | `PENDING_OWNER_REVIEW` | `CLEAN` | 828.2 KiB | `IT3180_0301_C3.1-Intro_final.pdf` | `materials/it3180/501a2e48dc89-it3180-0301-c3-1-intro-final.pdf` | [ ] |
| `it3180-mat-012` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.23 MiB | `IT3180_0302_C3.2-AgilePrinciples_final.pdf` | `materials/it3180/5fe5cc8026eb-it3180-0302-c3-2-agileprinciples-final.pdf` | [ ] |
| `it3180-mat-013` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1010.5 KiB | `IT3180_0303_C3.3-DiscusstionAgile_final.pdf` | `materials/it3180/5db9622a8991-it3180-0303-c3-3-discusstionagile-final.pdf` | [ ] |
| `it3180-mat-014` | `PENDING_OWNER_REVIEW` | `CLEAN` | 952.6 KiB | `IT3180_0304_C3.4-ScrumProcess_final.pdf` | `materials/it3180/75220df69704-it3180-0304-c3-4-scrumprocess-final.pdf` | [ ] |
| `it3180-mat-015` | `PENDING_OWNER_REVIEW` | `CLEAN` | 798.1 KiB | `IT3180_0401_C4.1_intro_final.pdf` | `materials/it3180/a9fa2b958a7b-it3180-0401-c4-1-intro-final.pdf` | [ ] |
| `it3180-mat-016` | `PENDING_OWNER_REVIEW` | `CLEAN` | 787.4 KiB | `IT3180_0402_C4.2_ProjectManagementProcesses_final (1).pdf` | `materials/it3180/6766f5dcbb3f-it3180-0402-c4-2-projectmanagementprocesses-final-1.pdf` | [ ] |
| `it3180-mat-017` | `PENDING_OWNER_REVIEW` | `CLEAN` | 986.0 KiB | `IT3180_0403_C4.3-Ex-Planning_final.pdf` | `materials/it3180/1dadd53755b9-it3180-0403-c4-3-ex-planning-final.pdf` | [ ] |
| `it3180-mat-018` | `PENDING_OWNER_REVIEW` | `CLEAN` | 738.1 KiB | `IT3180_0404_C4.4_RiskManagement_final.pdf` | `materials/it3180/81c158d1f4d8-it3180-0404-c4-4-riskmanagement-final.pdf` | [ ] |
| `it3180-mat-019` | `PENDING_OWNER_REVIEW` | `CLEAN` | 862.8 KiB | `IT3180_0501_C5.1-SCMConcepts_final.pdf` | `materials/it3180/e9cc21300860-it3180-0501-c5-1-scmconcepts-final.pdf` | [ ] |
| `it3180-mat-020` | `PENDING_OWNER_REVIEW` | `CLEAN` | 827.7 KiB | `IT3180_0502_C5.2-SCMProcess_final.pdf` | `materials/it3180/f500f09c647e-it3180-0502-c5-2-scmprocess-final.pdf` | [ ] |
| `it3180-mat-021` | `PENDING_OWNER_REVIEW` | `CLEAN` | 772.8 KiB | `IT3180_0503_C5.3-VersionControl_final.pdf` | `materials/it3180/efb69e03d9ec-it3180-0503-c5-3-versioncontrol-final.pdf` | [ ] |
| `it3180-mat-022` | `PENDING_OWNER_REVIEW` | `CLEAN` | 817.5 KiB | `IT3180_0504_C5.4-Ex_final.pdf` | `materials/it3180/68c4c465db38-it3180-0504-c5-4-ex-final.pdf` | [ ] |
| `it3180-mat-023` | `PENDING_OWNER_REVIEW` | `CLEAN` | 812.5 KiB | `IT3180_0601_C6.1-REIntroduction_final.pdf` | `materials/it3180/3373693c7fc0-it3180-0601-c6-1-reintroduction-final.pdf` | [ ] |
| `it3180-mat-024` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.04 MiB | `IT3180_0602_C6.2-REProcess_final.pdf` | `materials/it3180/d3ea4c78b4be-it3180-0602-c6-2-reprocess-final.pdf` | [ ] |
| `it3180-mat-025` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.38 MiB | `IT3180_0603_C6.3-REModeling_final.pdf` | `materials/it3180/ab4031a872a8-it3180-0603-c6-3-remodeling-final.pdf` | [ ] |
| `it3180-mat-026` | `PENDING_OWNER_REVIEW` | `CLEAN` | 990.6 KiB | `IT3180_0604_C6.4-REModelingTool-1_final.pdf` | `materials/it3180/a8a7f1dceaf6-it3180-0604-c6-4-remodelingtool-1-final.pdf` | [ ] |
| `it3180-mat-027` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.52 MiB | `IT3180_0605_C6.5-REModelingTool-2_final.pdf` | `materials/it3180/069a48f98775-it3180-0605-c6-5-remodelingtool-2-final.pdf` | [ ] |
| `it3180-mat-028` | `PENDING_OWNER_REVIEW` | `CLEAN` | 813.4 KiB | `IT3180_0606_C6.6-REModelingTool-3_final.pdf` | `materials/it3180/beeb5369b378-it3180-0606-c6-6-remodelingtool-3-final.pdf` | [ ] |
| `it3180-mat-029` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.06 MiB | `IT3180_0607_C6.7-Ex-REModeling-1_final.pdf` | `materials/it3180/0ec50a82ab05-it3180-0607-c6-7-ex-remodeling-1-final.pdf` | [ ] |
| `it3180-mat-030` | `PENDING_OWNER_REVIEW` | `CLEAN` | 811.0 KiB | `IT3180_0608_C6.8-Ex-REModeling-2_final.pdf` | `materials/it3180/e523839fde97-it3180-0608-c6-8-ex-remodeling-2-final.pdf` | [ ] |
| `it3180-mat-031` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.12 MiB | `IT3180_0609_C6.9-Ex-REModeling-3_final.pdf` | `materials/it3180/e7c1bed7e3e7-it3180-0609-c6-9-ex-remodeling-3-final.pdf` | [ ] |
| `it3180-mat-032` | `PENDING_OWNER_REVIEW` | `CLEAN` | 728.4 KiB | `IT3180_0701_C7.1-DesignOverview_final.pdf` | `materials/it3180/e94b27beff7f-it3180-0701-c7-1-designoverview-final.pdf` | [ ] |
| `it3180-mat-033` | `PENDING_OWNER_REVIEW` | `CLEAN` | 897.0 KiB | `IT3180_0702_C7.2-DesignConcepts_final.pdf` | `materials/it3180/2730d5426a3c-it3180-0702-c7-2-designconcepts-final.pdf` | [ ] |
| `it3180-mat-034` | `PENDING_OWNER_REVIEW` | `CLEAN` | 871.0 KiB | `IT3180_0703_C7.3-ArchitecturalAndDetailedDesign_final.pdf` | `materials/it3180/04f515e4f315-it3180-0703-c7-3-architecturalanddetaileddesign-final.pdf` | [ ] |
| `it3180-mat-035` | `PENDING_OWNER_REVIEW` | `CLEAN` | 970.2 KiB | `IT3180_0704_C7.4-Ex_final.pdf` | `materials/it3180/e842dbccf4c7-it3180-0704-c7-4-ex-final.pdf` | [ ] |
| `it3180-mat-036` | `PENDING_OWNER_REVIEW` | `CLEAN` | 784.1 KiB | `IT3180_0705_C7.5-UserInterfaceDesignProcess_final.pdf` | `materials/it3180/7e9b4f6efe31-it3180-0705-c7-5-userinterfacedesignprocess-final.pdf` | [ ] |
| `it3180-mat-037` | `PENDING_OWNER_REVIEW` | `CLEAN` | 710.5 KiB | `IT3180_0706_C7.6-Ex-UsageAndContextRequirements_final.pdf` | `materials/it3180/cc70d07160e6-it3180-0706-c7-6-ex-usageandcontextrequirements-final.pdf` | [ ] |
| `it3180-mat-038` | `PENDING_OWNER_REVIEW` | `CLEAN` | 979.5 KiB | `IT3180_0707_C7.7-ContentAndRendering_final.pdf` | `materials/it3180/e91928f9a440-it3180-0707-c7-7-contentandrendering-final.pdf` | [ ] |
| `it3180-mat-039` | `PENDING_OWNER_REVIEW` | `CLEAN` | 813.4 KiB | `IT3180_0708_C7.8-NavigationAndSupport_final.pdf` | `materials/it3180/0dbe65e335ae-it3180-0708-c7-8-navigationandsupport-final.pdf` | [ ] |
| `it3180-mat-040` | `PENDING_OWNER_REVIEW` | `CLEAN` | 778.9 KiB | `IT3180_0801_C8.1-Concepts_final.pdf` | `materials/it3180/e6f71d76acf9-it3180-0801-c8-1-concepts-final.pdf` | [ ] |
| `it3180-mat-041` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.19 MiB | `IT3180_0802_C8.2-ProgrammingStyle_final.pdf` | `materials/it3180/4206b15f6d7d-it3180-0802-c8-2-programmingstyle-final.pdf` | [ ] |
| `it3180-mat-042` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.14 MiB | `IT3180_0803_C8.3-Refactoring_final.pdf` | `materials/it3180/179d98136dd1-it3180-0803-c8-3-refactoring-final.pdf` | [ ] |
| `it3180-mat-043` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.16 MiB | `IT3180_0804_C8.4-Ex_final.pdf` | `materials/it3180/481abd6ac30d-it3180-0804-c8-4-ex-final.pdf` | [ ] |
| `it3180-mat-044` | `PENDING_OWNER_REVIEW` | `CLEAN` | 768.6 KiB | `IT3180_0901_C9.1-Def_final.pdf` | `materials/it3180/f5f3ad5b2831-it3180-0901-c9-1-def-final.pdf` | [ ] |
| `it3180-mat-045` | `PENDING_OWNER_REVIEW` | `CLEAN` | 844.7 KiB | `IT3180_0902_C9.2-Whitebox1_final.pdf` | `materials/it3180/cd41ac1b6326-it3180-0902-c9-2-whitebox1-final.pdf` | [ ] |
| `it3180-mat-046` | `PENDING_OWNER_REVIEW` | `CLEAN` | 826.7 KiB | `IT3180_0903_C9.3-Whitebox2_final.pdf` | `materials/it3180/8014423bd512-it3180-0903-c9-3-whitebox2-final.pdf` | [ ] |
| `it3180-mat-047` | `PENDING_OWNER_REVIEW` | `CLEAN` | 872.2 KiB | `IT3180_0904_C9.4-Ex1_final.pdf` | `materials/it3180/48ebe19de50f-it3180-0904-c9-4-ex1-final.pdf` | [ ] |
| `it3180-mat-048` | `PENDING_OWNER_REVIEW` | `CLEAN` | 794.5 KiB | `IT3180_0905_C9.5-Blackbox_final.pdf` | `materials/it3180/892ff1ded528-it3180-0905-c9-5-blackbox-final.pdf` | [ ] |
| `it3180-mat-049` | `PENDING_OWNER_REVIEW` | `CLEAN` | 792.6 KiB | `IT3180_0906_C9.6-Ex2_final.pdf` | `materials/it3180/6742dc240530-it3180-0906-c9-6-ex2-final.pdf` | [ ] |
| `it3180-mat-050` | `PENDING_OWNER_REVIEW` | `CLEAN` | 801.4 KiB | `IT3180_0907_C9.7_Process_final.pdf` | `materials/it3180/dbd370907621-it3180-0907-c9-7-process-final.pdf` | [ ] |
| `it3180-mat-051` | `PENDING_OWNER_REVIEW` | `CLEAN` | 772.0 KiB | `IT3180_0908_C9.8-Maintaince_final.pdf` | `materials/it3180/4a14f3f98d97-it3180-0908-c9-8-maintaince-final.pdf` | [ ] |
| `it3180-mat-052` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.36 MiB | `IT3180_Pr05_Prj-C6-P1_final.pdf` | `materials/it3180/3ecbb6382bce-it3180-pr05-prj-c6-p1-final.pdf` | [ ] |
| `it3180-mat-053` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.22 MiB | `IT3180_Pr06_Prj-C6-P2_final.pdf` | `materials/it3180/02d0597846c6-it3180-pr06-prj-c6-p2-final.pdf` | [ ] |
| `it3180-mat-054` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.09 MiB | `IT3180_Pr07_Prj-C7-P1_final.pdf` | `materials/it3180/6f4565839577-it3180-pr07-prj-c7-p1-final.pdf` | [ ] |
| `it3180-mat-055` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.91 MiB | `IT3180_Pr08_Prj-C7_final.pdf` | `materials/it3180/4cc88c90ac9c-it3180-pr08-prj-c7-final.pdf` | [ ] |
| `it3180-mat-056` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.64 MiB | `IT3180_Pr09_Prj-C8-DetailedClassDesign_final.pdf` | `materials/it3180/947c82dd6ad9-it3180-pr09-prj-c8-detailedclassdesign-final.pdf` | [ ] |
| `it3180-mat-057` | `PENDING_OWNER_REVIEW` | `CLEAN` | 770.9 KiB | `IT3180_Pr10_Prj-C8-CodingConvention_final.pdf` | `materials/it3180/27a66e55dfc1-it3180-pr10-prj-c8-codingconvention-final.pdf` | [ ] |
| `it3180-mat-058` | `PENDING_OWNER_REVIEW` | `CLEAN` | 7.24 MiB | `IT3180_Pr11_Prj-C9-P1_final.pdf` | `materials/it3180/b56d4d463677-it3180-pr11-prj-c9-p1-final.pdf` | [ ] |
| `it3180-mat-059` | `PENDING_OWNER_REVIEW` | `CLEAN` | 3.61 MiB | `IT3180_Pr12_Prj-C9-P2_final.pdf` | `materials/it3180/b2f7837750de-it3180-pr12-prj-c9-p2-final.pdf` | [ ] |
| `it3180-mat-060` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 609.4 KiB | `Công-nghệ-phần-mềm-giữa-kì-20242.pdf` | `materials/it3180/a71e4d298d65-cong-nghe-phan-mem-giua-ki-20242.pdf` | [ ] |
| `it3180-mat-061` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 18.25 MiB | `Công-nghệ-phần-mềm-quiz-LMS-kì-20242-VN.pdf` | `materials/it3180/f0ec6b21f385-cong-nghe-phan-mem-quiz-lms-ki-20242-vn.pdf` | [ ] |
| `it3180-mat-062` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 5.19 MiB | `Quiz.pdf` | `materials/it3180/b9ef07433e34-quiz.pdf` | [ ] |
| `it3180-mat-063` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 1.97 MiB | `quizz lms ck.pdf` | `materials/it3180/b2f8bb215431-quizz-lms-ck.pdf` | [ ] |
| `it3180-mat-064` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 18.61 MiB | `Đáp án quiz hàng tuần.pdf` | `materials/it3180/61b8410e69e2-dap-an-quiz-hang-tuan.pdf` | [ ] |
| `it3180-mat-065` | `PENDING_OWNER_REVIEW` | `CLEAN` | 438.7 KiB | `Công nghệ phần mềm - cuối kì 20191.pdf` | `materials/it3180/8f4fae412d51-cong-nghe-phan-mem-cuoi-ki-20191.pdf` | [ ] |
| `it3180-mat-066` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 1.32 MiB | `Công nghệ phần mềm - cuối kì 20211.pdf` | `materials/it3180/c1603b2d2eb0-cong-nghe-phan-mem-cuoi-ki-20211.pdf` | [ ] |
| `it3180-mat-067` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 1.29 MiB | `Công nghệ phần mềm - cuối kì 20221.pdf` | `materials/it3180/c33bcd8975f2-cong-nghe-phan-mem-cuoi-ki-20221.pdf` | [ ] |
| `it3180-mat-068` | `PENDING_OWNER_REVIEW` | `CLEAN` | 4.03 MiB | `Công nghệ phần mềm - giữa kì 20231.pdf` | `materials/it3180/84b8d264b4e1-cong-nghe-phan-mem-giua-ki-20231.pdf` | [ ] |
| `it3180-mat-069` | `DUPLICATE_ALIAS` | `NEEDS_MANUAL_REVIEW` | 609.4 KiB | `Công nghệ phần mềm - giữa kì 20242.pdf` | *(alias of `it3180-mat-060`)* | [ ] |
| `it3180-mat-070` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 779.6 KiB | `Công nghệ phần mềm - phần tự luận cuối kì 20231.pdf` | `materials/it3180/2dad43bdd63b-cong-nghe-phan-mem-phan-tu-luan-cuoi-ki-20231.pdf` | [ ] |
| `it3180-mat-071` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 5.84 MiB | `Công nghệ phần mềm - quiz 100 câu.pdf` | `materials/it3180/d9add7cf1f63-cong-nghe-phan-mem-quiz-100-cau.pdf` | [ ] |
| `it3180-mat-072` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 3.13 MiB | `Công nghệ phần mềm - quiz cô Mai Anh.pdf` | `materials/it3180/2e986753a496-cong-nghe-phan-mem-quiz-co-mai-anh.pdf` | [ ] |
| `it3180-mat-073` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 10.06 MiB | `Công nghệ phần mềm - quiz LMS.pdf` | `materials/it3180/424dd69222d7-cong-nghe-phan-mem-quiz-lms.pdf` | [ ] |
| `it3180-mat-074` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 2.23 MiB | `Công nghệ phần mềm - thi thử kì 20221.pdf` | `materials/it3180/997cf4a64ffb-cong-nghe-phan-mem-thi-thu-ki-20221.pdf` | [ ] |
| `it3180-mat-075` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 4.04 MiB | `Công nghệ phần mềm - ôn tập cuối kì 20252.pdf` | `materials/it3180/661d21d99cbe-cong-nghe-phan-mem-on-tap-cuoi-ki-20252.pdf` | [ ] |
| `it3180-mat-076` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.85 MiB | `Công nghệ phần mềm - ôn tập trắc nghiệm.pdf` | `materials/it3180/0ae730a94e3f-cong-nghe-phan-mem-on-tap-trac-nghiem.pdf` | [ ] |
| `it3180-mat-077` | `PENDING_OWNER_REVIEW` | `CLEAN` | 43.4 KiB | `Công nghệ phần mềm - ôn tập tự luận.pdf` | `materials/it3180/51263fc01184-cong-nghe-phan-mem-on-tap-tu-luan.pdf` | [ ] |
| `it3180-mat-078` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 288.1 KiB | `Công nghệ phần mềm - đáp án phần tự luận cuối kì 20242.pdf` | `materials/it3180/5b3d1e4da185-cong-nghe-phan-mem-dap-an-phan-tu-luan-cuoi-ki-20242.pdf` | [ ] |
| `it3180-mat-079` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 112.8 KiB | `Công nghệ phần mềm - đáp án phần tự luận cuối kì 20251.pdf` | `materials/it3180/b090e9ea890f-cong-nghe-phan-mem-dap-an-phan-tu-luan-cuoi-ki-20251.pdf` | [ ] |
| `it3180-mat-080` | `PENDING_OWNER_REVIEW` | `CLEAN` | 498.7 KiB | `Công nghệ phần mềm - đề mẫu kì 20252.pdf` | `materials/it3180/b1fbd31eebd4-cong-nghe-phan-mem-de-mau-ki-20252.pdf` | [ ] |
| `it3180-mat-081` | `PENDING_OWNER_REVIEW` | `CLEAN` | 258.8 KiB | `FUll de thi.pdf` | `materials/it3180/4dcb9f5cb2fd-full-de-thi.pdf` | [ ] |
| `it3180-mat-082` | `PENDING_OWNER_REVIEW` | `CLEAN` | 138.1 KiB | `IT3180-NM-CNPM-De-1-20191.doc.pdf` | `materials/it3180/3e4f748b148e-it3180-nm-cnpm-de-1-20191.pdf` | [ ] |
| `it3180-mat-083` | `PENDING_OWNER_REVIEW` | `CLEAN` | 114.6 KiB | `IT3180-NM-CNPM-De-2-20201.pdf` | `materials/it3180/6b57c5fdd262-it3180-nm-cnpm-de-2-20201.pdf` | [ ] |

### IT3120 — Phân tích và Thiết kế hệ thống

| ID | Status | PII | Size | Original File | Planned R2 Object Key | Decision |
| --- | --- | --- | ---: | --- | --- | :---: |
| `it3120-mat-001` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 725.6 KiB | `l00-Course Overview.pdf` | `materials/it3120/44cf2248d14a-l00-course-overview.pdf` | [ ] |
| `it3120-mat-002` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.59 MiB | `l01-Introduction.pdf` | `materials/it3120/37e541fb21fa-l01-introduction.pdf` | [ ] |
| `it3120-mat-003` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.10 MiB | `l02-Planning.pdf` | `materials/it3120/88986283a574-l02-planning.pdf` | [ ] |
| `it3120-mat-004` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.14 MiB | `l03-Requirement.pdf` | `materials/it3120/7d86520ff607-l03-requirement.pdf` | [ ] |
| `it3120-mat-005` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.68 MiB | `l04-FunctionalAnalysis.pdf` | `materials/it3120/9c10a107a290-l04-functionalanalysis.pdf` | [ ] |
| `it3120-mat-006` | `PENDING_OWNER_REVIEW` | `CLEAN` | 2.11 MiB | `l05-AD Overview.pdf` | `materials/it3120/f7198e1a0387-l05-ad-overview.pdf` | [ ] |
| `it3120-mat-007` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.84 MiB | `l06-UC Analysis.pdf` | `materials/it3120/517d312fa501-l06-uc-analysis.pdf` | [ ] |
| `it3120-mat-008` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.05 MiB | `l06.1_behavioral_analysis.pdf` | `materials/it3120/06af234aeb7b-l06-1-behavioral-analysis.pdf` | [ ] |
| `it3120-mat-009` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.72 MiB | `l07-Architecture.pdf` | `materials/it3120/79b18c590849-l07-architecture.pdf` | [ ] |
| `it3120-mat-010` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.46 MiB | `l08-Design.pdf` | `materials/it3120/9fdbb194246f-l08-design.pdf` | [ ] |
| `it3120-mat-011` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.19 MiB | `l09_interface_design.pdf` | `materials/it3120/0068e630fe43-l09-interface-design.pdf` | [ ] |
| `it3120-mat-012` | `PENDING_OWNER_REVIEW` | `CLEAN` | 1.79 MiB | `l10_design_the_classes_and_database.pdf` | `materials/it3120/c9b4c7794db6-l10-design-the-classes-and-database.pdf` | [ ] |
| `it3120-mat-013` | `PENDING_OWNER_REVIEW` | `CLEAN` | 15.1 KiB | `NoiDungBaoCaoBTL.docx` | `materials/it3120/e655f2ca40c1-noidungbaocaobtl.docx` | [ ] |
| `it3120-mat-014` | `PENDING_OWNER_REVIEW` | `CLEAN` | 300.6 KiB | `object-oriented-modeling.pdf` | `materials/it3120/f954f73a4b17-object-oriented-modeling.pdf` | [ ] |
| `it3120-mat-015` | `PENDING_OWNER_REVIEW` | `CLEAN` | 269.6 KiB | `oosad-pp2-1 (1).pdf` | `materials/it3120/a389eef1c104-oosad-pp2-1-1.pdf` | [ ] |
| `it3120-mat-016` | `PENDING_OWNER_REVIEW` | `CLEAN` | 248.5 KiB | `oosad-pp2-1.pdf` | `materials/it3120/89c7cdf3568f-oosad-pp2-1.pdf` | [ ] |
| `it3120-mat-017` | `PENDING_OWNER_REVIEW` | `CLEAN` | 223.3 KiB | `oosad-pp2-2.pdf` | `materials/it3120/a181198dfd76-oosad-pp2-2.pdf` | [ ] |
| `it3120-mat-018` | `PENDING_OWNER_REVIEW` | `CLEAN` | 686.7 KiB | `Phân tích thiết kế hệ thống - cuối kì 20181.pdf` | `materials/it3120/1dfc10ccc2a3-phan-tich-thiet-ke-he-thong-cuoi-ki-20181.pdf` | [ ] |
| `it3120-mat-019` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 4.01 MiB | `Phân tích thiết kế hệ thống - cuối kì 20202.pdf` | `materials/it3120/66caabcbcd84-phan-tich-thiet-ke-he-thong-cuoi-ki-20202.pdf` | [ ] |
| `it3120-mat-020` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 5.06 MiB | `Phân tích thiết kế hệ thống - cuối kì 20211.pdf` | `materials/it3120/670f4d9544e4-phan-tich-thiet-ke-he-thong-cuoi-ki-20211.pdf` | [ ] |
| `it3120-mat-021` | `PENDING_OWNER_REVIEW` | `CLEAN` | 293.9 KiB | `Phân tích thiết kế hệ thống - cuối kì 20212.pdf` | `materials/it3120/dd2805cad662-phan-tich-thiet-ke-he-thong-cuoi-ki-20212.pdf` | [ ] |
| `it3120-mat-022` | `PENDING_OWNER_REVIEW` | `CLEAN` | 615.4 KiB | `Phân tích thiết kế hệ thống - cuối kì 20221.pdf` | `materials/it3120/90ae07ef285b-phan-tich-thiet-ke-he-thong-cuoi-ki-20221.pdf` | [ ] |
| `it3120-mat-023` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 1.61 MiB | `Phân tích thiết kế hệ thống - cuối kì 20222.pdf` | `materials/it3120/c470392ea962-phan-tich-thiet-ke-he-thong-cuoi-ki-20222.pdf` | [ ] |
| `it3120-mat-024` | `PENDING_OWNER_REVIEW` | `CLEAN` | 243.7 KiB | `Phân tích thiết kế hệ thống - cuối kì 20232.pdf` | `materials/it3120/2dca5fafa2d0-phan-tich-thiet-ke-he-thong-cuoi-ki-20232.pdf` | [ ] |
| `it3120-mat-025` | `PENDING_OWNER_REVIEW` | `CLEAN` | 233.5 KiB | `Phân tích thiết kế hệ thống - cuối kì 20241.pdf` | `materials/it3120/dc115c0bcc3c-phan-tich-thiet-ke-he-thong-cuoi-ki-20241.pdf` | [ ] |
| `it3120-mat-026` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 1.73 MiB | `Phân tích thiết kế hệ thống - cuối kì 20242.pdf` | `materials/it3120/f7e4ec5cbc50-phan-tich-thiet-ke-he-thong-cuoi-ki-20242.pdf` | [ ] |
| `it3120-mat-027` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 445.4 KiB | `Phân tích thiết kế hệ thống - cuối kì 20251.pdf` | `materials/it3120/46d5f9415049-phan-tich-thiet-ke-he-thong-cuoi-ki-20251.pdf` | [ ] |
| `it3120-mat-028` | `PENDING_OWNER_REVIEW` | `CLEAN` | 627.3 KiB | `Phân tích thiết kế hệ thống - cuối kì 20252.pdf` | `materials/it3120/8725b3712c61-phan-tich-thiet-ke-he-thong-cuoi-ki-20252.pdf` | [ ] |
| `it3120-mat-029` | `PENDING_OWNER_REVIEW` | `CLEAN` | 718.9 KiB | `Phân tích thiết kế hệ thống - giữa kì 20242.pdf` | `materials/it3120/48ed115d687c-phan-tich-thiet-ke-he-thong-giua-ki-20242.pdf` | [ ] |
| `it3120-mat-030` | `PENDING_OWNER_REVIEW` | `CLEAN` | 199.3 KiB | `Phân tích thiết kế hệ thống - thi thử kì 20202.pdf` | `materials/it3120/09cc181fca27-phan-tich-thiet-ke-he-thong-thi-thu-ki-20202.pdf` | [ ] |
| `it3120-mat-031` | `PENDING_OWNER_REVIEW` | `CLEAN` | 349.7 KiB | `Phân tích thiết kế hệ thống - thi thử kì 20212.pdf` | `materials/it3120/93392374ad26-phan-tich-thiet-ke-he-thong-thi-thu-ki-20212.pdf` | [ ] |
| `it3120-mat-032` | `PENDING_OWNER_REVIEW` | `CLEAN` | 247.0 KiB | `Phân tích thiết kế hệ thống - thi thử kì 20221.pdf` | `materials/it3120/4c9126c6ee91-phan-tich-thiet-ke-he-thong-thi-thu-ki-20221.pdf` | [ ] |
| `it3120-mat-033` | `PENDING_OWNER_REVIEW` | `CLEAN` | 106.5 KiB | `Phân tích thiết kế hệ thống - thi thử kì 20232.pdf` | `materials/it3120/0aeba1e22401-phan-tich-thiet-ke-he-thong-thi-thu-ki-20232.pdf` | [ ] |
| `it3120-mat-034` | `PENDING_OWNER_REVIEW` | `CLEAN` | 186.6 KiB | `Phân tích thiết kế hệ thống - thi thử kì 20241.pdf` | `materials/it3120/7cd3a9259f1e-phan-tich-thiet-ke-he-thong-thi-thu-ki-20241.pdf` | [ ] |
| `it3120-mat-035` | `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 2.76 MiB | `Phân tích thiết kế hệ thống - thi thử kì 20242.pdf` | `materials/it3120/e5e54bb9837b-phan-tich-thiet-ke-he-thong-thi-thu-ki-20242.pdf` | [ ] |
| `it3120-mat-036` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 1.15 MiB | `Phân tích thiết kế hệ thống - tổng ôn 1.pdf` | `materials/it3120/4abdd682238f-phan-tich-thiet-ke-he-thong-tong-on-1.pdf` | [ ] |
| `it3120-mat-037` | `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 578.0 KiB | `Phân tích thiết kế hệ thống - tổng ôn 2.pdf` | `materials/it3120/5f84a31a038b-phan-tich-thiet-ke-he-thong-tong-on-2.pdf` | [ ] |
| `it3120-mat-038` | `PENDING_OWNER_REVIEW` | `CLEAN` | 74.1 KiB | `Thi-it3120-2k0hk2-2-1.pdf` | `materials/it3120/808a6f1c5f49-thi-it3120-2k0hk2-2-1.pdf` | [ ] |
