# Cloud Sync Compatibility Report — Exam Studio v1.3.0 (IT3100 OOP Expansion)

- **Ngày lập:** 2026-12-10 *(Phase O0/O6.1 Audit & Compatibility Design; sẽ bổ sung bằng chứng test thực thi tại Phase O6.2)*
- **Nhánh:** `feature/oop-expansion` (dựa trên v1.2.0 `3dc8143`)
- **Phạm vi mở rộng:** Bổ sung môn thứ 4 `it3100` (`IT3100` — Lập trình hướng đối tượng) + các dạng câu hỏi/đáp án mới (`multiple_choice`, `short_answer`, `written_code` với `SELF_CHECK`, phân tích mã Java)
- **Tác giả:** `qa-integration-engineer`

---

## 1. Kết quả kiểm tra nền (Phase O0 Baseline Verification)

Thực thi trực tiếp trên nhánh sạch `feature/oop-expansion` sau khi cài đặt sạch `node_modules` khớp `package-lock.json` (`npm ci --prefer-offline --no-audit --no-fund`):

| Hạng mục kiểm tra | Lệnh thực thi | Exit Code | Kết quả chính xác |
| --- | --- | ---: | --- |
| **TypeScript (SPA + Worker)** | `npm run typecheck` (`tsc --noEmit && tsc -p tsconfig.worker.json --noEmit`) | **`0`** | `0` lỗi trên cả `tsconfig.json` và `tsconfig.worker.json` |
| **ESLint** | `npm run lint` (`eslint .`) | **`0`** | `0` errors, `4` warnings sẵn có (`react-refresh/only-export-components` tại `src/components/MathText.tsx` [3] và `src/components/SourceViewerSplitLayout.tsx` [1]) |
| **Unit + Integration Tests** | `npm run test` (`vitest run`, `vitest@5.1.2`) | **`0`** | **`15/15` test files PASS**, **`207/207` tests PASS** (`8.51s`) |
| **Wrangler CLI** | `./node_modules/.bin/wrangler --version` | **`0`** | `wrangler 4.172.0` (có sẵn trong `devDependencies`; **không** cài global trong `PATH`) |
| **Playwright CLI** | `./node_modules/.bin/playwright --version` | **`0`** | `@playwright/test 1.65.2` (trong `devDependencies`) |

### Trạng thái trình duyệt E2E cục bộ (macOS Apple Silicon)

| Trình duyệt / Engine | Trạng thái cục bộ | Ghi chú kỹ thuật |
| --- | --- | --- |
| **Chromium / Google Chrome** | **Sẵn sàng** (`Google Chrome 159.0.8154.59`) | Không có binary trong `~/Library/Caches/ms-playwright` hoặc `~/.cache/ms-playwright`, nhưng `playwright.config.ts` (`resolveCachedChromiumExecutable()`) tự động dùng `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` cho cả 2 project `desktop-chromium` (`1440×900`) và `mobile-chromium` (`390×844`). |
| **WebKit / Safari** | **Không cài Playwright WebKit; Safari native có sẵn** | `/Applications/Safari.app` tồn tại (kiểm thử thủ công). Theo `docs/v1.2/BROWSER-COMPATIBILITY-REPORT.md`, Playwright headless WebKit `27.2` trên `macOS 26.0.1` lỗi `newPage()` (`Target page, context or browser has been closed`). |
| **Firefox** | **Chưa cài** | Không có `/Applications/Firefox.app` và không có cache `ms-playwright/firefox-*`. |

---

## 2. Kiểm toán toàn diện hợp đồng Cloud Sync hiện tại (v1.2.0)

### 2.1. Các vị trí cứng hóa 3 môn (`it3190`, `it3180`, `it3120`) và giả định đáp án cũ

