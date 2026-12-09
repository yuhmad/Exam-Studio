# Thao tác còn lại của Chủ dự án (Production Release Gate) — Exam Studio v1.2.0

- **Ngày cập nhật:** 2026-12-09
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)` — **100% Free Tier (`$0/tháng`)**
- **Production URL:** `https://exam-studio.exam-studio.workers.dev` *(Worker `exam-studio`, hiện vẫn chạy nguyên bản v1.1.0 `c923e68e-602f-45d4-8341-7c26d7cfd5a5` cho tới khi deploy)*

> **Nguyên tắc bảo mật:** **TUYỆT ĐỐI KHÔNG** dán `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, mật khẩu Google, mã 2FA/OTP, hay session cookie vào khung chat, file Git hoặc log.

---

## Đã hoàn tất (không cần làm lại)

- [x] **Preview Google Login đã xác minh thực tế (live):** `https://exam-studio-sync-preview.exam-studio.workers.dev` (Version ID `697862ff-7e64-4ecb-a231-7c26d7cfd5a5`).
- [x] **Production D1 đã khởi tạo & chạy migration sạch:** **`exam-studio-sync-db`** · region `APAC` · binding `DB` · UUID `586430f9-fa3a-49a6-b1cc-8c5d0916e0b5` (`migrations/0001_init.sql`, `16` commands, `1.56 ms`, **trống hoàn toàn & cô lập tuyệt đối** khỏi `exam-studio-sync-preview-db`).
- [x] **Benchmark hạn mức & bảo vệ quota đã sẵn sàng:** [`FREE-TIER-CAPACITY-REPORT.md`](./FREE-TIER-CAPACITY-REPORT.md), bộ test `quota-protection.test.ts`, [`QUOTA-MONITORING-GUIDE.md`](./QUOTA-MONITORING-GUIDE.md), và [`MAINTENANCE-GUIDE.md`](./MAINTENANCE-GUIDE.md).

---

## 3 thao tác còn lại + 1 lưu ý vận hành (thực hiện trong 1 lượt)

### 1. Nạp 2 Google OAuth secrets vào Production Worker `exam-studio`

- **KHÔNG** truyền `--config wrangler.preview.jsonc` (đích lần này là Production Worker `exam-studio`).
- **Dùng lại OAuth 2.0 Client hiện tại** (KHÔNG tạo lại Client mới và KHÔNG xoay/đổi `Client Secret` để tránh làm gián đoạn Preview).
- **An toàn trước khi deploy:** Worker `exam-studio` vẫn đang phục vụ nguyên bản **v1.1.0** (`c923e68e-602f-45d4-8341-7c26d7cfd5a5`) cho tới khi chạy lệnh deploy chính thức, nên nạp secret trước giúp chuẩn bị kích hoạt **không gián đoạn (zero-downtime)**.

Chạy đoạn script macOS **`zsh`** sau trực tiếp tại terminal trong `<worktree>` (tắt lưu history cho phiên hiện tại, ẩn ký tự secret bằng `read -rs`, kiểm tra format `GOOGLE_CLIENT_ID` & chống dính khoảng trắng/xuống dòng bằng `printf '%s'`):

```zsh
setopt NO_HIST_SAVE_NO_DUPS HIST_IGNORE_SPACE
unset HISTFILE

printf 'Dán GOOGLE_CLIENT_ID: '
IFS= read -r GOOGLE_CLIENT_ID
GOOGLE_CLIENT_ID="${GOOGLE_CLIENT_ID//$'\r'/}"
if [[ ! "$GOOGLE_CLIENT_ID" =~ ^[0-9]+-[a-zA-Z0-9-]+\.apps\.googleusercontent\.com$ ]]; then
  echo "LỖI: GOOGLE_CLIENT_ID sai định dạng hoặc dính khoảng trắng. Đã hủy!"
  unset GOOGLE_CLIENT_ID
else
  printf 'Dán GOOGLE_CLIENT_SECRET (sẽ ẩn ký tự): '
  IFS= read -rs GOOGLE_CLIENT_SECRET
  printf '\n'
  GOOGLE_CLIENT_SECRET="${GOOGLE_CLIENT_SECRET//$'\r'/}"
  if [[ -z "$GOOGLE_CLIENT_SECRET" || "$GOOGLE_CLIENT_SECRET" =~ [[:space:]] ]]; then
    echo "LỖI: GOOGLE_CLIENT_SECRET rỗng hoặc chứa khoảng trắng. Đã hủy!"
  else
    printf '%s' "$GOOGLE_CLIENT_ID" | npx wrangler secret put GOOGLE_CLIENT_ID --name exam-studio
    printf '%s' "$GOOGLE_CLIENT_SECRET" | npx wrangler secret put GOOGLE_CLIENT_SECRET --name exam-studio
  fi
  unset GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET
fi

# Xác minh chỉ tên secret (Wrangler KHÔNG in giá trị)
npx wrangler secret list --name exam-studio
```

---

### 2. Kiểm tra & công khai Google OAuth Consent Screen (Wave R5 — Public Google Login)

Mở **Google Cloud Console → Google Auth Platform** *(hoặc `APIs & Services → OAuth consent screen & Credentials`)* trên đúng project hiện tại và xác nhận:

- [ ] **Audience / User Type:** **`External`**.
- [ ] **Authorized JavaScript origin** (trên OAuth 2.0 Web Client ID) đã có chính xác:
  `https://exam-studio.exam-studio.workers.dev`
