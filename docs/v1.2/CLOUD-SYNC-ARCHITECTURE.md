# Cloud Sync Architecture — Exam Studio v1.2.0

- **Ngày ban hành:** 2026-12-09
- **Phạm vi:** Thêm đăng nhập Google tùy chọn (opt-in) và đồng bộ tiến độ học tập đa thiết bị offline-first cho **Exam Studio v1.2.0** (3 môn duy nhất: `it3190`, `it3180`, `it3120`).
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)` — **chế độ 100% Free Tier**, tuyệt đối không bật billing hay nâng cấp tự động.
- **Môi trường:**
  - Production hiện tại (giữ nguyên cho tới khi qua đủ release gates): Worker `exam-studio` (`https://exam-studio.exam-studio.workers.dev`), version baseline `c923e68e-602f-45d4-8341-7c26d7cfd5a5` (`v1.1.0`, commit `d162be605ee2da094d39ca589c7f7278fdc03287`).
  - Preview Cloud Sync cô lập (`wrangler.preview.jsonc`): Worker `exam-studio-sync-preview` (`https://exam-studio-sync-preview.exam-studio.workers.dev`), D1 database `exam-studio-sync-preview-db` (region `APAC`, binding `DB`, UUID `9f838e39-e361-4998-be92-dbe06b1febbe`).
- **Hợp đồng nguồn chân lý duy nhất:** `shared/sync-contract.ts` (`@shared/sync-contract`, pure ESM chỉ phụ thuộc `zod@^4.6.7`).

---

## 1. Nguyên tắc thiết kế cốt lõi

1. **Offline-first & Guest-first:** Không đăng nhập vẫn dùng được 100% tính năng học tập như v1.1.0 trên `exam_studio_v1`. Khi trình duyệt không có cookie phiên, `GET /api/auth/session` trả ngay `{ authenticated: false }` mà **không đọc D1 (0 rows read)**; thậm chí SPA chỉ gọi kiểm tra phiên 1 lần khi khởi động (và không polling nền).
2. **Same-origin tuyệt đối:** Frontend SPA static assets và `/api/*` phục vụ từ cùng origin Cloudflare Worker. Không cần CORS wildcard, không lưu access/refresh token trong `localStorage` hay `sessionStorage`.
3. **Bảo toàn biên giới dữ liệu gốc & PDF cục bộ:** `customPdfs` binary `Blob` và `readingProgress` có `isCustomPdf === true` không bao giờ đi vào outbox, payload mạng hay D1.
4. **Hợp đồng bất biến & an toàn xung đột:** Không dùng full-DB snapshot overwrite, không dùng blanket LWW theo đồng hồ thiết bị. Mọi mutation gắn HLC, `idempotencyKey`, và `baseServerRev` theo optimistic concurrency trên từng `(user_id, entity_type, entity_key)`.
5. **Tác động tối thiểu vào UI hiện hữu:** Dùng transparent `db` Proxy theo namespace kết hợp Dexie 4 DBCore middleware để ghi outbox nguyên tử trong cùng transaction IndexedDB với lời gọi ghi của ứng dụng.

---

## 2. Kiến trúc tổng thể

```mermaid
flowchart LR
  subgraph Browser["Browser (Offline-First SPA — React 19 + Vite 6)"]
    UI["Pages & Components\n(dataVersion + liveQuery)"]
    AuthCtx["Auth & Sync Context\n(debounce 5s, retry backoff, 0 idle poll)"]
    DbProxy["Transparent db Proxy\n(src/storage/db.ts)"]
    MW["Dexie 4 DBCore Middleware\n(tx store inject + atomic outbox + HLC)"]
    IDBGuest[("IndexedDB\nexam_studio_v1\n(Guest)")]
    IDBAcct[("IndexedDB\nexam_studio_acct_<sha256_24>\n(Signed-in Account)")]
    Engine["Sync Engine\n(bootstrap, push<=50, pull<=100,\nper-entity deterministic merge)"]
    UI --> DbProxy
    DbProxy --> MW
    MW --> IDBGuest
    MW --> IDBAcct
    Engine <--> IDBAcct
    AuthCtx --> Engine
    AuthCtx --> UI
  end

  subgraph Edge["Cloudflare Worker (Same-Origin, Free Tier)"]
    Assets["Workers Static Assets\n(./dist — UNMETERED, 0 invocations)"]
    Router["worker/index.ts\n/api/* -> API Router\nnon-SPA -> strict 404\nSPA nav -> /index.html"]
    AuthMod["Auth Module\noauth4webapi@3.8.9 + jose@6.3.1\nOpaque SHA-256 cookie sessions"]
    SyncMod["Sync Module\nZod v4 (@shared/sync-contract)\nCSRF/Origin + Rate Limit + OCC"]
    Router --> AuthMod
    Router --> SyncMod
  end

  subgraph Data["Persistence & Identity"]
    D1[("Cloudflare D1 (SQLite, APAC)\nusers, sessions, user_devices,\nuser_sync_state, sync_records,\nsync_idempotency, oauth_states,\nrate_limits")]
    Google["Google OIDC\n(Authorization Code + PKCE + JWKS)"]
  end

  Browser -- "Static files (/, /assets/*, /packs/*, /figures/*)" --> Assets
  Engine -- "HTTPS same-origin /api/sync/*\nCookie + X-Exam-Studio-Sync: 1" --> Router
  AuthCtx -- "HTTPS /api/auth/*" --> Router
  AuthMod <--> Google
  AuthMod <--> D1
  SyncMod <--> D1
```

