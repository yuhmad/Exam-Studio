# Hướng dẫn Giám sát Hạn mức & Bảo vệ Chi phí ($0 Free Tier) — Exam Studio v1.2.0

- **Ngày ban hành:** 2026-12-09
- **Tài khoản Cloudflare (đã che):** `S***@icloud.com's Account (...026e)`
- **Mục tiêu chi phí cứng:** **`$0.00 / tháng`** (100% Cloudflare Free Tier). **Tuyệt đối không** tự động bật Workers Paid (`$5/tháng`), R2, KV, Queues, Durable Objects hay bất kỳ dịch vụ tính phí nào khi chưa có phê duyệt tường minh của Chủ dự án.
- **Tài liệu đối chiếu:**
  - Benchmark đo thực tế cục bộ Wrangler D1 & dự báo DAU: `docs/v1.2/FREE-TIER-CAPACITY-REPORT.md`
  - Phân tích kiến trúc & đơn vị chi phí ban đầu: `docs/v1.2/FREE-TIER-COST-ANALYSIS.md`
  - Hướng dẫn vận hành Day-2: `docs/v1.2/MAINTENANCE-GUIDE.md`
  - Runbook rollback & thu hồi phiên: `docs/v1.2/ROLLBACK-RUNBOOK.md`

> **Nguyên tắc Zero-Overhead & Quyền riêng tư:**
> - **KHÔNG** tạo bảng thống kê/telemetry tùy chỉnh trong Cloudflare D1 (tránh tự đốt hạn mức `100,000 rows written/ngày`).
> - **KHÔNG** thiết lập Cron Trigger Worker định kỳ để đo quota (tránh tốn Worker invocations và D1 reads vô ích).
> - **KHÔNG** lưu telemetry cá nhân theo dõi hành vi người dùng (không analytics pixel, không IP thô, không log nội dung ghi chú hay câu trả lời).

---

## 1. Tài nguyên & Hạn mức Chính thức Cloudflare Free Tier (xác minh `2026-12-09`)

### 1.1. Tài nguyên đang theo dõi

| Môi trường | Worker (`wrangler` config) | URL | D1 Database (`binding: DB`) | Region | D1 UUID *(non-secret)* |
| --- | --- | --- | --- | --- | --- |
| **Production** | `exam-studio` (`wrangler.jsonc`) | `https://exam-studio.exam-studio.workers.dev` | `exam-studio-sync-db` | `APAC` | `586430f9-fa3a-49a6-b1cc-8c5d0916e0b5` |
| **Preview** | `exam-studio-sync-preview` (`wrangler.preview.jsonc`) | `https://exam-studio-sync-preview.exam-studio.workers.dev` | `exam-studio-sync-preview-db` | `APAC` | `9f838e39-e361-4998-be92-dbe06b1febbe` |

*(Tổng database D1 đang dùng trên toàn tài khoản: **`2 / 10 DBs`** — cô lập hoàn toàn, không dùng chung dữ liệu.)*

### 1.2. Hạn mức Free Tier chính thức

| Dịch vụ | Chỉ số | Giới hạn Free Tier | Chu kỳ reset / Phạm vi |
| --- | --- | ---: | --- |
| **Workers Free** | Worker requests (invocations) | **`100,000` req / ngày** | Reset `00:00 UTC` (**`07:00 +07` giờ Việt Nam**); vượt ngưỡng trả HTTP error `1027`; tính chung toàn account |
| **Workers Free** | CPU time / invocation | **`10 ms` CPU** (nominal) | Mỗi request (không tính thời gian chờ I/O mạng/D1) |
| **Workers Static Assets** | Static asset requests (khớp `./dist`: JS, CSS, packs JSON, figures, **139 PDF**) | **Miễn phí & Không giới hạn** | Bypass Worker hoàn toàn (`0` invocations) |
| **Workers Static Assets** | Số file tối đa / version | **`20,000` files** | Hiện tại ~`868–870` files (`~4.3%`) |
| **Workers Static Assets** | Kích thước tối đa / file | **`25 MiB` / file** | PDF lớn nhất hiện tại `17.79 MiB` (`it3180-mat-064`) |
| **D1 Free** | Rows read | **`5,000,000` rows read / ngày** | Reset `00:00 UTC` (**`07:00 +07`**); tính theo số dòng SQLite quét qua (bao gồm index scan) |
| **D1 Free** | Rows written | **`100,000` rows written / ngày** | Reset `00:00 UTC` (**`07:00 +07`**); bao gồm ghi bảng chính và secondary index entries |
| **D1 Free** | Dung lượng tối đa / 1 database | **`500 MB` / DB** | Riêng cho `exam-studio-sync-db` |
| **D1 Free** | Tổng dung lượng lưu trữ account | **`5 GB`** | Tính chung toàn account |
| **D1 Free** | Số database tối đa / account | **`10` DBs** | Đang dùng `2 / 10` |
| **D1 Free** | D1 subrequests / Worker invocation | **`50` subrequests** | Mỗi request tới Worker (`DB.batch([...])` giúp gom nhiều câu lệnh nguyên tử) |

