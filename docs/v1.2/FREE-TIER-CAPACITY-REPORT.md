# Cloudflare Free Tier Capacity & D1 Efficiency Report — Exam Studio v1.2.0

- **Ngày lập:** 2026-12-09
- **Nhánh / baseline commit:** `feature/cloud-sync` (dựa trên `d741da4`, kèm tối ưu Wave R3 trên `worker/sync.ts`, `worker/rateLimit.ts`, `worker/http.ts`)
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)` — mục tiêu chi phí **`$0/month`** (100% Free Tier, không bật billing hay nâng cấp tự động)
- **Môi trường đích:** Production Worker `exam-studio` + D1 `exam-studio-sync-db` (UUID `586430f9-fa3a-49a6-b1cc-8c5d0916e0b5`, APAC, tách biệt hoàn toàn với Preview `exam-studio-sync-preview-db` UUID `9f838e39-e361-4998-be92-dbe06b1febbe`)
- **Công cụ tái lập:** `scripts/benchmark-cloud-sync-capacity.mjs` (chạy trên local Wrangler D1 `getPlatformProxy` với `wrangler.preview.jsonc`, lưu tạm tại `.wrangler/bench-d1` và tự xóa ngay khi kết thúc — **tuyệt đối không** bắn tải vào Production hay Preview D1 từ xa)
- **Tài khoản tổng hợp dùng trong benchmark:** `bench.student@example.com` và `<scenario>@example.com` (RFC 2606 synthetic identities, RS256 JWKS tạm trong bộ nhớ)

> [!IMPORTANT]
> **Kết luận điều hành (Headline Findings — trung thực theo `meta.rows_written` thực của SQLite/D1):**
> 1. **Nút thắt đầu tiên (#1 bottleneck) là `D1 rows written / day` (`100,000` dòng ghi/ngày, reset `00:00 UTC` = `07:00 +07`)** — không phải Workers requests hay D1 rows read. Mỗi mutation **mới** ghi **`7` D1 rows written** (`4` cho `sync_records` + `3` cho `sync_idempotency`, đã bao gồm B-tree chính và các secondary index trong `migrations/0001_init.sql`); mutation cập nhật tại chỗ ghi **`6` D1 rows written** (`3 + 3`).
> 2. Với kịch bản ngày học cường độ cao **đo thực tế** (`S8a`: 40 MCQ có nháp + 1 đề thi thử 25 câu kèm `practice_attempt` + 20 flashcard + 4 thêm/2 xóa bookmark + 2 bài học + 2 lần mở app/pull đa thiết bị = **218 mutations/ngày**, **`1,568` rows written/ngày**), Free Tier đáp ứng **~63 DAU cường độ cao** (`44` ở 70%, `54` ở 85%, `60` ở 95%, `63` ở 100%; còn **~31 DAU** ở tuần cao điểm thi 2×). Với ngày ôn nhẹ **mô hình hóa** (`15 MCQ + 10 flashcard + 2 bookmark` = 61 mutations/ngày, `441` rows written/ngày), giới hạn tăng lên **~226 DAU** (`158` ở 70%, `192` ở 85%).
> 3. **Học ở chế độ Khách (Guest) không tiêu tốn bất kỳ quota D1 nào:** static assets miễn phí không giới hạn, và `GET /api/auth/session` không có cookie đo được **`0` D1 subrequest / `0` rows read / `0` rows written**.
> 4. **Tối ưu Wave R3 đã khắc phục 2 lỗi query plan lớn trước khi lên Production:** sửa `sync_records` batch lookup (`OR` → batched PK point lookups) và phân trang `bootstrap` (`server_rev <= ?` → `+server_rev <= ?` và `(entity_type, entity_key) > (?, ?)`), giúp giảm **`72.7%–97.5%` D1 `rows_read`** (xóa hoàn toàn scan toàn bộ bản ghi của user và temp B-tree), giảm `rows_written` tới **`40.0%`** trên bootstrap và **`17.1%`** trên flashcard chưa gộp, đồng thời giữ `maxSubrequestsPerRequest = 10` (chỉ 20% giới hạn `50` subrequests/invocation của D1).
> 5. **Dung lượng lưu trữ (tách biệt với DAU):** dưới giới hạn **`500 MB` / database** (tính thập phân `500,000,000 B`), `exam-studio-sync-db` lưu được khoảng **`1,219`** tài khoản nhẹ (`0.39 MiB`), **`332`** tài khoản trung bình (`1.43 MiB`), hoặc **`116`** tài khoản ôn chuyên sâu cả học kỳ (`4.09 MiB`, 1,000 câu hỏi + 1,500 lượt làm + 1,000 nháp + 15 đề 50 câu + 245 flashcard + 100 bookmark + 44 bài học + 150 tombstone + sổ idempotency 7 ngày).

---

## 1. Phân loại độ tin cậy số liệu

Mọi bảng trong báo cáo gắn nhãn rõ ràng theo nguồn gốc:
- **`MEASURED (Local Wrangler D1)`:** đo trực tiếp qua `wrangler@4.172.0` `getPlatformProxy()` (runtime `workerd` + SQLite cục bộ áp dụng nguyên bản `migrations/0001_init.sql`), proxy bọc `env.DB` chuyển `.first()` nội bộ sang `.all()` để thu **100%** `meta.rows_read`, `meta.rows_written`, `meta.changes`, `meta.duration`, và `meta.size_after`.
- **`MEASURED (SQLite 4 KiB Page Probe)`:** đo bằng `node:sqlite` (`Node v24.22.3`, `PRAGMA page_size = 4096`) trên bản sao sạch của `migrations/0001_init.sql` (cả trạng thái chưa `VACUUM` *steady-state* lẫn sau `VACUUM`), do `workerd` D1 chặn `PRAGMA page_count` với `SQLITE_AUTH` giống D1 production.
- **`MEASURED (Preview wrangler tail)`:** số liệu biên thực trên `exam-studio-sync-preview` (Version `697862ff-7e64-4ecb-a231-0031daed9619`) do coordinator ghi nhận.
- **`MEASURED (Local V8 JS)`:** thời gian trung bình 50 vòng gọi `SyncPushRequestSchema.parse()` trong tiến trình Node `v24.22.3` (sau 5 vòng warm-up).
- **`MODELED`:** ngoại suy tuyến tính từ số đo `MEASURED` lên các mốc DAU (`50–2,000`), cường độ cao điểm `2×`, và 3 hồ sơ lưu trữ tài khoản.

---

## 2. Hạn mức Cloudflare Free Tier chính thức (xác minh 2026-12-09)

| Tài nguyên | Hạn mức Free Tier | Chu kỳ / Phạm vi | Hành vi khi chạm trần |
| --- | --- | --- | --- |
| **Workers Requests** | `100,000` requests | Mỗi ngày (reset `00:00 UTC` = `07:00 +07`) | HTTP error `1027` (gián đoạn tạm đến chu kỳ mới) |
| **Workers CPU Time** | `10 ms` danh nghĩa | Mỗi Worker invocation | Có thể burst ngắn trên thực tế (xem §4.1) |
| **Workers Static Assets** | **Miễn phí & không giới hạn** | Tối đa `20,000` tệp, `25 MiB` / tệp | Phục vụ thẳng từ edge, `0` Worker invocations |
| **D1 Rows Read** | `5,000,000` rows | Mỗi ngày (reset `00:00 UTC`) | Lỗi `"Your account has exceeded D1's free tier daily row read limit."` |
| **D1 Rows Written** | `100,000` rows | Mỗi ngày (reset `00:00 UTC`) | Lỗi `"Your account has exceeded D1's free tier daily row write limit."` |
| **D1 Total Account Storage** | `5 GB` | Toàn tài khoản Cloudflare | Chặn ghi mới |
| **D1 Max Database Size** | **`500 MB`** | Mỗi database riêng lẻ (`exam-studio-sync-db`) | Lỗi `"The maximum size for a database has been reached"` |
| **D1 Databases / Account** | `10` databases | Toàn tài khoản (hiện dùng `2/10`) | Không tạo thêm DB |
| **D1 Subrequests / Invocation** | **`50`** subrequests | Mỗi Worker invocation (`db.batch()` = `1` subrequest) | Ném lỗi vượt subrequest trong invocation |

---

## 3. Kiểm tra `EXPLAIN QUERY PLAN` (`MEASURED (Local Wrangler D1)`)

So sánh trước và sau Wave R3 cho thấy **0** lần full-table scan, **0** lần quét toàn bộ dữ liệu theo `user_id`, và **0** `USE TEMP B-TREE FOR ORDER BY` trên mọi đường truy vấn nóng:

| Truy vấn nóng | Baseline (commit `d741da4`) | Sau Wave R3 (hiện tại) | Kết quả |
| --- | --- | --- | --- |
| `sessions JOIN users` (auth lookup) | `SEARCH s USING INDEX sqlite_autoindex_sessions_1 (token_hash=?) ; SEARCH u USING INDEX sqlite_autoindex_users_1 (id=?)` | Giữ nguyên | Indexed O(log N) |
| `sync_records` pull (`cursor + limit`) | `SEARCH sync_records USING INDEX idx_sync_records_pull (user_id=? AND server_rev>?)` | Giữ nguyên | Indexed O(log N + K) |
| `sync_records` bootstrap (page 1 active) | `SEARCH sync_records USING INDEX idx_sync_records_pull (user_id=? AND server_rev<?) ; USE TEMP B-TREE FOR ORDER BY` | `SEARCH sync_records USING INDEX sqlite_autoindex_sync_records_1 (user_id=?)` | **Đã bỏ temp B-tree** |
| `sync_records` bootstrap (keyset page 2+) | `SEARCH sync_records USING INDEX idx_sync_records_pull (user_id=? AND server_rev<?) ; USE TEMP B-TREE FOR ORDER BY` | `SEARCH sync_records USING INDEX sqlite_autoindex_sync_records_1 (user_id=? AND (entity_type,entity_key)>(?,?))` | **O(N²/100) → O(N)** |
| `sync_idempotency` lookup (`IN` keys) | `SEARCH sync_idempotency USING INDEX sqlite_autoindex_sync_idempotency_1 (user_id=? AND idempotency_key=?)` | Giữ nguyên | Indexed O(K log N) |
| `sync_records` push existing lookup | `SEARCH sync_records USING INDEX idx_sync_records_pull (user_id=?)` *(quét toàn bộ row của user!)* | `SEARCH sync_records USING INDEX sqlite_autoindex_sync_records_1 (user_id=? AND entity_type=? AND entity_key=?)` *(trong `db.batch`)* | **O(N/push) → O(K log N)** |
| `sync_records` tombstone compaction `MAX` | `SEARCH sync_records USING INDEX idx_sync_records_tombstone (user_id=? AND deleted=? AND deleted_at_ms>? AND deleted_at_ms<?)` | Giữ nguyên | Indexed O(log N) |
| `rate_limits` hot-path `UPDATE RETURNING` | *(chưa có; luôn chạy `INSERT ... ON CONFLICT DO UPDATE`)* | `SEARCH rate_limits USING INDEX sqlite_autoindex_rate_limits_1 (bucket_key=?)` | Indexed O(log N), 1 write/hit |

*(Ghi chú: `EXPLAIN QUERY PLAN` của câu `INSERT ... ON CONFLICT DO UPDATE` thuần trên SQLite trả tập kết quả rỗng theo mặc định trình lập kế hoạch SQLite; nhánh fallback này dùng trực tiếp `PRIMARY KEY (bucket_key)`.)*

---

## 4. Kết quả benchmark 8 kịch bản (`MEASURED (Local Wrangler D1)`)

Bảng dưới trình bày số đo **sau Wave R3** (mỗi dòng chạy qua `createWorkerHandler()` đầy đủ gồm OAuth/session cookie, CSRF, rate limit, Zod v4, OCC, và `db.batch()`).

> **Lưu ý về `d1.meta.duration` so với `IPC wall ms`:** Trong `getPlatformProxy()`, mỗi lệnh D1 đi qua kênh IPC/HTTP nội bộ giữa Node và tiến trình `workerd` Miniflare cục bộ (~15–20 ms/round-trip), nên tổng `wallMs` của cả kịch bản **không** phải Worker CPU time. Thời gian SQLite thực nằm ở cột `D1 ms`; thời gian CPU thực xem tại §4.1.

| Kịch bản | Muts | Batch sizes | HTTP req | D1 subreq (max/req) | `batch()` (stmts, max) | `rows_read` | `rows_written` | `changes` | `size_after` Δ (B) | Req / Res (B) | IPC wall / D1 (ms) |
| --- | ---: | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | --- | --- |
| **1.** New account onboarding *(start + callback + session + empty bootstrap)* | 0 | `[]` | 4 | 21 (8) | 2 (5, 3) | 22 | 25 | 10 | 0 | 0 / 732 | 159.0 / 3 |
| **2a.** 100 MCQ — batch 10 Q/push *(có draft, 3.25 mut/Q)* | 325 | `[32,33]×5` | 10 | 81 (9) | 20 (985, 67) | 365 | 2,297 | 670 | 335,872 | 201,060 / 44,664 | 2,343.6 / 12 |
| **2b.** 100 MCQ — batch 5 Q/push *(có draft, 3.25 mut/Q)* | 325 | `[16,16,16,17]×5` | 20 | 142 (8) | 40 (995, 35) | 452 | 2,318 | 690 | 360,448 | 202,150 / 45,611 | 2,619.9 / 16 |
| **2c.** 100 MCQ — unbatched 1 Q/push *(worst-case, có draft)* | 325 | `[3,3,3,4]×25` | 100 | 713 (8) | 200 (1,075, 9) | 1,044 | 2,486 | 850 | 376,832 | 211,250 / 53,184 | 5,201.6 / 31 |
| **2d.** 100 MCQ — batch 10 Q/push *(không draft, 2.25 mut/Q)* | 225 | `[22,23]×5` | 10 | 81 (9) | 20 (685, 47) | 275 | 1,597 | 470 | 233,472 | 142,030 / 31,063 | 1,692.8 / 14 |
| **3a.** Full 50Q mock *(5 autosave + submit + 50 QP + 50 PA + 12 mistake)* | 118 | `[1×5,50,50,13]` | 8 | 66 (10) | 16 (362, 101) | 191 | 843 | 252 | 131,072 | 100,111 / 16,612 | 876.2 / 4 |
| **3b.** Full 50Q mock *(không synthetic PA; tham chiếu)* | 68 | `[1×5,50,13]` | 7 | 58 (10) | 14 (211, 101) | 133 | 492 | 150 | 86,016 | 70,653 / 9,878 | 554.7 / 3 |
| **4a.** 50 flashcards — batch 10 thẻ/push | 50 | `[10]×5` | 5 | 36 (8) | 10 (155, 21) | 87 | 362 | 111 | 61,440 | 43,455 / 7,425 | 454.5 / 6 |
| **4b.** 50 flashcards — unbatched 1 thẻ/push *(tham chiếu)* | 50 | `[1]×50` | 50 | 358 (9) | 100 (200, 3) | 362 | 457 | 200 | 61,440 | 47,950 / 11,582 | 1,643.1 / 13 |
| **5a.** Add 20 bookmarks *(4 batches × 5)* | 20 | `[5]×4` | 4 | 30 (8) | 8 (64, 11) | 51 | 149 | 48 | 24,576 | 9,775 / 2,980 | 257.3 / 2 |
| **5b.** Delete 20 bookmarks → tombstones *(4 batches × 5)* | 20 | `[5]×4` | 4 | 28 (7) | 8 (64, 11) | 88 | 128 | 48 | 0 | 4,904 / 3,060 | 229.7 / 4 |
| **6.** Second-device bootstrap *(488 active records, 5 pages)* | 0 | `[]` | 5 | 21 (5) | 0 (0, 0) | 544 | 6 | 5 | 0 | 0 / 355,990 | 108.5 / 1 |
| **7.** Post-offline catch-up *(1 push 35 muts + Dev 2 pull 35 rows)* | 35 | `[35]` | 2 | 14 (9) | 2 (106, 71) | 85 | 251 | 73 | 28,672 | 22,702 / 29,449 | 237.4 / 1 |
| **8a.** Ngày học hỗn hợp thực tế *(middleware hiện tại)* | 218 | `[32,33,32,33,10,10,2,4,2,1,1,1,50,7]` | 19 | 134 (10) | 28 (668, 101) | 554 | 1,568 | 467 | 229,376 | 151,133 / 187,341 | 1,546.1 / 11 |
| **8b.** Ngày học hỗn hợp nhẹ *(không draft, không mock PA)* | 153 | `[22,23,22,23,10,10,2,4,2,1,1,1,32]` | 18 | 126 (9) | 26 (472, 65) | 427 | 1,111 | 335 | 167,936 | 112,869 / 137,508 | 1,260.3 / 9 |
| **Probe A.** Max push batch (`50` unique mutations) | 50 | `[50]` | 1 | 10 (10) | 2 (151, 101) | 10 | 354 | 102 | 86,016 | 42,998 / 6,985 | 271.5 / 3 |
| **Probe B.** Guest `GET /api/auth/session` *(no cookie)* | 0 | `[]` | 1 | **0 (0)** | 0 (0, 0) | **0** | **0** | 0 | 0 | 0 / 128 | 0.08 / 0 |

**Giải phẫu `rows_written` trên `8a` (`1,568` tổng):**
- `sync_records:upsert` (218 calls: 213 insert × 4 + 5 update × 3): **`867`** (`55.3%`)
- `idempotency:insert` (218 calls × 3): **`654`** (`41.7%`)
- `rate_limit` (`update_hot` 3 + `upsert_fallback` 30 do các đợt cách nhau > 60 giây window): **`33`** (`2.1%`)
- `sync_state:reserve_or_comp` (14 pushes × 1): **`14`** (`0.9%`)
- `user_devices:upsert` (14 pushes, trong cửa sổ 1 giờ): **`0`** (`0.0%`)
- Tổng cộng `sync_records` + `sync_idempotency` chiếm **`1,521 / 1,568 = 97.0%`** lượng ghi D1! *(Tương tự trên `5b` xóa 20 bookmark: 20 tombstone update tại chỗ tốn `60` writes trên `sync_records` + `60` trên `sync_idempotency` + `4` `user_sync_state` + `4` `rate_limits` = `128` writes, `0 B` cấp phát trang mới vì tái sử dụng chính row cũ và đặt `payload_json = NULL`.)*

**Giải phẫu `D1 subrequests` trên batch lớn nhất (`Probe A` = 50 mutations):**
1. `auth:session_lookup` (`1`)
2. `rate_limit:update_hot` (`1`) + `rate_limit:upsert_fallback` (`1`, chỉ lần đầu mỗi cửa sổ 60s)
3. `sync_state:select` (`1`)
4. `idempotency:lookup` (`3` chunks: 20 + 20 + 10)
5. `sync_records:batch_lookup` (`1` `db.batch` gồm 50 PK point lookups)
6. `sync_state:reserve_or_comp` (`1`)
7. `db.batch(writeStatements)` (`1` `db.batch` gồm 50 upserts + 50 idempotency inserts + 1 device upsert = 101 statements)
- **Tổng: `10` subrequests** (`9` khi rate-limit window đã ấm; tối đa `12` nếu lazy compaction 24h trùng đúng lượt push đó) — thấp hơn **4–5×** so với trần **`50` subrequests/invocation**.

### 4.1. Ghi chú Worker CPU Time & độ trễ
- **`MEASURED (Preview wrangler tail — Version 697862ff)`:**
  - `GET /api/auth/google/start`: `cpuTime = 6 ms`, `wallTime = 243 ms`, `outcome = "ok"`.
  - `GET /api/auth/google/callback` (gồm đổi mã OIDC + xác minh chữ ký RS256 JWKS): `cpuTime = 15 ms`, `wallTime = 289 ms`, `outcome = "ok"` (Cloudflare edge cho phép hoàn thành burst ngắn nhẹ trên 10 ms khi verify RSA, không bị kill).
- **`MEASURED (Local V8 JS — trung bình 50 lần gọi `SyncPushRequestSchema.parse()`):**
  - `n = 1` mutation: **`0.05 ms`**
  - `n = 10` mutations: **`0.11 ms`**
  - `n = 32` mutations (10 MCQ batch): **`0.26 ms`**
  - `n = 50` mutations (max batch): **`0.33 ms`**
