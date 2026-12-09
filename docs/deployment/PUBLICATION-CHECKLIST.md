# Publication, Privacy & Deployment Sign-Off Checklist — Exam Studio v1.1.0

Bảng kiểm tra phê duyệt dành cho **Chủ dự án (Project Owner)** trước khi phát hành công khai kho mã nguồn lên GitHub, deploy live lên Cloudflare Workers Static Assets, hoặc phân phối bất kỳ tệp PDF gốc nào theo **Option B+** (Static Assets) hoặc **Option A** (Cloudflare R2).

- **Tài liệu đối chiếu:** [OWNER-AUTHORIZATION-REQUIRED.md](OWNER-AUTHORIZATION-REQUIRED.md), [PUBLICATION-PRIVACY-AUDIT-V11.md](../content/PUBLICATION-PRIVACY-AUDIT-V11.md), [PUBLICATION-REVIEW.md](../content/PUBLICATION-REVIEW.md) & `docs/content/PUBLICATION-MANIFEST.json` *(giữ nguyên baseline default-deny `0 APPROVED_PUBLIC`)*.
- **Chính sách mặc định:** **Default-Deny** — 100% tệp gốc (`141` tệp / `245.39 MiB`) nằm ngoài Git (`.gitignore`), ngoài `dist/`, và bị `src/core/engine/packLoader.ts`, `scripts/stage-static-materials.mjs` và `scripts/upload-r2-materials.mjs` từ chối trừ khi thỏa **đồng thời** `publicationStatus ∈ {APPROVED_PUBLIC, APPROVED_OPEN_LICENSE}` **và** `piiStatus ∈ {CLEAN, REDACTED_VERIFIED}`.
- **Bảo mật PII:** Tài liệu này **KHÔNG** chứa raw MSSV, email, số điện thoại, họ tên sinh viên hay token LMS.

---

## 1. Tổng quan trạng thái 141 tệp tài liệu gốc

| Học phần | Tổng tệp | Unique | Duplicate alias | `APPROVED_*` | `PENDING_OWNER_REVIEW` (`CLEAN` / `NEEDS_MANUAL_REVIEW`) | `HOLD_PRIVACY` (`REDACTION_REQUIRED`) | `< 25 MiB`? |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `it3190` (`ML&DM IT3190/`) | 20 | 20 | 0 | 0 | **18** (`14` / `4`) | **2** | Có |
| `it3180` (`CNPM IT3180/`) | 83 | 82 | 1 *(`mat-069` → `mat-060`)* | 0 | **79** (`67` / `12`) | **3** | Có |
| `it3120` (`PTTKHT IT3120/`) | 38 | 38 | 0 | 0 | **35** (`29` / `6`) | **3** | Có |
| **Tổng cộng** | **141** | **140** | **1** | **0** | **132** (`110` / `22`) | **8** | **100% `< 25 MiB`** *(max 18.61 MiB)* |

- *Lưu ý `piiStatus`:* Tổng số dòng có `piiStatus: NEEDS_MANUAL_REVIEW` trong manifest là **23** (`22` unique `PENDING_OWNER_REVIEW` + `1` alias `it3180-mat-069` trùng byte với `it3180-mat-060`).
- *Lưu ý bản quyền mở:* **`0/141`** tệp có giấy phép mở toàn tài liệu. `it3190-mat-008` (`L3-linear-regression.pdf`) trang 22 chỉ có credit `CC BY 4.0` cho **1 hình Wikimedia duy nhất**.
- *Lưu ý DOCX:* **`1/141`** tệp là `.docx` (`it3120-mat-013`, `15,414 B`, `PENDING_OWNER_REVIEW` / `CLEAN`, `0` câu hỏi tham chiếu) — chỉ chuyển PDF **sau khi** được phê duyệt.

---

## 2. Xử lý 8 tệp `HOLD_PRIVACY` (`REDACTION_REQUIRED`)

