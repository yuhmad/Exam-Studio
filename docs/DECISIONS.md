# Architecture Decision Records (ADRs) — Exam Studio v1.0.0

Tập hợp các quyết định kiến trúc nền tảng được chốt từ Wave 0. Mọi thay đổi lớn ở các wave sau phải thêm ADR mới hoặc đánh dấu `Superseded by ADR-XXX`.

---

## ADR-001: Static-First Cloudflare Workers Static Assets + Optional R2

- **Status:** Accepted
- **Date:** `2026-12-08`
- **Context:** Cần triển khai ứng dụng web SPA ôn thi cuối kỳ (React + Vite + TypeScript + JSON subject packs + hình vẽ ML/UML tối ưu + tùy chọn PDF gốc đã duyệt) với chi phí 0 đồng ở mức sử dụng sinh viên, độ ổn định cao, routing SPA sạch (`BrowserRouter`), và tuân thủ khuyến nghị hiện hành của Cloudflare. Theo local skill `frameworks-on-cloudflare`, Cloudflare khuyến nghị dùng **Workers Static Assets** cho dự án mới thay vì Cloudflare Pages.
- **Decision:**
  - Dùng **Cloudflare Workers Static Assets** cấu hình bằng `wrangler.jsonc` (`assets.directory: "./dist"`, `assets.not_found_handling: "single-page-application"`, không bắt buộc viết dynamic Worker script). Request tĩnh được phục vụ trực tiếp, không tốn hạn mức 100,000 Worker request/ngày.
  - Cài `wrangler` **project-local** (`devDependency`) để nhất quán version và tránh xung đột `cf` CLI (đang beta). Không trộn lẫn lệnh `cf` và `wrangler` trong cùng project.
  - Với PDF gốc **đã được duyệt quyền công bố**: ưu tiên lưu trên **Cloudflare R2** (hỗ trợ HTTP Range cho PDF.js, cấu hình CORS & `Cache-Control`, dễ gỡ/redact từng file mà không rebuild toàn app). Nếu tài khoản chưa kích hoạt R2 (yêu cầu thẻ thanh toán), phương án dự phòng là chỉ host app + JSON pack + hình tối ưu trên Static Assets (và tùy chọn file `< 25 MiB` đã được duyệt công khai rõ ràng).
- **Consequences:**
  - (+) Không cần backend/database vận hành; cold start bằng 0 cho asset tĩnh; tách biệt deploy code khỏi kho PDF lớn.
  - (-) Cần credentials Cloudflare (`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`) ở Wave 8; R2 yêu cầu gắn thẻ thanh toán dù miễn phí trong 10 GB-month.
- **Revisit Trigger:** Nếu chủ dự án yêu cầu đồng bộ cloud user-account hoặc chọn nền tảng hosting khác.

---

## ADR-002: Keep Raw Unreviewed PDFs Outside Git via Manifest Mapping

- **Status:** Accepted
- **Date:** `2026-12-08`
- **Context:** Ba thư mục nguồn (`CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`) nặng ~245 MB (141 files), bao gồm slide giảng viên, quiz LMS, đề thi scan và tài liệu sinh viên chia sẻ chưa kiểm tra xong bản quyền phân phối công khai và PII. Commit trực tiếp vào Git sẽ làm phình lịch sử repository và tạo rủi ro rò rỉ bản quyền/PII vĩnh viễn.
- **Decision:**
  - Giữ nguyên vẹn 3 thư mục nguồn tại workspace (STRICTLY READ-ONLY) và chặn tuyệt đối khỏi Git qua `.gitignore`.
  - Quản lý toàn bộ ánh xạ bằng `docs/audit/SOURCE-INVENTORY.json`, `docs/audit/SOURCE-COVERAGE-LEDGER.json` và `docs/content/PUBLICATION-MANIFEST.json` sử dụng `materialId` + `sha256` + `publicationStatus` + `plannedR2ObjectKey`.
  - Mọi tài liệu mặc định ở trạng thái `PENDING_OWNER_REVIEW` (hoặc `HOLD_PRIVACY` nếu có PII) cho tới khi có xác nhận tường minh.
- **Consequences:**
  - (+) Repo Git nhẹ, sạch, an toàn để chia sẻ/push GitHub; loại bỏ rủi ro rò rỉ file chưa duyệt.
  - (-) Máy clone mới sẽ không có sẵn PDF gốc nếu chưa đồng bộ từ nguồn local hoặc R2 public/approved URL; UI phải xử lý trạng thái tài liệu chưa công bố một cách rõ ràng.
- **Revisit Trigger:** Khi chủ dự án ký duyệt phát hành công khai cho từng nhóm file cụ thể (vẫn ưu tiên đưa lên R2 thay vì Git).

---

## ADR-003: Strict Answer Verification Gate & Honest Grading