---

## 2. Cách kiểm tra thực tế (0 D1 row reads / writes)

### 2.1. Đường dẫn trực tiếp trên Cloudflare Dashboard

Đăng nhập Cloudflare Dashboard đúng tài khoản **`S***@icloud.com's Account (...026e)`**:

1. **Giám sát Worker Production (`exam-studio`):**
   - `Workers & Pages` → **`exam-studio`** → **`Metrics`**
   - Kiểm tra 4 biểu đồ: **Requests** (chọn khung `24 hours` & `7 days`), **Errors (4xx / 5xx)**, **CPU time (p50 / p99 so với 10 ms)**, **Duration**.
   - *(Lưu ý: Worker requests là tổng chung của toàn account — nếu vẫn mở preview, kiểm tra nhanh thêm `Workers & Pages` → **`exam-studio-sync-preview`** → **`Metrics`**.)*
2. **Giám sát Database D1 Production (`exam-studio-sync-db`):**
   - `Storage & Databases` → **`D1 SQL Database`** → **`exam-studio-sync-db`** → **`Metrics`**
   - Kiểm tra lần lượt: **`Rows read`** · **`Rows written`** · **`Storage`** · **`Read & Write latency`**.
3. **Xem tổng mức sử dụng account (đối chiếu hạn mức ngày UTC):**
   - `Workers & Pages` → **`Overview`** (khung thống kê tổng requests 24h) và `Storage & Databases` → **`D1 SQL Database`** (tổng rows read/written trong ngày của toàn account).

### 2.2. Kiểm tra nhanh read-only qua CLI (`wrangler d1 info`)

Lệnh metadata này trả dung lượng database (`database_size`) và số bảng mà **không** chạy `SELECT` quét bảng người dùng:

```bash
# Kiểm tra dung lượng thực tế của Production D1 (read-only)
npx --no-install wrangler d1 info exam-studio-sync-db

# Kiểm tra Preview D1 nếu cần đối chiếu (read-only)
npx --no-install wrangler d1 info exam-studio-sync-preview-db
```

### 2.3. Tùy chọn nâng cao — Cloudflare GraphQL Analytics API (0 D1 reads/writes)

Nếu về sau Chủ dự án muốn tự chạy một script kiểm tra cục bộ theo yêu cầu (on-demand, **không** cần deploy Worker), có thể đọc trực tiếp 2 dataset telemetry gốc của Cloudflare tại endpoint `https://api.cloudflare.com/client/v4/graphql` bằng scoped API Token chỉ có quyền **`Account Analytics: Read`** (lưu cục bộ ngoài Git):

- **`workersInvocationsAdaptive`:** tổng hợp `sum { requests errors subrequests }` và `quantiles { cpuTimeP50 cpuTimeP99 }` lọc theo `scriptName: "exam-studio"` và khoảng thời gian kể từ `00:00:00Z`.
- **`d1AnalyticsAdaptive`:** tổng hợp `sum { readQueries writeQueries rowsRead rowsWritten }` và `quantiles { queryBatchTimeMsP95 }` lọc theo `databaseId: "586430f9-fa3a-49a6-b1cc-8c5d0916e0b5"` (cùng dataset storage `d1StorageAdaptive` nếu khả dụng trên plan).
- **Lợi thế:** Truy vấn vào tầng analytics của Cloudflare nên phát sinh **đúng `0` Worker invocations** và **`0` D1 row reads/writes**.

---

## 3. Sự thật minh bạch về Cảnh báo tự động trên Free Tier & Lịch kiểm tra thủ công

### 3.1. Giới hạn cảnh báo gốc của Cloudflare Free Tier
- **Những gì Free Tier CÓ:**
  - Cloudflare gửi **email tự động tới email chủ tài khoản** khi D1 **đã chạm ngưỡng 100%** giới hạn `rows read/ngày` hoặc `rows written/ngày`.
  - Mục `Notifications` trên Cloudflare Dashboard có sẵn các thông báo trạng thái nền tảng chung (**Platform Notifications** / incident alerts).
