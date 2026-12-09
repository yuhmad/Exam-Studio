# Production Release Plan — Exam Studio v1.2.0 (Cloud Sync Edition)

- **Ngày lập kế hoạch:** 2026-12-09
- **Nhánh nguồn:** `feature/cloud-sync` (mốc xác minh preview: commit `d741da4`)
- **Nhánh đích:** `main` (tag phát hành dự kiến: `v1.2.0`)
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)` — **100% Free Tier ($0/tháng)** (`2/10` D1 databases), không bật billing/thẻ.
- **Production Worker:** `exam-studio` (`https://exam-studio.exam-studio.workers.dev`, `wrangler.jsonc`)
- **Production D1 Database (đã khởi tạo `2026-12-09`, trống & cô lập hoàn toàn khỏi Preview):**
  - Tên DB: **`exam-studio-sync-db`** · binding `DB` · region `APAC` · UUID `586430f9-fa3a-49a6-b1cc-8c5d0916e0b5` *(0 bản ghi, không sao chép dữ liệu preview)*
- **Baseline Production đang chạy (`v1.1.0`):**
  - Git commit: `d162be605ee2da094d39ca589c7f7278fdc03287` (tag `v1.1.0`)
  - Deployment / Version ID: **`c923e68e-602f-45d4-8341-7c26d7cfd5a5`** (`100%` traffic, `868` served static assets gồm **đúng `139` PDF** đã duyệt công khai theo Option B+)
- **Môi trường Preview cô lập (giữ nguyên tách biệt, KHÔNG dùng chung DB với production):**
  - Preview Worker (`wrangler.preview.jsonc`): `exam-studio-sync-preview` (`https://exam-studio-sync-preview.exam-studio.workers.dev`, Version ID **`697862ff-7e64-4ecb-a231-7c26d7cfd5a5`**)
  - Preview D1 database: `exam-studio-sync-preview-db` (region `APAC`, binding `DB`, UUID `9f838e39-e361-4998-be92-dbe06b1febbe`)

> **CẢNH BÁO CỨNG — KHÔNG DEPLOY THIẾU 139 PDF HOẶC LỘ PII GỐC:**
> 1. Một `git worktree` sạch **không chứa** thư mục bị gitignore `.sanitized-materials/` (`26` bản phái sinh PDF đã redaction) cũng như 3 thư mục tài liệu gốc chỉ đọc (`CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`).
> 2. **BẮT BUỘC** thực hiện bước build & staging production từ **repository chính** (`<main-repo>/`) sau khi merge `feature/cloud-sync` → `main` — tái sử dụng chính xác **139 PDF `APPROVED_PUBLIC`** và **26 bản phái sinh trong `<main-repo>/.sanitized-materials/`**.
> 3. **TUYỆT ĐỐI KHÔNG** sao chép tay PDF chưa redaction từ 3 thư mục tài liệu gốc vào `dist/` hay `public/`.
> 4. **TUYỆT ĐỐI KHÔNG** chạy `wrangler deploy` lên production `exam-studio` nếu `dist/materials/` thiếu dù chỉ 1 trong 139 PDF đã phát hành ở v1.1.0.

---

## 1. Điều kiện tiên quyết (Pre-Release Gates `G-S0` → `G-S8`)

Chỉ bắt đầu quy trình phát hành production khi **tất cả** điều kiện sau đã xanh:

- [ ] Toàn bộ unit test, integration test (`worker-auth`, `worker-sync`, storage/outbox/merge/migration), typecheck (`tsc --noEmit` & `tsc -p tsconfig.worker.json --noEmit`), lint (`npm run lint`), content validation (`npm run validate:content`), và `npm audit` (0 lỗ hổng) đều PASS trên `feature/cloud-sync`.
- [ ] Preview `exam-studio-sync-preview` đã hoàn tất kiểm thử thủ công đa thiết bị 7 bước giữa MacBook và iPhone/Android (xem `docs/v1.2/OWNER-ACTION-REQUIRED.md`, Bước 4).
- [ ] Google Cloud Console OAuth 2.0 Client ID đã khai báo đầy đủ Authorized JavaScript origin và Redirect URI cho production:
  - Origin: `https://exam-studio.exam-studio.workers.dev`
  - Redirect URI: `https://exam-studio.exam-studio.workers.dev/api/auth/google/callback`
  - *(Kiểm tra trạng thái OAuth consent screen: `Testing` chỉ cho tối đa danh sách Test users đăng nhập; muốn sinh viên bên ngoài đăng nhập cần chuyển `In production` theo Bước 1 của `OWNER-ACTION-REQUIRED.md`.)*
