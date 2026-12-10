# Regression & Automated QA Report — Exam Studio v1.3.0 (IT3100 OOP Expansion)

- **Ngày kiểm tra:** `2026-12-10`
- **Nhánh:** `feature/oop-expansion`
- **Phạm vi:** Toàn bộ 4 môn (`IT3190`, `IT3180`, `IT3120`, `IT3100`), gói dữ liệu `public/packs/`, bản build production `dist/`, unit/integration tests, Playwright E2E trên desktop & mobile Chromium, và kiểm tra không hồi quy 3 môn nền (baseline v1.2.x).
- **Kết luận chung:** **PASS** — 10/10 automated gates đạt `EXIT 0`, 8/8 Playwright E2E tests (desktop + mobile Chromium) PASS, 19/19 screenshots đã chụp sạch, 0 lỗi hồi quy trên 3 môn nền.

---

## 1. Tổng hợp 10 Cổng Kiểm Tra Tự Động (Automated Quality Gates)

| # | Cổng kiểm tra | Lệnh thực thi | Exit Code | Kết quả đo được |
| --- | --- | --- | :---: | --- |
| 1 | CSS Design Tokens | `npm run check:tokens` | `0` | **PASS** — `5130` refs (`151` unique) trên `14` CSS + `99` TS(X); `129` tokens.css + `25` scoped; `0` undefined |
| 2 | TypeScript (App + Worker) | `npm run typecheck` | `0` | **PASS** — `tsc --noEmit && tsc -p tsconfig.worker.json --noEmit`, `0` errors |
| 3 | ESLint | `npm run lint` | `0` | **PASS** — `0` errors (`4` warnings pre-existing `react-refresh/only-export-components` ở `MathText.tsx` [3] và `SourceViewerSplitLayout.tsx` [1]); `tests/e2e/it3100-oop.spec.ts` `0` errors / `0` warnings |
| 4 | Unit & Integration Tests | `npm run test` | `0` | **PASS** — `18/18` test files, `233/233` tests PASS (gồm `tests/unit/it3100-grading.test.ts` 13/13 & `tests/integration/v13-sync-compat.test.ts` 8/8 suites S1–S18) |
| 5 | Content Schema Validation | `npm run validate:content` | `0` | **PASS** — `2,092` câu hỏi trên 4 môn, `0` errors, `0` warnings |
| 6 | Content Quality & KaTeX Audit | `node scripts/audit_content_quality.mjs` | `0` | **PASS** — `it3100`: `ERROR=0 \| WARN=0 \| INFO=0 \| KaTeX=35`; toàn hệ thống 4 môn: `ERROR=0 \| WARN=16 \| INFO=3 \| KaTeX=5574 \| Figures=500` |
| 7 | Baseline 3-Subject Non-Regression | `node scripts/compare-baseline-manifest.mjs` | `0` | **PASS** — `27/27` baseline pack SHA-256 không đổi, `2,186` stable IDs bảo toàn, `1,507` đáp án `VERIFIED` không đổi, `failures=0` |
| 8 | Production Build | `npm run build` | `0` | **PASS** — `dist/` build thành công trong `3.56s` |
| 9 | Dist Hygiene & Publication Policy | `node scripts/check-dist-hygiene.mjs --dir dist --json` | `0` | **PASS** — `ok: true`, `740/20,000` files, `47,688,658 B` (`45.48 MiB`), max file `packs/it3180/questions.json` (`5.73 MiB <= 25 MiB`), `0` IT3100 PDFs trong `dist/`, `0` warnings, `0` failures |
| 10 | Runtime Dependency Audit | `npm audit --omit=dev` | `0` | **PASS** — `found 0 vulnerabilities` |

---

## 2. Kiểm Chứng Không Hồi Quy 3 Môn Nền (`IT3190`, `IT3180`, `IT3120`)

1. **Toàn vẹn dữ liệu tĩnh (`compare-baseline-manifest.mjs`):**
   - Toàn bộ **27/27** file JSON pack của `it3190`, `it3180`, `it3120` có SHA-256 trùng khớp 100% với manifest baseline v1.2.x.
   - **2,186** stable IDs (chapters, topics, lessons, exams, questions, flashcards, figures, cheat sheets, materials) không bị xóa hoặc đánh số lại.
   - **1,507** câu hỏi trạng thái `VERIFIED` của 3 môn nền không bị thay đổi đáp án, và **139** tài liệu `APPROVED_PUBLIC` baseline giữ nguyên.
2. **Toàn vẹn gói nội dung v1.3.0 (4 môn):**
   - **IT3100 (mới):** 12 chương, 36 chủ đề, 13 bài học (gồm bài `it3100-les-13-java-traps`), 485 câu hỏi (`413 VERIFIED`, `63 PROVISIONAL`, `9 CONFLICTING`, `0 UNVERIFIED`; phân loại: `327 single_choice`, `80 multiple_choice`, `25 true_false`, `21 short_answer`, `32 written_code` tất cả `SELF_CHECK`), 18 bộ đề, 126 flashcards, 3 cheat sheets (41 mục), 56 tài liệu catalog (`0 APPROVED_PUBLIC`).
   - **Tổng hợp 4 môn:** `2,092` câu hỏi (`1,920 VERIFIED`), `60` bộ đề, `57` bài học, `371` flashcards, `10` cheat sheets (`172` mục), `197` tài liệu, `500` hình vẽ.
3. **Runtime Regression (E2E-04):**
   - Chuyển đổi qua lại từ `IT3100` sang `IT3190` / `IT3180` / `IT3120` không rò rỉ bộ lọc, tiến độ, sổ lỗi hay trạng thái bài thi; trang luyện tập môn nền tải sạch với `0` console errors, `0` page errors và `0` 404 assets.

---

