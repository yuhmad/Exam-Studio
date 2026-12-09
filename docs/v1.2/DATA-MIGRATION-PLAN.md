# Data Migration Plan — Exam Studio v1.1.0 → v1.2.0 Cloud Sync

- **Ngày ban hành:** 2026-12-09
- **Mục tiêu:** Đảm bảo mọi người dùng đang ôn thi trên Exam Studio v1.1.0 nâng cấp lên v1.2.0, đăng nhập Google lần đầu, kết nối thêm thiết bị, đăng xuất, chuyển tài khoản Google A ↔ B, hoặc rollback về v1.1.0 **không bao giờ mất hay trộn lẫn dữ liệu học tập**.
- **Tài liệu liên quan:** `docs/v1.2/CURRENT-DATA-SCHEMA-AUDIT.md`, `docs/v1.2/CLOUD-SYNC-ARCHITECTURE.md`, `docs/v1.2/SYNC-CONFLICT-POLICY.md`.

---

## 1. Nâng cấp Dexie cục bộ v1 → v2 (100% Additive, Non-Destructive)

Cả database guest (`exam_studio_v1`) và mọi database tài khoản (`exam_studio_acct_<sha256_24(userId)>`) dùng chung class `ExamStudioDatabase` trong `src/storage/db.ts`.

### 1.1. Nguyên tắc bất biến khi nâng cấp schema
- **Giữ nguyên hoàn toàn** `this.version(1).stores({...})` (13 store và mọi index tại `src/storage/db.ts:82-98`).
- **Thêm `this.version(2).stores({...})`** chỉ khai báo **6 store mới** (trong Dexie 4, chỉ cần giữ/lặp lại y nguyên định nghĩa 13 store v1 không đổi PK và bổ sung 6 store mới — không xóa, không đổi tên, không sửa khóa chính bất kỳ bảng cũ nào):

| Store mới (v2) | Primary Key & Indexes | Sync? | Mục đích |
| --- | --- | --- | --- |
| `practiceAttempts` | `'attemptEventId, subjectId, [subjectId+questionId], questionId, attemptedAt'` | `CLOUD_SYNC` (`practice_attempt`) | Nhật ký sự kiện làm bài append-only bất biến giúp cộng gộp chính xác `questionProgress` đa thiết bị. |
| `_syncOutbox` | `'outboxId, &[entityType+entityKey], entityType, subjectId, hlc, createdAt, nextRetryAt'` | `LOCAL_ONLY` | Hàng đợi mutation chờ đẩy lên cloud, coalesce duy nhất theo `[entityType+entityKey]`. |
| `_syncMeta` | `'key'` | `LOCAL_ONLY` | Con trỏ `lastPulledRev`, `minValidRev`, `lastHlc`, `serverClockOffsetMs`, `bootstrapSnapshotRev`, `bootstrapCursor`, `bootstrapCompleted`, `lastSyncedAt`, `lastError`. |
| `_syncTombstones` | `'[entityType+entityKey], entityType, subjectId, hlc, deletedAt'` | `LOCAL_ONLY` | Tombstone xóa cục bộ giữ 180 ngày (`TOMBSTONE_RETENTION_DAYS = 180`) chống hồi sinh khi merge offline/bootstrap. |
| `_syncConflicts` | `'conflictId, [entityType+entityKey], entityType, subjectId, status, createdAt'` | `LOCAL_ONLY` | Lưu bản draft xung đột từ xa hoặc thông báo clone mock attempt (`status: 'open' \| 'resolved'`). |
| `_migrationJournal` | `'id'` | `LOCAL_ONLY` | Lưu trạng thái từng bước của quy trình di chuyển guest → account để chịu crash/reload và chạy lại idempotent. |

