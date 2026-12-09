# Cloudflare Free Tier Capacity & Cost Analysis — Exam Studio v1.2.0

- **Ngày tính toán:** 2026-12-09
- **Tài khoản áp dụng:** `S***@icloud.com's Account (...026e)` — **100% Free Tier ($0.00/tháng)**, không bật thẻ/billing, không nâng cấp tự động.
- **Database Preview:** `exam-studio-sync-preview-db` (Cloudflare D1, region `APAC`, UUID `9f838e39-e361-4998-be92-dbe06b1febbe`).

---

## 1. Bảng hạn mức chính thức Cloudflare Free Tier (xác minh ngày 2026-12-09)

| Dịch vụ | Chỉ số | Giới hạn Free Tier | Ghi chú resets / phạm vi |
| --- | --- | ---: | --- |
| **Workers Free** | Worker requests (invocations) | **100,000 req / ngày** | Reset 00:00 UTC hàng ngày; tính chung toàn account |
| **Workers Free** | CPU time / invocation | **10 ms CPU / request** | Không tính thời gian chờ I/O mạng/D1 |
| **Workers Static Assets** | Static asset requests (khớp `./dist`) | **Không giới hạn (Unlimited)** | Bypass Worker completely (0 invocations) |
| **Workers Static Assets** | Số file tối đa / version | **20,000 files** | Exam Studio hiện tại chỉ vài trăm file (assets + packs + figures) |
| **Workers Static Assets** | Kích thước tối đa / file | **25 MiB / file** | Các pack JSON & figure nhỏ hơn rất nhiều |
| **D1 Free** | Rows read | **5,000,000 rows read / ngày** | Tính theo số dòng SQLite **quét qua** (cần index chuẩn!) |
| **D1 Free** | Rows written | **100,000 rows written / ngày** | Mỗi dòng `INSERT`/`UPDATE`/`DELETE` (kèm mỗi index entry nếu tính trên một số phép — tính hệ số an toàn 1.0–1.5× ở dưới) |
| **D1 Free** | Tổng dung lượng lưu trữ (account) | **5 GB** | Tính chung toàn account |
| **D1 Free** | Dung lượng tối đa / database | **500 MB / DB** | Giới hạn cho 1 database `exam-studio-sync-*-db` |
| **D1 Free** | Số database tối đa / account | **10 DBs** | Preview dùng 1 DB (`exam-studio-sync-preview-db`), production sau này dùng 1 DB (2/10) |

---

## 2. Chi phí đơn vị (Requests, D1 Rows Read, D1 Rows Written) cho từng API

Nhờ chỉ mục chặt (`PK(token_hash)`, `PK(user_id, entity_type, entity_key)`, `idx_sync_records_pull(user_id, server_rev)`, `PK(user_id, idempotency_key)`):

