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

---

## ADR-008: Practice Header `AC-11` Option B Budget for Inline Source Trigger (v1.1 / F1)

- **Status:** Accepted
- **Date:** `2026-12-09`
- **Context:** Swarm A UX redesign thiết lập ngưỡng gọn trên Practice (`AC-11`: `<= 22` phần tử tương tác above-the-fold, `AC-12`: không thêm pill/badge rác). Trong Wave F1, chủ dự án yêu cầu nút mở nguồn gốc gọn gàng (`Xem đề gốc` / `Xem tài liệu gốc` / `Xem tài liệu tham khảo`, ẩn khi không có PDF khả dụng) ngay cạnh metadata/hành động của câu hỏi, giữ bảng PDF **đóng mặc định** (`isOpen = false`).
- **Decision:** Áp dụng **Option B** — giữ nguyên nút `Đánh dấu` hiển thị trực tiếp và thêm đúng **1** nút gọn `nowrap` (`SourceTriggerButton`, gắn `data-source-trigger=""`, không dùng substring class `badge`/`pill`). Ngưỡng kiểm chứng hồi quy UX là **`<= 22` phần tử tương tác phi-nguồn** VÀ **`<= 23` tổng cộng** khi câu hỏi có `[data-source-trigger]`. Split-view ratio được lưu theo viewport bucket (`exam-studio.sourceViewerSplit.v1`) nhưng **không bao giờ** lưu `isOpen` để đảm bảo mỗi phiên mới đều khởi đầu gọn nhẹ.
- **Consequences:**
  - (+) Bảo toàn thao tác đánh dấu 1-click đồng thời đáp ứng truy cập đề/tài liệu gốc trực tiếp trên Practice, Original Exam Reader, Mistakes và post-submit Mock Review.
  - (+) Tránh nhồi menu phụ ẩn chức năng cốt lõi do PO yêu cầu.
  - (-) Các test E2E `AC-11` cần đo cả bộ đếm phi-nguồn (`<= 22`) và tổng (`<= 23`).
- **Revisit Trigger:** Nếu bổ sung thêm nút hành động cấp header Practice trong các bản sau (bắt buộc gom vào menu overflow thay vì tiếp tục nới trần).

---

## ADR-009: Auto Mock Strict `VERIFIED`-Only Policy Without `includeProvisional` (v1.1 / F2)

- **Status:** Accepted *(Refines `ADR-003` for auto-generated mock exams)*
- **Date:** `2026-12-09`
- **Context:** Sau Wave Swarm B, ngân hàng đạt **`1.507 / 1.607` (`93.78%`) câu `VERIFIED`**, đủ phủ toàn bộ 31 chương ma trận đề thi. Việc giữ công tắc `includeProvisional` trong Auto Mock có nguy cơ khiến người học nhận điểm thi thử pha lẫn đáp án chưa chính thức.
- **Decision:**
  - **Auto Mock (`MockExamPage` / `mockExam.ts`):** khóa cứng `includeProvisional: false` và bỏ công tắc UI chọn trộn `PROVISIONAL`. Chỉ lấy câu `VERIFIED`. Nếu bộ lọc của người dùng không đủ số câu `VERIFIED` yêu cầu, **không** tự động bù bằng câu chưa xác minh — vô hiệu hóa nút bắt đầu và hiện banner thiếu hụt (`mock-shortfall-banner`) với nút hành động tường minh (*dùng đúng X câu đã xác minh* hoặc *xóa bộ lọc để mở rộng quỹ câu*).
  - **Practice (`PracticePage`):** mặc định lọc `verificationStatus = 'VERIFIED'` (`countActiveFilters = 0`), cho phép người học chủ động mở bộ lọc nâng cao để xem câu `PROVISIONAL` / `CONFLICTING` / `UNVERIFIED`, và tự mở rộng sang `ALL` khi mở deep-link `?q=<non-verified-id>`, `BOOKMARKED` hoặc `IN_MISTAKES`.
  - **Original Exam:** giữ nguyên toàn bộ câu hỏi, đúng thứ tự và số câu gốc; loại câu chưa xác minh khỏi mẫu số điểm chính thức (không phạt điểm); không bao giờ gán nhãn `Đủ đề` khi `actualQuestionCount < expectedQuestionCount` (`getEffectiveExamCompleteness()`).
  - **Chuẩn 4 nhãn tiếng Việt toàn app:** `Đã xác minh`, `Đáp án tham khảo`, `Đáp án còn mâu thuẫn`, `Chưa đủ dữ kiện`.
  - **Đóng băng lịch sử thi thử:** `buildReportFromSnapshot()` giữ nguyên `attempt.snapshot` khi mở lại bài thi cũ qua các lần tăng `answerContractVersion` (`1 → 2` trên 220 câu v1.1), kèm tùy chọn chỉ-đọc đối chiếu đáp án mới nhất mà không ghi đè Dexie.
