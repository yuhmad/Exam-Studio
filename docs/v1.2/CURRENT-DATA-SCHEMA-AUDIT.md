# Current Data Schema Audit — Exam Studio v1.1.0 (Baseline for v1.2.0 Cloud Sync)

- **Ngày kiểm toán:** 2026-12-09
- **Baseline Git:** nhánh `feature/cloud-sync` tách từ `main` (`d162be605ee2da094d39ca589c7f7278fdc03287`, tag `v1.1.0`)
- **Mục tiêu:** Lập kiểm kê chính xác 100% từ mã nguồn hiện tại (`src/`, `index.html`, `worker/`, `public/packs/`) cho IndexedDB (Dexie 4), `localStorage`, `sessionStorage`, `BroadcastChannel`, backup/restore v1, mọi điểm đọc/ghi/xóa `db.*`, cơ chế isolation, chống xung đột và ước lượng kích thước payload trước khi thiết kế Cloud Sync v1.2.0.
- **Tài liệu liên quan:** `shared/sync-contract.ts`, `docs/v1.2/CLOUD-SYNC-ARCHITECTURE.md`, `docs/v1.2/DATA-MIGRATION-PLAN.md`, `docs/v1.2/SYNC-CONFLICT-POLICY.md`.

---

## 1. Tổng quan công nghệ lưu trữ hiện tại

| Thành phần | Hiện trạng kiểm chứng | Vị trí mã nguồn |
| --- | --- | --- |
| IndexedDB ORM | `dexie@^4.4.7`, DB duy nhất tên `exam_studio_v1`, `DB_SCHEMA_VERSION = 1` | `package.json:31`, `src/storage/db.ts:32-33,64-102` |
| Schema validation | `zod@^4.6.7` (ghi chú: comment đầu file vẫn ghi "Zod v3", nhưng cú pháp `z.iso.datetime()` và `z.record(key, val)` đã dùng chuẩn Zod v4) | `package.json:39`, `src/core/schemas/content.schema.ts:1-4,31`, `src/core/schemas/backup.schema.ts:1,12,115` |
| Web Storage | 6 key/prefix `localStorage`; **0** usage `sessionStorage` | Mục 4 bên dưới |
| Cross-tab IPC | 1 `BroadcastChannel`: `'exam-studio:attempt-closed'` + Dexie `liveQuery` | `src/features/exams/MockExamRunnerPage.tsx:99,489-550,811-819`, `src/storage/db.ts:249-267` |
| UI data refresh signal | `AppContext.dataVersion` (monotonic React state counter, `bumpDataVersion()`) — được subscribe bởi **14/15** page dùng Dexie (ngoại lệ duy nhất: `MockExamRunnerPage.tsx`) | `src/app/AppContext.tsx:119,170,506,537` |
| Runtime ID generator | `createRuntimeId(prefix)` sinh `${safePrefix}-${crypto.randomUUID().toLowerCase()}` (fallback `getRandomValues` -> timestamp+counter+random) | `src/core/utils/id.ts:34-57` |
| Scoped key helper | `makeScopedId(subjectId, entityId)` trả về `${subjectId}:${entityId}` | `src/storage/db.ts:37-39` |
| Backup format | JSON `format: "exam-studio-backup"`, `schemaVersion: 1`, `MAX_BACKUP_PAYLOAD_BYTES = 10 MiB` (`GHSA-mrhx-c7xc-m3w5`) | `src/core/schemas/backup.schema.ts:20-22,319-348`, `src/storage/backup.ts:26,47-65` |
| Worker backend | Chỉ fallback static assets (`not_found_handling: "none"`), chỉ nhận `GET`/`HEAD`, chưa có route `/api/*` hay binding D1 trên `wrangler.jsonc` | `wrangler.jsonc:10-17`, `worker/index.ts:71-111` |

### Quy mô nội dung thực tế trong `public/packs/` (read-only audit)

| Môn học | Questions | Original Exams | Lessons | Flashcards | Materials (JSON) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `it3190` | 141 | 5 | 14 | 77 | 20 |
| `it3180` | 1,003 | 19 | 16 | 84 | 83 |
| `it3120` | 463 | 18 | 14 | 84 | 38 |
| **Tổng cộng** | **1,607** | **42** | **44** | **245** | **141** |

- Phân loại 141 `materials`:
  - Theo `textLayerStatus`: `FULL_TEXT = 123`, `PARTIAL_TEXT = 9`, `SCANNED_IMAGE_ONLY = 8` (= 140 PDF), `NON_PDF = 1`.
  - Theo `publicationStatus`: **`APPROVED_PUBLIC = 139`**, `DUPLICATE_ALIAS = 1`, `LOCAL_ONLY = 1`.
- Đề gốc lớn nhất: `it3180-exam-20252-review197` gồm **197 câu hỏi**.
- Định dạng ID mẫu: `questionId = "it3180-q-m80-001"`, `optionIds = ["opt-a", "opt-b", "opt-c", "opt-d"]`.

---

## 2. Kiểm kê đầy đủ 13 Dexie Object Stores (`exam_studio_v1`, v1)

Định nghĩa tại `src/storage/db.ts:64-99`, schema Zod tại `src/core/schemas/backup.schema.ts:39-317`, type re-export tại `src/core/types/index.ts:2-30` (riêng `CustomPdfRecord` mở rộng chứa `blob: Blob` và `mimeType: string` tại `src/core/types/content.ts:210-218`).

