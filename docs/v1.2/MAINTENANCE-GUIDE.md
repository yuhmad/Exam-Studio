# Hướng dẫn Bảo trì & Vận hành Day-2 (Cloud Sync) — Exam Studio v1.2.0

- **Ngày ban hành:** 2026-12-09
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)` (100% Free Tier `$0/tháng`, `2/10` D1 databases)
- **Phạm vi tài liệu này:** Vận hành **Cloud Sync v1.2.0** (D1 migrations, sao lưu/export D1, xoay `GOOGLE_CLIENT_SECRET`, thu hồi phiên, cô lập Preview vs Production, chuyển tiến độ thủ công Preview → Production, và dọn dẹp môi trường preview).
- **Tài liệu liên quan (không lặp lại tại đây):**
  - Cập nhật content packs, thêm/redact PDF gốc, single-material takedown (139 PDF Option B+): xem [`docs/deployment/MAINTENANCE-GUIDE.md`](../deployment/MAINTENANCE-GUIDE.md).
  - Quy trình phát hành lần đầu `v1.2.0` lên Production: xem [`docs/v1.2/PRODUCTION-RELEASE-PLAN.md`](./PRODUCTION-RELEASE-PLAN.md).
  - Rollback khẩn cấp & tắt Google login kill-switch: xem [`docs/v1.2/ROLLBACK-RUNBOOK.md`](./ROLLBACK-RUNBOOK.md).
  - Giám sát hạn mức Free Tier (`70% / 85% / 95% / 100%`): xem [`docs/v1.2/QUOTA-MONITORING-GUIDE.md`](./QUOTA-MONITORING-GUIDE.md).

---

## 1. Bản đồ môi trường & Nguyên tắc cô lập Preview vs Production

| Thuộc tính | **Production** (`main`) | **Preview** (`feature/cloud-sync`) |
| --- | --- | --- |
| File cấu hình Wrangler | `wrangler.jsonc` *(mặc định)* | `wrangler.preview.jsonc` *(bắt buộc truyền `--config`)* |
| Worker name | `exam-studio` | `exam-studio-sync-preview` |
| Public URL / Origin | `https://exam-studio.exam-studio.workers.dev` | `https://exam-studio-sync-preview.exam-studio.workers.dev` |
| `APP_ENV` | `production` | `preview` *(tự gắn `X-Robots-Tag: noindex, nofollow`)* |
| D1 Database (`binding: DB`) | **`exam-studio-sync-db`** (`APAC`) | **`exam-studio-sync-preview-db`** (`APAC`) |
| D1 UUID *(non-secret)* | `586430f9-fa3a-49a6-b1cc-8c5d0916e0b5` | `9f838e39-e361-4998-be92-dbe06b1febbe` |
| Mốc tham chiếu | Baseline v1.1.0: `c923e68e-602f-45d4-8341-7c26d7cfd5a5` | Preview v1.2.0: `697862ff-7e64-4ecb-a231-7c26d7cfd5a5` (commit `d741da4`) |
| Kiểm soát đăng nhập | `GOOGLE_CLIENT_ID` + `GOOGLE_CLIENT_SECRET` *(+ chế độ consent screen)* | `GOOGLE_CLIENT_ID` + `GOOGLE_CLIENT_SECRET` + tùy chọn `PREVIEW_ALLOWED_EMAILS` |

### 4 quy tắc cô lập cứng
1. **Không bao giờ nối chéo D1:** `wrangler.jsonc` chỉ trỏ tới `exam-studio-sync-db`; `wrangler.preview.jsonc` chỉ trỏ tới `exam-studio-sync-preview-db`. Không tự động sao chép dữ liệu giữa hai database.
2. **Luôn chỉ định rõ `--config`:** Mọi lệnh kiểm thử/preview phải mang `--config wrangler.preview.jsonc`. Chỉ chạy lệnh mặc định (`wrangler.jsonc`) khi thực sự thao tác trên Production.
3. **Production build/deploy phải chạy từ `<main-repo>/`:** Một `git worktree` mới không có thư mục gitignore `.sanitized-materials/` (26 PDF đã redact) và 3 thư mục tài liệu gốc chỉ đọc — tuyệt đối không deploy Production nếu thiếu đủ `139` PDF đã duyệt.
4. **Không lộ secrets/PII:** Không lưu token, `GOOGLE_CLIENT_SECRET`, raw 32-char Cloudflare Account ID, file `.sql` export D1, hay danh sách email cá nhân trong Git, docs, chat hoặc log.

---

## 2. Xác thực phiên Wrangler

```bash
# Kiểm tra đang ở đúng tài khoản S***@icloud.com's Account (...026e)
npx --no-install wrangler whoami

# Đăng nhập lại nếu phiên OAuth của Wrangler hết hạn
npx --no-install wrangler login
```