---

## 3. Architecture Decision Records (ADRs)

*(Tiếp nối `ADR-001`..`ADR-013` đã ghi nhận trong `docs/DECISIONS.md`.)*

### ADR-014: Cloudflare Workers + D1 Free Tier Same-Origin
- **Trạng thái:** Accepted (2026-12-09)
- **Bối cảnh:** Exam Studio v1.1.0 đã vận hành trên Cloudflare Workers Static Assets (`wrangler.jsonc`, `not_found_handling: "none"`). Cần bổ sung auth + sync backend mà không phát sinh chi phí, không yêu cầu thẻ thanh toán, không tách subdomain/CORS phức tạp, và không ảnh hưởng static assets miễn phí không giới hạn.
- **Quyết định:** Mở rộng cùng Cloudflare Worker để định tuyến `/api/*` sang API handler nội bộ nối trực tiếp tới **Cloudflare D1** (binding `DB`, đặt ở region `APAC` gần người dùng Việt Nam). Trong giai đoạn phát triển/kiểm thử v1.2.0, triển khai cô lập hoàn toàn qua `wrangler.preview.jsonc` (`exam-studio-sync-preview` + `exam-studio-sync-preview-db`). Không thêm KV, Durable Objects, Queues hay R2 để giữ kiến trúc gọn và tránh phát sinh quota/card gate.
- **Hệ quả:** Mọi tệp tĩnh khớp `./dist` vẫn bypass Worker (0 invocation). Toàn bộ logic push/pull phải tối ưu số dòng đọc/ghi D1 (dùng batch SQL `DB.batch([...])`, chỉ mục chặt theo `(user_id, server_rev)`, 0 polling rảnh) và chịu lỗi thanh lịch khi chạm hạn mức ngày (`HTTP 429` / `503`).

### ADR-015: Google OIDC Authorization Code + PKCE (`oauth4webapi@3.8.9` + `jose@6.3.1`) & Opaque SHA-256 Cookie Sessions
- **Trạng thái:** Accepted (2026-12-09)
- **Bối cảnh:** Cần đăng nhập Google an toàn trên runtime Cloudflare Workers (Web Crypto chuẩn, không phụ thuộc Node `crypto`/TCP socket). Thư viện `arctic@3.7.0` đã bị đánh dấu deprecated; đồng thời phiên người dùng cần hỗ trợ thu hồi tức thời (logout, xóa tài khoản, phát hiện đánh cắp) thay vì stateless JWT kéo dài.
- **Quyết định:**
  - Dùng **`oauth4webapi@3.8.9`** (đạt chứng nhận OpenID Certified, active maintenance, thay thế `arctic@3.7.0`) cho luồng OAuth 2.0 / OIDC Authorization Code Flow với **PKCE (`S256`)**, `state` và `nonce` sinh từ `crypto.getRandomValues` (256-bit), lưu tạm server-side trong bảng `oauth_states` (hoặc cookie HttpOnly ngắn hạn ràng buộc chéo với hash lưu D1, TTL 10 phút, **single-use** xóa ngay khi callback).
  - Dùng **`jose@6.3.1`** để xác minh chữ ký ID Token bằng Google JWKS (cache nhẹ trong bộ nhớ isolate theo `Cache-Control`), kiểm tra nghiêm ngặt `iss` (`https://accounts.google.com` hoặc `accounts.google.com`), `aud === GOOGLE_CLIENT_ID`, `exp`, `iat`, `nonce`, `sub`, và yêu cầu `email_verified === true`. *(Ghi nhận bảo mật: tổ hợp `oauth4webapi@3.8.9` + `jose@6.3.1` cùng nâng cấp `vitest@5.1.2` đạt `npm audit = 0 vulnerabilities` trên cả prod và dev.)*
  - Không lưu Google access/refresh token vào D1 (chỉ dùng Google làm identity provider lúc đăng nhập). Scope tối giản: `openid email profile`.
  - Tạo khóa nội bộ `users.id` (UUID v4) ánh xạ duy nhất từ `(provider = 'google', provider_sub = sub)` — không dùng email làm khóa chính (vì Google account có thể đổi email hiển thị) và không phơi bày raw `sub` ra client.
  - Phiên đăng nhập là **opaque random token 32 bytes** (base64url, 256-bit entropy). Trình duyệt giữ token trong cookie `__Host-es_session` (trên HTTPS; trên `http://localhost` dev tự hạ tên `es_session` không có `Secure` vì trình duyệt cấm prefix `__Host-` trên HTTP): `HttpOnly; Secure; SameSite=Lax; Path=/`. D1 **chỉ lưu `SHA-256(rawToken)`** (`sessions.token_hash`).
  - TTL mặc định (`wrangler.preview.jsonc`): absolute **14 ngày** (`SESSION_TTL_DAYS`), idle **7 ngày** (`SESSION_IDLE_DAYS`), sliding rotation gia hạn `idle_expires_at` tối đa 1 lần mỗi 24 giờ (tránh ghi D1 trên mỗi request đọc) và xoay hẳn `token_hash` khi quá 50% idle window.