| Tệp & Dòng | Biểu tượng / Hợp đồng | Vấn đề với `it3100` & dạng câu hỏi mới | Mức độ |
| --- | --- | --- | --- |
| `shared/sync-contract.ts:128-131` | `SUBJECT_IDS`, `SubjectIdSchema`, `NullableSubjectIdSchema` | Cứng `z.enum(['it3190', 'it3180', 'it3120'])`. Bất kỳ bản ghi `subjectId: 'it3100'` nào bị Worker reject `400 INVALID_REQUEST` và bị client v1.2 reject `INVALID_RESPONSE`. | **CRITICAL** |
| `shared/sync-contract.ts:467-507` | `SubjectDateRecordSchema`, `SubjectMinutesRecordSchema`, `SubjectFieldClockMapSchema.strict()`, `SyncedAppSettingsPayloadSchema.strict()` | Chỉ có đúng 3 key (`it3190`, `it3180`, `it3120`). `SubjectFieldClockMapSchema` dùng **`.strict()`** nên mọi key `it3100` đều bị từ chối; ngược lại nếu đặt `it3100` là required thì client v1.2 gửi 3 key sẽ bị `400`. | **CRITICAL** |
| `shared/sync-contract.ts:1029-1053` | `projectAppSettingsForSync()` | Hardcode chỉ 3 môn trong `examDates` và `dailyMinutes` (cắt bỏ `it3100`), nhưng spread nguyên `fieldClocks` (`{ ...input.fieldClocks?.examDates }`), gây lệch cấu trúc khi tương tác v1.2 ↔ v1.3. | **CRITICAL** |
| `shared/sync-contract.ts:217-232` | `VerificationStatusSchema`, `QuestionCheckVerdictSchema` | Chưa có trạng thái/verdict cho `SELF_CHECK` (tự luận/viết mã Java tự chấm theo rubric). | **HIGH** |
| `shared/sync-contract.ts:513-738` | `SyncedQuestionProgressPayloadSchema`, `SyncedPracticeAttemptPayloadSchema`, `SyncedQuestionDraftPayloadSchema`, `SyncedExamAttemptPayloadSchema`, `SyncedMistakePayloadSchema` | Mọi trường đáp án chỉ có `selectedOptionIds: z.array(StableIdSchema).max(32)` và `answers: z.record(..., z.array(StableIdSchema))`. `StableIdSchema` ép `/^[a-z0-9][a-z0-9-]*$/` (`min(2)`), **không thể lưu** câu trả lời ngắn (`short_answer`) hoặc mã Java (`written_code`). | **HIGH** |
| `src/storage/outboxMiddleware.ts:83-85, 236-239, 450, 1192` | `isSubjectId()`, `makeDefaultAppSettingsReset()` | `isSubjectId()` hardcode `value === 'it3190' \|\| value === 'it3180' \|\| value === 'it3120'`. Nếu không cập nhật, **100% thao tác thêm/sửa/xóa của `it3100` bị bỏ qua âm thầm**, không bao giờ vào `_syncOutbox`! | **CRITICAL** |
| `src/storage/migration.ts:69-71` | `isSubjectId()` | Hardcode 3 môn -> quá trình chuyển dữ liệu Guest → Account bỏ qua toàn bộ bản ghi `it3100`. | **CRITICAL** |
| `src/storage/syncMerge.ts:58-68, 283-296, 314-372, 601-713, 753-911` | `DEFAULT_SHARED_*`, `computeDraftDivergence`, `mergeAppSettings`, `mergeQuestionDraft`, `mergeExamAttempt`, `mergeQuestionProgress`, `mergeMistake` | `computeDraftDivergence` và `mergeExamAttempt` chỉ so sánh `selectedOptionIds`/`answers` (mảng ID), bỏ qua `textAnswer`/`textAnswers` -> nguy cơ ghi đè âm thầm bài tự luận/mã Java khi sửa offline trên 2 thiết bị. | **HIGH** |
| `src/storage/db.ts:95-116, 388-395` | `createDefaultAppSettings()`, `getAppSettings()` | `getAppSettings()` trả thẳng row cũ từ IndexedDB không bổ sung giá trị mặc định cho key môn mới -> `examDates.it3100` và `dailyMinutes.it3100` là `undefined` với người dùng nâng cấp từ v1.2. | **HIGH** |
| `src/storage/backup.ts:312` & `src/core/schemas/backup.schema.ts:27-37` | `collectSubjectsPresent()`, `SubjectDateRecordSchema`, `SubjectMinutesRecordSchema`, answer schemas | Hardcode 3 môn và chưa có trường đáp án dạng văn bản/tự kiểm tra. | **HIGH** |
| `worker/sync.ts:1144-1171, 1213-1220` | `is_immutable = 1` cho `exam_attempt` đã nộp (`submitted` \| `expired`) | Đề thi thử IT3100 có 1–2 câu tự luận `SELF_CHECK`: nếu UI cho phép tự chấm *sau khi nộp bài* và ghi đè vào chính `exam_attempt`, Worker sẽ trả **`409 CONFLICT`** vì bản ghi đã đóng băng bất biến. | **HIGH** |