- **Đánh giá:** Đường `/api/sync/push` và `/api/sync/pull` dùng Zod validation `< 0.35 ms` + JSON serialize/SHA-256 cookie `< 0.2 ms`, nằm rất sâu dưới mức `10 ms` CPU danh nghĩa của Workers Free.

---

## 5. Kiểm toán hiệu quả backend Wave R3 (Before / After — zero semantics change)

### 5.1. Các thay đổi đã áp dụng (có bằng chứng benchmark)
1. **`worker/sync.ts` — `fetchExistingSyncRecords()`:** thay truy vấn `WHERE user_id = ? AND ((entity_type = ? AND entity_key = ?) OR ...)` (bị SQLite lập kế hoạch quét toàn bộ row của user qua `idx_sync_records_pull (user_id=?)`) bằng **1 lệnh `db.batch()` chứa các điểm tra cứu khóa chính** `WHERE user_id = ? AND entity_type = ? AND entity_key = ?` (`3` tham số ràng buộc/câu lệnh, `1` D1 subrequest).
2. **`worker/sync.ts` — `handleSyncBootstrap()`:** đổi `server_rev <= ?` thành **`+server_rev <= ?`** (toán tử `+` một ngôi chuẩn hóa của SQLite để bỏ qua `idx_sync_records_pull`) và đổi điều kiện keyset thành **`(entity_type, entity_key) > (?, ?)`**, ép SQLite đọc thẳng trên PK `(user_id, entity_type, entity_key)` theo thứ tự `O(N)` và loại bỏ `USE TEMP B-TREE FOR ORDER BY`.
3. **`worker/sync.ts` — `ensureUserSyncState()`:** đổi sang `SELECT` trước, chỉ chạy `INSERT OR IGNORE` + `SELECT` lại khi dòng chưa tồn tại (cắt **1** D1 subrequest dư trên mọi `bootstrap`, `pull`, `push`).
4. **`worker/sync.ts` — `buildDeviceUpsertStatement()`:** thêm guard `WHERE excluded.last_seen_at_ms - user_devices.last_seen_at_ms >= 3600000` (cập nhật `last_seen_at_ms` tối đa 1 lần/giờ thay vì mỗi lần push).
5. **`worker/rateLimit.ts` — `checkRateLimit()`:** thêm hot-path nguyên tử `UPDATE rate_limits SET count = count + 1 WHERE bucket_key = ? AND window_start_ms + ? > ? AND count <= ? RETURNING window_start_ms, count` (bỏ `window_start_ms` khỏi mệnh đề `SET` để SQLite **không** ghi lại chỉ mục `idx_rate_limits_window`, giảm từ `2 → 1` `rows_written` trên mọi request trong cùng cửa sổ 60s), giữ nguyên `INSERT ... ON CONFLICT DO UPDATE RETURNING` làm fallback khi tạo bucket mới / sang cửa sổ mới / vượt ngưỡng.
6. **`worker/http.ts` — `isD1QuotaOrTransientError()`:** bổ sung mẫu `maximum (?:db |database )?size|maximum size for a database` bên cạnh regex sẵn có (đã khớp chính xác cả 2 thông báo hạn mức ngày chính thức của Cloudflare D1: `"Your account has exceeded D1's free tier daily row read limit."` và `"Your account has exceeded D1's free tier daily row write limit."` → trả `503 QUOTA_EXCEEDED`, đồng thời vẫn trả `false` với lỗi logic như `UNIQUE constraint failed`).
7. **`worker/auth.ts` — `authenticateRequest()`:** đã đọc kiểm tra — trượt gia hạn `last_seen_at_ms` ở ngưỡng `24h` và xoay `token_hash` ở `<= 50%` idle window (`3.5 ngày`), không phát sinh ghi D1 thừa trên request đọc thường ngày; không cần chỉnh sửa.

