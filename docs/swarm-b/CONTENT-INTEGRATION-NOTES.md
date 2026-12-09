# Ghi chú Tích hợp Nội dung — Swarm B (`feature/content-completion`)

Tài liệu dành cho bước ghép nhánh với `main` / Swarm A (UI & Core) sau khi chủ dự án duyệt.

## 1. Quyền sở hữu & tệp đã thay đổi (Content-Only)

- **Đã sửa:** `public/packs/{it3190,it3180,it3120}/{manifest,lessons,questions,exams,cheatsheets,flashcards}.json` (17/27 shard JSON; `chapters.json`, `materials.json`, `contexts.json` giữ nguyên 100% so với `498a842`; `packVersion` nâng `1.0.0 → 1.1.0`).
- **Đã thêm:**
  - `public/figures/it3190/v11-mv-ck211-033-table.png` (1 ảnh)
  - `public/figures/it3180/v11-{sv,sea,seb}-*.png` (3 + 11 + 17 = 31 ảnh)
  - `public/figures/it3120/v11-ext-m20-*.png` (8 ảnh)
  - `scripts/verify_math_it3190_v11.py` (30 kiểm chứng toán/lý thuyết IT3190 độc lập, giữ nguyên `scripts/verify_math_it3190.py`)
  - `tests/unit/swarm-b-content-regression.test.ts` (8 bài kiểm tra hồi quy nội dung v1.1)
  - `docs/swarm-b/*` (toàn bộ báo cáo & JSON định lượng Swarm B, không đụng `docs/content/` hay `docs/audit/`)
  - `logs/workers/*.log` (nhật ký tóm tắt PII-clean của các worker)
- **KHÔNG sửa (0 xung đột trực tiếp với Swarm A):** `src/app/`, `src/components/`, `src/features/`, `src/pages/`, CSS/tokens, `src/core/engine/`, `src/core/schemas/`, tầng Dexie/persistence, `docs/content/*` (gồm `PUBLICATION-MANIFEST.json`), `docs/audit/*`, `package.json`, `index.html`, và repo chính `/Users/huy/Documents/Web ôn thi/Exam Web`.
- **Luôn giữ untracked (đã chặn bởi `.gitignore`):** `.work/` (đặc biệt `.work/swarm-b/ocr/it3180-mat-072.json` chứa footer tên giảng viên trong slide Beamer thô; 0 PII sinh viên), `dist/`, `node_modules/`.

## 2. Tương thích Schema & `answerContractVersion`

- Giữ nguyên `schemaVersion: "1.0.0"` (`src/core/schemas/content.schema.ts`); `SubjectPackSchema.parse` PASS 100% qua `tests/unit/content-integrity.test.ts`.
- **220 câu hỏi baseline** đã được tăng `answerContractVersion` từ `1 → 2` (10 IT3190 + 23 IT3180 + 93 IT3120-A + 94 IT3120-B) bất cứ khi nào có thay đổi `correctOptionIds`, `verificationStatus`, `questionType`, hoặc danh sách `options[].id`. Cơ chế `detectAnswerContractStaleness()` trong `src/core/engine/grading.ts` sẽ tự động đánh dấu các bản lưu cũ cần đối chiếu lại mà không chấm sai âm thầm.
- **409 câu hỏi baseline** có chỉnh sửa (gồm nâng cấp giải thích/gợi ý/refs/text) và **422 câu hỏi mới** đều mang `contentVersion: "1.1.0"`.
- **Quy tắc chấm điểm an toàn:** 14 câu `CONFLICTING` và 19 câu `UNVERIFIED` đều có `correctOptionIds: []`; 118/118 `selfCheckQuestionIds` đều `VERIFIED` (đã giữ swap `it3180-les-04`: `m67-017 → m76-014` và `it3120-les-07`: `ck242k4-008 → ck232-013`).

## 3. Bảo toàn ID v1.0.0 & Đề xuất di trú Alias (v1.2 / Swarm A)

