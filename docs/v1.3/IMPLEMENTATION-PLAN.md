# Implementation Plan — Exam Studio v1.3.0 (IT3100 OOP Expansion)

- **Phiên bản mục tiêu:** `v1.3.0` (nhánh `feature/oop-expansion`, gốc `3dc8143`)
- **Kiến trúc sư phụ trách:** `architecture-engineer`
- **Tài liệu nền:**
  - [`BASELINE-AUDIT.md`](./BASELINE-AUDIT.md)
  - [`BASELINE-CONTENT-MANIFEST.json`](./BASELINE-CONTENT-MANIFEST.json)
  - [`SUBJECT-ARCHITECTURE-REPORT.md`](./SUBJECT-ARCHITECTURE-REPORT.md)
  - Phối hợp cùng Phase O1 (`material-engineer`) và Phase O6.1 (`qa-integration-engineer`)

---

## 1. Hợp đồng Dùng chung Bắt buộc (Shared Contracts — Chốt trước Phase O2)

Mọi worker từ Phase O2 đến O8 phải tuân thủ chính xác các hợp đồng sau để tránh xung đột giao diện/kiểu:

1. **Registry học phần duy nhất (`shared/subjects.ts`):**
   - `SUBJECT_IDS = ['it3190', 'it3180', 'it3120', 'it3100'] as const`
   - `COURSE_CODES = ['IT3190', 'IT3180', 'IT3120', 'IT3100'] as const`
   - `QUESTION_TYPES = ['single_choice', 'multiple_choice', 'true_false', 'short_answer', 'written_code'] as const`
   - Xuất `SUBJECT_REGISTRY`, `isSubjectId`, `createSubjectRecord`, `createDefaultExamDates`, `createDefaultDailyMinutes`, `normalizeExamDates`, `normalizeDailyMinutes`.
   - `tsconfig.json` & `tsconfig.worker.json` đều đã ánh xạ `@shared/* -> shared/*`, nên cả `src/` lẫn `worker/` dùng chung `shared/subjects.ts` mà không cần thêm config alias mới.
2. **ID bất biến cho IT3100 (theo `AGENTS.md §4`):**
   - Subject: `it3100`
   - Material: `it3100-mat-<3-digit>` (ví dụ `it3100-mat-001`)
   - Chapter: `it3100-ch-<2-digit>` (`it3100-ch-01` .. `it3100-ch-12`)
   - Topic: `it3100-tp-<slug>`
   - Lesson: `it3100-les-<2-digit>-<slug>`
   - Exam: `it3100-exam-<term>-<slug>`
   - Question: `it3100-q-<sourceShort>-<seq>`
   - Figure: `it3100-fig-<matShort>-p<page>-<seq>` (lưu tại `public/figures/it3100/`)
   - Flashcard: `it3100-fc-<ch>-<seq>`
   - CheatSheet: `it3100-cs-<slug>`
3. **Pack Schema (`src/core/schemas/content.schema.ts`):**
   - Chấp nhận `schemaVersion: '1.0.0' | '1.1.0'` (3 môn cũ giữ nguyên `1.0.0` bất biến).
   - `QuestionType`: thêm `short_answer` (yêu cầu `shortAnswerConfig`, cho phép `options: []`) và `written_code` (yêu cầu `writtenConfig` có `modelSolution` + `rubric >= 1`, cho phép `options: []`).
   - `CodeBlock`: thêm trường tùy chọn `filename`, `highlightLines`, `showLineNumbers`; thêm `codeBlocks?: CodeBlock[]` trên `Question`, `SharedContext`, `LessonExample`.
   - `SubjectManifest`: thêm `mockExamProfile?: SubjectMockExamProfile` (giữ `defaultMockBlueprint` bắt buộc để tương thích ngược).