### 5.2. Bảng so sánh Before → After (`MEASURED (Local Wrangler D1)`)

| Kịch bản | Subreq (Trước → Sau) | `rows_read` (Trước → Sau) | Δ `rows_read` | `rows_written` (Trước → Sau) | Δ `rows_written` |
| --- | --- | --- | ---: | --- | ---: |
| `1.` Onboarding *(cold buckets)* | `19 → 21` | `21 → 22` | `+4.8%` | `25 → 25` | `0.0%` |
| `2a.` 100 MCQ batch 10 *(draft)* | `100 → 81` | `3,284 → 365` | **`-88.9%`** | `2,316 → 2,297` | `-0.8%` |
| `2b.` 100 MCQ batch 5 *(draft)* | `160 → 142` | `3,529 → 452` | **`-87.2%`** | `2,356 → 2,318` | `-1.6%` |
| `2c.` 100 MCQ unbatched 1/push | `803 → 713` | `17,174 → 1,044` | **`-93.9%`** | `2,676 → 2,486` | **`-7.1%`** |
| `2d.` 100 MCQ batch 10 *(no draft)* | `100 → 81` | `1,844 → 275` | **`-85.1%`** | `1,616 → 1,597` | `-1.2%` |
| `3a.` Full 50Q mock *(full PA)* | `72 → 66` | `2,713 → 191` | **`-93.0%`** | `853 → 843` | `-1.2%` |
| `4a.` 50 flashcards batch 10 | `40 → 36` | `2,380 → 87` | **`-96.3%`** | `370 → 362` | `-2.2%` |
| `4b.` 50 flashcards unbatched | `403 → 358` | `352 → 362` | `+2.8%` | `551 → 457` | **`-17.1%`** |
| `5a.` Add 20 bookmarks | `32 → 30` | `2,034 → 51` | **`-97.5%`** | `156 → 149` | `-4.5%` |
| `5b.` Delete 20 bookmarks | `32 → 28` | `2,104 → 88` | **`-95.8%`** | `136 → 128` | `-5.9%` |
| `6.` Second-device bootstrap | `25 → 21` | `4,010 → 544` | **`-86.4%`** | `10 → 6` | **`-40.0%`** |
| `7.` Post-offline catch-up (35) | `15 → 14` | `1,100 → 85` | **`-92.3%`** | `252 → 251` | `-0.4%` |
| `8a.` Study day realistic | `143 → 134` | `2,027 → 554` | **`-72.7%`** | `1,585 → 1,568` | `-1.1%` |
| `Probe A.` Max 50-mut push | `12 → 10` | `9 → 10` | `+11.1%` | `355 → 354` | `-0.3%` |