- Thực hiện **Option B (`#49`)**: toàn bộ **1.185 ID câu hỏi v1.0.0** được bảo toàn (0 xóa, 0 đổi tên) để không làm đứt bookmark, sổ lỗi hay lịch sử làm bài trong Dexie của người dùng v1.0.0.
- Toàn bộ **25 cặp** được lập chỉ mục tại [DUPLICATE-ALIAS-MAP.json](./DUPLICATE-ALIAS-MAP.json):
  - **16 cặp trùng chính xác (`jaccard = 1.0`, `triggersAuditWarn = true`, `16/16 VERIFIED ↔ VERIFIED`, `16/16 keyParity = true`):** 6 cặp IT3180 (`lms-197==202`, `198==206`, `199==200`, `201==205`, `203==204`, `lms-249==f71-023`) và 10 cặp IT3120 (8 cặp kíp 3 `ck222a/b` + `ck222a-003==ck211-002` + `ck222b-007==ck211-001`).
  - **6 cặp biến thể ngữ nghĩa / ảnh xáo trộn (`triggersAuditWarn = false`):** `f71-037 ↔ lms-218`, `m67-036 ↔ lms-185` (cùng `CONFLICTING`), `lms-172 ↔ lms-171`, `lms-193 ↔ lms-171`, `to242b-003 ↔ to242a-007`, `to242b-004 ↔ tt241-012` (cùng `PROVISIONAL`).
  - **3 cặp được đối chiếu thêm từ ghi chú `to242a/b` (KHÔNG phải mâu thuẫn đáp án):**
    - `to242a-015` vs `to242b-002`: cùng đáp án `VERIFIED`, chỉ khác từ ngữ (`"Phong cách thiết yếu"` vs `"Thông tin thiết yếu"`).
    - `to242a-003` vs `to242b-004`: **khác câu hỏi** (`to242a-003` hỏi ưu tiên giữ lại **"cao nhất"** → `Tên thuộc tính có giá trị nghiệp vụ`; `to242b-004` hỏi **"cuối cùng"** → `Phương thức tạo và hủy đối tượng`). Không được gộp alias hai ID này.
    - `to242a-011` vs `to242b-001`: **khác tập phương án** trong đề gốc `mat-036` (`Khái quát hóa`) vs `mat-037` (`Mở rộng`) cho sơ đồ ca sử dụng (CSD). Không nên tự động gộp alias.
- **Đề xuất v1.2:** thêm trường tùy chọn `aliasIds?: string[]` vào `QuestionSchema` và bước migrate Dexie ánh xạ `legacyId → canonicalId` trước khi rút gọn 16 cặp trùng chính xác.

## 4. Lưu ý vận hành cho đề mới `it3180-exam-20252-review197` (`it3180-mat-075`)

- `it3180-exam-20252-review197` (`SAMPLE_EXAM`, `197` câu MCQ `it3180-q-m75v11-001..197`, loại `#1` tự luận E-Learning) xuất phát từ **MS Forms trắng chưa nộp**, nên `answerKeyStatus` được gắn trung thực là **`NO_KEY`**.
- Trong 197 câu đó, **170 câu** đã được chứng minh & thẩm định độc lập 100% (`VERIFIED`, bằng `LECTURER_SLIDE_PROOF` hoặc `TEXTBOOK_OR_MATH_PROOF`) và **27 câu** giữ `PROVISIONAL` (`INDEPENDENT_SOLVE`). Bộ máy `grading.ts` tự động tách bạch thang điểm `VERIFIED` với `PROVISIONAL`; nếu Swarm A thêm badge UI cho `answerKeyStatus === 'NO_KEY'`, nên hiển thị rõ ghi chú rằng đáp án xác minh dựa trên slide/chứng minh độc lập chứ không phải barem MS Forms đã nộp.
- *Chi tiết nhỏ đồng nhất `evidenceType` (không chặn):* 132 câu Slice 1–2 (`m75v11-001..132`) gắn `sourceRefs[0].evidenceType = "EXAM_PAPER"`, còn 65 câu Slice 3 (`m75v11-133..197`) gắn `"QUIZ"` — cả hai đều hợp lệ theo schema.

