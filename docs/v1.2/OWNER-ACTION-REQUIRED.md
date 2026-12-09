# Thao tác còn lại của Chủ dự án (Production Release Gate) — Exam Studio v1.2.0

- **Ngày cập nhật:** 2026-12-09
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)` — **100% Free Tier (`$0/tháng`)**
- **Production URL:** `https://exam-studio.exam-studio.workers.dev` *(Worker `exam-studio`)*

> **Nguyên tắc bảo mật:** **TUYỆT ĐỐI KHÔNG** dán `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, mật khẩu Google, mã 2FA/OTP, hay session cookie vào khung chat, file Git hoặc log.

---

## Đã hoàn tất (không cần làm lại)

- [x] **Production Worker Secrets đã nạp trên `exam-studio`:** Cả **`GOOGLE_CLIENT_ID`** và **`GOOGLE_CLIENT_SECRET`** đã xác nhận có mặt (`secret_text`) trên Production Worker `exam-studio` *(giữ nguyên OAuth Client hiện tại — KHÔNG tạo lại Client hay đổi Client Secret)*.
- [x] **Preview Google Login đã xác minh trực tiếp (live):** `https://exam-studio-sync-preview.exam-studio.workers.dev` (Version ID `697862ff-7e64-4ecb-a231-7c26d7cfd5a5`).
- [x] **Production D1 đã khởi tạo & chạy migration sạch:** **`exam-studio-sync-db`** · region `APAC` · binding `DB` · UUID `586430f9-fa3a-49a6-b1cc-8c5d0916e0b5` (`migrations/0001_init.sql`, `16` commands, `1.56 ms`, **trống hoàn toàn & cô lập tuyệt đối** khỏi `exam-studio-sync-preview-db`).
- [x] **Trang pháp lý công khai độc lập đã sẵn sàng:** `/privacy` (`src/pages/PrivacyPage.tsx`), `/terms` (`src/pages/TermsPage.tsx`), gắn trên footer trang chủ `ov-home-footer`, thẻ `#account-privacy`, và `<noscript>` trong `index.html`.
- [x] **Benchmark hạn mức & tài liệu vận hành đã sẵn sàng:** [`FREE-TIER-CAPACITY-REPORT.md`](./FREE-TIER-CAPACITY-REPORT.md), `quota-protection.test.ts`, [`QUOTA-MONITORING-GUIDE.md`](./QUOTA-MONITORING-GUIDE.md), và [`MAINTENANCE-GUIDE.md`](./MAINTENANCE-GUIDE.md).

---

## 1. Cấu hình Google OAuth Branding & Public Suffix List (`workers.dev`)

Mở **Google Cloud Console → Google Auth Platform** *(hoặc `APIs & Services → OAuth consent screen & Credentials`)* trên đúng project hiện tại và kiểm tra/điền chính xác các trường:

| Trường cấu hình | Giá trị khuyến nghị |
| --- | --- |
| **Audience / User Type** | `External` |
| **Scopes (Data Access)** | **CHỈ** `openid`, `email`, `profile` *(non-sensitive — không cần CASA audit; không thêm Gmail/Drive/Calendar)* |
| **Application home page** | `https://exam-studio.exam-studio.workers.dev` |
| **Application privacy policy link** | `https://exam-studio.exam-studio.workers.dev/privacy` |
| **Application terms of service link** | `https://exam-studio.exam-studio.workers.dev/terms` |
| **Support / Issues link** | `https://github.com/yuhmad/Exam-Studio/issues` |
| **Authorized JavaScript origin (Production)** | `https://exam-studio.exam-studio.workers.dev` |
| **Authorized redirect URI (Production)** | `https://exam-studio.exam-studio.workers.dev/api/auth/google/callback` |
| **App logo** | **Để trống (không upload logo tùy chỉnh)** khi dùng `workers.dev` để tránh kích hoạt Brand Verification |
| **Authorized domains** | Xem lưu ý `workers.dev` PSL ngay bên dưới *(tên miền chia sẻ do Cloudflare sở hữu)* |

### 3 hướng đi hợp lệ liên quan đến `workers.dev` (Public Suffix List — PSL)

Vì `workers.dev` nằm trong **Public Suffix List (PSL)**, Google OAuth Consent Screen / Google Search Console thường **không thể** hoàn tất xác minh quyền sở hữu miền (domain-ownership verification) cho subdomain `*.workers.dev` khi Brand Verification bị kích hoạt. Hãy chọn 1 trong 3 hướng hợp lệ sau *(không có dịch vụ trả phí nào bị bật tự động)*:

1. **Mặc định — Thử chuyển `In production` ngay trên `workers.dev` (`$0/tháng`):** Giữ đúng 3 scope `openid`, `email`, `profile`, **không upload logo tùy chỉnh**, điền đủ 3 URL Homepage / `/privacy` / `/terms` ở bảng trên, rồi chuyển **Publishing status** từ `Testing` sang **`In production`**.
   - *Ghi chú xác minh URL-prefix:* Nếu Google Search Console có đề xuất phương án xác minh **URL-prefix bằng thẻ HTML `<meta name="google-site-verification" content="...">`**, bạn có thể gửi thẻ `<meta>` đó *(không phải secret)* để agent chèn vào `index.html` và cập nhật lại build.