4. **Grading & Verdict Contract (`src/core/engine/grading.ts`, `backup.schema.ts`, `shared/sync-contract.ts`):**
   - `gradeQuestion(question, input)` chấp nhận cả `readonly string[]` (cũ) lẫn `QuestionAnswerInput` (mới).
   - `QuestionCheckVerdict` thêm `'self_check_pending' | 'self_checked_pass' | 'self_checked_partial' | 'self_checked_fail'`.
   - `VerificationStatus` giữ nguyên 4 mức `VERIFIED | PROVISIONAL | CONFLICTING | UNVERIFIED`.
   - `written_code` **không bao giờ** tính vào điểm chính thức MCQ; luôn báo cáo ở khối `SELF_CHECK` riêng.
5. **Cloud Sync & Storage Additive Contract (`shared/sync-contract.ts`, `src/storage/*`, `worker/sync.ts`):**
   - Không bump Dexie version (vẫn `DB_SCHEMA_VERSION = 2`), không thay đổi DDL `migrations/0001_init.sql`.
   - Bổ sung các trường tùy chọn (`textAnswer`, `textAnswers`, `selfCheck*`) và mở rộng `examDates`/`dailyMinutes`/`fieldClocks` tương thích hai chiều với bản ghi v1.2 (phối hợp chi tiết theo `docs/v1.3/CLOUD-SYNC-COMPATIBILITY-REPORT.md`).

---

## 2. Lộ trình Thực thi Theo Đồ thị Phụ thuộc (Phase O2 – O8)

Lập lịch theo **dependency-aware scheduling** (`AGENTS.md §3`): các nhánh không phụ thuộc lẫn nhau chạy song song ngay khi tiền điều kiện trực tiếp hoàn tất; quyền sở hữu file phân tách tuyệt đối.

```mermaid
flowchart LR
    O0["O0: Baseline & Architecture (architecture-engineer)"]
    O1["O1: IT3100 Material Inventory & Extraction (material-engineer)"]
    O61["O6.1: Cloud Sync & Quota Audit (qa-integration-engineer)"]

    O2A["O2-Core: shared/subjects.ts + Schemas + Engines"]
    O2B["O2-Sync: shared/sync-contract.ts + storage/* + worker/*"]
    O3["O3: IT3100 Theory, 12 Chapters, Lessons, CheatSheets, Flashcards"]
    O4["O4: IT3100 Question Bank, Exams, Java Verification (javac/java)"]
    O5["O5: UI/UX — 4-Subject Hub, CodeBlockView, ShortAnswer, Written SelfCheck, Mock 45+2"]
    O6["O6-Impl: Sync Compatibility Tests + Backup/Migration + Quota Verification"]
    O7["O7: Pipeline Scripts, Content Validation & Publication Staging"]
    O8["O8: Full Regression, E2E Playwright, Non-Regression Diff & Release Gate"]

    O0 --> O2A
    O0 --> O2B
    O61 --> O2B
    O2A --> O5
    O2A --> O7
    O2B --> O5
    O2B --> O6
    O1 --> O3
    O1 --> O4
    O2A --> O3
    O2A --> O4
    O3 --> O7
    O4 --> O7
    O5 --> O8
    O6 --> O8
    O7 --> O8
```

---

## 3. Phân chia Chi tiết Từng Phase & Quyền Sở hữu Tệp (Zero Overlap)

### Phase O2-Core — Configuration-Driven Subject Registry, Content Schemas & Grading/Mock Engines
- **Tiền điều kiện:** O0 hoàn tất.
- **Đề xuất sở hữu (`core-engine-engineer` hoặc `architecture-engineer` giai đoạn 2):**
  - Tạo mới: `shared/subjects.ts`
  - Chỉnh sửa:
    - `src/core/schemas/content.schema.ts`
    - `src/core/schemas/backup.schema.ts`
    - `src/core/types/content.ts`
    - `src/core/utils/studentText.ts`
    - `src/core/engine/grading.ts`
    - `src/core/engine/mockExam.ts`
    - `src/core/engine/filters.ts`
    - `src/core/engine/analytics.ts`
    - `src/core/engine/packLoader.ts`
    - `src/app/routes.ts`
    - `src/app/useSubjectPack.ts`
  - Unit tests mới/mở rộng: `tests/unit/subjects.test.ts`, `tests/unit/grading.test.ts`, `tests/unit/mockExam.test.ts`, `tests/unit/schemas.test.ts`
