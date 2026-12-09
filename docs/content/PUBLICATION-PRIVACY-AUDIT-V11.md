# Publication & Privacy Audit Report — Exam Studio v1.1.0

- **Audit Timestamp (UTC):** `2026-12-09T11:25:00Z` (Wave F6; read-only inspection against Swarm B `697030d` / merged `release/v1.1.0-integration` `05edfb4`)
- **Baseline Manifest Audited:** `docs/content/PUBLICATION-MANIFEST.json` (`schemaVersion: 1.0.0`, generated `2026-12-08T20:42:28Z`, **SHA-256 `f3a4e8a9e539...`** — byte-identical between pre-merge `main` and Swarm B `697030d`) & `docs/content/PUBLICATION-REVIEW.md` (**SHA-256 `d55251dac45a...`** — byte-identical).
- **Zero Auto-Approval Confirmation:** `docs/content/PUBLICATION-MANIFEST.json` **KHÔNG bị chỉnh sửa**; số tệp phê duyệt công khai giữ nguyên **`0/141`**.
- **Redaction Guarantee:** Mọi kết quả quét PII được lọc và ẩn ngay trong script; tài liệu này **KHÔNG** chứa raw MSSV, email cá nhân/sinh viên/giảng viên, số điện thoại, tên sinh viên, URL token hay credential.

---

## 1. Manifest Integrity & Distribution (`141` files / `140` unique)

- **Sync với runtime packs (`public/packs/{it3190,it3180,it3120}/materials.json`):** **`141/141` khớp tuyệt đối (`0` drift)** về cả `publicationStatus` lẫn `piiStatus`.
- **Git tracking check:** `git ls-files "CNPM IT3180" "ML&DM IT3190" "PTTKHT IT3120"` = **`0`**.

| `publicationStatus` | `piiStatus` | `it3190` | `it3180` | `it3120` | Tổng tệp | Dung lượng (B) | MiB |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `APPROVED_PUBLIC` | — | 0 | 0 | 0 | **0** | 0 | 0.00 |
| `APPROVED_OPEN_LICENSE` | — | 0 | 0 | 0 | **0** | 0 | 0.00 |
| `PENDING_OWNER_REVIEW` | `CLEAN` | 14 | 67 | 29 | **110** | 147,192,331 | 140.37 |
| `PENDING_OWNER_REVIEW` | `NEEDS_MANUAL_REVIEW` | 4 | 12 | 6 | **22** | 93,985,877 | 89.63 |
| `HOLD_PRIVACY` | `REDACTION_REQUIRED` | 2 | 3 | 3 | **8** | 15,508,531 | 14.79 |
| `DUPLICATE_ALIAS` | `NEEDS_MANUAL_REVIEW` | 0 | 1 | 0 | **1** | 623,986 | 0.60 |
| **Tổng cộng** | | **20** | **83** | **38** | **141** | **257,310,725** | **245.39** |

- **Bản quyền mở (`distributionRights`):** `140 UNKNOWN_REQUIRES_OWNER_CONFIRMATION`, `1 DUPLICATE_OF_CANONICAL` (`it3180-mat-069` → `it3180-mat-060`). Ngoại lệ ghi chú duy nhất là `it3190-mat-008` p.22 (`CC BY 4.0` cho 1 hình Wikimedia, không phải giấy phép mở toàn tài liệu).
- **Định dạng DOCX:** `1` tệp (`it3120-mat-013`, `15,414 B`, `PENDING_OWNER_REVIEW` / `CLEAN`, `0` câu hỏi/đề thi tham chiếu).
- **Tổng hợp `piiFlagTypes` theo nhóm** *(một tệp có thể mang nhiều cờ)*:
  - **`8 HOLD_PRIVACY`:** `student_email_hust_sis` (3), `unocrd_image_pages_privacy_check` (3), `student_id_mssv_8digit` (2), `scanned_image_student_name_and_mssv` (2), `lecturer_email_hust` (2), `studocu_downloader_footer` (2), `studocu_watermark_id` (2), `form_user_greeting_name` (1), `metadata_email` (1), `personal_email` (1), `vn_mobile_phone` (1).
  - **`22` unique `NEEDS_MANUAL_REVIEW`:** `unocrd_image_pages_privacy_check` (14), `lms_url_with_attempt_or_token` (11), `internal_mooc_courseware_url` (2: `it3180-mat-067`, `it3120-mat-023`), `studocu_downloader_footer` (1: `it3190-mat-016`), `studocu_watermark_id` (1: `it3190-mat-016`). *(Đã sửa thiếu sót mô tả ở v1.0 checklist vốn chỉ nhắc tới ảnh scan; `8/22` tệp bị gắn cờ thuần túy do URL LMS/MOOC.)*
  - **`1 DUPLICATE_ALIAS` (`it3180-mat-069`):** `lms_url_with_attempt_or_token` (1).