### 2.2. Các cơ chế v1.2.0 đã vững chắc (không cần phá vỡ)

- **D1 Schema (`migrations/0001_init.sql`):** Cột `sync_records.subject_id` là `TEXT` (không có `CHECK` giới hạn 3 môn), `payload_json` là `TEXT` tự do, `schema_version` là `INTEGER NOT NULL DEFAULT 1`. Không cần migration SQL mới.
- **Cô lập tài khoản (Account Isolation):** Toàn bộ truy vấn D1 trong `worker/sync.ts` và `worker/account.ts` đều ràng buộc `user_id = ?` lấy từ phiên cookie đã xác thực (`requireAuthenticatedUser`), không bao giờ tin `userId` từ body. Trên client, mỗi tài khoản có cơ sở dữ liệu vật lý riêng `exam_studio_acct_<sha256_24(userId)>`, tách biệt hoàn toàn với `exam_studio_v1` (Guest).
- **Multiple Choice (nhiều đáp án đúng):** Tất cả thực thể đáp án đều đã dùng `selectedOptionIds: string[]` (tối đa 32 phần tử) và `syncMerge.ts` đã chuẩn hóa so sánh tập hợp không phụ thuộc thứ tự (`stringSetsEqual`, `normalizeAnswersMap`, `computeAttemptSnapshotDigest`). *Lưu ý bắt buộc cho pack IT3100:* mọi `option.id` phải tuân theo `StableIdSchema` (`/^[a-z0-9][a-z0-9-]*$/`, tối thiểu 2 ký tự, ví dụ `opt-a` — **cấm** dùng 1 ký tự như `a`).
- **Durable Outbox & Quota Protection:** Atomic DBCore transaction (`outboxMiddleware.ts`), coalesce theo `[entityType+entityKey]`, backoff theo hàm mũ có jitter (`60s → 15m` khi `503 QUOTA_EXCEEDED` / `429 RATE_LIMITED`), soft limits `SOFT_MAX_ACTIVE_RECORDS = 15,000` và `SOFT_MAX_APPROX_BYTES = 16 MiB`, trần bản ghi `MAX_SINGLE_RECORD_BYTES = 256 KiB` và trần request `MAX_REQUEST_BODY_BYTES = 512 KiB`.

---

## 3. Phân tích kịch bản hỗn hợp: Browser A (v1.2) ↔ Browser B (v1.3) dùng chung tài khoản

Giả sử người dùng đã mở sẵn tab **Browser A** (đang chạy bundle SPA **v1.2.0** trong bộ nhớ, chưa tải lại trang) và mở **Browser B** (chạy **v1.3.0**), cùng đăng nhập một tài khoản Google sau khi Worker production đã nâng cấp lên v1.3.0:

### 3.1. Điều gì xảy ra nếu triển khai ngây thơ (không có lớp tương thích)?

1. **Treo đồng bộ hoàn toàn trên Browser A (`INVALID_RESPONSE` deadlock):**
   - Browser B tạo bản ghi `question_progress` với `subjectId: "it3100"` tại `serverRev = 42`.
   - Browser A (v1.2) gọi `GET /api/sync/pull?cursor=41`.
   - Nếu Worker trả bản ghi `subjectId: "it3100"`, hàm `requestJson()` trong `src/storage/syncApi.ts:197` chạy `SyncPullResponseSchema.safeParse(rawJson)` của v1.2 -> **THẤT BẠI** vì `SubjectIdSchema` v1.2 chỉ chấp nhận `it3190 | it3180 | it3120` -> ném `SyncApiError(code: 'INVALID_RESPONSE')`.
   - `LAST_PULL_REV` của Browser A kẹt vĩnh viễn ở `41`. Mọi thay đổi sau đó (kể cả `it3190`, `it3180`, `it3120`) ở `rev >= 43` đều **không thể kéo về Browser A** cho đến khi người dùng tải lại trang.
   - Tương tự xảy ra với `GET /api/sync/bootstrap` và `GET /api/account/export` khi gọi từ SPA v1.2.