- **Hệ quả:** Có thể revoke phiên lập tức bằng 1 câu `DELETE FROM sessions`, zero token trong JS runtime (miễn nhiễm đọc trộm token qua XSS lưu `localStorage`), nhưng mỗi `/api/*` request có cookie tốn 1 câu `SELECT` theo primary key `token_hash` (1 row read).

### ADR-016: Cô lập IndexedDB theo Namespace + Transparent `db` Proxy + Dexie 4 DBCore Atomic Outbox Middleware
- **Trạng thái:** Accepted (2026-12-09)
- **Bối cảnh:** Thiết bị dùng chung (máy thư viện, máy bạn bè, hoặc người dùng có 2 tài khoản Google cá nhân/trường) tuyệt đối không được trộn lẫn dữ liệu học tập hay `customPdfs` giữa guest, Account A và Account B. Tuy nhiên, hơn 15 file trong `src/` đang import trực tiếp singleton `db` từ `@/storage/db`.
- **Quyết định:**
  - **Quy ước đặt tên IndexedDB:**
    - Guest (mặc định, tương thích 100% v1.1.0): `exam_studio_v1`
    - Tài khoản đã đăng nhập: `exam_studio_acct_<sha256_24(userId)>` (24 ký tự hex đầu của `SHA-256(userId)`, 96-bit chống va chạm, không chứa email/PII trong tên DB trên đĩa).
  - **Transparent `db` Proxy:** `src/storage/db.ts` duy trì `activeDb: ExamStudioDatabase` nội bộ và export `db` là `Proxy` chuyển tiếp mọi property/table/method call (bind method đúng `this = activeDb`, đặc biệt `transaction`, `open`, `close`, `table`) tới `activeDb`. Khi đổi namespace, đóng nhẹ (hoặc tách tham chiếu sau khi hoàn tất hàng đợi ghi đang chạy), chuyển `activeDb` sang instance mới, cập nhật `localStorage['exam-studio:active-namespace']`, rồi gọi `bumpDataVersion()` + `reloadSettings()`.
  - **Dexie v2 additive stores** (áp dụng cho cả guest và account DB; với guest middleware tắt ở chế độ passthrough nên không tích tụ outbox thừa):
    - `practiceAttempts`: `'attemptEventId, subjectId, [subjectId+questionId], questionId, attemptedAt'`
    - `_syncOutbox`: `'outboxId, &[entityType+entityKey], entityType, subjectId, hlc, createdAt, nextRetryAt'`
    - `_syncMeta`: `'key'` (lưu `lastPulledRev`, `minValidRev`, `lastHlc`, `serverClockOffsetMs`, `bootstrapCursor`, `bootstrapSnapshotRev`, `bootstrapCompleted`, `lastSyncedAt`, `lastError`)
    - `_syncTombstones`: `'[entityType+entityKey], entityType, subjectId, hlc, deletedAt'` (lưu 180 ngày cục bộ để chống hồi sinh khi bootstrap/merge offline)
    - `_syncConflicts`: `'conflictId, [entityType+entityKey], entityType, subjectId, status, createdAt'` (lưu remote draft hoặc thông tin clone mock attempt chờ người dùng xem xét)
    - `_migrationJournal`: `'id'` (nhật ký idempotent cho di chuyển guest -> account, xem `DATA-MIGRATION-PLAN.md`)
  - **Dexie 4 DBCore Atomic Outbox Middleware (`db.use({ stack: 'dbcore', name: 'examStudioSyncOutbox', create })`):**
    - Ghi nhận mutation (`add`, `put`, `delete`, `deleteRange`) trên 12 bảng đồng bộ + `practiceAttempts` vào `_syncOutbox` (coalesce theo khóa duy nhất `[entityType+entityKey]`) **trong cùng một IndexedDB readwrite transaction** với mutation gốc — đảm bảo không bao giờ xảy ra trạng thái "đã lưu local nhưng mất outbox" khi sập tab hay cúp điện.
    - **Yêu cầu kỹ thuật bắt buộc của Dexie 4:** Trong hook `transaction(tables, mode, options)`, hễ `mode === 'readwrite'` và `tables` có chứa ít nhất 1 bảng đồng bộ (và ngữ cảnh không mang cờ bypass nội bộ `isApplyingRemoteSync`), middleware **bắt buộc mở rộng danh sách `tables`** thêm `'_syncOutbox'`, `'_syncMeta'`, và `'_syncTombstones'` trước khi gọi `downlevelDatabase.transaction(...)`. Nếu thiếu bước này, IndexedDB sẽ ném `NotFoundError`.
    - **Bypass vòng lặp phản hồi (no echo loop):** Khi sync engine ghi dữ liệu kéo từ server hoặc hoàn tất replay migration, nó đặt flag `trans` cục bộ (AsyncLocal/Dexie `PSD` hoặc cờ gắn vào transaction options custom như `suppressSyncOutbox: true`) — tuyệt đối **không** dùng biến boolean global dễ dính race condition với thao tác click của người dùng song song!
    - **Xử lý `delete` / `deleteRange` (kể cả `.clear()` và `.where('subjectId').equals(...).delete()`):** Đọc trước danh sách key (và với `readingProgress`, đọc thêm `isCustomPdf` để bỏ qua hàng `true`) bên trong chính transaction `rw` trước khi xóa; sau đó phát entry `op: 'delete'`, `payload: null` với `tickHlc()` mới nhất vào `_syncOutbox` và ghi `_syncTombstones`.
    - **Xử lý `PARTIAL_SYNC`:** Với `appSettings`, so sánh bản cũ và bản mới trong transaction — nếu **chỉ** đổi trường local (`theme`, `fontSize`, `compactMode`, `lastVisitedRoute`, `lastSubjectId`, `schemaNoticeDismissed`), **không** tạo entry `_syncOutbox`. Nếu đổi `examDates.*` hoặc `dailyMinutes.*`, chỉ bump `fieldClocks` cho đúng field thay đổi rồi chiếu qua `projectAppSettingsForSync()`. Với `readingProgress`, bỏ qua hoàn toàn nếu `isCustomPdf === true`, bỏ qua nếu chỉ đổi `zoomPercent`, và chiếu qua `projectReadingProgressForSync()`.
    - **Cấp HLC đơn điệu:** Luôn cấp HLC bằng `tickHlc(lastHlc, Date.now() + serverClockOffsetMs, deviceShort8)` trong middleware — khắc phục triệt để case `BookmarksPage.tsx:384` Undo toast ghi lại `snapshot.updatedAt` cũ.
