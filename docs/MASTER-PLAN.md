# MASTER PLAN — Exam Studio v1.0.0 (Waves 0–8)

Kế hoạch triển khai theo từng wave có gate vào/ra rõ ràng, tối ưu cho máy chủ cục bộ **Apple M1 Pro (10 cores, 16 GB RAM, macOS 26.0.1)**.

---

## 1. Concurrency & Resource Policy (Dynamic Swarm Scheduling)

*(Cập nhật theo Live Directive `2026-12-08` — xem `ADR-007` trong `docs/DECISIONS.md` và `AGENTS.md` §3.)*

- **Cloud LLM Implementation Workers (song song hóa cao):**
  - Mục tiêu **8–12 implementation workers hoạt động đồng thời** khi tồn tại các tác vụ độc lập theo đồ thị phụ thuộc (có thể mở rộng **> 12** nếu nền tảng, quota và hiệu quả điều phối cho phép).
  - **`coordinator` / Orchestrator và passive `@monitor` KHÔNG tính** vào chỉ tiêu implementation worker.
  - Thay thế rào chắn wave cứng (lockstep wave barriers) bằng **dependency-aware scheduling**: các tác vụ có quyền sở hữu file tách biệt được chạy song song ngay khi dependency trực tiếp hoàn tất (ví dụ: `W1-SCAFFOLD`, `W1-CONTRACTS`, `OPS-SCALE`, `OCR-MAT`, `EXT-IT3190/3180/3120`, `W2-UTILS`, `W2-UI-COMP` chạy đồng thời sau khi `G0` xong).
- **Local Heavy Tool Throttling (tách biệt trên `Apple M1 Pro`, `10 CPU / 16 GiB RAM`):**
  - Suy luận LLM diễn ra trên cloud nên không chiếm RAM cục bộ như công cụ build/OCR/browser.
  - Giới hạn riêng tác vụ cục bộ nặng RAM/CPU ở mức **`<= 2` tiến trình nặng đồng thời** (mục tiêu giữ tổng RAM host `<= ~11–12 GiB` để hạn chế swap pressure):
    - **Apple Vision OCR hàng loạt:** ưu tiên **`1` tiến trình tuần tự** (single-process sequential, do `@source-auditor` / `OCR-MAT` điều phối).
    - **Bulk high-DPI PDF rendering (`PyMuPDF` / `PDFKit`):** tối đa `1–2` job đồng thời, chỉ render các trang đề/quiz cần thiết (không bulk-render toàn bộ slide).
    - **Playwright headless Chromium (`~0.8–1.5 GiB/instance`):** tối đa `1–2` browser workers, không chồng chéo cùng `vite build` production nặng + OCR.
    - **Vite production build (`vite build`):** tối đa `1–2` tiến trình đồng thời.
  - Các tác vụ nhẹ trên CPU/RAM (đọc/ghi code, `fitz` text extraction đơn luồng, validate JSON/ESM, soạn pack/docs) chạy tự do theo số lượng cloud worker.
- **File Ownership & Release Gates bất biến:** giữ nguyên tuyệt đối disjoint file ownership (không 2 worker nào sửa cùng 1 file), quy tắc xác minh đáp án 4 mức, phạm vi 3 môn học và toàn bộ Release Gates `G0`–`G6`.
- **Git Checkpoint Policy:** không `git add`/`git commit` trong lúc workers đang ghi file song song. Tạo 1 commit checkpoint sạch tại các mốc đồng bộ giữa các phase/gate (`G0` → `G6`).

---

## 2. Wave Plan (Waves 0–8 — Logical Phases with Dependency-Aware Scheduling)

*Lưu ý: các Wave dưới đây là nhóm logic gắn với Release Gates `G0`–`G6`. Theo Dynamic Swarm Scheduling, tác vụ ở wave kế tiếp được kích hoạt sớm ngay khi dependency trực tiếp sẵn sàng và file ownership không giao nhau.*

