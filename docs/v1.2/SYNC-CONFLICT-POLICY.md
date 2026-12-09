# Sync Conflict Resolution Policy — Exam Studio v1.2.0

- **Ngày ban hành:** 2026-12-09
- **Nguyên tắc tối thượng:**
  1. **KHÔNG** blanket Last-Write-Wins (LWW) theo `Date.now()` của thiết bị.
  2. **KHÔNG** thay thế toàn bộ database bằng một snapshot mới hơn.
  3. **Mọi hàm merge phải thỏa tính chất hội tụ tất định (Commutative, Associative, Idempotent — CRDT/semilattice hoặc total-order theo HLC)** để hai thiết bị nhận bản ghi theo bất kỳ thứ tự nào cũng hội tụ về **đúng một trạng thái giống hệt nhau**.
  4. **Không bao giờ im lặng làm mất** bài thi thử đã nộp, nháp đang gõ chưa đồng bộ, ghi chú học tập khác nhau, hay lượt ôn flashcard/câu hỏi thực hiện offline.

---

## 1. Nền tảng sắp thứ tự nhân quả: HLC & Chống lệch đồng hồ thiết bị

Định nghĩa & cài đặt thuần tại `shared/sync-contract.ts`:
- **Định dạng cố định 27 ký tự ASCII:** `<13-digit-zero-padded-ms>:<4-digit-base36-counter>:<deviceShort8>` (regex `/^\d{13}:[0-9a-z]{4}:[0-9a-z]{8}$/`).
- **So sánh:** `compareHlc(a, b)` so sánh code-unit ASCII/UTF-16 (`a < b ? -1 : a > b ? 1 : 0`), khớp hoàn toàn với collation `BINARY` trong SQLite/D1. Tuyệt đối **không** dùng `localeCompare`.
- **Neo lệch đồng hồ với server (`serverClockOffsetMs`):**
  - Mọi phản hồi `/api/auth/session`, `/api/sync/bootstrap`, `/api/sync/push`, `/api/sync/pull` đều trả `serverTimeMs`.
  - Client cập nhật `serverClockOffsetMs = serverTimeMs - Date.now()` (làm mượt hoặc lấy giá trị đo RTT thấp nhất gần nhất) vào `_syncMeta`.
  - Khi ghi local/xóa, middleware tính `adjustedNowMs = Date.now() + serverClockOffsetMs` rồi gọi `tickHlc(lastHlc, adjustedNowMs, deviceShort8)`.
  - Khi nhận bản ghi remote, sync engine gọi `receiveHlc(lastHlc, remote.hlc, adjustedNowMs, deviceShort8)` để bảo đảm mọi thao tác tiếp theo có HLC **lớn hơn hẳn** bản ghi vừa thấy.
  - Phía server từ chối (`status: 'rejected'`, `errorCode: 'INVALID_REQUEST'`) bất kỳ mutation nào có `parsedHlc.ms > serverTimeMs + MAX_CLOCK_DRIFT_FUTURE_MS` (`+5 phút`) — ngăn một chiếc điện thoại chỉnh sai đồng hồ sang năm 2030 chiếm quyền thắng mọi xung đột vĩnh viễn! Khi nhận lỗi drift này, client đồng bộ lại `serverClockOffsetMs` từ `response.serverTimeMs`, reset phần physical `ms` cho outbox đang chờ (tạo `idempotencyKey` mới), và đẩy lại.
- **Lớp chặn phát hiện xung đột (OCC phía server):**
  - Client gửi `baseServerRev` (bằng `server_rev` gần nhất client đã pull/apply cho `(entityType, entityKey)`, hoặc `0` nếu tạo mới).
  - Nếu server chưa có dòng nào cho `(user_id, entity_type, entity_key)` -> `applied` (gán `newRev = ++current_rev`).
  - Nếu server đã có dòng và `row.server_rev === mutation.baseServerRev` (và không vi phạm bất biến `is_immutable = 1`) -> `applied`.
  - Nếu server đã có dòng và `row.server_rev !== mutation.baseServerRev` (hoặc `row.is_immutable === 1`) -> server trả `status: 'conflict'` kèm **đầy đủ `serverRecord`** (không sửa D1).
  - Client chạy hàm `resolveEntityConflict(entityType, localPending, serverRecord, context)` **thuần, tất định**, ghi kết quả xuống IndexedDB (với `suppressSyncOutbox = true`), và:
    - Nếu kết quả merge giống hệt `serverRecord` -> xóa mục khỏi `_syncOutbox` (không tốn thêm lượt push).
    - Nếu kết quả merge khác `serverRecord` -> cập nhật `_syncOutbox` với payload đã merge, `baseServerRev = serverRecord.serverRev`, `hlc = receiveHlc(local.hlc, serverRecord.hlc, adjustedNowMs, deviceShort8)`, và `idempotencyKey` mới, đẩy lại ở lượt retry (tối đa 5 vòng chống livelock).
- **Helper ghép ghi chú an toàn `combineDistinctNotes(primary, secondary, maxLen)`:** Tái sử dụng logic từ `src/storage/backup.ts:440-448`: trim, nếu một bên rỗng lấy bên kia; nếu giống nhau hoặc một bên đã chứa nguyên văn bên kia lấy chuỗi dài hơn; nếu cả hai khác nhau rõ rệt thì nối `${primary}\n\n${secondary}` (cắt an toàn ở `maxLen` UTF-16/schema bound). Để đảm bảo tính giao hoán, `primary` là bản có HLC lớn hơn (`compareHlc >= 0`).