- [ ] **Gate `G-S8` (Phê duyệt tường minh từ Product Owner):** Chủ dự án xác nhận rõ bằng văn bản cho phép:
  1. Merge `feature/cloud-sync` → `main` và gắn tag `v1.2.0`.
  2. Push nhánh/tag lên remote (nếu dự án đồng bộ public repo).
  3. Áp dụng `migrations/0001_init.sql --remote` lên Cloudflare D1 production độc lập **`exam-studio-sync-db`** (region `APAC`, UUID `586430f9-fa3a-49a6-b1cc-8c5d0916e0b5` — đã khởi tạo sẵn, hoàn toàn trống).
  4. Triển khai Worker production `exam-studio` thay thế version `c923e68e-602f-45d4-8341-7c26d7cfd5a5`.
- [ ] Ghi nhận không có tệp bí mật, raw email, hay raw 32-char Cloudflare Account ID trong diff merge (`git diff main...feature/cloud-sync`).

---

## 2. Bước 1 — Tạo Checkpoint & Merge `feature/cloud-sync` → `main`

Thực hiện tại thư mục repository chính `<main-repo>/` (nơi lưu sẵn 3 thư mục tài liệu gốc read-only và `<main-repo>/.sanitized-materials/`):

```bash
cd "<main-repo>"

# 1. Xác nhận trạng thái sạch trên baseline v1.1.0 (d162be605ee2da094d39ca589c7f7278fdc03287)
git status
git rev-parse HEAD

# 2. Tạo nhánh & tag preservation checkpoint trước khi merge v1.2.0 (không xóa về sau)
git branch checkpoint/v1.1.0-pre-cloud-sync main
git tag -a checkpoint-v1.1.0-pre-cloud-sync main -m "Baseline v1.1.0 before merging v1.2.0 Cloud Sync"

# 3. Merge feature/cloud-sync (no-ff để dễ audit/revert nếu cần)
git merge --no-ff feature/cloud-sync -m "Release merge: Exam Studio v1.2.0 Cloud Sync Edition"

# 4. Cài đặt đúng lockfile
npm ci
```

*Lưu ý macOS APFS NFD:* Tránh hardcode đường dẫn tuyệt đối có dấu tiếng Việt vào script/manifest; luôn chạy lệnh ngay trong `<main-repo>/`.

---

## 3. Bước 2 — Xác minh Cloudflare D1 Production `exam-studio-sync-db` & Chạy Migration

**Quy tắc cô lập cứng:** Tuyệt đối **không** gắn `exam-studio-sync-preview-db` (UUID `9f838e39-e361-4998-be92-dbe06b1febbe`) vào `wrangler.jsonc` của production. Database production **`exam-studio-sync-db`** (`APAC`, UUID `586430f9-fa3a-49a6-b1cc-8c5d0916e0b5`, tổng `2/10` DB trên Free Tier, trống hoàn toàn) đã được khởi tạo ngày `2026-12-09` và khai báo sẵn trong `wrangler.jsonc`:

```bash
# 1. Xác nhận đang đăng nhập đúng tài khoản S***@icloud.com's Account (...026e)
npx --no-install wrangler whoami

# 2. Xác minh metadata read-only của D1 production đã tồn tại (KHÔNG chạy d1 create trùng)
npx --no-install wrangler d1 info exam-studio-sync-db
```

Đối chiếu block `d1_databases` + `vars` trong `wrangler.jsonc` (tuyệt đối **không** thêm `account_id`, secret hay `PREVIEW_ALLOWED_EMAILS`):