- **Tiêu chí xong:**
  - `npm run typecheck:app` PASS; toàn bộ unit test hiện hữu + test mới cho `short_answer` (Java case/whitespace), `multiple_choice` (order-independent exact set), `written_code` (`SELF_CHECK`), và IT3100 simulated mock (`45 MCQ + 2 written, 70m` + range `40–45 / 1–2 / 60–70`) PASS.
  - 3 pack hiện hữu (`it3190`, `it3180`, `it3120`) parse qua `SubjectPackSchema` với `0` lỗi và `0` thay đổi file pack.

### Phase O2-Sync — Cloud Sync Contract, Storage & Worker Compatibility
- **Tiền điều kiện:** O0 (`shared/subjects.ts` contract) + O6.1 (`CLOUD-SYNC-COMPATIBILITY-REPORT.md`).
- **Đề xuất sở hữu (`sync-storage-engineer`):**
  - Chỉnh sửa:
    - `shared/sync-contract.ts`
    - `src/storage/db.ts`
    - `src/storage/backup.ts`
    - `src/storage/migration.ts`
    - `src/storage/outboxMiddleware.ts`
    - `src/storage/syncMerge.ts`
    - `src/storage/syncTypes.ts`
    - `src/app/AccountSyncContext.tsx`
    - `worker/sync.ts` (chỉ nếu cần điều chỉnh xử lý `schema_version` / v1.2 backward-compat theo báo cáo O6.1)
- **Tiêu chí xong:**
  - `npm run typecheck` (`app` + `worker`) PASS.
  - Toàn bộ `tests/integration/worker-*.test.ts`, `sync-scenarios.test.ts`, `data-migration-v11.test.ts` PASS + bổ sung test cho `it3100` records, `textAnswer`/`textAnswers`/`selfCheck*`, và v1.2↔v1.3 compatibility.

### Phase O3 — IT3100 Knowledge Pack (12 Chapters, Lessons, Cheat Sheets, Flashcards)
- **Tiền điều kiện:** O1 (`MATERIAL-INVENTORY.json`, xác nhận 12 chương từ slide gốc + text cache) & O2-Core (schema chuẩn).
- **Đề xuất sở hữu (`oop-theory-engineer`):**
  - Tạo mới:
    - `scripts/build_it3100_theory.py`
    - `public/packs/it3100/chapters.json`
    - `public/packs/it3100/lessons.json`
    - `public/packs/it3100/cheatsheets.json`
    - `public/packs/it3100/flashcards.json`
    - `public/figures/it3100/*` (UML & sơ đồ lớp/OOP crop sạch từ slide gốc nếu có)
    - `docs/v1.3/OOP-THEORY-COVERAGE.md`
- **Tiêu chí xong:**
  - Đủ 12 chương khớp tiêu đề slide HUST IT3100; mỗi bài học có ví dụ mã Java chuẩn (`codeBlock`/`codeBlocks`), bảng so sánh (ví dụ Overloading vs Overriding, Abstract Class vs Interface, Checked vs Unchecked Exception, Aggregation vs Composition), bẫy trắc nghiệm thường gặp, và `sourceRefs` rõ trang slide.

### Phase O4 — IT3100 Question Bank, Original Exams & Independent Java Verification
- **Tiền điều kiện:** O1 (nguồn đề HUST, ngân hàng câu hỏi, phân tách nguồn trường ngoài) & O2-Core (schema câu hỏi mới).
- **Đề xuất sở hữu (`oop-exam-engineer` + `oop-verifier` độc lập):**
  - Tạo mới:
    - `scripts/build_it3100_exams.py`
    - `scripts/verify_java_it3100.py` (biên dịch/chạy `javac`/`java` nếu JDK có sẵn trên máy hoặc chứng minh độc lập có đối chiếu slide cho từng câu phân tích mã Java)
    - `public/packs/it3100/questions.json`
    - `public/packs/it3100/exams.json`
    - `public/packs/it3100/contexts.json`
    - `public/packs/it3100/materials.json` (phối hợp với O1 inventory)
    - `public/packs/it3100/manifest.json` (tổng hợp counts chính xác + `mockExamProfile`)
    - `docs/v1.3/VERIFICATION-REPORT-IT3100.md`