- **Consequences:**
  - (+) Điểm thi thử tự động phản ánh trung thực 100% câu đã thẩm định độc lập; bảo toàn toàn vẹn lịch sử thi thử cũ.
  - (-) Các bộ lọc quá hẹp trong Auto Mock có thể yêu cầu người dùng xác nhận giảm số câu hoặc nới bộ lọc.
- **Revisit Trigger:** Không hạ chuẩn; có thể cân nhắc chế độ "Luyện đề mở rộng" tách biệt rõ tên ở v1.2+ nếu PO yêu cầu.

---

## ADR-010: Canonical Deduplication of 16 Legacy Duplicate Pairs Scoped to Auto Mock Only (v1.1 / F2)

- **Status:** Accepted *(Preserves `ADR-004` immutable IDs)*
- **Date:** `2026-12-09`
- **Context:** Swarm B giữ nguyên toàn bộ `1.185 / 1.185` ID câu hỏi v1.0.0 theo Option B để không làm gãy bookmark, sổ lỗi và lịch sử Dexie của người dùng cũ. Trong số đó có **16 cặp trùng chính xác** (`triggersAuditWarn: true` trong `docs/swarm-b/DUPLICATE-ALIAS-MAP.json`: `6` cặp `IT3180`, `10` cặp `IT3120`; `16/16 VERIFIED`, `keyParity: true`). Nếu không khử trùng khi bốc đề ngẫu nhiên, một bài Auto Mock có thể xuất hiện 2 câu giống hệt nhau.
- **Decision:** Tập trung bảng ánh xạ 16 cặp tại `src/core/engine/canonicalDuplicates.ts` (`getCanonicalQuestionId`, `dedupeCanonicalQuestions`; loại trừ 9 cặp biến thể ngữ nghĩa / không phải trùng). Chỉ áp dụng khử trùng khi sinh đề **Auto Mock** (`buildCustomMockExam()`), tạo quỹ `VERIFIED` chuẩn hóa: **`135` IT3190, `937` IT3180, `419` IT3120** (tổng **`1.491`** câu distinct; `0` chương thiếu câu trong cả 31 chương ma trận). Toàn bộ **`1.607` ID** (`141 / 1.003 / 463`) vẫn giữ nguyên trong Practice, Overview, Original Exams, Stats và deep-link.
- **Consequences:**
  - (+) Zero breaking changes cho IndexedDB/backup/deep-link v1.0.0 và zero câu lặp trong một đề thi thử tự động.
  - (+) `MockExamPage` hiển thị minh bạch số câu trùng đã gộp (`gộp 6 trùng` / `gộp 10 trùng`).
  - (-) Số liệu quỹ Auto Mock (`1.491`) nhỏ hơn 16 đơn vị so với tổng ngân hàng `VERIFIED` (`1.507`), cần chú thích nhất quán trong UI & báo cáo.
- **Revisit Trigger:** Khi phát hành schema migration `aliasIds` ở v1.2+.

---

## ADR-011: Runtime Upgrade to `zod@^4.6.7`; Defer Semver-Major `vitest@5` Dev Upgrade (v1.1 / F3)