---

## 2. Automated PII & Leak Scan Results (Swarm B v1.1 `697030d`)

### 2.1 `public/packs/` (`27` JSON shards, `10.33 MiB`) & `docs/content/PUBLICATION-*`

| Hạng mục quét | Mẫu kiểm tra | Kết quả | Ghi chú phân loại |
| --- | --- | ---: | --- |
| Địa chỉ email thô | `[A-Za-z0-9._%+-]+@<domain>` | **`0`** | Không có email thật hoặc tên miền cá nhân/HUST |
| MSSV 8 chữ số | `(?<!\d)20\d{6}(?!\d)` *(loại ngày `YYYYMMDD` & năm học `YYYY(YYYY+1)`)* | **`0`** | Không có mã sinh viên |
| Số điện thoại VN | `(?:\+84\|0)(?:3\|5\|7\|8\|9)` (10–11 chữ số) | **`0`** | Không có SĐT cá nhân |
| URL / LMS token / key | `http(s)://`, `sesskey`, `access_token`, `Bearer`, GitHub/AWS/Google token prefixes, `lOMoARcPSD` | **`0`** | Không có link LMS hoặc token nhạy cảm |
| Đường dẫn cục bộ | `/Users/`, `/opt/`, `/Volumes/`, `C:\`, `file://`, `content_completion_swarm` | **`0`** | Sạch hoàn toàn |
| Từ khóa mô tả metadata *(benign)* | `mssv`, `studocu`, `quilgo`, `downloaded by` | `25` | 100% là ghi chú ẩn danh hóa/nguồn gốc (vd. chuỗi mẫu `<name> (<email>)` ở `it3180-mat-078.contentNotes`); `0` giá trị cá nhân |
| Cụm từ bài học UML/CNPM *(benign)* | `họ và tên`, `danh sách sinh viên`, `số điện thoại`, `Chào đ...` | `12` | Thuộc ví dụ lý thuyết thiết kế phần mềm / Agile |
| `relativePath` trong `materials.json` | Tên thư mục `CNPM IT3180/...`, `ML&DM IT3190/...`, `PTTKHT IT3120/...` | `141` | Đường dẫn tương đối workspace (không có `/Users/`); `it3180-mat-072` có tên giảng viên trong tên tệp gốc (ghi chú cho chủ dự án) |
| Tham chiếu tên thư mục gốc trong `questions.json` | `verificationNotes` của `it3120-q-ck242k5-008` | `1` | Đã bàn giao cho Wave F3 (`math-remediation`, #18) làm sạch câu chữ |
| `PUBLICATION-MANIFEST.json` & `PUBLICATION-REVIEW.md` | Email, MSSV 8 chữ số non-date, SĐT | **`0 / 0 / 0`** | Sạch PII |

### 2.2 `public/figures/` (`500` PNG, `26.70 MiB`, `+40` ảnh `v11-*` mới)

1. **Pillow PNG metadata sweep (`500/500` PNG):** **`0`** key metadata phi hiển thị (`tEXt`, `iTXt`, `zTXt`, EXIF) — chỉ còn tham số rendering chuẩn (`dpi`, `gamma`, `srgb`, `icc_profile`, `transparency`).
2. **Truy vết & quét Apple Vision OCR (`VNRecognizeTextRequest`, `recognitionLevel = .accurate`, ngôn ngữ `["en-US", "vi-VT"]`) trên toàn bộ `94` PNG có nguồn từ `8` tệp `HOLD_PRIVACY`:**

| Material ID (`HOLD_PRIVACY`) | Trang bị gắn cờ trên PDF gốc | Số PNG trong `public/figures/` | PNG nằm trên đúng trang bị gắn cờ | Lỗi OCR | Hit PII/URL/Watermark |
| --- | --- | ---: | ---: | ---: | ---: |
| `it3190-mat-019` | p.1 (email/MSSV), p.1–8 (StuDocu) | `1` *(p.10: `ck242-p10-01`)* | `0` | 0 | **`0`** |
| `it3190-mat-020` | p.1 (greeting) | `1` *(p.11: `gk261-p11-01`)* | `0` | 0 | **`0`** |
| `it3180-mat-066` | p.1 (scan) + ảnh chưa OCR | `0` | `0` | 0 | `0` |
| `it3180-mat-072` | p.1 (SV email), p.31 (GV email), metadata | `58` *(48 `fig-m72-*` + 10 `v11-seb-m72-*` mới)* | `0` *(không crop từ p.1/p.31)* | 0 | **`0`** |
| `it3180-mat-078` | p.1–3 (email + StuDocu) | `3` *(p.1–2)* | **`3`** *(cần spot-check mắt)* | 0 | **`0`** |
| `it3120-mat-001` | p.3 (SĐT + GV email) | `0` | `0` | 0 | `0` |
| `it3120-mat-019` | p.3–14 (bài viết tay SV) | `0` | `0` | 0 | `0` |
| `it3120-mat-035` | p.1–6, 8, 10 (SEB email/MSSV) | `31` *(p.2–6, 8–11, 23–24)* | **`23`** *(cần spot-check mắt)* | 0 | **`0`** |
| **Tổng cộng** | | **`94`** | **`26`** | **`0`** | **`0`** |

- *Bổ sung phạm vi `NEEDS_MANUAL_REVIEW`:* `185` PNG bắt nguồn từ nhóm `22` tệp này (`it3120`: `119` [`m20`: 8, `m23`: 7, `m26`: 69, `m27`: 11, `m36`: 23, `m37`: 1]; `it3180`: `66` [`m60`: 1, `m61`: 5, `m62`: 7, `m63`: 4, `m64`: 40, `m67`: 9]; `it3190`: `0`).

### 2.3 Pre-Edit `dist/` Hygiene Snapshot (`main` & Worktree B)

Cả `main/dist` (`686` files / `37.01 MiB`) và `worktreeB/dist` (`724` files / `42.47 MiB`) ghi nhận: `0` `.pdf`/`.doc*`/Office/archive/`.env`/key/DB, `0` file `> 25 MiB`, `0` `/Users/` hoặc tên thư mục `Web ôn thi` (NFC/NFD), `0` chữ ký secret, `0` chuỗi thư mục gốc trong `.js`/`.html`. *(Được tự động hóa kiểm tra lại ở Phase 4 bằng `node scripts/check-dist-hygiene.mjs`.)*

---

## 3. Derived-Content Linkage to `HOLD_PRIVACY` & Guardrails Hardened

- **Câu hỏi chạm `HOLD_PRIVACY` trong `sourceRefs`:** **`151`** câu tổng cộng:
  - `it3190`: `70` câu (`0` câu hold-only; đều có nguồn đối chiếu khác)
  - `it3180`: `61` câu (**`6` câu hold-only**: `it3180-q-m72v11-002`, `011`, `012`, `014`, `016`, `020`)
  - `it3120`: `20` câu (`0` câu hold-only)
- **Đề thi tham chiếu `HOLD_PRIVACY`:** **`3`** đề (đều gắn `completeness: PARTIAL`): `it3190-exam-20242-final` (`39/40`), `it3180-exam-20211-final` (`20/20 PARTIAL`), `it3120-exam-20242-mock` (`17/20`).
- **Tài liệu khác nhắc tới `HOLD_PRIVACY`:** `it3120-mat-001` (1 chapter, 1 lesson), `it3180-mat-078` (1 flashcard, 1 lesson), `it3190-mat-019` (1 lesson), `it3190-mat-020` (1 context, 1 lesson); `it3120-mat-019` (`0` liên kết).
- **Khắc phục lỗ hổng kỹ thuật đã áp dụng tại Wave F5/F6:**
  1. `src/core/engine/packLoader.ts` (`resolveMaterialAccess`): bổ sung kiểm tra allowlist `piiStatus ∈ {'CLEAN', 'REDACTED_VERIFIED'}` song song `publicationStatus` cho mọi URL công khai (fail-closed về `HOLD_PRIVACY` / `REDACTION_REQUIRED`).
  2. `scripts/upload-r2-materials.mjs`: chuyển từ denylist `BLOCKED_PII_STATUSES` (từng bỏ sót `NEEDS_MANUAL_REVIEW`) sang allowlist `ALLOWED_PII_STATUSES = {'CLEAN', 'REDACTED_VERIFIED'}`.
  3. `scripts/stage-static-materials.mjs`: script staging mới cho Option B+ (dry-run mặc định, yêu cầu đồng thời `--execute --confirm-rights`, chỉ nhận PDF `<= 25 MiB` khớp allowlist kép & SHA-256, cấm ghi vào `public/`).
  4. `scripts/vite-local-materials.ts`: tắt middleware khi `VITE_ENABLE_LOCAL_MATERIALS=false` (cả `configureServer` lẫn `configurePreviewServer`) và khóa mặc định `/local-materials/by-path/` (`403`).
  5. `scripts/check-dist-hygiene.mjs`, `public/.assetsignore`, `public/_headers` (`/materials/*`), `worker/index.ts` & `wrangler.jsonc` (`not_found_handling: "none"`): chặn tuyệt đối asset không hợp lệ và đảm bảo non-HTML `404` cho `/materials/*`, `/packs/*`, `/figures/*`, `/assets/*`, `/local-materials/*`.
  6. Kiểm tra PII mở rộng trong `scripts/validate-content.mjs` (MSSV 8 chữ số, SĐT VN, `lOMoARcPSD`/token, `/Users/`): đã được `coordinator` (#18) gộp sang `math-remediation` để giữ 1 chủ sở hữu file duy nhất.