| Wave | Tên Wave | Entry Gate | Exit Gate | Worker Roles (Dynamic 8–12+ cloud workers) | Deliverables chính |
| --- | --- | --- | --- | --- | --- |
| **Wave 0** | Discovery, Audit & Governance | Workspace raw materials present | **G0** | `source-auditor` (`W0-SRC`), `dbstudio-auditor` (`W0-DBS`), `env-architect` (`W0-ENV`) | `SOURCE-INVENTORY.{json,md}`, `SOURCE-COVERAGE-LEDGER.json`, `PUBLICATION-MANIFEST.json`, `PUBLICATION-REVIEW.md`, `DB-STUDIO-FEATURE-PARITY.md`, `DESIGN-SYSTEM-TOKENS.md`, `DB-STUDIO-REGRESSIONS.md`, `ENVIRONMENT-AND-CLOUDFLARE-AUDIT.md`, `.gitignore`, `AGENTS.md`, `PROJECT_CONTRACT.md`, `MASTER-PLAN.md`, `PROGRESS.md`, `DECISIONS.md`, `RISK-REGISTER.md`, `project-state.json`, `git init -b main`. |
| **Wave 1** | Architecture, Schemas & App Shell | G0 PASS | **G1** | `architect` (`W1-ARCH`), `shell-builder` (`W1-SHELL`) | `package.json`, `tsconfig.json` (strict), `vite.config.ts` (kèm middleware `/local-materials/...` read-only), `wrangler.jsonc`, Zod schemas (`subjectPack`, `materialManifest`, `backupExport`), Dexie DB schema + migrations, Ivory Light/Dark CSS tokens + 3 subject accents, layout shell + routing + empty-state smoke tests. |
| **Wave 2** | Source Extraction & Media Pipeline | G0 PASS (có thể song song nhẹ cuối W1) | **G2** | `ext-it3190`, `ext-it3180`, `ext-it3120` (hoặc 2 extractor + 1 media cropper) | Script Python (`PyMuPDF 1.28.0`) + Swift (`PDFKit` + `Vision` `vi-VT`) trích xuất text/trang cho tài liệu P0–P3, bảng mapping NFD→NFC, crop & nén hình ML/UML vào `public/figures/<subjectId>/`, cập nhật `SOURCE-COVERAGE-LEDGER.json`, log kiểm tra PII. |
| **Wave 3** | Subject Pack Authoring | G1 & G2 PASS | *(feeds W4)* | `author-it3190`, `author-it3180`, `author-it3120` | Dựng 3 subject packs modular (`src/data/packs/<subjectId>/`): syllabus/roadmap, chapter lessons (KaTeX + figure refs), cheat sheets, flashcards, original exams, curated question banks với `materialId` + `page` provenance và trạng thái ban đầu trung thực. |
| **Wave 4** | Independent Content Verification | W3 packs authored | **G3** | `verifier-it3190`, `verifier-it3180`, `verifier-it3120` *(độc lập với author)* | Đối chiếu chéo từng câu P0/P1 với đề gốc, key chính thức & slide; gán nhãn chuẩn `VERIFIED` / `PROVISIONAL` / `CONFLICTING` / `UNVERIFIED`; phát hiện & xử lý lỗi OCR/công thức/hình thiếu; chạy Zod pack validator + integrity check 100% pass. |
| **Wave 5** | Full Core App & Feature Parity | G1 PASS (dùng fixture trước, gắn real pack khi G3 PASS) | **G4** | `ui-core` (Hub, Roadmap, Theory, Cheat Sheet, Flashcards), `ui-engines` (Practice, Mock Exam, Mistake Notebook, Bookmarks, Backup), `ui-viewers` (Original Exam Viewer, PDF.js Viewer, Local Custom PDF IndexedDB) | Hoàn thiện đủ 12 nhóm tính năng (§04.1–§04.12), print CSS cheat sheet, phím tắt, keyboard focus/ARIA, subject isolation, responsive desktop/tablet/mobile, pass anti-regression checklist. |
| **Wave 6** | Automated Testing & Visual QA | G3 & G4 PASS | *(feeds W7)* | `qa-unit` (Vitest/schema/engine), `qa-e2e` (Playwright desktop+mobile + 18 screenshots), `qa-a11y-perf` (contrast/keyboard/bundle/console) | Suite Vitest pass, Playwright E2E pass trên Desktop & Mobile viewport, regression tests cho mọi lỗi từng gặp ở DB Studio, thu thập đủ 18 loại screenshot vào thư mục review. |
| **Wave 7** | Security, Publication Audit & Polish | W6 issues triaged | **G5** | `security-auditor` (`W7-SECURITY-PUB`), `polish-fixer` (`W7-POLISH`) | Quét secrets/tokens/PII toàn repo & `dist/`; kiểm chứng 100% file trong `PUBLICATION-MANIFEST.json` không rò rỉ PDF chưa duyệt; vá lỗi UI/UX/content phát hiện ở W6; chạy lại full verification suite (`tsc`, `eslint`, `vitest`, `build`, Playwright). |
| **Wave 8** | Cloudflare Dry-Run, Deploy & Handover | G5 PASS | **G6** | `release-engineer` (`W8-BUILD-DRYRUN`, `W8-DEPLOY-CF`, `W8-HANDOVER-ZIP`) | `wrangler deploy --dry-run` (và re-verify limits Cloudflare); live deploy Workers Static Assets (+ R2 nếu đã duyệt & bật billing) khi có credentials + xác nhận chủ dự án; smoke test live URL; đóng gói `Exam-Studio-v1.0.0-Final-Review.zip` + `SHA256SUMS.txt` + final release report theo Final Status Protocol. |