### 1.2. Khởi tạo lazy cho bản ghi legacy v1.1.0 (zero bulk rewrite lúc `upgrade()`)
- Hàm `this.version(2).upgrade(...)` **không** quét sửa hàng loạt hàng nghìn bản ghi cũ lúc mở DB (giữ thời gian upgrade < 20 ms, tránh timeout/quota spike trên Safari iOS).
- Thay vào đó, các field additive tùy chọn (`fieldClocks`, `legacyAttemptCount`, `recentAttemptIds`, `legacyWrongBaseline`, `statusHlc`, `noteHlc`, `completionStateHlc`, `reviewLog`, `legacyReviewBaseline`, `completedTaskClocks`, `removedTaskIds`, `scheduleHlc`, `pageBookmarkClocks`, `removedPageBookmarkKeys`) được hiểu ngầm là baseline v1.1.0 khi đọc/merge hoặc khi lần đầu đưa vào `_syncOutbox`:
  - `questionProgress` cũ (chưa có `legacyAttemptCount`): `legacyAttemptCount = attemptCount`, `legacyCorrectCount = correctCount`, `legacyWrongCount = wrongCount`, `recentAttemptIds = []`.
  - `mistake` cũ (chưa có `legacyWrongBaseline`): `legacyWrongBaseline = Math.max(0, wrongCount - history.length)`.
  - `flashcardProgress` cũ (chưa có `legacyReviewBaseline`): `legacyReviewBaseline = { reviewCount, againCount }`, `reviewLog = []`.
  - `appSettings` cũ (chưa có `fieldClocks`): mọi clock khởi tạo từ `formatHlc({ ms: settings.updatedAt, counter: 0, node: deviceShort8 })` chỉ khi chuẩn bị đồng bộ.

---

## 2. Chuyển đổi Guest → Google lần đầu (First Sign-In Migration)

### 2.1. Kiểm tra điều kiện sau callback OIDC
1. Trình duyệt quay lại `/<returnTo>?auth=signed_in`, SPA gọi `GET /api/auth/session` nhận `{ authenticated: true, user: { userId, ... }, sync: { currentRev } }`.
2. Tính `targetNamespace = 'acct:' + sha256_24(userId)` và `targetDbName = 'exam_studio_acct_' + sha256_24(userId)`.
3. Kiểm tra song song:
   - `guestCounts`: đếm bản ghi trong `exam_studio_v1` cho 12 bảng dữ liệu (chia rõ từng mục: số câu đã làm `questionProgress`, nháp `questionDrafts`, đề thi thử `examAttempts`, lỗi sai `mistakes`, đánh dấu `bookmarks`, bài học `lessonProgress`, flashcard `flashcardProgress`, kế hoạch `roadmapPlans`, tiến độ đọc chuẩn `readingProgress` với `!isCustomPdf`, báo lỗi `issueReports`, `practiceSessions`, `practiceAttempts`) và tách riêng thông báo số lượng **`customPdfs` cục bộ** (không tải lên cloud).
   - `cloudHasData = session.sync.currentRev > 0`.
   - `existingJournal`: kiểm tra `_migrationJournal` trong `targetDb` xem có tiến trình di chuyển `guest -> userId` đang dang dở do reload/crash hay không (nếu có và `state !== 'completed' && state !== 'cancelled'`, tự động **resume** thay vì mở trùng).
   - `targetHasPriorMigration`: kiểm tra khóa `_migrationJournal.id = 'guest-import:' + guestFingerprint` để tránh nhập lặp cùng một kho guest.

### 2.2. Ma trận quyết định hiển thị cho người dùng

| Dữ liệu Guest (`exam_studio_v1`) | Dữ liệu Cloud (`currentRev > 0`) | Hành vi mặc định |
| --- | --- | --- |
| Trống (`totalSyncableRecords === 0`) | Trống (`0`) | Không hiện modal gây phiền; chuyển ngay sang `targetDb`, đánh dấu `bootstrapCompleted = true`, bật sync. |
| Trống (`totalSyncableRecords === 0`) | Có dữ liệu (`> 0`) | Chuyển ngay sang `targetDb`, chạy `GET /api/sync/bootstrap` phân trang kéo toàn bộ dữ liệu cloud xuống, gọi `bumpDataVersion()` + `reloadSettings()`. |
| Có dữ liệu (`> 0`) | Trống (`0`) | Mở **Modal chuyển dữ liệu lần đầu** hiển thị bảng tổng hợp số lượng bản ghi theo môn (`IT3190`, `IT3180`, `IT3120`) + cảnh báo `customPdfs` giữ nguyên trên máy. Cho chọn: **(Khuyến nghị) Gộp & đồng bộ dữ liệu khách vào tài khoản**, **Giữ riêng (bắt đầu tài khoản trống)**, hoặc **Tải file sao lưu JSON trước**. Có checkbox *không tích sẵn* (hoặc mặc định **tắt** để tối đa an toàn): "Xóa bản sao ở chế độ Khách sau khi đồng bộ xong". |
| Có dữ liệu (`> 0`) | Có dữ liệu (`> 0`) | Mở **Modal hợp nhất dữ liệu** cảnh báo rõ cả trình duyệt Khách **và** tài khoản Google đều có dữ liệu. Cho 3 lựa chọn tường minh: **(1) Hợp nhất thông minh (Merge — khuyến nghị, không ghi đè mất điểm/lỗi sai)**, **(2) Giữ riêng — chỉ tải dữ liệu tài khoản Google (dữ liệu Khách vẫn an toàn khi đăng xuất)**, **(3) Tải sao lưu JSON Khách trước khi chọn**. |