- [ ] **Authorized redirect URI** đã có chính xác:
  `https://exam-studio.exam-studio.workers.dev/api/auth/google/callback`
- [ ] **Scopes (Data Access):** **CHỈ** gồm đúng 3 **non-sensitive scopes**: `openid`, `email`, `profile` (**không** cần CASA audit; không thêm Gmail/Drive/Calendar).
- [ ] **Privacy Policy URL:** `https://exam-studio.exam-studio.workers.dev/settings` *(dẫn trực tiếp tới mục `#account-privacy`)*.
- [ ] **Support / Issues link:** `https://github.com/yuhmad/Exam-Studio/issues`.
- [ ] **Lưu ý Branding (Logo):** Nếu upload **logo tùy chỉnh**, Google có thể yêu cầu **Brand Verification** qua Google Search Console. Vì khó xác minh quyền sở hữu trực tiếp trên subdomain `workers.dev`, **xuất bản không dùng logo tùy chỉnh** là cách gọn và nhanh nhất.
- [ ] **Publishing status:** Chuyển từ **`Testing`** *(giới hạn tối đa 100 test users)* sang **`In production`** để sinh viên ngoài danh sách Test users có thể tự đăng nhập.

---

### 3. Kiểm thử tay sau khi Production deploy (5 bước trên thiết bị thật)

Thực hiện giữa **MacBook** và **iPhone Safari / Android Chrome** trên `https://exam-studio.exam-studio.workers.dev` sau khi Production deploy hoàn tất:

- [ ] **1. Đăng nhập Google:** Mở `https://exam-studio.exam-studio.workers.dev` trên cả hai thiết bị và đăng nhập cùng tài khoản Google (thử thêm 1 tài khoản ngoài danh sách `Test users` nếu đã chuyển `In production`).
- [ ] **2. Gộp tiến độ Khách v1.1.0 (nếu có):** Nếu trình duyệt đã lưu sẵn tiến độ v1.1.0 ở chế độ Khách, xác nhận hộp thoại hợp nhất hiển thị đúng số lượng và giữ trọn dữ liệu.
- [ ] **3. Đồng bộ hai chiều:** Làm và kiểm tra **1 câu hỏi trên điện thoại**, đợi ~5 giây (hoặc bấm **`Đồng bộ ngay`**), rồi xác nhận **MacBook** nhận đúng tiến độ vừa làm.
- [ ] **4. Đăng xuất & đăng nhập lại:** Thực hiện **Đăng xuất** rồi **Đăng nhập lại** bằng cùng tài khoản Google; xác nhận dữ liệu đám mây khôi phục đầy đủ, không trùng lặp bộ đếm.
- [ ] **5. Đề thi thật PDF Viewer & mobile:** Mở một tài liệu trong **Đề thi thật / Học liệu** (139 PDF chuẩn trực tuyến) và kiểm tra bố cục mobile (không tràn ngang, không khóa cuộn, drawer/modal đóng mượt).

> **Cô lập Preview vs Production:** `exam-studio-sync-preview.exam-studio.workers.dev` và `exam-studio.exam-studio.workers.dev` là **hai origin trình duyệt & hai database D1 hoàn toàn tách biệt** (`exam-studio-sync-preview-db` vs `exam-studio-sync-db`). Nếu bạn muốn chuyển tiến độ thử nghiệm từ Preview sang Production, làm theo quy trình xuất/nhập JSON thủ công (`Gộp`) tại [`docs/v1.2/MAINTENANCE-GUIDE.md`](./MAINTENANCE-GUIDE.md) (Mục 4).

---

### 4. Lưu ý ngưỡng Cloudflare Free Tier (giữ cứng `$0/tháng`)

Theo kết quả đo thực tế trên Wrangler D1 tại [`docs/v1.2/FREE-TIER-CAPACITY-REPORT.md`](./FREE-TIER-CAPACITY-REPORT.md):

- **Nút cổ chai đầu tiên:** **`D1 rows written / day` = `100,000` rows/ngày** (reset hằng ngày lúc `00:00 UTC` = **`07:00 +07` giờ Việt Nam**), tương đương sức chứa ước tính khoảng:
  - **`~63` DAU** ôn đậm (cường độ cao)
  - **`~90` DAU** ôn vừa (mức học điển hình)
  - **`~226` DAU** ôn nhẹ
- **Không mất dữ liệu nếu chạm trần:** Học offline cục bộ trên IndexedDB và 139 PDF tĩnh (unmetered Workers Static Assets) vẫn chạy bình thường; thay đổi được giữ an toàn trong `_syncOutbox` và tự đồng bộ bù sau `07:00 +07`.
- **Chi phí cứng `$0/tháng`:** Không tự động bật gói trả phí (Workers Paid `$5/tháng`, R2, KV). Xem lịch kiểm tra thủ công (`70% / 85% / 95% / 100%`) và cách theo dõi trực tiếp trên Dashboard tại [`docs/v1.2/QUOTA-MONITORING-GUIDE.md`](./QUOTA-MONITORING-GUIDE.md).

---

### Sau khi hoàn tất Bước 1 & Bước 2
Phản hồi xác nhận ngắn trong chat (chỉ ghi `Đã nạp 2 secrets & chuyển OAuth sang In production` — **không** kèm giá trị secret) để tiến hành bước deploy Production `v1.2.0` kèm đủ 139 PDF.