---

## 3. Content Batching Strategy (Waves 2–4)

1. **Thứ tự ưu tiên (Priority tiers):**
   - `P0_EXAM`: Đề thi cuối kỳ gốc, đề mẫu cuối kỳ (`ORIGINAL_FINAL_EXAM`, `SAMPLE_EXAM`).
   - `P1_QUIZ`: Quiz LMS tổng hợp & bộ đáp án (`LMS_QUIZ`, `QUIZ_ANSWER_KEY`, `ANSWER_KEY`).
   - `P2_SLIDE`: Slide bài giảng chính thức (`SLIDE`, `TEXTBOOK_OR_CHAPTER`) — nguồn chân lý để viết bài học, công thức, cheat sheet và kiểm chứng đáp án.
   - `P3_SUMMARY`: Tài liệu tóm tắt, bài tập, đề giữa kỳ tham khảo (`SUMMARY_NOTES`, `EXERCISE_OR_LAB`, `MIDTERM_EXAM`).
   - `P4_ADMIN`: Đề cương, thông báo, file hành chính (`SYLLABUS_OR_ADMIN`) — không đưa vào ngân hàng câu hỏi.
2. **Kích thước batch:**
   - **Extraction (W2):** `10–20` PDF/batch (tối đa `~150` trang OCR Vision/batch để dễ resume và kiểm soát RAM). Bỏ qua duplicate alias theo SHA-256 (chỉ trích xuất canonical file).
   - **Authoring (W3):** `30–50` câu hỏi hoặc `2–3` chương bài học mỗi file JSON slice, sau đó gộp bằng script build/merge tất định và validate bằng Zod.
   - **Verification (W4):** batch `40–60` câu hỏi/lần kiểm chứng; ghi `verificationNote` + `provenance` cho mọi câu được nâng lên `VERIFIED` hoặc gắn cờ `CONFLICTING`.
3. **Tách biệt Author & Verifier:** tác giả sinh pack không tự đóng dấu cuối cùng cho các câu có key cộng đồng; verifier độc lập kiểm tra mẫu + 100% câu mâu thuẫn/tính toán trước khi khóa Gate `G3`.

---

## 4. Handover ZIP Checklist (`Exam-Studio-v1.0.0-Final-Review.zip`)