| # | Table Dexie | Primary Key (`PK`) | Indexes (`db.ts:82-98`) | Format khóa thực tế | TypeScript Type / Zod Schema |
| --- | --- | --- | --- | --- | --- |
| 1 | `appSettings` | `id` | `id` | Hằng `'singleton'` | `AppSettingsRecord` (`backup.schema.ts:39-50`) |
| 2 | `questionProgress` | `id` | `id, subjectId, [subjectId+questionId], questionId, lastAttemptAt, updatedAt` | `${subjectId}:${questionId}` | `QuestionProgressRecord` (`backup.schema.ts:62-77`) |
| 3 | `questionDrafts` | `id` | `id, subjectId, [subjectId+questionId], questionId, updatedAt` | `${subjectId}:${questionId}` | `QuestionDraftRecord` (`backup.schema.ts:93-108`) |
| 4 | `practiceSessions` | `sessionId` | `sessionId, subjectId, updatedAt, startedAt` | `practice-active-${subjectId}` (`PracticePage.tsx:248-250`) | `PracticeSessionRecord` (`backup.schema.ts:110-119`) |
| 5 | `examAttempts` | `attemptId` | `attemptId, subjectId, [subjectId+status], examId, status, startedAt, updatedAt` | `att-${subjectId}-${uuid}` (`mockExam.ts:497`) | `ExamAttemptRecord` (`backup.schema.ts:165-186`) |
| 6 | `mistakes` | `id` | `id, subjectId, [subjectId+reviewStatus], [subjectId+chapterId], questionId, reviewStatus, lastWrongAt, updatedAt` | `${subjectId}:${questionId}` | `MistakeRecord` (`backup.schema.ts:196-212`) |
| 7 | `bookmarks` | `id` | `id, subjectId, [subjectId+chapterId], questionId, createdAt, updatedAt` | `${subjectId}:${questionId}` | `BookmarkRecord` (`backup.schema.ts:214-222`) |
| 8 | `lessonProgress` | `id` | `id, subjectId, [subjectId+lessonId], lessonId, completedAt, updatedAt` | `${subjectId}:${lessonId}` | `LessonProgressRecord` (`backup.schema.ts:224-233`) |
| 9 | `flashcardProgress` | `id` | `id, subjectId, [subjectId+nextDueAt], [subjectId+chapterId], flashcardId, nextDueAt, updatedAt` | `${subjectId}:${flashcardId}` | `FlashcardProgressRecord` (`backup.schema.ts:237-251`) |
| 10 | `roadmapPlans` | `id` | `id, subjectId, updatedAt` | `${subjectId}` (`RoadmapPage.tsx:369`) | `RoadmapPlanRecord` (`backup.schema.ts:253-261`) |
| 11 | `readingProgress` | `id` | `id, subjectId, [subjectId+materialId], materialId, isCustomPdf, updatedAt` | `${subjectId}:${materialId}` | `ReadingProgressRecord` (`backup.schema.ts:269-279`) |
| 12 | `issueReports` | `reportId` | `reportId, subjectId, [subjectId+status], questionId, status, createdAt, updatedAt` | `rep-${uuid}` (`IssueReportModal.tsx:246`) | `IssueReportRecord` (`backup.schema.ts:290-302`) |
| 13 | `customPdfs` | `pdfId` | `pdfId, subjectId, sha256, fileName, importedAt, updatedAt` | Runtime ID PDF cục bộ | `CustomPdfRecord` (`content.ts:210-218`, metadata tại `backup.schema.ts:307-317`) |

---

## 3. Kiểm kê toàn bộ điểm đọc/ghi/xóa `db.*` trong `src/`

### 3.1. Helper tập trung (`src/storage/`)

- `getAppSettings` / `updateAppSettings` (`src/storage/db.ts:156-184`): đọc/ghi `appSettings('singleton')`; khi có `patch.theme`, đồng bộ mirror sang `localStorage['exam-studio-theme']` (`db.ts:180-182`).
- `saveExamAttemptAtomic` (`src/storage/db.ts:190-247`): `rw` transaction trên `(examAttempts, mistakes)`. Thực thi optimistic lock `REG-012`: từ chối bằng `ExamAttemptConflictError` nếu `stored.status !== 'in_progress'`, `storedRevision !== expectedRevision`, hoặc `attempt.revision <= storedRevision` (`db.ts:200-209`). Nếu đóng bài (`status !== 'in_progress'`) và `!attempt.mistakesSynced`, gộp `newMistakes` theo `attemptKey` (dedup idempotent, sắp mới nhất trước, cắt tối đa 30 phần tử, tăng `wrongCount` theo `freshEntries.length`, chuyển `resolved -> reviewing`) rồi gán `mistakesSynced: true` (`db.ts:212-242`).
- `observeClosedExamAttempts` (`src/storage/db.ts:249-267`): Dexie `liveQuery` lọc `examAttempts` có `status` là `'submitted'` hoặc `'expired'`.
- `saveCustomPdf` (`src/storage/db.ts:269-280`): ép cứng `localOnly: true`.
- `deleteCustomPdf` (`src/storage/db.ts:282-293`): `rw` transaction xóa `customPdfs.delete(pdfId)` và xóa luôn `readingProgress.delete(makeScopedId(existing.subjectId, pdfId))` (chỉ áp dụng cho `isCustomPdf: true` nên **không** được sinh cloud tombstone).
- `resetSubjectData` (`src/storage/db.ts:319-381`): `rw` transaction trên cả 13 bảng; xóa toàn bộ bản ghi khớp `subjectId` qua `.where('subjectId').equals(subjectId).delete()`. Với `readingProgress`, khi `includeCustomPdfs = false` (mặc định) chỉ xóa `!r.isCustomPdf` (`db.ts:353-359`). Reset `appSettings.examDates[subjectId] = null`, `dailyMinutes[subjectId] = 60`, xóa `lastSubjectId` nếu trùng (`db.ts:367-376`). **Không** ảnh hưởng 2 môn còn lại.
- `resetAllData` (`src/storage/db.ts:386-435`): `rw` transaction gọi `.clear()` trên 11 bảng (`appSettings`..`issueReports`), xóa hoặc clear `readingProgress` và `customPdfs` tùy `includeCustomPdfs` (mặc định `true`), sau đó gọi `localStorage.removeItem('exam-studio-theme')` (`db.ts:430`). **Lưu ý:** không xóa 5 key/prefix `localStorage` còn lại (`exam-studio-focus-mode`, `exam-studio-pdf-dim`, `exam-studio.sourceViewerSplit.v1`, `exam-studio-roadmap-pref:*`, `exam-studio:mock-opts:*`).
- `exportBackup` / `importBackup` (`src/storage/backup.ts:90-179,623-845`): đọc/ghi transactionally. Chế độ `replace` gọi `.where('subjectId').equals(scopedSubject).delete()` (single-subject, `backup.ts:669-682`) hoặc `.clear()` (all, `backup.ts:684-697`). Chế độ `merge` dùng `mergeByUpdatedAt` cùng 7 hàm merge cặp (`mergeDraftPair`, `mergeMistakePair`, `mergeBookmarkPair`, `mergeExamAttemptPair`, `mergeReadingPair`, `mergeRoadmapPair`, `mergeSettingsPair`; `backup.ts:450-601`). **Hạn chế quan trọng của `importBackup(..., 'merge')` so với Cloud Sync:** `questionProgress`, `practiceSessions`, `lessonProgress`, `flashcardProgress`, và `issueReports` hiện chỉ LWW theo `updatedAt` wall-clock (`backup.ts:748,750,769,770,783`), hoàn toàn thiếu tombstone cho xóa bookmark/draft/issue.