2. **Mất sạch lịch ôn & mục tiêu phút/ngày của IT3100 (Silent `app_settings` corruption):**
   - Browser B (v1.3) đặt `examDates.it3100 = "2026-12-25"`, `dailyMinutes.it3100 = 90` và đẩy `app_settings` lên D1.
   - Nếu Browser A (v1.2) nhận được `app_settings` này, `normalizeIncomingPayload` -> `projectAppSettingsForSync` (v1.2) **xóa mất** `examDates.it3100` và `dailyMinutes.it3100`, đồng thời giữ lại `fieldClocks.examDates.it3100`!
   - Khi Browser A chỉnh `examDates.it3190` và đẩy `app_settings` lên D1:
     - Nếu v1.3 Server bắt buộc key `it3100`: Browser A nhận lỗi `400 INVALID_REQUEST` và kẹt outbox vĩnh viễn.
     - Nếu v1.3 Server cho phép thiếu `it3100` nhưng ghi đè thẳng `payload_json`: **dữ liệu `it3100` trong `app_settings` trên D1 bị xóa trắng!**
3. **Bỏ qua dữ liệu `it3100` sau khi Browser A tải lại lên v1.3 (Skipped-Rev Gap):**
   - Nếu Worker chỉ đơn thuần ẩn các bản ghi `it3100` khỏi Browser A (v1.2) và vẫn tăng `nextCursor` qua `rev = 42` lên `45`, thì khi Browser A tải lại trang thành v1.3, `LAST_PULL_REV` đã là `45` -> Browser A sẽ **không bao giờ kéo lại** các bản ghi `it3100` đã bị bỏ qua ở `rev = 42` nếu không có cơ chế bắt kịp (upgrade catch-up) một lần.

---

## 4. Thiết kế hợp đồng Cloud Sync tương thích ngược (Additive & Backward-Compatible v1.3)

### 4.1. Nguyên tắc cốt lõi

1. **Giữ nguyên `SYNC_PROTOCOL_VERSION = 1`** (không phá vỡ handshake với client v1.2 đang mở tab).
2. **Đàm phán năng lực (Capability Header) không phá vỡ:**
   - Client v1.3 gửi thêm header nhẹ trên mọi yêu cầu `/api/sync/*` và `/api/account/export`:
     ```http
     X-Exam-Studio-Sync-Caps: subjects=it3190,it3180,it3120,it3100;answers=v2
     ```
     *(hoặc tên ngắn gọn cố định trong `shared/sync-contract.ts`, ví dụ `SYNC_CAPABILITIES_HEADER = 'X-Exam-Studio-Sync-Caps'`, không thêm CORS preflight vì toàn bộ là same-origin).*
   - Worker xác định client hỗ trợ `it3100` khi header chứa token `it3100`. Nếu thiếu header -> coi là **legacy v1.2 client**.
