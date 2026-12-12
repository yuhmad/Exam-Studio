# AGENTS.md — Exam Studio v1.0.0 Workspace Rules

Quy tắc bắt buộc cho mọi agent/worker làm việc trong repository **Exam Studio v1.0.0 — Final Exam Edition**.

- **Workspace root:** `/Users/huy/Documents/Web ôn thi/Exam Web`
  - Lưu ý macOS APFS dùng chuẩn **NFD** cho dấu tiếng Việt (`ôn` = `o` + `\u0302`). Luôn kiểm tra `pwd`, normalize Unicode (`unicodedata.normalize("NFC", ...)` khi hiển thị/so khớp ID, giữ nguyên path bytes khi mở file trên disk).
- **Ngôn ngữ giao tiếp:** Tiếng Việt (thuật ngữ kỹ thuật tiếng Anh chuẩn).

---

## 1. Strict Scope (Phạm vi cứng)

- **3 môn học duy nhất (ôn thi cuối kỳ):**
  - `it3190` — `IT3190` Nhập môn Học máy & Khai phá dữ liệu (Machine Learning & Data Mining)
  - `it3180` — `IT3180` Nhập môn Công nghệ phần mềm (Software Engineering)
  - `it3120` — `IT3120` Phân tích & Thiết kế Hệ thống (Systems Analysis & Design)
- **Loại trừ tuyệt đối (KHÔNG xây dựng):** nội dung DB/CSDL, SQL Lab, MySQL sandbox, SQL Runner, chế độ thi thực hành, chế độ thi giữa kỳ độc lập, chế độ tự luận độc lập, online code runner, thanh toán/subscription, chatbot AI trả phí, bộ cài desktop đa OS (`.sh`/`.cmd`/`.command`/local Node wrapper server).

---

## 2. Source-of-Truth Preservation (Bảo toàn dữ liệu gốc)

Các thư mục sau là **STRICTLY READ-ONLY** — cấm tuyệt đối di chuyển, đổi tên, sửa nội dung, xóa hoặc commit vào Git:

1. `CNPM IT3180/` (83 files, ~150 MB)
2. `ML&DM IT3190/` (20 files, ~55 MB)
3. `PTTKHT IT3120/` (38 files, ~40 MB)
4. Tham chiếu ngoài (nếu đọc):
   - `/Users/huy/Documents/CSDL/Database-exam-sql-lab`
   - `/Users/huy/Documents/CSDL/Database-exam-main`

Mọi bản trích xuất, hình ảnh crop, OCR text và subject pack phải xuất ra thư mục sản phẩm mới (`src/data/`, `public/figures/`, `docs/`, `scripts/`), không bao giờ ghi vào 3 thư mục tài liệu gốc.

---

## 3. Swarm & File Ownership Conventions

- **Dynamic Swarm Scheduling (Live Directive Update `2026-12-08` — `ADR-007`):**
  - **Cloud LLM implementation workers:** mục tiêu **8–12 implementation workers chạy song song** khi có đủ tác vụ độc lập (có thể vượt 12 nếu nền tảng, quota và hiệu quả điều phối cho phép).
  - **Không tính vào chỉ tiêu implementation worker:** `coordinator` / Orchestrator và passive `@monitor` (trạng thái `swarm_wait`).
  - **Lập lịch theo đồ thị phụ thuộc (dependency-aware scheduling):** khởi chạy tác vụ ngay khi dependency trực tiếp hoàn tất, không bị khóa cứng bởi rào chắn wave tuần tự (lockstep wave barriers). Vẫn giữ nguyên phạm vi sản phẩm, quy tắc xác minh đáp án và Release Gates `G0`–`G6`.
- **Tách biệt tài nguyên Cloud LLM vs Local Heavy Tools (`Apple M1 Pro`, `10 CPU / 16 GiB RAM`):**
  - Suy luận LLM chạy trên cloud nên được phép song song hóa cao (`8–12+` workers).
  - Tác vụ nặng trên máy cục bộ được **tiết lưu riêng** (mục tiêu tổng RAM <= ~11–12 GiB để tránh swap pressure): tối đa **`<= 2`** tiến trình nặng chạy đồng thời (Apple Vision OCR, render PDF DPI cao hàng loạt, Playwright headless Chromium, `vite build` production). Riêng Vision OCR hàng loạt trên PDF scan ưu tiên chạy **1 tiến trình tuần tự** (single-process sequential).