- **Hệ quả:** Không phải viết lại lời gọi Dexie tại 15 trang. Cần viết thêm test tích hợp trên `fake-indexeddb` kiểm chứng `tx` auto-injection, không echo loop khi thao tác user chạy đồng thời với sync pull, và xóa hàng loạt `clear()` / `bulkDelete()`.

### ADR-017: Server-Issued Monotonic Cursor (`current_rev`) + HLC + Tombstone 180 Ngày + `min_valid_rev`
- **Trạng thái:** Accepted (2026-12-09)
- **Bối cảnh:** Nếu dùng `updated_at` timestamp làm cursor pull incremental, lệch đồng hồ client hoặc hai ghi xảy ra cùng millisecond sẽ làm thiết bị bỏ sót bản ghi (silent drift). Nếu giữ tombstone vĩnh viễn, D1 tăng dung lượng vô hạn; nếu xóa tombstone âm thầm, thiết bị offline lâu ngày sẽ không thấy lệnh xóa và hồi sinh dữ liệu.
- **Quyết định:**
  - Mỗi người dùng có đúng 1 hàng `user_sync_state(user_id PK, current_rev INT, min_valid_rev INT, last_compacted_at_ms INT, updated_at_ms INT)`.
  - Mỗi mutation `applied` tăng `user_sync_state.current_rev` lên `+1` **nguyên tử phía server** bên trong D1 batch/transaction (kèm optimistic guard trên `user_sync_state` nếu cần serialize cạnh tranh giữa 2 request push song song cùng `user_id`), và gán đúng số đó cho `sync_records.server_rev`.
  - `GET /api/sync/pull?cursor=C&limit=L` truy vấn `WHERE user_id = ? AND server_rev > ? ORDER BY server_rev ASC LIMIT ?` (tối đa 100). Trả cả bản ghi active lẫn tombstone (`deleted = 1`).
  - Lệnh xóa (`op = 'delete'`) chuyển bản ghi thành tombstone: `deleted = 1, payload_json = NULL, deleted_at_ms = serverTimeMs, server_rev = newRev`.
  - **Compaction tombstone 180 ngày (`TOMBSTONE_RETENTION_DAYS = 180`):** Khi dọn các tombstone có `deleted_at_ms < now - 180d` (chạy lười tối đa 1 lần/ngày trong request push/bootstrap của chính user đó — không cần Cron Worker tốn invocation), cập nhật `min_valid_rev = MAX(min_valid_rev, maxPurgedServerRev)`.
  - Nếu client pull với `cursor > 0 && cursor < min_valid_rev`, server trả `HTTP 410 Gone` với `error.code = 'CURSOR_EXPIRED'` và `error.minValidRev`. Client **không** được xóa local data mà phải chạy **forced merge-bootstrap** (`GET /api/sync/bootstrap`), merge 3 chiều với trạng thái local + `_syncOutbox` đang chờ (và đẩy lại mọi mutation chưa sync lên sau khi merge).
  - **Deduplication idempotent (`sync_idempotency`):** Lưu `(user_id, idempotency_key)` -> `(entity_type, entity_key, server_rev, result_status, created_at_ms)` trong tối thiểu 7 ngày (dọn lười theo user). Retry mạng lặp lại cùng `idempotencyKey` trả `status: 'duplicate'` kèm `serverRev` đã cấp mà **không** tăng `current_rev` hay báo conflict giả.
- **Hệ quả:** Cursor hoàn toàn không phụ thuộc đồng hồ thiết bị, không bao giờ bỏ sót thay đổi giữa các trang pull, và có cơ chế phục hồi an toàn cho thiết bị offline > 180 ngày.

---

## 4. Lược đồ cơ sở dữ liệu Cloudflare D1 (`migrations/0001_init.sql`)

