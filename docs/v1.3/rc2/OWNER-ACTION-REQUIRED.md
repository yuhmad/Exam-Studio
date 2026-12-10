# Owner Action Required — Exam Studio v1.3.0 RC2 (Before Production Release)

- **Ngày lập:** `2026-12-10`
- **Nhánh:** `feature/oop-expansion` (RC2)
- **URL Preview cô lập để nghiệm thu:** **`https://<preview-worker>.workers.dev`** (Version ID `95e7c740-ae24-4d0f-845f-7a94ecdd02d5`)
- **Trạng thái Production (`main`, `exam-studio` v1.2.0, `exam-studio-sync-db`):** **100% NGUYÊN VẸN / KHÔNG BỊ ẢNH HƯỞNG** (đã xác minh chỉ đọc `GET /api/health` -> `200`, `appVersion: "1.2.0"`).

---

## Danh Mục Quyết Định Cần Chủ Sở Hữu (Product Owner) Xác Nhận

| # | Hạng mục | Mức độ | Bắt buộc trước Production `v1.3.0`? |
| :-: | :--- | :---: | :---: |
| **1** | Xác nhận `distributionRights` cho **37 PDF HUST IT3100** đã duyệt trong RC2 và chốt xử lý **10 tệp IT3100 phi-trùng bị giữ lại** (`m024, m044, m014, m015, m050, m051, m053–056`) | **Bắt buộc** | **Có** |
| **2** | Nghiệm thu trực tiếp bản Preview RC2 (bao gồm kiểm tra tay nhanh trên **Safari macOS / iPhone Safari** thật) | **Bắt buộc** | **Có** |
| **3** | Xác nhận quy chuẩn học thuật IT3100 (trọng số đề `45+2 / 70 phút`, phiên bản JDK thi chính thức, chính sách `multiple_choice` `EXACT_SET` vs. partial credit) | Khuyến nghị | Khuyến nghị *(đã gắn nhãn mô phỏng rõ ràng)* |
| **4** | *(Tùy chọn)* Nạp D1 preview thứ 3 (`exam-studio-oop-preview-db`) + Google OAuth nếu muốn test đăng nhập ngay trên preview | Tùy chọn | Không *(Guest-mode preview đã sẵn sàng; đồng bộ v1.2↔v1.3 đã qua 75/75 integration tests)* |
| **5** | Phê duyệt cuối cùng để mở khóa Gate `R20`/`G15`: merge `feature/oop-expansion` → `main`, tạo tag `v1.3.0`, build kèm `176` PDFs & deploy production `exam-studio` | **Bắt buộc** | **Có** |

---

## 1. Quyết Định Bản Quyền & Quyền Riêng Tư Tài Liệu `IT3100`

Chi tiết từng tệp nằm tại [`docs/v1.3/rc2/OOP-MATERIALS-OWNER-REVIEW.md`](./OOP-MATERIALS-OWNER-REVIEW.md) và [`docs/v1.3/rc2/OOP-PUBLICATION-FINAL-REPORT.md`](./OOP-PUBLICATION-FINAL-REPORT.md):

- [ ] **Xác nhận `distributionRights` cho 37 PDF HUST chuẩn đã stage trong RC2** (`18 raw_clean`, `2 optimized < 20 MiB` [`m002`, `m011`], `7 image_pdf_derivative`, `4 redacted_derivative`, `6 sanitized_derivative` — toàn bộ đã qua kiểm chứng `0` PII & `VISUAL_PASS`, hiện có `ownerAuthorization` theo chuẩn RC2 nhưng không tuyên bố giấy phép mở `open-license`).
- [ ] **Chốt giữ cục bộ (`LOCAL_ONLY`/`HOLD_PRIVACY`) cho 10 tệp phi-trùng bị giữ lại:**
  - `2` `PENDING_OWNER_REVIEW`: **`it3100-mat-024`** (117 ảnh phòng thi chứa URL MOOC & tờ MSSV trang 63, `0` pack refs) và **`it3100-mat-044`** (đề ngoài PTIT trên Scribd).
  - `8` `HOLD_PRIVACY`: **`it3100-mat-014`**, **`it3100-mat-015`**, **`it3100-mat-050`**, **`it3100-mat-051`**, **`it3100-mat-053`**, **`it3100-mat-054`**, **`it3100-mat-055`**, **`it3100-mat-056`** (bản tải Studocu/TailieuVNU chưa xác minh quyền phân phối — tuyệt đối không bóc xóa watermark bản quyền).
  - *(Khuyến nghị: giữ nguyên 10 tệp này không công khai; 37 PDF HUST chuẩn + 139 PDF nền = **176 PDF** đã đáp ứng toàn bộ 12 chương học & 100% đề thi HUST.)*