*(Ghi chú: Nếu người dùng đang có bài thi thử `in_progress` với `examNavigationLock.active === true`, UI khóa nút Đăng nhập/Đăng xuất/Đổi tài khoản và nhắc nộp hoặc tạm rời bài thi trước để tránh ngắt giữa `MockExamRunnerPage`.)*

### 2.3. State Machine Idempotent của `_migrationJournal`

Bản ghi journal nằm trong `targetDb._migrationJournal` với `id = 'guest-to-acct:' + userId`:

```mermaid
stateDiagram-v2
  [*] --> pending: Người dùng xác nhận Merge
  pending --> backup_saved: Lưu pre-migration snapshot\n(hoặc người dùng đã tải JSON)
  backup_saved --> merging: Bootstrap đầy đủ trang cloud\nvào targetDb (nếu chưa xong)
  merging --> enqueued: Transaction rw duy nhất:\nmerge guest + targetDb\ntheo SYNC-CONFLICT-POLICY\nvà ghi toàn bộ delta vào _syncOutbox\n(idempotencyKey tất định!)
  enqueued --> completed: Push _syncOutbox thành công\n(tùy chọn xóa bản ghi syncable\ntrong guest DB nếu user chọn)
  pending --> failed: Lỗi không phục hồi / quota
  merging --> failed: Lỗi quota / network bootstrap
  failed --> pending: Người dùng bấm "Thử lại"\n(guest DB chưa bị sửa)
```

Cấu trúc record `MigrationJournalRecord`:
```ts
export interface MigrationJournalRecord {
  id: string; // `guest-to-acct:${userId}`
  sourceDbName: 'exam_studio_v1';
  targetDbName: string; // `exam_studio_acct_${sha256_24(userId)}`
  migrationRunId: string; // UUID cố định cho toàn bộ lần migrate này
  mode: 'merge' | 'keep_separate';
  clearGuestAfterCommit: boolean;
  state: 'pending' | 'backup_saved' | 'merging' | 'enqueued' | 'completed' | 'failed';
  countsSnapshot: Record<string, number>;
  preMigrationBackupJson?: string; // Giữ trong targetDb (tối đa 8 MiB) và tự dọn sau 7 ngày kể từ completed
  errorMessage?: string;
  startedAt: number;
  updatedAt: number;
  completedAt?: number;
}
```