### 3.2. Điểm ghi/xóa trong từng Page / Component (kèm phát hiện tinh tế)

| File | Dòng | Thao tác `db.*` | Phát hiện quan trọng cho Cloud Sync v1.2.0 |
| --- | --- | --- | --- |
| `src/features/knowledge/LessonDetailPage.tsx` | 235-253 | `lessonProgress.put` (mount view) | Spread `...existing`, cập nhật `lastViewedAt` & `updatedAt` mỗi lần mở bài — **cần debounce/guard** tránh ghi cloud thừa khi chỉ lướt qua bài học. |
| `src/features/knowledge/LessonDetailPage.tsx` | 265-282 | `lessonProgress.put` (toggle complete) | **Hỗ trợ cả check VÀ uncheck** (`completedAt` được gán khi check và **bỏ hẳn property** khi uncheck). Tạo object literal mới **không spread `...existing`** -> sẽ làm mất `scrollPosition` và `completionStateHlc` nếu không giữ lại. |
| `src/features/knowledge/LessonDetailPage.tsx` | 343-362 | `questionProgress.put` (self-check) | Ghi trực tiếp `questionProgress` **không** qua `questionDrafts` hay `mistakes`, **không spread `...existing`**, đọc-rồi-ghi **ngoài** transaction `rw`. Cần phát thêm `practice_attempt` event. |
| `src/features/knowledge/KnowledgePage.tsx` | 346-357 | `lessonProgress.put` (toggle complete) | Cũng **hỗ trợ cả check và uncheck** (bỏ `completedAt`), tạo object literal mới **không spread `...existing`**. |
| `src/features/bookmarks/BookmarksPage.tsx` | 318-325 | `bookmarks.put` (save note) | Re-read `db.bookmarks.get(rec.id)` rồi spread `...latest`, cập nhật `note` + `updatedAt`. |
| `src/features/bookmarks/BookmarksPage.tsx` | 374, 384 | `bookmarks.delete` + Undo `bookmarks.put(snapshot)` | **CẠM BẪY QUAN TRỌNG:** Nút "Hoàn tác" (trong toast 5 giây) ghi lại `snapshot` với **`updatedAt` CŨ** (nhỏ hơn thời điểm delete). Middleware outbox **bắt buộc** cấp HLC mới (`tickHlc`) thay vì dùng `record.updatedAt`, nếu không undo sẽ bị tombstone nuốt mất! |
| `src/features/mistakes/MistakesPage.tsx` | 369-376 | `mistakes.put` (save note) | Spread `...latest`, cập nhật `personalNote` + `updatedAt`. |
| `src/features/mistakes/MistakesPage.tsx` | 423-434 | `mistakes.put` (toggle resolved) | Chuyển `resolved` ↔ `reviewing`; khi bỏ đánh dấu xóa `delete nextRecord.selfMarkedResolvedAt`. Cần cập nhật `statusHlc`. |
| `src/features/flashcards/FlashcardsPage.tsx` | 392 | `flashcardProgress.put(outcome.record)` | Gọi `rateFlashcard()` (`src/core/engine/flashcards.ts:128-219`), tạo object literal mới **không spread `...existing`** -> sẽ rơi `reviewLog` và `legacyReviewBaseline` trừ khi `rateFlashcard` hoặc wrapper sync nối thêm entry `reviewLog`. |
| `src/features/roadmap/RoadmapPage.tsx` | 368-380 | `roadmapPlans.put(record)` | **PHÁT HIỆN:** Tạo object literal mới và **hardcode `completedTaskIds: []`** mỗi lần lưu kế hoạch (vì hiện v1.1.0 tính tiến độ task suy diễn từ `lessonProgress` + `questionProgress` trong `roadmap.ts:199`). Nếu có `completedTaskIds` / `removedTaskIds` / `completedTaskClocks` từ bản tương lai hoặc backup import, thao tác này sẽ xóa trắng nếu không merge/preserve từ `existing`. Đồng thời gọi `setDailyMinutes` & `setExamDate` (ghi `appSettings`). |
| `src/features/practice/PracticePage.tsx` | 1727, 2385, 2555, 2659, 2686 | `questionDrafts.put` | Autosave chọn phương án ngay lập tức (`2385`), bật gợi ý (`2555`), retry giữ `scratchpad` & archive `legacyAnswers` (`2659`), nháp scratchpad debounce `SCRATCHPAD_DEBOUNCE_MS = 350ms` (`246,2687`) và flush unmount (`1727`). |
| `src/features/practice/PracticePage.tsx` | 2077, 2312 | `practiceSessions.put` (debounce 220ms) / `.delete` (reset session) | `sessionId = practice-active-${subjectId}`. `questionIds` lưu toàn bộ danh sách câu đang lọc (tối đa 1,003 ID cho `it3180` ≈ 24.5 KiB). Chuyển từng câu sẽ trigger `.put` mỗi 220ms -> **sync debounce 5s + outbox coalescing theo `(entityType, entityKey)`** là bắt buộc để tránh đốt D1 writes. |
| `src/features/practice/PracticePage.tsx` | 2423-2511 | `tx('rw', [questionDrafts, questionProgress, mistakes])` | **2 phát hiện:** (a) Đọc `existingProg`, `existingMistake`, `existingDraft` từ **React state closure** (`progressByQ`, `mistakesByQ`, `draftsByQ`) thay vì đọc trong transaction `rw` -> có nguy cơ race nhẹ nếu sync pull ghi xuống Dexie ngay trước khi click. (b) `nextProg` (`2423`) và `nextMistake` (`2462`) **không spread `...existing`** (làm rơi `selfMarkedResolvedAt` khi sai lại, và sẽ làm rơi additive sync fields nếu middleware/helper không giữ). (c) `attemptKey = practice:${subjectId}:${q.id}:${now}`, **append vào cuối** `.slice(-30)` (cũ -> mới, ngược chiều với `OriginalExamDetailPage` & `db.ts`). |
| `src/features/practice/PracticePage.tsx` | 2587, 2605 | `bookmarks.delete` / `bookmarks.put` | Bật/tắt bookmark trực tiếp, `note: ''` khi tạo mới. |
| `src/features/practice/IssueReportModal.tsx` | 260 | `issueReports.put(record)` | Tạo mới báo lỗi với `reportId = createRuntimeId('rep')`, `status: 'open'`. |
| `src/features/exams/OriginalExamDetailPage.tsx` | 495, 606, 661, 706, 741, 757 | `questionDrafts.put` / `bulkDelete(keys)` | `bulkDelete(keys)` (`757`) xóa hàng loạt draft các câu trong đề gốc (lên tới 197 keys với `review197` -> tương ứng 4 batch push 50 ops nếu người dùng đang đăng nhập). |
| `src/features/exams/OriginalExamDetailPage.tsx` | 505-569, 606-607, 657-664 | `tx('rw', [questionProgress, mistakes])` | **3 phát hiện:** (a) `questionDrafts.put` (`606`) tách rời khỏi transaction `(questionProgress, mistakes)` (`607`). (b) `handleBatchCheckAll` (`657-664`) bắn `Promise.all` N transaction song song (mỗi câu 1 `put` draft + 1 `tx`), tất cả dùng chung `now = Date.now()`; `attemptKey = orig:${subjectId}:${exam.id}:${question.id}:${now}`, prepend `[entry, ...existing.history].slice(0, 30)` (mới -> cũ). (c) Khi trả lời sai chỉ đổi `resolved -> reviewing` (khác `PracticePage` đặt `'unresolved'`); khi trả lời đúng **không** cập nhật `mistakes`. `nextProg` (`510`) không spread `...existingProg`. |
| `src/features/exams/OriginalExamDetailPage.tsx` | 781, 793 | `bookmarks.delete` / `bookmarks.put` | Bật/tắt bookmark câu trong đề gốc. |
| `src/features/exams/MockExamPage.tsx` | 292, 684 | `examAttempts.put` (tạo mới qua `saveExamAttemptAtomic` / `put`), `examAttempts.delete(attemptId)` (hủy đề đang làm dở) | Hủy đề gọi `removeAttemptClientOptions(attemptId)` xóa `localStorage` kèm theo (`685`). |
| `src/features/exams/MockExamRunnerPage.tsx` | 677, 799 | `saveExamAttemptAtomic` (`examAttempts` + `mistakes`) | Hàng đợi `writeQueueRef` tuần tự tăng `revision` (`REG-012`). `attemptKey = mock:${subjectId}:${attemptId}:${qid}` (`216`, tất định, không phụ thuộc clock `now`). |
| `src/features/exams/MockExamRunnerPage.tsx` | 712-737, 821 | `tx('rw', [questionProgress])` | Chạy ở transaction **riêng** sau khi `saveExamAttemptAtomic` đã commit (`.catch(() => undefined)`). Nếu tab tắt đột ngột giữa dòng 799 và 821, `examAttempt` đã đóng nhưng `questionProgress` chưa cộng. `nextProg` (`719`) không spread `...existing`. |
| `src/features/library/MaterialViewerPage.tsx` | 209-252, 268-294 | `readingProgress.put` (+ cập nhật `customPdfs.pageCount`) | Ghi `lastPage`/`totalPages`/`pageBookmarks` bằng object literal mới **không spread `...existing`** (chỉ copy thủ công `zoomPercent` và `pageBookmarks`). `pageBookmarks` khóa duy nhất theo `page` (`783-790`, xóa tại `831`). **Phát hiện:** khi `isCustomPdf === true`, middleware **tuyệt đối không** đưa `readingProgress` vào `_syncOutbox`. |
| `src/pages/SettingsPage.tsx` | 501-504 | `customPdfs.clear()` + `readingProgress.filter(r => r.isCustomPdf).delete()` | Hoàn toàn `LOCAL_ONLY`, **không** sinh tombstone sync. |
| `src/pages/SettingsPage.tsx` | 580, 607, 635-637 | `issueReports.bulkPut` (`open -> exported`), `.delete`, `.clear()`, `.where('subjectId').equals(...).delete()` | Thao tác `.clear()` và `.where(...).delete()` đòi hỏi DBCore middleware đọc trước danh sách PK trước khi xóa để sinh đủ tombstone! |

