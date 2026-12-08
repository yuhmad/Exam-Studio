# Publication, Privacy & Deployment Sign-Off Checklist — Exam Studio v1.0.0

Bảng kiểm tra phê duyệt dành cho **Chủ dự án (Project Owner)** trước khi phát hành công khai kho mã nguồn lên GitHub, deploy live lên Cloudflare Workers Static Assets, hoặc upload bất kỳ tệp tài liệu gốc nào lên Cloudflare R2.

- **Tài liệu nguồn đối chiếu:** [docs/content/PUBLICATION-REVIEW.md](../content/PUBLICATION-REVIEW.md) & `docs/content/PUBLICATION-MANIFEST.json` (`W0-SRC`, `2026-12-08`)
- **Chính sách mặc định:** **Default-Deny** — 100% tệp gốc (`141` tệp / `245.39 MiB`) đang nằm ngoài Git (`.gitignore`), ngoài `dist/`, và bị `scripts/upload-r2-materials.mjs` từ chối upload cho tới khi có phê duyệt tường minh.
- **Bảo mật PII:** Tài liệu này **KHÔNG** chứa raw MSSV, email, số điện thoại hay họ tên sinh viên.

---

## 1. Tổng quan trạng thái 141 tệp tài liệu gốc

| Học phần | Tổng tệp | Unique | Duplicate alias | `APPROVED_OPEN_LICENSE` | `PENDING_OWNER_REVIEW` (`CLEAN` / `NEEDS_MANUAL_REVIEW`) | `HOLD_PRIVACY` | Dung lượng unique `< 25 MiB`? |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `it3190` (`ML&DM IT3190/`) | 20 | 20 | 0 | 0 | **18** (`14` / `4`) | **2** | Có |
| `it3180` (`CNPM IT3180/`) | 83 | 82 | 1 *(`mat-069` → `mat-060`)* | 0 | **79** (`67` / `12`) | **3** | Có |
| `it3120` (`PTTKHT IT3120/`) | 38 | 38 | 0 | 0 | **35** (`29` / `6`) | **3** | Có |
| **Tổng cộng** | **141** | **140** | **1** | **0** | **132** (`110` / `22`) | **8** | **100% `< 25 MiB`** *(max 18.61 MiB)* |

*Lưu ý bản quyền:* `L3-linear-regression.pdf` (`it3190`) trang 22 có dòng `CC BY 4.0` nhưng chỉ là credit cho **1 hình Wikimedia**, không phải giấy phép mở toàn tài liệu — do đó `APPROVED_OPEN_LICENSE = 0`.

---

## 2. Bắt buộc xử lý: 8 tệp `HOLD_PRIVACY` (Che mờ / Giữ local)

**TUYỆT ĐỐI KHÔNG** đổi sang `APPROVED_PUBLIC` trước khi đã tạo bản sao **che mờ hoàn toàn PII** (kể cả trong text layer, metadata PDF, và pixel ảnh scan!), kiểm chứng lại bằng OCR, tính lại SHA-256 mới — **hoặc** giữ hẳn ở `LOCAL_ONLY`:

| Duyệt | Material ID | Môn | Tên hiển thị | Phân loại | Loại cờ PII & trang phát hiện *(không chứa raw PII)* | Hành động bắt buộc |
| :---: | --- | --- | --- | --- | --- | --- |
| [ ] | `it3190-mat-019` | `it3190` | Đề thi cuối kì 20242 (MOOC timed exam) | `ORIGINAL_FINAL_EXAM` | `student_email_hust_sis` (p.1), `student_id_mssv_8digit` (p.1), `studocu_downloader_footer` & watermark (p.1–8) | [ ] Redact p.1 + footer/watermark · [ ] Giữ `LOCAL_ONLY` |
| [ ] | `it3190-mat-020` | `it3190` | Đề thi giữa kì 20261 (40 câu MS Forms) | `MIDTERM_EXAM` | `form_user_greeting_name` (p.1) | [ ] Redact dòng chào p.1 · [ ] Giữ `LOCAL_ONLY` |
| [ ] | `it3180-mat-066` | `it3180` | Đề thi cuối kì 20211 (trắc nghiệm ảnh + tự luận) | `ORIGINAL_FINAL_EXAM` | `scanned_image_student_name_and_mssv` (**ảnh scan p.1**, phát hiện qua Vision OCR) + trang ảnh chưa OCR | [ ] Che pixel p.1 & rà toàn bộ trang ảnh · [ ] Giữ `LOCAL_ONLY` |
| [ ] | `it3180-mat-072` | `it3180` | Quiz cô Mai Anh (Google Form/Quilgo + 30 câu slide) | `LMS_QUIZ` | `student_email_hust_sis` (p.1), `lecturer_email_hust` (p.31), `metadata_email` (PDF metadata) | [ ] Redact p.1/p.31 + xóa PDF metadata · [ ] Giữ `LOCAL_ONLY` |
| [ ] | `it3180-mat-078` | `it3180` | IT4082/IT3180 — Đáp án & barem CK 20242 (Kíp 5) | `ANSWER_KEY` | `personal_email` (p.1–3), `studocu_downloader_footer` & watermark (p.1–3) | [ ] Redact p.1–3 + footer · [ ] Giữ `LOCAL_ONLY` |
| [ ] | `it3120-mat-001` | `it3120` | L00: Tổng quan môn học & thông tin giảng viên | `SYLLABUS_OR_ADMIN` | `vn_mobile_phone` (p.3), `lecturer_email_hust` (p.3) | [ ] Redact SĐT/email p.3 · [ ] Giữ `LOCAL_ONLY` |
| [ ] | `it3120-mat-019` | `it3120` | Đề thi cuối kì 20202 + ảnh bài làm viết tay SV (14p) | `ORIGINAL_FINAL_EXAM` | `scanned_image_student_name_and_mssv` (**ảnh scan p.3**, bài làm viết tay SV) + trang ảnh chưa OCR | [ ] Che pixel p.3 & kiểm tra cả 14 trang · [ ] Giữ `LOCAL_ONLY` |
| [ ] | `it3120-mat-035` | `it3120` | Đề thi thử kì 20242 (kíp 3 SEB, 26 trang) | `SAMPLE_EXAM` | `student_email_hust_sis` (20 hits: p.1–6, 8, 10), `student_id_mssv_8digit` (20 hits: p.1–6, 8, 10) + trang ảnh | [ ] Redact header/SEB watermark toàn bộ trang · [ ] Giữ `LOCAL_ONLY` |

