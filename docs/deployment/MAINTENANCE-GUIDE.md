# Hướng dẫn Bảo trì & Vận hành — Exam Studio (Cloudflare Workers Static Assets · Option B+)

Hướng dẫn ngắn gọn giúp **Chủ dự án (Project Owner)** tự cập nhật tài liệu PDF, redact tệp nhạy cảm, gỡ bỏ khẩn cấp (takedown), redeploy và rollback trên **Cloudflare Workers Free Tier** *(không dùng R2, D1, KV hay dịch vụ trả phí)*.

> **3 nguyên tắc bất biến:**
> 1. **Tuyệt đối không sửa/xóa/di chuyển/commit** 3 thư mục tài liệu gốc (`CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`).
> 2. Mọi bản PDF đã làm sạch/redact/chuyển đổi offline lưu trong **`.sanitized-materials/<materialId>.pdf`** *(đã chặn bởi `.gitignore`)*. **Không** copy PDF vào `public/`.
> 3. Không lưu API token hay secret vào Git, `wrangler.jsonc`, chat hay log.

---

## 1. Thông tin triển khai hiện tại *(cập nhật Wave P8 · `2026-12-09T13:08:41.930Z`)*

| Trường | Giá trị |
| --- | --- |
| Worker name (`wrangler.jsonc`) | `exam-studio` |
| Cloudflare account | `S***@icloud.com's Account` (ID kết thúc `...026e`) |
| Hosting strategy | Cloudflare Workers Static Assets — **Option B+** (Free Tier, `$0`, không dùng R2/KV/D1) |
| Live URL (`workers.dev`) | **`https://exam-studio.exam-studio.workers.dev`** *(có thể đổi subdomain tại Cloudflare Dashboard → Workers → Subdomain)* |
| Custom domain *(nếu gắn sau)* | Chưa gắn (`<NONE>`) |
| Current Version / Deployment ID | **`c923e68e-602f-45d4-8341-7c26d7cfd5a5`** (`100%` traffic, created `2026-12-09T13:08:41.930Z`) |
| Previous Git checkpoint (0 PDF) | `checkpoint/v1.1.0-pre-publication` (`c765a27`) |
| Base build branch | `release/v1.1.0-integration` *(commit release được ghi sau khi hoàn tất smoke test Wave P9)* |
| Approved Public PDFs staged | **`139`** unique PDFs (`245,969,066 B` / `234.57 MiB`, max `17.79 MiB`: `it3180-mat-064`; gồm `114` `raw_clean` + `17` `sanitized_derivative` + `7` `redacted_derivative` + `1` `docx_pdf_derivative`; xem `docs/evidence/PUBLIC-ASSET-MANIFEST.json`) |
| Total `dist/` / uploaded assets | `870` files (`277.16 MiB` total; `868` served public assets sau khi tách `_headers` & `.assetsignore`; `850` mới upload + `18` deduplicated) |
| Fallback Worker entrypoint | `worker/index.ts` (`3.10 KiB` / gzip `1.29 KiB`; matched assets = 0 Worker invocations; missing `/materials/*`, `/packs/*`, `/figures/*`, `/local-materials/*` → HTTP `404 text/plain`) |

---

## 2. Xác thực Cloudflare khi phiên hết hạn

```bash
# Kiểm tra phiên hiện tại (không lộ token)
npx --no-install wrangler whoami

# Nếu chưa đăng nhập / hết hạn:
npx --no-install wrangler login
```

*(Hoặc dùng CI/shell secret: export `CLOUDFLARE_ACCOUNT_ID` và scoped `CLOUDFLARE_API_TOKEN` chỉ có quyền `Workers Scripts: Edit` + `Account Settings: Read`.)*

---

## 3. Phê duyệt & bổ sung PDF gốc mới

Áp dụng cho PDF **đã sạch PII (`CLEAN`)**, dung lượng **`<= 25 MiB`**, và chủ dự án có quyền phân phối:

1. Mở `docs/content/PUBLICATION-MANIFEST.json`, đổi `publicationStatus` của `<materialId>` thành `APPROVED_PUBLIC` *(hoặc `APPROVED_OPEN_LICENSE` nếu có giấy phép mở toàn văn)* và bảo đảm `piiStatus` là `CLEAN`.
2. Kiểm tra kế hoạch staging (mặc định **dry-run**, chưa copy tệp):
   ```bash
   node scripts/stage-static-materials.mjs --dry-run
   ```
   Ghi nhận `objectKey` dạng `materials/<subjectId>/<materialId>-<sha8>.pdf`.
