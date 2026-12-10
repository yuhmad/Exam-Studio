# Baseline Audit — Exam Studio v1.3.0 (IT3100 OOP Expansion)

- **Ngày thực hiện:** `2026-12-10`
- **Thực hiện bởi:** `architecture-engineer`
- **Workspace:** `<WORKTREE_ROOT>`
- **Nhánh Git:** `feature/oop-expansion` (tách từ `main` / tag `v1.2.0`)
- **Commit SHA gốc:** `3dc81438f6a83cec2d1e405b4c95102ece3e0479` (`merge(release): Exam Studio v1.2.0 — Cloud Sync Edition`)
- **Trạng thái working tree ban đầu:** sạch (`0` modified / untracked trước khi tạo tài liệu `docs/v1.3/`)
- **Manifest số liệu máy đọc:** [`docs/v1.3/BASELINE-CONTENT-MANIFEST.json`](./BASELINE-CONTENT-MANIFEST.json)

---

## 1. Tổng quan Baseline Repository v1.2.0

### 1.1. Hạ tầng & Toolchain (`package.json`, `wrangler.jsonc`, `migrations/`)

| Thành phần | Giá trị thực tế tại `3dc8143` | Ghi chú tương thích v1.3.0 |
| --- | --- | --- |
| `package.json` version | `1.2.0` (`type: "module"`, Node `>=22.13.0`) | Nâng lên `1.3.0` ở release checkpoint |
| Runtime frontend | React `19.3.1`, React Router `7.18.7`, Dexie `4.4.7`, Zod `4.6.7`, KaTeX `0.19.1`, `pdfjs-dist` `6.5.438`, `lucide-react` `1.89.0` | Không cần thêm runtime dependency bắt buộc cho IT3100; có thể cân nhắc nhẹ syntax highlight thuần TS/CSS không dependency cho Java |
| Auth & Worker | `oauth4webapi` `3.8.9`, `jose` `6.3.1`, `wrangler` `4.172.0` | Giữ nguyên `$0/month` Cloudflare Free Tier |
| Cloudflare Worker (`wrangler.jsonc`) | Worker `exam-studio`, `main: "./worker/index.ts"`, `assets: { directory: "./dist", binding: "ASSETS", not_found_handling: "none" }` | Không phụ thuộc danh sách môn; phục vụ `/packs/<subjectId>/*`, `/figures/<subjectId>/*`, `/materials/<subjectId>/*` tự động |
| Cloudflare D1 (`migrations/0001_init.sql`) | `exam-studio-sync-db` (prod) / `exam-studio-sync-preview-db` (preview), 8 bảng, 7 chỉ mục | **`sync_records.subject_id` là `TEXT` không có `CHECK` enum cứng** → **không cần DDL migration phá hủy** khi thêm `it3100` |
| Dexie IndexedDB (`src/storage/db.ts`) | `exam_studio_v1` (Guest) & `exam_studio_acct_<sha256_24(userId)>` (Signed-in), `DB_SCHEMA_VERSION = 2` (13 stores v1 + 7 stores sync v2) | IndexedDB schemaless cho các field bổ sung không đánh index; các cột đánh index (`subjectId`, `id`, `[subjectId+questionId]`) đã hỗ trợ bất kỳ `SubjectId` mới nào |

### 1.2. Đối chiếu Baseline Nội dung (`BASELINE-CONTENT-MANIFEST.json` vs v1.2.0)

Mọi số liệu dưới đây được tính trực tiếp từ `public/packs/{it3190,it3180,it3120}/*.json`, `public/figures/{it3190,it3180,it3120}/`, và đối chiếu chéo với `docs/content/PUBLICATION-MANIFEST.json`.

