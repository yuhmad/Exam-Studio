# Hạng mục xác nhận sau phát hành (Post-Launch Closure) — Exam Studio v1.2.0

- **Ngày cập nhật:** `2026-12-09`
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)` — **100% Free Tier (`$0/tháng`)**
- **Production URL:** `https://exam-studio.exam-studio.workers.dev` *(Worker `exam-studio`, Version ID `5b3da42c-1053-4ae9-9798-91326261f137`)*
- **GitHub Release:** `https://github.com/yuhmad/Exam-Studio/releases/tag/v1.2.0`

## Đã hoàn tất

- [x] Production Worker secrets `GOOGLE_CLIENT_ID` và `GOOGLE_CLIENT_SECRET` đã nạp trên `exam-studio`.
- [x] Production D1 `exam-studio-sync-db` (`APAC`, UUID `586430f9-fa3a-49a6-b1cc-8c5d0916e0b5`) đã chạy migration sạch và cô lập khỏi Preview D1.
- [x] Trang pháp lý công khai `/privacy` và `/terms` đang hoạt động live (`HTTP 200` trên `curl`, `cors`, `navigate`, `HEAD`), gắn link trên footer trang chủ, `#account-privacy` và `<noscript>`.
- [x] Google OAuth đã chuyển sang **`In production`** (Product Owner xác nhận `2026-12-09 23:17+07`).
- [x] Đăng nhập Google thật và đồng bộ ban đầu trên production **thành công** (Product Owner xác nhận; D1 ẩn danh: `users = 1`, `sessions = 1`, `devices = 1`, `active_records = 29`, `tombstones = 0`, `oauth_states = 0`, `idempotency_rows = 29`).
- [x] Google Branding Verification được ghi nhận là **`DEFERRED_BY_OWNER`** (do yêu cầu xác minh quyền sở hữu `workers.dev`; giữ nguyên logo/favicon/PWA icons, không mua tên miền riêng, không bật dịch vụ trả phí).
- [x] Merge `feature/cloud-sync` vào `main` (bảo toàn commit `27ebd50` che URL trong `README.md`), giữ tag `v1.1.0` & 4 `checkpoint-*` tags, tạo annotated tag `v1.2.0`, push lên `yuhmad/Exam-Studio` và phát hành GitHub Release `v1.2.0 — Cloud Sync Edition`.

## 2 kiểm thử nhanh còn lại để chốt trạng thái `EXAM_STUDIO_V1_2_PRODUCTION_DEPLOYED_AND_VERIFIED`

1. [ ] **Public Google Login (tài khoản ngoài `Test users` cũ):** Thử đăng nhập tại `https://exam-studio.exam-studio.workers.dev` bằng **1 tài khoản Google chưa từng thêm vào danh sách `Test users`** để xác nhận sinh viên bất kỳ đăng nhập được. *(Không tuyên bố `Public Google Login: PASS` trước khi hoàn tất bước này.)*
2. [ ] **Đồng bộ 2 chiều trên thiết bị thật thứ hai (iPhone Safari / Android ↔ MacBook):** Đăng nhập cùng 1 tài khoản Google trên điện thoại, kiểm tra nhận đủ tiến độ từ máy tính, làm/đánh dấu 1 câu trên điện thoại, xác nhận máy tính nhận lại chính xác, thử đăng xuất/đăng nhập lại và kiểm tra nhanh `/privacy`, `/terms`, PDF Viewer mobile.

## Giới hạn đã chấp nhận & theo dõi vận hành

- **Google Branding Verification (`DEFERRED_BY_OWNER`):** Chưa xác minh thương hiệu với Google do `workers.dev` thuộc Public Suffix List. Nếu muốn xác minh sau này, gắn tên miền riêng sở hữu cá nhân qua Cloudflare DNS (miễn phí DNS hosting) và xác minh DNS TXT trong Google Search Console.
- **Trình duyệt tự động:** Headless WebKit `27.2` trên `macOS 26.0.1` ở trạng thái `BLOCKED_IN_HEADLESS_WEBKIT_ENV`; Edge/Windows ở trạng thái `NOT_AVAILABLE_IN_MACOS_ENV`.
- **Hạn mức Free Tier (`$0/tháng`):** Theo dõi thủ công ngưỡng `70% / 85% / 95%` theo [`QUOTA-MONITORING-GUIDE.md`](./QUOTA-MONITORING-GUIDE.md) (điểm nghẽn đầu tiên: `100,000` D1 rows written/ngày, reset lúc `00:00 UTC` = `07:00 +07`).