3. Đồng bộ bản ghi `<materialId>` trong `public/packs/<subjectId>/materials.json` (`publicationStatus`, `piiStatus`, `r2ObjectKey` = `objectKey`, `sha256`, `sizeBytes`).
4. Validate, build production (**BẮT BUỘC truyền `VITE_MATERIALS_BASE_URL="/"`**), stage vào `dist/materials/`, kiểm tra vệ sinh và deploy:
   ```bash
   npm run validate:content
   VITE_APP_ENV=production VITE_ENABLE_LOCAL_MATERIALS=false VITE_MATERIALS_BASE_URL="/" npm run build
   node scripts/stage-static-materials.mjs \
     --out-dir dist \
     --remediation-index .sanitized-materials/remediation-index.json \
     --clean \
     --execute \
     --confirm-rights
   node scripts/check-dist-hygiene.mjs --allow-approved-materials
   npm run cf:deploy:dry-run
   npx --no-install wrangler deploy
   ```
   *(Bỏ cờ `--remediation-index ...` nếu chưa có tệp phái sinh nào.)*

---

## 4. Redact (che mờ thực sự) & stage riêng 1 PDF nhạy cảm

> **Cảnh báo:** Không chỉ vẽ hình chữ nhật đen che mắt — bắt buộc **xóa glyph text, xóa pixel ảnh, xóa URI link/annotation, xóa metadata/XMP, xóa embedded files** và lưu lại với `garbage=4, deflate=True, clean=True`.

1. Tạo bản redact từ bản gốc read-only lưu ra `.sanitized-materials/<materialId>.pdf` bằng `/opt/anaconda3/bin/python3` (`PyMuPDF` / `fitz`: `page.add_redact_annot(..., fill=(1, 1, 1))` + `page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS)` + `doc.set_metadata({})` + `doc.del_xml_metadata()` + `doc.save(..., garbage=4, deflate=True, clean=True)`).
2. Xác minh tệp đích: trích xuất text = `0` hit PII/URL token; `doc.metadata` rỗng; `doc.embfile_count() == 0`; ảnh render các trang vừa che kiểm tra trực quan + Vision OCR (`vi-VT`, `en-US`) = `0` hit; kích thước `<= 25 MiB`.
3. Tính SHA-256 mới của tệp đã redact:
   ```bash
   shasum -a 256 .sanitized-materials/<materialId>.pdf
   ```
4. Cập nhật `docs/content/PUBLICATION-MANIFEST.json` cho `<materialId>`:
   - `publicationStatus`: `"APPROVED_PUBLIC"` *(chỉ sau khi chủ dự án duyệt)*
   - `piiStatus`: `"REDACTED_VERIFIED"`
   - `sanitizedAssetPath`: `".sanitized-materials/<materialId>.pdf"`
   - `sanitizedSha256`: `"<64-char-lowercase-sha256>"`
   *(Không bao giờ thay đổi `sha256` gốc — `stage-static-materials.mjs` và `check-dist-hygiene.mjs` dùng `sha256` gốc làm danh sách chặn để bảo đảm bản chưa redact không bao giờ lọt vào `dist/`.)*
5. Cập nhật `.sanitized-materials/remediation-index.json` (nếu đang dùng) và đồng bộ `public/packs/<subjectId>/materials.json` (`publicationStatus`, `piiStatus`, `r2ObjectKey` = `materials/<subject>/<materialId>-<sha8-mới>.pdf`, `sha256` = SHA mới, `sizeBytes` = dung lượng mới).
6. Chạy lại bước 4 của mục **§3** (nhớ giữ cờ `--clean` để xóa bản `-<sha8-cũ>.pdf` khỏi `dist/materials/`).

---

## 5. Gỡ bỏ khẩn cấp (Emergency Takedown) 1 PDF + Purge Cache

Khi phát hiện rò rỉ PII hoặc có yêu cầu gỡ bản quyền cho `<materialId>`:

1. **Hạ trạng thái ngay** trong `docs/content/PUBLICATION-MANIFEST.json` và `public/packs/<subjectId>/materials.json` *(áp dụng cho cả duplicate alias nếu có, vd. `it3180-mat-060` ↔ `it3180-mat-069`)*:
   - `publicationStatus`: `"HOLD_PRIVACY"` *(hoặc `"LOCAL_ONLY"`)*
   - Nếu do PII: `piiStatus`: `"REDACTION_REQUIRED"`
   - Đặt `r2ObjectKey`: `null` (hoặc giữ khóa cũ — `resolveMaterialAccess()` đã chặn fail-closed).
