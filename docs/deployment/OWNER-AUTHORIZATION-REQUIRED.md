# Owner Authorization Required — Exam Studio v1.1.0

Tài liệu tóm tắt điều hành (executive sign-off) nêu rõ các quyết định **bắt buộc** của **Chủ dự án (Project Owner)** để mở khóa **Gate G-F6** (quyền công bố & quyền riêng tư) và **Gate G-F7** (deploy live Cloudflare / tạo & push GitHub). **Không có tài liệu nào được tự động phê duyệt (`0/141 APPROVED_*`); không có raw PII hay secret trong tệp này.**

- **Trạng thái tích hợp:** Nhánh `release/v1.1.0-integration` (merge commit `05edfb4` kết hợp Swarm A UX `4f47293` + Swarm B content `697030d`).
- **Tác động ngay tới Original Exam Viewer (F1) trên production:** Vì hiện tại có **`0/141`** tệp gốc được phê duyệt, khi deploy **Option B**, Original Exam Viewer ở production sẽ hiển thị **trạng thái `RESTRICTED` (0 PDF host công khai)** cho toàn bộ 141 mục — người học **vẫn mở được bản PDF cá nhân** qua tính năng nhập tệp cục bộ lưu thuần trong **browser IndexedDB** (0 byte upload lên mạng). Trên máy local dev, `/local-materials/:materialId` vẫn đọc trực tiếp từ 3 thư mục gốc read-only.

---

## 1. Phân nhóm 141 tệp tài liệu gốc theo quyết định yêu cầu (`docs/content/PUBLICATION-MANIFEST.json`)

### A. Giấy phép mở toàn tài liệu (`APPROVED_OPEN_LICENSE`) — **`0` tệp**
- Không có tệp nào trong 141 tệp mang tuyên bố giấy phép mở toàn văn (`140 UNKNOWN_REQUIRES_OWNER_CONFIRMATION`, `1 DUPLICATE_OF_CANONICAL`).
- *Ngoại lệ một phần:* `it3190-mat-008` (`L3-linear-regression.pdf`, p.22) chỉ ghi nhận `CC BY 4.0` cho **1 hình Wikimedia duy nhất**, không áp dụng cho cả bộ slide.

### B. Chờ chủ dự án xác nhận quyền phân phối — `CLEAN` (`110` tệp, `140.37 MiB`)
Không phát hiện PII trong lớp text searchable; cần xác nhận có quyền phân phối công khai hay giữ `LOCAL_ONLY`:
- **`it3190` (`14` tệp):**
  - `SLIDE` (13): `it3190-mat-002..014`
  - `SYLLABUS_OR_ADMIN` (1): `it3190-mat-001`
- **`it3180` (`67` tệp):**
  - `SLIDE` (38): `it3180-mat-003..009`, `it3180-mat-011..016`, `it3180-mat-018..021`, `it3180-mat-023..028`, `it3180-mat-032..034`, `it3180-mat-036`, `it3180-mat-038..042`, `it3180-mat-044..046`, `it3180-mat-048`, `it3180-mat-050..051`
  - `EXERCISE_OR_LAB` (21): `it3180-mat-001..002`, `it3180-mat-010`, `it3180-mat-017`, `it3180-mat-022`, `it3180-mat-029..031`, `it3180-mat-035`, `it3180-mat-037`, `it3180-mat-043`, `it3180-mat-047`, `it3180-mat-049`, `it3180-mat-052..059`
  - `ORIGINAL_FINAL_EXAM` (4): `it3180-mat-065`, `it3180-mat-081..083`
  - `SAMPLE_EXAM` (3): `it3180-mat-076..077`, `it3180-mat-080`
  - `MIDTERM_EXAM` (1): `it3180-mat-068`
- **`it3120` (`29` tệp):**
  - `SLIDE` (12): `it3120-mat-002..012`, `it3120-mat-014`
  - `ORIGINAL_FINAL_EXAM` (10): `it3120-mat-015..018`, `it3120-mat-021..022`, `it3120-mat-024..025`, `it3120-mat-028`, `it3120-mat-038`
  - `SAMPLE_EXAM` (5): `it3120-mat-030..034`
  - `MIDTERM_EXAM` (1): `it3120-mat-029`
  - `SYLLABUS_OR_ADMIN` (1 **`.docx` duy nhất**): `it3120-mat-013` (`15,414 B`, `0` câu hỏi tham chiếu — **chỉ chuyển PDF sau khi được phê duyệt**)