| Thao tác | Worker Req | D1 Rows Read (TB) | D1 Rows Written (TB) | Ghi chú tối ưu |
| --- | ---: | ---: | ---: | --- |
| Tải SPA, JS, CSS, `/packs/*.json`, `/figures/*` | **0** | **0** | **0** | Workers Static Assets miễn phí |
| SPA client-side deep-link navigation (F5 `/it3180/practice`) | 1 | **0** | **0** | `env.ASSETS.fetch('/index.html')` |
| `GET /api/auth/session` (**Guest, không cookie**) | 1 | **0** | **0** | Trả `{ authenticated: false }` ngay trước khi chạm D1 |
| `GET /api/auth/session` (**Đã đăng nhập**) | 1 | 3 | 0 *(hoặc 1 mỗi 24h sliding TTL)* | 1 `sessions` + 1 `users` + 1 `user_sync_state` |
| `GET /api/sync/pull` (không có thay đổi mới) | 1 | 3 | 0 | 1 `sessions` + 1 `user_sync_state` (short-circuit nếu `current_rev === cursor`!) + 0 `sync_records` |
| `GET /api/sync/pull` (kéo `k = 10` bản ghi thay đổi) | 1 | `3 + k` ≈ 13 | 0 | Index scan đúng `server_rev > cursor LIMIT 101` |
| `POST /api/sync/push` (batch `b = 10` mutations sau debounce 5s) | 1 | `2 + 2b` ≈ 22 | `1 + 2b` ≈ 21 | Read: 1 `sessions`, 1 `user_sync_state`, `b` `sync_idempotency`, `b` `sync_records`. Write: 1 `user_sync_state`, `b` `sync_records`, `b` `sync_idempotency`. |
| `POST /api/sync/push` (nếu tính thêm sliding `user_devices.last_seen` tối đa 1 lần/ngày) | — | — | +0.05 TB | Chỉ cập nhật `user_devices` khi quá 24h |
| `GET /api/sync/bootstrap` (lần đầu trên máy mới, 2,450 bản ghi, `limit = 100`) | 25 | ~2,525 | 0 | Chỉ xảy ra **1 lần duy nhất** khi đăng nhập trên thiết bị mới (hoặc `CURSOR_EXPIRED` sau 180 ngày) |
| Google Login (`start` + `callback`) | 2 | ~5 | ~6 | Insert + delete `oauth_states`, upsert `users`, `user_sync_state`, `user_devices`, insert `sessions` |
| **Ghi chú Rate Limit D1:** | — | *(+0 in-memory)* | *(+0 với push/pull thường)* | Chỉ dùng in-memory isolate limiter cho burst `pull`; chỉ ghi `rate_limits` D1 cho `/api/auth/google/*` & `DELETE /api/account` (hoặc cập nhật khi isolate phát hiện lưu lượng cao), tránh cộng thêm +1 D1 write cho mọi request sync! |

### Vì sao Debounce 5 giây + Coalescing là yếu tố sống còn
Trong một phiên luyện tập 60 phút:
- Sinh viên chọn đáp án, gõ nháp (debounce local 350ms → ~10 lần `db.questionDrafts.put`/câu), bấm kiểm tra (`draft` + `progress` + `practice_attempt` + `mistake` = 4 writes), chuyển câu (`practice_session` sau 220ms).
- **Không debounce/coalesce:** 1 câu hỏi ≈ 14–16 push requests (~400–500 push/giờ, ~1,500 D1 writes/giờ).
- **Có debounce 5 giây + coalesce theo `[entityType+entityKey]` + batch `<= 50`:** 10 lần gõ nháp co lại thành **1 mutation `question_draft`**; cả cụm (draft + progress + practice_attempt + session) gom vào **1 request `POST /api/sync/push`** chứa `~4–8` mutations. Giảm **~85–90% Worker invocations** và **~70% D1 rows written**!
- Giả sử **1 sinh viên hoạt động hàng ngày (1 DAU)** học 60–90 phút/ngày (~25 câu trắc nghiệm + 20 flashcard + 1 bài học + 0.3 đề thi thử 40 câu + đổi giữa 2 thiết bị MacBook & iPhone):
  - **Số mutation logic sau coalesce/ngày:**
    - 25 câu luyện tập × 3.5 mutations (`question_draft`, `question_progress`, `practice_attempt`, thỉnh thoảng `mistake`/`bookmark`) ≈ **88 mutations**
    - 20 flashcard × 1 mutation ≈ **20 mutations**
    - 1 bài học + 2 trang slide ≈ **3 mutations**
    - 0.3 đề thi thử (debounce 5s trong 40 phút, gom ~5 câu/lần + 1 submit + 12 `practice_attempt`/`question_progress`) ≈ **20 mutations**
    - `practice_session` coalesced ≈ **12 mutations**
    - **Tổng ≈ 143 mutations coalesced / DAU / ngày**, gửi trong **~28 request `POST /api/sync/push`** (trung bình ~5.1 mutations/batch).
  - **Số request đọc/ngày / DAU (0 idle polling):**
    - 4 lần mở/quay lại tab (`session` check + `pull` khi ẩn ≥ 60s) trên 2 thiết bị ≈ 4 `session` + 8 `pull` + 2 SPA reload = **14 requests**.
  - **Tổng chi phí ước tính cho 1 DAU / ngày:**
    - Worker requests: `28 push + 14 read/nav` ≈ **42 req / DAU / ngày**
    - D1 rows read: `(28 × 12.2) + (4 × 3) + (8 × 8)` ≈ **~420 rows read / DAU / ngày** (cộng khấu hao 10% thiết bị mới bootstrap ≈ **670 rows read / DAU / ngày**)
    - D1 rows written: `28 × 1 (user_sync_state) + 143 × 2 (sync_records + sync_idempotency) + 2 (session/device refresh + lazy prune)` ≈ **~316 rows written / DAU / ngày** *(dự phòng thêm 1.5× hệ số nặng / mùa thi cao điểm = **~475 rows written / DAU / ngày**).*

