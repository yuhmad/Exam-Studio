# D1 Schema & Backend Sync API Report — Exam Studio v1.2.0

- **Ngày lập:** 2026-12-09
- **Nhánh phát triển:** `feature/cloud-sync` (workspace cô lập `exam-studio-cloud-sync`; **không** chạm production `wrangler.jsonc` hay workspace gốc `Exam Web`)
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)` (100% Free Tier)
- **Môi trường preview đích:** Worker `exam-studio-sync-preview`, D1 database `exam-studio-sync-preview-db` (region `APAC`, binding `DB`, UUID `9f838e39-e361-4998-be92-dbe06b1febbe`)
- **Phạm vi môn học cứng:** `it3190`, `it3180`, `it3120` (đối chiếu qua `shared/sync-contract.ts`, `SYNC_PROTOCOL_VERSION = 1`).
- **Tệp phạm vi backend đã tạo/cập nhật:**
  - `migrations/0001_init.sql`
  - `worker/sync.ts`
  - `worker/account.ts`
  - `worker/index.ts`

---

## 1. Tổng quan lược đồ D1 (`migrations/0001_init.sql`)

Tệp migration sử dụng **thuần SQLite DDL** (`CREATE TABLE IF NOT EXISTS` và `CREATE INDEX IF NOT EXISTS`), **không** chứa chỉ thị transactional `PRAGMA` để bảo đảm tương thích hoàn toàn khi chạy `wrangler d1 migrations apply` cả local lẫn remote. Migration có tính idempotent khi chạy lại.

### 1.1. Danh sách 8 bảng

| Bảng | Khóa chính (PK) | Ràng buộc chính (`CHECK` / `UNIQUE` / `FK`) | Mục đích |
| --- | --- | --- | --- |
| `users` | `id` (`TEXT`, UUID v4 nội bộ) | `UNIQUE (provider, provider_sub)`, `CHECK (email_verified IN (0, 1))`, `provider DEFAULT 'google'` | Định danh người dùng nội bộ tách khỏi email và ẩn `provider_sub`. |
| `oauth_states` | `state_hash` (`TEXT`, SHA-256) | Không FK (bản ghi tạm single-use TTL 10 phút) | Lưu `code_verifier` (PKCE), `nonce`, `return_to`, `device_id`, `expires_at_ms`. |
| `sessions` | `token_hash` (`TEXT`, SHA-256) | `user_id REFERENCES users(id) ON DELETE CASCADE` | Phiên opaque cookie phía server; không lưu raw token. |
| `user_devices` | `(user_id, device_id)` | `user_id REFERENCES users(id) ON DELETE CASCADE` | Metadata thiết bị đã kết nối phục vụ export/chẩn đoán. |
| `user_sync_state` | `user_id` | `user_id REFERENCES users(id) ON DELETE CASCADE`, `CHECK (current_rev >= 0)`, `CHECK (min_valid_rev >= 0)`, `CHECK (active_record_count >= 0)`, `CHECK (approx_bytes >= 0)` | Mốc revision đơn điệu, watermark compaction và bộ đếm dung lượng ước lượng theo user. |
| `sync_records` | `(user_id, entity_type, entity_key)` | `user_id REFERENCES users(id) ON DELETE CASCADE`, `CHECK (deleted IN (0, 1))`, `CHECK (is_immutable IN (0, 1))`, `CHECK (server_rev >= 1)` | Bảng hợp nhất cho 13 entity đồng bộ và tombstone (`deleted = 1`, `payload_json = NULL`). |
| `sync_idempotency` | `(user_id, idempotency_key)` | `user_id REFERENCES users(id) ON DELETE CASCADE` | Nhật ký chống ghi trùng lặp cho retry `POST /api/sync/push` (giữ tối thiểu 7 ngày). |
| `rate_limits` | `bucket_key` (`TEXT`) | `CHECK (count >= 0)` | Bộ đếm fixed-window theo IP hash hoặc `u:<userId>:<route>`. |

### 1.2. Chi tiết cột từng bảng

- **`users`**: `id TEXT`, `provider TEXT NOT NULL DEFAULT 'google'`, `provider_sub TEXT NOT NULL`, `email TEXT NOT NULL`, `email_verified INTEGER NOT NULL`, `display_name TEXT`, `avatar_url TEXT`, `created_at_ms INTEGER NOT NULL`, `updated_at_ms INTEGER NOT NULL`.
- **`oauth_states`**: `state_hash TEXT`, `code_verifier TEXT NOT NULL`, `nonce TEXT NOT NULL`, `return_to TEXT NOT NULL`, `device_id TEXT`, `expires_at_ms INTEGER NOT NULL`, `created_at_ms INTEGER NOT NULL`.
- **`sessions`**: `token_hash TEXT`, `user_id TEXT NOT NULL`, `device_id TEXT`, `user_agent_short TEXT`, `created_at_ms INTEGER NOT NULL`, `last_seen_at_ms INTEGER NOT NULL`, `idle_expires_at_ms INTEGER NOT NULL`, `expires_at_ms INTEGER NOT NULL`.
- **`user_devices`**: `user_id TEXT NOT NULL`, `device_id TEXT NOT NULL`, `label TEXT`, `first_seen_at_ms INTEGER NOT NULL`, `last_seen_at_ms INTEGER NOT NULL`.
- **`user_sync_state`**: `user_id TEXT`, `current_rev INTEGER NOT NULL DEFAULT 0`, `min_valid_rev INTEGER NOT NULL DEFAULT 0`, `active_record_count INTEGER NOT NULL DEFAULT 0`, `approx_bytes INTEGER NOT NULL DEFAULT 0`, `last_compacted_at_ms INTEGER`, `updated_at_ms INTEGER NOT NULL`.
- **`sync_records`**: `user_id TEXT NOT NULL`, `entity_type TEXT NOT NULL`, `entity_key TEXT NOT NULL`, `subject_id TEXT` (`NULL` chỉ cho `app_settings`; còn lại `it3190 | it3180 | it3120`), `deleted INTEGER NOT NULL DEFAULT 0`, `is_immutable INTEGER NOT NULL DEFAULT 0`, `payload_json TEXT`, `payload_bytes INTEGER NOT NULL DEFAULT 0`, `server_rev INTEGER NOT NULL`, `hlc TEXT NOT NULL`, `schema_version INTEGER NOT NULL DEFAULT 1`, `updated_by_device_id TEXT NOT NULL`, `updated_at_ms INTEGER NOT NULL`, `deleted_at_ms INTEGER`.
- **`sync_idempotency`**: `user_id TEXT NOT NULL`, `idempotency_key TEXT NOT NULL`, `entity_type TEXT NOT NULL`, `entity_key TEXT NOT NULL`, `status TEXT NOT NULL`, `server_rev INTEGER`, `created_at_ms INTEGER NOT NULL`.
- **`rate_limits`**: `bucket_key TEXT`, `window_start_ms INTEGER NOT NULL`, `count INTEGER NOT NULL`.

### 1.3. Danh sách 7 chỉ mục (Indexes)

| Index | Bảng | Cột | Truy vấn tối ưu hóa |
| --- | --- | --- | --- |
| `idx_oauth_states_expires` | `oauth_states` | `(expires_at_ms)` | Dọn state OIDC hết hạn. |
| `idx_sessions_user` | `sessions` | `(user_id)` | Đếm / thu hồi toàn bộ phiên của 1 user (`logout?all=1`, `DELETE /api/account`). |
| `idx_sessions_expires` | `sessions` | `(expires_at_ms)` | Dọn phiên hết hạn. |
| `idx_sync_records_pull` | `sync_records` | `(user_id, server_rev)` | `GET /api/sync/pull` theo `server_rev > ? ORDER BY server_rev ASC LIMIT ?`. |
| `idx_sync_records_tombstone` | `sync_records` | `(user_id, deleted, deleted_at_ms)` | Quét `MAX(server_rev)` và xóa lười tombstone quá hạn. |
| `idx_sync_idempotency_created` | `sync_idempotency` | `(user_id, created_at_ms)` | Xóa lười bản ghi idempotency quá 7 ngày theo user. |
| `idx_rate_limits_window` | `rate_limits` | `(window_start_ms)` | Dọn bucket rate limit cũ. |

*(Lưu ý: `GET /api/sync/bootstrap` phân trang theo keyset `(entity_type, entity_key)` dùng trực tiếp khóa chính B-tree `PRIMARY KEY (user_id, entity_type, entity_key)` nên không cần thêm chỉ mục dư thừa tốn dung lượng ghi D1.)*

---

## 2. Các bất biến kỹ thuật & cơ chế bảo vệ D1 (`worker/sync.ts`, `worker/account.ts`, `worker/index.ts`)

1. **Giới hạn 100 tham số ràng buộc (bound parameters) của Cloudflare D1:**
   - Hằng số `D1_KEY_LOOKUP_CHUNK_SIZE = 20`.
   - Truy vấn `sync_idempotency`: tối đa `1 + 20 = 21` tham số (`<= 100`).
   - Truy vấn khóa tổ hợp `sync_records` (`(entity_type = ? AND entity_key = ?) OR ...`): tối đa `1 + 20 * 2 = 41` tham số (`<= 100`).
   - Toàn bộ câu SQL đều dùng `.bind(...)` có tham số; không nội suy dữ liệu người dùng vào chuỗi SQL.
2. **Cách ly danh tính & xoay cookie phiên:**
   - `userId` luôn được suy ra duy nhất từ `authenticateRequest(request, env, deps)`, không bao giờ đọc từ body/query/header.
   - Khi `status === 'invalid'`, trả `401 UNAUTHORIZED` kèm `Set-Cookie: clearCookieHeader`. Khi `status === 'none'`, trả `401 UNAUTHORIZED`.
   - Khi sliding rotation phát sinh `auth.setCookieHeader`, header `Set-Cookie` được gắn xuyên suốt cả phản hồi thành công lẫn lỗi (`400`, `409`, `410`, `429`, `500`, `503`), ngoại trừ `DELETE /api/account` thành công (luôn phát cookie xóa phiên).
3. **Phân lát revision theo OCC (`POST /api/sync/push`):**
   - Kiểm tra CSRF 3 lớp (`verifyCsrfForMutation`), xác thực, rate limit (`u:<userId>:push`), đọc raw body giới hạn `MAX_REQUEST_BODY_BYTES` (512 KiB), xác thực `SyncPushRequestSchema` (tối đa 15 chuỗi lỗi Zod đã làm sạch, không echo payload).
   - Kiểm tra phòng thủ từng mutation: `entityType ∈ SYNC_ENTITY_TYPES`, chặn `reading_progress` có `isCustomPdf === true`, kiểm tra drift tương lai `isHlcWithinDrift(m.hlc, serverTimeMs)` (`<= 5 phút`), kiểm tra dung lượng UTF-8 `<= MAX_SINGLE_RECORD_BYTES` (256 KiB), và soft cap tài khoản (`15,000` active records, `16 MiB` `approx_bytes` — luôn cho phép `delete` để giải phóng dung lượng).
   - Vòng thử lại tối đa `3` lần trên `UPDATE user_sync_state SET current_rev = ?, active_record_count = MAX(0, active_record_count + ?), approx_bytes = MAX(0, approx_bytes + ?), updated_at_ms = ? WHERE user_id = ? AND current_rev = ?`. Hết 3 lần trả `409 CONFLICT` có `Retry-After: 1`.
   - Đánh giá tuần tự từng mutation trong batch có theo dõi `seenIdempotency` và `simulatedRecords` nội bộ batch.
   - Ghi nguyên tử `sync_records`, `sync_idempotency` (`INSERT OR IGNORE`) và upsert `user_devices` qua `env.DB.batch([...])`.
   - Mỗi câu ghi `sync_records` được bảo vệ (`ON CONFLICT DO NOTHING` cho bản ghi mới; `ON CONFLICT DO UPDATE ... WHERE sync_records.server_rev = ? AND sync_records.is_immutable = 0` cho bản ghi đã tồn tại). Nếu gặp trường hợp hiếm `meta.changes === 0` (chẳng hạn worker trước dừng đột ngột giữa bước reserve và `batch`), handler xóa dòng `sync_idempotency` tương ứng, phát `UPDATE user_sync_state` bù trừ đúng `active_record_count` và `approx_bytes` đã đặt chỗ cho các `racedPlans` trong cùng `db.batch`, đọc lại bản mới nhất từ D1 và hạ trạng thái item đó sang `conflict` kèm `serverRecord`.
   - `GET /api/sync/pull` giữ `nextCursor = lastReturned ? lastReturned.serverRev : query.cursor` (không nhảy vọt lên `state.current_rev`) để tránh bỏ sót revision đang được request push song song đặt chỗ nhưng chưa commit `db.batch`.
   - Khi `appliedCount === 0` và không có `duplicate` (toàn bộ `conflict`/`rejected`), bỏ qua lượt ghi `user_devices` để tiết kiệm write quota D1.
4. **Bất biến dữ liệu (`is_immutable = 1`):**
   - Gán `is_immutable = 1` cho `practice_attempt` (`op === 'upsert'`) và `exam_attempt` ở trạng thái đóng (`submitted` | `expired`).
   - Khi `existingRow.is_immutable === 1`:
     - `practice_attempt` `upsert` trên dòng đang sống (`deleted === 0`): trả `status: 'duplicate'` cùng `serverRev` hiện có (append-only, không tăng `current_rev`).
     - `exam_attempt` đã đóng hoặc bất kỳ `delete` nào trên bản ghi `is_immutable === 1`: trả `status: 'conflict'` kèm `serverRev` và toàn bộ `serverRecord`.
5. **Lazy Compaction (tối đa 1 lần / 24 giờ / user):**
   - Thực thi an toàn trong `handleSyncBootstrap` và `handleSyncPush` (nuốt lỗi non-fatal và log có cấu trúc để không chặn đồng bộ hợp lệ).
   - Truy vấn `MAX(server_rev)` của tombstone quá `tombstoneRetentionDays` (mặc định 180 ngày).
   - Trong cùng `env.DB.batch([...])`: **nâng `min_valid_rev = MAX(min_valid_rev, maxPurgedRev)` trước**, sau đó mới `DELETE FROM sync_records WHERE user_id = ? AND deleted = 1 AND deleted_at_ms IS NOT NULL AND deleted_at_ms < ? AND server_rev <= ?`, đồng thời xóa `sync_idempotency` cũ hơn 7 ngày.
   - Khi `GET /api/sync/pull` gọi với `cursor > 0 && cursor < min_valid_rev` (hoặc `GET /api/sync/bootstrap` với `includeTombstones=1` và `0 < snapshotRev < min_valid_rev`), trả `410 Gone` (`code: 'CURSOR_EXPIRED'`, `minValidRev`).
6. **Keyset Bootstrap & Cursor Pull:**
   - `GET /api/sync/bootstrap` neo `snapshotRev = Math.min(query.snapshotRev ?? state.current_rev, state.current_rev)`, kiểm tra nghiêm ngặt cursor base64url JSON `{ t, k }` bằng Zod `.strict()` (cursor sai trả `400 INVALID_REQUEST`), và chỉ gắn `totalActiveRecords` ở trang đầu (`!query.cursor`).
   - Chặn lỗi ép kiểu chuỗi rỗng / `null` sang `0` của `z.coerce.number()` bằng kiểm tra `/^\d+$/` trước khi gọi Zod cho `cursor`, `snapshotRev`, `limit`.
7. **Account Export & Delete (`worker/account.ts`):**
   - `GET /api/account/export`: chỉ chọn rõ 6 trường công khai của `AuthUserProfile` (tuyệt đối không xuất `provider_sub` hay `token_hash`), gắn header `Content-Disposition: attachment; filename="exam-studio-cloud-export-YYYY-MM-DD.json"`.
   - `DELETE /api/account`: yêu cầu CSRF + xác thực + rate limit (`u:<userId>:delete`) + body `<= 4096` bytes khớp chính xác `{ "confirmation": "DELETE_MY_CLOUD_DATA" }`. Thực hiện `env.DB.batch([...])` xóa theo thứ tự **con trước, cha sau** (`sync_idempotency` -> `sync_records` -> `user_sync_state` -> `user_devices` -> `sessions` -> `users`), luôn ràng buộc `WHERE user_id = ?` (hoặc `WHERE id = ?`), sau đó xóa cookie phiên.
8. **Worker API Router & bảo toàn v1.1.0 (`worker/index.ts`):**
   - Mọi đường dẫn `/api` hoặc `/api/*` (kể cả viết hoa hoặc nhiều dấu `/`) được chặn **trước** kiểm tra `GET`/`HEAD` và SPA fallback; đường dẫn chứa `..`, `%2e`, `%2f`, `\`, `//` hoặc không khớp chính xác `API_ROUTES` trả JSON `404 NOT_FOUND` (không bao giờ rơi về `/index.html`).
   - Sai HTTP method (bao gồm `OPTIONS /api/*`) trả JSON `405 METHOD_NOT_ALLOWED` kèm header `Allow` và **không** có `Access-Control-Allow-Origin`.
   - Toàn bộ hành vi v1.1.0 cho đường dẫn ngoài `/api/*` được giữ nguyên (`GET`/`HEAD` only, `isNonSpaPath` trả `404 text/plain`, non-navigation fetch trả `404 text/plain`, SPA fallback `/index.html` giữ nguyên `SECURITY_HEADERS` + `Cache-Control: public, max-age=0, must-revalidate`).
   - Trên môi trường `parseAppEnv(env) === 'preview'`, bổ sung `X-Robots-Tag: noindex, nofollow` cho cả phản hồi `text/plain` (404/405) và SPA fallback `/index.html`.
9. **Xử lý lỗi D1:**
   - Lỗi quota/transient (`isD1QuotaOrTransientError`) trả `503 QUOTA_EXCEEDED` kèm `retryAfterSeconds: 60` và header `Retry-After: 60`.
   - Lỗi bất ngờ ghi log JSON rút gọn (`errorName` qua `logWorkerEvent`) và trả `500 INTERNAL_ERROR` chung, không lộ stack trace, SQL hay PII.

---

## 3. Quy tắc rollout & tương thích ngược migration

1. **Áp dụng migration trước khi deploy Worker mới (expand-then-contract):**
   - Local preview: `npx wrangler d1 migrations apply exam-studio-sync-preview-db --config wrangler.preview.jsonc --local`
   - Remote preview (do coordinator thực hiện): `npx wrangler d1 migrations apply exam-studio-sync-preview-db --config wrangler.preview.jsonc --remote`
2. **Chỉ thêm mới (append-only migrations):** Không sửa nội dung `migrations/0001_init.sql` sau khi đã áp dụng lên môi trường preview/production; mọi thay đổi tương lai phải tạo `0002_<name>.sql`, `0003_<name>.sql`, ...
3. **Mở rộng `entity_type` không cần tái tạo bảng:** Cột `sync_records.entity_type` không khóa `CHECK (entity_type IN (...))` cứng ở SQLite mà xác thực tại `shared/sync-contract.ts`, cho phép thêm entity mới ở v1.3+ mà vẫn đọc an toàn dữ liệu cũ.
4. **Hỗ trợ tiến hóa payload:** Cột `sync_records.schema_version` đi kèm mỗi bản ghi để nâng cấp schema tương thích ngược mà không mất dữ liệu đồng bộ cũ.
5. **Cô lập rollback:** Production Worker `exam-studio` (`wrangler.jsonc`) chưa gắn D1 và không bị chỉnh sửa trong Wave S3.

---

## 4. Kết quả kiểm tra cục bộ

- **SQLite in-memory DDL check** (`/opt/anaconda3/bin/python3` + `sqlite3`):
  - Xác nhận không chứa từ khóa `PRAGMA`.
  - Chạy `executescript(sql)` **2 lần liên tiếp** thành công (idempotent).
  - Xác nhận đủ **8 bảng** (`oauth_states`, `rate_limits`, `sessions`, `sync_idempotency`, `sync_records`, `user_devices`, `user_sync_state`, `users`) và **7 chỉ mục** (`idx_oauth_states_expires`, `idx_rate_limits_window`, `idx_sessions_expires`, `idx_sessions_user`, `idx_sync_idempotency_created`, `idx_sync_records_pull`, `idx_sync_records_tombstone`).
  - Xác nhận `ON DELETE CASCADE` xóa sạch `sync_records` và `user_sync_state` khi xóa hàng trong `users`, và các ràng buộc `CHECK` từ chối giá trị ngoài miền (`email_verified = 2`, `current_rev = -1`, `deleted = 2`, `is_immutable = 2`, `server_rev = 0`, `rate_limits.count = -1`).
- **ESLint:** `npx eslint --max-warnings=0 worker/sync.ts worker/account.ts worker/index.ts` → **PASS** (0 errors, 0 warnings).
- **TypeScript (`npx tsc -p tsconfig.worker.json --noEmit`):** **0 lỗi** trong toàn bộ file thuộc quyền sở hữu backend (`worker/sync.ts`, `worker/account.ts`, `worker/index.ts`) và khớp kiểu hoàn toàn với `worker/types.ts`, `worker/http.ts`, `worker/rateLimit.ts`, `worker/auth.ts`. *(Ghi nhận duy nhất 1 lỗi ngoài phạm vi file tại `worker/http.ts(12,54)` do thiếu `ignoreBOM: false` trong `new TextDecoder('utf-8', { fatal: true })` theo `@cloudflare/workers-types` — đã để `@auth-dev` tự xử lý theo phân quyền file.)*