---

## 2. Checklist Nghiệm Thu Trực Tiếp Trên Preview RC2 (Bao Gồm Safari/iOS)

Mở **`https://<preview-worker>.workers.dev`** trên MacBook (Chrome + **Safari**) và điện thoại (**iPhone Safari**):

- [ ] **Desktop Practice (`>= 960px`) trên cả 4 môn (`IT3190`, `IT3180`, `IT3120`, `IT3100`):** xác nhận thanh thao tác nằm **ngay phía trên đề bài** (sticky top), chuyển 10–20 câu liên tiếp ngắn/dài/mã Java/KaTeX mà nút `Kiểm tra đáp án` đứng yên tuyệt đối (`0px` nhảy ngang/dọc), thanh lọc nhanh IT3100 gọn 1 hàng ngang.
- [ ] **Mobile Practice (`< 960px` trên iPhone Safari):** xác nhận thanh hành động **cố định đáy màn hình** vẫn giữ nguyên, không bị bàn phím ảo hay thanh địa chỉ Safari che khuất, cuộn trang mượt, `0px` tràn ngang.
- [ ] **Mở PDF thật trong Library & Split-Pane:** thử mở 1 PDF nền (`IT3190`/`IT3180`/`IT3120`) + slide nén `IT3100` (`Bài 2` `m002` `9.06 MiB` hoặc `Bài 11` `m011` `6.82 MiB`) + 1 đề thi `IT3100` đã ẩn danh (`m029`) → xác nhận mở mượt, đóng split-pane không khóa cuộn.
- [ ] **Đề thi thử IT3100 (`45 TN + 2 TL / 70 phút`) & Dark Mode:** xác nhận phòng thi đóng sách, nộp bài ra kết quả gọn đẹp (badge & bảng lịch sử không tràn).

---

## 3. Xác Nhận Quy Chuẩn Học Thuật `IT3100` (Khuyến Nghị)

- [ ] Xác nhận cấu hình mô phỏng `45` câu khách quan + `2` câu tự luận / `70` phút (`isSimulatedConfig: true`).
- [ ] Xác nhận phiên bản JDK chuẩn (nếu muốn khóa `--release <8|11|17|21>` cho các đợt kiểm chứng sau; hiện kiểm chứng bằng `javac 25.0.1`).
- [ ] Xác nhận giữ nguyên chính sách chấm `EXACT_SET` cho câu `multiple_choice` hay bổ sung tùy chọn điểm thành phần ở bản sau.

---

## 4. (Tùy Chọn) Bật Đăng Nhập Google + D1 Riêng Trên Preview `exam-studio-oop-preview`

Không bắt buộc để nghiệm thu giao diện & học liệu. Nếu muốn test Google Login trực tiếp trên `exam-studio-oop-preview`:
1. `npx wrangler d1 create exam-studio-oop-preview-db --location apac` *(tuyệt đối KHÔNG dùng lại D1 production)*.
2. Gắn `database_id` vào `wrangler.oop-preview.jsonc` rồi chạy `npx wrangler d1 migrations apply exam-studio-oop-preview-db --remote --config wrangler.oop-preview.jsonc` *(dùng lại `migrations/0001_init.sql`, không có migration mới)*.
3. Khai báo Redirect URI `https://<preview-worker>.workers.dev/api/auth/google/callback` trên Google Cloud Console và nạp `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `PREVIEW_ALLOWED_EMAILS` bằng `wrangler secret put --config wrangler.oop-preview.jsonc`.

---

## 5. Phê Duyệt Phát Hành Production `v1.3.0`

Chỉ khi Chủ sở hữu phê duyệt rõ ràng sau khi xem bản preview RC2:
1. Merge nhánh `feature/oop-expansion` vào `main`.
2. Tạo annotated tag `v1.3.0`, push lên GitHub và phát hành GitHub Release `v1.3.0`.
3. Chạy `npm run build:with-materials` (đóng gói đủ `176/176` PDFs đã xác nhận) và deploy production Worker `exam-studio` (`wrangler.jsonc`, dùng `exam-studio-sync-db` hiện có, `0` D1 migration).
4. Kiểm tra nhanh sau phát hành: đăng nhập Google trên 2 thiết bị, xác nhận tiến độ 3 môn v1.2 nguyên vẹn 100% và tiến độ `IT3100` đồng bộ 2 chiều sạch.