---

## 2. Bảng tóm tắt chính sách cho toàn bộ 13 Entity Types

| # | `entityType` | Khóa (`entityKey`) | Xóa / Tombstone? | Chiến lược hợp nhất chính |
| --- | --- | --- | --- | --- |
| 1 | `app_settings` | `singleton` | Không (chỉ upsert) | Per-field HLC LWW cho đúng 6 trường (`examDates.*`, `dailyMinutes.*`); giữ nguyên 6 trường local-only. |
| 2 | `practice_attempt` | `pa-<uuid>` | Không (append-only, trừ subject/full reset) | Bất biến (set-union theo `attemptEventId`); trùng khóa là no-op. |
| 3 | `question_progress` | `${subjectId}:${questionId}` | Chỉ khi subject/full reset (tombstone HLC) | Baseline + union sự kiện `practice_attempt` (`recentAttemptIds`) + max `answerContractVersion` + trạng thái gần nhất theo HLC. |
| 4 | `question_draft` | `${subjectId}:${questionId}` | Có (`bulkDelete` đề gốc / reset) | Không bao giờ hạ `answerContractVersion` (`REG-013`). **Không ghi đè âm thầm** nháp đang có sửa đổi chưa sync khác lựa chọn -> giữ bản remote vào `_syncConflicts` + nối distinct `scratchpad`. |
| 5 | `practice_session` | `practice-active-${subjectId}` | Có (reset session) | Total-order HLC register (bản tương tác mới hơn theo HLC thắng); delete vs upsert phân định bằng HLC. |
| 6 | `exam_attempt` | `att-${subjectId}-${uuid}` | Chỉ khi `in_progress` bị hủy (hoặc reset) | `submitted` / `expired` **bất biến tuyệt đối** cả server lẫn client. Hai máy cùng nộp offline với đáp án khác nhau -> server giữ bản đến trước, client **clone** bản còn lại thành `${attemptId}--conflict-${deviceShort8}`. |
| 7 | `mistake` | `${subjectId}:${questionId}` | Chỉ khi subject/full reset | History union + dedup theo `attemptKey` (sắp mới → cũ, tối đa 30), tính lại `wrongCount`, `statusHlc` cho `reviewStatus`, `combineDistinctNotes` cho `personalNote`. |
| 8 | `bookmark` | `${subjectId}:${questionId}` | **Có** (tombstone 180 ngày) | Add/Remove Wins theo HLC (tombstone thắng upsert cũ hơn; upsert mới hơn — kể cả Undo toast vì minted HLC mới — hồi sinh sạch); cùng sống thì `min(createdAt)` + `combineDistinctNotes(note)`. |
| 9 | `lesson_progress` | `${subjectId}:${lessonId}` | Chỉ khi subject/full reset | `min(openedAt)`, `max(lastViewedAt)`, `max(scrollPosition)` theo view mới nhất; `completedAt` (check/uncheck) phân định riêng bởi `completionStateHlc`. |
| 10 | `flashcard_progress` | `${subjectId}:${flashcardId}` | Chỉ khi subject/full reset | Union `reviewLog` theo `reviewId` (tối đa 30 entry gần nhất), sắp tăng dần `(hlc, reviewId)`, **replay tất định** qua hàm `rateFlashcard()` SM-2 từ baseline. |
| 11 | `roadmap_plan` | `${subjectId}` | Chỉ khi subject/full reset | `startDate`/`targetExamDate`/`dailyMinutes` theo `scheduleHlc`; `completedTaskIds` dùng Observed-Remove Map (`completedTaskClocks` vs `removedTaskIds` theo HLC từng `taskId`). |
| 12 | `reading_progress` | `${subjectId}:${materialId}` (`isCustomPdf=false`) | Chỉ khi subject/full reset | `lastPage` theo HLC mới hơn, `totalPages` ưu tiên non-null mới nhất; `pageBookmarks` dùng OR-Map theo key `${page}` (`pageBookmarkClocks` vs `removedPageBookmarkKeys`); giữ nguyên `zoomPercent` cục bộ. |
| 13 | `issue_report` | `rep-${uuid}` | Có (xóa báo lỗi) | Trạng thái tăng đơn điệu `open < exported < resolved`; `description`/`suggestedFix` theo HLC + không xóa mất `suggestedFix`; delete vs upsert theo HLC. |

---

## 3. Chi tiết quy tắc xử lý từng Entity

### 3.1. `app_settings` (`PARTIAL_SYNC`, `subjectId = null`, `entityKey = 'singleton'`)
- Chỉ các trường `examDates.{it3190,it3180,it3120}` và `dailyMinutes.{it3190,it3180,it3120}` đi lên server.
- Với từng môn `s ∈ {it3190, it3180, it3120}`:
  - So sánh `local.fieldClocks.examDates[s]` với `remote.fieldClocks.examDates[s]` bằng `compareHlc`. Bên lớn hơn thắng giá trị `examDates[s]` và giữ clock đó (nếu một bên thiếu clock, coi là nhỏ hơn bên có clock; nếu cả hai thiếu, fallback về record `hlc`).
  - Tương tự độc lập cho `dailyMinutes[s]`.
