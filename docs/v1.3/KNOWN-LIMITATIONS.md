# Known Limitations — Exam Studio v1.3.0 (IT3100 OOP Expansion)

- **Phiên bản:** `1.3.0` (nhánh `feature/oop-expansion`, mở rộng từ nền `v1.2.0` `3dc8143`)
- **Ngày cập nhật:** `2026-12-10`
- **Phạm vi môn học:** `IT3190` (ML&DM), `IT3180` (CNPM), `IT3120` (PTTKHT), **`IT3100` (Lập trình hướng đối tượng — mới)**
- **Nguyên tắc:** Tài liệu này ghi nhận trung thực mọi giới hạn kỹ thuật, phạm vi học liệu, kiểm chứng đáp án và môi trường vận hành của bản phát hành `v1.3.0`. Không che giấu hạn chế hoặc gán nhãn sai.

---

## 1. Quyền công bố PDF gốc IT3100 (`0 / 56` tệp công khai — Default-Deny)

- Toàn bộ **56 tệp tài liệu gốc** trong thư mục `Subjects/OOP IT3100/` (`374.15 MiB`) tuân thủ chính sách **default-deny**: `0` tệp `APPROVED_PUBLIC`, `0` tệp được đưa vào Git hoặc `dist/materials/`.
- Phân loại hiện tại trong `docs/content/PUBLICATION-MANIFEST.json` và `docs/v1.3/PUBLICATION-REVIEW.md`:
  - `27` tệp `PENDING_OWNER_REVIEW` (`CLEAN`) — đang chờ chủ sở hữu xác nhận quyền phân phối.
  - `10` tệp `PENDING_OWNER_REVIEW` (`NEEDS_MANUAL_REVIEW`) — cần xóa metadata tác giả / URL MOOC nội bộ / kiểm tra ảnh chụp màn hình trước khi xét duyệt.
  - `17` tệp `HOLD_PRIVACY` (`REDACTION_REQUIRED`) — chứa footer tải từ Studocu (email/ID), họ tên/MSSV viết tay hoặc metadata MSSV 8 chữ số; bị chặn công bố tuyệt đối cho tới khi biên tập ẩn danh hoặc giữ `LOCAL_ONLY`.
  - `1` tệp `LOCAL_ONLY` (`it3100-mat-038`, `53.69 MiB` vượt trần `25 MiB` và trùng nội dung `it3100-mat-024`) và `1` tệp `DUPLICATE_ALIAS` (`it3100-mat-028`, trùng SHA-256 với `it3100-mat-029`).
- **Tác động trải nghiệm:** Trình xem Đề thi gốc (`Original Exam Viewer`) của môn `IT3100` hiển thị đầy đủ siêu dữ liệu nguồn gốc (`materialId`, trang, học kỳ, độ tin cậy) nhưng không tải PDF công khai từ máy chủ; sinh viên có thể tự nạp PDF cục bộ của chính mình vào **IndexedDB trên trình duyệt** (không bao giờ tải lên Cloudflare). Toàn bộ **139 PDF `APPROVED_PUBLIC`** của 3 môn nền (`IT3190`, `IT3180`, `IT3120`) giữ nguyên hoạt động bình thường.
- **Ràng buộc kỹ thuật nếu sau này mở công bố PDF IT3100:**
  - `it3100-mat-002` (`46.92 MiB`) và `it3100-mat-011` (`44.65 MiB`) vượt giới hạn cứng **`25 MiB`/tệp** của Cloudflare Workers Static Assets — bắt buộc nén xuống `<= 20 MiB` vào `.sanitized-materials/` trước khi stage.
  - `7` tệp đề thi dạng ảnh `.jpg` (`m017`, `018`, `019`, `020`, `021`, `032`, `047`) cần chuyển đổi sang PDF bao đóng (và che mờ PII trên `m019`) nếu muốn hiển thị trong trình xem PDF.

---

## 2. Cấu hình Đề thi thử mô phỏng IT3100 (`isSimulatedConfig: true`)

- Cấu hình đề thi thử IT3100 mặc định **`45` câu khách quan + `2` câu tự luận/viết mã trong `70` phút** (dải tùy chỉnh `40–45` câu khách quan, `1–2` câu tự luận, `60–70` phút) là **cấu hình mô phỏng tự luyện (`isSimulatedConfig: true`)**, không phải quy định trọng số/thang điểm chính thức của Viện CNTT&TT (SoICT — HUST).
- Thang điểm chính thức giữa phần trắc nghiệm và phần tự luận, chính sách điểm thành phần (`partial credit`) cho câu nhiều đáp án (`multiple_choice`), và phiên bản JDK thi chính thức chưa được chủ dự án xác nhận cuối cùng (xem `docs/v1.3/OWNER-ACTION-REQUIRED.md`).
- Khi nguồn câu `VERIFIED` không đủ theo cấu hình, engine `buildSimulatedMockExam()` chủ động báo thiếu (`shortfallCount`) và **từ chối lấp đầy** bằng câu `CONFLICTING` hoặc `UNVERIFIED`.