### 2.4. Chi tiết chịu lỗi (Crash / Reload Safety)
1. **`pending -> backup_saved`:** Xuất nhanh `exportBackup({ database: guestDb })`. Nếu kích thước JSON UTF-8 `<= 8 MiB` và `storageHealth.usagePercent < 80%`, lưu `preMigrationBackupJson` vào journal record (chỉ trong `targetDb`, không bao giờ đồng bộ lên cloud) để người dùng có nút "Tải lại bản sao lưu trước khi gộp" trong 7 ngày. Ngoài ra luôn cung cấp nút tải file `.json` về đĩa trước khi bấm xác nhận.
2. **`backup_saved -> merging`:** Nếu `cloudHasData` và `targetDb._syncMeta['bootstrapCompleted'] !== true`, kéo toàn bộ trang `GET /api/sync/bootstrap` vào `targetDb` trước (có checkpoint `bootstrapSnapshotRev` + `bootstrapCursor` nên mất mạng/reload giữa chừng sẽ kéo tiếp). Trong suốt bước này, **`exam_studio_v1` chỉ được đọc (strictly read-only)**.
3. **`merging -> enqueued`:** Đọc toàn bộ bản ghi đồng bộ từ `guestDb` (bỏ qua `customPdfs` và `readingProgress` có `isCustomPdf === true`; với `appSettings` chỉ chiếu các trường shared `examDates`, `dailyMinutes` — đồng thời sao chép `theme`, `fontSize`, `compactMode` làm giá trị cục bộ khởi tạo cho `targetDb` nếu `targetDb.appSettings` chưa tồn tại). Chạy **1 transaction `rw` nguyên tử trên `targetDb`** (bật `suppressSyncOutbox = true` để tự ghi outbox chuẩn):
   - Với từng `(entityType, entityKey)`, hợp nhất `(targetRow, guestRow)` bằng đúng hàm merge tất định trong `docs/v1.2/SYNC-CONFLICT-POLICY.md`.
   - Với mọi key mà kết quả merge khác `targetRow` (hoặc chưa tồn tại trên cloud), sinh entry `_syncOutbox` với **`idempotencyKey` tất định**: `mig:${migrationRunId.slice(0, 12)}:${entityType}:${entityKey}` (nếu dài > 128 ký tự thì dùng `mig:${migrationRunId.slice(0, 12)}:${sha256_24(entityType + ':' + entityKey)}`). Nhờ vậy, kể cả crash sát mép commit hoặc retry mạng, server `sync_idempotency` không bao giờ nhân đôi revision hay event.
   - Ghi `journal.state = 'enqueued'` **bên trong cùng transaction `rw`**.
4. **`enqueued -> completed`:** Chuyển `activeDb` Proxy sang `targetDb`, cập nhật `localStorage['exam-studio:active-namespace']`, gọi `bumpDataVersion()` + `reloadSettings()`. Khởi chạy flush `_syncOutbox` (chia batch `<= 50` mutations / request). **Chỉ sau khi** mọi mutation mang tiền tố `mig:` trong `_syncOutbox` đã được server xác nhận (`applied` / `duplicate` / conflict đã merge & push xong):
   - Chuyển `journal.state = 'completed'`, ghi `completedAt`.
   - **Nếu và chỉ nếu** người dùng đã bật `clearGuestAfterCommit === true`, mở `rw` transaction trên `exam_studio_v1` để xóa 12 bảng dữ liệu đồng bộ (tuyệt đối **giữ nguyên `customPdfs` và `readingProgress` có `isCustomPdf === true`** trong `exam_studio_v1`, trừ khi người dùng chủ động copy/xóa thủ công).
   - Nếu mất mạng ở trạng thái `enqueued`, người dùng vẫn học bình thường trên `targetDb` với dữ liệu đã hợp nhất đầy đủ; outbox tự đẩy nốt khi có mạng trở lại và sau đó mới chuyển `completed` (nhờ vậy `exam_studio_v1` không bao giờ bị xóa sớm khi cloud chưa nhận xong!).
5. **Xử lý `customPdfs` khi chuyển từ Guest sang Account:** `customPdfs` chứa file PDF nặng (vài MB → hàng chục MB), do đó **không** nhân bản binary `Blob` mặc định sang `exam_studio_acct_<hash24>` (tránh nhân đôi dung lượng đĩa vượt ngưỡng 85% quota). Hiển thị thông báo rõ trong Library/Settings: *"Các file PDF cá nhân được lưu riêng trên trình duyệt này (chế độ Khách). Bạn có thể nạp lại hoặc chuyển cục bộ từng file nếu cần; PDF cá nhân không bao giờ tải lên đám mây."*

---

## 3. Các tình huống vận hành vòng đời tài khoản