```sql
-- Users (internal opaque UUID; never use email as PK)
CREATE TABLE users (
  id TEXT PRIMARY KEY,
  provider TEXT NOT NULL DEFAULT 'google',
  provider_sub TEXT NOT NULL,
  email TEXT NOT NULL,
  email_verified INTEGER NOT NULL CHECK (email_verified IN (0, 1)),
  display_name TEXT,
  avatar_url TEXT,
  created_at_ms INTEGER NOT NULL,
  updated_at_ms INTEGER NOT NULL,
  UNIQUE (provider, provider_sub)
);

-- Short-lived single-use OIDC PKCE + state + nonce records (TTL 10 min)
CREATE TABLE oauth_states (
  state_hash TEXT PRIMARY KEY,
  code_verifier TEXT NOT NULL,
  nonce TEXT NOT NULL,
  return_to TEXT NOT NULL,
  device_id TEXT,
  expires_at_ms INTEGER NOT NULL,
  created_at_ms INTEGER NOT NULL
);
CREATE INDEX idx_oauth_states_expires ON oauth_states (expires_at_ms);

-- Opaque SHA-256 hashed server-side sessions
CREATE TABLE sessions (
  token_hash TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  device_id TEXT,
  user_agent_short TEXT,
  created_at_ms INTEGER NOT NULL,
  last_seen_at_ms INTEGER NOT NULL,
  idle_expires_at_ms INTEGER NOT NULL,
  expires_at_ms INTEGER NOT NULL
);
CREATE INDEX idx_sessions_user ON sessions (user_id);
CREATE INDEX idx_sessions_expires ON sessions (expires_at_ms);

-- Registered client devices per user (metadata only, for account export/diagnostics)
CREATE TABLE user_devices (
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  device_id TEXT NOT NULL,
  label TEXT,
  first_seen_at_ms INTEGER NOT NULL,
  last_seen_at_ms INTEGER NOT NULL,
  PRIMARY KEY (user_id, device_id)
);

-- Per-user monotonic revision watermark
CREATE TABLE user_sync_state (
  user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  current_rev INTEGER NOT NULL DEFAULT 0 CHECK (current_rev >= 0),
  min_valid_rev INTEGER NOT NULL DEFAULT 0 CHECK (min_valid_rev >= 0),
  active_record_count INTEGER NOT NULL DEFAULT 0 CHECK (active_record_count >= 0),
  approx_bytes INTEGER NOT NULL DEFAULT 0 CHECK (approx_bytes >= 0),
  last_compacted_at_ms INTEGER,
  updated_at_ms INTEGER NOT NULL
);

-- Unified entity + tombstone table
CREATE TABLE sync_records (
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  entity_type TEXT NOT NULL,
  entity_key TEXT NOT NULL,
  subject_id TEXT, -- NULL strictly for app_settings; otherwise it3190|it3180|it3120
  deleted INTEGER NOT NULL DEFAULT 0 CHECK (deleted IN (0, 1)),
  is_immutable INTEGER NOT NULL DEFAULT 0 CHECK (is_immutable IN (0, 1)), -- 1 for closed exam_attempt & practice_attempt
  payload_json TEXT, -- NULL when deleted = 1
  payload_bytes INTEGER NOT NULL DEFAULT 0,
  server_rev INTEGER NOT NULL CHECK (server_rev >= 1),
  hlc TEXT NOT NULL,
  schema_version INTEGER NOT NULL DEFAULT 1,
  updated_by_device_id TEXT NOT NULL,
  updated_at_ms INTEGER NOT NULL,
  deleted_at_ms INTEGER,
  PRIMARY KEY (user_id, entity_type, entity_key)
);
CREATE INDEX idx_sync_records_pull ON sync_records (user_id, server_rev);
CREATE INDEX idx_sync_records_tombstone ON sync_records (user_id, deleted, deleted_at_ms);

-- Push idempotency ledger (lazy-pruned after 7 days)
CREATE TABLE sync_idempotency (
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  idempotency_key TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_key TEXT NOT NULL,
  status TEXT NOT NULL,
  server_rev INTEGER,
  created_at_ms INTEGER NOT NULL,
  PRIMARY KEY (user_id, idempotency_key)
);
CREATE INDEX idx_sync_idempotency_created ON sync_idempotency (user_id, created_at_ms);

-- Lightweight sliding/fixed-window rate limit buckets (key = hashed IP or userId + route class)
CREATE TABLE rate_limits (
  bucket_key TEXT PRIMARY KEY,
  window_start_ms INTEGER NOT NULL,
  count INTEGER NOT NULL CHECK (count >= 0)
);
CREATE INDEX idx_rate_limits_window ON rate_limits (window_start_ms);
```

*Ghi chú D1 concurrency:* Mọi truy vấn bật `PRAGMA foreign_keys = ON`. Cloudflare D1 thực thi `DB.batch([...])` như một SQLite transaction nguyên tử. Để tránh race condition khi 2 thiết bị của **cùng 1 user** đẩy `POST /api/sync/push` đồng thời, batch tăng `current_rev` dùng mệnh đề điều kiện `WHERE user_id = ? AND current_rev = ?` (hoặc cập nhật trước và đối chiếu `meta.changes === 1`, retry tối đa 2 lần trong handler; nếu vẫn đụng trả `HTTP 409 CONFLICT` / retryable cho client). Ngoài ra, với mỗi `entity_type` là `exam_attempt` đã có `is_immutable = 1` (tức `submitted` hoặc `expired`), server từ chối mọi mutation sửa đè hoặc xóa (`status: 'conflict'` trả kèm `serverRecord` bất biến) để ép client giữ nguyên bản đã nộp (hoặc clone `--conflict-<deviceShort8>`).