---

## 3. Độ phủ xác minh đáp án & môi trường biên dịch Java (`javac 25.0.1`)

- Trong tổng số **485** câu hỏi `IT3100`:
  - **`413` (`85.2%`) `VERIFIED`:** câu mã Java được biên dịch/chạy độc lập bằng `javac 25.0.1` cục bộ; câu lý thuyết được đối chiếu trực tiếp với 12 bộ slide bài giảng chính thức HUST (`m001`–`m012`).
  - **`63` (`13.0%`) `PROVISIONAL`:** xuất phát từ đáp án cộng đồng/trường ngoài hoặc nguồn thiếu bảng đáp án chính thức; được gắn nhãn rõ trên UI và mặc định **loại khỏi** điểm chính thức của đề thi thử (người dùng có thể chủ động bật tùy chọn bao gồm `PROVISIONAL`).
  - **`9` (`1.9%`) `CONFLICTING`:** có mâu thuẫn giữa đáp án nguồn và kết quả biên dịch/thực thi Java (`7` câu có bằng chứng `javac 25.0.1` trực tiếp trong `docs/v1.3/ANSWER-CONFLICTS.md`) hoặc giữa các nguồn tài liệu. Các câu này có `correctOptionIds = []`, lưu `competingAnswers >= 2`, và bị **loại tuyệt đối** khỏi cơ chế chấm điểm tự động chính thức.
  - **`0` `UNVERIFIED`** trên `IT3100` (3 môn nền vẫn giữ nguyên `19` câu `UNVERIFIED` theo baseline v1.2.0).
- **Giới hạn phiên bản JDK kiểm chứng:** Toàn bộ bài kiểm chứng mã nguồn chạy trên **`javac 25.0.1` (`macOS arm64`)**, không phải môi trường chấm thi HUST (thường dùng JDK 8/11/17/21). Các khác biệt nhỏ giữa các bản JDK (như đóng gói JavaFX tách khỏi JDK tiêu chuẩn từ JDK 11+, deprecation API cũ) đã được ghi chú trong `docs/v1.3/JAVA-VERIFICATION-REPORT.md`.

---

## 4. Không có trình biên dịch Java trực tuyến (Code Runner) & giới hạn chấm tự luận

- **Theo phạm vi sản phẩm (by design):** Exam Studio không tích hợp máy chủ biên dịch hay sandbox chạy mã Java trực tuyến (giữ chi phí `$0/tháng` và an toàn bảo mật).
- Toàn bộ **`32` câu `written_code`** vận hành ở chế độ **`SELF_CHECK`**: học viên viết lời giải mã/thiết kế UML, đối chiếu với lời giải mẫu (`modelSolution`) và bảng tiêu chí (`rubric[]`), sau đó tự đánh giá đạt/chưa đạt từng tiêu chí.
- Điểm tự đánh giá `SELF_CHECK` luôn được **tách biệt hoàn toàn** khỏi tỷ lệ đúng trắc nghiệm chính thức (`wrongQuestionIds` không bao gồm câu `written_code`, và `exam_attempt` đã nộp luôn bất biến `is_immutable = 1` trên D1; cập nhật tự chấm sau khi nộp đi qua `savePostExamSelfCheck()`).

---

## 5. Giới hạn chấm tự động câu `short_answer` và `multiple_choice`

- **`short_answer` (`21` câu IT3100):** Chấm tất định dựa trên `normalizationPolicy` theo từng câu (`JAVA_OUTPUT`, `JAVA_IDENTIFIER`, `EXACT`, `TRIM_ONLY`, `WHITESPACE_COLLAPSE`, `CASE_INSENSITIVE`, `NUMERIC`, `NUMERIC_TOLERANCE`) so khớp với danh sách `acceptedAnswers`. Câu trả lời diễn đạt đúng về mặt ngữ nghĩa nhưng nằm ngoài tập `acceptedAnswers` sẽ không tự động khớp (người học có thể đối chiếu phần giải thích và đáp án chuẩn).
- **`multiple_choice` (`80` câu IT3100 / `205` câu toàn hệ thống):** Mặc định chấm khớp tập chính xác không phân biệt thứ tự (`EXACT_SET`), không tính điểm thành phần (`partial credit`).

