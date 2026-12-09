# Defensive Security Qualification Report — Exam Studio v1.2.0 Cloud Sync

- **Ngày đánh giá:** 2026-12-09
- **Nhánh đánh giá:** `feature/cloud-sync` (`exam-studio-cloud-sync`)
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)`
- **Người thực hiện:** `auth-dev` (đánh giá tĩnh read-only đối chiếu trực tiếp mã nguồn thực tế & `npm audit`)
- **Phạm vi kiểm tra:** `worker/`, `shared/sync-contract.ts`, `src/storage/`, `src/app/App.tsx`, `src/app/AccountSyncContext.tsx`, `src/features/account/`, `migrations/0001_init.sql`, `public/_headers`, `wrangler.jsonc`, `wrangler.preview.jsonc`, `.gitignore`, `.dev.vars.example`, `package.json`, `package-lock.json`, và đầu ra build `dist/`.
- **Kết luận tổng thể:** **PASS FOR PREVIEW QUALIFICATION — 0 phát hiện P0, 0 phát hiện P1, 3 ghi chú P2/Low (không chặn preview), 0 lỗ hổng `npm audit` (prod & dev).**

---

## 1. Bảng tổng hợp 12 miền bảo mật (§12)

| # | Miền bảo mật | Trạng thái | Ghi chú chính |
| --- | --- | --- | --- |
| 1 | Authentication (Google OIDC + PKCE) | **PASS** | `oauth4webapi@3.8.9` + `jose@6.3.1`, PKCE `S256`, `state:bindToken` hash, `DELETE ... RETURNING` single-use, khóa cứng `RS256`, `email_verified === true`, fail-closed `AUTH_NOT_CONFIGURED`. |
| 2 | Session handling | **PASS** | Token opaque 32 bytes random, lưu D1 duy nhất `SHA-256(token)`, cookie `__Host-es_session` (HTTPS) / `es_session` (localhost), `HttpOnly; Secure; SameSite=Lax; Path=/`, 14d abs / 7d idle / 24h touch / 50% idle rotation, thu hồi tức thời & `?all=1`. |
| 3 | Authorization boundaries | **PASS** | `userId` lấy duy nhất từ phiên D1 đã xác thực; `practice_attempt` (append-only) và `exam_attempt` đã đóng (`submitted`/`expired`) khóa bất biến `is_immutable = 1` ở cả logic TS lẫn điều kiện SQL. |
| 4 | Account isolation | **PASS** | Mọi truy vấn D1 sync/account gắn `WHERE user_id = ?`; trình duyệt tách IndexedDB `exam_studio_v1` vs `exam_studio_acct_<sha256_24('es-user:' + userId)>`, remount `<Routes key={storageNamespace}>`, hỗ trợ đủ 3 chế độ đăng xuất. |
| 5 | CSRF | **PASS** | Phòng thủ 3 lớp trên mọi `POST`/`DELETE`: cookie `SameSite=Lax`, header `X-Exam-Studio-Sync: 1`, `Sec-Fetch-Site: same-origin` (nếu có) và khớp nghiêm ngặt `Origin` (hoặc `Sec-Fetch-Site: same-origin` + kiểm tra `Referer` cùng nguồn khi vắng `Origin`); Login-CSRF chặn bằng cookie bind. |
| 6 | Input validation | **PASS** | Zod v4 (`4.6.7`) `.strict()` cho `app_settings` và `reading_progress` (`isCustomPdf: false`), kiểm tra chéo envelope/payload bằng `superRefine`, giới hạn stream thực 512 KiB, từng bản ghi 256 KiB, batch tối đa 50, HLC drift `+5 phút`, `validateSafeReturnTo`, chặn raw pathname traversal. |
| 7 | Database query safety | **PASS** | 100% truy vấn dùng `.prepare(...).bind(...)`, không nội suy input người dùng vào SQL, chia chunk `<= 20` khóa kép (`<= 41` bound params < giới hạn 100 của D1), có `ON DELETE CASCADE` và ràng buộc `CHECK`. |
| 8 | Rate limiting & quota protection | **PASS** | Fixed-window nguyên tử trên D1 `rate_limits` theo hashed-IP (auth) và `userId` (sync/account), trả `429 RATE_LIMITED` + `Retry-After`, soft cap 15.000 bản ghi / 16 MiB, ánh xạ lỗi D1 quá tải/tạm thời sang `503 QUOTA_EXCEEDED` không lộ SQL thô. |
| 9 | Cache isolation | **PASS** | API gắn `Cache-Control: no-store, no-cache, must-revalidate, private`, `Pragma: no-cache`, `Vary: Cookie`, xóa chủ động header CORS, không dùng Cloudflare Cache API, `OPTIONS /api/*` trả `405`, `preview` gắn `X-Robots-Tag: noindex, nofollow`. |
| 10 | Secrets hygiene | **PASS** | `.gitignore` che `.env`, `.env.*`, `.dev.vars`, `.dev.vars.*`, `.sanitized-materials/`, `*.zip`; không tồn tại/track `.env` hay `.dev.vars`; `logWorkerEvent` lọc khóa cấm và che giá trị nhạy cảm; quét `dist/` sạch 100% (`CLEAN_DIST`). |
| 11 | Privacy & data minimization | **PASS** | Scope tối giản `openid email profile`, loại bỏ `access_token`/`refresh_token`, không phơi `provider_sub` hay `token_hash` qua API/export, `customPdfs` và `readingProgress.isCustomPdf === true` giữ 100% cục bộ, 0 thư viện analytics/tracking. |
| 12 | Dependency security | **PASS** | `npm audit --json` và `npm audit --omit=dev --json` đều trả **0 vulnerabilities** (`total: 0` trên 469 gói). Đã xử lý đủ 4 GHSA dev-only của v1.1.0 và gỡ bỏ hoàn toàn `arctic`. |

---

## 2. Chi tiết bằng chứng từng miền bảo mật

### 2.1. Authentication (`worker/auth.ts`)
- Sử dụng `oauth4webapi@3.8.9` (xác nhận từ `package-lock.json`) với `discoveryRequest` / `processDiscoveryResponse` hướng `https://accounts.google.com` kèm metadata fallback HTTPS cố định (`GOOGLE_FALLBACK_AS`), `generateRandomCodeVerifier()`, `calculatePKCECodeChallenge()` (`S256`), `authorizationCodeGrantRequest()`, `ClientSecretPost()`, và `processAuthorizationCodeResponse(..., { expectedNonce, requireIdToken: true })` (`worker/auth.ts:420-476`).
- Xác minh chữ ký ID Token bằng `jose@6.3.1` trong `verifyGoogleIdTokenWithKeySet()` (`worker/auth.ts:331-376`), dùng remote JWKS cố định `https://www.googleapis.com/oauth2/v3/certs` cache mức isolate (`cooldownDuration: 30_000`, `cacheMaxAge: 600_000`). Tham số `jwtVerify` khóa cứng `algorithms: ['RS256']`, `issuer: ['https://accounts.google.com', 'accounts.google.com']`, `audience: opts.clientId`, `requiredClaims: ['exp', 'iat', 'sub', 'nonce']`, không nới `clockTolerance` (mặc định `0`). Kiểm tra `nonce` bằng `timingSafeEqualStrings()`, yêu cầu `sub` không rỗng (`<= 255`), `email` khớp schema, và `payload.email_verified === true` (kiểm tra lặp lại tại `handleGoogleCallback()`).
- Anti-Login-CSRF & single-use state: `handleGoogleStart()` (`worker/auth.ts:838-983`) sinh `state`, `nonce`, `bindToken` mỗi giá trị 32 bytes từ Web Crypto CSPRNG, lưu `state_hash = sha256Hex(state + ':' + bindToken)` với TTL 10 phút (`600_000 ms`). `handleGoogleCallback()` (`worker/auth.ts:985-1292`) tiêu thụ nguyên tử bằng `DELETE FROM oauth_states WHERE state_hash = ? RETURNING code_verifier, nonce, return_to, device_id, expires_at_ms` và kiểm tra `nowMs <= expires_at_ms`.
- Fail-closed khi thiếu cấu hình: `isAuthConfigured()` (`worker/auth.ts:183-188`) từ chối giá trị rỗng, chứa khoảng trắng/ký tự điều khiển, trùng template trong `.dev.vars.example`, hoặc chứa marker placeholder. `handleGoogleStart()` từ chối HTTP không phải `localhost`/`127.0.0.1` (`400 INVALID_REQUEST`) và trả JSON `503 AUTH_NOT_CONFIGURED` (hoặc `302 <returnTo>?auth_error=not_configured` khi `Accept` chứa `text/html`). Tùy chọn `Env.GOOGLE_REDIRECT_URI`, nếu được đặt, buộc phải khớp tuyệt đối `origin` và `pathname` của `API_ROUTES.AUTH_GOOGLE_CALLBACK`.
- `isEmailAllowedInPreview()` (`worker/auth.ts:652-669`) áp so khớp constant-time theo danh sách `PREVIEW_ALLOWED_EMAILS` lowercase phân tách dấu phẩy khi `APP_ENV === 'preview'`; từ chối bằng `302` tới `<returnTo>?auth_error=preview_not_allowed` trước khi ghi `users` hoặc `sessions`.

### 2.2. Session Handling (`worker/auth.ts`, `worker/http.ts`)
- Token phiên opaque 32 bytes sinh bởi `randomBase64Url(32)` (`worker/http.ts:207-219`, dùng `crypto.getRandomValues`). D1 chỉ lưu `SHA-256(rawToken)` tại `sessions.token_hash` (`worker/auth.ts:517, 1201`). Token sai định dạng base64url bị loại trước khi truy vấn D1.
- Tên cookie gắn tiền tố `__Host-` trên HTTPS (`__Host-es_session`, `__Host-es_oauth_bind`) và hạ xuống `es_session` / `es_oauth_bind` chỉ trên HTTP dev (`worker/http.ts:99-105`). `serializeCookie()` (`worker/http.ts:146-179`) không phát `Domain`, luôn đặt `Path=/`, `HttpOnly` (mặc định `true`), `SameSite=Lax`, gắn `Secure` khi HTTPS, và thêm `Expires=Thu, 01 Jan 1970 00:00:00 GMT` khi `Max-Age=0`.
- `getSessionConfig()` (`worker/auth.ts:270-291`) áp mặc định 14 ngày absolute (`[1..90]`), 7 ngày idle (`[1..ttlDays]`), 180 ngày tombstone (`[1..3650]`).
- `authenticateRequest()` (`worker/auth.ts:483-650`) trả `{ status: 'none' }` ngay khi thiếu cookie phiên (**0 truy vấn D1** cho khách), xóa hàng hết hạn khi `nowMs >= expires_at_ms || nowMs >= idle_expires_at_ms`, cập nhật `last_seen_at_ms` & `idle_expires_at_ms` mỗi 24 giờ, và xoay `token_hash` (chỉ trả `Set-Cookie` mới khi `result.meta.changes === 1`) khi `remainingIdleMs <= idleMs / 2`.
- Chống session fixation: callback luôn mint token mới và đưa câu `DELETE FROM sessions WHERE token_hash = ?` cho cookie phiên cũ (nếu có) vào cùng `env.DB.batch(statements)` (`worker/auth.ts:1257-1261`). `handleLogout()` (`worker/auth.ts:1294-1370`) xóa ngay phiên hiện tại, hỗ trợ `?all=1` thu hồi toàn bộ phiên của `user_id` nếu phiên gửi kèm còn hiệu lực, và luôn gửi header xóa cookie.

### 2.3. Authorization Boundaries (`worker/sync.ts`, `worker/account.ts`)
- `requireAuthenticatedUser()` (`worker/sync.ts:151-183`) được gọi ở đầu `handleSyncBootstrap`, `handleSyncPull`, `handleSyncPush`, `handleAccountExport`, và `handleAccountDelete`. Mọi truy vấn chỉ lấy `userId = auth.user.userId` từ phiên D1; không đọc `userId` từ path, query hay body (các schema request cũng không tiếp nhận `userId`). Mọi response (kể cả lỗi sau xác thực) đều đính kèm rotated `Set-Cookie` qua `withAuthCookie()` (`worker/sync.ts:143-149`).
- Khóa bất biến bản ghi: `handleSyncPush()` đánh dấu `is_immutable = 1` cho mọi upsert `practice_attempt` và mọi upsert `exam_attempt` ở trạng thái `submitted`/`expired` (`worker/sync.ts:1197-1204`). Mọi nỗ lực ghi đè hoặc xóa sau đó bị chặn ở tầng ứng dụng (`worker/sync.ts:1128-1155`, trả `duplicate` cho retry upsert `practice_attempt` đang active và `conflict` cho mọi sửa/xóa khác) **và** được bảo vệ lớp hai trong SQL `WHERE sync_records.server_rev = ? AND sync_records.is_immutable = 0` (`worker/sync.ts:690`).

### 2.4. Account Isolation (`worker/`, `src/storage/`, `src/app/`)
- **Phía server (D1):** Đã kiểm tra toàn bộ lệnh `.prepare(...)` trong `worker/sync.ts` và `worker/account.ts` (trừ `SELECT 1 AS ok` của `/api/health`): 100% truy vấn trên `user_sync_state`, `sync_records`, `sync_idempotency`, `user_devices`, `sessions` ràng buộc `WHERE user_id = ?`; lệnh xóa người dùng trong `handleAccountDelete()` chạy nguyên tử qua `db.batch([...])` theo thứ tự bảng con trước bảng cha (`worker/account.ts:221-228`).
- **Phía trình duyệt (IndexedDB & React state):**
  - Chế độ Khách dùng `exam_studio_v1` (middleware outbox tắt/passthrough); tài khoản đăng nhập tách riêng theo `exam_studio_acct_<sha256_24('es-user:' + userId)>` qua `hashUserIdPrefix()` / `getAccountDbNameFromNamespace()` (`src/storage/syncDevice.ts:222-241`, `src/storage/db.ts:48-59`).
  - `src/app/App.tsx:148-151` đọc `storageNamespace` từ `useAccountSync()` và gắn `<Routes key={storageNamespace}>`, ép remount toàn bộ cây route khi đổi tài khoản hoặc về chế độ Khách để tránh rò rỉ React state.
  - `src/app/AccountSyncContext.tsx:1111-1168` xử lý đầy đủ 3 chế độ đăng xuất (`sync_then_logout`, `keep_local`, `wipe_local`), gọi `deleteAccountDatabaseByUserId(currentUserId)` khi chọn `wipe_local` (và sau xóa tài khoản đám mây tại dòng `1283`), chuyển về guest DB qua `resetToGuestState({ notifyUi: true })`, đồng thời phát broadcast `namespace_changed` sang các tab cùng nguồn.
  - Tham số `?auth=` và `?auth_error=` trên URL được gỡ ngay bằng `window.history.replaceState` (`src/app/AccountSyncContext.tsx:292-314`).

### 2.5. CSRF (`worker/http.ts`, `worker/auth.ts`, `worker/sync.ts`, `worker/account.ts`, `src/storage/syncApi.ts`)
- `verifyCsrfForMutation()` (`worker/http.ts:438-496`) kiểm tra bắt buộc trên cả 3 endpoint mutating (`POST /api/auth/logout`, `POST /api/sync/push`, `DELETE /api/account`):
  1. Header tùy chỉnh `X-Exam-Studio-Sync` phải bằng `'1'`.
  2. Nếu có `Sec-Fetch-Site`, giá trị phải bằng đúng `'same-origin'` (từ chối `cross-site`, `same-site`, `none`).
  3. Nếu có `Origin`, phải khớp tuyệt đối `new URL(request.url).origin`. Nếu vắng `Origin`, kiểm tra `Referer` (nếu có) cùng `origin` và bắt buộc `Sec-Fetch-Site === 'same-origin'`.
- Client `requestJson()` (`src/storage/syncApi.ts:111-137`) là hàm fetch duy nhất cho mọi endpoint `/api/*`, luôn truyền `credentials: 'same-origin'` và tự động gắn `X-Exam-Studio-Sync: 1` cùng `Content-Type: application/json` cho mọi `POST`/`DELETE`.
- `DELETE /api/account` yêu cầu thêm confirmation JSON chính xác `{ confirmation: "DELETE_MY_CLOUD_DATA" }` (`worker/account.ts:192`).
- Luồng OAuth GET top-level chống Login-CSRF bằng cookie `HttpOnly` `__Host-es_oauth_bind` ràng buộc vào `state_hash`.

### 2.6. Input Validation (`shared/sync-contract.ts`, `worker/http.ts`, `worker/auth.ts`, `worker/sync.ts`, `worker/index.ts`, `src/app/AccountSyncContext.tsx`)
- `shared/sync-contract.ts` định nghĩa schema Zod v4 (`4.6.7`) cho toàn bộ 13 entity được đồng bộ (`customPdfs` bị loại hoàn toàn khỏi `SYNC_ENTITY_TYPES`). `SyncedAppSettingsPayloadSchema` dùng `.strict()` (`shared/sync-contract.ts:499-507`, chặn `theme`, `fontSize`, `compactMode`, `lastVisitedRoute`, `lastSubjectId`, `schemaNoticeDismissed`). `SyncedReadingProgressPayloadSchema` ép `isCustomPdf: z.literal(false)` + `.strict()` (`shared/sync-contract.ts:820-834`, chặn `zoomPercent`).
- `SyncMutationInputSchema.superRefine()` (`shared/sync-contract.ts:1116-1208`) đối chiếu chéo `entityKey` với khóa chính bên trong payload, `subjectId` giữa envelope và payload, ràng buộc `app_settings` chỉ dùng `subjectId = null`, `entityKey = 'singleton'` và cấm `delete`, ép `payload = null` với lệnh `delete`, và gọi `validateSyncPayloadForEntity()`.
- Giới hạn kích thước & tốc độ đồng hồ:
  - `readJsonBodyWithLimit()` (`worker/http.ts:314-436`) bắt buộc media type `application/json` (`415`), kiểm tra trước `Content-Length` (`400`/`413`), đọc tuần tự qua `ReadableStream.getReader()` và gọi `reader.cancel()` trả ngay `413 PAYLOAD_TOO_LARGE` ngay khi vượt `maxBytes` (`512 KiB` cho `/api/sync/push`, `4 KiB` cho `DELETE /api/account`), giải mã UTF-8 nghiêm ngặt (`fatal: true, ignoreBOM: false`).
  - `SyncPushRequestSchema` chặn batch `> 50` (`MAX_PUSH_BATCH_SIZE`). `precheckMutation()` (`worker/sync.ts:514-615`) chặn `payloadBytes > 256 KiB` (`measureUtf8Bytes` fast-fail) và chặn `hlc` vượt tương lai `> 5 phút` (`isHlcWithinDrift`).
  - Bootstrap cursor decode base64url nghiêm ngặt và validate qua `BootstrapCursorSchema.strict()` (`worker/sync.ts:100-105, 290-309`). Tham số số nguyên query được pre-check bằng `/^\d+$/`.
- Chống Open Redirect: `validateSafeReturnTo()` (`worker/auth.ts:195-252`) chặn scheme, `//`, `/\`, `\`, ký tự điều khiển (`0x00–0x1F`, `0x7F`), mã percent `%00/%0a/%0d/%5c`, độ dài `> 300`, và `/api` / `/api/*` cả trước và sau `decodeURIComponent`. Phía client `buildSafeReturnPath()` (`src/app/AccountSyncContext.tsx:265-290`) cũng lọc tương tự trước khi điều hướng tới `API_ROUTES.AUTH_GOOGLE_START` (dòng `905-908`).
- Chống path traversal trên router API: `extractRawPathname()` + `hasSuspiciousApiPath()` (`worker/index.ts:53-54, 90-120, 190-199`) kiểm tra URL thô **trước** chuẩn hóa `new URL()`, trả ngay JSON `404 NOT_FOUND` cho `..`, `%2e`, `%2f`, `\`, `%5c`, `%00`, `//` và mọi route `/api/*` không khớp chính xác `API_ROUTE_TABLE`.

### 2.7. Database Query Safety (`worker/`, `migrations/0001_init.sql`)
- Kiểm tra toàn bộ 42 điểm gọi `.prepare(...)` trên `worker/sync.ts`, `worker/auth.ts`, `worker/rateLimit.ts`, `worker/account.ts`: 100% giá trị người dùng/biến runtime đều truyền qua `.bind(...)`. Các template literal SQL chỉ ghép hằng số cột nội bộ (`SYNC_RECORD_SELECT_COLUMNS`), mệnh đề `WHERE` hằng số (`worker/sync.ts:849-865`), hoặc chuỗi placeholder `?` tạo từ `.map(() => '?')` / `.map(() => '(entity_type = ? AND entity_key = ?)')` (`worker/sync.ts:457, 484`).
- `D1_KEY_LOOKUP_CHUNK_SIZE = 20` (`worker/sync.ts:45`): truy vấn `sync_idempotency` tối đa `1 + 20 = 21` tham số, truy vấn composite `sync_records` tối đa `1 + 20 × 2 = 41` tham số (an toàn dưới ngưỡng 100 bound params/statement của Cloudflare D1).
- `migrations/0001_init.sql` chỉ chứa SQLite DDL thuần (`CREATE TABLE IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`, không có `PRAGMA`), đầy đủ `FOREIGN KEY ... ON DELETE CASCADE` trỏ về `users(id)`, khóa `UNIQUE (provider, provider_sub)`, và các ràng buộc `CHECK` (`email_verified IN (0, 1)`, `deleted IN (0, 1)`, `is_immutable IN (0, 1)`, `current_rev >= 0`, `min_valid_rev >= 0`, `active_record_count >= 0`, `approx_bytes >= 0`, `server_rev >= 1`, `count >= 0`).

### 2.8. Rate Limiting & Quota Protection (`worker/rateLimit.ts`, `worker/http.ts`, `worker/sync.ts`, `worker/auth.ts`, `worker/account.ts`)
- `checkRateLimit()` (`worker/rateLimit.ts:30-89`) thực thi fixed-window upsert nguyên tử `INSERT INTO rate_limits ... ON CONFLICT(bucket_key) DO UPDATE ... RETURNING window_start_ms, count` (cập nhật `count` trước `window_start_ms`, giữ trần `rate_limits.count <= safeLimit` để không tăng vô hạn dưới flood), dọn lười xác suất bucket `> 24h` (`safeNowMs % 50 === 0 || Math.random() < 0.02`).
- Ngưỡng áp dụng: `AUTH_START` (`20 / 600s` theo hashed-IP `SHA-256('ip:' + CF-Connecting-IP)` cắt 32 hex — không lưu raw IP), `AUTH_CALLBACK` (`30 / 600s` hashed-IP), `SYNC_PUSH` (`60 / 60s` theo `userId`), `SYNC_PULL` (`120 / 60s` theo `userId`), `SYNC_BOOTSTRAP` (`30 / 60s` theo `userId`), `ACCOUNT_EXPORT` (`5 / 3600s` theo `userId`), `ACCOUNT_DELETE` (`5 / 3600s` theo `userId`). Vượt ngưỡng trả `429 RATE_LIMITED` kèm header `Retry-After`.
- Soft cap lưu trữ mỗi tài khoản trong `worker/sync.ts:53-54, 1180-1193`: `15.000` bản ghi active và `16 MiB` tổng JSON (vượt ngưỡng từ chối item với `QUOTA_EXCEEDED`, không xóa dữ liệu local).
- `isD1QuotaOrTransientError()` (`worker/http.ts:516-522`) loại trừ lỗi constraint/syntax và ánh xạ lỗi đầy đĩa/quota/quá tải/timeout của D1 sang `503 QUOTA_EXCEEDED` (`Retry-After: 60`) với thông báo chung, không rò rỉ thông điệp SQLite/stack trace (`worker/sync.ts:204-232`, `worker/auth.ts:625-649`).

### 2.9. Cache Isolation (`worker/http.ts`, `worker/auth.ts`, `worker/index.ts`, `public/_headers`)
- `buildApiHeaders()` (`worker/http.ts:232-253`) luôn gán `Content-Type: application/json; charset=utf-8`, `Cache-Control: no-store, no-cache, must-revalidate, private`, `Pragma: no-cache`, `Vary: Cookie`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()`, đồng thời gọi `headers.delete('Access-Control-Allow-Origin')` và `headers.delete('Access-Control-Allow-Credentials')`. Redirect `302` OAuth áp dụng cùng bộ header chống cache/bảo mật qua `buildRedirectHeaders()`.
- Không gọi Cloudflare Cache API (`caches.default`) ở bất kỳ tệp nào trong `worker/`.
- `routeApiRequest()` (`worker/index.ts:141-150`) từ chối mọi phương thức ngoài danh sách (bao gồm `OPTIONS /api/*`) bằng JSON `405 METHOD_NOT_ALLOWED` kèm `Allow` và không phát header CORS.
- Môi trường `preview` (`APP_ENV === 'preview'` trong `wrangler.preview.jsonc:23`) gắn `X-Robots-Tag: noindex, nofollow` trên toàn bộ API JSON, OAuth redirect, plain-text 404/405, và SPA HTML fallback (`worker/http.ts:248-250`, `worker/index.ts:178, 245-247`).
- Chống rò rỉ SPA fallback: `/api` và `/api/*` luôn được định tuyến trước `isNonSpaPath()` (`worker/index.ts:190-199`).

### 2.10. Secrets Hygiene (`.gitignore`, `worker/http.ts`, `wrangler*.jsonc`, `dist/`)
- `.gitignore` kiểm tra bằng `git check-ignore -v`: đã chặn `.env` (dòng 26), `.env.*` (trừ `.env.example`, dòng 27–28), `.dev.vars` (dòng 16), `.dev.vars.*` (dòng 17), `.sanitized-materials/` (dòng 56), `*.zip` (dòng 41), và 3 thư mục tài liệu thô `CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`. Cả `.env` lẫn `.dev.vars` đều **không tồn tại** trên đĩa và **không được track** trong Git (`git ls-files` trả rỗng).
- `wrangler.jsonc` và `wrangler.preview.jsonc` chỉ chứa cấu hình và binding metadata không bí mật (`database_name: "exam-studio-sync-preview-db"`, UUID `9f838e39-e361-4998-be92-dbe06b1febbe`, không có `account_id`, token, hay OAuth secret).
- `logWorkerEvent()` (`worker/http.ts:551-577`) lọc bỏ khóa nhạy cảm (`token`, `cookie`, `secret`, `email`, `sub`, `code`, `verifier`, `authorization`, `password`, `passwd`, `nonce`, `credential`, `payload`, `state`), chỉ cho phép ngoại lệ an toàn (`errorCode`, `statusCode`, `userIdHash`, `subjectId`, `authConfigured`, `authError`), và thay bằng `[REDACTED]` nếu giá trị chuỗi khớp mẫu email, JWT, `Bearer ...`, Google OAuth client secret prefix, hoặc chuỗi hex 32 ký tự.
- Quét `dist/` (bundle production đã build) tìm `GOOGLE_CLIENT_SECRET`, `PREVIEW_ALLOWED_EMAILS`, Google OAuth client secret prefix, `provider_sub`, `token_hash`, `code_verifier`, đường dẫn thư mục home tuyệt đối, `database_id`, và `oauth4webapi`: **0 kết quả (`CLEAN_DIST`)**.
- Quét mã nguồn (`worker/`, `shared/`, `src/`, `migrations/`, `wrangler*.jsonc`, `.dev.vars.example`) tìm private key, AWS key, Google OAuth client secret prefix, hex 32+ ký tự: chỉ 1 kết quả vô hại là checksum fixture tĩnh `sha256` tại `src/data/fixtures/smoke-pack.ts:77`. Quét địa chỉ email thật trên toàn bộ mã nguồn và `docs/v1.2/`: **0 kết quả** (tài khoản Cloudflare chỉ xuất hiện dưới dạng che `S***@icloud.com's Account (...026e)`).
- `localStorage` chỉ lưu theme (`src/storage/db.ts:359`), `exam-studio:device-id`, `exam-studio:active-namespace` (`guest` hoặc `acct:<24-hex>`), và `exam-studio:guest-migration:<24-hex>` (`src/storage/syncDevice.ts:4-6, 243-280`) — không lưu email, raw `userId`, hay token.

### 2.11. Privacy & Data Minimization (`worker/`, `src/storage/`, `src/features/account/`)
- Scope OAuth tối giản `openid email profile` (`worker/auth.ts:44`), không yêu cầu `access_type=offline`, không lưu hay chuyển tiếp `access_token` / `refresh_token` của Google (`worker/auth.ts:468`).
- `provider_sub` và `token_hash` không bao giờ xuất hiện trong `AuthUserProfile`, `/api/auth/session`, hay `GET /api/account/export` (`pickPublicUserProfile()` tại `worker/account.ts:48-57` chỉ lấy allowlist 6 trường `userId`, `email`, `emailVerified`, `displayName`, `avatarUrl`, `createdAtMs`).
- `customPdfs` và các dòng `readingProgress` có `isCustomPdf === true` được giữ 100% cục bộ ở cả 3 lớp: schema contract (`shared/sync-contract.ts:56-70, 825`), DBCore outbox middleware (`src/storage/outboxMiddleware.ts:491, 535, 1045`), và guest-to-account migration (`src/storage/migration.ts:162, 366, 453, 651, 920`).
- Quét analytics/telemetry bên thứ ba (`gtag`, `googletagmanager`, `google-analytics`, `plausible`, `posthog`, `mixpanel`, `sentry`, `clarity.ms`, `beacon.min.js`, `cloudflareinsights`) trên `index.html`, `src/`, `public/`, `worker/`: **0 thư viện tracking** (chỉ khớp tên biến React nội bộ `HeadingTag` / `SubHeadingTag`).
- Quyền kiểm soát dữ liệu người dùng: hỗ trợ tải xuất JSON (`GET /api/account/export`, `Content-Disposition: attachment`) và xóa vĩnh viễn toàn bộ dữ liệu đám mây + thu hồi mọi phiên (`DELETE /api/account`). Không có `dangerouslySetInnerHTML` trong `src/app/` hoặc `src/features/account/`.

### 2.12. Dependency Security (`package.json`, `package-lock.json`, `npm audit`)
- Xác minh phiên bản thực tế cài trong `package-lock.json`:
  - `oauth4webapi`: `3.8.9` (OpenID Certified)
  - `jose`: `6.3.1`
  - `zod`: `4.6.7`
  - `vitest`: `5.1.2` (nâng từ `3.2.7`)
  - `@vitest/ui`: `5.1.2` (nâng từ `3.2.7`)
  - `dexie`: `4.4.7`
  - `wrangler`: `4.172.0`
  - `arctic`: `NOT_INSTALLED` (đã thay thế hoàn toàn gói `arctic@3.7.0` deprecated)
- Giải quyết đủ 4 lỗ hổng dev-only tồn đọng từ v1.1.0 (`GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8`, `GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr`) thông qua nâng cấp `vitest@3.2.7 -> 5.1.2` và `@vitest/ui@3.2.7 -> 5.1.2`.
- Kết quả chạy trực tiếp **2026-12-09**:
  - `npm audit --json`: `info: 0, low: 0, moderate: 0, high: 0, critical: 0, total: 0` (tổng `469` gói: `21` prod, `437` dev, `124` optional, `8` peer).
  - `npm audit --omit=dev --json`: `info: 0, low: 0, moderate: 0, high: 0, critical: 0, total: 0`.

---

## 3. Phát hiện & Khuyến nghị cải tiến (P0 / P1 / P2)

- **P0 (Critical / Blocker):** Không có.
- **P1 (High / Release Blocker):** Không có.
- **P2 / Low (Không chặn triển khai Preview — đề xuất hardening cho Production GA):**
  1. **`worker/sync.ts:1271-1355` (và `worker/sync.ts:989-994`) — Hai pha đặt chỗ `current_rev` tách khỏi `db.batch(writeStatements)`:**
     - *Mô tả:* `UPDATE user_sync_state SET current_rev = ?, active_record_count = ..., approx_bytes = ... WHERE user_id = ? AND current_rev = ?` commit trước khi `db.batch(writeStatements)` ghi các dòng `sync_records`. Không gây rò rỉ chéo tài khoản hay vượt qua `is_immutable`, nhưng trong cửa sổ đua mili-giây giữa hai request **cùng một user**: (a) `GET /api/sync/pull` có thể trả `nextCursor = state.current_rev` trước khi bản ghi cùng revision commit xong; (b) nếu phát sinh `racedPlans.length > 0`, `active_record_count` / `approx_bytes` đã cộng ở bước đặt chỗ chưa được trừ bù.
     - *Khuyến nghị:* Trong nhánh `racedPlans.length > 0`, cộng bù lại `-itemActiveDelta` / `-itemBytesDelta` cho các mục hạ xuống `conflict`, và gộp bước giữ chỗ/ghi vào một transaction nguyên tử (hoặc giới hạn `nextCursor` theo `MAX(server_rev)` thực sự đã commit khi có cạnh tranh).
  2. **`public/_headers:11-13` — `Content-Security-Policy` đang chú thích (kế thừa từ v1.1.0):**
     - *Mô tả:* Các header phòng thủ cơ bản (`nosniff`, `SAMEORIGIN`, `Referrer-Policy`, `Permissions-Policy`, `COOP`) đã bật đầy đủ và React 19 không dùng `dangerouslySetInnerHTML` trong luồng tài khoản, nhưng chưa bật header CSP.
     - *Khuyến nghị:* Tính SHA-256 hash cho inline theme bootstrap script trong `index.html`, bổ sung `https://lh3.googleusercontent.com` vào `img-src` (cho ảnh đại diện Google) và bật CSP ở bản phát hành production.
  3. **`.gitignore:17` & `src/app/AccountSyncContext.tsx:1139-1145` — Ghi chú vệ sinh nhỏ:**
     - `.gitignore:17` dùng `.dev.vars.*` mà chưa có dòng phủ định `!.dev.vars.example` (giữ an toàn tuyệt đối vì chặn rộng hơn, nhưng nên thêm `!.dev.vars.example` giống `!.env.example` nếu muốn track template nhất quán).
     - `wipe_local` khi đăng xuất (`src/app/AccountSyncContext.tsx:1139-1145`) đã xóa sạch IndexedDB tài khoản `exam_studio_acct_<hash24>`; khuyến nghị xóa thêm khóa gợi ý không chứa PII `exam-studio:guest-migration:<hash24>` trong `localStorage` để không lưu vết trên máy công cộng.
     - *(Thông tin thêm về Preview `X-Robots-Tag`):* Toàn bộ `/api/*`, OAuth redirect và SPA HTML fallback đi qua Worker đều mang `X-Robots-Tag: noindex, nofollow`. File tĩnh khớp trực tiếp trong `dist/` (bao gồm nếu truy cập thẳng `/index.html`) đi qua Workers Static Assets với `public/_headers` dùng chung nên không mang `X-Robots-Tag`; chấp nhận được cho preview (có thể sinh `dist/_headers` riêng theo `APP_ENV=preview` nếu muốn chặn lập chỉ mục tuyệt đối cả asset tĩnh).

---

## Post-Audit P2 Remediation Addendum (`2026-12-09`)

Sau thời điểm rà soát tĩnh ban đầu, các khuyến nghị P2/Low sau đã được xử lý và kiểm chứng lại trước khi đóng gói hồ sơ nghiệm thu:

1. **`worker/sync.ts` (`nextCursor` & `racedPlans`):** `handleSyncPull` chỉ tiến `nextCursor` tới `lastReturned.serverRev` (giữ nguyên `query.cursor` khi trang rỗng) để không bỏ sót revision đang reserve song song; `handleSyncPush` bù giảm `active_record_count` và `approx_bytes` cho mọi `racedPlans`. Re-verified: `tsc -p tsconfig.worker.json --noEmit` (0 lỗi), `eslint --max-warnings=0 worker/sync.ts`, `vitest run tests/integration/` (**58/58 PASS**).
2. **`.gitignore`:** Đã bổ sung `!.dev.vars.example` ngay sau `.dev.vars.*` để theo dõi mẫu cấu hình không chứa secret (giữ nguyên chặn `.dev.vars` và `.env`).
3. **`src/app/AccountSyncContext.tsx`:** Đã gọi `clearGuestMigrationDecision(await hashUserIdPrefix(currentUserId))` trong cả hai luồng `logout('wipe_local')` và `deleteCloudAccount`.
4. **Preview `X-Robots-Tag: noindex, nofollow`:** Bản triển khai preview `5505a324-5501-4ea6-ae5d-348bf243e6f3` bổ sung `X-Robots-Tag: noindex, nofollow` chỉ vào `dist/_headers` (giữ nguyên `public/_headers` của production) — đã xác nhận `14/14` tuyến preview (gồm `/` và `/materials/*`) trả `X-Robots-Tag: noindex, nofollow`, trong khi production `exam-studio` trả `null`.
5. **Còn giữ lại cho production GA (không chặn):** `Content-Security-Policy` trong `public/_headers:11-13` (kế thừa từ v1.1.0, bật kèm SHA-256 theme bootstrap script & `img-src https://lh3.googleusercontent.com` khi phát hành GA).