```jsonc
  "d1_databases": [
    {
      "binding": "DB",
      "database_name": "exam-studio-sync-db",
      "database_id": "586430f9-fa3a-49a6-b1cc-8c5d0916e0b5",
      "migrations_dir": "migrations"
    }
  ],
  "vars": {
    "APP_ENV": "production",
    "SESSION_TTL_DAYS": "14",
    "SESSION_IDLE_DAYS": "7",
    "TOMBSTONE_RETENTION_DAYS": "180"
  }
```

*(Tùy chọn soft-launch kín trên production: lưu ý trong `worker/auth.ts`, `isEmailAllowedInPreview()` **chỉ** áp dụng khi `APP_ENV === 'preview'`, nên trên `APP_ENV=production`, giới hạn người dùng thử nghiệm được kiểm soát bằng chế độ `Testing` + `Test users` trên Google OAuth consent screen.)*

### Áp dụng D1 migration (chỉ sau khi được phê duyệt `G-S8`)

```bash
# 1. Kiểm tra danh sách migration chờ áp dụng trên production DB
npx --no-install wrangler d1 migrations list exam-studio-sync-db --remote --config wrangler.jsonc

# 2. Chạy migrations/0001_init.sql lên production DB (tương đương script package.json)
npm run db:migrate:prod

# 3. Xác nhận đủ 8 bảng đã được tạo (users, oauth_states, sessions, user_devices,
#    user_sync_state, sync_records, sync_idempotency, rate_limits)
npx --no-install wrangler d1 execute exam-studio-sync-db --remote --config wrangler.jsonc \
  --command "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_cf_%' ORDER BY name;"
```

---

## 4. Bước 3 — Nạp Production Secrets qua `wrangler secret put`

Chạy trực tiếp trên terminal cục bộ của Product Owner (không lưu vào `.env`, `wrangler.jsonc`, shell history chia sẻ, hay khung chat):

```bash
# Bắt buộc
npx --no-install wrangler secret put GOOGLE_CLIENT_ID --config wrangler.jsonc
npx --no-install wrangler secret put GOOGLE_CLIENT_SECRET --config wrangler.jsonc

# Tùy chọn nhưng khuyến nghị (khóa cứng callback URL production, chống Host poisoning)
# Nhập giá trị: https://exam-studio.exam-studio.workers.dev/api/auth/google/callback
npx --no-install wrangler secret put GOOGLE_REDIRECT_URI --config wrangler.jsonc

# Kiểm tra chỉ tên key (wrangler không bao giờ in giá trị secret)
npx --no-install wrangler secret list --config wrangler.jsonc
```

---

## 5. Bước 4 — Xác minh tài liệu, Build Production & Stage đủ 139 PDF

### 5.1. Xác minh toàn vẹn Manifest & thư mục `.sanitized-materials/`

```bash
# 1. Kiểm tra SHA-256 của PUBLICATION-MANIFEST.json
#    Kỳ vọng CHÍNH XÁC: 247c442cf6211e9eb18e87f1fb18f792dab1bcacb606b5cd05c9751c295be895
shasum -a 256 docs/content/PUBLICATION-MANIFEST.json

# 2. Xác nhận <main-repo>/.sanitized-materials/ và remediation-index.json hiện diện
test -f .sanitized-materials/remediation-index.json && echo "REMEDIATION_INDEX_OK"
find .sanitized-materials -maxdepth 3 -type f -name '*.pdf' | wc -l
# Kỳ vọng: 26 PDF phái sinh đã redaction
```

> **Dừng ngay** nếu SHA-256 của `docs/content/PUBLICATION-MANIFEST.json` lệch khỏi `247c442cf6211e9eb18e87f1fb18f792dab1bcacb606b5cd05c9751c295be895` hoặc thiếu `.sanitized-materials/remediation-index.json` (ví dụ do chạy nhầm trong git worktree thay vì `<main-repo>/`). Không tự ý bỏ qua bước redaction!

### 5.2. Chạy kiểm tra mã nguồn & Build với đúng cờ Production

```bash
# 1. Kiểm tra type, worker type, lint, content schema, unit/integration tests
npm run typecheck
npx --no-install tsc -p tsconfig.worker.json --noEmit
npm run lint
npm run validate:content
npm test

# 2. Build SPA production (GIỮ NGUYÊN CHÍNH XÁC 3 biến môi trường Option B+)
VITE_APP_ENV=production VITE_ENABLE_LOCAL_MATERIALS=false VITE_MATERIALS_BASE_URL="/" npm run build
```