### 3.1. Đăng xuất (Logout) khi có hoặc không có thay đổi chờ đồng bộ
1. Kiểm tra `pendingCount = await activeDb._syncOutbox.count()`.
2. Nếu `pendingCount === 0`:
   - Hỏi xác nhận gọn kèm lựa chọn giữ hay xóa bản sao cục bộ trên máy này:
     - **Mặc định (máy cá nhân):** Đăng xuất và **giữ lại** `exam_studio_acct_<hash24>` cục bộ (lần sau đăng nhập lại cùng tài khoản chỉ cần pull delta nhẹ, tiết kiệm D1 reads).
     - **Khuyến nghị trên máy dùng chung/thư viện:** Đăng xuất và **xóa sạch dữ liệu cục bộ của tài khoản này** (`Dexie.delete('exam_studio_acct_<hash24>')` + dọn các key `exam-studio:mock-opts:<attemptId>` thuộc các attempt chỉ có trong DB đó).
   - Gọi `POST /api/auth/logout` (kèm header `X-Exam-Studio-Sync: 1`). Kể cả khi offline (không gọi được server), nếu người dùng xác nhận "Đăng xuất cục bộ ngay", chuyển namespace về `guest` (`exam_studio_v1`) và nhắc rằng cookie phiên sẽ được xóa khỏi server ở lần kết nối tiếp theo hoặc tự hết hạn idle sau 7 ngày.
3. Nếu `pendingCount > 0`:
   - Mở modal cảnh báo hiển thị rõ *"Còn N thay đổi chưa đồng bộ lên đám mây"* với **3 nút hành động rõ ràng**:
     1. **`Đồng bộ rồi đăng xuất` (Khuyến nghị):** Chạy flush `_syncOutbox`; nếu thành công (`pendingCount === 0`), gọi `POST /api/auth/logout` và chuyển về `guest`. Nếu đang offline/lỗi, dừng lại ở tài khoản hiện tại và báo lỗi cụ thể.
     2. **`Đăng xuất & giữ dữ liệu chưa đồng bộ trên máy này`:** Không xóa `exam_studio_acct_<hash24>`; gọi `POST /api/auth/logout`, chuyển `activeDb` sang `exam_studio_v1`. Khi người dùng đăng nhập lại cùng tài khoản trên đúng trình duyệt này, `_syncOutbox` tự đồng bộ tiếp.
     3. **`Đăng xuất & xóa bản cục bộ` (Cảnh báo đỏ, yêu cầu tick xác nhận mất N thay đổi chưa sync):** Gọi xuất JSON backup khuyến nghị -> `POST /api/auth/logout` -> `activeDb.close()` -> `Dexie.delete('exam_studio_acct_<hash24>')` -> chuyển về `exam_studio_v1`.

### 3.2. Hết hạn phiên hoặc thu hồi phiên (`HTTP 401 UNAUTHORIZED`)
- Khi thiết bị mở offline nhiều ngày (> 7 ngày idle hoặc > 14 ngày absolute) hoặc phiên bị thu hồi:
  - Sync engine chuyển trạng thái `authExpired` (banner nhẹ: *"Phiên đăng nhập đã hết hạn — tiến độ mới vẫn đang được lưu an toàn trên máy này. Đăng nhập lại với Google để tiếp tục đồng bộ."*).
  - **Tuyệt đối không** tự xóa `exam_studio_acct_<hash24>` và **tuyệt đối không** đẩy cưỡng bức người dùng về `guest` khi chưa bấm nút (nhờ đó người dùng vẫn làm tiếp và `_syncOutbox` không bị thất lạc).

### 3.3. Chuyển đổi tài khoản A ↔ tài khoản B trên cùng trình duyệt
1. Trường hợp user đăng xuất A (giữ DB cục bộ) rồi đăng nhập B:
   - A ở `exam_studio_acct_<hash24(userA)>`.
   - Guest ở `exam_studio_v1`.
   - B ở `exam_studio_acct_<hash24(userB)>`.
   - **Không có bước nào đọc từ DB của A khi migrate sang B** (nguồn migrate duy nhất được phép là `exam_studio_v1`, tuyệt đối không phải DB của tài khoản khác).
2. Trường hợp tab 1 đang mở tài khoản A, tab 2 đăng xuất A và đăng nhập B:
   - Tab 2 phát thông điệp trên `BroadcastChannel('exam-studio:auth-namespace')` chứa `{ namespace: 'acct:<hashB>', event: 'switched' }`.
   - Tab 1 hủy mọi timer debounce/request sync đang bay qua `AbortController`, chờ transaction Dexie hiện hành kết thúc (nếu đang mở `MockExamRunnerPage` với bài `in_progress`, đóng khung cảnh báo buộc reload an toàn sau khi lưu vào DB của **A** — không bao giờ ghi nháp của A sang `activeDb` B bằng cách giữ tham chiếu `const ownerDb = getActiveDatabaseInstance()` khi khởi tạo phiên thi!), sau đó trỏ `activeDb` sang B và gọi `bumpDataVersion()` + `reloadSettings()`.