3. **Bảo vệ tuyệt đối client v1.2 trên Worker (`worker/sync.ts` & `worker/account.ts`):**
   - **Trên `GET /api/sync/pull` và `GET /api/sync/bootstrap`:**
     - Với client v1.3 (có capability `it3100`): trả toàn bộ bản ghi như bình thường (4 môn + trường additive).
     - Với client v1.2 (thiếu capability `it3100`):
       1. Lọc bỏ các dòng `subject_id NOT IN ('it3190', 'it3180', 'it3120')` **sau khi truy vấn** nhưng vẫn dùng `serverRev` của dòng cuối cùng được quét để tính `nextCursor` (nên `pull` không bị lặp vô hạn hoặc kẹt cursor; `bootstrap` dùng keyset `(entity_type, entity_key)` của dòng cuối quét được).
       2. Với dòng `entity_type === 'app_settings'`: chiếu (project) `payload` chỉ còn 3 môn cũ (`it3190`, `it3180`, `it3120`) ở cả `examDates`, `dailyMinutes`, và `fieldClocks` (loại bỏ `it3100` khỏi `fieldClocks` để tuân thủ `.strict()` của v1.2!).
       3. Đảm bảo các bản ghi của 3 môn cũ (`it3190`, `it3180`, `it3120`) không mang giá trị enum mới (ví dụ `SELF_CHECK`), nên client v1.2 luôn pass `SyncPullResponseSchema` / `SyncBootstrapResponseSchema` 100%.
   - **Trên `POST /api/sync/push` cho `app_settings`:**
     - Trong `shared/sync-contract.ts` v1.3, định nghĩa `SubjectDateRecordSchema` và `SubjectMinutesRecordSchema` yêu cầu 3 môn gốc (`it3190`, `it3180`, `it3120`) và cho phép **`it3100` là `.optional()`** (cùng `fieldClocks` cho phép optional key thuộc `SUBJECT_IDS`, vẫn giữ `.strict()` chống lọt trường local như `theme`, `fontSize`, `compactMode`, `lastVisitedRoute`, `lastSubjectId`, `schemaNoticeDismissed`).
     - Khi Worker nhận mutation `app_settings` thiếu key `it3100` (tức từ client v1.2) **và** bản ghi `app_settings` hiện có trong D1 đã có dữ liệu `it3100`:
       - Worker tự động **bảo toàn nguyên vẹn** `existing.examDates.it3100`, `existing.dailyMinutes.it3100`, `existing.fieldClocks.examDates.it3100`, và `existing.fieldClocks.dailyMinutes.it3100` trước khi serialize `payload_json` ghi xuống D1!
       - Nhờ vậy, Browser A (v1.2) sửa lịch thi `IT3190` **không bao giờ xóa mất** lịch thi `IT3100` của Browser B (v1.3)!
   - **Trên `GET /api/account/export`:**
     - Nếu có header `X-Exam-Studio-Sync-Caps` (v1.3) hoặc truy cập tải tệp trực tiếp (không phải `Accept: application/json` từ SPA v1.2 cũ): xuất đầy đủ 4 môn.
     - Nếu SPA v1.2 cũ gọi `fetchAccountExport()` (có `Accept: application/json` nhưng thiếu capability header): lọc tương thích 3 môn để nút Export trên tab v1.2 cũ không báo lỗi `INVALID_RESPONSE` (nhưng tốt nhất là nhắc tải lại trang nếu `hasFilteredSubjects`). *Ghi chú thiết kế:* trên `GET /api/account/export`, dữ liệu trả về là file backup tài khoản của người dùng nên **ưu tiên xuất đầy đủ 4 môn cho tải trực tiếp / v1.3**, chỉ áp dụng lọc nếu muốn giữ tab v1.2 cũ pass `AccountExportResponseSchema` — chốt cụ thể trong Phase O2/O6 cùng `architecture-engineer`.
4. **Cơ chế tự bắt kịp một lần khi nâng cấp từ v1.2 → v1.3 (Client Upgrade Catch-Up):**
   - Trong `src/storage/syncTypes.ts`, thêm khóa `_syncMeta`: `SYNC_META_KEYS.SYNCED_CAPABILITY_LEVEL = 'syncedCapabilityLevel'` (v1.3 đặt hằng `CURRENT_SYNC_CAPABILITY_LEVEL = 2`).
   - Khi `CloudSyncEngine` v1.3 khởi động trên một `exam_studio_acct_<hash24>` đã có `bootstrapCompleted === true` nhưng `syncedCapabilityLevel` chưa tồn tại (hoặc `< 2`):
     - Chạy **1 lần duy nhất** `runBootstrap({ includeTombstones: false, forcedReconcile: false })` — **chỉ hợp nhất bổ sung, tuyệt đối không xóa bản ghi cục bộ** — rồi lưu `syncedCapabilityLevel = 2`.
     - Mọi bản ghi `it3100` (và `app_settings.it3100`) từng bị lọc khi trình duyệt còn ở v1.2 sẽ được kéo về đầy đủ, hội tụ 100% giữa Browser A và Browser B!

### 4.2. Mở rộng Additive cho Schema Đáp án & Thực thể (không đổi kiểu trường cũ)