### 3.3. Điểm chỉ đọc (`toArray` / `get` / `count` / `liveQuery`)

- **Có `liveQuery`:** `KnowledgePage.tsx:218`, `LessonDetailPage.tsx:213`, `FlashcardsPage.tsx:218`, `SubjectOverviewPage.tsx:161`, `RoadmapPage.tsx:258`, `db.ts:254` (`observeClosedExamAttempts` dùng trong `MockExamRunnerPage.tsx:517`).
- **One-shot read phụ thuộc `dataVersion`:** `HomePage.tsx:142-146,205`, `SettingsPage.tsx:283,311`, `StatsPage.tsx:237-243,269`, `BookmarksPage.tsx:154,180`, `MistakesPage.tsx:188,214`, `LibraryPage.tsx:309-310,344`, `MaterialViewerPage.tsx:517-519,551`, `OriginalExamsPage.tsx:205,227`, `MockExamPage.tsx:273,318`, `PracticePage.tsx:1845-1849,1953`, `OriginalExamDetailPage.tsx:356-357,400`.
- **Chỉ đọc `customPdfs`:** `InlineSourceViewer.tsx:210,301`, `LibraryPage.tsx:574`.
- **Hệ quả kiến trúc:** Khi sync engine áp dụng thay đổi từ server hoặc chuyển đổi namespace DB (guest ↔ account A ↔ account B), gọi `bumpDataVersion()` + `reloadSettings()` sẽ tự động làm mới toàn bộ UI kể cả các trang không dùng `liveQuery` lẫn các `liveQuery` cần re-subscribe sang instance `Dexie` mới. Riêng `MockExamRunnerPage.tsx` cần kiểm tra `examNavigationLock` (yêu cầu tạm hoãn/xác nhận trước khi đổi tài khoản hoặc logout khi đang làm bài thi tính giờ).

