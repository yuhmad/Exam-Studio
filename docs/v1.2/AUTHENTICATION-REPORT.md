# Authentication & HTTP Security Report — Exam Studio v1.2.0

- **Ngày cập nhật:** 2026-12-09 (làm mới Wave R1 + R5 trên nền commit `d741da4`)
- **Nhánh triển khai:** `feature/cloud-sync` (`exam-studio-cloud-sync`)
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)`
- **Bản triển khai gốc:** `auth-dev` (Wave S2), vá OIDC production `d741da4`, cập nhật xác minh Wave R1 + R5 bởi `qa-release`.
- **Tài liệu tham chiếu:** `shared/sync-contract.ts`, `docs/v1.2/CLOUD-SYNC-ARCHITECTURE.md` (§3 ADR-015, §4, §5.1, §6–§7), `docs/v1.2/THREAT-MODEL.md` (`T-S1`–`T-S9`, `T-I2`, `T-I4`, `T-D1`, `T-D2`, `T-D4`), `migrations/0001_init.sql`, `docs/v1.2/SECURITY-FINAL-REPORT.md`.

---

## 1. Tệp sản phẩm chính

| Tệp | Vai trò |
| --- | --- |
| `worker/types.ts` | Định nghĩa interface `Env` (kèm tùy chọn `GOOGLE_REDIRECT_URI`), `SessionRecordInfo`, `AuthenticatedSession`, `VerifiedGoogleIdentity`, `OidcExchangeInput` (kèm `rawCallbackSearchParams`), `OidcProviderAdapter`, `WorkerDeps`, và `ResolvedAppEnv`. |
| `worker/http.ts` | Tiện ích môi trường (`parseAppEnv` mặc định `'production'` tại dòng `82–86`), cookie an toàn (`__Host-es_session`, `__Host-es_oauth_bind`, `parseCookies`, `serializeCookie`, `clearCookie`), crypto Web API (`sha256Hex`, `randomBase64Url`, `timingSafeEqualStrings`, `getClientIpHash`), header bảo mật API không CORS wildcard (`buildApiHeaders`, `jsonResponse`, `apiErrorResponse`), đọc stream JSON giới hạn byte (`readJsonBodyWithLimit`), kiểm tra CSRF 3 lớp (`verifyCsrfForMutation`), phân loại lỗi D1 quá tải/tạm thời (`isD1QuotaOrTransientError`), và structured logging lọc PII/bí mật (`logWorkerEvent`, `SAFE_LOG_KEYS` dòng `45–52`). |
| `worker/rateLimit.ts` | Bộ giới hạn tần suất fixed-window nguyên tử trên bảng D1 `rate_limits` (`checkRateLimit`) dùng `INSERT ... ON CONFLICT DO UPDATE ... RETURNING`, kèm dọn lười xác suất bucket cũ hơn 24 giờ (`nowMs % 50 === 0 || Math.random() < 0.02`). |
| `worker/auth.ts` | Luồng Google OIDC Authorization Code + PKCE `S256` (`oauth4webapi@3.8.9`) và xác minh chữ ký ID Token (`jose@6.3.1`), cache JSON JWKS an toàn cho Cloudflare Workers, kiểm tra hình dạng cấu hình fail-closed `inspectGoogleAuthConfig()`, phiên opaque 256-bit băm SHA-256 có sliding refresh & token rotation, allowlist chỉ áp dụng cho môi trường `preview` (`isEmailAllowedInPreview()`), cùng 4 route handler (`handleAuthSession`, `handleGoogleStart`, `handleGoogleCallback`, `handleLogout`). |

---

## 2. Đối chiếu biện pháp bảo mật STRIDE (đã cập nhật theo `d741da4`)

| Mối đe dọa | Cơ chế triển khai thực tế |
| --- | --- |
| `T-S1` ID Token forgery / alg confusion | `createGoogleOidcAdapter()` dùng `oauth4webapi@3.8.9` (`discoveryRequest` + fallback tĩnh HTTPS `GOOGLE_FALLBACK_AS`, `oauth.validateAuthResponse()` tại `worker/auth.ts:607–612`, `authorizationCodeGrantRequest()`, `ClientSecretPost()`, `processAuthorizationCodeResponse()` với `requireIdToken: true`) kết hợp `verifyGoogleIdTokenWithKeySet()` (`jose@6.3.1`, `worker/auth.ts:380–424`). `jwtVerify` khóa cứng `algorithms: ['RS256']`, `issuer: ['https://accounts.google.com', 'accounts.google.com']`, `audience: clientId`, `requiredClaims: ['exp', 'iat', 'sub', 'nonce']`, `clockTolerance: 30` giây (`ID_TOKEN_CLOCK_TOLERANCE_SECONDS = 30`, `worker/auth.ts:117, 390`), xác minh JWKS qua `createWorkersSafeGoogleJwksResolver()` (`worker/auth.ts:474–488`) dùng `createLocalJWKSet()` trên bản JSON cache TTL 10 phút (`JWKS_CACHE_TTL_MS = 600_000`) kèm cooldown 30 giây (`JWKS_REFRESH_COOLDOWN_MS = 30_000`) khi xoay `kid` và không chia sẻ in-flight `Promise` giữa các request. So khớp `nonce` bằng `timingSafeEqualStrings()`. |
| `T-S2` Unverified email / email change | Bắt buộc `payload.email_verified === true` cả trong `verifyGoogleIdTokenWithKeySet()` (`worker/auth.ts:413`) lẫn `handleGoogleCallback()` (`worker/auth.ts:1309`). Khóa định danh người dùng trong D1 là `UNIQUE (provider, provider_sub)`; `INSERT ... ON CONFLICT(provider, provider_sub) DO UPDATE ... RETURNING id` giữ nguyên UUID nội bộ `users.id` khi email hoặc tên hiển thị thay đổi và không bao giờ trả `provider_sub` ra client. Loại bỏ ngay `access_token` / `refresh_token` của Google (`worker/auth.ts:628`); scope cố định là `OAUTH_SCOPE = 'openid email profile'` (`worker/auth.ts:51, 586`, không gửi `access_type=offline`). |
| `T-S3` Code interception / replay | PKCE `S256` với `oauth.generateRandomCodeVerifier()`, `state` và `nonce` ngẫu nhiên 32 bytes (256-bit). `oauth_states` có TTL 10 phút (`600_000 ms`) và được tiêu thụ single-use nguyên tử bằng `DELETE FROM oauth_states WHERE state_hash = ? RETURNING code_verifier, nonce, return_to, device_id, expires_at_ms`, kèm kiểm tra `nowMs <= expires_at_ms`. |
| `T-S4` Login CSRF | `handleGoogleStart()` cấp `bindToken` ngẫu nhiên 32 bytes trong cookie `HttpOnly; SameSite=Lax; Path=/; Max-Age=600` (`__Host-es_oauth_bind` trên HTTPS kèm `Secure`; `es_oauth_bind` chỉ trên `http://localhost` / `127.0.0.1`). D1 lưu `state_hash = sha256Hex(state + ':' + bindToken)`. Callback thiếu/sai cookie bind không khớp hash và không làm hủy sớm dòng `oauth_states` hợp lệ của nạn nhân. Cookie bind luôn bị xóa (`Max-Age=0`) trên mọi nhánh callback. |
| `T-S5` Open Redirect | `validateSafeReturnTo()` (`worker/auth.ts:244+`) chỉ cho phép đường dẫn tương đối bắt đầu bằng đúng một dấu `/`, độ dài `<= 300`, chặn ký tự điều khiển (`0x00–0x1F`, `0x7F`), mã percent nguy hiểm (`%00`, `%0a`, `%0d`, `%5c`), `\`, `//`, `/\`, scheme (`://`, `javascript:`, `data:`, `vbscript:`), kiểm tra lại sau `new URL(..., 'https://exam-studio.invalid')` và `decodeURIComponent(pathname)`, đồng thời chặn `/api` và `/api/*`. Mọi giá trị không hợp lệ quay về `/`. |
| `T-S6` Session token theft | Token phiên opaque 32 bytes (`crypto.getRandomValues`), lưu trình duyệt qua `__Host-es_session` (`HttpOnly; Secure; SameSite=Lax; Path=/`, không đặt `Domain`; trên HTTP local dùng `es_session`). D1 chỉ lưu `SHA-256(rawToken)` trong `sessions.token_hash`. Từ chối sớm token sai định dạng base64url trước khi truy vấn D1. |
| `T-S7` Session fixation & lifetime | Mỗi callback thành công luôn cấp token mới và xóa hash cookie phiên cũ (nếu có) trong cùng `env.DB.batch([...])`. Giới hạn kép từ `getSessionConfig(env)` (mặc định absolute 14 ngày clamp `[1..90]`, idle 7 ngày clamp `[1..ttlDays]`, tombstone 180 ngày clamp `[1..3650]`). Phiên hết hạn bị xóa ngay khi `authenticateRequest()` kiểm tra. Sliding lifecycle: `0` D1 write khi `< 24h` và `remainingIdleMs > idleMs / 2`; cập nhật `last_seen_at_ms` & `idle_expires_at_ms` sau 24 giờ; xoay `token_hash` (chỉ phát `Set-Cookie` mới khi `meta.changes === 1`) khi `remainingIdleMs <= idleMs / 2`. `POST /api/auth/logout` thu hồi phiên hiện tại hoặc toàn bộ phiên (`?all=1` khi phiên gửi lên còn hạn). |
| `T-S8` CSRF trên mutation | `verifyCsrfForMutation()` (`worker/http.ts:438–496`) bắt buộc đồng thời: (1) header `X-Exam-Studio-Sync: 1`; (2) nếu có `Sec-Fetch-Site` thì phải bằng `same-origin`; (3) nếu có `Origin` thì phải khớp tuyệt đối `url.origin` (nếu vắng `Origin`, `Referer` nếu có phải cùng `origin` và bắt buộc `Sec-Fetch-Site: same-origin`). |
| `T-S9` Origin & redirect URI pin | `handleGoogleStart()` và `handleGoogleCallback()` từ chối fail-closed mọi nguồn không phải HTTPS và không phải `http://localhost` / `http://127.0.0.1` (`400 INVALID_REQUEST`). `redirectUri` luôn dựng từ `new URL(API_ROUTES.AUTH_GOOGLE_CALLBACK, url.origin)`. Nếu `GOOGLE_REDIRECT_URI` được đặt, buộc trùng khớp tuyệt đối `origin` và `pathname`. |
| `T-I2` Cache & CORS | Mọi JSON response gắn `Cache-Control: no-store, no-cache, must-revalidate, private`, `Pragma: no-cache`, `Vary: Cookie`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `Permissions-Policy`, chủ động xóa `Access-Control-Allow-Origin` và `Access-Control-Allow-Credentials`. Redirect `302` OAuth áp dụng cùng bộ header chống cache. |
| `T-I4` Cô lập Preview | Khi `APP_ENV === 'preview'`, API response, OAuth redirect và preview `dist/_headers` gắn `X-Robots-Tag: noindex, nofollow`. `isEmailAllowedInPreview()` (`worker/auth.ts:818–835`, gọi tại `worker/auth.ts:1325`) chỉ kiểm tra `PREVIEW_ALLOWED_EMAILS` khi `parseAppEnv(env) === 'preview'`; trên `production` (hoặc khi `APP_ENV` không đặt) luôn trả `true`. |
| `T-D1` Giới hạn body streaming | `readJsonBodyWithLimit()` yêu cầu `application/json` (`415`), kiểm tra nhanh `Content-Length` (`400`/`413`), đọc tuần tự qua `ReadableStream.getReader()`, gọi `reader.cancel()` và trả `413 PAYLOAD_TOO_LARGE` ngay khi vượt `maxBytes`, giải mã UTF-8 nghiêm ngặt (`fatal: true, ignoreBOM: false`) trước khi `JSON.parse`. |
| `T-D2` Rate limiting | `RATE_LIMITS` (`worker/rateLimit.ts`): `AUTH_START` (`20 / 600s`), `AUTH_CALLBACK` (`30 / 600s`), `SYNC_PUSH` (`60 / 60s`), `SYNC_PULL` (`120 / 60s`), `SYNC_BOOTSTRAP` (`30 / 60s`), `ACCOUNT_EXPORT` (`5 / 3600s`), `ACCOUNT_DELETE` (`5 / 3600s`). Bucket auth khóa theo `ip:<32-hex SHA-256('ip:' + CF-Connecting-IP)>:<route>` (không lưu raw IP). |
| `T-D4` Guest 0 D1 reads | `authenticateRequest()` trả `{ status: 'none' }` ngay khi request không có cookie phiên — `GET /api/auth/session` tiêu tốn **0 truy vấn D1** cho khách. |
| `T-R1` Logging an toàn | `logWorkerEvent()` (`worker/http.ts:551–577`) lọc bỏ khóa cấm (`token`, `cookie`, `secret`, `email`, `sub`, `code`, `verifier`, `authorization`, `password`, `passwd`, `nonce`, `credential`, `payload`, `state`), chỉ giữ ngoại lệ `SAFE_LOG_KEYS` (`errorCode`, `statusCode`, `userIdHash`, `subjectId`, `authConfigured`, `authError` tại `worker/http.ts:45–52`), và tự che `[REDACTED]` các mẫu email, JWT, Bearer, Google client secret prefix, hex 32 ký tự. |

