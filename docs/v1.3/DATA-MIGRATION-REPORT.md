# Data Migration & Backward-Compatibility Safety Plan — Exam Studio v1.2.0 → v1.3.0

- **Ngày lập:** 2026-12-10 *(Phase O0/O6.1 Safety Plan; sẽ bổ sung kết quả test migration tại Phase O6.2)*
- **Nhánh:** `feature/oop-expansion` (từ v1.2.0 `3dc8143`)
- **Tác giả:** `qa-integration-engineer`
- **Tài liệu liên quan:** `docs/v1.3/CLOUD-SYNC-COMPATIBILITY-REPORT.md`, `docs/v1.2/DATA-MIGRATION-PLAN.md`

---

## 1. Kết luận điều hành (Zero Destructive Migrations)

| Lớp lưu trữ | Phiên bản v1.2.0 | Phiên bản v1.3.0 | Cần nâng cấp lược đồ phá hủy? | Khả năng Rollback |
| --- | --- | --- | --- | --- |
| **Client IndexedDB (Dexie 4)** | `DB_SCHEMA_VERSION = 2` (`exam_studio_v1` & `exam_studio_acct_<hash24>`) | **Giữ nguyên `DB_SCHEMA_VERSION = 2`** | **KHÔNG** — mọi bảng đã index `subjectId` dạng chuỗi và IndexedDB không khóa thuộc tính đối tượng bổ sung. | **An toàn 100%** (không gây `VersionError` khi hạ cấp SPA v1.3 → v1.2!). |
| **Cloudflare D1 SQLite** | `migrations/0001_init.sql` (8 bảng, 7 chỉ mục) | **Giữ nguyên `migrations/0001_init.sql`** | **KHÔNG** — `sync_records.subject_id` là `TEXT` không có `CHECK`, `payload_json` là `TEXT`. | **An toàn DDL** (nhưng xem §5 về lưu ý rollback Worker khi D1 đã chứa bản ghi `it3100`). |
| **Local JSON Backup (`exam-studio-backup`)** | `BACKUP_SCHEMA_VERSION = 1` | **Đề xuất nâng lên `2`** với `upgradeV1ToV2()` tự động | **KHÔNG** — 100% file backup v1.0 / v1.1 / v1.2 nhập sạch vào v1.3. | Trình duyệt v1.2 từ chối có thông báo rõ `FUTURE_SCHEMA_VERSION` thay vì hỏng dữ liệu. |

---

## 2. An toàn nâng cấp dữ liệu cục bộ (Dexie / IndexedDB)

### 2.1. Vì sao giữ nguyên `DB_SCHEMA_VERSION = 2`?

Kiểm tra toàn bộ 20 object store trong `src/storage/db.ts:67-162`:
- 13 store dữ liệu cốt lõi (`appSettings`, `questionProgress`, `questionDrafts`, `practiceSessions`, `examAttempts`, `mistakes`, `bookmarks`, `lessonProgress`, `flashcardProgress`, `roadmapPlans`, `readingProgress`, `issueReports`, `customPdfs`) và 7 store sync v2 (`practiceAttempts`, `_syncOutbox`, `_syncMeta`, `_syncEntityMeta`, `_syncTombstones`, `_syncConflicts`, `_migrationJournal`) **đều đã đánh index `subjectId`** (và các compound index `[subjectId+questionId]`, `[subjectId+status]`, `[subjectId+chapterId]`, `[subjectId+lessonId]`, `[subjectId+nextDueAt]`, `[subjectId+materialId]`).
- Không có bất kỳ store mới hay index mới nào cần thiết để lưu trữ `it3100` hay các trường additive (`textAnswer`, `textAnswers`, `selfCheckOutcome`, `examDates.it3100`, `dailyMinutes.it3100`).
- **Lợi ích quan trọng:**
  1. Thời gian mở DB khi nâng cấp từ v1.2 → v1.3 bằng **`0 ms`** (không chạy bulk rewrite, an toàn cho Safari iOS).
  2. Nếu cần rollback SPA về v1.2.0, trình duyệt **không gặp `IndexedDB VersionError`** (trái ngược với rủi ro v2 → v1 ở v1.2).