---

## 4. Kiểm kê `localStorage`, `sessionStorage` & `BroadcastChannel`

### 4.1. `localStorage` (toàn bộ 6 key/prefix — **100% `LOCAL_ONLY`**)

| Key / Prefix | Giá trị lưu trữ | Vị trí mã nguồn | Lý do `LOCAL_ONLY` |
| --- | --- | --- | --- |
| `exam-studio-theme` | `'light' \| 'dark' \| 'system'` | `index.html:18-19`, `src/storage/db.ts:34,127,136,430`, `src/core/utils/theme.ts:1,38,64`, `src/components/ThemeToggle.tsx:5,21,40` | Chống FOUC đồng bộ trước khi React mount; thuộc sở thích màn hình từng thiết bị. |
| `exam-studio-focus-mode` | `'1' \| '0'` | `src/app/AppContext.tsx:45,50,59` | Bố cục ẩn thanh điều hướng phụ thuộc kích thước màn hình (laptop vs điện thoại). |
| `exam-studio-pdf-dim` | `'1' \| '0'` | `src/components/PdfViewer.tsx:66,71,81` | Giảm độ chói PDF phụ thuộc độ sáng/dark mode cục bộ. |
| `exam-studio.sourceViewerSplit.v1` | JSON `{ wide?: number, compact?: number }` (28–72%) | `src/core/engine/sourceViewer.ts:78,612,646,658` | Tỷ lệ chia đôi màn hình theo viewport. Lưu ý `isOpen` luôn bắt đầu `false` (`SourceViewerSplitLayout.tsx:58`). |
| `exam-studio-roadmap-pref:${subjectId}` | JSON `{ mode: 'STANDARD'\|'INTENSIVE', scheduleSource: 'exam_date'\|'custom_days', customDays: number }` | `src/features/roadmap/RoadmapPage.tsx:111-148` | Tùy chọn hiển thị form lập lộ trình cục bộ; `targetExamDate` & `dailyMinutes` đã được persist sang Dexie `roadmapPlans` + `appSettings` để đồng bộ. |
| `exam-studio:mock-opts:${attemptId}` | JSON `{ autoSubmitOnTimeout, optionOrderByQuestion, durationIsEstimated, shuffleQuestions, shuffleOptions }` | `src/features/exams/MockExamPage.tsx:67,83,95`, `src/features/exams/MockExamRunnerPage.tsx:98,126,153` | Tùy chọn hiển thị client-side của phiên thi. Nếu tiếp tục đề `in_progress` trên thiết bị thứ hai, `readAttemptClientOptions()` fallback an toàn (`autoSubmitOnTimeout: true`, thứ tự đáp án chuẩn). *Ghi chú tồn đọng v1.1:* chỉ bị xóa khi hủy đề (`MockExamPage.tsx:685`), chưa tự dọn khi nộp bài hoặc reset — v1.2 có thể bỏ qua hoặc dọn key mồ côi khi logout-wipe. |

- **`sessionStorage`:** Không sử dụng ở bất kỳ đâu trong `src/` hay `index.html`.
- **Key `localStorage` mới dự kiến cho v1.2.0 (tất cả `LOCAL_ONLY`, không chứa secret/token):**
  - `exam-studio:device-id`: UUID định danh thiết bị (8–64 ký tự `[A-Za-z0-9_-]`) để tạo `deviceShort8` và tránh tự ghi đè chéo.
  - `exam-studio:active-namespace`: `'guest'` hoặc `'acct:<sha256_24(userId)>'` để bootstrap cùng namespace ngay trước khi verify `/api/auth/session` xong (chỉ là hash rút gọn 24 hex, không lưu email/PII).