---

## 3. Các bản vá OIDC Production đã tích hợp (`commit d741da4`)

1. **Siết `PLACEHOLDER_VALUE_RE` & thêm `inspectGoogleAuthConfig()` (`worker/auth.ts:60–71, 185–237`):**
   - Neo regex placeholder chặt theo toàn chuỗi (`/^(?:<[^>]+>|your[-_].*|placeholder|changeme|replace[-_]?me|todo)$/i`) để tránh dương tính giả nếu giá trị secret ngẫu nhiên chứa chuỗi con như `todo`.
   - `classifySecretShape()` và `inspectGoogleAuthConfig(env)` chỉ trả enum hình dạng không nhạy cảm (`ok | missing | non_string | empty | whitespace | control_char | template | placeholder`) — đã giúp phát hiện và xử lý dứt điểm lỗi khoảng trắng dính khi dán `GOOGLE_CLIENT_ID` trên Preview mà không in ra bất kỳ byte secret nào.
2. **Định danh & xác thực tham số callback qua `oauth.validateAuthResponse()` (`worker/auth.ts:599–612, 1290`):**
   - `handleGoogleCallback()` chuyển tiếp nguyên bản `url.searchParams` qua `rawCallbackSearchParams`.
   - `createGoogleOidcAdapter().exchangeAndVerifyCode()` gọi `oauth.validateAuthResponse(as, client, rawCallbackParams, input.state)` để tạo đối tượng `URLSearchParams` đã brand theo yêu cầu `oauth4webapi@3.8.9`, đồng thời xác thực tham số `iss` theo RFC 9207 của Google (`authorization_response_iss_parameter_supported = true`).