### 5.3. Stage đúng 139 PDF đã duyệt (Dry-Run → Execute) & Kiểm tra Hygiene

```bash
# 1. Dry-run trước để đối chiếu số lượng (kỳ vọng 139 eligible PDFs, 26 từ .sanitized-materials/, 0 lỗi)
node scripts/stage-static-materials.mjs \
  --out-dir dist \
  --remediation-index .sanitized-materials/remediation-index.json \
  --dry-run

# 2. Thực thi staging vào dist/materials/ (KHÔNG ghi vào public/)
node scripts/stage-static-materials.mjs \
  --out-dir dist \
  --remediation-index .sanitized-materials/remediation-index.json \
  --clean \
  --execute \
  --confirm-rights

# 3. Kiểm tra cứng đúng 139 file PDF đã được stage trong dist/materials/
STAGED_PDF_COUNT="$(find dist/materials -type f -name '*.pdf' | wc -l | tr -d ' ')"
echo "STAGED_PDF_COUNT=${STAGED_PDF_COUNT}"
test "${STAGED_PDF_COUNT}" -eq 139 || { echo "ABORT: Expected exactly 139 PDFs!"; exit 1; }

# 4. Chạy gate hygiene fail-closed (kiểm tra SHA-256 từng PDF, chặn raw HOLD_PRIVACY/PII/secrets/forbidden files)
node scripts/check-dist-hygiene.mjs --allow-approved-materials

# 5. Đếm tổng số static asset (đối chiếu baseline v1.1.0 = 868 assets; kiểm tra << 20,000 limit Free Tier)
find dist -type f | wc -l

# 6. Đóng gói dry-run kiểm tra Worker bundle + static asset diff trước khi deploy thật
npm run cf:deploy:dry-run
```

---

## 6. Bước 5 — Deploy Production `exam-studio` & Gắn Tag `v1.2.0`

```bash
# Deploy lên production Worker `exam-studio` (KHÔNG truyền --config wrangler.preview.jsonc)
npx --no-install wrangler deploy --config wrangler.jsonc

# Ghi lại Version ID v1.2.0 mới phát hành vào nhật ký vận hành (so sánh với v1.1.0 c923e68e-602f-45d4-8341-7c26d7cfd5a5)
npx --no-install wrangler deployments list --name exam-studio
```

Sau khi deploy và vượt qua **toàn bộ Gate `G-S9`** ở Mục 7 bên dưới:

```bash
# Commit thay đổi wrangler.jsonc (chứa non-secret prod D1 UUID) nếu chưa commit, rồi gắn annotated tag
git tag -a v1.2.0 -m "Exam Studio v1.2.0 — Cloud Sync Edition"

# Chỉ push khi Product Owner đã phê duyệt rõ
git push origin main v1.2.0
```

---

## 7. Bước 6 — Checklist Xác minh Sau Deploy (`Gate G-S9`)

Chạy ngay trong vòng 5 phút sau `wrangler deploy` trên `PROD="https://exam-studio.exam-studio.workers.dev"`:

### 7.1. Kiểm tra tự động qua `curl` (không lưu/in cookie hay PII)