- Khi ghi kết quả xuống IndexedDB, **bắt buộc** giữ nguyên 6 trường cục bộ hiện có trên thiết bị (`theme`, `fontSize`, `compactMode`, `lastVisitedRoute`, `lastSubjectId`, `schemaNoticeDismissed`).
- **Tình huống reset 1 môn:** `resetSubjectData('it3190')` (`db.ts:369-375`) chỉ bump `fieldClocks.examDates.it3190` và `fieldClocks.dailyMinutes.it3190`. Thay đổi ngày thi `it3180` trên iPhone vẫn được bảo toàn 100%.

### 3.2. `practice_attempt` (`CLOUD_SYNC`, append-only)
- Phát sinh mỗi khi người dùng chấm 1 câu ở `PracticePage` (`source: 'practice'`), `OriginalExamDetailPage` (`source: 'original_exam'`), `LessonDetailPage` self-check (`source: 'lesson_self_check'`), hoặc khi đóng `MockExamRunnerPage` (`source: 'mock_exam'`, `attemptEventId = pa-mock-${attemptId.slice(-16)}-${questionId}` tất định).
- Server gắn `is_immutable = 1` cho `practice_attempt` (cho phép `op: 'delete'` **chỉ** khi người dùng thực thi reset môn hoặc reset toàn bộ; mọi `upsert` sửa payload trên khóa đã tồn tại đều bị server trả `conflict` giữ nguyên bản gốc).
- Khi merge client: set-union theo `attemptEventId`. Bản ghi đã tồn tại thì bỏ qua.

### 3.3. `question_progress` (`CLOUD_SYNC`, đối soát bộ đếm chính xác)
- **Mục tiêu:** Nếu MacBook và iPhone cùng bắt đầu ở trạng thái v1.1.0 `attemptCount = 5` (3 đúng, 2 sai), rồi offline MacBook làm thêm 2 lượt (`pa-1` đúng, `pa-2` sai) và iPhone làm thêm 1 lượt (`pa-3` đúng), kết quả sau đồng bộ **phải** là `attemptCount = 8` (5 đúng, 3 sai) — không được là `7` (LWW) hay `13` (cộng thô).
- **Quy tắc merge `(local, remote)`:**
  1. `legacyAttemptCount = Math.max(base(local).attempt, base(remote).attempt)` (tương tự cho `legacyCorrectCount`, `legacyWrongCount`), trong đó nếu bản ghi legacy chưa có `legacyAttemptCount`, `base = { attempt: r.attemptCount, correct: r.correctCount, wrong: r.wrongCount }`.
  2. `recentAttemptIds`: union `local.recentAttemptIds`, `remote.recentAttemptIds`, và mọi `attemptEventId` cục bộ trong `practiceAttempts` cho `(subjectId, questionId)` có `hlc` sau mốc tombstone reset gần nhất. Nếu vượt `MAX_RECENT_ATTEMPT_IDS = 100`, gộp các event cũ nhất (sắp theo `(hlc, attemptEventId)`) vào `legacy*Count` trước khi cắt giữ 100 ID mới nhất. *(Trong phiên bản đầu đơn giản, các counter lấy `Math.max(local.attemptCount, remote.attemptCount, legacyAttemptCount + uniqueTrackedEvents.length)` và tương tự cho `correctCount` / `wrongCount`, đảm bảo không bao giờ giảm bộ đếm sau khi làm bài và tuyệt đối không cộng đúp event đã có trong `recentAttemptIds`.)*
  3. **Bảo vệ `REG-013`:** Nếu `local.answerContractVersion !== remote.answerContractVersion`, chọn `lastSelectedOptionIds`, `lastVerdict`, `lastVerificationStatus`, `answerContractVersion`, `contentVersion` từ bản có `answerContractVersion` **cao hơn**. Nếu bằng nhau, chọn từ bản có `hlc` cao hơn (tie-break theo `lastAttemptAt`).
  4. `firstAttemptAt = Math.min(local.firstAttemptAt, remote.firstAttemptAt)` (bỏ qua giá trị `0` bất thường).
  5. `lastAttemptAt = Math.max(local.lastAttemptAt, remote.lastAttemptAt)`, `updatedAt = Math.max(local.updatedAt, remote.updatedAt)`.
  6. **Tương tác với Reset môn (tombstone):** Nếu có tombstone xóa `question_progress` ở `tombstoneHlc > other.hlc`, tombstone thắng (bản ghi bị xóa sạch). Nếu thiết bị khác làm câu đó **sau** mốc reset (`event.hlc > tombstoneHlc`), bản ghi bắt đầu mới từ các event sau reset.