3. **Cache JWKS an toàn cho Cloudflare Workers (`worker/auth.ts:115–125, 426–488`):**
   - Thay `createRemoteJWKSet` bằng `fetchGoogleJwks()` + `createWorkersSafeGoogleJwksResolver()` dùng `createLocalJWKSet(jwks)` trên JSON đã parse: TTL `10 phút` (`600_000 ms`), cooldown `30 giây` (`30_000 ms`) khi gặp `ERR_JWKS_NO_MATCHING_KEY` / `ERR_JWKS_MULTIPLE_MATCHING_KEYS` (xoay khóa `kid`), tuyệt đối **không** lưu/chia sẻ in-flight `Promise` giữa các request context của Workers isolate.
4. **Dung sai lệch đồng hồ ID Token (`worker/auth.ts:117, 390`):**
   - Đặt `ID_TOKEN_CLOCK_TOLERANCE_SECONDS = 30` cho `jwtVerify()` để tránh lỗi ngắt đăng nhập do lệch nhẹ vài giây giữa edge clock và Google Auth servers trong khi vẫn giữ hạn kiểm tra chặt.
5. **Log chẩn đoán không rò rỉ dữ liệu (`worker/auth.ts:490–525, 1299–1305` & `worker/http.ts:45–52`):**
   - `sanitizeDiagnosticCode()` lọc mã lỗi theo `/^[A-Za-z0-9_.-]{1,64}$/`; `classifyOidcExchangeFailure()` chỉ đẩy `errorCode` và `statusCode` (thuộc `SAFE_LOG_KEYS`) cùng `reason` phân loại nội bộ ra `logWorkerEvent()`.