| Chỉ số | Báo cáo v1.2.0 | Thực đo chương trình | Sai lệch | Khớp |
| --- | ---: | ---: | ---: | :---: |
| Số học phần (`subjects`) | 3 | **3** (`it3190`, `it3180`, `it3120`) | 0 | PASS |
| Tổng câu hỏi duy nhất (`uniqueQuestionIds`) | 1.607 | **1.607** | 0 | PASS |
| Câu hỏi `VERIFIED` | 1.507 | **1.507** (`93,78%`) | 0 | PASS |
| Đề thi gốc (`exams`) | 42 | **42** | 0 | PASS |
| Bài học (`lessons`) | 44 | **44** | 0 | PASS |
| Flashcards (`flashcards`) | 245 | **245** | 0 | PASS |
| Mục Cheat Sheet (`cheatsheetEntries`) | 131 | **131** (trên 7 bộ cheat sheet) | 0 | PASS |
| Hình ảnh trên đĩa (`figuresOnDisk`) | 500 | **500** (`public/figures/*`) | 0 | PASS |
| PDF `APPROVED_PUBLIC` (staged) | 139 | **139** (`138` PDF gốc + `1` DOCX→PDF derivative `it3120-mat-013`) | 0 | PASS |

#### Phân rã chi tiết theo từng học phần hiện hữu

| Học phần | Chương / Chủ đề | Bài học | Câu hỏi (Tổng) | `VERIFIED` | `PROVISIONAL` | `CONFLICTING` | `UNVERIFIED` | Loại câu hỏi (`SC` / `MC` / `TF`) | Đề thi | Cheat Sheet (mục) | Flashcards | Học liệu (`APPROVED_PUBLIC`) | Hình ảnh | Pack JSON |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `it3190` (ML & DM) | 12 / 24 | 14 | 141 | 135 | 3 | 2 | 1 | 105 / 29 / 7 | 5 | 2 (63) | 77 | 20 (20) | 11 | ~1,02 MiB |
| `it3180` (CNPM) | 9 / 23 | 16 | 1.003 | 943 | 38 | 6 | 16 | 928 / 45 / 30 | 19 | 3 (39) | 84 | 83 (82) | 168 | ~3,71 MiB |
| `it3120` (PTTKHT) | 10 / 19 | 14 | 463 | 429 | 26 | 6 | 2 | 412 / 51 / 0 | 18 | 2 (29) | 84 | 38 (37) | 321 | ~2,26 MiB |
| **Tổng v1.2.0** | **31 / 66** | **44** | **1.607** | **1.507** | **67** | **14** | **19** | **1.445 / 125 / 37** | **42** | **7 (131)** | **245** | **141 (139)** | **500** | **6,99 MiB** |

> **Lưu ý kiểm toán nhỏ về 139 `APPROVED_PUBLIC` PDFs:** Trong `materials.json`, có `139` mục mang `publicationStatus: "APPROVED_PUBLIC"`, gồm `138` nguồn PDF gốc và `1` bản chuyển đổi DOCX→PDF (`it3120-mat-013`, `r2ObjectKey: "materials/it3120/it3120-mat-013-0821a29a.pdf"`, `piiStatus: "REDACTED_VERIFIED"`). Ngoài ra có `1` `LOCAL_ONLY` (`it3120-mat-019`) và `1` `DUPLICATE_ALIAS` (`it3180-mat-069`). Mọi `manifest.counts` của cả 3 môn khớp 100% với số lượng thực tế trong từng shard.

---

## 2. Kiểm toán Đầy đủ Điểm Cứng hóa 3 Môn học (`it3190`, `it3180`, `it3120`)

Quét toàn bộ `src/`, `shared/`, `worker/`, `scripts/` (loại trừ các script biên dịch riêng từng môn `build_it31*`, `extract_it31*`, `verify_math_it3190*`, `merge_it3180*` và `src/data/fixtures/`) phát hiện **36 tệp trong `src/` + `shared/`** và **15 tệp trong `scripts/`** có tham chiếu cứng 3 môn. **`worker/` không cứng hóa trực tiếp danh sách môn** — mọi kiểm tra `subjectId` phía Worker đều đi qua `shared/sync-contract.ts`.

### 2.1. Tầng Hợp đồng & Schema (Bắt buộc refactor đầu tiên — Phase O2)