### 2.2. Lỗi ẩn cần phòng ngừa khi đọc bản ghi `appSettings` cũ từ v1.2 (Lazy Hydration)

Người dùng đang dùng v1.2.0 đã có bản ghi `appSettings` (`id: 'singleton'`) trong IndexedDB chỉ chứa 3 key:
```json
{
  "examDates": { "it3190": "2026-12-20", "it3180": null, "it3120": null },
  "dailyMinutes": { "it3190": 90, "it3180": 60, "it3120": 60 }
}
```
Khi SPA v1.3.0 đọc bản ghi này, nếu **không hydrate lười (lazy normalize)**:
- `settings.examDates.it3100` sẽ là **`undefined`** (không phải `null`).
- `settings.dailyMinutes.it3100` sẽ là **`undefined`** (không phải `60`).
- Hệ quả trực tiếp đã xác minh trong mã nguồn:
  1. `src/storage/migration.ts:86-87` (`isAppSettingsSharedCustomized`): so sánh `undefined !== null` và `undefined !== 60` -> **trả `true` sai lệch**, đánh dấu sai rằng Guest `appSettings` đã được tùy biến!
  2. `src/storage/outboxMiddleware.ts:467-470`: so sánh `nextSettings` với `prevSettings` chứa `undefined` -> sinh mutation thừa cho `it3100`.
  3. `src/pages/SettingsPage.tsx:897-899`: hiển thị `undefined` trong ô nhập phút/ngày.
  4. `src/storage/backup.ts:178`: `exportBackup()` sẽ thất bại khi parse schema nếu `it3100` là `undefined`.

**Giải pháp bắt buộc (đưa vào Phase O2/O6):**
- Tạo hàm thuần `normalizeAppSettingsRecord(raw: AppSettingsRecord): AppSettingsRecord` tại `src/storage/db.ts` (dùng chung cho `getAppSettings()`, `updateAppSettings()`, `exportBackup()`, `toWirePayloadWithMeta()`, `fromWirePayloadToLocal()`, `mergeAppSettings()`, và `migration.ts`):
  - Bổ sung `examDates[s] ?? null` và `dailyMinutes[s] ?? 60` cho mọi `s` trong `SUBJECT_IDS`, đồng thời giữ nguyên mọi giá trị đã tồn tại của `it3190`, `it3180`, `it3120` và các trường local (`theme`, `fontSize`, `compactMode`, `lastVisitedRoute`, `lastSubjectId`, `schemaNoticeDismissed`).

### 2.3. Kiểm tra cô lập môn học (`resetSubjectData`) & chuyển đổi Guest → Account (`migration.ts`)

- `src/storage/db.ts:564-629` (`resetSubjectData(subjectId)`): đã truy vấn theo `.where('subjectId').equals(subjectId)` trên cả 13 bảng và chỉ đặt lại `examDates[subjectId] = null`, `dailyMinutes[subjectId] = 60` -> **tự động cô lập `it3100`**, không chạm 3 môn gốc.
- `src/storage/migration.ts:69-71`: **bắt buộc sửa `isSubjectId()`** dùng `SUBJECT_IDS` thay vì hardcode 3 môn để Guest → Account migration không bỏ sót bản ghi `it3100` (kể cả `questionProgress`, `questionDrafts` có `textAnswer`, `examAttempts` có `textAnswers`, `practiceAttempts`, `mistakes`, `bookmarks`, `lessonProgress`, `flashcardProgress`, `roadmapPlans`, `readingProgress`, `issueReports`).
- `customPdfs` của `it3100`: tiếp tục giữ nguyên chính sách **`LOCAL_ONLY`**, tuyệt đối không đồng bộ lên D1 và không nhân bản Blob khi gộp Guest → Account.

---

## 3. Chiến lược nâng cấp Local JSON Backup (`exam-studio-backup`)

Kiểm tra `src/storage/backup.ts:196-249` và `src/core/schemas/backup.schema.ts:20-348`:

- **Hiện trạng v1.2.0:** `BACKUP_SCHEMA_VERSION = 1`, `migrateBackup()` đã có sẵn chốt chặn fail-closed `if (schemaVersion > BACKUP_SCHEMA_VERSION) throw IncompatibleBackupError('FUTURE_SCHEMA_VERSION', ...)` và điểm mở rộng `upgradeV1ToV2` tại dòng `229`.
- **Khuyến nghị thiết kế cho v1.3.0 (`BACKUP_SCHEMA_VERSION = 2`):**
  1. Viết `upgradeBackupV1ToV2(rawV1)` trong `src/storage/backup.ts`:
     - Bổ sung `examDates.it3100 = raw.examDates.it3100 ?? null` và `dailyMinutes.it3100 = raw.dailyMinutes.it3100 ?? 60` cho từng bản ghi trong `tables.appSettings`.
     - Giữ nguyên 100% các bản ghi khác (vì các trường `textAnswer`, `textAnswers`, `selfCheck*` đều là optional).
     - Đặt `schemaVersion: 2` và ghi nhận `migratedFromVersion = 1` cùng ghi chú migration thân thiện.
  2. **Ma trận tương thích Backup:**
     - Backup v1.0 / v1.1 / v1.2 (`schemaVersion: 1`) → nhập vào **v1.3.0**: **THÀNH CÔNG 100%**, tự động nâng cấp lười, giữ nguyên dữ liệu 3 môn cũ, không ghi đè dữ liệu `it3100` khi chọn chế độ `merge` (hoặc phạm vi `single_subject`).
     - Backup v1.3.0 (`schemaVersion: 2`) → nhập vào **v1.3.0**: **THÀNH CÔNG 100%** (bao gồm `it3100` + `textAnswer` / `textAnswers`).
     - Backup v1.3.0 (`schemaVersion: 2`) → lỡ nhập vào trình duyệt **v1.2.0 cũ**: từ chối an toàn với thông báo tiếng Việt rõ ràng `FUTURE_SCHEMA_VERSION` (*"Tệp sao lưu dùng schemaVersion=2, mới hơn phiên bản ứng dụng hỗ trợ (1). Hãy cập nhật Exam Studio trước khi nhập."*), **0% nguy cơ hỏng DB**.
  3. Sửa `collectSubjectsPresent()` tại `src/storage/backup.ts:312` từ `(['it3190', 'it3180', 'it3120'] as const)` sang `SUBJECT_IDS`.

---

## 4. An toàn nâng cấp Cloudflare D1 & Trình tự phát hành (Zero-Downtime Rollout)

### 4.1. Trình tự triển khai an toàn trên Preview → Production

1. **Bước 1 — Preview độc lập (`wrangler.preview.jsonc` / `exam-studio-sync-preview-db`):**
   - Triển khai Worker + SPA v1.3.0 lên Preview trước (cô lập hoàn toàn origin và D1 với Production).
   - Chạy đầy đủ bộ kiểm thử v1.2 ↔ v1.3 mixed-client, migration dữ liệu Guest → Account (gồm cả 3 môn cũ + `it3100`), Backup v1 → v2 import/export, và Playwright E2E.
2. **Bước 2 — Production (`wrangler.jsonc` / `exam-studio-sync-db`):**
   - Vì Workers Static Assets + Worker code được triển khai **nguyên tử trong cùng 1 Version Deployment**, người dùng tải trang mới sẽ nhận đồng thời Worker v1.3 + SPA v1.3.
   - Các tab trình duyệt đã mở từ trước (vẫn giữ SPA v1.2 trong RAM) sẽ tiếp tục đồng bộ an toàn nhờ **lớp lọc tương thích theo capability header** và **bảo toàn `app_settings.it3100`** trên Worker v1.3 (xem `CLOUD-SYNC-COMPATIBILITY-REPORT.md §4.1`).
   - Không cần chạy `wrangler d1 migrations apply` mới vì `migrations/0001_init.sql` đã áp dụng từ v1.2.0 và không đổi DDL.

---

## 5. Kế hoạch Rollback an toàn (v1.3.0 → v1.2.0)