---

## 4. Bằng chứng Xác thực Trực tiếp trên Preview (Wave R1)

- **URL Preview:** `https://exam-studio-sync-preview.exam-studio.workers.dev`
- **Worker Version:** `697862ff-7e64-4ecb-a231-0031daed9619` (tài khoản Cloudflare `S***@icloud.com's Account (...026e)`)
- **Trạng thái cấu hình:** `GET /api/health` / `GET /api/auth/session` báo `authConfigured: true`.
- **Probe đổi mã tổng hợp tới Google token endpoint:** gửi authorization code giả lập qua callback trả `errorCode: "invalid_grant"`, HTTP `400`, Worker `outcome: "ok"`, `exceptions: []` — chứng minh confidential client credentials (`GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`), `redirect_uri`, `validateAuthResponse()` và outbound TLS tới Google hoạt động chính xác.
- **Playwright live Sign-In button check:** `{ visible: true, enabled: true, consoleOrPageErrors: 0 }`.
- **Xác nhận trực tiếp từ Product Owner (`2026-12-09 22:30+07`):** xác nhận luồng **đăng nhập Google trực tiếp hoạt động thành công trên Preview**.
- **Thống kê tổng hợp ẩn danh Preview D1 (không truy vấn/đọc dòng người dùng hay PII):** `users = 2`, `sessions = 2`, `devices = 3`, `active_records = 9`, `tombstones = 0`, `size_after = 143,360` bytes (chỉ dùng số đếm tổng hợp đã do coordinator xác nhận).