*(Ghi chú: ở tài khoản tích lũy cuối học kỳ có `3,000–4,500` bản ghi, mức tiết kiệm `rows_read` từ sửa lỗi query plan còn lớn hơn rất nhiều — từ hàng nghìn dòng đọc mỗi lần push và `>100,000` dòng đọc mỗi lần bootstrap giảm xuống đúng số bản ghi thực sự chạm tới.)*

---

## 6. Phân tích dung lượng lưu trữ (`MEASURED (SQLite 4 KiB Page Probe)`)

Đo trên lược đồ thực `migrations/0001_init.sql` (`baseEmptyBytes = 110,592 B` cho 8 bảng + 7 index trống; kích thước `size_after` quan sát trên Wrangler D1 sau toàn bộ kịch bản benchmark là `2,322,432 B` trước và tương đương sau tối ưu):

| Thực thể / Bảng | Cỡ mẫu (`n`) | Payload JSON TB (B) | Steady-state 4 KiB page (B/row) | Sau `VACUUM` (B/row) | Ghi chú |
| --- | ---: | ---: | ---: | ---: | --- |
| `question_progress` | 200 | 409 | **840** | 819 | Kèm PK + 2 secondary index |
| `practice_attempt` | 200 | 370 | **819** | 819 | Append-only (`is_immutable = 1`) |
| `question_draft` | 200 | 371 | **819** | 819 | Nháp tiếng Việt ngắn |
| `mistake` | 200 | 560 | **1,044** | 1,024 | 1 entry lịch sử sai + ghi chú ngắn |
| `flashcard_progress` | 200 | 641 | **1,044** | 1,044 | Kèm `reviewLog` 3 lượt SM-2 |
| `bookmark` | 200 | 256 | **696** | 696 | Kèm ghi chú ngắn tiếng Việt |
| `lesson_progress` | 200 | 284 | **717** | 717 | Kèm `completionStateHlc` |
| `exam_attempt` (25Q submitted) | 30 | 8,539 | **8,875** | 8,875 | Frozen `ExamScoreSnapshot` 25 câu |
| `exam_attempt` (50Q submitted) | 30 | 15,525 | **16,384** | 16,384 | Frozen `ExamScoreSnapshot` 50 câu |
| `exam_attempt` (197Q max ref) | 1 | 56,628 | — | — | Chỉ bằng `21.6%` trần `262,144 B` / record |
| `sessions` (overhead/phiên) | 500 | — | **344** | 328 | PK `token_hash` + 2 index (`user`, `expires`) |
| `sync_idempotency` (7 ngày) | 500 | — | **319** | 303 | Dọn lười sau 7 ngày theo user |
| Tombstone (`deleted = 1`, 180 ngày) | 500 | 0 | **377** | 369 | `payload_json = NULL`, chỉ còn cột metadata + index |

