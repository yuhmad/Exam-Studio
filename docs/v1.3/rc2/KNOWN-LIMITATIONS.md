# Known Limitations — Exam Studio v1.3.0 RC2 (Global UI/UX Polish, Materials Restoration & OOP Expansion)

- **Phiên bản:** `1.3.0-RC2` (nhánh `feature/oop-expansion`)
- **Ngày cập nhật:** `2026-12-10`
- **Bản Preview cô lập:** `https://<preview-worker>.workers.dev` (Version ID `95e7c740-ae24-4d0f-845f-7a94ecdd02d5`)
- **Nguyên tắc:** Ghi nhận trung thực mọi giới hạn kỹ thuật, phạm vi học liệu, kiểm chứng trình duyệt, Cloud Sync và vận hành của RC2.

---

## 1. Tài Liệu PDF `IT3100` Chưa Công Khai (`19 / 56` Giữ Cục Bộ — `37 / 56` Đã Công Khai)

- Trong tổng số **56** tệp nguồn `IT3100`, **37** tệp HUST chuẩn sạch/đã redaction PII/đã tối ưu `< 20 MiB` đã được đánh dấu `APPROVED_PUBLIC` và phục vụ trực tiếp trên RC2 preview (`176/176` tổng 4 môn).
- **19** tệp còn lại được loại trừ nghiêm ngặt (`r2ObjectKey: null`, trả `404 text/plain` trên preview):
  - **`8` `HOLD_PRIVACY`:** Các bản tải Studocu/TailieuVNU chưa xác minh quyền phân phối & có watermark/email tải xuống (`m014`, `m015`, `m050`, `m051`, `m053`–`m056`). **Tuyệt đối không bóc xóa watermark bản quyền.**
  - **`2` `PENDING_OWNER_REVIEW`:** `m024` (117 ảnh chụp màn hình phòng thi chứa URL MOOC nội bộ & tờ MSSV tại trang 63, `0` pack refs) và `m044` (đề ngoài PTIT từ Scribd).
  - **`8` `LOCAL_ONLY`:** `7` bản trùng lặp/near-duplicate khi đã có bản HUST chuẩn (`m013`, `m025`, `m037`, `m038` [`53.69 MiB`], `m039`, `m040`, `m041`) + `m052` (tài liệu C++ UIT VNU-HCM ngoài chương trình Java).
  - **`1` `DUPLICATE_ALIAS`:** `m028` (trùng SHA-256 tuyệt đối với `m029`).
- **Tác động UX:** Trình xem tài liệu hiển thị thông báo phi-PII chính xác cho tài liệu bị giữ cục bộ (`UX-008`), `0` lỗi 404 PDF; học viên vẫn có thể nạp PDF cục bộ vào IndexedDB của trình duyệt (không upload lên Cloudflare).

---

## 2. Chế Độ Preview Cô Lập (Guest-Mode Static Preview) & Cloud Sync

- Preview `exam-studio-oop-preview` chạy cố ý ở **Guest-Mode Static Preview** (`env.ASSETS` + preview vars ONLY, **ZERO** D1 binding, **ZERO** OAuth secrets) để đảm bảo cô lập 100% khỏi production `exam-studio` (`v1.2.0`) và production D1 `exam-studio-sync-db`.
- Vì vậy:
  - Khả năng tương thích Cloud Sync 2 chiều (`v1.2 ↔ v1.3`, 4 môn, 5 loại câu hỏi, cách ly Alice↔Bob) đã được xác minh **PASS 100%** trên **6 bộ kiểm thử tích hợp tự động (`S1`–`S20`, 75/75 tests PASS)**, nhưng **chưa chạy kiểm thử đăng nhập Google / đồng bộ D1 trực tuyến** trên preview Guest-mode.
  - `GET /api/health` trên preview trả `HTTP 503 degraded` (`dbConnected: false, authConfigured: false`) đúng thiết kế; `GET /api/auth/session` trả `200` (`authenticated: false`); `POST /api/sync/push` fail-closed `403 CSRF_INVALID`.