---

## 5. Public Google Login Readiness (Wave R5)

| Hạng mục | Cấu hình / Hiện trạng | Ghi chú cho Production GA |
| --- | --- | --- |
| **OAuth Audience** | `External` (Google Auth Platform / OAuth consent screen) | Cho phép tài khoản Google cá nhân của sinh viên ngoài tổ chức nội bộ. |
| **Publishing Status** | **`In production`** *(Product Owner xác nhận `2026-12-09 23:17+07`)* | Đã chuyển từ `Testing` sang **`In production`** trên Google Cloud Console. Tuy nhiên cần **1 lượt xác nhận đăng nhập bằng tài khoản ngoài danh sách `Test users` cũ** trước khi chuyển mục Public Google Login từ `IN_PRODUCTION_PENDING_NON_TEST_USER_CHECK` sang `PASS` (production D1 hiện có `users = 1`). |
| **OAuth Scopes** | `OAUTH_SCOPE = 'openid email profile'` (`worker/auth.ts:51, 586`) — xác minh **0** sensitive/restricted scopes | Không yêu cầu quy trình thẩm định sensitive/restricted scope đầy đủ hay kiểm toán bảo mật CASA. |
| **Authorized JavaScript Origin (Production)** | `https://exam-studio.exam-studio.workers.dev` | Khai báo thêm cạnh origin Preview (`https://exam-studio-sync-preview.exam-studio.workers.dev`) trên OAuth Web Client hoặc dùng OAuth Client riêng cho Production. |
| **Authorized Redirect URI (Production)** | `https://exam-studio.exam-studio.workers.dev/api/auth/google/callback` | Khớp chính xác đường dẫn `API_ROUTES.AUTH_GOOGLE_CALLBACK`. Nếu cấu hình biến tùy chọn `GOOGLE_REDIRECT_URI`, phải khớp đúng origin và path này. |
| **Branding, Privacy Policy & Terms** | Homepage: `https://exam-studio.exam-studio.workers.dev`<br>Privacy: `https://exam-studio.exam-studio.workers.dev/privacy`<br>Terms: `https://exam-studio.exam-studio.workers.dev/terms` *(cùng tóm tắt `/settings#account-privacy`)* | Các trang pháp lý công khai độc lập không yêu cầu đăng nhập, liên kết từ footer `ov-home-footer` ở cả chế độ Khách lẫn đã đăng nhập và trong `<noscript>` của `index.html`. |
| **Production Worker Secrets (`exam-studio`)** | **`GOOGLE_CLIENT_ID`** & **`GOOGLE_CLIENT_SECRET`** — **ĐÃ XÁC NHẬN CÓ MẶT (`secret_text`)** | Đã nạp sẵn trực tiếp lên Worker production `exam-studio` (không ghi giá trị vào Git/docs/log). |
| **Google Search Console Brand Verification** | **`DEFERRED_BY_OWNER`** *(tạm hoãn do `workers.dev` PSL)* | Product Owner xác nhận **tạm hoãn Google Branding Verification** vì yêu cầu xác minh quyền sở hữu miền `workers.dev`, không mua tên miền riêng, giữ nguyên logo/favicon/PWA icons hiện tại và giữ `$0/tháng`. **Không** tuyên bố ứng dụng đã được Google xác minh thương hiệu. |
| **Cô lập `PREVIEW_ALLOWED_EMAILS`** | `isEmailAllowedInPreview()` tại `worker/auth.ts:818–835` (điểm gọi duy nhất tại `worker/auth.ts:1325`) | Dòng `819–820`: `if (parseAppEnv(env) !== 'preview') { return true; }`. `wrangler.jsonc:28` đặt `"APP_ENV": "production"`, và `parseAppEnv()` (`worker/http.ts:82–86`) cũng mặc định `'production'` nếu `APP_ENV` bị bỏ trống. Do đó ngay cả khi `PREVIEW_ALLOWED_EMAILS` vô tình được gán trên Production, hệ thống **không bao giờ** chặn sinh viên đăng nhập Google. |