### 3.4. Xuất dữ liệu cloud & Xóa tài khoản cloud
- **Xuất cloud (`GET /api/account/export`):** Tải toàn bộ JSON `exam-studio-cloud-export` gồm profile tối giản, danh sách thiết bị, toàn bộ `sync_records` active và thống kê `tombstoneCount`. Độc lập với nút "Xuất sao lưu cục bộ v1" (vốn xuất đúng namespace hiện mở).
- **Xóa tài khoản & dữ liệu cloud (`DELETE /api/account`):**
  - UI bắt buộc nhập chính xác chuỗi `DELETE_MY_CLOUD_DATA` (khớp `ACCOUNT_DELETE_CONFIRMATION` trong `shared/sync-contract.ts`) và gợi ý tải bản sao lưu trước.
  - Server xóa nguyên tử `users` (`ON DELETE CASCADE` xóa `sessions`, `user_devices`, `user_sync_state`, `sync_records`, `sync_idempotency`) và clear cookie phiên.
  - Trên máy hiện tại, tùy checkbox của người dùng: xóa luôn `exam_studio_acct_<hash24>` hoặc chuyển/giữ một bản xuất JSON cục bộ, rồi quay về `exam_studio_v1` (guest).

---

## 4. Chiến lược Rollback an toàn (v1.2.0 → v1.1.0)

### 4.1. Rollback Cloudflare Worker (tức thì, < 30 giây)
- Trong giai đoạn Preview, production Worker `exam-studio` (`c923e68e-602f-45d4-8341-7c26d7cfd5a5`) **không hề bị đụng chạm**.
- Sau khi phát hành chính thức lên production, nếu phát sinh sự cố nghiêm trọng:
  - Bước 1: Chạy rollback phiên bản Worker (`wrangler rollback` về version `v1.1.0`) — không chạy `DROP TABLE` trên D1 để bảo toàn toàn bộ dữ liệu cloud đã đồng bộ.
  - Bước 2: Mọi migration D1 trong `migrations/` tuân thủ quy tắc **additive-only (expand-and-contract)**: chỉ `CREATE TABLE`, `CREATE INDEX`, `ALTER TABLE ... ADD COLUMN` (nullable hoặc có default). Không bao giờ đổi kiểu hay xóa cột đang dùng trong cùng bản release.

### 4.2. Tác động cục bộ trên trình duyệt nếu rollback SPA về v1.1.0
- **Lưu ý đặc trưng của IndexedDB / Dexie `VersionError`:** Khi một trình duyệt đã mở `exam_studio_v1` ở `DB_SCHEMA_VERSION = 2`, nếu SPA bị rollback xuống mã nguồn **v1.1.0** (`DB_SCHEMA_VERSION = 1`), `indexedDB.open('exam_studio_v1', 1)` sẽ ném **`VersionError`** (trình duyệt không cho hạ số version IndexedDB).
- **Biện pháp giảm thiểu:**
  1. Giữ nguyên Preview (`exam-studio-sync-preview`) là môi trường tách biệt **origin** hoàn toàn (IndexedDB cô lập theo origin -> production `exam-studio.exam-studio.workers.dev` vẫn ở version 1 100% suốt quá trình thử nghiệm!).
  2. Thay vì rollback thô về build v1.1.0 nếu người dùng production đã mở v2, **cơ chế kill-switch ưu tiên số 1** là triển khai bản vá/env tắt auth (gỡ `GOOGLE_CLIENT_ID` hoặc đặt `CLOUD_SYNC_ENABLED=false` trả `authConfigured: false`) trong khi **giữ `DB_SCHEMA_VERSION = 2`**. Ứng dụng lập tức quay về 100% offline local-first mà **không** dính `VersionError` và không mất dữ liệu nào trong `exam_studio_acct_<hash24>`.
  3. Khuyến nghị tách rõ người dùng trước khi promote production: nếu cần thoát hoàn toàn v2, người dùng luôn xuất được file `exam-studio-backup` (`schemaVersion: 1`), xóa site data, và import lại sạch vào v1.1.0.