2. **Rebuild, loại PDF bằng `--clean`, kiểm tra và deploy:**
   ```bash
   npm run validate:content
   VITE_APP_ENV=production VITE_ENABLE_LOCAL_MATERIALS=false VITE_MATERIALS_BASE_URL="/" npm run build
   node scripts/stage-static-materials.mjs --out-dir dist --clean --execute --confirm-rights
   node scripts/check-dist-hygiene.mjs --allow-approved-materials
   npx --no-install wrangler deploy
   ```
   *(Nếu sau khi gỡ còn `0` PDF công khai, bỏ `VITE_MATERIALS_BASE_URL="/"` và bỏ `--allow-approved-materials`.)*
3. **Purge edge cache** *(nếu đã gắn custom domain trên zone Cloudflare)*: vào **Cloudflare Dashboard → Caching → Configuration → Custom Purge → Purge by URL**, xóa:
   - `https://<domain>/materials/<subjectId>/<materialId>-<sha8>.pdf`
   - `https://<domain>/packs/<subjectId>/materials.json`
4. **Xác nhận `HTTP 404` phi HTML** (không rơi về `index.html`, kể cả truy cập trực tiếp trình duyệt):
   ```bash
   curl -sS -I -H "Sec-Fetch-Mode: navigate" "https://<live-url>/materials/<subjectId>/<materialId>-<sha8>.pdf" \
     | grep -iE "^(http/|content-type:|cache-control:)"
   # Kỳ vọng: HTTP/2 404 · content-type: text/plain; charset=utf-8 · cache-control: no-store
   ```

---

## 6. Rollback nhanh khi deploy lỗi kỹ thuật

```bash
# Xem lịch sử deploy / version
npx --no-install wrangler deployments list

# Hoàn tác về phiên bản liền trước (hoặc chỉ định <version-id>)
npx --no-install wrangler rollback --message "Rollback due to smoke-test regression"
```

> **Tuyệt đối KHÔNG rollback** về phiên bản từng chứa PDF vừa takedown do PII/bản quyền — khi đó luôn **sửa forward** và `wrangler deploy` bản mới. Chi tiết khôi phục Git checkpoint (`05edfb4`, `4f47293`, `697030d`, `498a842`) xem [ROLLBACK-RUNBOOK.md](ROLLBACK-RUNBOOK.md); chi tiết kiến trúc/cài đặt xem [CLOUDFLARE-DEPLOY.md](CLOUDFLARE-DEPLOY.md).

---

## 7. Hạn mức Cloudflare Workers Free Tier cần lưu ý

| Hạng mục | Giới hạn Free Tier | Ghi chú vận hành |
| --- | --- | --- |
| Dung lượng tối đa / tệp | **`25 MiB`** (`26,214,400 B`) | `stage-static-materials.mjs` và `check-dist-hygiene.mjs` tự chặn tệp vượt ngưỡng. |
| Tổng số tệp / Worker version | **`20,000` files** | Toàn bộ app + tối đa 140 PDF vẫn `< 900` files (`< 4.5%`). |
| Request tới static asset khớp sẵn | **Miễn phí, không giới hạn** | `/assets/*`, `/figures/*`, `/packs/*`, `/materials/*` bỏ qua Worker (`0` invocations). |
| Request vào `worker/index.ts` | **`100,000` req/ngày** | Chỉ tính cho SPA deep-link refresh & trang `404`. |
| HTTP Range (`206`) trên Static Assets | **Không hỗ trợ native** | PDF trả **`200 OK`** toàn file (PDF.js vẫn đọc tốt; hai tệp quiz `~18 MiB` sẽ tải trọn gói lần đầu). |

---

## 8. Xử lý sự cố nhanh

- **`stage-static-materials.mjs` báo `REDACTED_VERIFIED record lacks sanitizedAssetPath` hoặc `matches raw unredacted sha256`:** Script chặn cố ý để chống rò rỉ bản gốc. Kiểm tra lại đường dẫn `.sanitized-materials/<id>.pdf` và `sanitizedSha256` trong `PUBLICATION-MANIFEST.json`.
- **`check-dist-hygiene.mjs` báo `CRITICAL: PDF in dist matches RAW unredacted/restricted source SHA-256`:** Xóa ngay tệp trong `dist/materials/` (chạy lại `--clean`) và kiểm tra nguồn copy — không deploy khi script exit `1`.
- **Tệp `.docx` (vd. `it3120-mat-013`):** Chuyển offline 100% (`textutil -convert html` → `Google Chrome --headless --print-to-pdf`, xóa metadata PDF), lưu ra `.sanitized-materials/<id>.pdf`, rồi xử lý như mục **§4**.
- **`wrangler deploy` báo lỗi xác thực (`10000` / not authenticated):** Chạy `npx --no-install wrangler login` và thử lại.
- **Thử mô phỏng production ngay trên máy cục bộ:** Chạy `VITE_ENABLE_LOCAL_MATERIALS=false npx vite preview` hoặc `npx --no-install wrangler dev --assets dist` — không lộ `/local-materials/*`.