### 5.1. Google OAuth Brand Verification & Public Suffix List (PSL) đối với `workers.dev`

1. **Không phát sinh thẩm định scope nhạy cảm / CASA audit:** Vì ứng dụng chỉ yêu cầu đúng 3 **non-sensitive scopes** (`openid`, `email`, `profile`), luồng OAuth **không** thuộc diện sensitive/restricted scope verification và **không** phải kiểm toán bảo mật **CASA**.
2. **Hạn chế Public Suffix List (PSL) của `workers.dev`:** Tên miền `workers.dev` nằm trong **Public Suffix List (PSL)** và thuộc quyền sở hữu chia sẻ của Cloudflare. Do đó, Google OAuth Consent Screen / Google Search Console **thường không thể hoàn tất xác minh quyền sở hữu miền (domain-ownership verification)** cho subdomain `*.workers.dev` nếu kích hoạt **Brand Verification** (ví dụ: tải lên logo ứng dụng tùy chỉnh hoặc nộp `workers.dev` để duyệt branding đã xác minh).
3. **3 hướng đi hợp lệ (tuyệt đối không tự động bật dịch vụ trả phí):**
   - **Mặc định — Thử phát hành trực tiếp trên `workers.dev` (`$0/tháng`):** Trong Google Cloud Console, cấu hình **`External` → `In production`** với chỉ 3 scope `openid email profile`, **không tải logo tùy chỉnh**, Homepage `https://exam-studio.exam-studio.workers.dev`, Privacy Policy `https://exam-studio.exam-studio.workers.dev/privacy`, và Terms of Service `https://exam-studio.exam-studio.workers.dev/terms`.
   - **Lựa chọn A — Gắn Custom Domain (nếu Google chặn xác minh `workers.dev` hoặc muốn hiển thị logo tùy chỉnh):** Kết nối một tên miền riêng thuộc sở hữu của Product Owner tới Cloudflare Worker (Cloudflare DNS hosting miễn phí; chỉ phát sinh phí đăng ký tên miền tại nhà đăng ký bên ngoài), xác minh quyền sở hữu miền qua bản ghi **DNS TXT** trong Google Search Console, và thêm origin mới cùng `<custom-origin>/api/auth/google/callback` vào OAuth 2.0 Web Client.
   - **Lựa chọn B — Giữ cứng `$0/tháng` trên `workers.dev`:** Duy trì **Publishing status = `Testing`**, quản lý tối đa **100** tài khoản trong danh sách `Test users` thủ công.