- **Những gì Free Tier KHÔNG CÓ:**
  - **Cloudflare Free Tier KHÔNG cung cấp cảnh báo email tự động tùy biến mịn theo từng mốc `70% / 85% / 95%`** cho mọi hạn mức Workers và D1 (các tính năng spending limits, usage-based billing alerts và cảnh báo ngưỡng chi tiết chủ yếu hướng tới gói trả phí).
  - Do đó, **không được giả định** hệ thống sẽ tự gửi email nhắc sớm ở 70% hay 85% — kiểm soát rủi ro dựa vào **lịch kiểm tra thủ công nhẹ** ở mục 3.2 kết hợp cơ chế tự phòng vệ sẵn có trong ứng dụng (debounce, coalescing, batch, rate limit, `0` idle polling, `0` D1 read cho Khách).

### 3.2. Lịch kiểm tra thủ công đề xuất (giờ Việt Nam `UTC+7`)

> **Mốc giờ quan trọng:** Hạn mức ngày của Workers và D1 reset vào **`00:00 UTC` = `07:00 sáng +07` (giờ Việt Nam)**. Do đó tổng tiêu thụ cao nhất trong một chu kỳ ngày thường rơi vào khoảng `23:00 – 06:59 +07` sáng hôm sau.

| Giai đoạn học kỳ | Tần suất | Khung giờ (`UTC+7`) | Nội dung kiểm tra (~1–2 phút) |
| --- | --- | --- | --- |
| **Trong kỳ bình thường** | 1 lần / tuần | Tối Chủ nhật (~`21:00 +07`) | Mở `Metrics` của `exam-studio` và `exam-studio-sync-db` khung `7 days`; kiểm tra đỉnh ngày của `Rows written`, `Rows read`, `Requests`, `Errors`, và `Storage` (`wrangler d1 info`). |
| **Tuần cao điểm ôn thi cuối kỳ HUST** *(trước & trong đợt thi IT3190/IT3180/IT3120)* | 2 lần / ngày | **`08:00 +07`** và **`21:00 +07`** | - **`08:00 +07`:** xem tổng đỉnh chu kỳ ngày UTC vừa khép lại (`07:00 hôm qua → 07:00 hôm nay`) và xác nhận bộ đếm đã reset sạch.<br>- **`21:00 +07`:** bắt sớm đợt tăng đột biến buổi tối trước ca ôn khuya (`21:00 – 02:00 +07`). |
| **Sau mỗi lần deploy mới** | 1 lần sau +1h & +24h | Theo thời điểm deploy | Xác nhận `5xx = 0%`, không tăng bất thường `rows read/written` per request (dấu hiệu mất index hoặc vòng lặp retry sync). |

---

## 4. Bảng ngưỡng vận hành `70% / 85% / 95% / 100%` & Playbook hành động

| Mốc cảnh báo | Trạng thái | Workers Requests / ngày (`100k`) | D1 Rows Read / ngày (`5M`) | D1 Rows Written / ngày (`100k`) | D1 Storage / DB (`500 MB`) |
| :---: | --- | ---: | ---: | ---: | ---: |
| **< 70%** | `COMFORTABLE` | `< 70,000` | `< 3,500,000` | `< 70,000` | `< 350 MB` |
| **70%** | `MONITOR` | **`70,000`** | **`3,500,000`** | **`70,000`** | **`350 MB`** |
| **85%** | `OPTIMIZE` | **`85,000`** | **`4,250,000`** | **`85,000`** | **`425 MB`** |
| **95%** | `PROTECT` | **`95,000`** | **`4,750,000`** | **`95,000`** | **`475 MB`** |
| **100%** | `EXCEEDED` | **`100,000`** *(error `1027`)* | **`5,000,000`** | **`100,000`** | **`500 MB`** |

### Playbook xử lý theo từng ngưỡng *(TUYỆT ĐỐI không xóa lịch sử học tập hay hạ thấp luật xung đột / tombstone 180 ngày)*