### 3.4. `question_draft` (`CLOUD_SYNC`, bảo toàn active draft — không ghi đè âm thầm)
- Trường hợp 1 — **Không có sửa đổi local chưa sync** (không có entry cho key trong `_syncOutbox`): áp dụng trực tiếp bản remote (trừ khi remote có `answerContractVersion < local.answerContractVersion` thì giữ local và re-enqueue).
- Trường hợp 2 — **Có sửa đổi local chưa sync** (trùng key trong `_syncOutbox` hoặc nhận `status: 'conflict'`):
  - **Khác `answerContractVersion` (`REG-013`):** Bản có `answerContractVersion` cao hơn luôn thắng làm draft hiện hành; câu trả lời của bản thấp hơn được đưa vào `legacyAnswers[]` (dedup theo `${previousContractVersion}|${selectedOptionIds.join(',')}|${archivedAt}`).
  - **Cùng `answerContractVersion`:**
    - Nếu `selectedOptionIds` giống nhau (sau khi sort): tự động merge không cần làm phiền người dùng — `scratchpad = combineDistinctNotes(primary.scratchpad, secondary.scratchpad, 32000)`, `revealedHintLevel = Math.max(local, remote)`, `collapsedHintLevels = intersection` (ưu tiên không ẩn gợi ý user vừa mở trên 1 máy), `lastVerdict` / `previousCheck` lấy từ bản có `hlc` mới hơn.
    - Nếu `selectedOptionIds` **khác nhau** (cả hai máy đều chọn đáp án khác nhau khi offline):
      - **KHÔNG** ghi đè âm thầm nháp local đang làm dở của thiết bị hiện tại!
      - Giữ nguyên `selectedOptionIds` cục bộ làm bản đang hiển thị; vẫn union `legacyAnswers` và nâng `revealedHintLevel = Math.max(...)`.
      - Ghi đầy đủ bản `remote` vào bảng cục bộ **`_syncConflicts`** (`conflictId = draft:${entityKey}:${remote.serverRev}`, `entityType: 'question_draft'`, `status: 'open'`, `localSnapshot`, `remoteSnapshot`, `remoteServerRev`, `remoteHlc`).
      - Hiển thị badge/banner nhỏ có thể thu gọn trong `QuestionCard` / `SettingsPage` ("Có bản nháp khác từ thiết bị khác") với 2 nút: **Giữ bản trên máy này** (đẩy đè lên với `baseServerRev = remote.serverRev` và đóng conflict) hoặc **Dùng bản từ đám mây** (nạp `remoteSnapshot`, vẫn đề xuất nối distinct `scratchpad`, xóa outbox, đóng conflict).
- **Delete (`OriginalExamDetailPage.tsx:757` `bulkDelete`) vs Upsert:**
  - Nếu người dùng không có sửa đổi local chưa sync sau delete (`remoteTombstone.hlc > local.hlc`) -> xóa draft cục bộ.
  - Nếu draft local có `scratchpad` không rỗng hoặc chọn đáp án mới **sau** delete (`localPending.hlc > remoteTombstone.hlc`) -> local upsert thắng, hồi sinh draft.
  - Nếu draft local đang chỉnh sửa chưa sync (`localPending.hlc < remoteTombstone.hlc`) nhưng chứa `scratchpad` khác rỗng -> xóa khỏi active hay giữ conflict? **An toàn hơn:** lưu `localPending` vào `_syncConflicts` (`kind: 'deleted_remotely'`) trước khi áp dụng xóa để không làm mất ghi chú nháp của sinh viên!

### 3.5. `practice_session` (`CLOUD_SYNC`, `practice-active-${subjectId}`)
- Chỉ có tối đa 3 bản ghi toàn hệ thống (1/môn). Dữ liệu mang tính ngữ cảnh phiên lọc hiện tại (không chứa điểm số hay lịch sử).
- Merge theo **total-order HLC**: bản nào (upsert hoặc delete) có `compareHlc` lớn hơn thắng.
- Tối ưu nhiễu: vì `PracticePage.tsx:2077` ghi sau mỗi `220ms` chuyển câu, outbox coalesce chỉ giữ trạng thái mới nhất trong cửa sổ debounce 5 giây.

### 3.6. `exam_attempt` (`CLOUD_SYNC`, bất biến snapshot sau khi nộp)
- **Trạng thái đóng (`CLOSED_EXAM_ATTEMPT_STATUSES`):** `'submitted' | 'expired'`.
- **Bảo vệ cấp server (`worker/`):**
  - Khi một `exam_attempt` được chấp nhận với `status ∈ {'submitted', 'expired'}`, server đặt `is_immutable = 1` và kiểm tra payload bắt buộc có `submittedAt` + `snapshot` (đã enforce trong `SyncedExamAttemptPayloadSchema.superRefine`).
  - Mọi `upsert` sau đó lên cùng `attemptId` (kể cả `revision` cao hơn) bị từ chối trả `status: 'conflict'` kèm `serverRecord` bất biến.
  - `op: 'delete'` trên `is_immutable = 1`: **từ chối** theo mặc định trong các thao tác thường (chỉ cho phép xóa khi là lệnh reset môn/toàn bộ có chủ đích — client gửi cờ hoặc xóa tài khoản `DELETE /api/account`; ghi chú: UI hiện tại chỉ cho `MockExamPage.tsx:684` xóa đề `in_progress`, không có nút xóa 1 bài thi đã nộp lẻ!). *Quy ước cụ thể cho `resetSubjectData` / `resetAllData`:* server cho phép `op: 'delete'` trên `exam_attempt` đã đóng **chỉ** khi `op === 'delete'` **và** `baseServerRev === row.server_rev` (xóa toàn bộ có xác nhận; không bao giờ cho phép `upsert` sửa điểm hay hạ trạng thái về `in_progress`). Còn nếu `baseServerRev < row.server_rev`, luôn trả `conflict` để thiết bị không xóa nhầm bài thi vừa được nộp trên máy khác!