| Tệp | Dòng / Biểu tượng cứng 3 môn | Mức độ ảnh hưởng | Hướng chuyển sang cấu hình động |
| --- | --- | :---: | --- |
| `shared/sync-contract.ts` | L128 `SUBJECT_IDS`; L467–485 `SubjectDateRecordSchema`, `SubjectMinutesRecordSchema`, `SubjectFieldClockMapSchema` (`.strict()`); L1035–1046 `projectAppSettingsForSync` | **CRITICAL** | Import `SUBJECT_IDS` từ `shared/subjects.ts`; chuyển `examDates`/`dailyMinutes`/`fieldClocks` sang hỗ trợ mở rộng `it3100` (tương thích ngược v1.2, xem §3.3 & `CLOUD-SYNC-COMPATIBILITY-REPORT.md`) |
| `src/core/schemas/content.schema.ts` | L40 `SUBJECT_IDS`, L43 `CourseCodeSchema` | **CRITICAL** | Re-export `SUBJECT_IDS`, `COURSE_CODES` từ `@shared/subjects` |
| `src/core/types/content.ts` | L127–152 `SUBJECT_REGISTRY` | **CRITICAL** | Nguồn chân lý chuyển vào `shared/subjects.ts` (re-export `SUBJECT_REGISTRY` với metadata đầy đủ gồm `capabilities`, `mockExamConfig`, `theme`) |
| `src/core/schemas/backup.schema.ts` | L27–37 `SubjectDateRecordSchema`, `SubjectMinutesRecordSchema` | **HIGH** | Mở rộng nhận `it3100` với `.default(null)` / `.default(60)` để nhập được backup v1.0–v1.2 không lỗi |
| `src/app/routes.ts` | L3 `SUBJECT_IDS` | **CRITICAL** | Import trực tiếp từ `@shared/subjects` (xóa khai báo lặp) |

### 2.2. Tầng Storage & Cloud Sync Client

| Tệp | Dòng / Biểu tượng cứng 3 môn | Hướng chuyển đổi |
| --- | --- | --- |
| `src/storage/db.ts` | L101–110 `createDefaultAppSettings` (`examDates`, `dailyMinutes` liệt kê 3 khóa) | Dùng `createDefaultSubjectDates()` / `createDefaultSubjectMinutes()` từ `@shared/subjects` |
| `src/storage/syncMerge.ts` | L58–68 `DEFAULT_SHARED_EXAM_DATES`, `DEFAULT_SHARED_DAILY_MINUTES` | Dùng helper chung từ `@shared/subjects` |
| `src/storage/outboxMiddleware.ts` | L84 `isSubjectId`, L237–238 `examDates`/`dailyMinutes` HLC map | Dùng `isSubjectId()` và `createSubjectRecord(() => hlc)` từ `@shared/subjects` |
| `src/storage/migration.ts` | L70 `isSubjectId` | Dùng `isSubjectId()` từ `@shared/subjects` |
| `src/storage/backup.ts` | L312 `(['it3190', 'it3180', 'it3120'] as const).filter(...)` | Dùng `SUBJECT_IDS.filter((id) => set.has(id))` |

### 2.3. Tầng Engine, Utilities & Hooks

| Tệp | Dòng / Biểu tượng cứng 3 môn | Hướng chuyển đổi |
| --- | --- | --- |
| `src/core/utils/studentText.ts` | L8–12 `SUBJECT_PREFIX_PATTERNS`; L25–26 & L155–166 `INTERNAL_MAT_ID_RE`, `INTERNAL_QUESTION_ID_RE` (`it31(?:90\|80\|20)`) | Tạo động từ `SUBJECT_REGISTRY` / regex tổng quát `it\d{4}` (an toàn cho mọi môn HUST) |
| `src/app/useSubjectPack.ts` | L486–492 `createEmptyManifestMap`, `createEmptyErrorMap` | Dùng `createSubjectRecord<SubjectManifest \| null>(() => null)` |
| `src/app/AccountSyncContext.tsx` | L180–185 `switch` chuyển `subjectId` → `courseCode` | Dùng `SUBJECT_REGISTRY[subjectId].courseCode` |
| `src/core/engine/analytics.ts` | L566 JSDoc (logic đã lặp động qua `subjects`) | Cập nhật comment |
| `src/core/engine/canonicalDuplicates.ts` | L21–40 bảng 16 cặp trùng lặp legacy của IT3120/IT3180 | Giữ nguyên (dữ liệu thực tế của v1.0, không ảnh hưởng IT3100) |

### 2.4. Tầng UI Pages, Features & Stylesheets