> **Yêu cầu redaction thực sự:** Khi chọn redact, phải che/xóa vĩnh viễn trên **bản sao ngoài 3 thư mục gốc** bao gồm: **text layer + pixel ảnh + PDF metadata (Author/Creator/Title/XMP) + embedded objects/annotations/links**, kiểm tra lại bằng OCR (`vi-VT` + `en-US`), tính lại SHA-256 mới và chuyển `piiStatus` → `REDACTED_VERIFIED` — **hoặc** giữ hẳn `LOCAL_ONLY`.

| Duyệt | Material ID | Môn | Phân loại | Dung lượng | Cờ PII & trang phát hiện *(đã ẩn giá trị thật)* | Quyết định |
| :---: | --- | --- | --- | ---: | --- | --- |
| [ ] | `it3120-mat-019` | `it3120` | `ORIGINAL_FINAL_EXAM` | `4.01 MiB` | `scanned_image_student_name_and_mssv` (p.3) + p.3–14 ảnh bài làm viết tay SV | **KHÔNG CÔNG BỐ — Giữ `LOCAL_ONLY`** *(đề p.1–2 đã có bản sạch `it3120-mat-038`)* |
| [ ] | `it3190-mat-019` | `it3190` | `ORIGINAL_FINAL_EXAM` | `0.71 MiB` | `student_email_hust_sis` (p.1), `student_id_mssv_8digit` (p.1), `studocu_downloader_footer` & `watermark_id` (13 hits, p.1–8) | [ ] Redact toàn diện · [ ] `LOCAL_ONLY` |
| [ ] | `it3190-mat-020` | `it3190` | `MIDTERM_EXAM` | `1.88 MiB` | `form_user_greeting_name` (p.1) | [ ] Redact p.1 + metadata · [ ] `LOCAL_ONLY` |
| [ ] | `it3180-mat-066` | `it3180` | `ORIGINAL_FINAL_EXAM` | `1.32 MiB` | `scanned_image_student_name_and_mssv` (p.1 scan) + trang ảnh chưa OCR | [ ] Redact pixel & rà toàn bộ trang · [ ] `LOCAL_ONLY` |
| [ ] | `it3180-mat-072` | `it3180` | `LMS_QUIZ` | `3.13 MiB` | `student_email_hust_sis` (p.1), `lecturer_email_hust` (p.31), `metadata_email` + tên giảng viên trong tên tệp | [ ] Redact p.1/p.31 + metadata + đổi slug ASCII · [ ] `LOCAL_ONLY` |
| [ ] | `it3180-mat-078` | `it3180` | `ANSWER_KEY` | `0.28 MiB` | `personal_email` (p.1–3), `studocu_downloader_footer` & `watermark_id` (3 hits, p.1–3) | [ ] Redact p.1–3 + metadata · [ ] `LOCAL_ONLY` |
| [ ] | `it3120-mat-001` | `it3120` | `SYLLABUS_OR_ADMIN` | `0.71 MiB` | `vn_mobile_phone` (p.3), `lecturer_email_hust` (p.3) | [ ] Redact p.3 + metadata · [ ] Link-only · [ ] `LOCAL_ONLY` |
| [ ] | `it3120-mat-035` | `it3120` | `SAMPLE_EXAM` | `2.76 MiB` | `student_email_hust_sis` & `student_id_mssv_8digit` (20 hits: p.1–6, 8, 10) + trang ảnh SEB (26p) | [ ] Redact header/watermark cả 26p · [ ] `LOCAL_ONLY` |

---

## 3. Rà soát thủ công 22 tệp unique `PENDING_OWNER_REVIEW` (`NEEDS_MANUAL_REVIEW`)