- **4 tổ hợp khi merge client `(local, remote)` trên cùng `attemptId`:**
  1. **`local = in_progress`, `remote = in_progress`:**
     - Nếu không giao nhau câu đã trả lời (ví dụ máy A làm câu 1–10, máy B làm câu 11–20): union `answers` theo từng `questionId` (nếu cùng trả lời 1 câu với lựa chọn khác nhau, chọn bản có `revision` cao hơn; nếu hòa `revision`, chọn `compareHlc` lớn hơn), union `flaggedQuestionIds`, lấy `deadlineAt = Math.min(local.deadlineAt, remote.deadlineAt)` (không gia hạn gian lận đồng hồ đếm ngược), `activeQuestionId` từ bản có HLC lớn hơn, `revision = Math.max(local.revision, remote.revision) + 1`.
  2. **`local = in_progress`, `remote = submitted | expired`:**
     - **Bản đã đóng (`remote`) thắng tuyệt đối.**
     - Lưu `remote` vào `examAttempts`. Nếu `MockExamRunnerPage` đang mở `attemptId` đó, `observeClosedExamAttempts` (`liveQuery`) tự động chuyển tab sang màn hình bảng điểm đóng băng kèm thông báo *"Bài thi này đã được nộp từ một thiết bị khác."*
     - Nếu `local` có chứa câu trả lời khác đáng kể với `remote.answers` mà chưa kịp gửi trước khi máy kia nộp, ghi một bản tham chiếu read-only trong `_syncConflicts` (để người dùng thấy lý do, không làm biến đổi điểm chính thức).
  3. **`local = submitted | expired`, `remote = in_progress`:**
     - **Bản đã đóng (`local`) thắng tuyệt đối.** Re-enqueue `local` với `baseServerRev = remote.serverRev` và `revision = Math.max(local.revision, remote.revision) + 1` (không thay đổi `snapshot`, `answers`, `submittedAt`).
  4. **`local = submitted | expired`, `remote = submitted | expired` (Double-offline submission!):**
     - So sánh canonical `answers` (sort keys và sort `selectedOptionIds` từng câu) và `status`:
       - **Giống hệt nhau:** Coi là cùng một bài nộp; giữ `remote` (bản đã commit trên server trước), xóa outbox.
       - **Khác nhau (divergent offline submissions):**
         1. Giữ nguyên **`remote`** dưới khóa gốc `attemptId` (bảo toàn tính bất biến phía server và trên các thiết bị khác).
         2. Tạo bản **clone bất biến** cho `local` bằng helper `buildConflictAttemptId(attemptId, deviceShort8)` → `${attemptId}--conflict-${deviceShort8}`, gắn thêm `conflictOfAttemptId: attemptId`, `conflictDeviceShort: deviceShort8`, thêm hậu tố hiển thị rõ ở `title` (ví dụ ` (Bản nộp song song offline)` — cắt tối đa 240 ký tự).
         3. Lưu cả hai bản vào `examAttempts`; enqueue bản clone dưới `baseServerRev = 0` để đồng bộ lên mọi thiết bị khác.
         4. Ghi 1 thông báo vào `_syncConflicts` (`kind: 'exam_attempt_diverged'`) để người dùng biết có 2 lượt nộp offline tách biệt (không bao giờ xóa mất bài làm của thiết bị thứ hai!).
         5. **Chống nhân đôi `mistakes` & `questionProgress`:** `attemptKey` của bản clone tự động mang `attemptId` mới (`mock:${subjectId}:${cloneId}:${qid}`) nên lịch sử phản ánh đúng bản nộp được tách riêng; nếu giống nhau thì không sinh clone và không cộng lặp.

### 3.7. `mistake` (`CLOUD_SYNC`)
- **History union:** Gom toàn bộ phần tử `local.history` và `remote.history`, dedup theo `attemptKey` (nếu trùng giữ phần tử có `timestamp` nhỏ hơn/ổn định). Sắp giảm dần theo `(timestamp DESC, attemptKey ASC)` (chuẩn hóa sự bất nhất cũ-mới của `PracticePage.tsx:2460` vs mới-cũ của `OriginalExamDetailPage.tsx:560` & `db.ts:224-226`) và giữ tối đa `MAX_MISTAKE_HISTORY = 30`.
- **`wrongCount` & `legacyWrongBaseline`:**
  - `localBase = local.legacyWrongBaseline ?? Math.max(0, local.wrongCount - local.history.length)`
  - `remoteBase = remote.legacyWrongBaseline ?? Math.max(0, remote.wrongCount - remote.history.length)`
  - `overflow = Math.max(0, totalUniqueBeforeSlice - 30)`
  - `legacyWrongBaseline = Math.max(localBase, remoteBase) + overflow` *(lưu ý: chỉ cộng `overflow` của các mục thật sự bị trượt khỏi cửa sổ 30 để bảo đảm idempotent: khi chỉ lưu cửa sổ 30 sau merge, đối với lần merge chuẩn ta đặt `mergedWrongCount = Math.max(local.wrongCount, remote.wrongCount, Math.max(localBase, remoteBase) + totalUniqueBeforeSlice)`, tránh phình lặp `legacyWrongBaseline` nếu merge lại cùng dữ liệu cũ!)*
