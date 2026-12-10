# Security & Privacy Hygiene Report — Exam Studio v1.3.0 (IT3100 OOP Expansion)

- **Ngày kiểm tra:** `2026-12-10`
- **Nhánh:** `feature/oop-expansion`
- **Phạm vi:** `src/`, `shared/`, `worker/`, `public/packs/it3100/`, `dist/`, `docs/v1.3/`, `migrations/`, `tests/`
- **Kết luận chung:** **PASS** — `0` vulnerabilities trong runtime dependencies, `0` leaked secrets, `0` unmasked PII/MSSV/email trong bundle & packs, `0` unapproved IT3100 PDFs trong `dist/`, và cách ly tài khoản (account isolation) giữa các user Cloud Sync được xác minh tự động.

---

## 1. Dependency Vulnerability Audit (`npm audit --omit=dev`)

| Kiểm tra | Lệnh | Kết quả | Chi tiết |
| --- | --- | --- | --- |
| Production dependencies | `npm audit --omit=dev` | **PASS** (`EXIT 0`) | `found 0 vulnerabilities` |

---

## 2. Dist Bundle & Publication Hygiene (`check-dist-hygiene.mjs`)

Lệnh kiểm tra chạy trên bản build production mới nhất (`npm run build` → `dist/`):

```bash
node scripts/check-dist-hygiene.mjs --dir dist --json
```

| Chỉ số | Giá trị đo được | Giới hạn / Yêu cầu | Trạng thái |
| --- | --- | --- | --- |
| `ok` | `true` | `true` (`EXIT 0`) | **PASS** |
| `fileCount` | `740` | `<= 20,000` (Cloudflare Pages/Assets) | **PASS** |
| `totalBytes` | `47,688,658 B` (`45.48 MiB`) | Gọn, không phình tài nguyên | **PASS** |
| `maxFile` | `packs/it3180/questions.json` (`6,011,838 B` / `5.73 MiB`) | `<= 25 MiB` / file | **PASS** |
| `approvedPdfCount` (IT3100) | `0` | Default-deny cho toàn bộ 56 tài liệu IT3100 chưa duyệt công khai | **PASS** |
| `warnings` / `failures` | `[]` / `[]` | `0` | **PASS** |

### Ghi nhận sửa lỗi false-positive trong quá trình QA
- Ở lượt chạy `check-dist-hygiene.mjs` ban đầu, regex quét MSSV 8 chữ số (`ID8_RE`) bắt nhầm trường kỹ thuật `"sizeBytes": 20XXXXXX` trong `packs/it3100/materials.json` (kích thước file tính bằng byte, không phải MSSV).
- `@architecture-engineer` đã khắc phục bộ lọc trong `scripts/check-dist-hygiene.mjs` (loại trừ trường JSON số học `sizeBytes` trong khi vẫn giữ nguyên kiểm tra MSSV 8 chữ số trong chuỗi văn bản) và bản chạy lại xác nhận **EXIT 0**, `0` failures, `0` warnings.

---

## 3. Chính sách Default-Deny & Bảo toàn Dữ liệu Gốc (IT3100 Materials)

- Tổng số tài liệu nguồn IT3100 được lập chỉ mục trong `public/packs/it3100/materials.json`: **56**.
  - `APPROVED_PUBLIC`: **0** (không một file PDF/PPTX/DOCX/ZIP gốc nào của IT3100 được copy vào `public/source-files/` hay `dist/`).
  - `PENDING_OWNER_REVIEW`: **37**
  - `HOLD_PRIVACY`: **17** (tài liệu sinh viên / bài làm / tài liệu có watermark hoặc dấu vết cá nhân — giữ cục bộ tuyệt đối).
  - `DUPLICATE_ALIAS`: **1**
  - `LOCAL_ONLY`: **1**
- **Original Exam Viewer & PDF Reader:**
  - Người dùng chỉ xem được metadata nguồn gốc (`provenance`) và câu hỏi đã được biên soạn/trích xuất sạch không chứa PII; không tải về file PDF chưa duyệt (`0` request 404 tới PDF IT3100).
  - Custom PDF người dùng tự tải lên chỉ lưu trong **IndexedDB cục bộ trên trình duyệt**, không bao giờ upload lên Cloudflare Worker hay D1.
- **Bảo toàn 3 thư mục nguồn gốc baseline** (`CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`): strictly read-only, không chỉnh sửa, `139` tài liệu `APPROVED_PUBLIC` baseline giữ nguyên vẹn.