*(Ghi nhớ: không bao giờ sửa trực tiếp 3 thư mục tài liệu gốc! Bản đã redact lưu tách biệt ở thư mục staging ngoài Git, tính SHA-256 mới và cập nhật `plannedR2ObjectKey`.)*

---

## 3. Rà soát thủ công: 22 tệp `PENDING_OWNER_REVIEW` (`NEEDS_MANUAL_REVIEW`)

Các tệp này có trang ảnh/scan không có text layer đầy đủ nên quét text tự động chưa thể bảo đảm sạch 100% PII trong ảnh (danh sách ID chi tiết tại `docs/content/PUBLICATION-REVIEW.md`):

- [ ] **`it3190` (4 tệp):** đã mở kiểm tra trực quan từng trang ảnh — không còn họ tên SV / MSSV / email / SĐT / watermark cá nhân.
- [ ] **`it3180` (12 tệp):** đã mở kiểm tra trực quan từng trang ảnh — xác nhận sạch PII (hoặc chuyển mục phát hiện sang `HOLD_PRIVACY`).
- [ ] **`it3120` (6 tệp):** đã mở kiểm tra trực quan từng trang ảnh — xác nhận sạch PII (hoặc chuyển mục phát hiện sang `HOLD_PRIVACY`).

---

## 4. Phê duyệt quyền phân phối: 110 tệp `CLEAN` (`PENDING_OWNER_REVIEW`)

Chọn một quyết định cho từng nhóm nội dung (chỉ các tệp được đổi sang `APPROVED_PUBLIC` hoặc `APPROVED_OPEN_LICENSE` trong `docs/content/PUBLICATION-MANIFEST.json` mới được upload lên R2):

- [ ] **Slide bài giảng (`SLIDE`):** `it3190` (13), `it3180` (38), `it3120` (12) — tổng **63** unique
  - [ ] Giữ `LOCAL_ONLY` *(an toàn bản quyền nhất)* · [ ] `APPROVED_PUBLIC` *(chủ dự án có quyền phân phối)* · [ ] Duyệt chọn lọc từng tệp
- [ ] **Slide bài tập / thực hành (`EXERCISE_OR_LAB`):** `it3180` (**21** unique)
  - [ ] Giữ `LOCAL_ONLY` · [ ] `APPROVED_PUBLIC` · [ ] Duyệt chọn lọc
- [ ] **Đề thi cuối kỳ gốc & Đề mẫu (`ORIGINAL_FINAL_EXAM` / `SAMPLE_EXAM`):** `it3190` (5), `it3180` (7+5), `it3120` (15+7) *(trừ các tệp ở §2)*
  - [ ] Giữ `LOCAL_ONLY` · [ ] `APPROVED_PUBLIC` · [ ] Duyệt chọn lọc
- [ ] **Quiz LMS & Bộ đáp án (`LMS_QUIZ` / `QUIZ_ANSWER_KEY` / `ANSWER_KEY`):** `it3180` (4+3+2), `it3120` (1) *(trừ các tệp ở §2)*
  - [ ] Giữ `LOCAL_ONLY` · [ ] `APPROVED_PUBLIC` · [ ] Duyệt chọn lọc
- [ ] **Đề giữa kỳ tham khảo & Đề cương/Hành chính (`MIDTERM_EXAM` / `SYLLABUS_OR_ADMIN`):** `it3190` (1+1), `it3180` (2 + 1 dup `mat-069`), `it3120` (1+2) *(trừ các tệp ở §2)*
  - [ ] Giữ `LOCAL_ONLY` · [ ] `APPROVED_PUBLIC` · [ ] Duyệt chọn lọc