- **`lastWrongAt` & `lastSelectedOptionIds`:** Lấy `lastWrongAt = Math.max(local.lastWrongAt, remote.lastWrongAt)`; `lastSelectedOptionIds` từ phần tử mới nhất trong `mergedHistory` (fallback sang bản có `lastWrongAt` lớn hơn, tie-break `compareHlc`).
- **`reviewStatus` & `statusHlc`:**
  - So sánh `local.statusHlc ?? localEnvelopeHlc` với `remote.statusHlc ?? remoteEnvelopeHlc` bằng `compareHlc`; bên có `statusHlc` cao hơn thắng `reviewStatus` và giữ `statusHlc`.
  - Ngoại lệ nghiệp vụ bảo vệ ôn thi: nếu máy A vừa **làm sai mới** (`attemptKey` chưa có trong history của máy B) và máy B trước đó đánh dấu `resolved` ở thời điểm HLC nhỏ hơn lần sai mới, `statusHlc` của lần sai mới tự động lớn hơn nên trạng thái trở về `'unresolved'`/`'reviewing'` đúng trực giác.
- **Timestamps tùy chọn:** `lastPracticedCorrectAt = max(defined)`, `lastReattemptedAt = max(defined)`. `selfMarkedResolvedAt`: giữ `max(defined)` khi `merged.reviewStatus === 'resolved'`, ngược lại bỏ thuộc tính (`undefined`).
- **`personalNote`:** `combineDistinctNotes(primary.personalNote, secondary.personalNote, 16000)` với `primary` chọn theo `noteHlc ?? envelopeHlc`.

### 3.8. `bookmark` (`CLOUD_SYNC`, Tombstone 180 ngày)
- Add/Update vs Delete phân định nghiêm ngặt bằng `compareHlc(upsertHlc, tombstoneHlc)`:
  - `tombstoneHlc > upsertHlc` → **xóa** (giữ tombstone, **không hồi sinh**).
  - `upsertHlc > tombstoneHlc` → **tồn tại** (kể cả khi người dùng vừa xóa trên `BookmarksPage.tsx:374` rồi bấm "Hoàn tác" ở dòng `384`, vì DBCore middleware đã mint `upsertHlc = tickHlc(...) > tombstoneHlc` thay vì dùng `snapshot.updatedAt` cũ!).
- Cùng tồn tại (Upsert vs Upsert):
  - `createdAt = Math.min(local.createdAt, remote.createdAt)`
  - `note = combineDistinctNotes(primary.note, secondary.note, 16000)` (với `primary` là bản có HLC lớn hơn)
  - `updatedAt = Math.max(local.updatedAt, remote.updatedAt)`.

### 3.9. `lesson_progress` (`CLOUD_SYNC`, hỗ trợ check & uncheck)
- Đã xác minh trong mã nguồn: **cả** `LessonDetailPage.tsx:265-282` và `KnowledgePage.tsx:339-357` đều cho phép **toggle check và uncheck** (uncheck xóa thuộc tính `completedAt`). Đồng thời `LessonDetailPage.tsx:235-253` cập nhật `lastViewedAt` mỗi lần mở bài.
- Do đó, **tách riêng** việc "mở xem bài" khỏi việc "đánh dấu/bỏ đánh dấu hoàn thành":
  - `openedAt = Math.min(local.openedAt, remote.openedAt)`
  - `lastViewedAt = Math.max(local.lastViewedAt, remote.lastViewedAt)`
  - `scrollPosition`: lấy từ bản có `lastViewedAt` lớn hơn (nếu có; tie-break `compareHlc`).
  - `completedAt` & `completionStateHlc`:
    - Chỉ khi người dùng bấm nút **toggle hoàn thành**, client mới cập nhật `completionStateHlc = tickHlc(...)` (việc chỉ mở đọc bài ở dòng 239 **không** được đụng tới `completionStateHlc`).
    - Khi merge:
      - Nếu ít nhất một bên có `completionStateHlc`: so sánh `compareHlc(local.completionStateHlc, remote.completionStateHlc)` (thiếu coi là nhỏ hơn). Bên thắng quyết định `completedAt` (có giá trị `number` hay `undefined`).
      - Nếu **cả hai** đều là bản legacy v1.1.0 (cùng thiếu `completionStateHlc`): áp dụng add-wins monotonic để không đánh mất bài đã học (`completedAt = min` của các `completedAt` khác `undefined`, hoặc `undefined` nếu cả hai chưa xong).
  - Nhờ tách `completionStateHlc`, tình huống "MacBook đánh dấu xong bài 3, iPhone chỉ mở xem lướt bài 3 lúc offline rồi sync" **không bao giờ** làm mất dấu hoàn thành! Và tình huống "MacBook đánh dấu xong lúc 9h, iPhone chủ động bỏ đánh dấu lúc 10h" **hội tụ chính xác về chưa hoàn thành**!