- **Mốc `70%` (`MONITOR` — Quan sát chủ động):**
  1. Chuyển tần suất kiểm tra sang chế độ **cao điểm** (`08:00` & `21:00 +07` hằng ngày).
  2. Đối chiếu tỷ lệ `Rows written / Requests` và kiểm tra biểu đồ `4xx`/`5xx` để loại trừ lỗi retry vòng lặp từ 1 client hoặc bot quét `/api/auth/google/start` (kiểm tra nhanh stream lỗi bằng `npx --no-install wrangler tail --status error` trong 30 giây, không lưu log PII).
  3. Chụp/xuất 1 bản backup snapshot `exam-studio-sync-db` an toàn ngoài repo (`docs/v1.2/MAINTENANCE-GUIDE.md` §3.2) nếu `Storage >= 350 MB`.

- **Mốc `85%` (`OPTIMIZE` — Tối ưu không ảnh hưởng dữ liệu):**
  1. Nếu nút cổ chai là **`D1 Rows Written`** *(nút cổ chai phổ biến nhất)*:
     - Tăng `debounceMs` phía client (ví dụ từ `5s` → `10s–15s`) để gom nhiều lần gõ nháp/chuyển câu `practice_session` vào cùng 1 mutation coalesced và batch lớn hơn (giảm số lần cập nhật `user_sync_state` và số lượt `sync_records` rewrite trung gian).
     - Giảm tần suất push tự động cho `practice_session` (trạng thái vị trí câu đang lọc) trong lúc người dùng bấm chuyển câu liên tiếp — vẫn giữ nguyên đồng bộ đầy đủ cho mọi kết quả bài làm, lỗi sai, đề thi thử, bookmark, bài học và flashcard.
     - Kiểm tra đã khóa môi trường preview (`PREVIEW_ALLOWED_EMAILS`) để lưu lượng thử nghiệm không ăn chung hạn mức `rows written` của account.
  2. Nếu nút cổ chai là **`D1 Rows Read`**:
     - Rà soát `EXPLAIN QUERY PLAN` nếu vừa thêm truy vấn/migration mới, bảo đảm `0` full-table scan.
     - Kéo dài ngưỡng ẩn tab `visibilitychange` trước khi tự động `pull` (ví dụ `60s` → `180s–300s`); người dùng vẫn có thể bấm **`Đồng bộ ngay`** bất cứ lúc nào.
  3. Nếu nút cổ chai là **`D1 Storage` (`>= 425 MB`)**:
     - Kiểm tra số lượng bản ghi kỹ thuật có thể dọn an toàn **mà không chạm dữ liệu học tập hay tombstone `< 180` ngày**: các hàng `oauth_states` đã hết hạn (> 10 phút), `sessions` đã hết hạn (`expires_at_ms < now` hoặc `idle_expires_at_ms < now`), `rate_limits` cửa sổ cũ, và `sync_idempotency` quá 7 ngày (đã có lazy pruning; chỉ chạy truy vấn dọn có điều kiện `LIMIT` nếu có nhiều tài khoản cũ không quay lại kích hoạt lazy prune — xem `MAINTENANCE-GUIDE.md` §3.5).
     - **Tuyệt đối không** rút ngắn `TOMBSTONE_RETENTION_DAYS` xuống dưới 180 ngày hay xóa `exam_attempt` / `mistake` / `question_progress` của người dùng.

- **Mốc `95%` (`PROTECT` — Bảo vệ tính ổn định đến mốc reset `07:00 +07`):**
  1. Đảm bảo preview Worker tạm dừng hoặc bị giới hạn bằng `PREVIEW_ALLOWED_EMAILS` để nhường 100% quota còn lại cho production `exam-studio`.
  2. Nếu phát hiện lạm dụng/bot rõ rệt (tăng vọt request từ bên ngoài vào `/api/auth/*`), siết tạm rate limit auth hoặc áp dụng quy tắc chặn ở Cloudflare Dashboard (WAF / Rate Limiting Rule trong giới hạn free nếu có gắn custom domain).
  3. Nếu đang chạm `95%` lưu lượng học thật trong cao điểm thi cuối kỳ mà `Storage >= 475 MB`, cân nhắc tắt tạm đăng ký/đăng nhập mới theo `docs/v1.2/ROLLBACK-RUNBOOK.md` §2 để tránh ghi nửa chừng lỗi hàng loạt cho người dùng mới, trong khi mọi sinh viên đang mở trình duyệt vẫn học offline bình thường.
  4. Không xóa dữ liệu D1; chuẩn bị thông báo ngắn cho sinh viên biết nút **Cài đặt → Xuất sao lưu JSON** luôn sẵn sàng.