### 4.2. `BroadcastChannel`

| Tên kênh | Payload | Phát / Nhận | Hành vi |
| --- | --- | --- | --- |
| `exam-studio:attempt-closed` | `{ attemptId: string, subjectId: SubjectId }` | Phát: `MockExamRunnerPage.tsx:813-814`; Nhận: `MockExamRunnerPage.tsx:527-541` | Khi một tab nộp/hết giờ đề thi thử, các tab khác đang mở cùng `attemptId` đọc lại Dexie và chuyển sang màn hình kết quả (`FP-036`). Khi mở rộng multi-account trong v1.2, nên đính kèm `namespace` tùy chọn (backward-compatible) để tránh tab đã đổi tài khoản nhầm sự kiện, mặc dù tra cứu `db.examAttempts.get(attemptId)` trên DB riêng của namespace đã cô lập dữ liệu. |

---

## 5. Phân tích Backup/Import/Export v1, `REG-012`, `REG-013` & Quota

### 5.1. Backup/Import/Export v1 (`src/storage/backup.ts`)
- Envelope: `{ format: 'exam-studio-backup', schemaVersion: 1, appVersion: '1.0.0', exportedAt, scope: 'all' | 'single_subject', subjectId, layoutPreferences?, tables }`.
- `tables` chứa 12 bảng học tập/cài đặt đầy đủ và `customPdfsMeta` (tuyệt đối không nhúng `Blob`; cảnh báo người dùng nạp lại PDF khi thiếu qua `missingCustomPdfs`, `backup.ts:407-411,801-811`).
- Fail-closed khi `schemaVersion > 1` (`FUTURE_SCHEMA_VERSION`, `backup.ts:217-222`) và khi kích thước JSON UTF-8 > `10 MiB` (`PAYLOAD_TOO_LARGE`, `backup.ts:26,47-55`).
- `importBackup` gọi `BackupPayloadV1Schema.parse(data)` (`backup.ts:628`). **Tương thích v1.2:** trong Zod v4, `z.object(...)` mặc định strip unknown keys — do đó nếu giữ `BackupPayloadV1Schema` ở `schemaVersion: 1`, các field sync additive tùy chọn sẽ bị strip sạch khi export/import JSON v1 mà không bao giờ làm vỡ bản sao lưu v1.1.0; đồng thời cần cập nhật `BackupPayloadV1` giữ lại các optional additive sync fields (tương thích ngược hoàn toàn vì đều `.optional()`) để export-rồi-import không mất lịch sử `reviewLog` / `fieldClocks` / `removedTaskIds`.
- **Cạnh biên `importBackup(..., 'replace')`:** dòng `680` và `695` xóa toàn bộ `readingProgress` kể cả hàng có `isCustomPdf === true`, trong khi `customPdfs` binary vẫn được giữ lại. Khi chạy qua DBCore sync middleware, mọi thao tác xóa trên `isCustomPdf === true` phải được lọc bỏ khỏi `_syncOutbox`.

### 5.2. Xử lý `answerContractVersion` (`REG-013`)
- `detectAnswerContractStaleness()` (`src/core/engine/grading.ts:526-558`) so sánh `saved.answerContractVersion !== question.answerContractVersion`.
- Khi người dùng đổi lựa chọn hoặc retry câu có `answerContractVersion` cũ (`PracticePage.tsx:2330-2342,2622-2633`), câu trả lời cũ được lưu trữ bất biến vào `draft.legacyAnswers[]`.
- Khi merge 2 bản draft (`backup.ts:474-507`), draft có `answerContractVersion` cao hơn **luôn** làm bản chính (không bao giờ hạ cấp `answerContractVersion`), và `legacyAnswers` được union + dedup theo `previousContractVersion|selectedOptionIds|archivedAt`.
- Với đề thi thử đã đóng, `buildReportFromSnapshot()` (`src/core/engine/mockExam.ts:745-850`) dựng lại báo cáo từ `attempt.snapshot` đóng băng thay vì chấm lại âm thầm theo key mới, chỉ gắn cờ `staleContractQuestionIds`.

### 5.3. Optimistic Lock đề thi thử (`REG-012`)
- `createExamAttemptRecord()` (`src/core/engine/mockExam.ts:486-516`) khởi tạo `revision: 1`, `mistakesSynced: false`, `deadlineAt = nowMs + durationMinutes * 60_000`.
- Mọi thay đổi trong `MockExamRunnerPage.tsx:633-706` đi qua promise chain `writeQueueRef` và `saveExamAttemptAtomic(toPersist, expectedRev)`.
- Trong môi trường đa thiết bị offline, `revision` cục bộ có thể tăng song song (ví dụ cả MacBook và iPhone đều từ `revision = 12` lên `revision = 13` rồi cùng nộp bài) -> xử lý bằng luật bất biến & clone `--conflict-<deviceShort8>` tại `docs/v1.2/SYNC-CONFLICT-POLICY.md`.

### 5.4. Giới hạn quota trình duyệt & Private mode
- `checkStorageHealth()` (`src/storage/db.ts:491-581`) kiểm tra `typeof indexedDB === 'undefined'`, thử `database.open()`, gọi `navigator.storage.estimate()` (cảnh báo khi `usage / quota >= 0.85`, `db.ts:35,544-551`) và `navigator.storage.persisted()`.
- Tất cả trang viết Dexie đều bọc `try/catch` hoặc `.catch(() => undefined)` để degradation an toàn khi Safari Private / Firefox Strict / hết quota chặn IndexedDB.
- Với v1.2, thêm 5 store nội bộ sync (`_syncOutbox`, `_syncMeta`, `_syncTombstones`, `_syncConflicts`, `_migrationJournal`) + `practiceAttempts` chỉ tăng < 1–3 MB nên gần như không ảnh hưởng ngưỡng 85% quota (nguồn chiếm dung lượng chính vẫn là `customPdfs`).