> **Cập nhật quan trọng so với v1.0:** Nhóm `22` tệp này (`89.63 MiB`, **không** chỉ gồm ảnh scan!) bao gồm **`14`** tệp có trang ảnh chưa OCR đầy đủ, **`11`** tệp chứa **`lms_url_with_attempt_or_token`** *(cộng alias `it3180-mat-069` = 12)*, **`2`** tệp chứa **`internal_mooc_courseware_url`**, và **`1`** tệp (`it3190-mat-016`) chứa **`studocu_downloader_footer` + `studocu_watermark_id`**. **8 tệp** trong số này không có cờ ảnh scan mà bị giữ thuần túy vì URL LMS/MOOC (`it3180-mat-060`, `063`, `067`, `071`; `it3120-mat-026`, `027`, `036`, `037`). `scripts/stage-static-materials.mjs`, `scripts/upload-r2-materials.mjs` và `resolveMaterialAccess()` đều **chặn** mọi tệp còn `piiStatus: NEEDS_MANUAL_REVIEW`.

| Duyệt | Material ID | Môn | Phân loại | MiB | Loại cờ cần kiểm tra / che mờ trước khi duyệt |
| :---: | --- | --- | --- | ---: | --- |
| [ ] | `it3190-mat-015` | `it3190` | `ORIGINAL_FINAL_EXAM` | 2.57 | `unocrd_image_pages_privacy_check` |
| [ ] | `it3190-mat-016` | `it3190` | `ORIGINAL_FINAL_EXAM` | 2.45 | `unocrd_image_pages_privacy_check`, `studocu_downloader_footer`, `studocu_watermark_id` |
| [ ] | `it3190-mat-017` | `it3190` | `ORIGINAL_FINAL_EXAM` | 2.22 | `unocrd_image_pages_privacy_check` |
| [ ] | `it3190-mat-018` | `it3190` | `ORIGINAL_FINAL_EXAM` | 2.90 | `unocrd_image_pages_privacy_check` |
| [ ] | `it3180-mat-060` | `it3180` | `MIDTERM_EXAM` | 0.60 | `lms_url_with_attempt_or_token` *(alias `it3180-mat-069` dùng chung SHA-256 `a71e4d298d65`)* |
| [ ] | `it3180-mat-061` | `it3180` | `LMS_QUIZ` | 18.25 | `unocrd_image_pages_privacy_check`, `lms_url_with_attempt_or_token` |
| [ ] | `it3180-mat-062` | `it3180` | `LMS_QUIZ` | 5.19 | `unocrd_image_pages_privacy_check` |
| [ ] | `it3180-mat-063` | `it3180` | `LMS_QUIZ` | 1.97 | `lms_url_with_attempt_or_token` |
| [ ] | `it3180-mat-064` | `it3180` | `QUIZ_ANSWER_KEY` | 18.61 | `unocrd_image_pages_privacy_check`, `lms_url_with_attempt_or_token` |
| [ ] | `it3180-mat-067` | `it3180` | `ORIGINAL_FINAL_EXAM` | 1.29 | `internal_mooc_courseware_url` |
| [ ] | `it3180-mat-070` | `it3180` | `ORIGINAL_FINAL_EXAM` | 0.76 | `unocrd_image_pages_privacy_check` |
| [ ] | `it3180-mat-071` | `it3180` | `QUIZ_ANSWER_KEY` | 5.84 | `lms_url_with_attempt_or_token` |
| [ ] | `it3180-mat-073` | `it3180` | `QUIZ_ANSWER_KEY` | 10.06 | `unocrd_image_pages_privacy_check`, `lms_url_with_attempt_or_token` |
| [ ] | `it3180-mat-074` | `it3180` | `SAMPLE_EXAM` | 2.23 | `unocrd_image_pages_privacy_check`, `lms_url_with_attempt_or_token` |
| [ ] | `it3180-mat-075` | `it3180` | `SAMPLE_EXAM` | 4.04 | `unocrd_image_pages_privacy_check` |
| [ ] | `it3180-mat-079` | `it3180` | `ANSWER_KEY` | 0.11 | `unocrd_image_pages_privacy_check` |
| [ ] | `it3120-mat-020` | `it3120` | `ORIGINAL_FINAL_EXAM` | 5.06 | `unocrd_image_pages_privacy_check` |
| [ ] | `it3120-mat-023` | `it3120` | `ORIGINAL_FINAL_EXAM` | 1.61 | `unocrd_image_pages_privacy_check`, `internal_mooc_courseware_url` |
| [ ] | `it3120-mat-026` | `it3120` | `ORIGINAL_FINAL_EXAM` | 1.73 | `lms_url_with_attempt_or_token` |
| [ ] | `it3120-mat-027` | `it3120` | `ORIGINAL_FINAL_EXAM` | 0.43 | `lms_url_with_attempt_or_token` |
| [ ] | `it3120-mat-036` | `it3120` | `LMS_QUIZ` | 1.15 | `lms_url_with_attempt_or_token` |
| [ ] | `it3120-mat-037` | `it3120` | `SAMPLE_EXAM` | 0.56 | `lms_url_with_attempt_or_token` |

