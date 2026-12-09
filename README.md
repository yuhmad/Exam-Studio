# Exam Studio v1.1.0 — Final Exam Edition

**Exam Studio** là ứng dụng web ôn thi **cuối kỳ** đa môn dạng **static-first SPA** (React + TypeScript + Vite + Dexie IndexedDB + KaTeX + PDF.js), thiết kế theo phong cách học thuật **Ivory Light / Ivory Dark** gọn gàng, tốc độ cao và minh bạch tuyệt đối nguồn tài liệu cũng như độ tin cậy của đáp án.

> **Live Production URL:** **https://exam-studio.exam-studio.workers.dev** *(Cloudflare Workers Static Assets — Option B+, `$0` Free Tier, version `c923e68e-602f-45d4-8341-7c26d7cfd5a5`)*  
> **GitHub Repository:** **https://github.com/yuhmad/Exam-Studio** *(tài khoản GitHub `yuhmad`, nhãn keyring `gh` cũ `StayCooI`; 0 tệp PDF/DOCX gốc trong repo)*

---

## 1. Phạm vi 3 môn học & Loại trừ

### 3 môn học được hỗ trợ (ôn thi cuối kỳ)

| Subject ID | Mã học phần | Tên học phần (Tiếng Việt / Tiếng Anh) | Accent giao diện | Thư mục nguồn cục bộ *(Read-Only, gitignored)* |
| --- | --- | --- | --- | --- |
| `it3190` | **IT3190** | Nhập môn Học máy & Khai phá dữ liệu / *Machine Learning & Data Mining* | Indigo (`#2E4A7D` / `#95B4EB`) | `ML&DM IT3190/` (20 tệp) |
| `it3180` | **IT3180** | Nhập môn Công nghệ phần mềm / *Software Engineering* | Deep Teal (`#1F5E5B` / `#7EC7C2`) | `CNPM IT3180/` (83 tệp · 82 unique + 1 duplicate) |
| `it3120` | **IT3120** | Phân tích & Thiết kế Hệ thống / *Systems Analysis & Design* | Plum-Slate (`#643B69` / `#CFA0D5`) | `PTTKHT IT3120/` (38 tệp) |

### Phạm vi loại trừ (KHÔNG thuộc Exam Studio v1.1.0)
- **Nội dung Cơ sở dữ liệu (DB/CSDL), SQL Lab, MySQL sandbox, SQL Runner** — đã có ứng dụng **DB Studio** độc lập.
- Chế độ thi thực hành, chế độ thi giữa kỳ độc lập *(tài liệu giữa kỳ nếu có chỉ gắn nhãn tham khảo)*, chế độ chấm tự luận độc lập.
- Online code runner / compiler.
- Tài khoản đăng nhập server-side, thanh toán / subscription, chatbot AI trả phí hoặc runtime gọi API key trả phí từ client.
- Bộ cài desktop đa hệ điều hành (`.sh`, `.cmd`, `.command`, Electron, local Node launcher server).

---

## 2. Số liệu thực tế

> Khối bên dưới được cập nhật tự động bởi `node scripts/sync_readme_stats.mjs` từ `docs/content/CONTENT-SUMMARY.json` và `docs/project-state.json`. Tuyệt đối không ghi số liệu ước đoán thủ công.