- [ ] **Xác nhận duplicate alias (`1` tệp):** `it3180-mat-069` là bản trùng byte (SHA-256) của `it3180-mat-060` — tự động ánh xạ về cùng 1 R2 key, không upload trùng.

---

## 5. Quyết định Hạ tầng Cloudflare & R2

### 5.1 Cloudflare Credentials
- [ ] Đã xác nhận trạng thái tài khoản Cloudflare mục tiêu (`CLOUDFLARE_ACCOUNT_ID`).
- [ ] Đã tạo **scoped Account API Token** (`CLOUDFLARE_API_TOKEN`) với quyền tối thiểu (`Workers Scripts: Edit`, `Account Settings: Read`; thêm `Workers R2 Storage: Edit` nếu dùng R2; thêm `Zone/DNS` & `Cache Purge` nếu dùng custom domain).
- [ ] Token chỉ được nạp qua biến môi trường shell / CI secrets (**KHÔNG** dán vào mã nguồn, `wrangler.jsonc`, chat hay log).

### 5.2 Quyết định Cloudflare R2 & Điều kiện thẻ thanh toán
> **Lưu ý quan trọng:** Cloudflare R2 miễn phí trong `10 GB-month` / `1M` Class A / `10M` Class B / `$0` egress *(cần kiểm tra lại live trên `developers.cloudflare.com` trước deploy)*, **nhưng BẮT BUỘC gắn thẻ tín dụng/ghi nợ trên tài khoản Cloudflare để kích hoạt**.

- [ ] **Option A — Workers Static Assets + Cloudflare R2** *(đã gắn thẻ kích hoạt R2, cấu hình CORS `Range`/`206` cho PDF.js, gắn custom domain `materials.<domain>`, và chỉ upload tệp `APPROVED_PUBLIC`/`APPROVED_OPEN_LICENSE`)*
- [ ] **Option B — Pure Workers Static Assets (Zero-Card Fallback)** *(chỉ deploy SPA + JSON subject packs + hình vẽ ML/UML tối ưu; không gắn thẻ R2; sinh viên tự nạp PDF cá nhân cục bộ qua IndexedDB)*
- [ ] **Domain dự kiến:**
  - App SPA URL: `______________________________` *(hoặc `*.workers.dev`)*
  - R2 Materials URL *(nếu Option A)*: `______________________________`

---

## 6. Quyết định GitHub Repository Visibility

Trạng thái kiểm kê hiện tại: `gh` CLI đã đăng nhập tài khoản **`StayCooI`**, **chưa** tạo remote repository và **chưa** push commit nào.

- [ ] **Không push lên GitHub lúc này** (chỉ giữ Git cục bộ + gói bàn giao `Exam-Studio-v1.0.0-Final-Review.zip`).
- [ ] **`private` repository *(Khuyến nghị mặc định)*** — an toàn khi đang hoàn thiện duyệt bản quyền học liệu/câu hỏi trích xuất, vẫn bật được CI/backup mã nguồn.
- [ ] **`public` repository** — chỉ chọn sau khi xác nhận:
  - [ ] 3 thư mục PDF thô bị ignore hoàn toàn (`git ls-files "CNPM IT3180" "ML&DM IT3190" "PTTKHT IT3120"` trả về rỗng).
  - [ ] Không có tệp `.env*`, token, email cá nhân hay danh sách MSSV trong lịch sử Git (`npm run validate:content` pass 0 lỗi PII/secret).
  - [ ] Chủ dự án đồng ý công khai nội dung JSON subject packs & hình vẽ đã crop (`public/figures/`).

---

## 7. Xác nhận Phê duyệt & Lệnh thực thi sau khi ký

- **Người phê duyệt (Project Owner):** `______________________________`
- **Ngày phê duyệt:** `____-__-__`
- **Phương án deploy đã chọn:** `[ ] Option A (Workers + R2)` · `[ ] Option B (Pure Static Assets)` · `[ ] Hold`
- **GitHub visibility:** `[ ] Local only` · `[ ] Private` · `[ ] Public`
- **Ghi chú điều kiện / giới hạn:** `____________________________________________________________`

### Lệnh thực thi mẫu sau khi ký duyệt *(chi tiết tại [CLOUDFLARE-DEPLOY.md](CLOUDFLARE-DEPLOY.md))*
```bash
# 1. Xem trước kế hoạch upload R2 (DRY-RUN an toàn — kiểm tra số lượng approved khớp ký duyệt)
node scripts/upload-r2-materials.mjs --bucket exam-studio-materials

# 2. Chỉ chạy upload thật khi đã có xác nhận quyền công bố
node scripts/upload-r2-materials.mjs --bucket exam-studio-materials --execute --confirm-rights

# 3. Validate & Dry-run deploy Workers Static Assets
npm run validate:content && npm run build && npm run cf:deploy:dry-run

# 4. Deploy live (chỉ sau khi chủ dự án cho phép)
npx wrangler deploy
```