- [ ] **Xác nhận duplicate alias (`1` tệp):** `it3180-mat-069` → `it3180-mat-060` (SHA-256 trùng khớp `a71e4d298d65...`), không upload/stage trùng lặp.

---

## 4. Phê duyệt quyền phân phối 110 tệp `CLEAN` (`PENDING_OWNER_REVIEW`, `140.37 MiB`)

- [ ] **`it3190` (`14` tệp):** `SLIDE` (13: `it3190-mat-002..014`), `SYLLABUS_OR_ADMIN` (1: `it3190-mat-001`) → `[ ] LOCAL_ONLY` · `[ ] APPROVED_PUBLIC` · `[ ] Chọn lọc`
- [ ] **`it3180` (`67` tệp):** `SLIDE` (38), `EXERCISE_OR_LAB` (21), `ORIGINAL_FINAL_EXAM` (4: `065`, `081..083`), `SAMPLE_EXAM` (3: `076..077`, `080`), `MIDTERM_EXAM` (1: `068`) → `[ ] LOCAL_ONLY` · `[ ] APPROVED_PUBLIC` · `[ ] Chọn lọc`
- [ ] **`it3120` (`29` tệp):** `SLIDE` (12: `002..012`, `014`), `ORIGINAL_FINAL_EXAM` (10), `SAMPLE_EXAM` (5: `030..034`), `MIDTERM_EXAM` (1: `029`), `SYLLABUS_OR_ADMIN` (1 `.docx`: `it3120-mat-013`) → `[ ] LOCAL_ONLY` · `[ ] APPROVED_PUBLIC` · `[ ] Chọn lọc`

*(Danh sách phạm vi `materialId` đầy đủ từng nhóm có tại [OWNER-AUTHORIZATION-REQUIRED.md](OWNER-AUTHORIZATION-REQUIRED.md).)*

---

## 5. Phê duyệt nội dung phái sinh (Derived Content) & Kiểm tra trực quan 26 ảnh crop

Ngay cả khi **0 PDF gốc** được host (Option B), việc deploy `public/packs/` và `public/figures/` vẫn cần chủ dự án xác nhận quyền phát hành đối với nội dung trích xuất/biên soạn trong v1.1:

- [ ] **Ngân hàng câu hỏi (`1,607` câu — `1,507 VERIFIED / 67 PROVISIONAL / 14 CONFLICTING / 19 UNVERIFIED`):** `it3190` (`141`), `it3180` (`1,003`), `it3120` (`463`). Lưu ý `151` câu có `sourceRef` chạm tệp `HOLD_PRIVACY` *(đã quét JSON: **0** email/MSSV/SĐT/URL thô)*, trong đó **`6` câu `it3180` chỉ tham chiếu `HOLD_PRIVACY`** (`it3180-q-m72v11-002`, `011`, `012`, `014`, `016`, `020`).
- [ ] **Đề thi (`42` đề — `29 COMPLETE / 11 PARTIAL / 2 EMPTY`):** gồm `3` đề `PARTIAL` gắn nguồn `HOLD_PRIVACY` (`it3190-exam-20242-final` 39/40, `it3180-exam-20211-final` 20/20 `PARTIAL`, `it3120-exam-20242-mock` 17/20).
- [ ] **Lý thuyết, Flashcards & Cheat Sheet:** `44` bài học (`118/118` self-check `VERIFIED`), `245` flashcards, `131` mục Cheat Sheet (`7` bảng), bảng biểu & trích dẫn lý thuyết.
- [ ] **Metadata `relativePath` trong `public/packs/*/materials.json`:** `141` bản ghi chứa đường dẫn tương đối (`CNPM IT3180/...`, không có `/Users/`); xác nhận có chấp nhận giữ hay muốn ẩn tên giảng viên ở mục `it3180-mat-072` trước khi public.
- [ ] **Hình ảnh đã crop (`500` PNG / `26.70 MiB` — `500/500` sạch Pillow metadata, `94/94` PNG từ nguồn `HOLD_PRIVACY` sạch khi quét Apple Vision OCR `accurate`):**
  - [ ] **Spot-check trực quan `3` ảnh crop trên trang bị gắn cờ của `it3180-mat-078` (p.1–2, đề phòng watermark StuDocu mờ/xoay nằm ngoài độ tin cậy OCR):** `it3180-fig-m78-p01-01.png`, `it3180-fig-m78-p02-01.png`, `it3180-fig-m78-p02-02.png`.
  - [ ] **Spot-check trực quan `23` ảnh crop trên trang bị gắn cờ của `it3120-mat-035` (p.2–6, 8, 10, đề phòng watermark/header SEB mờ ở mép crop):** `it3120-fig-m35-p02-01..04.png`, `p03-01..04.png`, `p04-01.png`, `p05-s01..s04.png`, `p06-01..04.png`, `p08-01..02.png`, `p10-s01..s04.png`.
  - [ ] Lưu ý thêm: `185` PNG khác bắt nguồn từ nhóm `NEEDS_MANUAL_REVIEW` (`it3120`: 119, `it3180`: 66, `it3190`: 0) — rà nhanh mẫu nếu phát hành công khai rộng rãi.

---

## 6. Hạ tầng Cloudflare, GitHub Visibility & Ký xác nhận

- [ ] **Cloudflare auth:** Đã chạy `npx --no-install wrangler login` hoặc nạp scoped `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID` vào shell/CI (hiện tại `NOT_AUTHENTICATED` / `NOT_SET`).
- [ ] **Phương án hosting:** `[ ] Option B (App only, 0 card)` · `[ ] Option B+ (Static Assets + approved PDFs <25 MiB, 0 card, 200 OK full fetch)` · `[ ] Option A (Workers + R2 custom domain, gắn thẻ, native 206 Range)` · `[ ] Hold`
- [ ] **Domain dự kiến:** App `__________________________` · R2 *(Option A)* `__________________________`
- [ ] **GitHub repository (tài khoản `gh` hiện đăng nhập: `StayCooI`, remote hiện trống):** `[ ] Giữ local` · `[ ] Private repo (Khuyến nghị)` · `[ ] Public repo` (tên đề xuất: `Exam-Studio`).
- [ ] **Pre-deploy verify PASS:** `node scripts/check-dist-hygiene.mjs` *(thêm `--allow-approved-materials` nếu Option B+)* và `npm run cf:deploy:dry-run`.

| Trường | Xác nhận của Chủ dự án |
| --- | --- |
| Người phê duyệt | `______________________________` |
| Ngày phê duyệt | `____-__-__` |
| Phạm vi phê duyệt / ghi chú | `____________________________________________________` |