4. **Trạng thái secret trên Production Worker `exam-studio`:** Cả **`GOOGLE_CLIENT_ID`** và **`GOOGLE_CLIENT_SECRET`** đã được xác nhận tồn tại ở dạng **`secret_text`** trên Worker `exam-studio` (không lưu/in giá trị bí mật).

---

## 6. Kết quả kiểm chứng tự động mới nhất (Wave R5)

- `npx vitest run tests/integration/worker-auth.test.ts --silent` → **26 / 26 PASS** (`3.16s`), bao gồm test bổ sung Wave R5: `does not block student Google sign-in with PREVIEW_ALLOWED_EMAILS when APP_ENV is production or unset (Wave R5)` (xác nhận `bob@example.com` bị từ chối `preview_not_allowed` khi `APP_ENV: 'preview'`, đăng nhập thành công `auth=signed_in` không gắn `X-Robots-Tag` khi `APP_ENV: 'production'`, `isEmailAllowedInPreview` trả `true` khi `APP_ENV` bỏ trống, và `scope` cố định là `openid email profile`).
- `npx eslint --max-warnings=0 tests/integration/worker-auth.test.ts` → **EXIT 0** (0 lỗi, 0 cảnh báo).
- Ghi chú kiểm thử gốc Wave S2 (`all_smoke_checks_passed`), kiểm thử hồi quy backend Wave S7 (`worker-sync.test.ts` 16/16 PASS, tổng 4 suite `tests/integration/` 58/58 PASS trước bổ sung +1 test R5) và kiểm thử Playwright E2E `cloud-sync.spec.ts` (8/8 PASS) đều giữ nguyên trạng thái đạt; lần chạy lại toàn bộ Wave R7 đã xác nhận tổng hợp (`207/207` tests PASS) và sau patch `PUBLIC_LEGAL_SPA_EXACT` chạy lại `worker-auth.test.ts` đạt **26/26 PASS**.

---

## 7. Bằng chứng Xác thực Production Closure (`2026-12-09`)

- **Production Worker:** `exam-studio` — Version ID `5b3da42c-1053-4ae9-9798-91326261f137` (`https://exam-studio.exam-studio.workers.dev`).
- **Live probe `wrangler tail` (`5b3da42c`, mã giả không hợp lệ):** `/api/auth/google/start` (`cpuTime: 7 ms`, `302`, `outcome: "ok"`) và `/api/auth/google/callback` (`cpuTime: 10 ms`, `302`, `outcome: "ok"`, `exceptions: []`) trả log redacted `errorCode: "invalid_grant"`, `statusCode: 400` — xác nhận Google token endpoint chấp nhận `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` và `redirect_uri` production.
- **Xác nhận trực tiếp của Product Owner (`2026-12-09 23:17+07`):**
  - Google OAuth Publishing status đã chuyển sang **`In production`**.
  - Đăng nhập Google trên production **thành công**.
  - Google Branding Verification: **`DEFERRED_BY_OWNER`** (do yêu cầu xác minh quyền sở hữu `workers.dev`; không tuyên bố đã được Google xác minh; giữ nguyên logo, favicon, PWA icons; không mua tên miền riêng; không kích hoạt dịch vụ trả phí).
- **Thống kê tổng hợp ẩn danh Production D1 `exam-studio-sync-db` (không truy vấn PII):** `users = 1`, `sessions = 1`, `devices = 1`, `active_records = 29`, `tombstones = 0`, `oauth_states = 0`, `idempotency_rows = 29`, `size_after = 188,416` bytes (`0.1702 ms`, `APAC` / `HKG`).
- **Trạng thái Public Google Login:** **`IN_PRODUCTION_PENDING_NON_TEST_USER_CHECK`** — OAuth app đã ở `In production` và server bỏ qua `PREVIEW_ALLOWED_EMAILS` trên production, nhưng chưa có báo cáo kiểm thử riêng bằng **1 tài khoản Google nằm ngoài danh sách `Test users` cũ** (`users = 1`). Không đánh dấu `Public Google Login: PASS` cho tới khi có xác nhận này.