- **Hệ số khuếch đại lưu trữ (B-tree + metadata + index):** riêng bảng `sync_records` hỗn hợp đạt **`1.52×`** steady-state (`1,978,368 B` vs `1,300,120 B` raw JSON; `1.47×` sau `VACUUM`). Khi cộng thêm `sync_idempotency` (7 ngày), `sessions`, và tombstone (180 ngày), tổng hệ số thực tế nằm quanh **`2.16×–2.25×`** tổng raw JSON payload.

---

## 7. Dự báo sức chứa theo DAU — `MODELED`

Quy ước trạng thái: `COMFORTABLE` (`< 70%`), `MONITOR` (`>= 70%`), `OPTIMIZE` (`>= 85%`), `EXCEEDS` (`>= 100%`).

### 7.1. Hồ sơ chính: Ngày học chuyên sâu `S8a` (`MEASURED`: 19 HTTP req, 554 rows read, 1,568 rows written / DAU / ngày)
*(40 MCQ có nháp + 1 đề thi thử 25 câu kèm synthetic `practice_attempt` + 20 flashcard + 4 thêm/2 xóa bookmark + 2 bài học + 2 lần mở app & pull trên 2 thiết bị = 218 mutations/ngày. Nếu cộng thêm hao phí khấu hao 24h gồm 1 lần trượt `sessions` [+2] + 1 lần `lazy_maintenance` [+1] + 1 lần chạm `user_devices` [+1] = **`1,572` rows written/ngày**, ngưỡng DAU giữ nguyên.)*