| Tệp | Dòng / Biểu tượng cứng 3 môn | Hướng chuyển đổi |
| --- | --- | --- |
| `src/pages/HomePage.tsx` | L47–53 `createEmptyActivityMap()` | Dùng `createSubjectRecord(createEmptyActivity)` |
| `src/pages/SettingsPage.tsx` | L188–192, L220–224, L277–301, L740, L758–762, L1096 (`recordCounts`, `pdfUsage`, `isSubjectId`) | Chuyển sang vòng lặp động trên `SUBJECT_IDS` + `createSubjectRecord` + `isSubjectId` |
| `src/app/App.tsx` | L138 thông báo lỗi mã học phần chỉ nêu 3 môn | Tạo động danh sách mã học phần từ `SUBJECT_IDS` |
| `src/features/library/LibraryPage.tsx` | L777 thông báo lỗi chỉ nêu 3 môn | Tạo động từ `SUBJECT_IDS` |
| `src/features/library/MaterialViewerPage.tsx` | L600 ngoại lệ thay thế `it3120-mat-019 → it3120-mat-038` | Giữ nguyên (hoặc tổng quát hóa qua trường `replacedBy` nếu cần) |
| `src/features/mistakes/MistakesPage.tsx` | L458 fallback `subjectId ?? 'it3190'` | Dùng `subjectId ?? SUBJECT_IDS[0]` |
| `src/features/exams/OriginalExamDetailPage.tsx` | L927 fallback `subjectId ?? 'it3190'` | Dùng `subjectId ?? SUBJECT_IDS[0]` |
| `src/features/exams/MockExamRunnerPage.tsx` | L1053 fallback `subjectId ?? 'it3190'` | Dùng `subjectId ?? SUBJECT_IDS[0]` |
| `src/features/account/AccountSettingsSection.tsx` | L65, L654 chuỗi copy liệt kê cứng 3 môn | Sinh động từ `SUBJECT_IDS` / đổi copy sang 4 học phần |
| `src/pages/GuidePage.tsx`, `PrivacyPage.tsx`, `TermsPage.tsx` | Copy liệt kê 3 học phần | Cập nhật sinh động hoặc bổ sung `IT3100 — Lập trình hướng đối tượng` |
| `src/styles/tokens.css` | L36–52 (Light), L140–156 (Dark), L222–288 `[data-subject='...']` | Bổ sung bộ token WCAG AA/AAA cho `it3100` (Light + Dark) |
| `src/components/components.css` | L313–332 `.es-subject-badge--it3190/80/20` | Bổ sung `.es-subject-badge--it3100` (hoặc dùng `[data-subject-badge]` + token động) |
| `src/app/layout.css` | L174–185 `.es-switcher__dot--*` | Bổ sung `.es-switcher__dot--it3100` |
| `src/features/overview/overview-v11.css` | L24–35 `.ov-dot--*`, L348–355 `.ov-subject-grid` (`repeat(3, minmax(0, 1fr))`!), L381–409 `.ov-subject-card--*` | **Lưu ý layout:** đổi `.ov-subject-grid` sang lưới 2×2 (desktop `>= 900px`: `repeat(2, minmax(0, 1fr))` hoặc `repeat(auto-fit, minmax(320px, 1fr))`) để 4 thẻ môn học cân đối, không bị hàng 2 lẻ 1 thẻ; bổ sung `.ov-dot--it3100` & `.ov-subject-card--it3100` |
| `src/pages/home-settings.css` | L149–160 `.es-subj-dot--*` | Bổ sung `.es-subj-dot--it3100` |
| `src/features/account/account.css` | L658–669 `.es-acct-subject-chip__dot--*` | Bổ sung `.es-acct-subject-chip__dot--it3100` |

### 2.5. Tầng Scripts & Pipeline Phát hành (`scripts/`)