---

## 5. Luồng tương tác chính (Sequence Diagrams)

### 5.1. Google OIDC Authorization Code + PKCE Flow

```mermaid
sequenceDiagram
  autonumber
  actor U as Người dùng
  participant SPA as SPA (same-origin)
  participant W as Worker (/api/auth/*)
  participant D1 as Cloudflare D1
  participant G as Google OIDC

  U->>SPA: Nhấn "Đăng nhập với Google"
  SPA->>W: Browser top-level GET /api/auth/google/start?returnTo=/settings&deviceId=...
  W->>W: Validate safe relative returnTo, kiểm tra Google secrets & preview gate
  W->>W: Sinh state (256-bit), nonce (256-bit), PKCE code_verifier & S256 challenge
  W->>D1: INSERT oauth_states(state_hash, code_verifier, nonce, return_to, expires +10m)
  W-->>U: 302 Redirect -> Google authorization_endpoint + Set-Cookie __Host-es_oauth_bind (HttpOnly, Lax, 10m)
  U->>G: Chọn tài khoản & đồng ý (openid email profile)
  G-->>W: 302 Callback GET /api/auth/google/callback?code=...&state=... (+ bind cookie)
  W->>D1: Atomic DELETE ... RETURNING oauth_states WHERE state_hash = SHA256(state)
  W->>W: So khớp bind cookie & expires_at_ms; đổi code + code_verifier lấy id_token (oauth4webapi)
  W->>W: Verify chữ ký JWKS, iss, aud, exp, nonce, email_verified === true (jose)
  W->>W: (Preview only) Kiểm tra PREVIEW_ALLOWED_EMAILS allowlist nếu được cấu hình
  W->>D1: UPSERT users (by provider='google', provider_sub); INSERT OR IGNORE user_sync_state
  W->>W: Sinh opaque session token (32B random), hash SHA-256
  W->>D1: INSERT sessions(token_hash, user_id, idle +7d, abs +14d) + UPSERT user_devices
  W-->>U: 302 Redirect -> returnTo?auth=signed_in + Set-Cookie __Host-es_session (HttpOnly, Secure, SameSite=Lax, Path=/) + clear bind cookie
  SPA->>W: GET /api/auth/session
  W-->>SPA: 200 { authenticated: true, user, session, sync } (Cache-Control: no-store, private)
```

*Chú thích `__Host-es_oauth_bind`:* Cookie ràng buộc trình duyệt bắt đầu flow với `state_hash` để chống **Login CSRF** (kẻ tấn công ép nạn nhân mở link callback mang `code` của tài khoản kẻ tấn công).

### 5.2. Incremental Push / Pull Sync Flow

```mermaid
sequenceDiagram
  autonumber
  participant MW as DBCore Middleware
  participant IDB as Account IndexedDB
  participant Sync as Sync Engine
  participant W as Worker (/api/sync/*)
  participant D1 as Cloudflare D1

  MW->>IDB: tx(rw): ghi entity + upsert _syncOutbox (hlc mới, idempotencyKey UUID)
  Sync->>Sync: Debounce 5 giây (nhưng flush sau 1s khi submit mock exam hoặc online/visibilitychange)
  Sync->>IDB: Đọc tối đa 50 mục từ _syncOutbox (ưu tiên exam_attempt đóng & thứ tự hlc)
  Sync->>W: POST /api/sync/push (Cookie, X-Exam-Studio-Sync: 1, batch <= 50, body <= 512 KiB)
  W->>W: Check CSRF (Origin/Sec-Fetch-Site + header), auth session, rate limit, body bytes, Zod v4, HLC drift <= +5m
  W->>D1: Đọc sync_idempotency + sync_records hiện tại cho các keys trong batch
  loop Mỗi mutation trong batch
    alt Đã có trong sync_idempotency
      W->>W: Kết quả = duplicate (serverRev cũ)
    else Server row tồn tại & (server_rev > baseServerRev hoặc is_immutable = 1)
      W->>W: Kết quả = conflict + đính kèm serverRecord
    else Hợp lệ & khớp baseServerRev
      W->>W: Gán newRev = ++current_rev, đánh dấu upsert hoặc tombstone (deleted=1)
    end
  end
  W->>D1: DB.batch nguyên tử cập nhật user_sync_state, sync_records, sync_idempotency
  W-->>Sync: 200 { serverTimeMs, currentRev, minValidRev, results }
  Sync->>Sync: Cập nhật serverClockOffsetMs = serverTimeMs - Date.now()
  Sync->>IDB: tx(rw, suppressSyncOutbox=true): xóa outbox cho applied/duplicate; merge deterministic cho conflict & tạo lại outbox với baseServerRev = serverRecord.serverRev
  opt currentRev > lastPulledRev hoặc vừa nhận conflict
    Sync->>W: GET /api/sync/pull?cursor=lastPulledRev&limit=100
    W->>D1: SELECT sync_records WHERE user_id=? AND server_rev>? ORDER BY server_rev ASC LIMIT 101
    alt cursor > 0 && cursor < min_valid_rev
      W-->>Sync: 410 { error: { code: "CURSOR_EXPIRED", minValidRev } }
      Sync->>W: Chạy forced merge-bootstrap GET /api/sync/bootstrap
    else Bình thường
      W-->>Sync: 200 { serverTimeMs, currentRev, minValidRev, nextCursor, hasMore, records }
      Sync->>Sync: receiveHlc() cho mỗi record
      Sync->>IDB: tx(rw, suppressSyncOutbox=true): áp dụng / merge nếu còn outbox pending cho key đó; lưu lastPulledRev = nextCursor
      Sync->>Sync: bumpDataVersion() + reloadSettings() nếu appSettings đổi
    end
  end
```

