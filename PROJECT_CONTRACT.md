# PROJECT CONTRACT — Exam Studio v1.0.0 (Final Exam Edition)

- **Version:** `1.0.0`
- **Edition:** Final Exam Edition (Web SPA)
- **Status:** Active Governance Contract (initialized Wave 0 — `2026-12-08`)
- **Primary Deployment Target:** Cloudflare Workers Static Assets (+ optional Cloudflare R2 for approved raw PDFs)

---

## 1. Product Identity

**Exam Studio** là ứng dụng web ôn thi **cuối kỳ** đa môn dạng static-first SPA dành cho sinh viên Bách khoa (HUST). Ứng dụng kế thừa độ tin cậy, tốc độ, tính kỷ luật của **DB Studio** (bảng màu học thuật Ivory Light / Ivory Dark, luyện tập sâu, thi thử sát thực tế, lưu tiến độ local), đồng thời tái kiến trúc hoàn toàn cho mô hình **đa môn học**, bản sắc thị giác học thuật riêng biệt với accent nhẹ theo từng môn, và triển khai thuần web trên Cloudflare.

### Nguyên tắc cốt lõi
1. **Truthful over flashy:** minh bạch nguồn tài liệu (`materialId` + số trang) và mức độ xác minh đáp án; không bao giờ bịa đáp án `VERIFIED`.
2. **Offline-friendly & privacy-first:** tiến độ học, sổ lỗi, bookmark và PDF cá nhân của người dùng lưu hoàn toàn trên trình duyệt (IndexedDB/Dexie).
3. **Final-exam focused:** mọi luồng UI tối ưu cho việc hệ thống hóa kiến thức, luyện đề cũ/quiz LMS và thi thử cuối kỳ có bấm giờ.
4. **Rights-respecting distribution:** tách biệt app/JSON pack với kho PDF gốc; chỉ phát hành công khai PDF khi có quyền phân phối rõ ràng và sạch PII.

---

## 2. Required Subjects (Đúng 3 môn học)

| Subject ID | Mã HP | Tên môn học (VI / EN) | Thư mục nguồn (Read-Only) | Quy mô thô (W0 stat) |
| --- | --- | --- | --- | --- |
| `it3190` | `IT3190` | Nhập môn Học máy & Khai phá dữ liệu / Machine Learning & Data Mining | `ML&DM IT3190/` | 20 files (~55 MB) |
| `it3180` | `IT3180` | Nhập môn Công nghệ phần mềm / Software Engineering | `CNPM IT3180/` | 83 files (~150 MB) |
| `it3120` | `IT3120` | Phân tích & Thiết kế Hệ thống / Systems Analysis & Design | `PTTKHT IT3120/` | 38 files (~40 MB) |

*Lưu ý: số liệu phân loại chi tiết (unique/duplicate, số trang PDF, scan/text, đề thi/quiz/slide) lấy từ `docs/audit/SOURCE-INVENTORY.json` sau khi `W0-SRC` hoàn tất.*

---

## 3. Explicit Exclusions (Ngoài phạm vi v1.0.0)

Các hạng mục sau **KHÔNG** có mặt trong Exam Studio v1.0.0:
- Nội dung môn Cơ sở dữ liệu (DB / CSDL).
- SQL Lab, MySQL sandbox, SQL Runner hoặc trình biên dịch/chạy code trực tuyến (code runner).
- Chế độ thi thực hành (practical exam).
- Chế độ thi giữa kỳ độc lập (standalone midterm mode) — tài liệu giữa kỳ nếu tồn tại trong kho nguồn chỉ gắn nhãn tham khảo, không tách mode riêng.
- Chế độ thi tự luận độc lập (standalone essay grading mode).
- Thanh toán, gói trả phí, cổng billing, tài khoản đăng nhập server-side.
- Chatbot AI trả phí hoặc runtime gọi API key trả phí từ client.
- Bộ cài đặt desktop đa hệ điều hành (`.sh`, `.cmd`, `.command`, Electron, local Node launcher server).

---

## 4. Mandatory Feature Groups (§04.1 – §04.12)

Mọi nhóm tính năng sau là **bắt buộc** để đạt Gate `G4`:

| Mã | Nhóm tính năng | Yêu cầu cốt lõi |
| --- | --- | --- |
| **§04.1** | Multi-Subject Hub & Subject Switcher | Trang tổng quan 3 môn (tiến độ, readiness, tiếp tục phiên gần nhất), bộ chuyển môn nhanh trên shell, cô lập hoàn toàn state/bộ lọc/dữ liệu theo `subjectId`, accent màu riêng tinh tế cho từng môn. |
| **§04.2** | Study Roadmap & Syllabus Coverage | Lộ trình ôn tập theo chương/chủ đề gắn trọng số thi cuối kỳ, % hoàn thành, số câu hỏi sẵn có (theo verification status), liên kết nhanh tới bài học / luyện tập / đề gốc. |
| **§04.3** | Knowledge & Theory Library | Bài học tóm tắt chuẩn học thuật theo chương, công thức toán KaTeX (cuộn ngang an toàn), hình vẽ ML/UML zoomable (pan/zoom modal), ví dụ minh họa, trích dẫn slide nguồn chính xác (`materialId`, trang). |
| **§04.4** | Printable Cheat Sheet | Bảng tóm tắt công thức, định nghĩa, mô hình, sơ đồ trọng tâm cô đọng theo môn; bộ lọc nhanh; stylesheet `@media print` sạch sẽ để in hoặc xuất PDF. |
| **§04.5** | Flashcards & Active Recall | Thẻ ghi nhớ lật 2 mặt theo chương, đánh giá mức độ nhớ (Again / Hard / Good / Easy hoặc tương đương), điều hướng phím tắt, chế độ ôn thẻ yếu, lưu lịch sử local. |
| **§04.6** | Practice Engine | Luyện tập câu hỏi (MCQ đơn/đa lựa chọn, đúng/sai, câu hỏi tính toán/khái niệm tự đối chiếu tùy đề); lọc theo chương, loại nguồn, trạng thái xác minh, độ khó, chưa làm/làm sai/đã bookmark; gợi ý từng bước (step-by-step hints); chấm từng câu & giải thích chi tiết kèm nguồn; bảo toàn nháp khi chuyển câu; làm lại; xuất/ghi nhận báo lỗi câu hỏi; khôi phục phiên học. |
| **§04.7** | Final Mock Exam Engine | Thi thử cuối kỳ bấm giờ (từ đề gốc/đề tuyển chọn hoặc sinh đề theo ma trận chương); đồng hồ đếm ngược; lưới điều hướng câu hỏi; gắn cờ phân vân (flag uncertain); autosave liên tục vào IndexedDB & khôi phục sau reload; hộp thoại xác nhận nộp bài; tự động nộp khi hết giờ; báo cáo điểm trung thực tách riêng câu `VERIFIED` / `PROVISIONAL` / không chấm tự động; phân tích theo chương; chế độ xem lại bài làm; lịch sử & so sánh các lần thi. |
| **§04.8** | Original Exam Viewer | Xem đề thi gốc / quiz LMS gốc gắn kết trực tiếp với danh sách câu hỏi đã số hóa, nhảy thẳng tới đúng trang PDF nguồn, bảng đối chiếu provenance & verification badge, nút quay lại đúng câu hỏi (deep link). |
| **§04.9** | Source Materials & PDF Document Viewer | Thư viện tài liệu theo môn tích hợp **PDF.js** (nhảy trang, zoom, fit width/page, tìm kiếm text, outline nếu có), hỗ trợ HTTP Range request (R2 ở production, middleware `/local-materials/...` read-only ở local dev). Tài liệu đang `PENDING_OWNER_REVIEW` / `HOLD_PRIVACY` hiển thị thông báo quyền công bố minh bạch thay vì link lỗi 404. |
| **§04.10** | Local Custom PDF Uploader | Cho phép người dùng tự nạp file PDF ôn tập cá nhân từ máy (drag & drop / file picker), lưu **duy nhất trong browser IndexedDB** (không bao giờ gửi qua mạng/Cloudflare), mở trực tiếp bằng PDF.js viewer, đánh dấu trang, xem dung lượng đang dùng và xóa khi cần. |
| **§04.11** | Mistake Notebook & Bookmark System | Sổ tay lỗi sai tự động ghi nhận câu làm sai khi chấm (có số lần sai, lần sai gần nhất), hệ thống bookmark kèm ghi chú cá nhân, lọc theo môn/chương/trạng thái, hàng đợi ôn lại 1-click và đánh dấu đã khắc phục. |
| **§04.12** | Progress Persistence, Backup & UX/A11y | Lưu trữ Dexie/IndexedDB có `schemaVersion`; export JSON sao lưu có version & import kiểm tra bằng Zod với cảnh báo ghi đè/gộp và migration; theme Ivory Light / Ivory Dark; responsive desktop/tablet/mobile; phím tắt; ARIA/focus rings/contrast chuẩn mực; trang hướng dẫn sử dụng & minh bạch phương pháp xác minh đáp án. |

---

## 5. Tech Stack