---

## 4. Quét Secret, Token & PII (Static Hygiene Scan)

Đã quét tự động **154 file** trong `src/`, `shared/`, `worker/`, `public/packs/it3100/`, và `docs/v1.3/`:

| Hạng mục kiểm tra | Phạm vi | Phát hiện | Đánh giá |
| --- | --- | --- | --- |
| API keys / OAuth secrets / Cloudflare tokens / private keys | `src/`, `shared/`, `worker/`, `public/packs/it3100/`, `dist/`, `docs/v1.3/` | **0** | **PASS** |
| Email cá nhân chưa che (unmasked emails) | `src/`, `shared/`, `worker/`, `public/packs/it3100/`, `dist/` | **0** | **PASS** |
| MSSV 8 chữ số (student IDs) | `public/packs/it3100/`, `dist/` | **0** | **PASS** |
| Chuỗi watermark Studocu (`lOMoARcPSD`) | `src/`, `shared/`, `worker/`, `public/packs/it3100/`, `dist/` | **0** trong code, packs và `dist/` *(chỉ xuất hiện 1 lần dưới dạng tên quy tắc tài liệu trong `docs/v1.3/PUBLICATION-REVIEW.md`)* | **PASS** |
| Thông tin kết nối / biến môi trường production D1 | `wrangler.oop-preview.jsonc`, `worker/`, `docs/v1.3/` | Không gắn D1 binding production vào preview; không in raw token/secret | **PASS** |

---

## 5. An toàn Render Code & Công thức (XSS Surface Audit)

Đã rà soát toàn bộ `dangerouslySetInnerHTML` trên toàn bộ mã nguồn (`rg -n "dangerouslySetInnerHTML" src/ shared/ worker/`):

1. **`src/components/CodeBlockView.tsx` (Hiển thị mã Java / OOP mới ở v1.3):**
   - **0** sử dụng `dangerouslySetInnerHTML`.
   - Toàn bộ mã nguồn Java và highlight token được render qua React JSX text nodes an toàn, chống XSS hoàn toàn ngay cả khi nội dung chứa ký tự `<T>`, `List<String>`, hoặc thẻ HTML giả lập.
2. **`src/components/MathText.tsx` (dòng 615 & 664 — KaTeX hiện có):**
   - Chỉ gọi `katex.renderToString(expr, { trust: false, strict: false, ... })` với **`trust: false`** bắt buộc (chặn `\href`, `\htmlClass`, `\htmlStyle` và mọi lệnh HTML không tin cậy trong biểu thức LaTeX).
   - Không có bất kỳ điểm gọi `dangerouslySetInnerHTML`, `innerHTML`, `eval`, hay `new Function` nào khác trong `src/`, `shared/`, `worker/`.

---

## 6. Cloud Sync Security, Account Isolation & Guest Mode Hygiene

Các cơ chế bảo mật Cloud Sync cho v1.3 (`IT3100` + payload đáp án mới) đã được kiểm chứng tự động bởi `tests/integration/v13-sync-compat.test.ts` (8/8 suites PASS, bao gồm S1–S18) và E2E Playwright:

| Cơ chế | Bằng chứng kiểm thử | Trạng thái |
| --- | --- | --- |
| **Account Isolation (Alice ↔ Bob)** | `tests/integration/v13-sync-compat.test.ts` (S14): Đăng xuất Alice → xóa trạng thái đồng bộ của tài khoản cũ, không rò rỉ dữ liệu `it3100` sang phiên của Bob. | **PASS** |
| **Guest Mode Zero-Sync Guarantee** | E2E Playwright (`E2E-04`): Ở chế độ khách (chưa đăng nhập), ứng dụng thực hiện **0** request tới `/api/sync/*` và chỉ lưu dữ liệu học tập cục bộ trong IndexedDB/Dexie. | **PASS** |
| **Server-side Payload Validation** | `shared/sync-contract.ts` & `worker/` validate chặt `subjectId` (`it3190`, `it3180`, `it3120`, `it3100`), giới hạn kích thước payload và chống ghi đè chéo `accountId`. | **PASS** |
| **Zero Destructive Migration** | Giữ nguyên schema D1/Dexie theo hướng additive (`migrations/0001_init.sql` không phá vỡ dữ liệu v1.2); không can thiệp production D1 trong toàn bộ quá trình phát triển và preview. | **PASS** |