---

## 6. Bảng phân loại đồng bộ dữ liệu (v1.2.0)

| Store / Dữ liệu | Wire `entityType` | Phân loại | Chi tiết đồng bộ / loại trừ |
| --- | --- | --- | --- |
| `appSettings` | `app_settings` | **`PARTIAL_SYNC`** | **Sync:** `examDates`, `dailyMinutes`, `fieldClocks`, `updatedAt`. **Local-only:** `theme`, `fontSize`, `compactMode`, `lastVisitedRoute`, `lastSubjectId`, `schemaNoticeDismissed`. |
| `questionProgress` | `question_progress` | **`CLOUD_SYNC`** | Sync toàn bộ + optional additive `legacyAttemptCount`, `legacyCorrectCount`, `legacyWrongCount`, `recentAttemptIds`. |
| `practiceAttempts` *(mới v2)* | `practice_attempt` | **`CLOUD_SYNC`** | Nhật ký sự kiện làm bài append-only bất biến giúp đối soát bộ đếm `questionProgress` không mất/lặp khi học offline 2 máy. |
| `questionDrafts` | `question_draft` | **`CLOUD_SYNC`** | Sync toàn bộ (`selectedOptionIds`, `scratchpad`, `revealedHintLevel`, `collapsedHintLevels`, `lastVerdict`, `previousCheck`, `answerContractVersion`, `legacyAnswers`). Draft xung đột giữ trong `_syncConflicts`. |
| `practiceSessions` | `practice_session` | **`CLOUD_SYNC`** | Sync `practice-active-${subjectId}` (tối đa 3 bản ghi — 1/môn) để tiếp tục đúng vị trí lọc câu trên máy khác. |
| `examAttempts` | `exam_attempt` | **`CLOUD_SYNC`** | Sync cả `in_progress` lẫn `submitted`/`expired`. Bản ghi đã đóng là **bất biến** (`snapshot` đóng băng). |
| `mistakes` | `mistake` | **`CLOUD_SYNC`** | Sync toàn bộ + optional additive `legacyWrongBaseline`, `statusHlc`, `noteHlc`. |
| `bookmarks` | `bookmark` | **`CLOUD_SYNC`** | Sync toàn bộ; xóa phát sinh tombstone 180 ngày chống hồi sinh. |
| `lessonProgress` | `lesson_progress` | **`CLOUD_SYNC`** | Sync toàn bộ + optional additive `completionStateHlc` cho toggle check/uncheck. |
| `flashcardProgress` | `flashcard_progress` | **`CLOUD_SYNC`** | Sync toàn bộ + optional additive `reviewLog` (tối đa 30 entry) và `legacyReviewBaseline` để replay SM-2. |
| `roadmapPlans` | `roadmap_plan` | **`CLOUD_SYNC`** | Sync toàn bộ + optional additive `completedTaskClocks`, `removedTaskIds`, `scheduleHlc`. |
| `readingProgress` | `reading_progress` | **`PARTIAL_SYNC`** | **Chỉ sync** khi `isCustomPdf === false` (139–141 học liệu chuẩn). **Loại trừ:** mọi hàng `isCustomPdf === true` và trường `zoomPercent`. Thêm optional `pageBookmarkClocks`, `removedPageBookmarkKeys`. |
| `issueReports` | `issue_report` | **`CLOUD_SYNC`** | Sync toàn bộ để xem/export/xóa báo lỗi thống nhất đa thiết bị. |
| `customPdfs` | *(không có — CẤM)* | **`LOCAL_ONLY`** | Chứa binary PDF `Blob` (`localOnly: true`). Tuyệt đối không có trong `SYNC_ENTITY_TYPES` và không bao giờ rời trình duyệt. |
| 6 key/prefix `localStorage` | *(không có)* | **`LOCAL_ONLY`** | Theme anti-FOUC, focus mode, PDF dim, split layout, roadmap UI pref, mock client shuffle opts. |
| Analytics & Readiness & Roadmap DAG | *(không có)* | **`DERIVED`** | Tính thuần túy runtime từ subject pack + Dexie bởi `analytics.ts`, `roadmap.ts`, `flashcards.ts`, `grading.ts`, `mockExam.ts`. Không lưu DB, không sync. |
| `_syncOutbox`, `_syncMeta`, `_syncTombstones`, `_syncConflicts`, `_migrationJournal` | *(không có)* | **`LOCAL_ONLY`** | Trạng thái kỹ thuật nội bộ của sync engine trên từng trình duyệt/namespace. |

---

## 7. Ước lượng kích thước bản ghi & tổng dung lượng mỗi người dùng

Đo trực tiếp từ cấu trúc JSON thực tế của `public/packs/` (ví dụ `it3180-exam-20252-review197` với 197 câu hỏi serialized UTF-8 = **66,366 bytes ≈ 64.8 KiB** kể cả `perQuestion` đầy đủ; một đề 40–50 câu chuẩn ≈ **15–19 KiB**).