Toàn bộ các trường cũ (`selectedOptionIds: string[]`, `answers: Record<string, string[]>`) **giữ nguyên kiểu và ngữ nghĩa** (với câu `short_answer` và `written_code`, `selectedOptionIds` luôn là `[]`). Mọi năng lực mới đều là **trường tùy chọn bổ sung (additive optional fields)**:

| Thực thể (`SyncEntityType`) | Trường additive đề xuất trong `shared/sync-contract.ts` & `backup.schema.ts` | Ràng buộc / Ghi chú |
| --- | --- | --- |
| **Shared Enums** | `SUBJECT_IDS = ['it3190', 'it3180', 'it3120', 'it3100'] as const`<br>`VerificationStatusSchema`: giữ 4 tier cũ + bổ sung `'SELF_CHECK'` (hoặc giữ 4 tier gốc và dùng verdict — thống nhất 1 nguồn duy nhất với `architecture-engineer`)<br>`QuestionCheckVerdictSchema`: giữ 7 giá trị cũ + bổ sung `'self_check_pending'`, `'self_checked_correct'`, `'self_checked_partial'`, `'self_checked_incorrect'` | Các môn cũ không phát sinh giá trị mới. `countsAsOfficialCorrect` / `countsAsOfficialWrong` **luôn `false`** cho mọi câu `SELF_CHECK` / chưa xác minh. |
| `app_settings` | `examDates.it3100?: IsoDate \| null`<br>`dailyMinutes.it3100?: number (10..720)`<br>`fieldClocks.examDates.it3100?: HlcTimestamp`<br>`fieldClocks.dailyMinutes.it3100?: HlcTimestamp` | Optional trên wire để tương thích v1.2; client v1.3 luôn normalize mặc định (`null` / `60`) khi đọc/ghi. |
| `question_draft` | `textAnswer?: string` (max `16_000` chars)<br>`selfCheckOutcome?: 'correct' \| 'partial' \| 'incorrect'`<br>`selfCheckRubricIds?: string[]` (max `32`, `StableIdSchema`)<br>`previousCheck.textAnswer?: string`<br>`legacyAnswers[].textAnswer?: string` | Tách biệt rõ `textAnswer` (câu trả lời ngắn / mã Java) với `scratchpad` (ghi chú nháp). `computeDraftDivergence()` **phải** so sánh cả `textAnswer` để mở `SyncConflictModal` khi 2 thiết bị sửa mã Java khác nhau offline! |
| `question_progress` | `lastTextAnswer?: string` (max `16_000` chars)<br>`lastSelfCheckOutcome?: 'correct' \| 'partial' \| 'incorrect'` | `mergeQuestionProgress()` truyền tiếp từ `stateWinner`. |
| `practice_attempt` | `textAnswer?: string` (max `16_000` chars)<br>`selfCheckOutcome?: 'correct' \| 'partial' \| 'incorrect'`<br>`selfCheckRubricIds?: string[]` (max `32`) | Bất biến (`is_immutable = 1`). Phù hợp làm bản ghi lưu kết quả tự chấm sau thi thử mà không phá tính bất biến của `exam_attempt`! |
| `exam_attempt` | `textAnswers?: Record<string, string>` (max `500` keys, mỗi value max `16_000` chars)<br>`snapshot.selfCheckCount?: number` (`NonNegInt`)<br>`snapshot.writtenAnsweredCount?: number` (`NonNegInt`)<br>`snapshot.perQuestion[qid].textAnswer?: string` (max `16_000` chars)<br>`snapshot.perQuestion[qid].questionType?: QuestionType` | **Bắt buộc giữ `is_immutable = 1` cho `exam_attempt` đã nộp!** Không sửa `exam_attempt` sau khi nộp; việc tự chấm câu tự luận sau khi nộp đề lưu qua `question_progress` + `question_draft` + `practice_attempt` (gắn `source: 'mock_exam'`, `examAttemptId`). `mergeExamAttempt()` phải hợp nhất/so sánh cả `textAnswers` song song với `answers`. |
| `mistake` | `lastTextAnswer?: string` (max `16_000` chars)<br>`history[].textAnswer?: string` (max `16_000` chars) | Bảo toàn đáp án ngắn/mã sai gần nhất trong Sổ lỗi. |
| `bookmark`, `lesson_progress`, `flashcard_progress`, `roadmap_plan`, `reading_progress`, `issue_report`, `practice_session` | Không cần trường mới — chỉ cần mở rộng `SubjectIdSchema` bao gồm `'it3100'` và sửa mọi hàm `isSubjectId()`. | `reading_progress` tiếp tục giữ `.strict()` và chặn `isCustomPdf: true` / `zoomPercent`. |