- **Quy tắc chống ô nhiễm:**
  - Không bao giờ đưa `GENERATED_PRACTICE` vào `OriginalExam.questionOrder`.
  - Tài liệu trường ngoài (nếu có trong archive) phải được gắn nhãn nguồn minh bạch và KHÔNG trộn lẫn thành "Đề thi thật HUST".
  - Mọi câu `VERIFIED` đều phải có chứng cứ nguồn hoặc kiểm chứng độc lập; mọi mâu thuẫn gắn `CONFLICTING` kèm `competingAnswers >= 2`.

### Phase O5 — UI/UX Extension (4-Subject Hub, Java Code Viewer, Short Answer, Written Self-Check, IT3100 Mock)
- **Tiền điều kiện:** O2-Core & O2-Sync hoàn tất.
- **Đề xuất sở hữu (`frontend-engineer` — có thể tách thành 2 sub-worker không đụng file nếu cần tốc độ):**
  - **O5a — Theme, Hub, Navigation & Settings (4 môn):**
    - `src/styles/tokens.css`, `src/components/components.css`, `src/app/layout.css`, `src/features/overview/overview-v11.css`, `src/pages/home-settings.css`, `src/features/account/account.css`
    - `src/pages/HomePage.tsx`, `src/pages/SettingsPage.tsx`, `src/pages/GuidePage.tsx`, `src/pages/PrivacyPage.tsx`, `src/pages/TermsPage.tsx`
    - `src/app/App.tsx`, `src/features/library/LibraryPage.tsx`, `src/features/account/AccountSettingsSection.tsx`, `src/features/account/SyncConflictModal.tsx`
  - **O5b — Java Code Viewer, QuestionCard, Practice, Exams & Knowledge:**
    - Tạo mới: `src/components/CodeBlockView.tsx` (và CSS kèm theo trong `src/components/components.css` hoặc `src/components/codeBlock.css`)
    - Chỉnh sửa: `src/features/practice/QuestionCard.tsx`, `src/features/practice/PracticePage.tsx`, `src/features/practice/practice.css`
    - Chỉnh sửa: `src/features/exams/MockExamPage.tsx`, `src/features/exams/MockExamRunnerPage.tsx`, `src/features/exams/OriginalExamDetailPage.tsx`, `src/features/exams/exams.css`
    - Chỉnh sửa: `src/features/knowledge/LessonDetailPage.tsx`, `src/features/mistakes/MistakesPage.tsx`
- **Tiêu chí xong:**
  - `node scripts/check-css-tokens.mjs --strict-fallbacks` PASS (`0` undefined token).
  - Kiểm tra đầy đủ Anti-Regression Checklist (`AGENTS.md §6`): `min-w-0`, không khóa scroll, `overflow-x: auto` cho khối mã Java & bảng, bảo toàn nháp `textAnswer`/`textAnswers` khi đổi câu và reload trang, vô hiệu phím tắt A–F/1–6 khi con trỏ đang nằm trong ô nhập văn bản/mã, cách ly hoàn toàn trạng thái giữa 4 môn (`IT3190 ↔ IT3180 ↔ IT3120 ↔ IT3100`).

### Phase O6 — Cloud Sync, Migration & Quota Integration Verification
- **Tiền điều kiện:** O2-Sync & O5 hoàn tất.
- **Đề xuất sở hữu (`qa-integration-engineer`):**
  - Cập nhật `scripts/benchmark-cloud-sync-capacity.mjs`, hoàn thiện `tests/integration/` cho v1.2↔v1.3 sync & migration, cập nhật bằng chứng thực đo vào:
    - `docs/v1.3/CLOUD-SYNC-COMPATIBILITY-REPORT.md`
    - `docs/v1.3/DATA-MIGRATION-REPORT.md`
    - `docs/v1.3/OOP-QUOTA-IMPACT-REPORT.md`