- **Status:** Accepted
- **Date:** `2026-12-09`
- **Context:** Ở v1.0.0, `npm audit --omit=dev` báo 1 lỗ hổng mức `high` trên `zod@3.x` (`GHSA-mrhx-c7xc-m3w5`, CVSS 7.5, CWE-770, ảnh hưởng `<4.6.6`). Ngoài ra, `vitest@3.2.7` / `@vitest/ui@3.2.7` (chỉ nằm trong `devDependencies`, không bundle vào `dist/`) có 4 advisory dev-only (2 critical, 2 moderate) yêu cầu nâng semver-major lên `vitest@5.1.2`.
- **Decision:**
  - Nâng cấp runtime dependency lên **`zod@^4.6.7`** (không dùng `--force`), cập nhật 2 điểm tương thích tối thiểu: `z.iso.datetime({ offset: true })` tại `src/core/schemas/content.schema.ts:31` và bỏ tham số generic `z.ZodTypeDef` đã gỡ trong Zod v4 tại `src/core/engine/packLoader.ts:168`. Kết quả `npm audit --omit=dev` đạt **`0` lỗ hổng**.
  - **Giữ nguyên `vitest@3.2.7` / `@vitest/ui@3.2.7`** trong phạm vi v1.1 để tránh rủi ro nâng major test runner/Vite ngoài phạm vi, và công bố minh bạch trong `docs/evidence/SECURITY-DEPENDENCY-REPORT.md`.
- **Consequences:**
  - (+) Loại bỏ triệt để advisory production thay vì chỉ dựa vào giới hạn `10 MiB` trong `src/storage/backup.ts` (vẫn giữ lớp chặn `10 MiB` làm defense-in-depth).
  - (-) Cần theo dõi nâng cấp `vitest@5` trong đợt bảo trì tooling riêng sau v1.1.
- **Revisit Trigger:** Khi có đợt nâng cấp Vite/Vitest hoặc yêu cầu CI audit bao gồm cả `devDependencies`.

---

## ADR-012: Shared `wrapMathSymbol()` Helper with Strict IT3120 UML Guard (v1.1 / F3)

- **Status:** Accepted
- **Date:** `2026-12-09`
- **Context:** Nhiều ô ký hiệu biến công thức (`v.symbol`) và ký hiệu định nghĩa (`def.symbol`) trong bài học `IT3190` chứa cú pháp LaTeX trần (như `w_i`, `\lambda`, `D = {x_i}`), nhưng nếu tự động bọc `$...$` toàn cục trên cả 3 môn sẽ làm hỏng ký pháp UML của `IT3120` (`<<stereotype>>`, `[guard]`, `{nhãn = giá trị}`, ký tự vẽ khung, tiền tố visibility, từ viết tắt thường).
- **Decision:** Dùng duy nhất bộ renderer `src/components/MathText.tsx` và export `wrapDisplayLatex()`, `isMathDefinitionSymbol()`, `wrapMathSymbol(symbol, 'formula-variable' | 'definition-symbol')` (cùng hỗ trợ block `\[...\]` một dòng và bảo vệ math/fence `maskProtectedMathAndFences()` trong `studentText.ts`). Quy tắc phân loại chặn tường minh ký pháp UML `IT3120`, code escape và đường dẫn cục bộ; đồng thời bổ sung các kiểm tra vệ sinh LaTeX vào `scripts/validate-content.mjs`.
- **Consequences:**
  - (+) 100% ký hiệu công thức/định nghĩa toán `IT3190` render qua KaTeX mà giữ nguyên vẹn 32/32 chip ký hiệu UML `IT3120`.
  - (+) Ngăn chặn hồi quy LaTeX trần trực tiếp ở gate `npm run validate:content`.
  - (-) Khi bổ sung định nghĩa môn mới có ký pháp đặc thù, cần thêm case regression vào `tests/unit/math-rendering.test.tsx`.
- **Revisit Trigger:** Nếu bổ sung môn học thứ 4 có ký pháp toán/ký hiệu chuyên ngành khác.

---

## ADR-013: Explicit `worker/index.ts` with `not_found_handling: "none"` for Guaranteed Non-HTML 404s (v1.1 / F5)