2. **Lựa chọn A — Gắn Custom Domain (nếu Google chặn xác minh `workers.dev` hoặc bạn muốn thêm logo tùy chỉnh):** Kết nối một tên miền riêng thuộc sở hữu của bạn vào Cloudflare Worker *(Cloudflare DNS hosting miễn phí; chỉ phát sinh phí mua tên miền tại nhà đăng ký bên ngoài)*, xác minh sở hữu miền qua bản ghi **DNS TXT** trên Google Search Console, rồi thêm origin mới và `<custom-origin>/api/auth/google/callback` vào OAuth 2.0 Web Client.
3. **Lựa chọn B — Giữ cứng `$0/tháng` trên `workers.dev`:** Nếu Google yêu cầu xác minh miền mà chưa gắn custom domain, giữ nguyên **Publishing status = `Testing`** (tối đa **100** tài khoản `Test users` thêm thủ công — hạn 7 ngày refresh token của Google không ảnh hưởng phiên Exam Studio vì phiên lưu trong D1 14 ngày / 7 ngày idle).

*(Chi tiết kỹ thuật xem tại [`AUTHENTICATION-REPORT.md`](./AUTHENTICATION-REPORT.md) §5.1.)*

---

## 2. Checklist kiểm thử thủ công sau khi Production deploy

Thực hiện trực tiếp trên **`https://exam-studio.exam-studio.workers.dev`** *(không chia sẻ mật khẩu/2FA hay cookie với agent)*:

- [ ] **1. Đăng nhập Google tương tác trên Production:** Mở `https://exam-studio.exam-studio.workers.dev`, nhấn đăng nhập bằng tài khoản Google và xác nhận quay lại trang ở trạng thái đã đăng nhập, không báo lỗi.
- [ ] **2. Gộp tiến độ cục bộ v1.1.0 (nếu có):** Nếu trình duyệt đã lưu sẵn tiến độ v1.1.0 ở chế độ Khách, xác nhận hộp thoại hợp nhất hiển thị đúng số liệu và giữ trọn dữ liệu học tập.
- [ ] **3. Kiểm tra tài khoản ngoài `Test users` (nếu đã chuyển `In production`):** Thử đăng nhập bằng **1 tài khoản Google không nằm trong danh sách `Test users`** để xác nhận Public Google Login hoạt động.
- [ ] **4. Đồng bộ hai chiều trên thiết bị thật (iPhone Safari ↔ MacBook):** Đăng nhập cùng một tài khoản Google trên cả MacBook và iPhone Safari (hoặc Android Chrome); trả lời & kiểm tra 1 câu hỏi trên điện thoại, đợi ~5 giây (hoặc bấm **`Đồng bộ ngay`**), xác nhận MacBook nhận đúng tiến độ; thử **Đăng xuất → Đăng nhập lại** xác nhận khôi phục đầy đủ, không trùng lặp bộ đếm.
- [ ] **5. Kiểm tra pháp lý & PDF Viewer trên mobile:** Mở `/privacy`, `/terms`, và 1 tài liệu trong **Đề thi thật / Học liệu** (139 PDF chuẩn trực tuyến); xác nhận hiển thị rõ trên mobile, không tràn ngang hay khóa cuộn.

> **Cô lập Preview vs Production:** `exam-studio-sync-preview.exam-studio.workers.dev` và `exam-studio.exam-studio.workers.dev` là **hai origin trình duyệt & hai database D1 hoàn toàn tách biệt** (`exam-studio-sync-preview-db` vs `exam-studio-sync-db`). Nếu cần mang tiến độ thử nghiệm từ Preview sang Production, thực hiện xuất/nhập JSON thủ công (chế độ **`Gộp`**) theo [`MAINTENANCE-GUIDE.md`](./MAINTENANCE-GUIDE.md) (Mục 4).

---

## 3. Lưu ý ngưỡng Cloudflare Free Tier (giữ cứng `$0/tháng`)

Theo kết quả đo thực tế tại [`FREE-TIER-CAPACITY-REPORT.md`](./FREE-TIER-CAPACITY-REPORT.md):

- **Nút cổ chai đầu tiên:** **`D1 rows written / day` = `100,000` rows/ngày** (reset hằng ngày lúc `00:00 UTC` = **`07:00 +07` giờ Việt Nam**), tương đương ước tính **`~63` DAU ôn đậm / `~90` DAU ôn vừa / `~226` DAU ôn nhẹ**.
- Nếu chạm trần, việc học offline trên IndexedDB và **139 PDF tĩnh** (unmetered Workers Static Assets) vẫn chạy bình thường; thay đổi được giữ an toàn trong `_syncOutbox` và tự đồng bộ lại sau `07:00 +07`.
- Theo dõi ngưỡng `70% / 85% / 95% / 100%` tại [`QUOTA-MONITORING-GUIDE.md`](./QUOTA-MONITORING-GUIDE.md) — giữ cứng **`$0/tháng`**, không tự bật gói trả phí.