```bash
PROD="https://exam-studio.exam-studio.workers.dev"

# 1. Health endpoint: HTTP 200, status="ok", appVersion="1.2.0", appEnv="production", dbConnected=true, authConfigured=true
curl -sS -i "$PROD/api/health"

# 2. Unauthenticated session: HTTP 200, authenticated=false, authConfigured=true,
#    Cache-Control chứa no-store & private, Vary chứa Cookie, KHÔNG có X-Robots-Tag: noindex
curl -sS -i "$PROD/api/auth/session"

# 3. Protected sync endpoint fail-closed: HTTP 401 UNAUTHORIZED (JSON)
curl -sS -i "$PROD/api/sync/pull?cursor=0"

# 4. CSRF protection trên mutating endpoint: HTTP 403 CSRF_INVALID (thiếu Origin / X-Exam-Studio-Sync: 1)
curl -sS -i -X POST "$PROD/api/auth/logout"

# 5. Unknown API & path traversal trả JSON 404 NOT_FOUND (KHÔNG trả index.html)
curl -sS -i "$PROD/api/does-not-exist"
curl -sS -i --path-as-is "$PROD/api/../secret" -H "Accept: application/json"

# 6. Unknown /materials/* path trả plain-text 404 (KHÔNG trả index.html)
curl -sS -i -H "Sec-Fetch-Mode: navigate" "$PROD/materials/it3180/nonexistent-00000000.pdf"

# 7. SPA deep-link fallback trả HTTP 200 HTML kèm security headers
curl -sS -I -H "Sec-Fetch-Mode: navigate" -H "Accept: text/html" "$PROD/it3180/practice"

# 8. Xác minh 1 PDF mẫu đã stage cho mỗi môn (lấy objectKey từ docs/evidence/PUBLIC-ASSET-MANIFEST.json)
#    Kỳ vọng: HTTP 200, Content-Type: application/pdf, 5 byte đầu là "%PDF-"
for key in $(node -e "
  const m = JSON.parse(require('fs').readFileSync('docs/evidence/PUBLIC-ASSET-MANIFEST.json','utf8'));
  const seen = new Set();
  for (const a of (m.assets || m.entries || [])) {
    if (!seen.has(a.subjectId)) { seen.add(a.subjectId); console.log(a.objectKey); }
  }
"); do
  code=$(curl -sS -o /tmp/es-pdf-head.bin -w "%{http_code}" "$PROD/$key")
  magic=$(head -c 5 /tmp/es-pdf-head.bin)
  echo "$key -> HTTP=$code magic=$magic"
done
rm -f /tmp/es-pdf-head.bin
```

### 7.2. Kiểm tra thủ công & D1 baseline

- [ ] **Chế độ Khách (Incognito):** Mở `$PROD`, làm thử 1 câu hỏi `IT3190`, kiểm tra DevTools Console = `0` errors, Network = `0` failed asset `404`s. Xác nhận mở được ít nhất 1 đề gốc PDF trực tuyến (xác nhận 139 PDF hoạt động).
- [ ] **Đăng nhập Google & Sync thật:** Đăng nhập bằng tài khoản Google trên trình duyệt chính → verify cookie `__Host-es_session` có đủ cờ `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/` (không lộ token trong `localStorage`/`sessionStorage`). Chấm 1 câu, đợi đồng bộ, kiểm tra trên thiết bị thứ 2 (hoặc profile thứ 2) nhận đúng dữ liệu, sau đó thử đăng xuất.
- [ ] **Cô lập Preview:** Kiểm tra `https://exam-studio-sync-preview.exam-studio.workers.dev/api/health` (Version `697862ff-7e64-4ecb-a231-7c26d7cfd5a5`) vẫn hoạt động độc lập với `appEnv: "preview"` và dữ liệu tài khoản test trên preview **không** xuất hiện trên production (`exam-studio-sync-db` bắt đầu sạch từ `0` users). *(Nếu chính Chủ dự án muốn chuyển tiến độ thử nghiệm từ Preview sang Production, làm theo quy trình xuất/nhập thủ công tại `docs/v1.2/MAINTENANCE-GUIDE.md` §4.)*
- [ ] **Theo dõi 24 giờ đầu trên Cloudflare Dashboard (`S***@icloud.com's Account (...026e)`) — xem chi tiết ngưỡng tại `docs/v1.2/QUOTA-MONITORING-GUIDE.md` & `docs/v1.2/FREE-TIER-CAPACITY-REPORT.md`:**
  - Workers requests `<< 100,000/ngày`, error rate (5xx) `= 0%`, CPU time p99 `< 10 ms`.
  - D1 `exam-studio-sync-db` (`586430f9-fa3a-49a6-b1cc-8c5d0916e0b5`): rows written `<< 100,000/ngày`, rows read `<< 5,000,000/ngày`, storage `<< 500 MB`.
- [ ] **Nếu bất kỳ hạng mục `G-S9` nào thất bại:** Chuyển ngay sang `docs/v1.2/ROLLBACK-RUNBOOK.md`.