---

## 3. Mô hình hóa tải theo 3 kịch bản (kèm Bottleneck)

| Kịch bản | Worker Req / ngày (`% của 100k`) | D1 Rows Read / ngày (`% của 5M`) | D1 Rows Written / ngày (`% của 100k`) | D1 Rows Written cao điểm 1.5× | Lưu trữ D1 (kèm index + overhead ~1.45×) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **1 Solo Student** (MacBook + iPhone) | **~42** (0.04%) | **~670** (0.01%) | **~316** (0.32%) | **~475** (0.48%) | **~1.9 MB** (0.38% của 500 MB/DB) |
| **50 DAU** (1 lớp học phần) | **~2,100** (2.1%) | **~33,500** (0.67%) | **~15,800** (15.8%) | **~23,750** (23.8%) | **~94 MB** (18.8% — nếu 50 user active) |
| **200 DAU** (mùa ôn thi cuối kỳ đông) | **~8,400** (8.4%) | **~134,000** (2.68%) | **~63,200** (63.2%) | **~95,000** (95.0% — **SÁT TRẦN!**) | **~376 MB** (75.2% — nếu 200 user active) |

*(Ghi chú: Nếu cộng thêm 500 khách vãng lai **không đăng nhập** mở web mỗi ngày, chi phí D1 read/write tăng thêm = **0** và Worker req chỉ tăng ~500–1,000 req/ngày = 0.5–1%.)*

### Xác định chính xác nút cổ chai (Bottleneck)
1. **Nút cổ chai số 1 (lưu lượng ngày): `D1 100,000 rows written / ngày`!**
   - Ở mức ôn thi trung bình (~316 writes/DAU/ngày), 1 database D1 Free phục vụ thoải mái **~150–250 DAU** (ngưỡng lý thuyết ~316 DAU trước khi chạm 100k; nên giữ headroom 70% tương ứng **~220 DAU**).
   - Ở mùa thi cao điểm gấp 1.5× (~475 writes/DAU/ngày), trần an toàn là **~150–200 DAU**.
   - So sánh: Worker requests mới chỉ dùng **8.4%** và D1 rows read mới dùng **2.7%** tại 200 DAU!
2. **Nút cổ chai số 2 (lưu trữ dài hạn): `D1 500 MB / database`!**
   - Mỗi sinh viên active chiếm ~1.88 MB trong D1 (xem `docs/v1.2/CURRENT-DATA-SCHEMA-AUDIT.md` Mục 7) → tối đa **~265 sinh viên full-active** (hoặc ~80 power user 6 MB) trên 1 DB trước khi nén `practice_attempt`.
   - **Đòn bẩy tối ưu tức thì nếu cần tăng gấp 2.5× sức chứa mà vẫn ở Free Tier $0:**
     - **Tăng debounce push** từ `5s` → `10s` (giảm thêm ~20% D1 writes từ `question_draft` / `practice_session`).
     - **Chỉ emit `practice_attempt` khi user có ≥ 2 thiết bị** (hoặc giữ cửa sổ `practice_attempt` 30 ngày / gộp vào `question_progress.recentAttemptIds` inline thay vì hàng `sync_records` riêng nếu lượng người dùng vượt 100 DAU) → **cắt giảm ngay ~30–35% tổng D1 writes và ~28% tổng dung lượng D1**!
     - **Tối ưu CPU 10 ms/request:** Trong `POST /api/sync/push`, Zod validate 50 bản ghi nhỏ trên V8 Worker thường mất ~1.5–4 ms CPU; riêng batch chứa nhiều `exam_attempt` lớn (65 KB mỗi bài), client chủ động chia nhỏ batch **theo tổng byte `<= 192 KiB`** (ngoài giới hạn `<= 50` items) để vừa xa trần `512 KiB` body vừa đảm bảo CPU time luôn dưới **5 ms**!