Gói bàn giao cuối cùng đặt tại root (được `.gitignore` loại trừ khỏi Git) gồm:
- [ ] `RELEASE-REPORT.md` (kèm Final Status token, tóm tắt kiểm chứng, live URL nếu đã deploy, hướng dẫn chạy local & deploy Cloudflare).
- [ ] `PROJECT_CONTRACT.md`, `AGENTS.md`, `docs/MASTER-PLAN.md`, `docs/PROGRESS.md`, `docs/DECISIONS.md`, `docs/RISK-REGISTER.md`, `docs/project-state.json`.
- [ ] Toàn bộ báo cáo audit (`docs/audit/*`, `docs/architecture/*`, `docs/content/PUBLICATION-MANIFEST.json`, `docs/content/PUBLICATION-REVIEW.md`, báo cáo QA & verification coverage).
- [ ] Source code sạch (không kèm `node_modules/`, `.wrangler/`, `.env*`, `.git/` trừ khi được yêu cầu) + bản build `dist/` đã verify (chỉ chứa tài sản được phép phân phối).
- [ ] **KHÔNG** nhúng raw unreviewed PDF từ `CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/` trừ khi chủ dự án xác nhận rõ quyền phân phối.
- [ ] Thư mục `screenshots/` chứa đủ **18 loại screenshot** bên dưới.
- [ ] `SHA256SUMS.txt` sinh bởi `shasum -a 256` để kiểm toàn vẹn.

### 18 Required Screenshot Types

| # | Slug file gợi ý | Nội dung bắt buộc kiểm chứng |
| --- | --- | --- |
| 01 | `01-hub-desktop-light.png` | Multi-Subject Hub (Desktop, Ivory Light) hiển thị đủ 3 môn & readiness. |
| 02 | `02-hub-desktop-dark.png` | Multi-Subject Hub (Desktop, Ivory Dark) kiểm chứng contrast & accent. |
| 03 | `03-subject-it3190-overview.png` | Dashboard môn `IT3190` (ML&DM) với accent riêng & lộ trình. |
| 04 | `04-subject-it3180-overview.png` | Dashboard môn `IT3180` (CNPM) với accent riêng & lộ trình. |
| 05 | `05-subject-it3120-overview.png` | Dashboard môn `IT3120` (PTTKHT) với accent riêng & lộ trình. |
| 06 | `06-roadmap-coverage.png` | Study Roadmap & Syllabus Coverage theo chương + trọng số + filter. |
| 07 | `07-theory-katex-lesson.png` | Trang bài học lý thuyết có công thức KaTeX dài (scroll ngang gọn, không vỡ layout). |
| 08 | `08-figure-diagram-zoom.png` | Modal zoom hình vẽ ML / sơ đồ UML chất lượng rõ nét kèm caption nguồn. |
| 09 | `09-cheat-sheet-print.png` | Cheat Sheet / print preview layout (`@media print` emulation). |
| 10 | `10-flashcards-active.png` | Flashcards active recall (mặt lật đáp án + nút đánh giá mức độ nhớ). |
| 11 | `11-practice-verified-hint.png` | Practice Engine câu `VERIFIED` có step-by-step hint, giải thích & citation. |
| 12 | `12-practice-conflicting-honest.png` | Practice Engine câu `CONFLICTING` hoặc `UNVERIFIED` (minh bạch không auto-grade). |
| 13 | `13-mock-exam-active.png` | Mock Exam đang làm bài: đồng hồ, lưới câu hỏi, flag uncertain, autosave indicator. |
| 14 | `14-mock-exam-report.png` | Báo cáo kết quả thi thử: điểm tách bạch `VERIFIED`/non-verified + phân tích chương. |
| 15 | `15-original-exam-viewer.png` | Original Exam Viewer đối chiếu đề gốc & câu hỏi số hóa + nút nhảy trang PDF. |
| 16 | `16-pdf-document-viewer.png` | PDF.js Document Viewer mở tài liệu (toolbar zoom/page/search hoạt động). |
| 17 | `17-local-custom-pdf-indexeddb.png` | Local Custom PDF Uploader (file cá nhân lưu trong IndexedDB + mở xem + cảnh báo local-only). |
| 18 | `18-mistakes-backup-mobile.png` | Sổ lỗi / Bookmark / Export-Import & responsive Mobile viewport (`390x844`, không overflow ngang). *(Khuyến khích chụp thêm ảnh phụ `18b-mobile-exam.png`, `18c-backup-settings.png` nếu cần tách rõ.)* |