- **Status:** Accepted *(Supersedes `not_found_handling: "single-page-application"` detail in `ADR-001`)*
- **Date:** `2026-12-09`
- **Context:** Cấu hình `assets.not_found_handling: "single-page-application"` ở v1.0.0 khiến các truy cập trực tiếp (`Sec-Fetch-Mode: navigate`) hoặc request tới đường dẫn tài nguyên bị thiếu (`/materials/*.pdf`, `/packs/*.json`, `/figures/*.png`, `/assets/*`, `/local-materials/*`) có thể nhận fallback `200 text/html` (`/index.html`), gây khó chẩn đoán lỗi tải PDF/pack và dễ tạo ảo giác tài liệu tồn tại.
- **Decision:** Chuyển `wrangler.jsonc` sang `"main": "./worker/index.ts"` với `assets: { directory: "./dist", binding: "ASSETS", not_found_handling: "none" }`. Asset tĩnh khớp file trên đĩa tiếp tục đi thẳng qua Cloudflare Static Assets (**0 Worker invocation, miễn phí**). Chỉ các đường dẫn miss mới đi qua `worker/index.ts`: trả **`404 text/plain; charset=utf-8`** (`X-Content-Type-Options: nosniff`, `Cache-Control: no-store`) cho mọi đường dẫn dưới `/materials/*`, `/packs/*`, `/figures/*`, `/assets/*`, `/local-materials/*`, file metadata, đuôi nhị phân/dữ liệu và request non-navigate non-HTML; trả **`405`** cho non-`GET`/`HEAD`; chỉ fallback `/index.html` (kèm security headers và `max-age=0, must-revalidate`) cho route điều hướng SPA hợp lệ. Song song siết fail-closed allowlist PII (`['CLEAN', 'REDACTED_VERIFIED']`) trong `resolveMaterialAccess()`, `scripts/upload-r2-materials.mjs`, và thêm `scripts/stage-static-materials.mjs` (Option B+, dry-run mặc định) + `scripts/check-dist-hygiene.mjs`.
- **Consequences:**
  - (+) Không bao giờ trả HTML 200 cho PDF/JSON/PNG/JS bị thiếu hoặc bị khóa quyền, kể cả khi mở trực tiếp trên thanh địa chỉ.
  - (+) Giữ nguyên chi phí 0 đồng cho toàn bộ traffic tĩnh hợp lệ và giữ nguyên trạng thái default-deny (`0/141` tài liệu gốc được duyệt).
  - (-) Yêu cầu bundle Worker cực nhẹ (`worker/index.ts`, ~3 KiB uncompressed, không thêm dependency runtime).
- **Revisit Trigger:** Nếu Cloudflare cung cấp cơ chế `exclude_patterns` native cho `single-page-application` đáp ứng tương đương header `nosniff`/`no-store` mà không cần entry Worker.

---

## ADR-014: Same-Origin Cloudflare Workers + D1 Free Tier cho Cloud Sync (v1.2.0)

- **Status:** Accepted
- **Date:** `2026-12-09`
- **Decision:** Mở rộng `worker/index.ts` định tuyến `/api/*` tới Cloudflare D1 (binding `DB`, region `APAC`) trên cùng origin với Workers Static Assets (`not_found_handling: "none"`). Mọi static asset khớp trong `./dist` vẫn bypass Worker (`0` invocation, miễn phí). Không bổ sung KV, Durable Objects, Queues hay R2; môi trường preview cô lập qua `wrangler.preview.jsonc` (`exam-studio-sync-preview` + `exam-studio-sync-preview-db`). Chi tiết: `docs/v1.2/CLOUD-SYNC-ARCHITECTURE.md` và `docs/v1.2/FREE-TIER-COST-ANALYSIS.md`.

---

## ADR-015: Google OIDC (`oauth4webapi@3.8.9` + `jose@6.3.1`) & Opaque SHA-256 Cookie Sessions (v1.2.0)