---

## 4. Dấu chân dung lượng Tombstone 180 ngày (`TOMBSTONE_RETENTION_DAYS = 180`)

- Mỗi hàng tombstone trong `sync_records` có `deleted = 1`, `payload_json = NULL`, `payload_bytes = 0` → kích thước thô + index SQLite chỉ khoảng **~180 bytes / tombstone**.
- Trung bình 1 sinh viên tích cực trong 1 học kỳ (180 ngày) xóa: ~40 bookmark, ~150 draft (1 lần reset đề gốc), ~3 lần hủy đề thử, ~10 practice session, ~5 báo lỗi ≈ **~210 tombstones / user** (~**38 KB / user**).
  - Tại 50 users: `50 × 38 KB` ≈ **1.9 MB** (0.38% của 500 MB).
  - Tại 200 users: `200 × 38 KB` ≈ **7.6 MB** (1.52% của 500 MB).
- Kể cả trường hợp cực đoan 1 user reset sạch cả 3 môn (1 lần = ~2,450 tombstones ≈ **440 KB**), sau 180 ngày lazy compaction (`DELETE FROM sync_records WHERE user_id = ? AND deleted = 1 AND deleted_at_ms < ?`) tự động thu hồi toàn bộ và nâng `user_sync_state.min_valid_rev` (bằng 1 batch nhỏ tối đa 200 dòng/lần để không vượt 10 ms CPU).
- `sync_idempotency` (~140 bytes/hàng) chỉ giữ **7 ngày** và được dọn lười mỗi ngày/user: `143 × 7 × 140 B` ≈ **140 KB / active user** (~28 MB ở 200 DAU).

---

## 5. Graceful Degradation khi chạm trần Free Tier (KHÔNG bao giờ bật billing)

| Tình huống vượt ngưỡng | Phản hồi từ Cloudflare / Worker | Hành vi bắt buộc của Client SPA |
| --- | --- | --- |
| Vượt Workers 100k req/ngày | Cloudflare trả `HTTP 429` hoặc `1027` error page | Client bắt non-OK response / non-JSON body, **tạm dừng auto-sync** với exponential backoff (`5m → 15m → 30m`, tôn trọng `Retry-After`), hiển thị badge trung tính: *"Đồng bộ đám mây tạm nghỉ do vượt hạn mức miễn phí trong ngày — toàn bộ bài làm vẫn được lưu an toàn trên máy này."* |
| Vượt D1 100k rows written/ngày hoặc 5M reads/ngày | D1 throw quota/limit error → Worker bắt lỗi, map sang `HTTP 503` với `error.code = 'RATE_LIMITED'` (hoặc `'INTERNAL_ERROR'` kèm `Retry-After: 900`) — không crash uncaught exception | Giữ nguyên mọi entry trong `_syncOutbox` (không xóa, không mất dữ liệu); UI cho phép tiếp tục học, làm đề, xuất sao lưu JSON cục bộ bình thường; tự đồng bộ lại sau khi quota reset lúc **00:00 UTC (07:00 giờ Việt Nam)**. |
| Vượt per-user soft cap (`15,000` records hoặc `16 MiB`) | Worker trả `QUOTA_EXCEEDED` | Dừng retry tự động các mutation gây vượt ngưỡng, hiển thị hướng dẫn rõ (tải sao lưu JSON, dọn draft/báo lỗi cũ). |
| Mất mạng hoàn toàn / offline trên lớp | `navigator.onLine === false` hoặc `fetch` reject `TypeError` | Không gọi mạng; gom outbox trong IndexedDB; lắng nghe sự kiện `online` để đẩy tự động kèm jitter ngẫu nhiên 1–4s (tránh thundering herd khi Wi-Fi giảng đường có mạng lại). |
| Mục static SPA (`/`, `/packs/*`, `/figures/*`) khi Worker chạm 100k req/ngày | **Vẫn truy cập bình thường** | Workers Static Assets unmetered phục vụ thẳng `./dist` (chỉ deep-link không khớp file tĩnh mới qua Worker). |