<!-- STATS:START -->
- **Website URL:** [https://exam-studio.exam-studio.workers.dev](https://exam-studio.exam-studio.workers.dev)
- **Trạng thái dự án:** `wave-p9-production-released` — Exam Studio v1.1.0 Deployed & Verified on Cloudflare Workers Static Assets (Option B+, $0 Free Tier, 139 Approved Public PDFs, 8/8 Gates PASS)
- **Release Gates:** `G0: PASS` · `G1: PASS` · `G2: PASS` · `G3: PASS` · `G4: PASS` · `G5: PASS` · `G6: PASS` · `G-F0: PASS` · `G-F1: PASS` · `G-F2: PASS` · `G-F3: PASS` · `G-F4: PASS` · `G-F5: PASS` · `G-F6: PASS` · `G-F7: PASS`
- **Final Status:** `EXAM_STUDIO_V1_1_PRODUCTION_DEPLOYED_AND_VERIFIED`
- **Nguồn số liệu:** `docs/content/CONTENT-SUMMARY.json` (cập nhật UTC: `2026-12-09T13:21:43.758Z`)

| Môn học | Câu unique | Từ nguồn | Tự biên soạn | `VERIFIED` | `PROVISIONAL` | `CONFLICTING` | `UNVERIFIED` | Đề gốc | Bài học | Flashcards | Cheat sheet entries | Tài liệu (unique) | Link nguồn lỗi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **IT3190 — Học máy & Khai phá dữ liệu** | 141 | 123 | 18 | 135 (95.7%) | 3 | 2 | 1 | 5 | 14 | 77 | 63 | 20 | 0 |
| **IT3180 — Công nghệ phần mềm** | 1,003 | 1,003 | 0 | 943 (94.0%) | 38 | 6 | 16 | 19 | 16 | 84 | 39 | 82 | 0 |
| **IT3120 — Phân tích & Thiết kế Hệ thống** | 463 | 458 | 5 | 429 (92.7%) | 26 | 6 | 2 | 18 | 14 | 84 | 29 | 38 | 0 |
| **Tổng cộng** | **1,607** | **1,584** | **23** | **1,507 (93.8%)** | **67** | **14** | **19** | **42** | **44** | **245** | **131** | **140** | **0** |

- **Khử trùng lặp đa kỳ:** 1,336 lượt câu trong đề gốc · 178 câu xuất hiện ở ≥ 2 đề (222 lượt trùng đã gộp về 1 ID bất biến).
- **Chống nhiễm đề gốc:** `0` câu `GENERATED_PRACTICE` trong `OriginalExam` · **Hình thiếu trên disk:** `0`.
- **Quyền công bố tài liệu gốc:** `APPROVED`: 139 · `PENDING_OWNER_REVIEW`: 0 · `HOLD_PRIVACY/REDACTION`: 0.
<!-- STATS:END -->

> **Tài liệu PDF gốc (`141` mục / `140` tệp unique, ủy quyền chủ dự án `2026-12-09T20:00:00+07:00`):** **`139` `APPROVED_PUBLIC`** (`234.57 MiB`, max `17.79 MiB`: `114` `raw_clean` + `17` sanitized + `7` true-redacted + `1` offline DOCX→PDF `it3120-mat-013`, `62/62` `VISUAL_PASS`, `0` PII sót lại) · **`1` `DUPLICATE_ALIAS`** (`it3180-mat-069 → it3180-mat-060`) · **`1` `LOCAL_ONLY`** (`it3120-mat-019`, bài viết tay sinh viên trang 3–14; đề thi sạch trang 1–2 phục vụ qua `it3120-mat-038`). **`0` tệp PDF/DOCX gốc được lưu trên GitHub.**
> **Độ phủ nguồn tác nghiệp (Swarm B v1.1, `docs/swarm-b/SOURCE-COVERAGE-LEDGER-FINAL.json`):** `93.9%` hoàn tất (`124/132` tệp actionable: `113 EXTRACTED` + `11 ESSAY_OR_RUBRIC_REFERENCE`), **`100.0%` đã xử lý/chạm tới** (`132/132`), **`0` `NOT_YET_EXTRACTED`**, `8` `PARTIALLY_EXTRACTED` (giảm từ `85.6%` / `95.5%` / `6 NOT_YET` ở v1.0.0; tệp `docs/audit/SOURCE-COVERAGE-LEDGER.json` giữ snapshot v1.0.0 để bảo toàn `materialDispositions`).
> **Quỹ câu Auto Mock chuẩn hóa (`VERIFIED`-only, sau gộp 16 cặp trùng chính xác v1.0.0):** `IT3190: 135` · `IT3180: 937` *(-6)* · `IT3120: 419` *(-10)* · **Tổng `1,491`** (toàn bộ `1,607` ID / `1,507` `VERIFIED` vẫn giữ nguyên trong Luyện tập, Đề gốc, Tổng quan và Thống kê). **Hình ảnh trên disk:** `500` PNG (`26.70 MiB`, `0` thiếu tham chiếu). **Phân bố loại câu:** `1,445` chọn một · `125` chọn nhiều · `37` đúng/sai.

---

## 3. 12 nhóm tính năng ôn thi cuối kỳ (§04.1 – §04.12)

1. **Multi-Subject Hub & Subject Switcher (`/`):** tổng quan 3 môn học, chỉ số sẵn sàng, tiếp tục phiên học gần nhất, đếm ngược ngày thi, chuyển môn nhanh và **cô lập hoàn toàn** dữ liệu/bộ lọc theo `subjectId`.
2. **Study Roadmap & Syllabus Coverage:** lộ trình ôn tập theo chương/chủ đề gắn trọng số cuối kỳ (`CORE` / `IMPORTANT` / `SUPPORTING`), % hoàn thành, số câu hỏi theo trạng thái xác minh.
3. **Knowledge & Theory Library:** bài học chuẩn học thuật theo chương, công thức toán **KaTeX** bọc cuộn ngang an toàn, ví dụ & bài toán tính tay từng bước, sơ đồ ML/UML phóng to-kéo thả trên nền matte `#FAF8F3`, trích dẫn chính xác `materialId` + số trang.
4. **Printable Cheat Sheet:** bảng tổng hợp công thức, định nghĩa, so sánh, cạm bẫy MCQ cô đọng kèm stylesheet `@media print` sạch sẽ để in hoặc xuất PDF.
5. **Flashcards & Active Recall:** thẻ ghi nhớ lật 2 mặt theo chương/chủ đề, đánh giá mức độ nhớ, điều hướng phím tắt, chế độ ôn thẻ yếu.
6. **Practice Engine:** luyện tập `single_choice`, `multiple_choice`, `true_false`; **mặc định lọc `Đã xác minh` (`VERIFIED`)** với tùy chọn mở bộ lọc nâng cao để xem câu `PROVISIONAL` / `CONFLICTING` / `UNVERIFIED` (tự mở rộng cho deep-link `?q=`, bookmark và sổ lỗi); gợi ý tăng dần 1–3 mức; giải thích từng phương án; bảo toàn nháp tự động khi chuyển câu hoặc tải lại trang.
7. **Final Mock Exam Engine:** thi thử cuối kỳ bấm giờ theo đề gốc hoặc sinh đề tự động (**chỉ lấy câu `VERIFIED`**, đã bỏ tùy chọn trộn `PROVISIONAL`, khử trùng 16 cặp trùng chính xác v1.0.0, hiện banner thiếu hụt kèm nút điều chỉnh tường minh thay vì tự bù câu); đồng hồ đếm ngược; lưới điều hướng; gắn cờ phân vân; autosave liên tục vào IndexedDB; khóa nguồn tài liệu tuyệt đối khi đang thi (`EXAM_LOCKED`); đóng băng snapshot lịch sử bài thi cũ (`buildReportFromSnapshot()`) kèm tùy chọn chỉ-đọc đối chiếu đáp án mới nhất.
8. **Original Exam Viewer & Inline Source Reader (v1.1):** đối chiếu đề thi gốc / quiz LMS gốc đúng thứ tự & số câu gốc (**cấm tuyệt đối** trộn `GENERATED_PRACTICE` vào `OriginalExam`, không gán nhãn `Đủ đề` khi `actual < expected`). Nút mở nguồn gọn đóng mặc định (`Xem đề gốc` / `Xem tài liệu gốc` / `Xem tài liệu tham khảo`, ẩn khi không có PDF) hỗ trợ **split-view kéo giãn trên desktop/laptop** và **overlay toàn màn hình trên mobile** trên Luyện tập, Đề gốc, Sổ lỗi và tab Xem lại sau khi nộp bài thi thử.
9. **Source Materials & PDF Document Viewer:** trình xem **PDF.js** đóng gói worker cục bộ (nhảy trang, zoom, fit width, toàn màn hình, tìm kiếm text trong PDF, hỗ trợ HTTP `206 Partial Content` Range). Tài liệu chưa được duyệt công bố hiển thị thông báo quyền minh bạch thay vì lỗi 404.
10. **Local Custom PDF Uploader:** kéo-thả/chọn PDF ôn tập cá nhân, lưu **duy nhất trong IndexedDB trình duyệt** (tuyệt đối không gửi qua mạng), hỗ trợ đánh dấu trang và kiểm tra dung lượng quota.
11. **Mistake Notebook & Bookmark System:** tự động ghi nhận câu làm sai (số lần sai, lần gần nhất), bookmark kèm ghi chú cá nhân, hàng đợi ôn lại 1-click và đánh dấu đã khắc phục.
12. **Persistence, Backup & UX/A11y:** Dexie 4 (IndexedDB) có `schemaVersion`, export/import JSON backup kiểm tra bằng **Zod** kèm hộp thoại xác nhận ghi đè/gộp, theme **Ivory Light / Ivory Dark**, phím tắt toàn cục, responsive Desktop / Tablet / Mobile, tương phản WCAG AA+.

---

## 4. Minh bạch 4 trạng thái xác minh đáp án

Exam Studio **tuyệt đối không bịa nhãn `VERIFIED`**. Mọi câu hỏi đều mang `verificationStatus`, `answerProvenance` và `sourceRefs` (`materialId` + `pdfPage`):

| Trạng thái | Nhãn tiếng Việt | Ý nghĩa | Quy tắc chấm điểm |
| --- | --- | --- | --- |
| `VERIFIED` | Đã xác minh | Có đáp án chính thức, key LMS nhúng đáng tin cậy, hoặc chứng minh từ slide/giáo trình/tính toán Python (`verify_math_it3190.py`, `verify_math_it3190_v11.py`) đã qua review độc lập, không mâu thuẫn. | **Chấm điểm tự động chính thức** (nguồn duy nhất cho Auto Mock). |
| `PROVISIONAL` | Đáp án tham khảo | Dựa trên 1 nguồn cộng đồng/sinh viên hoặc suy luận hợp lý nhưng thiếu đáp án chính thức. | Hiển thị nhãn cảnh báo; **loại khỏi Auto Mock** và **không tính vào mẫu số điểm chính thức** của đề gốc. |
| `CONFLICTING` | Đáp án còn mâu thuẫn | Nhiều nguồn đáp án bất đồng hoặc key cộng đồng trái với slide/công thức gốc (`correctOptionIds: []`). | **KHÔNG auto-grade.** Bắt buộc hiển thị ≥ 2 phương án đối chiếu (`competingAnswers`) kèm nguồn. |
| `UNVERIFIED` | Chưa đủ dữ kiện | Chưa có đáp án đáng tin cậy, bản scan quá mờ hoặc thiếu hình gốc (`correctOptionIds: []`). | **KHÔNG auto-grade.** Chỉ mở chế độ tự đọc và đối chiếu PDF gốc. |

---

## 5. Hướng dẫn sử dụng nhanh

1. Mở **Multi-Subject Hub** (`/`) và chọn môn cần ôn (`IT3190`, `IT3180` hoặc `IT3120`).
2. Vào **Cài đặt** (`/settings`) để đặt ngày thi dự kiến, chọn giao diện **Ivory Light / Ivory Dark** và cỡ chữ.
3. Ôn theo **Lộ trình** → đọc **Bài học lý thuyết** (mở lớn công thức/sơ đồ UML khi cần) → in **Cheat Sheet** → lật **Flashcards**.
4. Luyện câu hỏi theo chương trong **Luyện tập**, tận dụng gợi ý từng bước và chip trích dẫn mở thẳng trang slide/đề PDF gốc.
5. Vào **Đề gốc** để xem trọn bộ từng đề thi cuối kỳ/quiz LMS, hoặc **Thi thử** để làm bài bấm giờ và phân tích điểm theo chương.
6. Dọn **Sổ lỗi** & **Bookmark** trước ngày thi; sao lưu tiến độ định kỳ bằng nút **Export JSON** tại `/settings`.

---

## 6. Lưu ý dữ liệu cục bộ (IndexedDB & Quyền riêng tư)

- **100% lưu cục bộ trên trình duyệt:** toàn bộ tiến độ học, câu trả lời nháp, lịch sử thi thử, sổ lỗi, bookmark và cài đặt nằm trong **IndexedDB (Dexie 4)** của chính thiết bị/trình duyệt bạn đang dùng — **không có backend, không tự đồng bộ giữa các thiết bị**.
- **Nguy cơ mất dữ liệu trình duyệt:** xóa *Site Data / Cookies*, gỡ trình duyệt hoặc học trong chế độ **Ẩn danh (Private/Incognito)** có thể làm mất dữ liệu. Hãy **Export JSON Backup** định kỳ tại `/settings` và dùng **Import JSON** (đã kiểm tra schema bằng Zod) để khôi phục hoặc chuyển máy.
- **PDF cá nhân là local-only:** mọi tệp PDF tải lên qua *Local Custom PDF Uploader* chỉ nằm trong IndexedDB trình duyệt, **không bao giờ upload lên Cloudflare hay bất kỳ máy chủ nào**, và **không** được nhúng vào tệp JSON backup nhẹ.

---

## 7. Hướng dẫn phát triển Local

### Yêu cầu môi trường
- **Node.js `>= 22.13.0`** và **npm**
- *(Tùy chọn cho pipeline trích xuất/kiểm chứng toán)* **Python 3.12** (`/opt/anaconda3/bin/python3` trên máy phát triển gốc)

### Cài đặt & chạy Dev Server
```bash
npm install
cp .env.example .env.local   # tùy chỉnh nếu cần; KHÔNG commit .env.local
npm run dev
```

Trong môi trường `vite dev` và `vite preview`, middleware read-only **`/local-materials/:materialId`** (`scripts/vite-local-materials.ts`) phục vụ trực tiếp tài liệu từ 3 thư mục gốc (`ML&DM IT3190/`, `CNPM IT3180/`, `PTTKHT IT3120/`) với hỗ trợ **HTTP `206 Partial Content` Range** cho PDF.js, kiểm tra an toàn path-traversal và xử lý Unicode NFD/NFC trên macOS APFS — **không copy ~245 MB vào `public/` hay `dist/`**. Đặt `VITE_ENABLE_LOCAL_MATERIALS=false` để mô phỏng môi trường production công khai (rights-gated).

### Các lệnh kiểm tra & build chính

| Lệnh | Mục đích |
| --- | --- |
| `npm run dev` | Chạy Vite dev server kèm `/local-materials/` middleware |
| `npm run typecheck` | Kiểm tra TypeScript strict (`tsc --noEmit`) |
| `npm run lint` | Chạy ESLint 9 flat config |
| `npm run check:tokens` | Quét biến CSS `var(--*)` chưa định nghĩa (chặn `REG-020`) |
| `npm run validate:content` | Kiểm tra toàn vẹn JSON, ID bất biến, `sourceRefs`, hình ảnh, anti-contamination & PII |
| `npm test` | Chạy Vitest unit & storage/engine tests |
| `npm run test:e2e` | Chạy Playwright E2E (Desktop + Mobile) |
| `npm run build` | `tsc --noEmit && vite build` xuất ra `dist/` |
| `npm run preview` | Xem trước bản build `dist/` |
| `npm run cf:deploy:dry-run` | Kiểm tra đóng gói Cloudflare Workers Static Assets (`wrangler deploy --dry-run`) |

### Các script vận hành (`scripts/`)
- `node scripts/validate-content.mjs [--subject it3190] [--allow-partial] [--json]` — validate 9 JSON shards mỗi môn.
- `node scripts/generate-content-reports.mjs [--allow-partial] [--dry-run]` — sinh `docs/content/QUALITY-REPORT-*.md` và `docs/content/CONTENT-SUMMARY.json`.
- `node scripts/sync_readme_stats.mjs [--dry-run | --check]` — đồng bộ khối `STATS` trong `README.md`.
- `node scripts/upload-r2-materials.mjs [--bucket <name>]` — upload R2 **an toàn (DRY-RUN mặc định)**; chỉ thực thi khi có cả `--execute --confirm-rights` và đồng thời thỏa allowlist quyền công bố (`APPROVED_PUBLIC` / `APPROVED_OPEN_LICENSE`) + PII (`CLEAN` / `REDACTED_VERIFIED`); hỗ trợ `--takedown <materialId>`.
- `node scripts/stage-static-materials.mjs` — staging helper cho Option B+ vào `dist/materials/` (**DRY-RUN mặc định**, yêu cầu `--execute --confirm-rights`, chỉ PDF `<= 25 MiB`, allowlist quyền + PII, xác minh SHA-256).
- `node scripts/check-dist-hygiene.mjs` — kiểm tra `dist/` sạch trước deploy (`< 20,000` tệp, tối đa `<= 25 MiB`, `0` PDF chưa duyệt / symlink / đường dẫn cục bộ / secret / PII).
- `node scripts/pack_handover.mjs [--dry-run]` — đóng gói gói review kèm manifest và SHA-256 (chặn tuyệt đối PDF thô, `node_modules/`, `.env*`).
- `/opt/anaconda3/bin/python3 scripts/verify_math_it3190.py --self-test` và `/opt/anaconda3/bin/python3 scripts/verify_math_it3190_v11.py` — kiểm chứng tính toán ML&DM thuần stdlib (`13/13` suite v1.0 + `30/30` case v1.1).

---

## 8. Kiến trúc Static-First & Cách bổ sung Subject Pack mới

### Tổng quan kiến trúc
- **Hosting:** **Cloudflare Workers Static Assets — Option B+** (`https://exam-studio.exam-studio.workers.dev`, `$0` Free Tier, `868` served assets / `870/20,000` `dist/` files, `277.16 MiB`, max `17.79 MiB <= 25 MiB`, `0` paid bindings) kèm entry Worker nhẹ `worker/index.ts` (`wrangler.jsonc`, `not_found_handling: "none"`, `ADR-013`) — asset tĩnh khớp file đi thẳng với **0 Worker invocation**, còn mọi đường dẫn thiếu dưới `/materials/*`, `/packs/*`, `/figures/*`, `/assets/*`, `/local-materials/*` đều trả **`404 text/plain`** (`nosniff`, `no-store`) thay vì fallback HTML; chỉ route SPA hợp lệ mới nhận `/index.html`. Kết hợp `public/_headers` và `public/.assetsignore`. Xem [docs/evidence/PRODUCTION-RELEASE-SUMMARY.md](docs/evidence/PRODUCTION-RELEASE-SUMMARY.md), [docs/deployment/CLOUDFLARE-DEPLOY.md](docs/deployment/CLOUDFLARE-DEPLOY.md), [docs/deployment/MAINTENANCE-GUIDE.md](docs/deployment/MAINTENANCE-GUIDE.md) và [docs/deployment/ROLLBACK-RUNBOOK.md](docs/deployment/ROLLBACK-RUNBOOK.md).
- **Tách dữ liệu dạng shard tải lười (`public/packs/<subjectId>/`):** mỗi môn học độc lập gồm 9 tệp JSON tĩnh (`manifest.json`, `chapters.json`, `lessons.json`, `questions.json`, `exams.json`, `cheatsheets.json`, `flashcards.json`, `materials.json`, `contexts.json`) và thư mục ảnh tối ưu `public/figures/<subjectId>/`.
- **Kho PDF tách rời:** tệp PDF gốc đã duyệt được lưu trên **Cloudflare R2** (key content-addressed `materials/<subjectId>/<sha256-12>-<slug>.<ext>`), gắn qua `VITE_MATERIALS_BASE_URL` khi build.

### Hướng dẫn thêm một Subject Pack mới (không sửa shared engine)
1. **Chọn `subjectId` ổn định** dạng chữ thường ASCII không dấu (ví dụ `it3040`) và tuân thủ quy tắc ID bất biến trong [AGENTS.md](AGENTS.md) (`<subjectId>-ch-01`, `<subjectId>-q-<src>-001`, ...).
2. **Tạo 9 JSON shard** trong `public/packs/<subjectId>/` đúng hợp đồng Zod tại `src/core/schemas/content.schema.ts` (xem hướng dẫn từng trường tại `content/schemas/README.md`) và đặt hình vẽ đã crop/tối ưu vào `public/figures/<subjectId>/`.
3. **Đăng ký `subjectId` trong cấu hình catalog & schema enum** (`public/packs/index.json`, `SUBJECT_IDS` / `CourseCodeSchema` trong `src/core/schemas/content.schema.ts`, danh sách môn mặc định trong `scripts/validate-content.mjs` & `scripts/generate-content-reports.mjs`). Không cần sửa logic chấm điểm, thi thử, sổ lỗi, flashcards, hay PDF viewer.
4. **Thêm token accent nhẹ** cho `[data-subject="<subjectId>"]` trong `src/styles/tokens.css` (đảm bảo tương phản WCAG AA trên cả Ivory Light và Ivory Dark).
5. **Kiểm chứng:** chạy `npm run check:tokens && npm run validate:content && npm run typecheck && npm test && npm run build`.

---

## 9. Nguồn học liệu, Bản quyền, Miễn trừ & Báo lỗi

- **Quyền phân phối & bảo vệ PII (`0` raw PDF/DOCX trên GitHub):** 3 thư mục tài liệu thô (`ML&DM IT3190/`, `CNPM IT3180/`, `PTTKHT IT3120/` — `141` tệp / `140` unique) được giữ nguyên cục bộ (**READ-ONLY**) và chặn tuyệt đối khỏi Git qua `.gitignore` (cùng `.sanitized-materials/`). Có `0/141` tài liệu mang giấy phép mở toàn văn; `139` PDF (gồm `114` `raw_clean`, `17` sanitized, `7` true-redacted và `1` offline DOCX→PDF `it3120-mat-013`; `62/62` `VISUAL_PASS`) được stage lên Cloudflare Workers Static Assets theo ủy quyền tường minh của Chủ dự án (`2026-12-09T20:00:00+07:00`). `it3180-mat-069` ánh xạ alias sang `it3180-mat-060`; `it3120-mat-019` (bài viết tay sinh viên trang 3–14) giữ `LOCAL_ONLY` (đề sạch trang 1–2 phục vụ qua `it3120-mat-038`). Xem:
  - [docs/evidence/PUBLICATION-FINAL-REPORT.md](docs/evidence/PUBLICATION-FINAL-REPORT.md) & [docs/evidence/MATERIALS-REDACTION-REPORT.md](docs/evidence/MATERIALS-REDACTION-REPORT.md) — báo cáo công bố, true redaction & kiểm chứng trực quan `62/62` trang (0 raw PII).
  - [docs/content/PUBLICATION-PRIVACY-AUDIT-V11.md](docs/content/PUBLICATION-PRIVACY-AUDIT-V11.md) & [docs/deployment/OWNER-AUTHORIZATION-REQUIRED.md](docs/deployment/OWNER-AUTHORIZATION-REQUIRED.md) — hồ sơ kiểm toán PII & phê duyệt chủ dự án cho `141` mục (`139` `APPROVED_PUBLIC`, `1` `DUPLICATE_ALIAS`, `1` `LOCAL_ONLY`).
- **Miễn trừ học thuật (Academic Disclaimer):** Exam Studio là công cụ hỗ trợ ôn tập cuối kỳ mang tính tham khảo. Đáp án `PROVISIONAL` chưa có key chính thức; `CONFLICTING` và `UNVERIFIED` không chấm tự động. Sinh viên luôn nên đối chiếu với slide bài giảng chính thức và hướng dẫn của giảng viên phụ trách học phần.
- **Báo lỗi câu hỏi / Yêu cầu gỡ bỏ (Takedown):**
  - Trong ứng dụng: dùng nút **Báo lỗi câu hỏi** ngay trên màn hình Luyện tập / Xem đề gốc để ghi nhận `questionId`, mô tả sai sót và xuất JSON đính kèm khi gửi phản hồi.
  - Gỡ bỏ khẩn cấp tài liệu bản quyền / PII trên R2: làm theo quy trình takedown tại [docs/deployment/CLOUDFLARE-DEPLOY.md](docs/deployment/CLOUDFLARE-DEPLOY.md) (`node scripts/upload-r2-materials.mjs --takedown <materialId>`).