| Entity | Kích thước TB / record | Sinh viên ôn thi tích cực (số bản ghi) | Dung lượng Active | Power user (số bản ghi) | Dung lượng Power |
| --- | ---: | ---: | ---: | ---: | ---: |
| `app_settings` | ~380 B | 1 | 0.4 KB | 1 | 0.4 KB |
| `question_progress` | ~420 B | 650 | 273 KB | 1,607 | 675 KB |
| `practice_attempt` *(nén/giữ gần nhất)* | ~310 B | 900 | 279 KB | 3,500 | 1,085 KB |
| `question_draft` | ~520 B | 400 | 208 KB | 1,607 | 836 KB |
| `practice_session` | ~12 KB (max 25 KB cho 1,003 câu `it3180`) | 3 | 36 KB | 3 | 42 KB |
| `exam_attempt` (đề 40–60 câu; max 197 câu = 65 KB) | ~18 KB TB | 12 | 216 KB | 45 | 860 KB |
| `mistake` | ~750 B | 160 | 120 KB | 450 | 338 KB |
| `bookmark` | ~280 B | 80 | 22 KB | 300 | 84 KB |
| `lesson_progress` | ~260 B | 32 | 8 KB | 44 | 11 KB |
| `flashcard_progress` (kèm `reviewLog` ≤ 30) | ~680 B | 180 | 122 KB | 245 | 167 KB |
| `roadmap_plan` | ~450 B | 3 | 1.4 KB | 3 | 2 KB |
| `reading_progress` (`isCustomPdf = false`) | ~360 B | 25 | 9 KB | 139 | 50 KB |
| `issue_report` | ~420 B | 3 | 1.3 KB | 25 | 11 KB |
| **Tổng payload JSON logic** | — | **~2,449** | **~1.29 MB** | **~7,969** | **~4.16 MB** |
| **Tổng dung lượng D1 (kèm index + SQLite overhead ~1.45×)** | — | — | **~1.88 MB** | — | **~6.03 MB** |

- **Kiểm tra giới hạn hợp đồng:** Bản ghi đơn lớn nhất (`it3180-exam-20252-review197` 197 câu ≈ 65 KB; trường hợp cực đoan multi-choice 4 đáp án/câu ≈ 75 KB) nhỏ hơn giới hạn **`MAX_SINGLE_RECORD_BYTES = 256 KiB`** hơn **3.4×**.
- **Gợi ý tối ưu `practice_attempt`:** Đặt giới hạn retention/compaction nhẹ phía client hoặc server (ví dụ giữ tối đa 100 event gần nhất mỗi câu hoặc sau khi đã hội tụ vào `legacyAttemptCount`/`legacyCorrectCount`/`legacyWrongCount` của `question_progress` trên 90 ngày) để tổng dung lượng power user luôn ở mức ~1.5–4.2 MB/tài khoản (và tránh bloat D1 500 MB Free Tier).

---

## 8. Các cạnh biên tương thích ngược từ v1.1.0

1. **DB `exam_studio_v1` đã tồn tại ở version 1:** Người dùng nâng cấp từ v1.1.0 sẽ tiếp tục mở `exam_studio_v1` ở chế độ guest; nâng cấp lên `DB_SCHEMA_VERSION = 2` chỉ được **thêm mới** các store phụ trợ (không đổi primary key, không xóa store/index cũ).
2. **Bản ghi cũ thiếu metadata sync:** Mọi record tạo ở v1.1.0 không có `fieldClocks`, `legacyAttemptCount`, `recentAttemptIds`, `legacyWrongBaseline`, `statusHlc`, `noteHlc`, `completionStateHlc`, `reviewLog`, `legacyReviewBaseline`, `completedTaskClocks`, `removedTaskIds`, `scheduleHlc`, `pageBookmarkClocks`, `removedPageBookmarkKeys`. Tất cả schema trong `shared/sync-contract.ts` và merge resolver **phải** coi các trường này là tùy chọn và khởi tạo baseline hợp lý từ bộ đếm v1.1.0 hiện có.
3. **File backup JSON v1.1.0:** Vẫn hợp lệ 100% khi import vào v1.2.0 (`schemaVersion: 1`). Khi import vào tài khoản đang đăng nhập Google, mọi bản ghi ghi/xóa phải đi vào `_syncOutbox` để đồng bộ lên cloud (trừ `customPdfs` và `readingProgress` có `isCustomPdf === true`).
4. **Dấu tiếng Việt & chuẩn Unicode:** Mọi ID đã được chuẩn hóa ASCII lowercase (`^[a-z0-9][a-z0-9-]*$`); ghi chú (`scratchpad`, `personalNote`, `bookmark.note`, `issueReports.description`) giữ nguyên UTF-8 (có thể chứa tiếng Việt NFC và công thức LaTeX `$...$`). Đo kích thước bản ghi **bắt buộc** tính theo **UTF-8 bytes** (`TextEncoder`), không dùng `string.length`.
5. **Điểm ghi cũ tạo object literal không spread `...existing`:** Cần cập nhật ở Wave S3 (`LessonDetailPage.tsx`, `KnowledgePage.tsx`, `PracticePage.tsx`, `OriginalExamDetailPage.tsx`, `MockExamRunnerPage.tsx`, `FlashcardsPage.tsx`, `RoadmapPage.tsx`, `MaterialViewerPage.tsx`) hoặc bảo toàn additive sync metadata bên trong tầng storage middleware trước khi ghi `put` xuống Dexie.
6. **`BookmarksPage.tsx` Undo toast ghi `updatedAt` cũ:** Bắt buộc minted HLC từ `tickHlc()` tại thời điểm `put` đi qua DBCore middleware, tuyệt đối không lấy `record.updatedAt` làm clock causal.
7. **Khác biệt thứ tự `mistakes.history`:** `PracticePage.tsx:2460` lưu cũ -> mới (`.slice(-30)`), còn `OriginalExamDetailPage.tsx:560` và `db.ts:224-226` lưu mới -> cũ (`.slice(0, 30)`). Merge resolver v1.2 luôn chuẩn hóa dedup theo `attemptKey`, sắp giảm dần theo `timestamp` (mới -> cũ) rồi tie-break theo `attemptKey` và giữ tối đa 30 phần tử.