| Script | Điểm cứng 3 môn / loại câu hỏi | Cần cập nhật cho v1.3.0 |
| --- | --- | --- |
| `scripts/validate-content.mjs` | L22 `DEFAULT_SUBJECTS`; L40 `VALID_QUESTION_TYPES`; L173 `LOCAL_PATH_LEAK_REGEX`; L1354–1480 kiểm tra `options` & `correctOptionIds` bắt buộc mọi câu hỏi | Thêm `it3100`, thêm `short_answer` & `written_code`, bổ sung đường dẫn raw OOP vào `LOCAL_PATH_LEAK_REGEX`, xác thực nhánh mới `shortAnswerConfig` & `writtenConfig` |
| `scripts/audit_content_quality.mjs` | L33 `ALL_SUBJECTS`; L587–605 giả định mọi câu `VERIFIED` có `correctOptionIds.length >= 1` | Thêm `it3100`, nhánh kiểm tra `short_answer` (`acceptedAnswers`) và `written_code` (`rubric` + `modelSolution`) |
| `scripts/stage-static-materials.mjs` | L39 `ALLOWED_SOURCE_ROOTS`; L43 `ALLOWED_SUBJECT_IDS`; L48 `TARGET_KEY_RE` (`it3(?:190\|180\|120)`) | Thêm `it3100` và thư mục nguồn OOP (khi được phê duyệt), mở rộng regex sang `it3(?:190\|180\|120\|100)` hoặc `[a-z0-9]+` khớp `ALLOWED_SUBJECT_IDS` |
| `scripts/upload-r2-materials.mjs` | L55 `VALID_R2_KEY_REGEX` | Thêm `it3100` |
| `scripts/check-dist-hygiene.mjs` | L41 `STAGED_KEY_RE`; L105 `RAW_DIR_RE` | Thêm `it3100` và đường dẫn raw OOP |
| `scripts/vite-local-materials.ts` | L6–10 `ALLOWED_SOURCE_ROOTS` | Thêm gốc nguồn OOP cục bộ (nếu tồn tại trong dev) |
| `scripts/generate-content-reports.mjs` | L24–43 `DEFAULT_SUBJECTS` & metadata map | Thêm `it3100` |
| `scripts/sync_readme_stats.mjs` | L23–27 `SUBJECT_ORDER` & nhãn môn | Thêm `it3100` |
| `scripts/build_materials_json.py` | L32 `SUBJECT_IDS` | Thêm `it3100` |
| `scripts/update_coverage_ledger.py` | L32 `SUBJECT_IDS` | Thêm `it3100` |
| `scripts/pack_handover.mjs` | L39–41, L80–82 danh sách screenshot & raw dirs | Thêm `it3100` |
| `scripts/benchmark-cloud-sync-capacity.mjs` | L38 `SUBJECTS` | Thêm `it3100` để đo tác động 4 môn lên Free Tier |
| `tests/e2e/helpers.ts` | L11–12 `SubjectId`, `SUBJECT_IDS` | Import/đồng bộ 4 môn |

---

## 3. Kiểm toán Điểm Giả định Chỉ Có Câu hỏi Chọn Phương án (`options` / `selectedOptionIds`)

Toàn bộ các luồng sau hiện giả định mọi câu hỏi thuộc `{single_choice, multiple_choice, true_false}` và mọi câu trả lời đều là `selectedOptionIds: string[]`:

1. **Schema & Validation:**
   - `src/core/schemas/content.schema.ts`: `QuestionTypeSchema` chỉ gồm 3 giá trị; `options` yêu cầu `.min(2)`; `VERIFIED`/`PROVISIONAL` yêu cầu `correctOptionIds.length >= 1`.
   - `src/core/schemas/backup.schema.ts` & `shared/sync-contract.ts`: `QuestionDraftRecord`, `QuestionProgressRecord`, `PracticeAttemptRecord`, `ExamAttemptRecord.answers` chỉ lưu `selectedOptionIds` (`string[]`), chưa có `textAnswer` và `selfCheck` rubric/rating; `QuestionCheckVerdictSchema` chưa có verdict cho `SELF_CHECK`.
2. **Grading & Mock Exam Engine:**
   - `src/core/engine/grading.ts`: `gradeQuestion(question, rawSelectedOptionIds)` chỉ nhận mảng option ID; `computeScorecard` chỉ nhận `Record<string, readonly string[]>` và chưa tách nhóm `SELF_CHECK` (tự luận/viết mã).
   - `src/core/engine/mockExam.ts`: `buildCustomMockExam` chưa hỗ trợ cấu hình 2 phần (MCQ + Written) theo `mockExamProfile`; `evaluateExamAttempt` và `ExamScoreSnapshot` chưa thống kê riêng câu tự luận `SELF_CHECK`.
   - `src/core/engine/filters.ts`: `PracticeFilterCriteria` & `PracticeFacetCounts` cần hỗ trợ lọc thêm `short_answer`, `written_code`, và cờ `hasCodeOnly` (cho câu hỏi phân tích mã Java).