### 5.3. Account Namespace Switching

```mermaid
stateDiagram-v2
  [*] --> Boot
  Boot --> GuestDB: active-namespace = guest\n(exam_studio_v1)
  Boot --> AccountDB: active-namespace = acct:<hash24>\n(mở offline tức thì)
  GuestDB --> MigrationCheck: Google callback thành công\n(/api/auth/session -> user A)
  MigrationCheck --> AccountDB: Guest trống -> chuyển thẳng sang acct:<hashA>\n+ chạy bootstrap
  MigrationCheck --> MigrationModal: Guest có >= 1 bản ghi học tập\n-> hiện đếm tổng & chọn Merge / Giữ riêng / Xuất JSON
  MigrationModal --> AccountDB: Chạy migration journal idempotent\n-> bootstrap + push outbox
  AccountDB --> GuestDB: Logout (hỏi nếu còn outbox pending;\ntùy chọn giữ hoặc xóa DB cục bộ acct:<hashA>)
  AccountDB --> GuestDB: API trả 401 session revoked/expired\n(chỉ dừng sync & nhắc đăng nhập lại,\nKHÔNG xóa dữ liệu local acct:<hashA>)
  AccountDB --> AccountB: Session đổi từ user A sang user B\n(đóng activeDb A, mở exam_studio_acct_<hashB>,\nreset state in-memory, bumpDataVersion)
```

---

## 6. Đặc tả API Endpoints (khớp `shared/sync-contract.ts`)

Mọi phản hồi `/api/*` **bắt buộc** gắn header:
- `Cache-Control: no-store, private`
- `Vary: Cookie`
- `X-Content-Type-Options: nosniff`
- `Referrer-Policy: no-referrer`
- Không phát `Access-Control-Allow-Origin: *`.
- Riêng môi trường `APP_ENV === 'preview'`, mọi response (kể cả HTML/SPA fallback) gắn thêm `X-Robots-Tag: noindex, nofollow`.

Mọi endpoint mutating (`POST`, `DELETE`) bắt buộc kiểm tra CSRF 3 lớp: cookie `SameSite=Lax` + kiểm tra khớp `Origin` (hoặc `Sec-Fetch-Site: same-origin` nếu trình duyệt gửi) + header tùy chỉnh `X-Exam-Studio-Sync: 1`.

| Method | Route (`API_ROUTES`) | Auth | CSRF | Query / Request Schema | Success Response | Lỗi chính |
| --- | --- | --- | --- | --- | --- | --- |
| `GET` | `/api/health` | Public | Không | — | `200` `HealthResponseSchema` (kiểm tra `SELECT 1` D1 + trạng thái `authConfigured`, không lộ secret) | `503` (`status: 'degraded'`) |
| `GET` | `/api/auth/session` | Optional cookie | Không | — | `200` `AuthSessionResponseSchema` (**0 D1 query** nếu không có cookie!) | `429`, `500` |
| `GET` | `/api/auth/google/start` | Public (top-level nav) | Không | `?returnTo=<relativePath>&deviceId=<optional>` | `302` Redirect tới Google OIDC | `400 INVALID_REQUEST`, `503 AUTH_NOT_CONFIGURED`, `429 RATE_LIMITED` |
| `GET` | `/api/auth/google/callback` | Public + bind cookie | `state` + bind cookie | `?code=...&state=...` | `302` Redirect về `returnTo` + `Set-Cookie` | `400 INVALID_REQUEST`, `403 PREVIEW_NOT_ALLOWED`, `503 AUTH_NOT_CONFIGURED` |
| `POST` | `/api/auth/logout` | Optional cookie | **Có** | Body rỗng | `200` `AuthLogoutResponseSchema` + xóa hàng `sessions` + clear cookie (`Max-Age=0`) | `403 CSRF_INVALID`, `429` |
| `GET` | `/api/sync/bootstrap` | **Required** | Không | `SyncBootstrapQuerySchema` (`cursor?`, `snapshotRev?`, `limit<=100`, `includeTombstones?`) | `200` `SyncBootstrapResponseSchema` (phân trang ổn định theo `(entity_type, entity_key)` base64url cursor tại `server_rev <= snapshotRev`) | `401`, `400`, `410 CURSOR_EXPIRED`, `429`, `503` |
| `POST` | `/api/sync/push` | **Required** | **Có** | `SyncPushRequestSchema` (`1..50` mutations, raw body `<= 512 KiB`, mỗi payload `<= 256 KiB`) | `200` `SyncPushResponseSchema` (`applied \| duplicate \| conflict \| rejected` cho từng item) | `400`, `401`, `403 CSRF_INVALID`, `413 PAYLOAD_TOO_LARGE`, `429 RATE_LIMITED`, `507/403 QUOTA_EXCEEDED`, `503` |
| `GET` | `/api/sync/pull` | **Required** | Không | `SyncPullQuerySchema` (`cursor>=0`, `limit<=100`) | `200` `SyncPullResponseSchema` | `400`, `401`, `410 CURSOR_EXPIRED`, `429`, `503` |
| `GET` | `/api/account/export` | **Required** | Không | — | `200` `AccountExportResponseSchema` (`Content-Disposition: attachment; filename="exam-studio-cloud-export-YYYY-MM-DD.json"`) | `401`, `429`, `503` |
| `DELETE` | `/api/account` | **Required** | **Có** | `AccountDeleteRequestSchema` (`{ confirmation: "DELETE_MY_CLOUD_DATA" }`) | `200` `AccountDeleteResponseSchema` (xóa toàn bộ dữ liệu cloud của user qua cascade/batch + clear cookie) | `400`, `401`, `403 CSRF_INVALID`, `429`, `503` |

