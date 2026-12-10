# Cloudflare Free Tier Quota Impact Report — Exam Studio v1.3.0 (IT3100 OOP Expansion)

- **Ngày lập:** 2026-12-10 *(Phase O0/O6.1 Baseline & Quota Impact Model; sẽ cập nhật số đo `MEASURED` sau khi hoàn thành pack IT3100 và chạy lại `scripts/benchmark-cloud-sync-capacity.mjs` tại Phase O6/O7)*
- **Mục tiêu chi phí:** **`$0/month`** (100% Cloudflare Workers Static Assets + Cloudflare D1 Free Tier, không bật billing/paid add-ons)
- **Tác giả:** `qa-integration-engineer`
- **Tài liệu nền tham chiếu:** `docs/v1.2/FREE-TIER-CAPACITY-REPORT.md`, `docs/v1.2/CLOUDFLARE-DEPLOYMENT-REPORT.md`

---

## 1. Hiện trạng tài nguyên v1.2.0 (`MEASURED`)

### 1.1. Footprint tĩnh (`public/` và Production `dist/`)

Đo trực tiếp trên workspace `feature/oop-expansion` (`public/`) và kiểm chứng đối chiếu với bản build production v1.2.0 (`dist/` gồm `139` PDF `APPROVED_PUBLIC` đã kiểm duyệt):

| Thành phần | Số tệp (`MEASURED`) | Tổng dung lượng (`MEASURED`) | Tệp lớn nhất (`MEASURED`) | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| `public/packs/` (3 môn) | `27` | `10,836,157 B` (`10.33 MiB`) | `6,011,838 B` (`5.73 MiB` — `it3180/questions.json`) | `it3120`: `2.98 MiB`, `it3180`: `6.25 MiB`, `it3190`: `1.11 MiB` |
| `public/figures/` (3 môn) | `500` | `28,001,698 B` (`26.70 MiB`) | `992,721 B` (`0.95 MiB` — `it3180-fig-m76-p09-02.png`) | `it3120`: `321` (`16.01 MiB`), `it3180`: `168` (`9.26 MiB`), `it3190`: `11` (`1.43 MiB`) |
| `public/` gốc (`_headers`, `favicon.svg`, `.assetsignore`) | `3` | `2,573 B` (`2.5 KiB`) | `1,456 B` | — |
| **Tổng `public/` hiện tại** | **`530`** | **`38,840,428 B` (`37.04 MiB`)** | **`5.73 MiB`** | — |
| `dist/assets/` (JS/CSS/Fonts/KaTeX/pdf.js) | `~200` | `~5.9 MiB` | `< 2 MiB` | Bundled bởi Vite |
| `dist/materials/` (`139` PDF `APPROVED_PUBLIC`) | `139` | `245,969,066 B` (`234.57 MiB`) | `18,659,256 B` (`17.79 MiB` — `it3180-mat-064-47422620.pdf`) | Theo `PUBLICATION-MANIFEST.json` (`allUniqueUnder25MiB: true`) |
| **Tổng Production `dist/` v1.2.0** | **`870`** *(Wrangler đếm `883`)* | **`277.4 MiB`** | **`17.79 MiB`** | `4.42%` trần `20,000` tệp; `71.2%` trần `25 MiB`/tệp |
| **Worker Script Bundle** | `1` | `981.02 KiB` raw (`167.58 KiB` gzip) | `167.58 KiB` gzip | `5.45%` trần `3 MiB` gzip (Workers Free); startup `42 ms` |

### 1.2. Hiện trạng Cloudflare D1 & Workers (`MEASURED` từ v1.2.0)