---

## 3. Các tác vụ vận hành Day-2

### 3.1. Chạy Cloudflare D1 Migrations (Additive-Only)

Các script đã khai báo sẵn trong `package.json`:

```bash
# 1. Thử nghiệm cục bộ trước (áp dụng vào local preview SQLite state của wrangler)
npm run db:migrate:local

# 2. Xem danh sách migration chờ áp dụng trên Preview / Production (read-only)
npx --no-install wrangler d1 migrations list exam-studio-sync-preview-db --remote --config wrangler.preview.jsonc
npx --no-install wrangler d1 migrations list exam-studio-sync-db --remote --config wrangler.jsonc

# 3. Áp dụng lên Preview TRƯỚC và kiểm thử xong mới chạy Production
npm run db:migrate:preview

# 4. Áp dụng lên Production (chỉ sau khi Preview xanh & đã export snapshot dự phòng ở §3.2)
npm run db:migrate:prod
```

*Quy tắc bắt buộc khi viết `migrations/000N_<slug>.sql` mới:*
- Luôn dùng DDL **additive-only** (`CREATE TABLE IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`, `ALTER TABLE ... ADD COLUMN` nullable hoặc có `DEFAULT`) để không làm vỡ phiên bản Worker đang chạy trong khoảnh khắc rollout hay khi cần rollback.
- Không `DROP TABLE`, không `DROP COLUMN` đang dùng, không đổi kiểu khóa chính `PRIMARY KEY`, và **không** sửa lại file `0001_init.sql` đã áp dụng.

### 3.2. Sao lưu (Export) snapshot D1 ra ngoài repository Git

Luôn lưu file export trong `/tmp/` (hoặc thư mục sao lưu được mã hóa nằm **ngoài** `<main-repo>/`), giới hạn quyền đọc `0600`, **không bao giờ commit vào Git**, và xóa an toàn sau khi hoàn tất:

```bash
# Export toàn bộ Production D1 (schema + data)
BACKUP_FILE="/tmp/exam-studio-sync-db-$(date +%Y%m%d-%H%M%S).sql"
npx --no-install wrangler d1 export exam-studio-sync-db --remote --config wrangler.jsonc --output="${BACKUP_FILE}"
chmod 600 "${BACKUP_FILE}"
ls -lh "${BACKUP_FILE}"

# Khi cần export riêng Preview D1
npx --no-install wrangler d1 export exam-studio-sync-preview-db --remote --config wrangler.preview.jsonc \
  --output="/tmp/exam-studio-sync-preview-db-$(date +%Y%m%d-%H%M%S).sql"

# Xóa bản tạm sau khi lưu trữ xong (tránh tồn đọng PII trong /tmp)
rm -f "${BACKUP_FILE}"
```

### 3.3. Xoay `GOOGLE_CLIENT_SECRET` không gián đoạn (Zero-Downtime Rotation)

Google Cloud Console hỗ trợ giữ đồng thời **2 client secrets** trong cửa sổ chuyển tiếp, giúp không làm lỗi sinh viên đang nhấn đăng nhập:

1. Mở **Google Cloud Console → Google Auth Platform → Clients** *(hoặc `APIs & Services → Credentials`)* → chọn OAuth 2.0 Client ID của **Exam Studio**.
2. Nhấn **`Add secret`** để tạo `client_secret` mới (giữ nguyên secret cũ ở trạng thái hoạt động trong vài phút).
3. Nạp secret mới trực tiếp qua terminal (không dán vào chat/log):
   ```bash
   # Preview (thử trước nếu dùng chung OAuth Client ID)
   npx --no-install wrangler secret put GOOGLE_CLIENT_SECRET --config wrangler.preview.jsonc

   # Production
   npx --no-install wrangler secret put GOOGLE_CLIENT_SECRET --config wrangler.jsonc
   ```
4. Đợi ~30 giây, mở cửa sổ ẩn danh và đăng nhập thử 1 lần bằng Google để xác nhận secret mới hoạt động.
5. Quay lại Google Cloud Console → **`Disable`** (kiểm tra thêm vài phút) rồi **`Delete`** `client_secret` cũ.
6. **Chỉ khi xoay do nghi ngờ lộ secret:** thu hồi ngay toàn bộ phiên hiện hành theo §3.4 bên dưới.

### 3.4. Kiểm tra danh sách Secrets & Thu hồi phiên khẩn cấp

```bash
# Chỉ liệt kê TÊN biến secret (Wrangler không bao giờ in giá trị)
npx --no-install wrangler secret list --config wrangler.jsonc
npx --no-install wrangler secret list --config wrangler.preview.jsonc
```