---

## 6. Hình ảnh minh họa & học liệu chưa OCR hết trong `IT3100`

- **Hình ảnh crop (`public/figures/it3100/`):** Hiện có **`0` ảnh** được cắt vào pack v1.3.0 (`500` ảnh nền của 3 môn cũ giữ nguyên). Các câu hỏi biểu đồ lớp/UML trong `IT3100` được trình bày bằng mã/bảng/mô tả có cấu trúc; việc bổ sung hình crop sơ đồ UML từ slide gốc sẽ được thực hiện ở đợt cải tiến nội dung tiếp theo sau khi chủ sở hữu rà soát bản quyền slide.
- **Tài liệu nguồn không nhập hoặc chưa OCR toàn phần:**
  - `it3100-mat-052` (`ÔnCkiDHQG_HCM.pdf`, UIT VNU-HCM, 123 trang): viết bằng **C++** (`#include`, `std::`, con trỏ, destructor) — cố ý loại bỏ khỏi ngân hàng Java `IT3100`.
  - `it3100-mat-025` (113 trang chưa OCR) là bản scan trùng khớp 117/117 trang của `it3100-mat-024`; `it3100-mat-050` (54 trang chưa OCR) là đề cương trường ngoài (HCMUT).

---

## 7. Triển khai Preview cô lập (`exam-studio-oop-preview`) & Cloud Sync

- Cấu hình `wrangler.oop-preview.jsonc` mặc định chạy ở chế độ **Guest-mode Static Preview** (không gắn `d1_databases`, không nạp OAuth secrets) để đảm bảo **cô lập 100%** khỏi production (`exam-studio` + `exam-studio-sync-db`) và preview v1.2 (`exam-studio-sync-preview` + `exam-studio-sync-preview-db`).
- Ở chế độ Guest-mode preview này:
  - Giao diện chạy hoàn chỉnh cho cả 4 môn học ở chế độ Khách (lưu trữ cục bộ IndexedDB, `0` lỗi console, `GET /api/auth/session` trả `200` với `authenticated: false, authConfigured: false`, nút đăng nhập Google tự động vô hiệu hóa kèm thông báo trung thực).
  - `GET /api/health` trả `HTTP 503` (`status: "degraded"`, `dbConnected: false`, `authConfigured: false`) để phản ánh đúng trạng thái chưa gắn D1.
  - Để kiểm thử đăng nhập Google thật và đồng bộ D1 đa thiết bị trên `exam-studio-oop-preview`, chủ sở hữu cần tạo một D1 preview riêng (`exam-studio-oop-preview-db`) và nạp secrets theo hướng dẫn trong `docs/v1.3/OWNER-ACTION-REQUIRED.md`.

---

## 8. Giới hạn hạ tầng Cloudflare Free Tier (`$0/tháng`)

- **Nút thắt số 1 — D1 Writes/ngày (`100,000` rows written/ngày, reset `00:00 UTC` = `07:00 +07`):**
  - Mở rộng lên 4 môn và đề thi thử 47 câu làm tăng nhẹ số lượt ghi D1 mỗi phiên học của người dùng đăng nhập; ước tính chịu tải khoảng **`~52–63` DAU đăng nhập cường độ cao/ngày** (khoảng **`~26–31` DAU** vào cao điểm tuần thi 2×). Chi tiết mô hình tại `docs/v1.3/OOP-QUOTA-IMPACT-REPORT.md`.
  - Người dùng **Guest Mode** (chưa đăng nhập) không tiêu thụ quota Worker/D1 và không bị giới hạn băng thông tĩnh.
- **Google OAuth Branding Verification (`DEFERRED_BY_OWNER`):** Kế thừa từ v1.2.0 — chưa xác minh thương hiệu với Google vì tên miền `workers.dev` thuộc Public Suffix List.

---

## 9. Phạm vi kiểm thử trình duyệt cục bộ

- Bộ kiểm thử tự động Playwright E2E chạy trên **Chromium** (`desktop` và `mobile 390×844`) trên `macOS`.
- Trình duyệt **WebKit headless** (`macOS 26.0.1`), **Firefox**, và **Microsoft Edge (Windows)** được ghi nhận trạng thái `NOT_AVAILABLE` / `BLOCKED` trong môi trường tự động hóa hiện tại (chi tiết tại `docs/v1.3/BROWSER-COMPATIBILITY-REPORT.md`). Khuyến nghị kiểm tra tay nhanh trên iPhone Safari thật trước khi phát hành chính thức.