### C. Chờ rà soát quyền riêng tư thủ công + xác nhận bản quyền — `NEEDS_MANUAL_REVIEW` (`22` tệp unique, `89.63 MiB`)
Bị chặn tự động bởi `piiStatus` allowlist cho tới khi kiểm tra & che mờ (nếu cần) rồi đổi sang `CLEAN` / `REDACTED_VERIFIED`:
- **`it3190` (`4`):** `it3190-mat-015`, `it3190-mat-016` *(có thêm `studocu_downloader_footer` + `watermark_id`)*, `it3190-mat-017`, `it3190-mat-018`.
- **`it3180` (`12`):** `it3180-mat-060` *(URL LMS)*, `it3180-mat-061` *(18.25 MiB, ảnh + URL LMS)*, `it3180-mat-062` *(ảnh)*, `it3180-mat-063` *(URL LMS)*, `it3180-mat-064` *(18.61 MiB, ảnh + URL LMS)*, `it3180-mat-067` *(URL MOOC nội bộ)*, `it3180-mat-070` *(ảnh)*, `it3180-mat-071` *(URL LMS)*, `it3180-mat-073` *(10.06 MiB, ảnh + URL LMS)*, `it3180-mat-074` *(ảnh + URL LMS)*, `it3180-mat-075` *(ảnh)*, `it3180-mat-079` *(ảnh)*.
- **`it3120` (`6`):** `it3120-mat-020` *(ảnh)*, `it3120-mat-023` *(ảnh + URL MOOC nội bộ)*, `it3120-mat-026` *(URL LMS)*, `it3120-mat-027` *(URL LMS)*, `it3120-mat-036` *(URL LMS)*, `it3120-mat-037` *(URL LMS)*.

### D. Bản sao trùng byte (`DUPLICATE_ALIAS`) — **`1` tệp** (`0.60 MiB`)
- `it3180-mat-069` → trùng SHA-256 (`a71e4d298d65...`) với `it3180-mat-060` (cùng cờ `lms_url_with_attempt_or_token`). Đi theo quyết định của `it3180-mat-060`, không upload/stage trùng lặp.

### E. `HOLD_PRIVACY` — Bắt buộc redaction thực sự (text + image + metadata + embedded objects) HOẶC giữ `LOCAL_ONLY` — **`7` tệp** (`10.78 MiB`)
- `it3190-mat-019` (`0.71 MiB`) — email SV `sis.hust`, MSSV 8 chữ số (p.1), footer/watermark StuDocu (p.1–8).
- `it3190-mat-020` (`1.88 MiB`) — dòng chào tên người dùng MS Forms (p.1).
- `it3180-mat-066` (`1.32 MiB`) — ảnh scan p.1 chứa họ tên + MSSV SV, kèm trang ảnh chưa OCR.
- `it3180-mat-072` (`3.13 MiB`) — email SV (p.1), email GV (p.31), email trong PDF metadata, tên giảng viên trong tên tệp gốc.
- `it3180-mat-078` (`0.28 MiB`) — email cá nhân + footer/watermark StuDocu (p.1–3).
- `it3120-mat-001` (`0.71 MiB`) — SĐT di động VN + email GV (p.3) *(cũng có thể chọn link-only hoặc `LOCAL_ONLY`)*.
- `it3120-mat-035` (`2.76 MiB`) — email SV & MSSV 8 chữ số (20 hits: p.1–6, 8, 10) + header/watermark SEB & trang ảnh (26 trang).

### F. **KHÔNG CÔNG BỐ (`DO NOT PUBLISH` — giữ `LOCAL_ONLY`)** — **`1` tệp** (`4.01 MiB`)
- **`it3120-mat-019`** (`PTTKHT IT3120/Đề cuối kỳ/Phân tích thiết kế hệ thống - cuối kì 20202.pdf`): chứa 12 trang (p.3–14) ảnh bài làm viết tay của sinh viên kèm họ tên + MSSV (p.3). Phần đề thi p.1–2 đã có bản văn bản sạch độc lập là **`it3120-mat-038`** nên **không cần và không nên công bố** bản gốc `it3120-mat-019`.

---

## 2. Phạm vi phê duyệt nội dung phái sinh (Derived Content)