## 5. Lỗi đọc-nhầm nhỏ ở script nền (read-only, chưa sửa trong Swarm B)

1. **`scripts/audit_content_quality.mjs:534,536` và `scripts/update_coverage_ledger.py:212`:** đọc `ctx.passage` và `ctx.sourceRef`, trong khi `SharedContextSchema` chuẩn (`src/core/schemas/content.schema.ts:453-462`) dùng `ctx.body` và `ctx.sourceRefs[]`. Hiện tại `validate-content.mjs` và `content-integrity.test.ts` đang kiểm đúng trường chuẩn.
2. **`scripts/generate-content-reports.mjs:589`:** chỉ cộng dồn `csEntriesByChapter` khi `cs.chapterId` (cấp sheet) có giá trị, bỏ qua `group.topicId`. Vì cả 7 cheat sheet của 3 môn đều là cheat sheet tổng hợp liên chương (`cs.chapterId` để trống), bảng theo chương trong `CONTENT-SUMMARY.json` hiển thị `cheatSheetEntries: 0` đồng loạt — không phải lỗi thiếu dữ liệu.
3. **Nên tránh xóa file `public/figures/` khi chưa dọn v1.2:** ảnh cũ của `it3190-q-ck211-033` (`it3190-fig-ck211-p06-01.png`) được giữ nguyên trên đĩa sau khi câu hỏi chuyển sang ảnh bảng sạch `v11-mv-ck211-033-table.png`.
4. **Chi tiết nhỏ không chặn do reviewer ghi nhận (backlog tùy chọn):** `it3120-q-ck221c-008` `correctReasoning` có 1 cụm `(opt-a)` (`disableOptionShuffle: true`, không kích hoạt cảnh báo audit); `m29v11-068`/`086` khai báo kích thước ảnh PDF nhúng gốc lệch `<2%` so với file PNG tái sử dụng trên đĩa (`738×349` vs `724×342`, `441×273` vs `438×266`).

## 6. Thứ tự ghép nhánh & lệnh làm mới sau khi merge vào `main`

1. Merge nhánh Swarm A trước (nếu có chỉnh UI/script) hoặc merge `feature/content-completion` bằng merge commit thường (`--no-ff`). Do phạm vi tách rời hoàn toàn, dự kiến **0 merge conflict**.
2. Chạy xác minh sau merge:
   ```bash
   node scripts/validate-content.mjs
   node scripts/audit_content_quality.mjs
   /opt/anaconda3/bin/python3 scripts/verify_math_it3190.py --self-test
   /opt/anaconda3/bin/python3 scripts/verify_math_it3190_v11.py
   npm run test && npm run typecheck && npm run build
   ```
3. *(Tùy chọn sau khi merge xong cả 2 nhánh)* Nếu muốn đồng bộ lại các báo cáo tổng dùng chung v1.0 tại `docs/content/` và `docs/audit/` (cần có `.work/ocr/summary.json` và `.work/parsed/parse-summary.json`), chạy:
   ```bash
   /opt/anaconda3/bin/python3 scripts/update_coverage_ledger.py
   node scripts/generate-content-reports.mjs
   node scripts/sync_readme_stats.mjs
   ```
   Lưu ý: `update_coverage_ledger.py` hiện phân loại theo heuristic tỉ lệ nên `docs/swarm-b/SOURCE-COVERAGE-LEDGER-FINAL.json` là bản đối chiếu chính xác hơn vì tích hợp đủ `materialDispositions` đã thẩm định.
4. **Tuyệt đối** không đổi `publicationStatus` trong `docs/content/PUBLICATION-MANIFEST.json` sang `APPROVED_PUBLIC` trước khi chủ dự án duyệt bản quyền & rà soát PII thủ công.