- **Mốc `100%` (`EXCEEDED` — Chạm trần ngày Free Tier):**
  1. **Giữ bình tĩnh — KHÔNG xóa DB, KHÔNG rollback mù quáng, KHÔNG tự ý nhập thẻ bật billing.**
  2. Xác nhận static app vẫn truy cập bình thường (`curl -sS -I https://exam-studio.exam-studio.workers.dev/`).
  3. Đợi bộ đếm ngày tự reset lúc **`00:00 UTC` (`07:00 +07`)**, sau đó kiểm tra lại `Metrics` lúc `08:00 +07` để chắc chắn hàng đợi `_syncOutbox` từ các thiết bị được đẩy bù êm ái (client đã gắn backoff + jitter).
  4. Nếu tình trạng chạm `100%` lặp lại liên tục, xem tiêu chí nâng cấp tự nguyện ở Mục 6.

---

## 5. Trải nghiệm thực tế của sinh viên nếu chạm `100%` Free Tier

Nhờ thiết kế **offline-first**, người dùng **không bị gián đoạn việc ôn thi và không mất bài làm**:

- **Học tập cục bộ không ngừng nghỉ:** Chế độ Khách (`exam_studio_v1`) lẫn tài khoản đã đăng nhập (`exam_studio_acct_<sha256_24(userId)>`) tiếp tục đọc/ghi IndexedDB cục bộ bình thường (luyện tập, thi thử tính giờ, flashcard, sổ lỗi sai, bookmark, bài học, lộ trình).
- **139 PDF, subject packs JSON, hình ảnh & tài nguyên tĩnh:** Được phục vụ trực tiếp qua Workers Static Assets (**không giới hạn, bypass Worker**), vẫn mở bình thường. *(Lưu ý duy nhất khi Workers requests chạm 100k: truy cập thẳng URL gốc `/` khớp `index.html` vẫn hoạt động; F5 trực tiếp ở deep-link SPA không khớp file tĩnh đi qua Worker fallback có thể gặp Cloudflare error `1027` cho đến `07:00 +07`.)*
- **An toàn hàng đợi `_syncOutbox`:** Khi `POST /api/sync/push` hoặc `GET /api/sync/pull` nhận HTTP `429` / `503` / Cloudflare `1027` (hoặc thông điệp hạn mức D1 Free Tier), client **giữ nguyên** toàn bộ thay đổi trong `_syncOutbox` (tuyệt đối không xóa), không bao giờ hiển thị stack trace hay câu SQL thô.
- **Thông báo UI thân thiện & tự phục hồi:** Trạng thái đồng bộ chuyển sang nhãn bình tĩnh (ví dụ **`Đồng bộ gặp lỗi`** / thông báo tạm đạt giới hạn đồng bộ), tự động giãn nhịp thử lại theo **exponential backoff** (tôn trọng header `Retry-After` nếu có). Khi hạn mức reset lúc **`07:00 +07` (`00:00 UTC`)**, lần mở app / quay lại tab kế tiếp (hoặc khi bấm **`Đồng bộ ngay`**) sẽ tự động đẩy bù toàn bộ bài làm offline lên đám mây.

---

## 6. Tiêu chí khách quan trước khi Chủ dự án cân nhắc nâng cấp Workers Paid (`$5/tháng`)

Chỉ đề xuất — và **chỉ nâng cấp khi Chủ dự án tự tay xác nhận & phê duyệt** — gói **Workers Paid (`$5/tháng`)** nếu xảy ra **ít nhất 1** trong các điều kiện bền vững sau (sau khi đã áp dụng tối ưu ở mốc `85%`):

1. **Vượt ngưỡng lưu lượng lặp lại:** `D1 Rows Written` hoặc `Workers Requests` chạm `>= 85–100%` hạn mức Free Tier **từ `3` ngày trở lên trong cùng `1` tuần** bởi lưu lượng sinh viên học thật (không phải bot hay lỗi retry vòng lặp).
2. **Cận trần dung lượng database:** `exam-studio-sync-db` vượt **`425 MB` (`85%` của `500 MB`)** *sau khi* đã dọn sạch các bảng kỹ thuật hết hạn (`oauth_states`, `sessions`, `rate_limits`, `sync_idempotency` > 7 ngày) và đã tối ưu hợp lý.
3. **Nhu cầu cảnh báo tự động / CPU headroom:** CPU time thực tế trên production thường xuyên vượt sát ngưỡng nominal Free Tier dẫn đến Worker error `1102` (CPU time limit exceeded), hoặc dự án mở rộng công khai vượt quy mô ~1 lớp/đợt thi và cần usage alerts tự động + hạn mức D1 lớn hơn.