---

## 5. Kế hoạch kiểm thử tích hợp Cloud Sync v1.3 (sẽ triển khai tại Phase O6.2)

1. **Test v1.2 ↔ v1.3 Mixed-Client Interop (`tests/integration/worker-sync.test.ts` & `sync-scenarios.test.ts`):**
   - Browser B (v1.3, có header capability) đẩy bản ghi `it3100` (MCQ, multiple_choice, short_answer, written_code + `app_settings.it3100`) lên Worker v1.3.
   - Browser A (mô phỏng v1.2, **không** gửi header capability) chạy `pull` và `bootstrap`: xác minh response pass nguyên bản schema v1.2 (`0` lỗi `INVALID_RESPONSE`), cursor tiến bình thường, và nhận được bản ghi mới của `it3190`.
   - Browser A (v1.2) sửa `examDates.it3190` và đẩy `app_settings` thiếu key `it3100`: xác minh D1 **giữ nguyên** `examDates.it3100` & `dailyMinutes.it3100` của Browser B.
   - Browser A nâng cấp lên v1.3: xác minh cơ chế `syncedCapabilityLevel` tự chạy 1 lần additive bootstrap và kéo đủ toàn bộ dữ liệu `it3100` mà không mất dữ liệu cục bộ.
2. **Test Merge & Conflict cho dạng đáp án mới (`tests/unit/` & `tests/integration/`):**
   - `multiple_choice`: thứ tự option khác nhau (`['opt-c','opt-a']` vs `['opt-a','opt-c']`) không gây false-positive conflict.
   - `short_answer` & `written_code`: sửa offline `textAnswer` khác nhau trên 2 thiết bị -> sinh `SyncConflictEntry` cho `question_draft` và sinh bản clone `--conflict-<deviceShort8>` cho `exam_attempt` đã nộp song song.
   - Post-exam `SELF_CHECK`: nộp đề thi thử IT3100 (45 MCQ + 2 tự luận) -> `exam_attempt` bất biến (`is_immutable = 1`), tự chấm sau thi đồng bộ sạch qua `question_progress` / `practice_attempt` mà không gây `409 CONFLICT`.
3. **Test Cô lập môn học & tài khoản:**
   - `resetSubjectData('it3100')` chỉ sinh tombstone cho `it3100`, không chạm `it3190` / `it3180` / `it3120`.
   - Account A (`it3100`) và Account B cô lập hoàn toàn trên cả D1 lẫn `exam_studio_acct_<hash24>`.

---

## 6. Kết quả thực thi kiểm thử tích hợp thực tế (Phase O6.3 — `MEASURED`, 2026-12-10)

Thực thi trực tiếp `tests/integration/v13-sync-compat.test.ts` trên `createWorkerHandler` + `d1TestHarness` (SQLite thật áp dụng `migrations/0001_init.sql`) + `ExamStudioDatabase` (`fake-indexeddb`) + `CloudSyncEngine`:

| Mã kịch bản | Phạm vi xác minh | Kết quả |
| --- | --- | --- |
| **S1–S2** | Tiến độ Khách (`it3100`), hydrate lười `appSettings` 3 môn cũ (không báo tùy biến giả), gộp Guest → Account (bỏ qua `customPdfs`) và đồng bộ lên D1 | **PASS** |
| **S3–S4** | Mảng nhiều lựa chọn (`selectedOptionIds`), nháp `short_answer` & mã Java nhiều dòng (`textAnswer` có generics + Unicode, từ chối `> 16,000` ký tự) | **PASS** |
| **S5–S6** | Đề thi thử IT3100 đã nộp kèm `ExamScoreSnapshot` đóng băng (`is_immutable = 1` trong D1) + `savePostExamSelfCheck()` lưu kết quả tự chấm sau thi **không** làm thay đổi `exam_attempt` (`0` lỗi `409 CONFLICT`, chính xác `1` bản ghi `practice_attempt` không nhân đôi) | **PASS** |
| **S7–S10** | Flashcard SM-2 `it3100`, Bookmark + tombstone xóa, Sổ lỗi `mistakes` lưu `lastTextAnswer` & `history[].textAnswer`, cô lập `resetSubjectData('it3100')` không chạm `it3190`/`it3180`/`it3120` | **PASS** |
| **S11–S12** | Sửa offline & đồng bộ lại khi có mạng; phát hiện xung đột `textAnswer` trên `question_draft` (không ghi đè âm thầm mã Java) + giải quyết `combine_notes`; sinh bản clone `--conflict-<deviceShort8>` khi 2 thiết bị nộp cùng đề thi thử offline với `textAnswers` khác nhau | **PASS** |
| **S13–S14** | Đăng xuất an toàn (`pre_logout` flush outbox + `POST /api/auth/logout`), đăng nhập lại phục hồi dữ liệu, và cô lập tuyệt đối tài khoản Alice ↔ Bob cho `it3100` | **PASS** |
| **S15** | Backup cục bộ JSON v1 → v2 nâng cấp tự động, xuất/nhập v2 đủ `it3100` + `textAnswer`/`selfCheckOutcome`, từ chối fail-closed `schemaVersion: 99` (`FUTURE_SCHEMA_VERSION`) | **PASS** |
| **S16** | Bảo vệ khi `503 QUOTA_EXCEEDED`: giữ nguyên `100%` hàng đợi `_syncOutbox` cho `it3100`, chuyển trạng thái `quota_limited`, và tự đẩy sạch khi máy chủ khỏe lại | **PASS** |
| **S17–S18** | **Tương thích hỗn hợp v1.2 ↔ v1.3:** Client v1.2 (không có header `X-Exam-Studio-Sync-Caps`) nhận response `bootstrap`/`pull`/`account/export` hợp lệ theo schema v1.2 cứng 3 môn (`0` `INVALID_RESPONSE`), `nextCursor` vượt qua các rev `it3100`, push `app_settings` 3 môn từ v1.2 **bảo toàn nguyên vẹn** `examDates.it3100` & `dailyMinutes.it3100` trong D1; khi nâng cấp lên v1.3, cơ chế `syncedCapabilityLevel` tự chạy 1 lần additive bootstrap kéo đủ cả bản ghi `it3100` lẫn `app_settings.it3100` | **PASS** |

### Hai lỗi thật đã phát hiện & xác minh sửa dứt điểm trong Phase O6.3
1. **Lỗi #1 (S18 — `src/storage/syncEngine.ts`):** Trong lần catch-up nâng cấp v1.2 → v1.3, `applyRemoteRecordInsideTx` từng trả sớm khi `serverRev <= localMeta.serverRev`, khiến `app_settings.it3100` không được hydrate nếu `app_settings` không tăng `serverRev` kể từ lần v1.2 pull bản đã lọc. Đã sửa bằng cờ `isCapabilityCatchUp` và xác minh **PASS**.
2. **Lỗi #2 (S6 — `src/storage/db.ts` + `src/storage/outboxMiddleware.ts`):** `savePostExamSelfCheck()` trên DB có bật outbox từng vừa phát sinh `practice_attempt` tổng hợp (`pa-<uuid>`) qua `questionProgress` vừa ghi bản `sc:...`, gây **2** `practice_attempt` (tốn `14` D1 rows written thay vì `7`) và dùng đồng hồ thô thay vì `mintDatabaseHlc()`. Đã sửa bỏ phát sinh tổng hợp cho verdict `self_check*`, chuyển sang `mintDatabaseHlc()`, và xác minh **PASS** (`length === 1`, `source === 'mock_exam'`).

### Bằng chứng lệnh tổng hợp mới nhất (`2026-12-10`)
- `npm run typecheck`: **EXIT 0** (`0` errors)
- `npm run lint`: **EXIT 0** (`0` errors, `8` warnings)
- `npm run test`: **EXIT 0** — **`18/18` test files PASS, `233/233` tests PASS** (`7.72s`)
- `node scripts/compare-baseline-manifest.mjs`: **EXIT 0** (`27/27` pack SHA-256 unchanged, `2,186` stable IDs, `1,507` VERIFIED answers, `failures=0`)