- **Status:** Accepted
- **Date:** `2026-12-09`
- **Decision:** Thay thế `arctic@3.7.0` (đã deprecated) bằng `oauth4webapi@3.8.9` (OpenID Certified) + `jose@6.3.1` (`RS256` pinned, JWKS remote cached) thực thi Authorization Code Flow + PKCE `S256`, ràng buộc `state` với cookie `HttpOnly` chống Login CSRF (`oauth_states` single-use `DELETE ... RETURNING`, TTL 10 phút), scope tối giản `openid email profile`, khóa định danh nội bộ UUID ánh xạ từ `(provider='google', provider_sub)` (không lưu Google access/refresh token), phiên opaque 32-byte lưu `SHA-256(token)` trong D1 `sessions.token_hash` qua cookie `__Host-es_session` (HTTPS) / `es_session` (localhost), TTL tuyệt đối 14 ngày / nhàn rỗi 7 ngày, xoay token tại 50% idle window. Fail-closed (`503 AUTH_NOT_CONFIGURED`) khi thiếu secrets.

---

## ADR-016: Per-Namespace IndexedDB Isolation, Transparent `db` Proxy & Dexie 4 DBCore Atomic Outbox (v1.2.0)

- **Status:** Accepted
- **Date:** `2026-12-09`
- **Decision:** Giữ nguyên tên DB khách `exam_studio_v1` (nâng cấp additive Dexie `version(1) -> version(2)`, giữ nguyên 13 bảng v1.1.0, bổ sung `practiceAttempts`, `_syncOutbox`, `_syncMeta`, `_syncEntityMeta`, `_syncTombstones`, `_syncConflicts`, `_migrationJournal`). Mỗi tài khoản đã đăng nhập dùng IndexedDB tách biệt vật lý `exam_studio_acct_<sha256_24(userId)>`. Export `db` dưới dạng `Proxy` trỏ tới instance đang hoạt động kết hợp `<Routes key={storageNamespace}>` để re-bind sạch mọi `liveQuery`. Middleware Dexie 4 DBCore tự mở rộng `readwrite` transaction để ghi outbox/causality nguyên tử (dùng `WeakSet` bỏ qua ghi remote pull chống echo loop, lọc tuyệt đối `customPdfs`, `readingProgress.isCustomPdf === true`, `zoomPercent`, và các trường UI cục bộ trong `appSettings`).

---

## ADR-017: Server-Issued Monotonic Cursor (`current_rev`), HLC & 180-Day Tombstones (v1.2.0)

- **Status:** Accepted
- **Date:** `2026-12-09`
- **Decision:** Incremental pull dựa trên `server_rev` đơn điệu do server cấp (`user_sync_state.current_rev`, `nextCursor` không nhảy quá `lastReturned.serverRev` khi có push đồng thời) kết hợp Hybrid Logical Clock (HLC 27 ký tự cố định neo theo `serverTimeMs`), idempotency ledger (`sync_idempotency`, dọn lười sau 7 ngày), tombstone giữ 180 ngày kèm nâng `min_valid_rev` trước khi purge (`HTTP 410 CURSOR_EXPIRED` kích hoạt forced merge-bootstrap không xóa dữ liệu local), và hợp nhất tất định theo từng loại bản ghi (đóng băng bất biến `exam_attempt` đã nộp; clone `--conflict-<deviceShort8>` khi nộp phân kỳ offline trên 2 thiết bị; không ghi đè im lặng `question_draft` đang có sửa cục bộ).

---

## ADR-018: Upgrade Dev Toolchain to `vitest@5.1.2` / `@vitest/ui@5.1.2` (Supersedes Deferred Clause of ADR-011)

- **Status:** Accepted
- **Date:** `2026-12-09`
- **Decision:** Nâng cấp `vitest` và `@vitest/ui` từ `3.2.7` lên `5.1.2` (tương thích trực tiếp `vite@6.4.6` qua peerDep `^6.4.0 || ^7.0.0 || ^8.0.0`; thay `test.poolOptions.forks.maxForks` bằng top-level `maxWorkers: 2` trong `vitest.config.ts`). Loại bỏ hoàn toàn 4 advisory dev-only tồn đọng từ v1.1.0 (`GHSA-82fw-gwwq-j7x9`, `GHSA-qxg6-89mg-rqv8`, `GHSA-5gmw-xhrv-c9v3`, `GHSA-85c8-ppgw-ccpr`); `npm audit` và `npm audit --omit=dev` cùng đạt `0` lỗ hổng.