- **Quyền sở hữu file chặt chẽ:** mỗi worker chỉ ghi đúng danh sách file được giao trong brief. Hai worker không bao giờ sửa chung một file cùng lúc.
- **Git discipline:** KHÔNG chạy `git add` / `git commit` trong lúc các worker song song đang ghi file. Chỉ coordinator hoặc checkpoint owner mới stage/commit tại các checkpoint sạch sau khi kiểm tra `git status` và verify gate.
- **Worker logging:** mỗi worker ghi tóm tắt ngắn gọn (lệnh đã chạy, file tạo/sửa, kết quả verify, blockers) vào `logs/workers/<worker-name>.log`.
- **Không push / deploy / tạo repo remote** khi chưa có xác nhận rõ ràng của chủ dự án.

---

## 4. Stable ID Rules (Quy tắc ID bất biến)

ID được tạo tất định (deterministic), chỉ dùng chữ thường ASCII, số và dấu `-`, **không bao giờ đánh số lại** sau khi đã phát hành vào pack:

| Entity | Format | Ví dụ |
| --- | --- | --- |
| Subject | `it3190` \| `it3180` \| `it3120` | `it3190` |
| Source Material | `<subjectId>-mat-<3-digit>` | `it3190-mat-001` |
| Chapter | `<subjectId>-ch-<2-digit>` | `it3180-ch-03` |
| Topic | `<subjectId>-tp-<slug>` | `it3120-tp-use-case` |
| Lesson | `<subjectId>-les-<2-digit>-<slug>` | `it3190-les-04-svm` |
| Exam / Quiz Set | `<subjectId>-exam-<term>-<slug>` | `it3120-exam-20211-final` |
| Question | `<subjectId>-q-<sourceShort>-<seq>` | `it3180-q-lms242-014` |
| Figure / Diagram | `<subjectId>-fig-<matShort>-p<page>-<seq>` | `it3120-fig-m04-p12-01` |
| Flashcard | `<subjectId>-fc-<ch>-<seq>` | `it3190-fc-02-007` |

---

## 5. Content & Answer Verification Rules

- **CẤM bịa đáp án `VERIFIED`.** Mọi câu hỏi phải mang đúng một trong 4 trạng thái:
  - `VERIFIED`: có thể xác lập bằng ít nhất một cơ sở đáng tin cậy: (A) đáp án chính thức phù hợp kiến thức học thuật; (B) nội dung trực tiếp trong slide giảng dạy chính thức; (C) nguồn học thuật hoặc tài liệu kỹ thuật có thẩm quyền; (D) chứng minh toán học đầy đủ, kiểm tra độc lập được; (E) phép tính xác định có thể tái lập bằng công thức hoặc tính toán; hoặc (F) lập luận độc lập đầy đủ cùng bằng chứng học thuật đủ mạnh để loại trừ phương án sai. Điều kiện bắt buộc: đề và phương án đầy đủ/chính xác, giả thiết rõ, evidence hỗ trợ kết luận, không có mâu thuẫn chưa giải quyết. Thiếu answer key trong tài liệu gốc **không tự động** khiến câu thành `PROVISIONAL`.
  - `PROVISIONAL`: có lời giải hợp lý nhưng evidence chưa đủ mạnh để xác minh chắc chắn, hoặc kết luận còn phụ thuộc cách diễn giải, convention hay giả thiết chưa được xác lập. Gắn nhãn rõ trong UI.
  - `CONFLICTING`: nhiều nguồn đáng tin cậy mâu thuẫn, nhiều đáp án hợp lý cho câu chỉ nhận một đáp án, hoặc cách diễn đạt/convention tạo kết quả chưa phân giải. **Không** chọn bừa một đáp án làm chân lý; trình bày nguồn đối chiếu.
  - `UNVERIFIED`: chưa xác định được đáp án có đủ căn cứ, hoặc ảnh scan/OCR quá mờ, thiếu hình.