## 3. Kết Quả Playwright E2E (`tests/e2e/it3100-oop.spec.ts`)

Chạy trên production preview (`dist/`) với `--workers=1`:

```bash
npx playwright test tests/e2e/it3100-oop.spec.ts --workers=1
# Result: 8 passed (30.3s) — PLAYWRIGHT_EXIT=0
```

| Test Case | Desktop Chromium (`1440×900`) | Mobile Chromium (`390×844`) | Nội dung xác minh |
| --- | :---: | :---: | --- |
| **E2E-01** | **PASS** (1.6s) | **PASS** | Home hiển thị đủ 4 môn (`IT3190`, `IT3180`, `IT3120`, `IT3100`), tổng quan OOP, lộ trình 12 chương + bài bẫy Java (`it3100-les-13-java-traps`), `0px` tràn ngang mobile. |
| **E2E-02** | **PASS** (4.7s) | **PASS** (4.6s) | Luyện tập đầy đủ 5 định dạng câu hỏi IT3100: `single_choice`, `multiple_choice` (chấm all-or-nothing), phân tích mã Java (`CodeBlockView`), `short_answer` + giữ nháp qua reload, `written_code` (`SELF_CHECK`) + giữ nháp qua reload, và sổ lỗi (Wrong-Answer Review). |
| **E2E-03** | **PASS** (2.8s) | **PASS** (553ms) | Thi thử chuẩn IT3100 (`45 MCQ + 1–2 tự luận / 70 phút`), chế độ đóng sách (closed-book), lưu & khôi phục phiên qua reload (câu 1 + câu tự luận), nộp bài qua hộp thoại xác nhận (`Xác nhận nộp bài`), trang kết quả tách bạch điểm trắc nghiệm và phần tự luận `SELF_CHECK`. |
| **E2E-04** | **PASS** | **PASS** (2.5s) | Original Exam Viewer hiển thị provenance `LOCAL_ONLY` không phát sinh 404 PDF, Flashcards, Cheat Sheet, Dark Mode, trạng thái Cloud Sync Guest Mode (`0` call `/api/sync/*`), và hồi quy sang môn nền hiện có. |

- **Runtime cleanliness (mọi test):** `0` uncaught `pageerror`, `0` unexpected `console.error`, `0` asset 404s, `0` horizontal overflow trên cả desktop `1440×900` và mobile `390×844`.
- *(Ghi chú: trong môi trường `vite preview` cục bộ không chạy Worker ở `127.0.0.1:8787`, chỉ có probe `/api/auth/session` được allowlist vì proxy cục bộ không gắn backend; các request `/api/sync/*` được kiểm chứng chặt là `0`.)*

---

## 4. Danh Mục 19 Screenshots Bằng Chứng (`docs/v1.3/screenshots/`)

Toàn bộ **19/19** ảnh chụp màn hình đều không rỗng và không chứa PII/secret:

| # | Tên file | Kích thước | Màn hình kiểm chứng |
| --- | --- | ---: | --- |
| 01 | `01-home-4-subjects-desktop.png` | 70K | Trang chủ 4 môn học (Desktop `1440×900`) |
| 02 | `02-home-4-subjects-mobile.png` | 151K | Trang chủ 4 môn học (Mobile `390×844`, `0px` tràn ngang) |
| 03 | `03-oop-overview.png` | 68K | Trang tổng quan môn IT3100 OOP |
| 04 | `04-oop-learning-path.png` | 137K | Lộ trình học 12 chương + bài bẫy Java |
| 05 | `05-oop-single-choice.png` | 107K | Luyện tập câu hỏi trắc nghiệm 1 đáp án (`single_choice`) |
| 06 | `06-oop-multiple-choice.png` | 108K | Luyện tập câu hỏi nhiều đáp án (`multiple_choice`) |
| 07 | `07-oop-java-code-analysis.png` | 113K | Câu hỏi đọc hiểu & phân tích mã Java (`CodeBlockView`) |
| 08 | `08-oop-short-answer.png` | 115K | Câu hỏi điền đáp án ngắn (`short_answer`) + bảo toàn nháp |
| 09 | `09-oop-written-code.png` | 205K | Câu hỏi tự luận viết mã Java (`written_code` / `SELF_CHECK`) |
| 10 | `10-oop-mock-setup.png` | 174K | Thiết lập phòng thi thử IT3100 (cấu trúc đề chuẩn 70 phút) |
| 11 | `11-oop-mock-exam.png` | 147K | Giao diện làm bài thi thử đóng sách + điều hướng câu hỏi |
| 12 | `12-oop-exam-results.png` | 183K | Trang kết quả thi thử tách bạch trắc nghiệm & tự luận `SELF_CHECK` |
| 13 | `13-oop-original-exam-viewer.png` | 29K | Trình xem đề gốc IT3100 với nhãn nguồn `LOCAL_ONLY` (0 lỗi 404 PDF) |
| 14 | `14-oop-flashcards.png` | 70K | Thẻ ghi nhớ (Flashcards) IT3100 |
| 15 | `15-oop-cheatsheet.png` | 206K | Tờ công thức / Cheat Sheet OOP & Java |
| 16 | `16-oop-wrong-answer-review.png` | 109K | Sổ lỗi sai (Wrong-Answer Review) cách ly theo môn IT3100 |
| 17 | `17-oop-dark-mode.png` | 68K | Giao diện chế độ tối (Dark Mode) trên môn IT3100 |
| 18 | `18-cloud-sync-status.png` | 149K | Trạng thái Cloud Sync ở chế độ Khách (Guest Mode) |
| 19 | `19-existing-subject-regression.png` | 80K | Kiểm tra hồi quy chuyển về môn nền hiện có (`IT3190`/`IT3180`/`IT3120`) |