- **Google OAuth Branding Verification:** Kế thừa trạng thái `DEFERRED_BY_OWNER` từ `v1.2.0` do `workers.dev` thuộc Public Suffix List.

---

## 3. Học Thuật `IT3100`, Trình Biên Dịch Java & Chấm Điểm

- **Đề thi thử mô phỏng (`isSimulatedConfig: true`):** Mặc định `45` khách quan + `2` tự luận / `70` phút là cấu hình mô phỏng ôn thi, chưa phải biểu điểm/trọng số chính thức của SoICT HUST.
- **Môi trường kiểm chứng mã Java:** Chạy bằng `javac 25.0.1` cục bộ; chưa chốt phiên bản JDK chấm thi chính thức của HUST (JDK 8/11/17/21).
- **Phân bố độ tin cậy `IT3100` (`485` câu):** `413 VERIFIED` (85.2%), `63 PROVISIONAL` (13.0%), `9 CONFLICTING` (1.9%, bị loại tuyệt đối khỏi auto-grade và hiển thị đủ các phương án đối chiếu), `0 UNVERIFIED`.
- **Không có Online Java Code Runner (by design):** Toàn bộ `32` câu `written_code` vận hành theo chế độ tự chấm `SELF_CHECK` + barem (`rubric[]`), tách riêng hoàn toàn khỏi tỷ lệ đúng trắc nghiệm và sổ tay lỗi sai.
- **`multiple_choice` (`205` câu toàn hệ thống, `80` câu IT3100):** Chấm khớp tập chính xác (`EXACT_SET`), chưa có điểm thành phần (`partial credit`).
- **Hình ảnh UML crop `IT3100`:** `0` tệp trong `public/figures/it3100/` ở RC2 (`500` hình vẽ của 3 môn nền nguyên vẹn); toàn bộ sơ đồ lớp/UML trong đề `IT3100` hiện trình bày dạng văn bản/mã cấu trúc, có thể bổ sung ảnh crop từ 37 PDF HUST sạch ở bản `v1.3.1`.

---

## 4. Phạm Vi Kiểm Thử Trình Duyệt (Honest Environment Coverage)

| Trình duyệt / Thiết bị | Trạng thái | Ghi chú |
| --- | :---: | --- |
| **Desktop Chrome (`159.0.8154.59`)** (`1440×900`, `1280×800`, `1024×768`, `960×800`) | **PASS** | Playwright E2E cục bộ + Live Preview smoke PASS |
| **Mobile Chrome Emulation (`390×844`, `360×800`)** | **PASS** | Playwright E2E cục bộ + Live Preview smoke PASS |
| **Playwright Headless WebKit** | **`BLOCKED_IN_ENVIRONMENT`** | Không có binary WebKit & WebKit headless crash trên `macOS 26.0.1` |
| **Safari Desktop (macOS) & Safari iOS (thiết bị thật)** | **`MANUAL_PENDING`** | Cần Chủ sở hữu mở thử nhanh URL preview trên MacBook Safari / iPhone Safari |
| **Mozilla Firefox** | **`NOT_AVAILABLE`** | Chưa cài đặt trên máy kiểm thử |
| **Microsoft Edge (Windows)** | **`NOT_AVAILABLE_IN_MACOS_ENV`** | Không khả dụng trên macOS |

---

## 5. Giới Hạn Hạ Tầng Cloudflare Free Tier (`$0/tháng`)

- Static Assets RC2: **`916 / 20,000` files** (`4.58%`), tổng **`469.21 MiB`**, tệp lớn nhất **`19.17 MiB <= 25 MiB`** — còn dư địa rất lớn.
- Nút thắt chính khi chạy production có đăng nhập là **`100,000` D1 rows written/ngày** (~52–63 DAU đăng nhập cường độ cao, ~26–31 DAU tuần thi 2×). Guest Mode không tiêu thụ quota Worker/D1.
