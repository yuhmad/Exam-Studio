# Security Threat Model (STRIDE) — Exam Studio v1.2.0 Cloud Sync

- **Ngày ban hành:** 2026-12-09
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)`
- **Phạm vi:** Toàn bộ bề mặt tấn công mới của Cloud Sync v1.2.0 gồm Google OIDC login, cookie phiên, Worker API `/api/*`, Cloudflare D1 `sync_records`, IndexedDB đa namespace trên trình duyệt, và môi trường preview `exam-studio-sync-preview`.
- **Tài liệu liên quan:** `shared/sync-contract.ts`, `docs/v1.2/CLOUD-SYNC-ARCHITECTURE.md`, `AGENTS.md` (Section 5 & Section 7).

---

## 1. Tài sản cần bảo vệ & Biên giới tin cậy (Trust Boundaries)

| Tài sản | Độ nhạy cảm | Vị trí lưu trữ |
| --- | --- | --- |
| Google OAuth Client Secret (`GOOGLE_CLIENT_SECRET`) | **Rất cao** | Chỉ Cloudflare Worker Secrets (`wrangler secret put`); **cấm** trong Git, bundle JS, logs. |
| Opaque session token (32B raw) | **Cao** | Chỉ trong cookie `HttpOnly` trên trình duyệt; D1 chỉ giữ `SHA-256(token)`. |
| OIDC PKCE `code_verifier`, `state`, `nonce` | **Cao** (ngắn hạn 10p) | D1 `oauth_states` (`state_hash = SHA-256(state)`), xóa ngay khi dùng 1 lần. |
| Thông tin tài khoản tối giản (`email`, `provider_sub`, `display_name`, `avatar_url`) | **Trung bình (PII)** | D1 `users`; không phơi raw `provider_sub` ra client, không in email ra log Worker. |
| Dữ liệu học tập, ghi chú cá nhân (`scratchpad`, `personalNote`, `bookmark.note`, `issue_report`) | **Trung bình (riêng tư)** | D1 `sync_records` (gắn chặt `user_id`) & IndexedDB riêng từng namespace. |
| PDF cá nhân của người dùng (`customPdfs` `Blob`) | **Riêng tư / Bản quyền** | **100% trình duyệt** (IndexedDB `customPdfs`); tuyệt đối không vượt biên giới mạng. |
| Hạn mức Cloudflare Workers & D1 Free Tier | **Khả dụng (Availability)** | Tài khoản `S***@icloud.com's Account (...026e)` (không bật billing). |

**Biên giới tin cậy chính:**
1. `Browser UI / Client JS` ↔ `Cloudflare Worker /api/*`: **Untrusted input** — không tin `userId`, `subjectId`, `serverRev`, `updatedAt`, `hlc`, `Content-Length`, hay `Host` header.
2. `Cloudflare Worker` ↔ `Google OIDC`: kênh HTTPS outbound xác thực TLS + xác minh chữ ký số JWKS asymmetric bằng `jose@6.3.1`.
3. `Guest` ↔ `Account A` ↔ `Account B` trên cùng trình duyệt (thiết bị dùng chung): cô lập theo tên IndexedDB riêng biệt + dọn state in-memory + tùy chọn wipe khi logout.
4. `Preview Worker (exam-studio-sync-preview)` ↔ `Production Worker (exam-studio)`: tách hoàn toàn Worker, origin, cookie jar, IndexedDB origin, D1 database (`exam-studio-sync-preview-db`), và allowlist đăng nhập.

---

## 2. Phân tích mối đe dọa STRIDE & Biện pháp kiểm soát

### S — Spoofing (Giả mạo danh tính / Chiếm phiên / OIDC attacks)

| ID | Mối đe dọa | Mức độ | Biện pháp phòng thủ bắt buộc |
| --- | --- | --- | --- |
| `T-S1` | Giả mạo ID Token Google hoặc thuật toán `none`/HS256 confusion | Nghiêm trọng | Dùng **`oauth4webapi@3.8.9`** (OpenID Certified) + **`jose@6.3.1`**; xác minh chữ ký bằng Google JWKS remote với whitelist asymmetric alg (RS256/ES256); kiểm tra bắt buộc `iss` (`https://accounts.google.com` \| `accounts.google.com`), `aud === GOOGLE_CLIENT_ID`, `exp`, `iat`, `sub`, và khớp chính xác `nonce` single-use. |
| `T-S2` | Chiếm tài khoản qua email chưa xác minh (account takeover by unverified email) hoặc đổi email Google | Cao | Khóa định danh duy nhất là `(provider='google', provider_sub)`, **không** hợp nhất tài khoản chỉ dựa theo `email`. Từ chối đăng nhập nếu claim `email_verified !== true`. |
| `T-S3` | Đánh cắp `authorization_code` (code interception / replay) | Cao | Bắt buộc **PKCE `S256`** (256-bit `code_verifier`). `oauth_states` có TTL **10 phút** và bị tiêu thụ nguyên tử bằng `DELETE FROM oauth_states WHERE state_hash = ? RETURNING *` (single-use). |
| `T-S4` | **Login CSRF** (ép nạn nhân đăng nhập vào tài khoản Google của kẻ tấn công để thu gom ghi chú học tập) | Cao | `/api/auth/google/start` đặt cookie `__Host-es_oauth_bind` (`HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=600`) chứa `SHA-256(state)` (hoặc bind token ngẫu nhiên gắn với hàng `oauth_states`). Callback đối chiếu **constant-time** giữa cookie bind và hàng D1 trước khi đổi code, rồi xóa cookie bind ngay. |
| `T-S5` | **Open Redirect** qua tham số `returnTo` trên `/api/auth/google/start` | Trung bình | Chỉ chấp nhận relative path an toàn: bắt đầu đúng bằng một dấu `/` duy nhất (`/^\/(?!\/|\\)/`), không chứa ký tự điều khiển (`[\r\n\t\0]`), không chứa `://`, không vượt quá 300 ký tự, và loại bỏ `/api/*`. Mọi giá trị sai lệch fallback về `/`. |
| `T-S6` | Đánh cắp session token qua XSS hoặc lộ database D1 | Nghiêm trọng | Token phiên opaque 32 bytes random (`crypto.getRandomValues`, 256-bit entropy). Trình duyệt chỉ giữ trong cookie `__Host-es_session` (`HttpOnly; Secure; SameSite=Lax; Path=/` trên HTTPS; `es_session` không `Secure` chỉ khi `http://localhost` / `127.0.0.1` ở `APP_ENV=development`). JS hoàn toàn không đọc được cookie. D1 chỉ lưu `SHA-256(rawToken)` -> dump D1 cũng không dùng lại được phiên đang sống. |
| `T-S7` | Phiên treo vô hạn hoặc cố định phiên (session fixation) | Trung bình | Mỗi lần callback Google luôn phát **token phiên mới hoàn toàn** (không tái sử dụng cookie cũ). Cưỡng chế kép **idle TTL 7 ngày** và **absolute TTL 14 ngày** (`SESSION_IDLE_DAYS`, `SESSION_TTL_DAYS`). Sliding rotation gia hạn idle tối đa 1 lần/24h và xoay hẳn `token_hash` (cấp cookie mới, xóa hash cũ) khi đã qua 50% idle window. Logout / `DELETE /api/account` thu hồi lập tức trên D1. |
| `T-S8` | **CSRF** ép trình duyệt đang đăng nhập gọi `/api/sync/push`, `/api/auth/logout`, hoặc `DELETE /api/account` | Cao | Phòng thủ chiều sâu **3 lớp** cho mọi request không phải `GET`/`HEAD`: (1) cookie `SameSite=Lax`; (2) kiểm tra nghiêm ngặt header `Origin === url.origin` (nếu vắng `Origin`, chỉ cho phép nếu `Sec-Fetch-Site === 'same-origin'`; ngược lại trả `403 CSRF_INVALID`); (3) bắt buộc custom header `X-Exam-Studio-Sync: 1` (không thuộc CORS simple header nên form HTML truyền thống không thể gửi). Riêng `DELETE /api/account` đòi hỏi thêm JSON body `{ confirmation: "DELETE_MY_CLOUD_DATA" }`. |
| `T-S9` | Chặn truy cập `Host` header poisoning khi tạo `redirect_uri` | Trung bình | Đọc `GOOGLE_REDIRECT_URI` cố định từ Cloudflare secret/env (khớp chính xác console Google OAuth), không lắp ghép từ `X-Forwarded-Host` hoặc `Host` chưa kiểm soát. |

### T — Tampering (Giả mạo dữ liệu / Lệch đồng hồ / SQLi / Phá khóa bất biến)

| ID | Mối đe dọa | Mức độ | Biện pháp phòng thủ bắt buộc |
| --- | --- | --- | --- |
| `T-T1` | **SQL Injection** vào truy vấn D1 | Nghiêm trọng | 100% truy vấn dùng parameterized statement `env.DB.prepare('... WHERE user_id = ?').bind(...)`. Cấm nối chuỗi SQL từ input người dùng (kể cả `entityType`, `cursor`, `limit`). |
| `T-T2` | Xáo trộn `entityKey` / `subjectId` giữa cột envelope D1 và JSON `payload` | Cao | `SyncMutationInputSchema.superRefine` (`shared/sync-contract.ts`) đối chiếu bắt buộc khóa chính bên trong payload (`id` / `sessionId` / `attemptId` / `reportId` / `attemptEventId`) `=== mutation.entityKey`, `payload.subjectId === mutation.subjectId`, `app_settings` bắt buộc `subjectId = null` & `entityKey = 'singleton'`, và mọi entity khác bắt buộc `subjectId ∈ {'it3190', 'it3180', 'it3120'}`. |
| `T-T3` | Đẩy dữ liệu cấm (`customPdfs`, `readingProgress` với `isCustomPdf: true`, `zoomPercent`, trường local của `appSettings`) | Cao | `SyncEntityTypeSchema` loại trừ hoàn toàn `customPdfs`. `SyncedReadingProgressPayloadSchema` ép `isCustomPdf: z.literal(false)` + `.strict()` (cấm `zoomPercent`). `SyncedAppSettingsPayloadSchema` dùng `.strict()` (cấm `theme`, `fontSize`, `compactMode`, `lastVisitedRoute`, `lastSubjectId`, `schemaNoticeDismissed`). |
| `T-T4` | Sửa đổi điểm thi thử đã nộp hoặc phá snapshot đóng băng | Trung bình | Server gán `is_immutable = 1` cho `exam_attempt` ở trạng thái `submitted`/`expired` (và `SyncedExamAttemptPayloadSchema` bắt buộc có `submittedAt` + `snapshot`). Mọi `upsert` sau đó lên cùng `attemptId` bị từ chối trả `conflict`. |
| `T-T5` | Phá thứ tự xung đột bằng đồng hồ tương lai (ví dụ năm 2099) | Trung bình | Server kiểm tra `isHlcWithinDrift(mutation.hlc, serverTimeMs, 300_000)` (+5 phút tối đa). Mọi mutation vượt ngưỡng bị `rejected` với `INVALID_REQUEST`. |
| `T-T6` | Prototype pollution / XSS payload lưu trong ghi chú (`scratchpad`, `personalNote`, `bookmark.note`) | Trung bình | Validate chặt bằng Zod v4 (strip unknown keys, giới hạn độ dài từng chuỗi). React 19 tự động escape text node; không đưa ghi chú user vào `dangerouslySetInnerHTML`. Giữ `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, và khuyến nghị bật strict `Content-Security-Policy` đã chú thích sẵn tại `public/_headers:13`. |

### R — Repudiation (Chối bỏ / Truy vết sự cố)

| ID | Mối đe dọa | Mức độ | Biện pháp phòng thủ bắt buộc |
| --- | --- | --- | --- |
| `T-R1` | Không truy vết được lỗi sync hoặc hành vi bất thường mà vẫn phải bảo vệ PII | Thấp | Worker gắn `requestId` (`crypto.randomUUID().slice(0, 16)`) cho lỗi trả về và observability log. Log **chỉ** chứa `requestId`, `route`, `status`, `errorCode`, `userIdHash` (8 hex đầu), `deviceId`, `batchSize`, `durationMs` — **TUYỆT ĐỐI KHÔNG** log raw cookie, token, `code_verifier`, `GOOGLE_CLIENT_SECRET`, email, raw 32-char Cloudflare Account ID, hay nội dung `payload_json`. |
| `T-R2` | Ghi nhận thiết bị truy cập trái phép | Thấp | Lưu bảng `user_devices` (`device_id`, `label`, `first_seen_at_ms`, `last_seen_at_ms`) và xuất kèm trong `GET /api/account/export` để người dùng kiểm tra thiết bị đã đồng bộ. |

### I — Information Disclosure (Lộ dữ liệu chéo user / Cache / Shared device / Preview)

| ID | Mối đe dọa | Mức độ | Biện pháp phòng thủ bắt buộc |
| --- | --- | --- | --- |
| `T-I1` | **IDOR / Broken Object Level Authorization** (đọc/ghi/xóa dữ liệu người dùng khác) | Nghiêm trọng | `userId` **chỉ** lấy từ kết quả tra cứu `sessions.token_hash` của cookie đã xác thực phía server; **không** tồn tại tham số `userId` trong URL, query string hay request body của bất kỳ route `/api/sync/*` hoặc `/api/account*` nào. Mọi câu SQL `SELECT`/`INSERT`/`UPDATE`/`DELETE` trên `sync_records`, `sync_idempotency`, `user_sync_state`, `user_devices` đều có mệnh đề `WHERE user_id = ?` bắt buộc. |
| `T-I2` | **Cache poisoning / CDN hoặc trình duyệt cache nhầm phản hồi `/api/*`** | Cao | Mọi response từ `/api/*` gắn cứng `Cache-Control: no-store, private` và `Vary: Cookie`. Không dùng Cloudflare Cache API cho `/api/*`. Không trả header `Access-Control-Allow-Origin` wildcard hay `Access-Control-Allow-Credentials: true`. |
| `T-I3` | **Rò rỉ dữ liệu chéo tài khoản trên thiết bị dùng chung** | Cao | IndexedDB tách namespace riêng `exam_studio_v1` vs `exam_studio_acct_<sha256_24(userId)>` (tên DB không chứa email/PII). Logout cung cấp tùy chọn xóa sạch `exam_studio_acct_<hash24>`. Chuyển tài khoản đóng instance DB cũ, hủy in-flight async bằng `AbortController`, và bump `dataVersion`. Không lưu email/token vào `localStorage`. |
| `T-I4` | Người lạ phát hiện hoặc đăng nhập vào môi trường **Preview** (`exam-studio-sync-preview`) | Trung bình | Khi `APP_ENV === 'preview'`, mọi response (cả HTML SPA lẫn API) gắn `X-Robots-Tag: noindex, nofollow`. Hỗ trợ biến secret tùy chọn `PREVIEW_ALLOWED_EMAILS`: nếu được đặt, callback Google kiểm tra email (lowercase, exact match) — không nằm trong allowlist lập tức từ chối `403 PREVIEW_NOT_ALLOWED` (không tạo hàng trong `users` hay `sessions`). |
| `T-I5` | Rò rỉ tệp `/api/*` xuống fallback `/index.html` hoặc báo lỗi nội bộ stack trace | Thấp | Route `/api/*` xử lý tách biệt trước SPA fallback; route lạ trả JSON `404 NOT_FOUND`. Mọi exception không lường trước trả `500 INTERNAL_ERROR` kèm thông báo chung chung tiếng Việt + `requestId`, không trả stack trace SQLite/JS. |

### D — Denial of Service (DoS thân request / Vượt Free Tier)

| ID | Mối đe dọa | Mức độ | Biện pháp phòng thủ bắt buộc |
| --- | --- | --- | --- |
| `T-D1` | Body lớn / tấn công parse Zod v4 collection (`GHSA-mrhx-c7xc-m3w5`) | Cao | Đọc stream body tối đa **`512 KiB`** (`MAX_REQUEST_BODY_BYTES`) **thực tế trên bytes đọc được** (không chỉ tin header `Content-Length` có thể bị bỏ qua với chunked transfer) — cắt ngay và trả `413 PAYLOAD_TOO_LARGE` trước khi gọi `JSON.parse` hay Zod. Giới hạn batch `<= 50` mutations, mỗi payload `<= 256 KiB` (`measureUtf8Bytes` fast-fail trước `safeParse`), và cap mọi mảng/map (`questionIds <= 2500`, `perQuestion <= 500`, `answers <= 500`, `scratchpad <= 32k`, `filters <= 40 keys`). |
| `T-D2` | Spam request auth/sync đốt cạn 100k req/ngày hoặc 100k D1 writes/ngày | Cao | Rate limit nhẹ hai tầng (isolate in-memory token bucket chặn burst tức thì **0 D1 writes**, kết hợp D1 table `rate_limits` cho ngưỡng auth/mutating nhạy cảm):<br>- `/api/auth/google/start` & `callback`: 15 req / 15 phút / hashed-IP<br>- `/api/sync/push`: 30 req / phút / user (và 300 req / giờ / user)<br>- `/api/sync/pull` & `bootstrap`: 60 req / phút / user<br>- `/api/account/export`: 5 req / giờ / user<br>- `/api/account` (`DELETE`): 3 req / giờ / user<br>Vượt ngưỡng trả `429 RATE_LIMITED` kèm header `Retry-After`. |
| `T-D3` | Phình dung lượng D1 (500 MB Free Tier) bởi 1 tài khoản tạo hàng trăm nghìn record | Trung bình | Theo dõi `active_record_count` và `approx_bytes` trong `user_sync_state`. Áp soft cap **`15,000` bản ghi active** và **`16 MiB` tổng JSON/user**; vượt ngưỡng trả `QUOTA_EXCEEDED` (HTTP 403/507) và giữ toàn bộ dữ liệu local an toàn. Dọn lười `oauth_states` hết hạn, `sessions` hết hạn, `sync_idempotency` > 7 ngày, và tombstone > 180 ngày. |
| `T-D4` | Guest không đăng nhập gây cạn D1 reads | Cao | `GET /api/auth/session` trả `{ authenticated: false }` ngay khi request không mang cookie phiên — **0 câu truy vấn D1**. Static assets phục vụ thẳng bởi Workers Static Assets (**0 Worker invocations**). |

### E — Elevation of Privilege (Leo thang đặc quyền & Phụ thuộc chuỗi cung ứng)

| ID | Mối đe dọa | Mức độ | Biện pháp phòng thủ bắt buộc |
| --- | --- | --- | --- |
| `T-E1` | Không có vai trò admin trên API sync người dùng | Thấp | Mô hình single-role flat (`learner`): mọi tài khoản chỉ truy cập dữ liệu của chính mình. Không xây dựng endpoint quản trị hay SQL console từ xa. |
| `T-E2` | Lỗ hổng chuỗi cung ứng npm / thư viện OAuth lỗi thời | Trung bình | Đã thay `arctic@3.7.0` (deprecated) bằng **`oauth4webapi@3.8.9`** (OpenID Certified) + **`jose@6.3.1`**, và nâng `vitest` lên `5.1.2`. Hiện trạng đã kiểm chứng: **`npm audit = 0 vulnerabilities`** (prod & dev). Chạy `npm audit` lại ở gate phát hành. |

---

## 3. Quy tắc vệ sinh bí mật & PII (Checklist kiểm toán trước deploy)

- [ ] 0 raw API token, OAuth secret, cookie, hay chuỗi `GOCSPX-` trong source code, `wrangler*.jsonc`, docs, logs hoặc board messages.
- [ ] 0 raw 32-char Cloudflare Account ID trong repository (luôn che thành `S***@icloud.com's Account (...026e)`).
- [ ] 0 địa chỉ email cá nhân thật trong docs, code hoặc test fixture (test fixture chỉ dùng domain giả `@example.test`).
- [ ] `wrangler.preview.jsonc` chỉ chứa binding metadata không bí mật (`database_name: "exam-studio-sync-preview-db"`, UUID `9f838e39-e361-4998-be92-dbe06b1febbe`).
- [ ] `customPdfs` không có trong `SYNC_ENTITY_TYPES` và có unit test khẳng định bị từ chối ở cả client middleware lẫn `validateSyncPayloadForEntity()`.