| Tình huống | Chiến lược khuyến nghị | Tác động đến dữ liệu |
| --- | --- | --- |
| **Lỗi UI/nội dung IT3100 sau khi đã có người dùng sync dữ liệu `it3100` lên Production D1** | **Ưu tiên #1 (An toàn tuyệt đối):** Triển khai bản vá tắt môn `it3100` trên UI (feature flag / ẩn khỏi subject list) nhưng **giữ nguyên Worker v1.3 compatibility layer**. | **0 mất dữ liệu**, **0 lỗi `INVALID_RESPONSE`** cho người dùng; dữ liệu `it3100` trong D1 và IndexedDB vẫn an toàn chờ bật lại. |
| **Lỗi nghiêm trọng cần `wrangler rollback` tức thì về v1.2.0 (`5b3da42c-1053-4ae9-9798-91326261f137`) trước khi có bản ghi `it3100` trong D1** | Chạy `wrangler rollback` ngay lập tức (không đụng D1). | **0 lỗi, 0 `VersionError`** (do Dexie vẫn là `v2` và D1 vẫn là `0001_init.sql`). |
| **Cảnh báo nếu buộc phải `wrangler rollback` về v1.2.0 SAU KHI D1 đã có bản ghi `it3100`** | Worker v1.2.0 không có bộ lọc `it3100`, nên tài khoản nào đã đồng bộ `it3100` sẽ gặp `INVALID_RESPONSE` trên SPA v1.2.0 cho tới khi đưa Worker v1.3 (hoặc bản vá lọc) trở lại. **Tuyệt đối không `DELETE` dữ liệu `it3100` của người dùng trong D1** khi rollback. | Dữ liệu D1 nguyên vẹn; phục hồi ngay khi deploy lại Worker có lớp lọc v1.3. |

---

## 6. Bộ tiêu chí kiểm chứng Migration bắt buộc (Phase O6.3 — Đã xác minh PASS, 2026-12-10)

- [x] **M1 (v1.2 → v1.3 IndexedDB Upgrade):** Đã kiểm chứng tại `tests/integration/v13-sync-compat.test.ts` (`S1`) — `DB_SCHEMA_VERSION === 2`, 0 bản ghi bị mất, `getAppSettings()` tự hydrate `examDates.it3100 === null` & `dailyMinutes.it3100 === 60`, `inspectGuestData()` ghi nhận `appSettingsCustomized === 0` (không tạo mutation giả).
- [x] **M2 (Backup v1 → v2 Import):** Đã kiểm chứng tại `S15` & `tests/unit/v13-oop-architecture.test.ts` — file `exam-studio-backup` (`schemaVersion: 1`, 3 môn) nâng cấp tự động sang `schemaVersion: 2` (`migratedFromVersion: 1`), bảo toàn 100% dữ liệu `it3100` sẵn có khi `merge`.
- [x] **M3 (Backup v2 → v1 Fail-Closed):** Đã kiểm chứng tại `S15` — `schemaVersion` tương lai bị từ chối sạch với `FUTURE_SCHEMA_VERSION`.
- [x] **M4 (Guest → Account Migration 4 môn):** Đã kiểm chứng tại `S2` — gộp Guest DB chứa `it3100` (`textAnswer`, `selectedOptionIds`) + `customPdfs` -> đẩy 100% bản ghi syncable lên D1 và `0` `customPdfs` rời máy.
- [x] **M5 (Subject Isolation Reset):** Đã kiểm chứng tại `S10` — `resetSubjectData('it3100')` đồng bộ tombstone riêng `it3100`, giữ nguyên 100% bản ghi `it3190`/`it3180`/`it3120` trên cả 2 thiết bị.
- [x] **M6 (v1.2 → v1.3 Live Cloud Upgrade Catch-Up):** Đã kiểm chứng tại `S17 & S18` — sau khi sửa lỗi `isCapabilityCatchUp` trong `syncEngine.ts`, trình duyệt nâng cấp từ v1.2 kéo đủ toàn bộ dữ liệu `it3100` lẫn `app_settings.it3100` bị lọc trước đó.

**Lệnh xác minh:** `npm run test` -> **EXIT 0** (`18/18` files, `233/233` tests PASS); `node scripts/compare-baseline-manifest.mjs` -> **EXIT 0** (`failures=0`).