Thu hồi phiên khẩn cấp trên `exam-studio-sync-db` *(khớp tên bảng trong `migrations/0001_init.sql`; đổi tên DB + `--config wrangler.preview.jsonc` nếu áp dụng cho Preview)*:

```bash
# 1. Xóa toàn bộ phiên cookie đang sống & thử thách OIDC PKCE đang mở (0 ảnh hưởng dữ liệu học tập)
npx --no-install wrangler d1 execute exam-studio-sync-db --remote --config wrangler.jsonc \
  --command "DELETE FROM sessions; DELETE FROM oauth_states;"

# 2. Hoặc chỉ thu hồi phiên của 1 tài khoản cụ thể theo user_id nội bộ (UUID)
npx --no-install wrangler d1 execute exam-studio-sync-db --remote --config wrangler.jsonc \
  --command "DELETE FROM sessions WHERE user_id = '<USER_UUID>';"
```

### 3.5. Kiểm tra sức khỏe D1 read-only & Dọn bảng kỹ thuật hết hạn (chỉ khi cần)

```bash
# Metadata dung lượng DB (0 SQL row reads)
npx --no-install wrangler d1 info exam-studio-sync-db

# Đếm tổng bản ghi (chỉ số lượng tổng hợp, tuyệt đối không SELECT email/payload_json)
npx --no-install wrangler d1 execute exam-studio-sync-db --remote --config wrangler.jsonc \
  --command "SELECT (SELECT COUNT(*) FROM users) AS users_cnt, (SELECT COUNT(*) FROM sessions) AS sessions_cnt, (SELECT COUNT(*) FROM sync_records WHERE deleted=0) AS active_cnt, (SELECT COUNT(*) FROM sync_records WHERE deleted=1) AS tombstones_cnt, (SELECT COUNT(*) FROM sync_idempotency) AS idemp_cnt, (SELECT COUNT(*) FROM rate_limits) AS rl_cnt;"
```

Nếu dung lượng vượt mốc `85%` (`425 MB` — xem `QUOTA-MONITORING-GUIDE.md` §4), chỉ được dọn các hàng **kỹ thuật đã hết hạn** (chưa từng ảnh hưởng dữ liệu học tập hay tombstone `< 180` ngày):

```bash
NOW_MS="$(node -e 'console.log(Date.now())')"
SEVEN_DAYS_AGO_MS="$((NOW_MS - 7 * 86400 * 1000))"

# Dọn oauth_states hết hạn, sessions hết hạn/idle, và sync_idempotency quá 7 ngày (theo từng lô an toàn)
npx --no-install wrangler d1 execute exam-studio-sync-db --remote --config wrangler.jsonc \
  --command "DELETE FROM oauth_states WHERE expires_at_ms < ${NOW_MS}; DELETE FROM sessions WHERE expires_at_ms < ${NOW_MS} OR idle_expires_at_ms < ${NOW_MS}; DELETE FROM sync_idempotency WHERE rowid IN (SELECT rowid FROM sync_idempotency WHERE created_at_ms < ${SEVEN_DAYS_AGO_MS} LIMIT 2000); DELETE FROM rate_limits WHERE window_start_ms < $((NOW_MS - 86400 * 1000));"
```

*(Để debug sự cố live 5xx tạm thời, chạy `npx --no-install wrangler tail --status error` trong thời gian ngắn; Worker đã chặn không ghi raw cookie, token, email hay `payload_json` ra log.)*

---

## 4. Hướng dẫn chuyển tiến độ thủ công: Preview → Production

### Vì sao KHÔNG tự động chuyển dữ liệu từ Preview sang Production?
- **`https://exam-studio-sync-preview.exam-studio.workers.dev`** và **`https://exam-studio.exam-studio.workers.dev`** là **hai origin trình duyệt hoàn toàn khác nhau** (Same-Origin Policy cô lập hoàn toàn IndexedDB và cookie `__Host-es_session`) và gắn với **hai database D1 độc lập** (`exam-studio-sync-preview-db` vs `exam-studio-sync-db`).
- Dự án **chủ đích không tự động copy** bảng dữ liệu preview sang production nhằm giữ `exam-studio-sync-db` sạch dữ liệu thử nghiệm và tránh trộn nhầm dữ liệu kiểm thử với dữ liệu học tập thật.

### Các bước chuyển thủ công an toàn (do chính người dùng xác nhận)

1. **Bước 1 — Đồng bộ & Xuất sao lưu trên Preview:**
   - Mở `https://exam-studio-sync-preview.exam-studio.workers.dev` bằng trình duyệt đang đăng nhập tài khoản chứa tiến độ muốn giữ lại.
   - Bấm **`Đồng bộ ngay`** (nếu có nhiều thiết bị test) để đảm bảo máy hiện tại đang có bản mới nhất.
   - Vào **Cài đặt (`Settings`) → Sao lưu & Khôi phục → `Xuất sao lưu JSON`**.
   - Lưu file `exam-studio-backup-*.json` về máy (định dạng `schemaVersion: 1`, chứa toàn bộ 12 bảng học tập và `customPdfsMeta`).