- **UI & Build:** React + TypeScript (`strict: true`) + Vite + React Router (SPA client-side routing)
- **Persistence:** Dexie (IndexedDB) + `localStorage` tối thiểu cho UI preference (theme, sidebar state)
- **Math & Diagrams:** KaTeX (bundle local fonts/CSS) + viewer ảnh/SVG zoomable tối ưu (`webp`/`png`/`svg`)
- **PDF Viewing:** PDF.js (`pdfjs-dist`, worker đóng gói local trong bundle)
- **Schema Validation:** Zod (validate subject packs khi build/test và JSON import ở runtime)
- **Testing & QA:** Vitest + Testing Library (unit/engine/schema) + Playwright (E2E desktop/mobile + screenshot matrix)
- **Hosting:** Cloudflare Workers Static Assets (`wrangler.jsonc`, `assets.directory: "./dist"`, `not_found_handling: "single-page-application"`) + optional Cloudflare R2 (PDF đã duyệt quyền công bố)

---

## 6. Data Contracts

### 6.1 Source Types (`sourceType`)
`ORIGINAL_FINAL_EXAM` | `SAMPLE_EXAM` | `LMS_QUIZ` | `QUIZ_ANSWER_KEY` | `ANSWER_KEY` | `SLIDE` | `TEXTBOOK_OR_CHAPTER` | `SUMMARY_NOTES` | `EXERCISE_OR_LAB` | `MIDTERM_EXAM` *(chỉ tham khảo)* | `SYLLABUS_OR_ADMIN` | `LOCAL_USER_PDF`

### 6.2 Answer Verification Statuses (`verificationStatus`)
| Status | Ý nghĩa | Quy tắc hiển thị & chấm điểm |
| --- | --- | --- |
| `VERIFIED` | Đáp án xác nhận từ key chính thức hoặc chứng minh rõ từ slide/giáo trình gốc, đã review độc lập, không mâu thuẫn. | Badge xanh xác minh; **được chấm điểm tự động chính thức**. |
| `PROVISIONAL` | Từ 1 nguồn cộng đồng/sinh viên hoặc suy luận hợp lý nhưng thiếu key chính thức. | Badge cảnh báo nhẹ + nguồn; hiển thị tách bạch khỏi điểm `VERIFIED` trong báo cáo thi thử. |
| `CONFLICTING` | Nhiều nguồn key bất đồng hoặc key trái slide/công thức chuẩn. | Badge mâu thuẫn; **KHÔNG auto-grade**; bắt buộc hiển thị các phương án đối chiếu & lý do. |
| `UNVERIFIED` | Chưa có key đáng tin cậy / scan mờ / thiếu hình ảnh gốc. | Badge chưa xác minh; **KHÔNG auto-grade**; chỉ mở chế độ tự đọc/tự kiểm tra. |

### 6.3 Publication Statuses (`publicationStatus`)
`APPROVED_OPEN_LICENSE` | `APPROVED_OWNER_CONFIRMED` | `PENDING_OWNER_REVIEW` | `HOLD_PRIVACY` | `HOLD_COPYRIGHT` | `DUPLICATE_ALIAS` | `LOCAL_ONLY`

---

## 7. Release Gates (G0 – G6)

| Gate | Tên Gate | Wave | Tiêu chí vượt qua bắt buộc |
| --- | --- | --- | --- |
| **G0** | Discovery, Env & Governance Ready | Wave 0 | Hoàn tất `SOURCE-INVENTORY`, `SOURCE-COVERAGE-LEDGER`, `PUBLICATION-MANIFEST`, audit DB Studio (`PARITY`, `TOKENS`, `REGRESSIONS`), `ENVIRONMENT-AND-CLOUDFLARE-AUDIT`, đủ governance files, `.gitignore` chặn 3 thư mục thô, `git init -b main`. |
| **G1** | Architecture & App Shell Ready | Wave 1 | Scaffold React+TS strict+Vite+Dexie+KaTeX+PDF.js+Zod, local read-only `/local-materials/...` middleware, design tokens Ivory Light/Dark, `wrangler.jsonc`, `tsc`/`lint`/`build` xanh. |
| **G2** | Extraction & Media Pipeline Ready | Wave 2 | Trích xuất/OCR tất định cho tài liệu ưu tiên (P0–P3), crop/tối ưu hình ML/UML, cập nhật `SOURCE-COVERAGE-LEDGER`, quét sạch PII. |
| **G3** | Subject Packs Authored & Verified | Wave 3–4 | Đủ 3 subject packs (`it3190`, `it3180`, `it3120`) hợp lệ Zod, review xác minh độc lập, provenance đầy đủ, 0 nhãn `VERIFIED` giả mạo. |
| **G4** | Feature Parity & Core App Complete | Wave 5 | Đầy đủ 12 nhóm tính năng (§04.1–§04.12), Ivory Light/Dark, print CSS cheat sheet, responsive desktop/tablet/mobile, pass anti-regression checklist. |
| **G5** | QA, Visual & Security Audit Passed | Wave 6–7 | `tsc`, `eslint`, `vitest`, Playwright E2E pass 100%, 0 console/page/404 errors, chụp & duyệt đủ 18 loại screenshot, kiểm tra a11y/perf, quét secret/PII sạch, thực thi `PUBLICATION-MANIFEST`. |
| **G6** | Deployment & Handover Complete | Wave 8 | `wrangler deploy --dry-run` pass; live deploy Cloudflare (nếu có credentials + owner approval); đóng gói `Exam-Studio-v1.0.0-Final-Review.zip` + SHA-256 checksums + báo cáo tổng kết. |