| DAU đăng nhập | Workers req/ngày (% 100k) | D1 rows read/ngày (% 5M) | D1 rows written/ngày (% 100k) | Trạng thái | Tuần thi 2× rows written (% 100k) | Trạng thái 2× |
| ---: | ---: | ---: | ---: | --- | ---: | --- |
| **50** | 950 (0.9%) | 27,700 (0.6%) | 78,400 (**78.4%**) | `MONITOR` | 156,800 (156.8%) | `EXCEEDS` |
| **100** | 1,900 (1.9%) | 55,400 (1.1%) | 156,800 (**156.8%**) | `EXCEEDS` | 313,600 (313.6%) | `EXCEEDS` |
| **250** | 4,750 (4.8%) | 138,500 (2.8%) | 392,000 (**392.0%**) | `EXCEEDS` | 784,000 (784.0%) | `EXCEEDS` |
| **500** | 9,500 (9.5%) | 277,000 (5.5%) | 784,000 (**784.0%**) | `EXCEEDS` | 1,568,000 (1,568.0%) | `EXCEEDS` |
| **1,000** | 19,000 (19.0%) | 554,000 (11.1%) | 1,568,000 (**1,568.0%**) | `EXCEEDS` | 3,136,000 (3,136.0%) | `EXCEEDS` |
| **2,000** | 38,000 (38.0%) | 1,108,000 (22.2%) | 3,136,000 (**3,136.0%**) | `EXCEEDS` | 6,272,000 (6,272.0%) | `EXCEEDS` |