3. **UI Components & Pages:**
   - `src/features/practice/QuestionCard.tsx`: `QUESTION_TYPE_LABEL` chỉ có 3 loại; chưa render ô nhập `short_answer` (có cảnh báo phân biệt hoa/thường & khoảng trắng cho Java) hay trình soạn + barem tự chấm `written_code`; `StructuredCodeBlock` hiện chỉ in `<pre><code>` thô chưa có số dòng/highlight dòng/nhiều file Java (`codeBlocks`).
   - `src/features/practice/PracticePage.tsx`: `VALID_QUESTION_TYPES`, `QUESTION_TYPE_OPTIONS`, phím tắt `1–6 / A–F` (phải tự vô hiệu khi focus trong `<input>`/`<textarea>` — đã có `isEditableTarget`, cần verify kỹ), lưu nháp `textAnswer` + `selfCheck`.
   - `src/features/exams/MockExamPage.tsx`: `QUESTION_COUNT_OPTIONS` hiện là `[10, 15, 20, 25, 30, 40, 50, 60]` (thiếu `45`/`47`); `DURATION_OPTIONS` là `[15, 20, 30, 45, 60, 75, 90, 120]` (thiếu `70`); chưa có giao diện chọn cấu hình mô phỏng MCQ + Tự luận cho IT3100.
   - `src/features/exams/MockExamRunnerPage.tsx` & `OriginalExamDetailPage.tsx`: cần truyền & lưu `textAnswers` + `selfCheckRubrics`, hiển thị rõ ranh giới Phần I (Trắc nghiệm) & Phần II (Tự luận/Viết mã), và cho phép tự chấm barem sau khi nộp bài.
   - `src/features/knowledge/LessonDetailPage.tsx`: phần bài tập tự kiểm tra cuối bài (`SelfCheckState`) đang giả định chỉ có `selectedOptionIds`; cần hỗ trợ cả `short_answer` và `written_code` (nếu có trong `selfCheckQuestionIds`) cũng như khối mã Java minh họa trong bài học.
   - `src/features/account/SyncConflictModal.tsx`: đang đọc `selectedOptionIds` khi hiển thị xung đột draft; cần hiển thị thêm tóm tắt `textAnswer` khi xung đột xảy ra trên câu `short_answer`/`written_code`.

---

## 4. Rủi ro & Tiền điều kiện Kỹ thuật (Pre-Phase O2)

1. **Tương thích Cloud Sync v1.2 ↔ v1.3 (`shared/sync-contract.ts`):**
   - Client v1.2 áp dụng `.strict()` lên `SyncedAppSettingsPayloadSchema` và enum 3 môn `SUBJECT_IDS`. Khi triển khai v1.3 lên Worker/D1, cần phối hợp chặt chẽ với `qa-integration-engineer` (`docs/v1.3/CLOUD-SYNC-COMPATIBILITY-REPORT.md`) để đảm bảo nâng cấp additive, không làm hỏng dữ liệu hoặc kẹt vòng lặp đồng bộ của client cũ.
2. **Bảo toàn 100% 3 môn hiện hữu:**
   - Không sửa đổi bất kỳ shard nào trong `public/packs/{it3190,it3180,it3120}/`, không đổi `schemaVersion: "1.0.0"` của 3 pack cũ, giữ nguyên toàn bộ 1.607 ID câu hỏi và 500 hình ảnh. SHA-256 của cả 27 tệp pack v1.2.0 đã được đóng băng trong `BASELINE-CONTENT-MANIFEST.json` để kiểm chứng hồi quy ở Gate cuối.
3. **Chính sách bản quyền & PII cho nguồn IT3100:**
   - Giữ nguyên cơ chế fail-closed: chỉ công bố PDF sau khi qua kiểm tra PII + phân loại nguồn (`HUST` vs trường ngoài) và xác nhận từ Chủ dự án (`material-engineer` Phase O1).