- **Status:** Accepted
- **Date:** `2026-12-08`
- **Context:** Tài liệu ôn thi đại học thường chứa bộ key cộng đồng/sinh viên tự giải, đáp án quiz mâu thuẫn giữa các kỳ, hoặc bản scan mờ thiếu hình. Nếu hệ thống auto-grade mù quáng hoặc gán nhãn sai, người học sẽ học lệch kiến thức ngay trước kỳ thi cuối kỳ.
- **Decision:**
  - Áp dụng 4 trạng thái bắt buộc cho mọi câu hỏi: `VERIFIED`, `PROVISIONAL`, `CONFLICTING`, `UNVERIFIED`.
  - Chỉ `VERIFIED` mới được chấm điểm tự động chính thức mặc định; `PROVISIONAL` phải hiển thị badge cảnh báo + nguồn và tách riêng khỏi điểm `VERIFIED` trong báo cáo thi thử.
  - **Cấm tuyệt đối** auto-grade câu `CONFLICTING` hoặc `UNVERIFIED` thành đúng/sai dứt khoát; UI phải hiển thị các nguồn đối chiếu / ghi chú OCR / nút mở trang PDF gốc để người học tự đối chiếu.
  - Tách biệt vai trò authoring (Wave 3) và verification (Wave 4) trước Gate `G3`.
- **Consequences:**
  - (+) Độ tin cậy học thuật cao, minh bạch provenance, giảm thiểu sai sót nghiêm trọng.
  - (-) Tốn thêm công đoạn đối chiếu ở Wave 4 và UI báo cáo điểm phức tạp hơn một chút (phải hiển thị breakdown theo trạng thái).
- **Revisit Trigger:** Không hạ chuẩn; chỉ bổ sung thêm key chính thức mới khi có nguồn mới đáng tin cậy.

---

## ADR-004: Stable Immutable IDs & Modular Subject Pack Architecture

- **Status:** Accepted
- **Date:** `2026-12-08`
- **Context:** Người dùng lưu tiến độ học, lịch sử thi thử, sổ lỗi, bookmark và export/import JSON backup cục bộ trên IndexedDB. Nếu ID câu hỏi/bài học thay đổi mỗi lần rebuild pack, toàn bộ dữ liệu người dùng sẽ gãy tham chiếu. Ngoài ra, tải cả 3 môn cùng lúc làm tăng bundle khởi động.
- **Decision:**
  - Chuẩn hóa ID tất định, bất biến theo `AGENTS.md` §4 (`it3190`, `it3180`, `it3120`, `<subjectId>-mat-001`, `<subjectId>-q-<source>-<seq>`, v.v.). Khi xóa/gộp câu hỏi trùng, giữ alias hoặc đánh dấu deprecated thay vì tái sử dụng ID cũ.
  - Tách dữ liệu thành **3 Subject Packs độc lập** (`it3190`, `it3180`, `it3120`) lazy-load theo môn đang chọn, kèm 1 manifest nhẹ cho Multi-Subject Hub.
  - Validate 100% pack và file JSON backup bằng **Zod** (cả lúc build/test và lúc import ở runtime).
- **Consequences:**
  - (+) Khởi động nhanh, dễ mở rộng/cập nhật từng môn độc lập, bảo toàn backup người dùng xuyên phiên bản.
  - (-) Phải duy trì script kiểm tra tính duy nhất & ổn định ID trong CI/test.
- **Revisit Trigger:** Khi có thay đổi breaking schema pack (tăng `packSchemaVersion` và viết migration tương ứng).

---

## ADR-005: Local Dev Read-Only Material Serving Without Duplicating ~245 MB

- **Status:** Accepted
- **Date:** `2026-12-08`
- **Context:** Copy ~245 MB PDF gốc vào `public/` để xem trong lúc phát triển vừa lãng phí ổ đĩa, vừa dễ lọt vào `dist/` khi chạy `vite build` (vi phạm quy tắc quyền công bố & làm phình gói Cloudflare deploy).
- **Decision:**
  - Trong `vite.config.ts` (chỉ ở `configureServer` / `configurePreviewServer` local dev, **không** copy vào `dist/`), gắn middleware read-only ánh xạ `/local-materials/<materialId>` (hoặc slug đã whitelist từ manifest) trực tiếp tới file gốc trong `CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`.
  - Middleware phải hỗ trợ `HTTP Range` (`206 Partial Content`, `Accept-Ranges: bytes`) cho PDF.js, chuẩn hóa phòng chống path traversal (`path.resolve` prefix check), và xử lý đúng Unicode NFD/NFC trên macOS APFS.
  - Ở production build, URL tài liệu được resolve theo `VITE_MATERIALS_BASE_URL` (R2 bucket) và chỉ kích hoạt link tải cho các entry có `publicationStatus` là `APPROVED_*`.
- **Consequences:**
  - (+) Zero duplication, `dist/` luôn sạch PDF chưa duyệt, QA local test PDF.js mượt y hệt môi trường R2.
  - (-) Cần unit/integration test nhỏ cho middleware path-safety và Range header.