### 7.2. So sánh nhanh với cường độ ôn tập nhẹ hơn (theo #1 bottleneck `100,000` rows written/ngày)

| Hồ sơ hoạt động / DAU / ngày | Muts | HTTP req | Rows read | Rows written | 50 DAU | 100 DAU | 250 DAU | 500 DAU | 1,000 DAU | 2,000 DAU |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- | --- | --- | --- |
| **`S8a` chuyên sâu** *(đo, hiện tại)* | 218 | 19 | 554 | 1,568 | `78.4%` (`MONITOR`) | `156.8%` | `392.0%` | `784.0%` | `1,568.0%` | `3,136.0%` |
| **`S8a` + 24h amortized** *(mô hình)* | 218 | 19 | 557 | 1,572 | `78.6%` (`MONITOR`) | `157.2%` | `393.0%` | `786.0%` | `1,572.0%` | `3,144.0%` |
| **`S8b` không draft / không mock PA** *(đo)* | 153 | 18 | 427 | 1,111 | `55.5%` (`COMFORTABLE`) | `111.1%` | `277.8%` | `555.5%` | `1,111.0%` | `2,222.0%` |
| **Ngày ôn thường nhẹ** *(mô hình: 15 MCQ + 10 FC + 2 bm, `61×7+4+10`)* | 61 | 6 | 150 | 441 | `22.1%` (`COMFORTABLE`) | `44.1%` (`COMFORTABLE`) | `110.3%` | `220.5%` | `441.0%` | `882.0%` |

*(Ghi chú: ở hồ sơ ngày ôn thường nhẹ, tuần cao điểm 2× tiêu thụ `44.1%` tại 50 DAU [`COMFORTABLE`] và `88.2%` tại 100 DAU [`OPTIMIZE`]. Ngoài ra, sinh viên chỉ học **chế độ Khách** không tính vào giới hạn D1 ở trên.)*

### 7.3. Mốc DAU vượt ngưỡng chính xác (First Bottleneck = `D1 rows written/day`)

| Tài nguyên / Hồ sơ | Ngưỡng `70%` | Ngưỡng `85%` | Ngưỡng `95%` | Ngưỡng `100%` (trần ngày) |
| --- | ---: | ---: | ---: | ---: |
| **#1 `D1 rows written` — `S8a` (1,568/DAU)** | **44 DAU** *(44.6)* | **54 DAU** *(54.2)* | **60 DAU** *(60.6)* | **63 DAU** *(63.8)* |
| **#1 `D1 rows written` — `S8a` + 24h maint (1,572/DAU)** | **44 DAU** *(44.5)* | **54 DAU** *(54.1)* | **60 DAU** *(60.4)* | **63 DAU** *(63.6)* |
| **#1 `D1 rows written` — `S8a` Peak Exam Week 2× (3,136/DAU)** | **22 DAU** | **27 DAU** | **30 DAU** | **31 DAU** *(31.9)* |
| `D1 rows written` — `S8b` (1,111/DAU) | 63 DAU | 76 DAU | 85 DAU | 90 DAU |
| `D1 rows written` — Ngày ôn nhẹ (441/DAU) | 158 DAU | 192 DAU | 215 DAU | 226 DAU |
| `Workers requests` — `S8a` (19/DAU) | 3,684 DAU | 4,473 DAU | 5,000 DAU | 5,263 DAU |
| `D1 rows read` — `S8a` (554/DAU, sau Wave R3) | 6,317 DAU | 7,671 DAU | 8,574 DAU | 9,025 DAU |