---

## 8. Definition of Done (v1.0.0)

1. Vượt qua đầy đủ các gate từ `G0` đến `G5` với bằng chứng lệnh chạy mới nhất.
2. Không có bất kỳ sửa đổi nào trong `CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/` và các thư mục DB Studio.
3. Không có secrets, API tokens, PII nhạy cảm hay PDF chưa được duyệt quyền công bố trong Git hoặc bundle deploy.
4. Tất cả tài liệu quản trị (`PROGRESS.md`, `DECISIONS.md`, `RISK-REGISTER.md`, `project-state.json`) đồng bộ với thực tế cuối cùng.
5. `Exam-Studio-v1.0.0-Final-Review.zip` hợp lệ, giải nén được, kèm checksum và đủ 18 loại screenshot kiểm chứng.

---

## 9. Final Status Protocol

Khi kết thúc dự án, báo cáo cuối cùng **bắt buộc** kết luận bằng đúng **một** trong ba mã trạng thái sau:

- **`EXAM_STUDIO_V1_0_0_PRODUCTION_DEPLOYED_AND_VERIFIED`**
  - Dùng khi: `G0`–`G6` đều `PASS`, ứng dụng đã deploy live lên Cloudflare Workers Static Assets (và R2 nếu áp dụng) với URL công khai đã smoke-test xanh (HTTP 200, SPA deep-link fallback, asset load, 0 console error), kèm gói handover ZIP.
- **`EXAM_STUDIO_V1_0_0_PRODUCTION_READY_AWAITING_AUTHORIZATION`**
  - Dùng khi: `G0`–`G5` đều `PASS`, `build` + `wrangler deploy --dry-run` (nếu cài) + gói handover ZIP đều hoàn tất, **nhưng** dừng trước bước live deploy/push vì thiếu credentials Cloudflare, chưa kích hoạt billing card R2, hoặc đang chờ chủ dự án phê duyệt quyền công bố / cấp phép deploy.
- **`EXAM_STUDIO_PARTIAL_COMPLETION_WITH_DOCUMENTED_BLOCKERS`**
  - Dùng khi: một hoặc nhiều gate từ `G0`–`G5` chưa `PASS`, còn tính năng/nội dung/test dang dở; bắt buộc liệt kê chính xác gate nào fail, blocker cụ thể, bằng chứng và bước tiếp theo.

---

## 10. Governance Amendment — Dynamic Swarm Scaling (`2026-12-08`)

Bản sửa đổi vận hành này cập nhật **chỉ** cơ chế điều phối swarm (không làm thay đổi phạm vi 3 môn học, danh sách loại trừ §3, 12 nhóm tính năng bắt buộc §4, quy tắc xác minh đáp án §6, Release Gates `G0`–`G6` §7, Definition of Done §8, hay Final Status Protocol §9):

1. **Thay thế giới hạn cứng 3 workers bằng Dynamic Swarm Scheduling:** mục tiêu **8–12 cloud implementation workers chạy song song** khi có đủ tác vụ độc lập (có thể vượt 12 nếu nền tảng, quota và hiệu suất cho phép).
2. **Cách đếm worker:** `coordinator` / Orchestrator và passive `@monitor` **không** tính vào chỉ tiêu implementation worker.
3. **Tách biệt Cloud LLM Inference và Local Heavy Tool Execution (`10 CPU / 16 GiB RAM`):** cho phép song song hóa cao các worker suy luận LLM, đồng thời tiết lưu riêng tác vụ cục bộ nặng RAM/CPU (**`<= 2`** tiến trình đồng thời cho OCR, render PDF DPI cao hàng loạt, Playwright Chromium, hoặc Vite production build; ưu tiên 1 tiến trình tuần tự cho Vision OCR hàng loạt).
4. **Lập lịch theo phụ thuộc (dependency-aware):** kích hoạt ngay các tác vụ đã thỏa mãn dependency trực tiếp thay vì chờ khóa cứng toàn bộ wave, đồng thời **giữ nguyên tuyệt đối** quy tắc disjoint file ownership và git checkpoint hygiene.
5. **Tham chiếu quyết định kiến trúc:** `docs/DECISIONS.md` (`ADR-007`), `AGENTS.md` (§3), `docs/MASTER-PLAN.md` (§1), `docs/project-state.json` (`schedulingPolicy`).