| Hạn mức Cloudflare Free Tier | Giới hạn | Hiện trạng v1.2.0 | Tỷ lệ sử dụng |
| --- | ---: | --- | ---: |
| **Workers Static Assets — số tệp** | `20,000` files | `883` files (production `dist/`) | **`4.42%`** |
| **Workers Static Assets — cỡ tối đa/tệp** | `25 MiB` (`26,214,400 B`) | `17.79 MiB` (`18,659,256 B`) | **`71.18%`** |
| **Workers Static Assets — băng thông & lượt gọi** | **Không giới hạn / `0` Worker req** | Phục vụ thẳng từ edge (`not_found_handling: "none"`) | **`0%` Worker quota** |
| **Workers Requests / ngày** | `100,000` req/ngày | `19` req/DAU/ngày (`S8a`) → trần `5,263` DAU | Rất dư dả |
| **Workers CPU Time / invocation** | `10 ms` danh nghĩa | `< 0.5 ms` cho `/api/sync/*` (`Zod <= 0.33 ms`) | `< 5%` |
| **D1 Rows Read / ngày** | `5,000,000` rows/ngày | `554` rows/DAU/ngày (`S8a` sau Wave R3) → trần `9,025` DAU | Rất dư dả |
| **D1 Rows Written / ngày (#1 Bottleneck)** | **`100,000` rows/ngày** | **`1,568` rows/DAU/ngày** (`S8a`, 218 muts) → **trần `63` DAU** (`31` DAU ở tuần thi 2×) | **Nút thắt số 1** |
| **D1 Max Database Size (`exam-studio-sync-db`)** | **`500 MB`** (`500,000,000 B`) | Live hiện tại `188,416 B` (`1` user, `29` records); trần lưu trữ: `1,219` Light / `332` Typical / `116` Heavy (3 môn) | `0.038%` hiện tại |
| **D1 Subrequests / Invocation** | `50` subreq | Tối đa `10` (batch 50 muts) — `12` nếu trùng lazy compaction 24h | `20%–24%` |

---

## 2. Dự báo tác động của IT3100 lên Static Assets (`MODELED`)

> *Lưu ý: Con số chính xác cho `it3100` sẽ được cập nhật sang `MEASURED` sau khi `material-engineer` hoàn tất Phase O1 inventory và Phase O3/O4 sinh xong pack + hình ảnh.*

| Hạng mục bổ sung cho `it3100` | Kịch bản Thấp | Kịch bản Cơ sở (Dự kiến) | Kịch bản Cao | Rủi ro đối với Free Tier |
| --- | ---: | ---: | ---: | --- |
| `public/packs/it3100/*.json` (`9` files) | `1.5 MiB` | `3.0 MiB` | `5.5 MiB` | **Thấp** — lớn nhất `questions.json` dự kiến `2–4.5 MiB` (`< 18%` trần `25 MiB`). |
| `public/figures/it3100/*` (sơ đồ UML, class diagram, code crops) | `30` files (`2 MiB`) | `80` files (`6 MiB`) | `180` files (`15 MiB`) | **Thấp** — ưu tiên nén PNG/WebP `< 500 KiB`/ảnh. |
| `dist/materials/it3100/*.pdf` (`APPROVED_PUBLIC`, tùy kết quả O1) | `15` files (`20 MiB`) | `40` files (`65 MiB`) | `80` files (`150 MiB`) | **TRUNG BÌNH (kiểm tra trần `25 MiB`/file!)** — bắt buộc kiểm tra từng PDF gốc; nếu có slide/giáo trình `> 25 MiB` phải nén xuống `< 22 MiB` hoặc để `LOCAL_ONLY`. |
| Code JS/CSS mới (Java syntax highlight nhẹ, short/written UI) | `+15 KiB` | `+40 KiB` | `+80 KiB` | **Rất thấp** — ưu tiên tokenizer Java nhẹ tự viết thay vì kéo thư viện highlight nặng (như `shiki`/`monaco` nhiều MB). |
| **Tổng `dist/` dự kiến (v1.3.0)** | **`~935` files** (`~301 MiB`) | **`~1,015` files** (`~352 MiB`) | **`~1,155` files** (`~448 MiB`) | **`4.7%–5.8%`** trần `20,000` tệp! |

### Cổng kiểm tra bắt buộc cho `dist/` v1.3.0
- Cập nhật `STAGED_PDF_KEY_RE` trong `scripts/check-dist-hygiene.mjs:40-41` để chấp nhận `it3100` (`materials/(it3190|it3180|it3120|it3100)/...`) và bổ sung thư mục nguồn OOP vào `RAW_DIR_RE` để đảm bảo không bao giờ lộ tài liệu chưa duyệt.
- Chạy `node scripts/check-dist-hygiene.mjs --dir dist --allow-approved-materials` xác nhận: `files << 20,000`, `maxFileBytes <= 25 MiB`, `0` `LOCAL_ONLY` PDFs, `0` PII/secrets.

---

## 3. Dự báo tác động của IT3100 lên Cloudflare D1 & Workers (`MODELED`)

### 3.1. Kích thước bản ghi đơn lẻ (`MAX_SINGLE_RECORD_BYTES = 256 KiB`)

| Bản ghi mới / thay đổi trong v1.3 | Kích thước JSON dự kiến (`MODELED`) | % trần `256 KiB` | Đánh giá |
| --- | ---: | ---: | --- |
| `question_draft` (câu `short_answer`) | `~450–700 B` | `0.2%–0.3%` | An toàn tuyệt đối |
| `question_draft` (câu `written_code` Java, ~50–100 dòng code + scratchpad) | `~2.5–6.0 KiB` (trần schema `textAnswer <= 16 KiB`) | `1.0%–2.3%` | An toàn (trần cứng `16 KiB` + `32 KiB` scratchpad = `48 KiB` << `256 KiB`) |
| `exam_attempt` (đề thi thử IT3100: **45 MCQ + 2 tự luận**, đã nộp kèm frozen snapshot) | `~14.0 KiB` (45 MCQ) + `~4.0–8.0 KiB` (2 bài Java) = **`~18–22 KiB`** | **`7.0%–8.6%`** | An toàn tuyệt đối (kể cả khi viết tối đa `2 × 16 KiB = 32 KiB`, tổng chỉ `~48 KiB` = `18.8%` trần) |
| `practice_attempt` (sự kiện tự chấm `written_code`) | `~1.5–4.0 KiB` | `0.6%–1.6%` | An toàn |

### 3.2. Nút thắt #1: `D1 rows written / day` (`100,000` writes/ngày)

Mỗi mutation **mới** ghi **`7` D1 rows written** (`4` trên `sync_records` + `3` trên `sync_idempotency`); mutation **cập nhật tại chỗ** ghi **`6` rows written** (`3 + 3`).

So sánh kịch bản ngày học cường độ cao khi bổ sung môn thứ 4 (`IT3100`) và cấu hình đề thi thử OOP dài hơn (**45 MCQ + 2 tự luận = 47 câu**, so với đề mẫu 25 câu trong `S8a` v1.2):

| Hồ sơ DAU đăng nhập / ngày | Mutations / ngày | HTTP req / ngày | `rows_read` / ngày | `rows_written` / ngày | Ngưỡng `70%` | Ngưỡng `85%` | Trần `100%` (DAU) | Trần tuần thi 2× (DAU) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **v1.2 Baseline `S8a`** *(40 MCQ + 1 đề 25Q + 20 FC + 6 bm + 2 bài)* (`MEASURED`) | `218` | `19` | `554` | **`1,568`** | `44` | `54` | **`63`** | **`31`** |
| **v1.3 `S8a-OOP` (1 đề OOP 47Q + 40 câu thực hành gồm 5 tự luận + 20 FC + 6 bm + 2 bài)** (`MODELED`) | `~266` | `~21` | `~660` | **`~1,910`** *(+21.8%)* | `36` | `44` | **`52`** | **`26`** |
| **v1.3 Ngày ôn 4 môn hỗn hợp nhẹ** *(18 MCQ + 2 tự luận + 12 FC + 2 bm)* (`MODELED`) | `~74` | `~7` | `~185` | **`~530`** | `132` | `160` | **`188`** | **`94`** |
| **Chế độ Khách (Guest, không đăng nhập)** (`MEASURED`) | `0` | `0`–`1` | **`0`** | **`0`** | ∞ | ∞ | **Không giới hạn** | **Không giới hạn** |

> [!WARNING]
> **Rủi ro viết liên tục khi gõ mã Java (`written_code`):** Nếu trình soạn thảo mã Java ghi vào Dexie `questionDrafts` trên mỗi phím bấm, `outboxMiddleware` sẽ ghi cục bộ liên tục, tuy nhiên `CloudSyncEngine` đã có cửa sổ gom **debounce `5,000 ms`** và outbox **coalesce theo khóa duy nhất `[entityType+entityKey]`**. **Yêu cầu bắt buộc khi implement UI IT3100:**
> 1. Debounce việc lưu nháp `textAnswer` vào Dexie tối thiểu **`800–1,500 ms`** (hoặc onBlur / trước khi chuyển câu) để giảm I/O IndexedDB và tránh xả nhiều đợt push liên tiếp khi sinh viên đang gõ code kéo dài nhiều phút.
> 2. Trong `MockExamRunnerPage`, giữ cơ chế autosave định kỳ (ví dụ `15–30s` hoặc khi đổi câu), **tuyệt đối không** đẩy `exam_attempt` lên D1 theo từng ký tự gõ mã Java!

### 3.3. Dung lượng lưu trữ D1 (`500 MB` max / database, `SOFT_MAX_APPROX_BYTES = 16 MiB` / user)

Ngoại suy tuyến tính từ bảng đo SQLite 4 KiB page (`FREE-TIER-CAPACITY-REPORT.md §6, §8`, hệ số khuếch đại `~2.22×` gồm B-tree + index + `sync_idempotency` 7 ngày + tombstone):

| Hồ sơ tài khoản (4 môn) | Thành phần ước tính | Raw JSON (`MODELED`) | Tổng D1 gồm index + meta | % Soft Limit `16 MiB`/user | Sức chứa trên `500 MB` DB (`70%` / `85%` / `100%`) |
| --- | --- | ---: | ---: | ---: | --- |
| **Light (4 môn)** | 130 Q (10 tự luận), 160 PA, 130 draft, 30 mistake, 55 FC, 20 bm, 14 lesson, 1 mock 47Q | `~260 KiB` | **`~0.57 MiB`** | `3.6%` | `614` / `745` / **`877`** tài khoản |
| **Typical (4 môn)** | 450 Q (30 tự luận), 650 PA, 450 draft, 120 mistake, 160 FC, 55 bm, 35 lesson, 6 mock (gồm 2 OOP 47Q) | `~950 KiB` | **`~2.06 MiB`** | `12.9%` | `169` / `206` / **`242`** tài khoản |
| **Heavy Semester (4 môn, ôn sâu cả 4 môn)** | 1,350 Q (80 tự luận), 2,000 PA, 1,350 draft, 330 mistake, 340 FC, 130 bm, 60 lesson, 20 mock (gồm 5 OOP 47Q) | `~2.68 MiB` | **`~5.85 MiB`** | **`36.6%`** *(~4,300 / 15,000 active records = 28.7%)* | `59` / `72` / **`85`** tài khoản |

- **Đánh giá Soft Limit per-user (`15,000` active records & `16 MiB` trong `worker/sync.ts:59-60`):** Ngay cả sinh viên ôn chuyên sâu cả 4 môn chỉ dùng **`~28.7%`** giới hạn bản ghi và **`~36.6%`** giới hạn dung lượng -> **không cần nới rộng soft limit**, tiếp tục bảo vệ D1 khỏi lạm dụng.
- **Worker CPU Time (`10 ms` danh nghĩa):** Validation Zod cho `textAnswer` (kiểm tra `typeof === 'string'` và `.max(16_000)`) tốn `< 0.02 ms` -> vẫn nằm dưới `1 ms` cho batch 50 mutations (`< 10%` trần CPU).

---

## 4. Khuyến nghị bảo vệ Quota & Kế hoạch đo thực nghiệm (Phase O6/O7)

1. **Giữ `$0/month` Free Tier trong toàn bộ v1.3.0:** Không cần nâng cấp Workers Paid hay kích hoạt R2 trừ khi có PDF `APPROVED_PUBLIC` của IT3100 vượt quá `25 MiB` không thể nén, hoặc lượng DAU đăng nhập thực tế vượt ngưỡng giám sát `70%` (`~36` DAU chuyên sâu / `~130` DAU ôn nhẹ).
2. **Kiểm soát phát sinh ghi D1 từ câu tự luận (`written_code`):**
   - Bắt buộc debounce ghi Dexie `questionDrafts` khi nhập mã Java (`>= 1,000 ms`) và không push `exam_attempt` trên từng phím bấm.
   - Đảm bảo `outboxMiddleware.ts` kiểm tra semantic diff (`omitUpdatedAt`) bao gồm cả `textAnswer` để bỏ qua các lần `put()` không đổi nội dung.
3. **Kế hoạch đo thực tế (`MEASURED`) trước khi phát hành Preview/Production:**
   - Mở rộng `scripts/benchmark-cloud-sync-capacity.mjs` thêm kịch bản `S8a-OOP` (45 MCQ + 2 tự luận Java 4 KiB + thực hành short_answer/written_code) chạy trên local Wrangler D1 `getPlatformProxy` (tuyệt đối không bắn tải vào D1 từ xa).
   - Cập nhật bảng `MEASURED` vào chính báo cáo này và đối chiếu `dist/` thực tế bằng `scripts/check-dist-hygiene.mjs --dir dist --allow-approved-materials` trước Release Gate cuối cùng.

---

## 5. Cập nhật từ Phase O1 Inventory & Phase O6.3 Testing (2026-12-10)

1. **Cảnh báo kích thước PDF gốc IT3100 từ Phase O1 (`material-engineer` #10 — `MEASURED`):**
   - Trong 56 tệp nguồn IT3100 (`374.15 MiB` tổng), có đúng **3 PDF vượt trần `25 MiB` của Cloudflare Workers Static Assets**:
     - `it3100-mat-002`: `46.92 MiB` (bắt buộc nén xuống `< 22 MiB` nếu đưa vào `APPROVED_PUBLIC`, nếu không giữ `LOCAL_ONLY`).
     - `it3100-mat-011`: `44.65 MiB` (bắt buộc nén xuống `< 22 MiB` nếu đưa vào `APPROVED_PUBLIC`, nếu không giữ `LOCAL_ONLY`).
     - `it3100-mat-038`: `53.69 MiB` (đã loại vĩnh viễn thành `LOCAL_ONLY` vì là bản trùng của `m024`).
   - Hiện có `0` PDF IT3100 ở trạng thái `APPROVED_PUBLIC` (chính sách default-deny chờ duyệt quyền công bố của Product Owner), nên footprint `dist/materials/` chưa tăng cho đến khi có phê duyệt chính thức.
2. **Bảo vệ ghi D1 từ Phase O6.3 (`MEASURED` qua `tests/integration/v13-sync-compat.test.ts`):**
   - **Đã khắc phục lỗi nhân đôi `practice_attempt` trong `savePostExamSelfCheck()` (S6):** giảm từ `2` xuống `1` bản ghi `practice_attempt` mỗi lượt tự chấm (`14 → 7` D1 rows written / tự chấm, tiết kiệm `50%` chi phí ghi D1 cho câu tự luận).
   - **Đã xác minh bảo vệ `503 QUOTA_EXCEEDED` (S16):** `100%` hàng đợi `_syncOutbox` cho `it3100` được bảo toàn xuyên suốt cửa sổ backoff và đẩy sạch khi máy chủ phục hồi.
   - **Xác minh giới hạn payload `textAnswer` (S4):** `validateSyncPayloadForEntity` chặn chặt mọi `textAnswer > 16,000` ký tự trước khi ghi vào D1.