---

## 8. Sức chứa tổng số tài khoản lưu trữ — `MODELED` (tách biệt với DAU)

Tính theo kích thước **steady-state** (chưa `VACUUM`, `4 KiB` SQLite page, trừ sẵn `110,592 B` schema gốc và cộng `1,024 B` cố định cho `users` + `user_sync_state` + `user_devices`):

| Hồ sơ tài khoản | Thành phần bản ghi | Raw JSON (B) | Tổng trên D1 gồm index + meta | Hệ số | Giới hạn `500 MB` thập phân (`5×10⁸ B`) *(70% / 85% / 95%)* | Giới hạn `500 MiB` (`524.3 MB`) | Trần `5 GB` account *(10 DB nếu shard)* |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: |
| **Light** *(ôn nhanh)* | 100 Q, 120 PA, 100 draft, 25 mistake, 40 FC, 15 bm, 10 lesson, 1 mock 50Q, 10 tombstone, 2 session, 120 idem-7d | 184,245 | **409,796 B** *(400.2 KiB / 0.39 MiB)* | 2.22× | **1,219** *(853 / 1,036 / 1,158)* | 1,279 | 12,201 |
| **Typical** *(ôn giữa/cuối kỳ)* | 350 Q, 500 PA, 350 draft, 90 mistake, 120 FC, 40 bm, 25 lesson, 5 mock 50Q, 50 tombstone, 2 session, 450 idem-7d | 680,285 | **1,501,187 B** *(1.43 MiB)* | 2.21× | **332** *(232 / 282 / 315)* | 349 | 3,330 |
| **Heavy semester** *(1.5 lượt/Q)* | 1,000 Q, 1,500 PA, 1,000 draft, 250 mistake, 245 FC, 100 bm, 44 lesson, 15 mock 50Q, 150 tombstone, 3 session, 1,500 idem-7d | 1,903,016 | **4,288,294 B** *(4.09 MiB)* | 2.25× | **116** *(81 / 98 / 110)* | 122 | 1,165 |
| **Heavy semester** *(1.0 lượt/Q)* | Như trên nhưng 1,000 PA & 1,000 idem-7d | 1,718,016 | **3,719,294 B** *(3.55 MiB)* | 2.16× | **134** *(93 / 113 / 127)* | 140 | 1,344 |

*(Trong hồ sơ Heavy `4.09 MiB`, 3 thành phần chiếm dung lượng lớn nhất là `practice_attempt` `1.17 MiB` [28.6%], `question_progress` `0.80 MiB` [19.6%], và `question_draft` `0.78 MiB` [19.1%]; `sync_idempotency` 7 ngày chiếm `0.46 MiB` [11.2%] và sẽ tự rút xuống sau khi sinh viên ngừng làm bài >7 ngày; 15 đề thi thử 50 câu chỉ chiếm `0.23 MiB` [5.7%]; 150 tombstone 180 ngày chỉ chiếm `55.2 KiB` [1.3%]; 3 phiên đăng nhập chỉ `1.0 KiB` [<0.03%].)*

---

## 9. Lộ trình mở rộng tương lai (chỉ thực hiện khi chạm ngưỡng >= 85%, không đổi v1.2.0)

1. **Giảm write amplification ở v1.3 (`$0/month`, ước tính tăng trần DAU lên ~2–2.8×):**
   - Migration tái tạo `sync_records` và `sync_idempotency` sang `WITHOUT ROWID`: bỏ 2 PK autoindex thừa → giảm từ `7 → 5 rows_written / new mutation` (**`-28.6%`**).
   - Không đồng bộ riêng `question_draft` cho câu đã chấm và không có ghi chú `scratchpad` (vì đáp án cuối đã nằm trong `question_progress`), và gộp/dẫn xuất sự kiện `mock_exam` từ `exam_attempt.snapshot` đóng băng thay vì đẩy thêm 25–50 dòng `practice_attempt` riêng lẻ (**`-30%` đến `-55%`** tổng mutation khi làm bài).
2. **Nâng cấp tùy chọn (chỉ khi chủ dự án tự phê duyệt):** Workers Paid (`$5/month`) bao gồm `50,000,000` D1 rows written/tháng (~`1.67M`/ngày, gấp **16.7×** Free Tier — đủ cho **>1,000 DAU** ngay cả với hồ sơ `S8a` chuyên sâu!), `25B` rows read/tháng, và `5 GB` lưu trữ (`10 GB`/DB).