### 3.10. `flashcard_progress` (`CLOUD_SYNC`, SM-2 deterministic replay)
- Hàm SM-2 `rateFlashcard()` tại `src/core/engine/flashcards.ts:128-219` là **hàm thuần hoàn toàn** phụ thuộc `(card, rating, existing, nowMs)`.
- Mỗi lần người dùng chấm thẻ (`FlashcardsPage.tsx:379-392`), sinh `reviewId = rv-${crypto.randomUUID()}` (16–40 ký tự), ghi entry `{ reviewId, rating, reviewedAt, hlc }` vào `record.reviewLog` (cắt giữ `MAX_FLASHCARD_REVIEW_LOG = 30` phần tử mới nhất; nếu trượt phần tử cũ ra khỏi cửa sổ 30, cộng dồn vào `legacyReviewBaseline = { reviewCount, againCount }`).
- **Quy tắc merge `(local, remote)`:**
  1. Nếu **cả hai** đều có `reviewLog` không rỗng:
     - Union `local.reviewLog` và `remote.reviewLog` theo `reviewId`.
     - Sắp xếp tăng dần tất định theo `(compareHlc(a.hlc, b.hlc), a.reviewId)`.
     - Nếu `local.reviewLog` là tập con của `remote.reviewLog` (không phân nhánh) -> chọn ngay `remote` (giữ nguyên floating state). Ngược lại nếu `remote` là tập con của `local` -> chọn ngay `local`.
     - Nếu thật sự **phân nhánh đồng thời** (cả hai máy đều chấm thẻ khi offline):
       - Tính `baseRecord`: chọn bên có lịch sử trước điểm phân nhánh dài hơn (hoặc khởi tạo mặc định SM-2 `easeFactor = 2.5, intervalDays = 0, streak = 0` khi tổng số review chưa vượt `30` và `legacyReviewBaseline.reviewCount === 0`; khi đã từng cắt > 30 lượt, lấy anchor từ bên có `reviewCount` trước nhánh chung cao hơn cùng `baseReviewCount = Math.max(localBase.reviewCount, remoteBase.reviewCount)`).
       - Lần lượt gọi `rateFlashcard(cardMeta, entry.rating, acc, entry.reviewedAt)` cho từng entry sau anchor theo đúng thứ tự `(hlc, reviewId)` để tạo `easeFactor`, `intervalDays`, `streak`, `lastRating`, `lastReviewedAt`, `nextDueAt`.
       - Cắt `reviewLog` giữ tối đa 30 entry cuối cùng và đảm bảo `reviewCount = Math.max(local.reviewCount, remote.reviewCount, baseReviewCount + mergedUniqueLen)`, `againCount = Math.max(local.againCount, remote.againCount, baseAgainCount + mergedUniqueAgainLen)`.
  2. Nếu chỉ 1 bên có `reviewLog` còn bên kia là bản legacy v1.1.0 (không có `reviewLog`): replay các entry trong `reviewLog` có `reviewedAt > (legacy.lastReviewedAt ?? 0)` (hoặc toàn bộ nếu chưa chạm) lên trên `legacy`.
  3. Nếu **cả hai** đều là bản legacy v1.1.0 (không có `reviewLog`): chọn bên có `reviewCount` lớn hơn; nếu bằng nhau chọn `againCount` lớn hơn (an toàn ôn tập hơn, tránh giãn lịch quá xa khi vừa quên thẻ); nếu vẫn bằng nhau chọn `compareHlc` lớn hơn.

### 3.11. `roadmap_plan` (`CLOUD_SYNC`, `entityKey = subjectId`)
- **Trường lịch học (`startDate`, `targetExamDate`, `dailyMinutes`):** So sánh `local.scheduleHlc ?? localEnvelopeHlc` vs `remote.scheduleHlc ?? remoteEnvelopeHlc`; bên mới hơn thắng nguyên bộ 3 trường lịch (tránh ghép nhầm `startDate` cũ với `targetExamDate` mới).
- **Tập task thủ công (`completedTaskIds`) — Observed-Remove Map (chống hồi sinh):**
  - Hợp nhất `completedTaskClocks[taskId] = maxHlc(local, remote)`.
  - Hợp nhất `removedTaskIds[taskId] = maxHlc(local, remote)` (cắt tỉa các entry quá 180 ngày nếu cần để giữ `<= 1000` entry).
  - Với bản ghi legacy chỉ có `completedTaskIds` không kèm clock, gán clock mặc định bằng `envelopeHlc`.
  - Một `taskId` nằm trong `merged.completedTaskIds` **khi và chỉ khi** `completedTaskClocks[taskId]` tồn tại **và** (`removedTaskIds[taskId]` không tồn tại **hoặc** `compareHlc(completedTaskClocks[taskId], removedTaskIds[taskId]) > 0`).
- **Lưu ý cài đặt Wave S3:** Sửa `RoadmapPage.tsx:374` (hiện đang hardcode `completedTaskIds: []`) để kế thừa `existing.completedTaskIds`, `existing.completedTaskClocks`, `existing.removedTaskIds` khi người dùng chỉ đổi số phút học/ngày thi!