### Giới hạn cứng & Quota mỗi người dùng (bảo vệ Free Tier)

| Tham số | Giá trị | Khai báo tại |
| --- | --- | --- |
| `MAX_PUSH_BATCH_SIZE` | `50` mutations / request | `shared/sync-contract.ts` |
| `MAX_REQUEST_BODY_BYTES` | `512 KiB` (524,288 bytes) | `shared/sync-contract.ts` |
| `MAX_SINGLE_RECORD_BYTES` | `256 KiB` (262,144 bytes) | `shared/sync-contract.ts` |
| `MAX_PULL_PAGE_LIMIT` | `100` records / page | `shared/sync-contract.ts` |
| `MAX_CLOCK_DRIFT_FUTURE_MS` | `5 phút` (300,000 ms) so với server `Date.now()` | `shared/sync-contract.ts` |
| Soft cap bản ghi active / user | `15,000` records (~2× power user) | Worker sync guard (`QUOTA_EXCEEDED`) |
| Soft cap tổng bytes JSON / user | `16 MiB` | Worker sync guard (`QUOTA_EXCEEDED`) |
| Client push debounce mặc định | `5,000 ms` (coalesce theo `[entityType+entityKey]`) | Client sync scheduler |
| Client flush nhanh | `1,000 ms` sau nộp/hết giờ `exam_attempt`, ngay khi `online` hoặc `visibilitychange` (hidden -> `keepalive` khi batch <= 60 KiB) | Client sync scheduler |
| Client idle background polling | **`0` requests** (chỉ pull khi boot authenticated, `online`, `visibilitychange` sau khi ẩn >= 60 giây, hoặc người dùng bấm "Đồng bộ ngay") | Client sync scheduler |
| Multi-tab leader coordination | `navigator.locks.request('exam-studio-sync-leader:' + namespace, ...)` (fallback single-tab nếu API không có) để nhiều tab mở cùng tài khoản không nhân đôi request pull/push | Client sync scheduler |
| Client retry backoff | Exponential `2s -> 4s -> 8s -> 16s -> 32s -> max 5m` + full jitter; tôn trọng header `Retry-After` khi nhận `429`/`503` | Client sync scheduler |
| Server `worker/index.ts` routing | Đường dẫn `/api/*` đi vào API router **trước** `isNonSpaPath()` và check method `GET`/`HEAD`. Mọi đường dẫn `/api/<unknown>` trả JSON `404 { error: { code: "NOT_FOUND", ... } }`, **không bao giờ** fallback về `/index.html`. | `worker/index.ts` |

---

## 7. Cấu hình bí mật & biến môi trường

- **Non-secret vars (`wrangler.preview.jsonc` / `wrangler.jsonc`):** `APP_ENV` (`preview` | `production` | `development`), `SESSION_TTL_DAYS=14`, `SESSION_IDLE_DAYS=7`, `TOMBSTONE_RETENTION_DAYS=180`.
- **Cloudflare Secrets (`wrangler secret put`, KHÔNG commit vào Git):**
  - `GOOGLE_CLIENT_ID`
  - `GOOGLE_CLIENT_SECRET`
  - `GOOGLE_REDIRECT_URI` (ví dụ `https://exam-studio-sync-preview.exam-studio.workers.dev/api/auth/google/callback`; khuyến nghị cố định rõ thay vì suy diễn mù quáng từ header `Host`)
  - `PREVIEW_ALLOWED_EMAILS` *(tùy chọn, chỉ dùng trên `preview`, danh sách email lowercase cách nhau bởi dấu phẩy)*
- Khi thiếu `GOOGLE_CLIENT_ID` hoặc `GOOGLE_CLIENT_SECRET`, Worker **không crash**: `/api/auth/session` trả `{ authenticated: false, authConfigured: false, ... }`, UI ẩn/khóa nút đăng nhập với thông báo thân thiện, và `/api/auth/google/start` trả `503 AUTH_NOT_CONFIGURED`. Toàn bộ ứng dụng offline tiếp tục hoạt động bình thường.
