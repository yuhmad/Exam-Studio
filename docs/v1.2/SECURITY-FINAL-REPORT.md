# Final Security Qualification Report — Exam Studio v1.2.0 (Production Release)

- **Ngày chốt báo cáo:** 2026-12-09
- **Trạng thái:** **Supersedes / consolidates `docs/v1.2/SECURITY-REPORT.md`** cho hồ sơ đánh giá phát hành Production v1.2.0.
- **Nhánh / Commit cơ sở:** `feature/cloud-sync` (`d741da4`, `exam-studio-cloud-sync`)
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)`
- **Phạm vi sản phẩm cứng:** 3 học phần cuối kỳ (`it3190`, `it3180`, `it3120`); không chứa CSDL/SQL Lab, không code runner, không thanh toán, không analytics bên thứ ba.
- **Kết luận tổng thể:** **PASS FOR PRODUCTION RELEASE QUALIFICATION — `0` phát hiện P0, `0` phát hiện P1, `0` lỗ hổng `npm audit` (prod & dev), toàn bộ phát hiện P2 ưu tiên từ Wave S7 đã được khắc phục (chỉ còn `Content-Security-Policy` trong `public/_headers:11-13` là tùy chọn hardening sau GA).**

---

## 1. Bảng tổng hợp 12 miền bảo mật

| # | Miền bảo mật | Trạng thái | Tóm tắt kiểm chứng trên nền `d741da4` |
| ---: | --- | :---: | --- |
| 1 | Authentication (Google OIDC + PKCE) | **PASS** | `oauth4webapi@3.8.9` + `jose@6.3.1`, PKCE `S256`, `oauth.validateAuthResponse()` + RFC 9207 `iss` (`worker/auth.ts:599–612, 1290`), `createLocalJWKSet` JSON cache an toàn cho Workers (TTL 10m, cooldown 30s, không chia sẻ in-flight `Promise`, `worker/auth.ts:426–488`), `algorithms: ['RS256']`, `clockTolerance: 30`s (`worker/auth.ts:117, 390`), `email_verified === true`, fail-closed `inspectGoogleAuthConfig()` (`worker/auth.ts:208–237`). |
| 2 | Session handling | **PASS** | Token opaque 32 bytes CSPRNG (`randomBase64Url(32)`), D1 chỉ lưu `SHA-256(token)` trong `sessions.token_hash`; `__Host-es_session` trên HTTPS (`HttpOnly; Secure; SameSite=Lax; Path=/`, không `Domain`), `es_session` chỉ trên HTTP loopback dev; 14d absolute / 7d idle / 24h touch / 50% idle rotation; chống session fixation (xóa token cũ trong cùng `db.batch`); thu hồi tức thời & `?all=1`. |
| 3 | Authorization boundaries | **PASS** | `requireAuthenticatedUser()` gắn trên mọi endpoint sync/account; `userId` lấy duy nhất từ phiên D1 (mọi `userId` giả mạo trong body bị bỏ qua/từ chối); `practice_attempt` (append-only) và `exam_attempt` đã đóng (`submitted`/`expired`) khóa bất biến `is_immutable = 1` ở cả logic TS và điều kiện SQL `WHERE server_rev = ? AND is_immutable = 0`. |
| 4 | Account isolation | **PASS** | Mọi truy vấn D1 sync/account gắn `WHERE user_id = ?`; xóa tài khoản xóa nguyên tử child-before-parent qua `db.batch`; trình duyệt tách IndexedDB `exam_studio_v1` (Khách) vs `exam_studio_acct_<sha256_24('es-user:' + userId)>`; remount `<Routes key={storageNamespace}>` (`src/app/App.tsx:148–151`); `logout('wipe_local')` và `deleteCloudAccount` xóa cả IndexedDB tài khoản lẫn hint `localStorage` `clearGuestMigrationDecision(...)` (`src/app/AccountSyncContext.tsx:1148, 1295`). |
| 5 | CSRF & Login-CSRF | **PASS** | 3 lớp trên `POST /api/auth/logout`, `POST /api/sync/push`, `DELETE /api/account`: cookie `SameSite=Lax`, header `X-Exam-Studio-Sync: 1`, `Sec-Fetch-Site: same-origin` (nếu có) + khớp tuyệt đối `Origin` (hoặc `Sec-Fetch-Site: same-origin` + `Referer` cùng nguồn khi thiếu `Origin`). OAuth GET chống Login-CSRF bằng cookie `HttpOnly` `__Host-es_oauth_bind` băm chung `SHA-256(state + ':' + bindToken)` và tiêu thụ single-use `DELETE ... RETURNING`. |
| 6 | Input validation & routing | **PASS** | Zod v4 (`4.6.7`) `.strict()` trên `app_settings` (chặn `theme`, `fontSize`, `compactMode`, …) và `reading_progress` (`isCustomPdf: false`, chặn `zoomPercent`); streaming UTF-8 body cap thực tế 512 KiB (chống spoof `Content-Length`), 256 KiB/record, tối đa 50 mutation/batch, HLC future drift `+5 phút`; `validateSafeReturnTo()`; chặn path traversal URL thô trước `new URL()` trong `worker/index.ts`. |
| 7 | Database query safety | **PASS** | 100% truy vấn D1 dùng `.prepare(...).bind(...)`, chunk khóa kép `D1_KEY_LOOKUP_CHUNK_SIZE = 20` (`<= 41` bound params < trần 100 của D1); `migrations/0001_init.sql` thuần DDL với `FOREIGN KEY ... ON DELETE CASCADE`, `UNIQUE (provider, provider_sub)` và các ràng buộc `CHECK`. |
| 8 | Rate limiting & quota protection | **PASS** | Fixed-window nguyên tử trên bảng `rate_limits` (`AUTH_START 20/10m`, `AUTH_CALLBACK 30/10m` theo hashed-IP; `SYNC_PUSH 60/1m`, `SYNC_PULL 120/1m`, `SYNC_BOOTSTRAP 30/1m`, `ACCOUNT_EXPORT 5/1h`, `ACCOUNT_DELETE 5/1h` theo `userId`), trả `429 RATE_LIMITED` + `Retry-After`; soft cap `15.000` active records / `16 MiB`; lỗi D1 quota/transient trả `503 QUOTA_EXCEEDED` không lộ SQL thô. |
| 9 | Cache isolation & Preview separation | **PASS** | API gắn `Cache-Control: no-store, no-cache, must-revalidate, private`, `Pragma: no-cache`, `Vary: Cookie`, xóa `Access-Control-Allow-Origin` / `Access-Control-Allow-Credentials`, không dùng Cache API, `OPTIONS /api/*` trả `405`. Preview gắn `X-Robots-Tag: noindex, nofollow` trên cả Worker responses lẫn `dist/_headers` bản preview (không áp lên `public/_headers` của production). |
| 10 | Secrets hygiene | **PASS** | `.gitignore` chặn `.env`, `.env.*`, `.dev.vars`, `.dev.vars.*`, `.sanitized-materials/`, `*.zip`, cho phép mẫu rỗng `!.dev.vars.example` (`.gitignore:18`) và `!.env.example` (`.gitignore:29`). `git ls-files .env .dev.vars` trả rỗng. Quét `dist/` tìm `GOOGLE_CLIENT_SECRET`, `PREVIEW_ALLOWED_EMAILS`, prefix secret Google, `provider_sub`, `token_hash`, `code_verifier`, `oauth4webapi` → **0 kết quả**. `logWorkerEvent()` chỉ cho phép `SAFE_LOG_KEYS` (`worker/http.ts:45–52`) và tự che giá trị nhạy cảm. |
| 11 | Privacy & data minimization | **PASS** | Scope tối giản `OAUTH_SCOPE = 'openid email profile'` (`worker/auth.ts:51, 586`); loại bỏ ngay `access_token` / `refresh_token` của Google (`worker/auth.ts:628`); `provider_sub` và `token_hash` không bao giờ trả qua API hay export JSON; `customPdfs` và `readingProgress.isCustomPdf === true` giữ 100% cục bộ; 0 analytics/tracking; hỗ trợ export JSON và xóa vĩnh viễn `DELETE_MY_CLOUD_DATA`. |
| 12 | Dependency security | **PASS** | Chạy mới `2026-12-09`: `npm audit --json` và `npm audit --omit=dev --json` đều trả **`0` vulnerabilities** trên `469` gói (`21` prod, `437` dev, `124` optional, `8` peer). Đã loại bỏ `arctic@3.7.0` (thay bằng `oauth4webapi@3.8.9` + `jose@6.3.1`) và xử lý dứt điểm cả 4 GHSA dev-only từ v1.1.0 (`GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8`, `GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr`) qua `vitest@5.1.2` / `@vitest/ui@5.1.2`. |

---

## 2. Xác nhận khắc phục các phát hiện sau đánh giá ban đầu

| Nguồn | Hạng mục | Trạng thái | Bằng chứng mã nguồn / kiểm chứng |
| --- | --- | :---: | --- |
| Wave S7 `#14` | `worker/index.ts` path traversal trước `new URL()` (`/api/../secret`, `/api/%2e%2e/secret`, `/api/auth/../health`) | **RESOLVED** | Kiểm tra `extractRawPathname()` + `hasSuspiciousApiPath()` trước `new URL()`; xác minh qua test trong `tests/integration/worker-auth.test.ts` (26/26 PASS). |
| Wave S7 `#21` (P2-1) | `worker/sync.ts` `nextCursor` nhảy vượt revision chưa commit & bù `racedPlans` | **RESOLVED** | `const nextCursor = lastReturned ? lastReturned.serverRev : query.cursor` (`worker/sync.ts:1007`); nhánh `racedPlans.length > 0` (`worker/sync.ts:1328–1375`) bù giảm `active_record_count` / `approx_bytes` trong `db.batch`. |
| Wave S7 `#21` (P2-3a) | `.gitignore` theo dõi nhất quán `.dev.vars.example` | **RESOLVED** | Đã thêm `!.dev.vars.example` tại `.gitignore:18` (giữ nguyên chặn `.dev.vars` dòng `16` và `.dev.vars.*` dòng `17`). |
| Wave S7 `#21` (P2-3b) | Xóa `localStorage` hint di chuyển guest khi xóa dữ liệu cục bộ | **RESOLVED** | Gọi `clearGuestMigrationDecision(await hashUserIdPrefix(currentUserId))` trong cả `logout('wipe_local')` (`src/app/AccountSyncContext.tsx:1148`) và `deleteCloudAccount` (`src/app/AccountSyncContext.tsx:1295`). |
| Wave S7 `#21` (P2-3c) | Chặn lập chỉ mục asset tĩnh trên môi trường `preview` | **RESOLVED** | Preview deploy chèn `X-Robots-Tag: noindex, nofollow` riêng vào `dist/_headers` (giữ sạch `public/_headers` của production); kiểm tra live preview xác nhận `X-Robots-Tag: noindex, nofollow` trên `/`, `/api/health`, `/api/auth/session` và `/materials/*.pdf`. |
| Commit `d741da4` | OAuth callback `validateAuthResponse()` + RFC 9207 `iss` | **RESOLVED** | `worker/auth.ts:599–612, 1290`; đã xác minh thực tế trên Preview Version `697862ff-7e64-4ecb-a231-0031daed9619` + Product Owner xác nhận đăng nhập thành công (`2026-12-09 22:30+07`). |
| Commit `d741da4` | Workers-safe `createLocalJWKSet` JSON cache | **RESOLVED** | `worker/auth.ts:115–125, 426–488` (TTL 10m, cooldown 30s khi xoay `kid`, không chia sẻ in-flight `Promise` xuyên request). |
| Commit `d741da4` | Siết `PLACEHOLDER_VALUE_RE`, `inspectGoogleAuthConfig()` & `SAFE_LOG_KEYS` | **RESOLVED** | `worker/auth.ts:60–71, 185–237, 490–525, 1299–1305`; `worker/http.ts:45–52`. Tránh dương tính giả secret và chỉ ghi log enum/code an toàn không chứa PII/secret. |
| Wave R5 | Cô lập `PREVIEW_ALLOWED_EMAILS` chỉ cho môi trường `preview` | **VERIFIED** | `isEmailAllowedInPreview()` (`worker/auth.ts:818–835`, gọi duy nhất tại `worker/auth.ts:1325`) trả `true` ngay khi `parseAppEnv(env) !== 'preview'` (bao gồm `APP_ENV === 'production'` và khi không đặt biến). `wrangler.jsonc:28` cấu hình `"APP_ENV": "production"`. Đã khóa hồi quy bằng test trong `tests/integration/worker-auth.test.ts` (26/26 PASS). |

---

## 3. Hạng mục còn lại / Tùy chọn Hardening sau GA

- **P0 (Critical):** `0`.
- **P1 (High / Release Blocker):** `0`.
- **P2 / Low còn lại (không chặn Production GA):**
  1. **`Content-Security-Policy` tại `public/_headers:11–13` (tùy chọn post-GA, kế thừa từ v1.1.0):** Có thể tính SHA-256 hash cho inline theme script trong `index.html`, cho phép `https://lh3.googleusercontent.com` trong `img-src` (avatar Google), và bật header CSP sau phát hành GA (sau khi kiểm thử tương thích `pdfjs-dist` worker và KaTeX fonts).
- **Trạng thái ngoài phạm vi mã nguồn (do Product Owner xác nhận trước mở công khai):**
  - Chuyển Google Auth Platform OAuth consent screen từ `Testing` sang `In production` (khi sẵn sàng mở cho > 100 sinh viên) và xác minh Authorized Origin / Redirect URI của `https://exam-studio.exam-studio.workers.dev`.
  - Hoàn tất nạp secrets production (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`) qua `wrangler secret put` trên Worker production `exam-studio` (tách biệt với `exam-studio-sync-preview`) — không lưu secret vào Git hay `.env`/`.dev.vars`.

---

## 4. Tóm tắt bằng chứng quét & kiểm thử bảo mật mới nhất (`2026-12-09`)

```text
npx vitest run tests/integration/worker-auth.test.ts --silent
  -> 1 passed, 26 / 26 tests PASS (3.16s)

npx eslint --max-warnings=0 tests/integration/worker-auth.test.ts
  -> EXIT 0 (0 errors, 0 warnings)

npm audit --json
  -> {"info":0,"low":0,"moderate":0,"high":0,"critical":0,"total":0} (469 packages)

npm audit --omit=dev --json
  -> {"info":0,"low":0,"moderate":0,"high":0,"critical":0,"total":0}

git ls-files .env .dev.vars
  -> (empty)

rg secret/internal identifiers in dist/
  -> 0 matches
```