Chủ dự án cần xác nhận riêng đối với gói nội dung đóng gói trong `public/packs/` và `public/figures/` (phân tách với tệp PDF thô):
- **`1,607` câu hỏi** (`1,507 VERIFIED`, `67 PROVISIONAL`, `14 CONFLICTING`, `19 UNVERIFIED`), **`42` đề thi** (`29 COMPLETE / 11 PARTIAL / 2 EMPTY`), **`44` bài học**, **`245` flashcards**, **`131` mục Cheat Sheet**, và **`500` hình ảnh PNG** (`26.70 MiB`).
- **Kết quả quét PII tự động (v1.1):** `0` email, `0` MSSV 8 chữ số, `0` SĐT, `0` URL/token LMS, `0` đường dẫn `/Users/` trong 27 JSON pack; `0` key metadata ẩn trên `500/500` PNG; **`0` hit PII trên `94/94` PNG** có nguồn từ tệp `HOLD_PRIVACY` qua Apple Vision OCR `accurate`.
- **Liên kết nguồn `HOLD_PRIVACY` đáng lưu ý:**
  - `151` câu hỏi có `sourceRef` chạm tệp `HOLD_PRIVACY` (`it3190`: 70, `it3180`: 61, `it3120`: 20), trong đó **`6` câu chỉ có nguồn từ `HOLD_PRIVACY`**: `it3180-q-m72v11-002`, `it3180-q-m72v11-011`, `it3180-q-m72v11-012`, `it3180-q-m72v11-014`, `it3180-q-m72v11-016`, `it3180-q-m72v11-020`.
  - `3` đề `PARTIAL` gắn nguồn `HOLD_PRIVACY`: `it3190-exam-20242-final` (39/40), `it3180-exam-20211-final` (20/20 `PARTIAL`), `it3120-exam-20242-mock` (17/20).
  - Khuyến nghị kiểm tra nhanh bằng mắt **`26` ảnh crop** nằm trên đúng số trang từng bị gắn cờ (`3` ảnh `it3180-mat-078` p.1–2 + `23` ảnh `it3120-mat-035` p.2–6, 8, 10; danh sách chi tiết trong [PUBLICATION-CHECKLIST.md](PUBLICATION-CHECKLIST.md) §5).

---

## 3. Quyết định Cloudflare (Gate G-F7)

- **Trạng thái hiện tại:** `wrangler 4.172.0` (`NOT_AUTHENTICATED`), `CLOUDFLARE_API_TOKEN=NOT_SET`, `CLOUDFLARE_ACCOUNT_ID=NOT_SET`, không có Cloudflare plugin OAuth kết nối.
- **Vui lòng chọn:**
  1. **Phương án hosting:** `[ ] Option B (App only, 0 PDF, $0, không thẻ)` · `[ ] Option B+ (Workers Static Assets + PDF đã duyệt <25 MiB, $0, không thẻ, 200 OK full fetch)` · `[ ] Option A (Workers + R2 custom domain, native 206 Range, yêu cầu gắn thẻ kích hoạt dù $0 trong Free Tier 10 GB-mo)` · `[ ] Chưa deploy`.
  2. **Mục tiêu Worker / Domain:** tên Worker đề xuất `exam-studio`; `*.workers.dev` hay custom domain `__________________`.
  3. **Cách xác thực:** tự chạy `npx --no-install wrangler login` trên máy cá nhân hoặc nạp scoped `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID` vào shell/CI.

---

## 4. Quyết định GitHub Repository (Gate G-F7)

- **Tài khoản `gh` CLI đang đăng nhập:** **`StayCooI`** (`github.com`, `https`, scopes `gist, read:org, repo, workflow`).
- **Remote hiện tại:** trống (`0` remote; `0` tệp nguồn thô được Git track).
- **Tên repo đề xuất:** `StayCooI/Exam-Studio`.
- **Vui lòng chọn:** `[ ] Giữ local (không tạo remote/push)` · `[ ] Private (Khuyến nghị mặc định)` · `[ ] Public` *(chỉ chọn sau khi đồng ý công khai cả nội dung phái sinh tại §2)*.

---

## 5. Xác nhận mở khóa

- **Chủ dự án:** `________________________` · **Ngày:** `____-__-__`
- **Tệp/nhóm được phê duyệt đổi sang `APPROVED_PUBLIC`:** `____________________________________`
- **Ghi chú:** `____________________________________________________________________`