2. **Bước 2 — Đăng nhập trên Production:**
   - Mở `https://exam-studio.exam-studio.workers.dev`.
   - Nhấn **`Đăng nhập với Google`** bằng tài khoản của bạn. *(Nếu trình duyệt này đã có sẵn tiến độ v1.1.0 ở chế độ Khách trên Production, hoàn tất hộp thoại hợp nhất/chọn giữ dữ liệu Khách trước khi nhập thêm file Preview.)*
3. **Bước 3 — Nhập sao lưu ở chế độ `Gộp` (`Merge`):**
   - Vào **Cài đặt (`Settings`) → Sao lưu & Khôi phục → `Nhập sao lưu JSON`**, chọn file `exam-studio-backup-*.json` vừa tải ở Bước 1.
   - Kiểm tra bảng xem trước số lượng bản ghi theo môn (`IT3190`, `IT3180`, `IT3120`).
   - **Chọn chế độ `Gộp` (`Merge`)** *(khuyến nghị — tránh dùng `Thay thế` nếu tài khoản Production đã có sẵn tiến độ v1.1.0 hoặc lịch sử thi thử khác)* rồi bấm xác nhận.
4. **Bước 4 — Đẩy lên Cloud Production & Kiểm chứng:**
   - Nhấn **`Đồng bộ ngay`** và đợi trạng thái chuyển sang đã đồng bộ hoàn tất (không còn mục chờ đẩy).
   - Mở thiết bị thứ hai trên `https://exam-studio.exam-studio.workers.dev`, đăng nhập cùng tài khoản Google và xác nhận tiến độ, điểm đề thi thử, bookmark và sổ lỗi sai đã hiển thị khớp.
5. **Bước 5 — Lưu ý về PDF cá nhân (`customPdfs`) & Xóa file tạm:**
   - File PDF cá nhân lưu cục bộ (`localOnly: true`) không bao giờ được nhúng trong JSON sao lưu hay đồng bộ qua đám mây; nếu trước đó bạn có tự nạp PDF riêng ở Preview, hãy nạp lại các file đó trong mục **Học liệu** trên Production (139 PDF chuẩn của 3 môn đã sẵn có trực tuyến).
   - Xóa hoặc cất file `exam-studio-backup-*.json` ở nơi riêng tư.

---

## 5. Quản lý, Khóa kín hoặc Dọn dẹp môi trường `exam-studio-sync-preview`

Sau khi Production `v1.2.0` đã vận hành ổn định, Chủ dự án có 3 lựa chọn (thực hiện tùy nhu cầu):

- **Lựa chọn 1 — Giữ làm môi trường staging kín (khuyến nghị):**
  Ghim danh sách email được phép đăng nhập để người lạ không tạo phiên hay tiêu thụ chung quota D1 của account:
  ```bash
  npx --no-install wrangler secret put PREVIEW_ALLOWED_EMAILS --config wrangler.preview.jsonc
  ```
- **Lựa chọn 2 — Tạm đóng đăng nhập Google trên Preview (giữ URL & DB nguyên vẹn):**
  ```bash
  npx --no-install wrangler secret delete GOOGLE_CLIENT_ID --config wrangler.preview.jsonc
  npx --no-install wrangler secret delete GOOGLE_CLIENT_SECRET --config wrangler.preview.jsonc
  ```
- **Lựa chọn 3 — Gỡ bỏ hoàn toàn Preview sau này *(chỉ chạy khi Chủ dự án xác nhận đã hoàn tất mọi thử nghiệm và không cần nhánh preview nữa)*:**
  *(Cảnh báo: thao tác phá hủy **riêng** tài nguyên preview — đối chiếu kỹ đúng tên có hậu tố `-preview` để tuyệt đối không đụng `exam-studio` hay `exam-studio-sync-db`!)*
  ```bash
  # 1. (Tùy chọn) Gỡ bỏ redirect URI preview khỏi Google Cloud Console OAuth Client
  # 2. Xóa Worker preview
  npx --no-install wrangler delete exam-studio-sync-preview --config wrangler.preview.jsonc
  # 3. Xóa D1 preview (giải phóng về 1/10 DBs trên account)
  npx --no-install wrangler d1 delete exam-studio-sync-preview-db
  ```
  - Lưu ý giữ nguyên Production: `exam-studio` và `exam-studio-sync-db` (`586430f9-fa3a-49a6-b1cc-8c5d0916e0b5`) hoàn toàn độc lập và không bị ảnh hưởng.
