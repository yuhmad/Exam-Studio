# Authentication & HTTP Security Report — Exam Studio v1.2.0

- **Ngày cập nhật:** 2026-12-09
- **Nhánh triển khai:** `feature/cloud-sync` (`exam-studio-cloud-sync`)
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)`
- **Worker thực hiện:** `auth-dev` (Wave S2)
- **Tài liệu tham chiếu:** `shared/sync-contract.ts`, `docs/v1.2/CLOUD-SYNC-ARCHITECTURE.md` (§3 ADR-015, §4, §5.1, §6–§7), `docs/v1.2/THREAT-MODEL.md` (`T-S1`–`T-S9`, `T-I2`, `T-I4`, `T-D1`, `T-D2`, `T-D4`), `migrations/0001_init.sql`.

---

## 1. Tệp sản phẩm đã tạo

| Tệp | Vai trò |
| --- | --- |
| `worker/types.ts` | Định nghĩa interface `Env` (kèm tùy chọn `GOOGLE_REDIRECT_URI`), `SessionRecordInfo`, `AuthenticatedSession`, `VerifiedGoogleIdentity`, `OidcExchangeInput`, `OidcProviderAdapter`, `WorkerDeps`, và `ResolvedAppEnv`. |
| `worker/http.ts` | Tiện ích môi trường (`parseAppEnv`), cookie an toàn (`__Host-es_session`, `__Host-es_oauth_bind`, `parseCookies`, `serializeCookie`, `clearCookie`), crypto Web API (`sha256Hex`, `randomBase64Url`, `timingSafeEqualStrings`, `getClientIpHash`), header bảo mật API không CORS wildcard (`buildApiHeaders`, `jsonResponse`, `apiErrorResponse`), đọc stream JSON giới hạn byte (`readJsonBodyWithLimit`), kiểm tra CSRF 3 lớp (`verifyCsrfForMutation`), phân loại lỗi D1 quá tải/tạm thời (`isD1QuotaOrTransientError`), và structured logging lọc PII/bí mật (`logWorkerEvent`). |
| `worker/rateLimit.ts` | Bộ giới hạn tần suất fixed-window nguyên tử trên bảng D1 `rate_limits` (`checkRateLimit`) dùng `INSERT ... ON CONFLICT DO UPDATE ... RETURNING`, kèm dọn lười xác suất các bucket cũ hơn 24 giờ (`nowMs % 50 === 0 || Math.random() < 0.02`). |
| `worker/auth.ts` | Luồng Google OIDC Authorization Code + PKCE `S256` (`oauth4webapi@3.8.9`) và xác minh chữ ký ID Token (`jose@6.3.1`), phiên opaque 256-bit băm SHA-256 có sliding refresh & token rotation, allowlist môi trường `preview`, cùng 4 route handler (`handleAuthSession`, `handleGoogleStart`, `handleGoogleCallback`, `handleLogout`). |

---

## 2. Đối chiếu biện pháp bảo mật STRIDE

| Mối đe dọa | Cơ chế triển khai thực tế |
| --- | --- |
| `T-S1` ID Token forgery / alg confusion | `createGoogleOidcAdapter()` dùng `oauth4webapi@3.8.9` (`discoveryRequest` + fallback tĩnh Google metadata HTTPS, `calculatePKCECodeChallenge`, `authorizationCodeGrantRequest`, `ClientSecretPost`, `processAuthorizationCodeResponse` với `requireIdToken: true`) kết hợp `verifyGoogleIdTokenWithKeySet()` (`jose@6.3.1`). `jwtVerify` khóa cứng `algorithms: ['RS256']`, `issuer: ['https://accounts.google.com', 'accounts.google.com']`, `audience: clientId`, `requiredClaims: ['exp', 'iat', 'sub', 'nonce']`, `clockTolerance` mặc định `0` giây, JWKS cache mức isolate với `cooldownDuration: 30_000` và `cacheMaxAge: 600_000` tại `https://www.googleapis.com/oauth2/v3/certs`. So khớp `nonce` bằng `timingSafeEqualStrings`. |
| `T-S2` Unverified email / email change | Bắt buộc `payload.email_verified === true` cả trong `verifyGoogleIdTokenWithKeySet()` lẫn `handleGoogleCallback()`. Khóa định danh người dùng trong D1 là `UNIQUE (provider, provider_sub)`; `INSERT ... ON CONFLICT(provider, provider_sub) DO UPDATE ... RETURNING id` giữ nguyên UUID nội bộ `users.id` khi email hoặc tên hiển thị thay đổi và không bao giờ trả `provider_sub` ra client. Không lưu `access_token` / `refresh_token` của Google; scope cố định `openid email profile` (không gửi `access_type=offline`). |
| `T-S3` Code interception / replay | PKCE `S256` với `oauth.generateRandomCodeVerifier()`, `state` và `nonce` ngẫu nhiên 32 bytes (256-bit). Bảng `oauth_states` có TTL 10 phút (`600_000 ms`) và được tiêu thụ single-use nguyên tử bằng `DELETE FROM oauth_states WHERE state_hash = ? RETURNING code_verifier, nonce, return_to, device_id, expires_at_ms`, kèm kiểm tra `nowMs <= expires_at_ms`. |
| `T-S4` Login CSRF | `handleGoogleStart()` cấp `bindToken` ngẫu nhiên 32 bytes trong cookie `HttpOnly; SameSite=Lax; Path=/; Max-Age=600` (`__Host-es_oauth_bind` trên HTTPS kèm `Secure`; `es_oauth_bind` trên `http://localhost` / `127.0.0.1`). D1 lưu `state_hash = sha256Hex(state + ':' + bindToken)` (không cần thêm cột vào `migrations/0001_init.sql`). Callback thiếu/sai cookie bind không khớp hash và cũng không làm hủy sớm dòng `oauth_states` hợp lệ của nạn nhân. Cookie bind luôn bị xóa (`Max-Age=0`) trên mọi nhánh callback. |
| `T-S5` Open Redirect | `validateSafeReturnTo()` chỉ cho phép đường dẫn tương đối bắt đầu bằng đúng một dấu `/`, độ dài `<= 300`, chặn ký tự điều khiển (`0x00–0x1F`, `0x7F`), mã percent nguy hiểm (`%00`, `%0a`, `%0d`, `%5c`), `\`, `//`, `/\`, scheme (`://`, `javascript:`, `data:`, `vbscript:`), kiểm tra lại sau `new URL(..., 'https://exam-studio.invalid')` và `decodeURIComponent(pathname)`, đồng thời chặn `/api` và `/api/*`. Mọi giá trị không hợp lệ quay về `/`. |
| `T-S6` Session token theft | Token phiên opaque 32 bytes (`crypto.getRandomValues`), lưu trình duyệt qua `__Host-es_session` (`HttpOnly; Secure; SameSite=Lax; Path=/`, không đặt `Domain`; trên HTTP local dùng `es_session`). D1 chỉ lưu `SHA-256(rawToken)` trong `sessions.token_hash`. Từ chối sớm token sai định dạng base64url trước khi truy vấn D1. |
| `T-S7` Session fixation & lifetime | Mỗi callback thành công luôn cấp token mới và xóa hash cookie phiên cũ (nếu trình duyệt đang gửi kèm) trong cùng `env.DB.batch([...])`. Áp giới hạn kép từ `getSessionConfig(env)` (mặc định absolute 14 ngày clamp `[1..90]`, idle 7 ngày clamp `[1..ttlDays]`, tombstone 180 ngày clamp `[1..3650]`). Phiên hết hạn bị xóa ngay khi `authenticateRequest()` kiểm tra. Sliding lifecycle: giữ `0` D1 write khi còn hoạt động `< 24h` và `remainingIdleMs > idleMs / 2`; cập nhật `last_seen_at_ms` & `idle_expires_at_ms` sau mỗi 24 giờ; xoay `token_hash` (chỉ trả `Set-Cookie` mới khi `meta.changes === 1`) khi `remainingIdleMs <= idleMs / 2`. `POST /api/auth/logout` hỗ trợ thu hồi phiên hiện tại hoặc toàn bộ phiên người dùng (`?all=1` khi phiên gửi lên còn hạn). |
| `T-S8` CSRF trên mutation | `verifyCsrfForMutation()` bắt buộc đồng thời: (1) header `X-Exam-Studio-Sync: 1`; (2) nếu có `Sec-Fetch-Site` thì phải bằng đúng `same-origin`; (3) nếu có `Origin` thì phải khớp tuyệt đối `url.origin` (nếu vắng `Origin`, `Referer` nếu có phải cùng `origin` **và** bắt buộc có `Sec-Fetch-Site: same-origin`). |
| `T-S9` Origin & redirect URI pin | `handleGoogleStart()` và `handleGoogleCallback()` từ chối fail-closed mọi nguồn không phải HTTPS và không phải `http://localhost` / `http://127.0.0.1` (`400 INVALID_REQUEST`). `redirectUri` luôn dựng từ `new URL(API_ROUTES.AUTH_GOOGLE_CALLBACK, url.origin)`. Nếu secret/env tùy chọn `GOOGLE_REDIRECT_URI` được đặt, handler buộc `origin` và `pathname` phải trùng khớp tuyệt đối trước khi tạo/đổi state. |
| `T-I2` Cache & CORS | Mọi JSON response gắn `Content-Type: application/json; charset=utf-8`, `Cache-Control: no-store, no-cache, must-revalidate, private`, `Pragma: no-cache`, `Vary: Cookie`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()`, chủ động xóa `Access-Control-Allow-Origin` và `Access-Control-Allow-Credentials`. Redirect `302` OAuth áp dụng cùng bộ header `no-store` và bảo mật tương ứng. |
| `T-I4` Cô lập Preview | Khi `APP_ENV === 'preview'`, mọi API response và redirect OAuth gắn `X-Robots-Tag: noindex, nofollow`. `isEmailAllowedInPreview()` đối chiếu constant-time danh sách email lowercase phân tách dấu phẩy trong `PREVIEW_ALLOWED_EMAILS` (nếu có); email ngoài danh sách bị chuyển hướng `302` tới `<returnTo>?auth_error=preview_not_allowed` mà không tạo bản ghi `users` hoặc `sessions`. |
| `T-D1` Giới hạn body streaming | `readJsonBodyWithLimit()` yêu cầu media type `application/json` (trả `415`), kiểm tra nhanh `Content-Length` (trả `400` nếu sai định dạng, `413` nếu vượt ngưỡng), sau đó đọc tuần tự `ReadableStream.getReader()`, gọi `reader.cancel()` và trả ngay `413 PAYLOAD_TOO_LARGE` ngay khi tổng byte thực vượt `maxBytes` (chống chunked transfer và spoof `Content-Length`), giải mã UTF-8 nghiêm ngặt (`fatal: true, ignoreBOM: false`) rồi mới `JSON.parse`. |
| `T-D2` Rate limiting | `RATE_LIMITS` trong `worker/rateLimit.ts`: `AUTH_START` (`20 / 600s`), `AUTH_CALLBACK` (`30 / 600s`), `SYNC_PUSH` (`60 / 60s`), `SYNC_PULL` (`120 / 60s`), `SYNC_BOOTSTRAP` (`30 / 60s`), `ACCOUNT_EXPORT` (`5 / 3600s`), `ACCOUNT_DELETE` (`5 / 3600s`). Các bucket auth khóa theo `ip:<32-hex SHA-256('ip:' + CF-Connecting-IP)>:<route>`, không lưu raw IP vào D1. |
| `T-D4` Guest 0 D1 reads | `authenticateRequest()` trả `{ status: 'none' }` ngay khi request không mang cookie phiên — `GET /api/auth/session` tiêu tốn **0 truy vấn D1** cho khách. |
| `T-R1` Logging an toàn | `logWorkerEvent()` xuất JSON qua `console.warn` / `console.error`, loại bỏ khóa chứa từ khóa nhạy cảm (`token`, `cookie`, `secret`, `email`, `sub`, `code`, `verifier`, `authorization`, `password`, `passwd`, `nonce`, `credential`, `payload`, `state`), giữ ngoại lệ an toàn (`errorCode`, `statusCode`, `userIdHash`, `subjectId`, `authConfigured`, `authError`), và tự che (`[REDACTED]`) các chuỗi mang dạng email, JWT, Bearer, Google client secret prefix, hoặc chuỗi hex 32 ký tự. |

---

## 3. Ghi chú hợp đồng tinh tế (Contract Notes)

1. **`handleGoogleCallback` error redirects:** Toàn bộ lỗi OIDC/allowlist/config trên callback redirect thống nhất `302` kèm tham số `?auth_error=<code>` (khớp đúng 6 mã giao diện của Wave S6: `cancelled`, `not_configured`, `preview_not_allowed`, `invalid_state`, `provider_error`, `email_unverified`) và luôn xóa cookie bind, không phản chiếu chuỗi lỗi thô từ Google.
2. **`handleAuthSession` với `AuthSessionResponseSchema`:** Theo `shared/sync-contract.ts`, nhánh `authenticated: true` yêu cầu `authConfigured: z.literal(true)`, nên khi cookie phiên hợp lệ được xác thực từ D1, payload trả về `authConfigured: true` (nhánh `authenticated: false` phản ánh đúng `isAuthConfigured(env)`).
3. **Ngưỡng `RATE_LIMITS`:** Giữ đúng hằng số hợp đồng Wave S2 (`AUTH_START: 20/10m`, `AUTH_CALLBACK: 30/10m`, `SYNC_PUSH: 60/1m`, `SYNC_PULL: 120/1m`, `SYNC_BOOTSTRAP: 30/1m`, `ACCOUNT_EXPORT: 5/1h`, `ACCOUNT_DELETE: 5/1h`), thoáng hơn nhẹ so với ước lượng nháp ban đầu trong `THREAT-MODEL.md` `T-D2`.
4. **Cấu hình fail-closed:** `isAuthConfigured(env)` từ chối giá trị rỗng, chứa khoảng trắng/ký tự điều khiển, trùng template trong `.dev.vars.example`, hoặc chứa marker placeholder (`your-*`, `placeholder`, `changeme`, `replace-me`, `todo`, `<...>`).
5. **Tương thích `TextDecoder` trên `@cloudflare/workers-types`:** Đã truyền `{ fatal: true, ignoreBOM: false }` để vượt kiểm tra strict type của `@cloudflare/workers-types@5.20261207.1`.

---

## 4. Kết quả kiểm chứng

- `npx tsc -p tsconfig.worker.json --noEmit` -> **EXIT 0** (0 lỗi trên toàn bộ `worker/` và `shared/`).
- `npx eslint --max-warnings=0 worker/types.ts worker/http.ts worker/rateLimit.ts worker/auth.ts` -> **EXIT 0** (0 lỗi, 0 cảnh báo).
- Kiểm thử smoke in-memory qua Vite SSR + `node:sqlite` trên lược đồ thật `migrations/0001_init.sql` (bật `PRAGMA foreign_keys = ON`) và cặp khóa **RS256** sinh thật bởi `jose@6.3.1` -> **`ALL_SMOKE_CHECKS_PASSED`**:
  - Xác minh RS256 hợp lệ, từ chối sai `nonce`, sai `aud`, `email_verified: false`, token hết hạn (`-10s`), và giả mạo `HS256`.
  - `validateSafeReturnTo` chặn open redirect (`//`, `/\`, `/%2f/`, `http:`, `https:`, `javascript:`), CRLF/encoded CR, `/api`, `/api/*`, `/%61pi/*`, chuỗi `> 300` ký tự.
  - `verifyCsrfForMutation` kiểm đủ `X-Exam-Studio-Sync`, `Origin`, `Referer`, `Sec-Fetch-Site`.
  - `readJsonBodyWithLimit` chặn stream chunked vượt ngưỡng kèm spoof `Content-Length` (`413`) và `text/plain` (`415`).
  - `isAuthConfigured`, `buildApiHeaders` (xóa CORS wildcard, gắn `X-Robots-Tag` cho `preview`), `logWorkerEvent` (lọc khóa cấm, che giá trị nhạy cảm).
  - `GET /api/auth/session` khách = `0` truy vấn D1; `handleGoogleStart` fail-closed `503` (JSON) / `302` (`Accept: text/html`) và từ chối HTTP không phải localhost (`400`).
  - Luồng `start` -> từ chối Login CSRF sai bind cookie mà không xóa state hợp lệ -> `callback` thành công (2 `Set-Cookie`, D1 chỉ giữ `SHA-256(token)`) -> từ chối replay (`invalid_state`) -> `session` khớp `AuthSessionResponseSchema` -> sliding token rotation sau 4 ngày (vô hiệu hóa token cũ ngay lập tức) -> `logout` chặn thiếu CSRF (`403`) và thu hồi toàn bộ phiên (`?all=1`) -> từ chối email ngoài `PREVIEW_ALLOWED_EMAILS` (không tạo `users`/`sessions`) -> `checkRateLimit` tăng đếm, trả `retryAfterSeconds`, và reset sau khi hết cửa sổ.