- **Revisit Trigger:** Nếu chuyển sang test qua Miniflare/Wrangler local R2 emulation ở Wave 8 (có thể chạy song song).

---

## ADR-006: Browser-Only IndexedDB Storage for Local Custom PDFs

- **Status:** Accepted
- **Date:** `2026-12-08`
- **Context:** Sinh viên có thể có thêm đề/slide cá nhân muốn xem trực tiếp trong PDF.js viewer của Exam Studio mà không phụ thuộc vào việc host công khai trên Cloudflare.
- **Decision:**
  - Mọi file PDF người dùng tự tải lên được lưu dưới dạng `Blob`/`ArrayBuffer` kèm metadata trong bảng riêng của **Dexie (IndexedDB)** ngay trên trình duyệt, tuyệt đối **không** gửi qua mạng.
  - Cung cấp kiểm tra kích thước/quota (`navigator.storage.estimate()`), thông báo rõ tính chất "chỉ lưu trên thiết bị này", và thao tác xóa từng file / dọn bộ nhớ.
- **Consequences:**
  - (+) Bảo vệ quyền riêng tư & bản quyền tuyệt đối; không tốn chi phí storage/bandwidth Cloudflare.
  - (-) Dữ liệu custom PDF không tự đồng bộ giữa các thiết bị và không nằm trong JSON backup nhẹ (backup chỉ lưu metadata/bookmark trang nếu cần).
- **Revisit Trigger:** Không thay đổi trong phạm vi v1.0.0.

---

## ADR-007: Dynamic Swarm Scaling & Cloud vs Local Resource Separation

*(Ghi chú đánh số: Live Directive / task `OPS-SCALE` đề xuất gắn nhãn `ADR-006`, nhưng `ADR-006` đã được cấp cho **Browser-Only IndexedDB Storage for Local Custom PDFs** ở trên. Theo quy tắc bất biến ID, giữ nguyên `ADR-006` cũ và ghi nhận quyết định này là **`ADR-007`**.)*

- **Status:** Accepted *(Live Directive Update — replaces initial fixed 3-worker cap in `AGENTS.md` §3 and `docs/MASTER-PLAN.md` §1)*
- **Date:** `2026-12-08`
- **Context:** Giới hạn cứng `maxActiveWorkers = 3` đặt ở Wave 0 gộp chung **chi phí suy luận LLM** (chạy trên cloud, gần như không tốn RAM cục bộ) với **chi phí chạy công cụ nặng cục bộ** (Playwright Chromium, Apple Vision OCR, render PDF DPI cao, Vite production build trên Apple M1 Pro `10 CPU / 16 GiB RAM`). Việc giới hạn 3 worker tạo nút cổ chai không cần thiết khi có nhiều tác vụ hoàn toàn độc lập về file ownership (scaffold, contracts, ops scripts, text extraction 3 môn, utilities, UI components, authoring/verifying 3 subject packs).
- **Decision:**
  - Áp dụng **Dynamic Swarm Scheduling** với mục tiêu **8–12 implementation workers chạy song song** khi có đủ tác vụ độc lập (có thể vượt 12 nếu nền tảng, quota và hiệu quả điều phối cho phép).
  - Loại trừ **`coordinator` / Orchestrator** và **passive `@monitor`** khỏi chỉ tiêu đếm implementation worker.
  - Chuyển từ lockstep wave barriers sang **dependency-aware scheduling** (tác vụ bắt đầu ngay khi dependency trực tiếp hoàn tất).
  - **Tiết lưu riêng tài nguyên máy cục bộ (`10 CPU / 16 GiB RAM`):** tối đa **`<= 2`** tiến trình nặng đồng thời (OCR, bulk high-DPI PDF render, Playwright headless browser, `vite build` production); riêng Vision OCR hàng loạt trên PDF scan gom về **1 tiến trình tuần tự** (`OCR-MAT`) để tránh tranh chấp RAM/Neural Engine và swap pressure.
  - **Không thay đổi** strict disjoint file ownership, git checkpoint hygiene, phạm vi 3 môn học, quy tắc xác minh đáp án 4 trạng thái (`ADR-003`), và các Release Gates `G0`–`G6`.
- **Consequences:**
  - (+) Giảm mạnh tổng thời gian thực thi (wall-clock time) mà không làm quá tải RAM cục bộ 16 GiB.
  - (+) Các tác vụ extraction, schema, utils, UI components và ops pipeline có thể tiến hành đồng thời ngay sau khi `G0` hoàn tất.
  - (-) Yêu cầu kỷ luật board messaging ngắn gọn, disjoint file ownership chặt chẽ, và phối hợp khóa cục bộ trước khi chạy Playwright / `vite build` / Vision OCR.
- **Revisit Trigger:** Nếu gặp cảnh báo quota/rate-limit cloud hoặc host RAM swap cao (`memory_pressure`), coordinator tự điều chỉnh hạ số active workers hoặc tuần tự hóa thêm tác vụ cục bộ.
