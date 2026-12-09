# Rollback & Emergency Takedown Runbook — Exam Studio v1.1.0

Tài liệu hướng dẫn khôi phục nhanh mã nguồn Git, hoàn tác bản deploy Cloudflare Workers Static Assets, và gỡ bỏ khẩn cấp từng tài liệu khi phát hiện hồi quy kỹ thuật, khiếu nại bản quyền hoặc rò rỉ PII.

> **Nguyên tắc an toàn:** Không bao giờ dùng `git reset --hard` hay `git push --force` lên nhánh chung khi chưa sao lưu; luôn giữ nguyên 3 thư mục tài liệu gốc (`CNPM IT3180/`, `ML&DM IT3190/`, `PTTKHT IT3120/`) ở trạng thái read-only; và **không** xóa các nhánh/tag preservation checkpoint.

---

## 1. Git Rollback (Local Preservation Checkpoints)

Toàn bộ mốc quan trọng đã được đóng băng bằng nhánh và annotated tag (xác minh sau Wave F0 merge):

| Mốc khôi phục | Branch ref | Annotated Tag | Commit SHA | Nội dung |
| --- | --- | --- | --- | --- |
| **Pre-Publication (v1.1.0)** | `checkpoint/v1.1.0-pre-publication` | `checkpoint-v1.1.0-pre-publication` | `c765a27` | Bản v1.1.0 đầy đủ trước mở khóa public (`0` PDF công khai, release evidence & E2E tests) |
| **Tích hợp v1.1 (sau F0)** | `release/v1.1.0-integration` | *(ancestor merge)* | `05edfb4` | Hợp nhất sạch Swarm A UX + Swarm B content (`0` conflicts) |
| **Swarm A — UX Redesign** | `checkpoint/v1.1-swarm-a-ux` | `checkpoint-v1.1-swarm-a-ux` | `4f47293` | Giao diện v1.1 Learning-first + dữ liệu v1.0.0 (`main` hiện trỏ tại đây) |
| **Swarm B — Content Completion** | `checkpoint/v1.1-swarm-b-content` | `checkpoint-v1.1-swarm-b-content` | `697030d` | Ngân hàng 1,607 câu / 500 hình + giao diện v1.0.0 (`feature/content-completion`) |
| **v1.0.0 Baseline** | `checkpoint/v1.0.0-pre-ux-redesign` | `checkpoint-v1.0.0-pre-ux-redesign` | `498a842` | Bản v1.0.0 gốc trước UX Redesign và Swarm B |

**Worktree B được bảo toàn nguyên vẹn** tại `/Users/huy/.gemini/antigravity/worktrees/Exam Web/content_completion_swarm` (`feature/content-completion` @ `697030d`). Không xóa worktree này (`git worktree remove`) cho tới khi v1.1 ổn định sau phát hành.

### 1.1 Tạo nhánh khôi phục an toàn (không phá lịch sử)

```bash
# Ví dụ quay về mốc pre-publication (c765a27, 0 PDF công khai), Swarm A (4f47293) hoặc v1.0.0 (498a842)
git checkout -b rollback/to-pre-publication checkpoint-v1.1.0-pre-publication
# Hoặc:
git checkout -b rollback/to-swarm-a checkpoint-v1.1-swarm-a-ux
# Hoặc:
git checkout -b rollback/to-v1.0.0 checkpoint-v1.0.0-pre-ux-redesign
```

### 1.2 Hoàn tác có chọn lọc trên `release/v1.1.0-integration`

```bash
# Hoàn tác 1 commit thường (không viết lại lịch sử)
git revert <commit-sha>

# Hoàn tác riêng merge commit F0 (05edfb4) giữ phía Swarm A (parent 1 = 4f47293)
git revert -m 1 05edfb4
```

Sau khi khôi phục Git, chạy lại `npm run typecheck && npm run validate:content && npm test && npm run build && node scripts/check-dist-hygiene.mjs` trước khi redeploy.

---

## 2. Cloudflare Workers Rollback

- **Live Worker:** `exam-studio` (`S***@icloud.com's Account`, ID `...026e`)
- **Production URL:** `https://exam-studio.exam-studio.workers.dev`
- **Live Version ID (initial Option B+ release, `2026-12-09T13:08:41.930Z`):** **`c923e68e-602f-45d4-8341-7c26d7cfd5a5`** (`100%` traffic, `868` served public static assets incl. `139` PDFs; vì đây là version đầu tiên trên account, để hạ về bản `0` PDF công khai hãy deploy lại từ nhánh `checkpoint/v1.1.0-pre-publication` @ `c765a27` bên dưới).

Cloudflare Workers lưu lịch sử deployments/versions, cho phép hoàn tác trong vài giây:

```bash
# 1. Xem danh sách các phiên bản đã deploy gần nhất
npx --no-install wrangler deployments list --name exam-studio
npx --no-install wrangler versions list --name exam-studio

# 2. Rollback tức thì về phiên bản liền trước (sau khi có >= 2 versions)
npx --no-install wrangler rollback --name exam-studio --message "Rollback Exam Studio due to post-deploy issue"

# 3. Hoặc rollback đích danh theo version-id (vd. bản v1.1.0 Option B+ đầu tiên):
npx --no-install wrangler rollback c923e68e-602f-45d4-8341-7c26d7cfd5a5 --name exam-studio --message "Rollback to verified version"
```