### 3.12. `reading_progress` (`PARTIAL_SYNC`, chỉ `isCustomPdf === false`)
- Hàng có `isCustomPdf === true` **không bao giờ** tham gia sync hay merge cloud.
- **`zoomPercent`:** Bị loại trước khi push (`projectReadingProgressForSync()`), và luôn **giữ nguyên `local.zoomPercent`** khi apply bản remote xuống IndexedDB.
- **`lastPage`:** Chọn từ bản có `compareHlc` lớn hơn (cũng tôn trọng nếu user chủ động lùi lại trang trước để đọc lại slide).
- **`totalPages`:** Nếu cả hai có số dương, lấy từ bản có `compareHlc` lớn hơn; nếu chỉ một bên có, lấy bên khác `null`.
- **`pageBookmarks` — Observed-Remove Map theo key `${page}` (khớp `MaterialViewerPage.tsx:783-831`):**
  - Hợp nhất `pageBookmarkClocks[key] = maxHlc(local, remote)` và `removedPageBookmarkKeys[key] = maxHlc(local, remote)` (hỗ trợ kiểm tra thêm key tương thích `${page}|${label}` nếu phát sinh từ nguồn khác).
  - Bookmark trang `p` tồn tại **khi và chỉ khi** `addClock > removeClock` (hoặc chưa từng xóa).
  - Nếu cả hai máy cùng giữ bookmark cho trang `p` với `label` khác nhau, chọn `label` của bản có `pageBookmarkClocks[key]` lớn hơn (tie-break `compareHlc`), `createdAt = Math.min(local.createdAt, remote.createdAt)`.
  - Sắp xếp tăng dần theo `page`, giới hạn `<= 500` bookmark.

### 3.13. `issue_report` (`CLOUD_SYNC`, `entityKey = rep-${uuid}`)
- Thứ tự tiến trình trạng thái đơn điệu: `open (0) < exported (1) < resolved (2)` → `merged.status = maxRank(local.status, remote.status)` (nhờ đó việc máy B vừa mở xem không kéo ngược báo lỗi đã `exported` trên máy A về lại `open`).
- `createdAt = Math.min(local.createdAt, remote.createdAt)`, `updatedAt = Math.max(local.updatedAt, remote.updatedAt)`.
- `category`, `description`, `questionId`, `lessonId`, `materialId`: lấy từ bản có `compareHlc` lớn hơn (thực tế UI hiện chưa có chức năng sửa nội dung báo lỗi sau khi gửi).
- `suggestedFix`: nếu chỉ một bên có, giữ lại; nếu cả hai khác nhau, dùng `combineDistinctNotes(..., 1000)`.
- Delete (`SettingsPage.tsx:607,635-637`) vs Upsert: so sánh `compareHlc(tombstoneHlc, upsertHlc)`.

---

## 4. Hành vi Reset môn & Reset toàn bộ khi đang đăng nhập

1. **`resetSubjectData(subjectId)` (`src/storage/db.ts:319-381`):**
   - Trong chế độ đã đăng nhập, UI hiển thị rõ: *"Thao tác này sẽ xóa tiến độ môn `ITxxxx` trên thiết bị này **và** đồng bộ lệnh xóa lên tài khoản Google của bạn (các môn khác và PDF cá nhân được giữ nguyên)."*
   - Middleware tạo tombstone (`op: 'delete'`, `hlc` mới) cho toàn bộ bản ghi đồng bộ thuộc `subjectId` vừa bị xóa (ngoại trừ `readingProgress` có `isCustomPdf === true`) và chỉ bump `fieldClocks` cho `examDates[subjectId]` & `dailyMinutes[subjectId]` trong `app_settings`.
2. **`resetAllData()` (`src/storage/db.ts:386-435`):**
   - Xóa cục bộ 12 bảng + `practiceAttempts` (tùy chọn `includeCustomPdfs` chỉ ảnh hưởng cục bộ), phát tombstone cho toàn bộ bản ghi syncable, và thay vì gửi `op: 'delete'` cho `app_settings` singleton (bị cấm bởi `SyncMutationInputSchema`), phát `op: 'upsert'` đặt lại 6 trường shared về mặc định (`examDates: null`, `dailyMinutes: 60`) với `fieldClocks` mới.
3. **`CURSOR_EXPIRED` (HTTP 410) sau > 180 ngày offline:**
   - Client **không** wipe DB cục bộ. Client xóa `bootstrapCursor`, kéo toàn bộ active records mới từ `GET /api/sync/bootstrap`, sau đó:
     - Mọi bản ghi có mặt trên server được merge bằng đúng 13 quy tắc ở Mục 3.
     - Mọi bản ghi chỉ có trên máy cục bộ nhưng **có** trong `_syncOutbox` (chưa từng sync) được giữ lại và đẩy lên server sau bootstrap.
     - Mọi bản ghi chỉ có trên máy cục bộ và **không** nằm trong `_syncOutbox` (tức đã từng sync trước đó > 180 ngày, nay đã vắng bóng trên server và tombstone đã bị dọn) **được xóa cục bộ** (riêng `exam_attempt` đã đóng nếu muốn bảo toàn cực đoan có thể hỏi người dùng hoặc đánh dấu lưu trữ — khuyến nghị áp dụng nhất quán xóa bản đã từng synced nếu server không còn, trừ draft có `scratchpad` chưa đẩy!).
     - Cập nhật `lastPulledRev = snapshotRev` và `minValidRev = response.minValidRev`.