### Phase O7 — Validation, Quality Audit & Publication Pipeline Scripts
- **Tiền điều kiện:** O2-Core, O3, O4 hoàn tất.
- **Đề xuất sở hữu (`pipeline-engineer` hoặc `material-engineer` + `architecture-engineer`):**
  - Chỉnh sửa:
    - `scripts/validate-content.mjs`
    - `scripts/audit_content_quality.mjs`
    - `scripts/stage-static-materials.mjs`
    - `scripts/upload-r2-materials.mjs`
    - `scripts/check-dist-hygiene.mjs`
    - `scripts/vite-local-materials.ts`
    - `scripts/generate-content-reports.mjs`
    - `scripts/sync_readme_stats.mjs`
    - `scripts/build_materials_json.py`
    - `scripts/update_coverage_ledger.py`
    - `scripts/pack_handover.mjs`
  - Chạy `npm run validate:content` và `node scripts/audit_content_quality.mjs` trên cả 4 môn (`0` errors).

### Phase O8 — End-to-End Verification, Non-Regression & Release Readiness
- **Tiền điều kiện:** O5, O6, O7 hoàn tất.
- **Đề xuất sở hữu (`qa-integration-engineer` + `release-verifier`):**
  - Cập nhật & chạy `tests/e2e/helpers.ts`, `tests/e2e/critical-flows.spec.ts`, `tests/e2e/cloud-sync.spec.ts`, và bổ sung `tests/e2e/it3100-oop.spec.ts`.
  - Xác minh SHA-256 của cả 27 tệp trong `public/packs/{it3190,it3180,it3120}/` khớp **100% byte-for-byte** với `docs/v1.3/BASELINE-CONTENT-MANIFEST.json`.
  - Chạy toàn bộ Release Gates `G-O0` .. `G-O8` (xem §4).

---

## 4. Cổng Nghiệm thu (Release Gates v1.3.0)

| Gate | Tên cổng | Bằng chứng bắt buộc |
| --- | --- | --- |
| `G-O0` | Baseline & Architecture | `BASELINE-AUDIT.md`, `BASELINE-CONTENT-MANIFEST.json` (`allExactMatch: true`), `SUBJECT-ARCHITECTURE-REPORT.md`, `IMPLEMENTATION-PLAN.md` |
| `G-O1` | OOP Material Inventory & Privacy | `MATERIAL-INVENTORY.json`, `SOURCE-COVERAGE-REPORT.md`, `DUPLICATION-REPORT.md`, `PUBLICATION-REVIEW.md`, xác nhận 12 chương từ slide gốc, 0 PII lọt ra thư mục tracked |
| `G-O2` | Extensible Core & Sync Contracts | `npm run typecheck` (`0` errors), unit + integration tests PASS cho 4 môn, 5 loại câu hỏi, `SELF_CHECK`, và tương thích v1.2 |
| `G-O3` | IT3100 Content & Verification | `npm run validate:content` (`0` errors), `audit_content_quality.mjs` (`0` errors), `VERIFICATION-REPORT-IT3100.md`, 0 câu `GENERATED_PRACTICE` trong đề gốc |
| `G-O4` | UI/UX & Accessibility | `check-css-tokens.mjs --strict-fallbacks` (`0` undefined), desktop + mobile 0px overflow, Java code view chuẩn, phím tắt an toàn trong input |
| `G-O5` | Cloud Sync & Free Tier Quota | Sync 4 môn + `textAnswer`/`selfCheck` PASS, backup/restore v1.2→v1.3 PASS, `dist/` dưới 20.000 file & mọi PDF `< 25 MiB`, D1 Free Tier an toàn |
| `G-O6` | Non-Regression & E2E | SHA-256 của 27 file pack `it3190`/`it3180`/`it3120` bất biến 100%, `npm run lint` (`0` errors), `npm run test` PASS, `npm run build` PASS, Playwright Chromium PASS (`0` console/404 errors) |