- **CẤM auto-grade câu `UNVERIFIED` hoặc `CONFLICTING`** như điểm trừ chính thức trong kỳ thi thử. Báo cáo điểm phải tách bạch số câu đã chấm tự động (`VERIFIED`, và tùy chọn tách riêng `PROVISIONAL`) với số câu chưa xác minh.
- **Provenance bắt buộc:** mỗi câu hỏi/định nghĩa/hình ảnh phải tham chiếu `materialId` + `page` cụ thể (hoặc `sourceOrigin` từ ledger).
- **Quyền công bố & PII:** không đưa file PDF chưa được duyệt bản quyền, danh sách MSSV (8 chữ số), email, số điện thoại, token/link LMS nhạy cảm vào Git hoặc bản deploy công khai.

---

## 6. Anti-Regression Checklist

Mọi thay đổi UI/state phải tự kiểm tra trước khi báo done (đối chiếu chi tiết tại `docs/architecture/DB-STUDIO-REGRESSIONS.md`):

- [ ] **Flexbox collapse:** dùng `min-w-0` / `min-h-0` cho flex/grid children chứa nội dung dài.
- [ ] **Scroll lock:** không khóa cuộn trang desktop/mobile do `overflow: hidden` lồng sai; modal đóng phải trả lại scroll.
- [ ] **Narrow main pane:** bọc công thức KaTeX dài, bảng rộng, URL dài trong container có `overflow-x: auto`.
- [ ] **Dismissible panels:** panel kết quả/giải thích/gợi ý/drawer phải đóng/thu gọn được mượt mà.
- [ ] **Draft preservation:** chuyển câu hỏi hoặc reload trang không làm mất đáp án đang chọn/nháp (Dexie/IndexedDB autosave).
- [ ] **Stale async guards:** dùng `AbortController` hoặc request token khi load PDF/pack/search bất đồng bộ.
- [ ] **Subject isolation:** chuyển môn (`IT3190` ↔ `IT3180` ↔ `IT3120`) không rò rỉ bộ lọc, tiến độ, sổ lỗi hay đề thi giữa các môn.
- [ ] **Clean runtime:** TypeScript `strict`, 0 console errors, 0 failed asset 404s.

---

## 7. Security & Secret Hygiene

- **CẤM** trích xuất credentials từ macOS Keychain, browser profiles, hoặc dự án khác.
- **CẤM** in/echo raw API token, OAuth token, mật khẩu vào source code, docs, logs hoặc board messages. Chỉ ghi trạng thái `SET` / `NOT_SET` hoặc redact (`[REDACTED]`).
- Custom PDF của người dùng chỉ lưu trong **browser IndexedDB**, tuyệt đối không upload lên Cloudflare hay bất kỳ server nào.

---

## 8. Tooling Hygiene & Verification

- **Fast search/outline:** ưu tiên `rg`, `git`, hoặc CLI `agy-fast`:
  ```bash
  node "/Users/huy/.gemini/config/plugins/agy-fast/dist/mcp-server.mjs" --cli --help
  ```
- **Đọc file tiết kiệm context:** dùng `read_file` song song theo khoảng dòng (`<= 200` dòng/lần); không đọc toàn bộ file lớn khi không cần; **không** nạp hàng loạt ảnh screenshot/trang PDF vào context.
- **Python PDF/Image extraction:** dùng `/opt/anaconda3/bin/python3` (Python 3.12.4, đã có sẵn `PyMuPDF 1.28.0` / `fitz`, `Pillow 10.3.0`, `openpyxl`, `lxml`, `bs4`). Không cài package global bừa bãi.
- **macOS native PDF & OCR:** dùng `swift` với `PDFKit` và `Vision` (`VNRecognizeTextRequest`, mã ngôn ngữ tiếng Việt là **`vi-VT`**).
- **Evidence before claims:** mọi báo cáo hoàn thành phải kèm lệnh verify đã chạy và output mới nhất.