### Deploy lại từ nhánh checkpoint `c765a27` (hạ khẩn cấp về bản 0 PDF gốc)

```bash
git checkout -b rollback/to-pre-publication checkpoint-v1.1.0-pre-publication
npm ci
VITE_APP_ENV=production VITE_ENABLE_LOCAL_MATERIALS=false npm run build
node scripts/check-dist-hygiene.mjs
npm run cf:deploy:dry-run
npx --no-install wrangler deploy
```

> **Cảnh báo sau sự cố PII / bản quyền:** Rollback **chỉ** khôi phục Worker + Static Assets về bản cũ. Tuyệt đối **KHÔNG** rollback về phiên bản từng nhúng (Option B+) hoặc trỏ tới (Option A) một tài liệu vừa bị takedown — trong trường hợp đó bắt buộc **sửa forward** và deploy phiên bản mới.

---

## 3. Single-Material Emergency Takedown + Cache Purge

Áp dụng ngay khi cần gỡ `<materialId>` (ví dụ `it3180-mat-072`) do bản quyền hoặc phát hiện PII:

### 3.1 Bước 1 — Xóa bản phân phối công khai

- **Nếu đang dùng Option A (Cloudflare R2):**
  ```bash
  # Kiểm tra kế hoạch takedown & shared duplicate alias (DRY-RUN)
  node scripts/upload-r2-materials.mjs --takedown <materialId> --bucket exam-studio-materials

  # Xóa object khỏi R2
  node scripts/upload-r2-materials.mjs \
    --takedown <materialId> \
    --bucket exam-studio-materials \
    --execute \
    --confirm-takedown
  ```
- **Nếu đang dùng Option B+ (Workers Static Assets):** chuyển sang Bước 2 để hạ trạng thái trong manifest, rồi build & re-stage với `--clean` để loại PDF khỏi `dist/materials/` và `wrangler deploy`.

### 3.2 Bước 2 — Hạ trạng thái manifest & đồng bộ pack (Default-Deny)

1. Cập nhật `<materialId>` **và mọi duplicate alias chia sẻ cùng SHA-256** (ví dụ `it3180-mat-060` ↔ `it3180-mat-069`) trong `docs/content/PUBLICATION-MANIFEST.json` và `public/packs/<subjectId>/materials.json`:
   - Đặt `publicationStatus` thành `HOLD_PRIVACY`, `REDACTION_REQUIRED`, hoặc `LOCAL_ONLY`.
   - Nếu là sự cố PII, đặt `piiStatus` thành `REDACTION_REQUIRED` *(chặn kép bởi `resolveMaterialAccess()`, `stage-static-materials.mjs`, và `upload-r2-materials.mjs`)*.
2. Kiểm tra, build lại và deploy:
   ```bash
   npm run validate:content
   VITE_APP_ENV=production VITE_ENABLE_LOCAL_MATERIALS=false npm run build
   # Chỉ nếu Option B+ vẫn còn PDF hợp lệ khác:
   # node scripts/stage-static-materials.mjs --out-dir dist --clean --execute --confirm-rights
   node scripts/check-dist-hygiene.mjs
   npm run cf:deploy:dry-run
   npx --no-install wrangler deploy
   ```

### 3.3 Bước 3 — Purge Cloudflare Edge Cache ngay lập tức

Vì `/materials/*` dùng header `Cache-Control: public, max-age=31536000, immutable` và `/packs/*` cache `300s`, cần purge cache theo URL (khi gắn custom domain) qua **Cloudflare Dashboard → Caching → Configuration → Custom Purge → Purge by URL** (hoặc API purge dùng scoped token `Cache Purge: Purge`):
1. URL tệp PDF đã gỡ: `https://<app-or-materials-domain>/materials/<subjectId>/<sha256-12>-<slug>.pdf`
2. Manifest pack môn tương ứng: `https://<app-domain>/packs/<subjectId>/materials.json`

### 3.4 Bước 4 — Xác nhận gỡ bỏ hoàn toàn & ghi nhật ký sự cố

```bash
# Kỳ vọng: HTTP/2 404 (text/plain, KHÔNG trả index.html!)
curl -sS -I -H "Sec-Fetch-Mode: navigate" "https://<app-or-materials-domain>/materials/<subjectId>/<sha256-12>-<slug>.pdf"
```

- Nếu sự cố liên quan tới câu hỏi/hình crop phái sinh từ tài liệu đó, tiếp tục kiểm tra và gỡ `public/figures/<subjectId>/<fig>.png` + cập nhật pack (giữ ổn định các ID còn lại).
- Ghi nhận ngắn gọn thời điểm, `<materialId>`, nguyên nhân và thời điểm verify `404` vào nhật ký vận hành (**tuyệt đối không lưu raw PII, email, MSSV hay token**).
