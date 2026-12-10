> Production Deployment Actuals (`62c53de7-132a-415e-a41a-9554db6841f0`, `2026-12-10`): `916 / 20,000` static files (`4.58%` of Workers Free cap; `931` read by Wrangler), `469.21 MiB` (`492,001,698 B`), max file `19.17 MiB <= 25.00 MiB` (`76.7%`, `materials/it3100/it3100-mat-005-3e7ebf3e.pdf`), `176 / 176` approved PDFs (`423.72 MiB`), Worker bundle `990.89 KiB / gzip: 169.50 KiB`, D1 `exam-studio-sync-db` unchanged on Free Tier (`37` `sync_records`, `0` new rows from release). Official limits verified from `developers.cloudflare.com`: `20,000` files/version, `25 MiB`/file. Total monthly infrastructure cost: **\$0/month**.

---

# Cloudflare Free Tier Budget & Footprint Report — Exam Studio v1.3.0 RC2

- **Ngày xác minh:** `2026-12-10`
- **Nguồn đối chiếu hạn mức chính thức:** Cloudflare Workers Static Assets & D1 Free Tier (`developers.cloudflare.com`, kiểm chứng `2026-12-10`)
- **Chi phí vận hành mục tiêu:** **`$0 / tháng`** (100% Free Tier)
- **Kết luận:** **PASS** — Bản build `dist/` đầy đủ 4 môn kèm toàn bộ **176/176** PDF `APPROVED_PUBLIC` (`139` nền + `37` IT3100) nằm gọn trong mọi giới hạn cứng của Cloudflare Workers Static Assets Free Tier với biên độ an toàn rất lớn.

---

## 1. Đối Chiếu Bundle RC2 (`dist/`) Với Hạn Mức Cloudflare Workers Static Assets Free

Số liệu đo trực tiếp từ `node scripts/check-dist-hygiene.mjs --dir dist --allow-approved-materials --json` sau lệnh `npm run build:with-materials`:

| Chỉ số Cloudflare Free Tier | Giới hạn cứng chính thức | RC1 Preview (`0` PDFs) | RC2 Full Staged (`176` PDFs) | Tỷ lệ sử dụng | Trạng thái |
| --- | --- | ---: | ---: | ---: | :---: |
| **Static Files / Worker Version** | **`20,000` files** | `740` files | **`916` files** | **4.58%** | **PASS** |
| **Kích thước tối đa / 1 file tĩnh** | **`25 MiB`** (`26,214,400 B`) | `5.73 MiB` | **`19.17 MiB`** (`20,100,736 B`, `it3100-mat-005`) | **76.68%** | **PASS** |
| **Tổng dung lượng static assets (`dist/`)** | Không giới hạn cứng ở mức ~500 MiB Free (tính theo số file `<= 20,000` & per-file `<= 25 MiB`) | `45.48 MiB` | **`469.21 MiB`** (`492,001,634 B`) | — | **PASS** |
| **Băng thông Static Assets** | **Unlimited** (requests tới static assets thuần không tính vào Worker invocation quota) | `0` Worker inv. | `0` Worker inv. cho static/PDF | — | **PASS** |

### Phân bổ dung lượng `dist/` RC2 (`469.21 MiB`, `916` files)
- **App bundle, JS/CSS/Fonts, 36 JSON pack shards, 500 hình vẽ:** `740` files · **`45.48 MiB`**
- **139 PDF nền (`IT3190`, `IT3180`, `IT3120`):** `139` files · **`234.57 MiB`** (max `17.79 MiB`)
- **37 PDF `IT3100` (`APPROVED_PUBLIC`):** `37` files · **`189.15 MiB`** (max `19.17 MiB` — `it3100-mat-005`)
  - Nén tối ưu 2 slide vượt trần `25 MiB`:
    - `it3100-mat-002`: `46.92 MiB` → **`9.06 MiB`** (`-80.7%`, `< 20 MiB`)
    - `it3100-mat-011`: `44.65 MiB` → **`6.82 MiB`** (`-84.7%`, `< 20 MiB`)

---

## 2. Hạn Mức Worker Requests & D1 Database (`$0 / tháng`)

| Tài nguyên | Hạn mức Free Tier | Tác động của RC2 | Đánh giá |
| --- | --- | --- | :---: |
| **Workers Requests** | `100,000` requests/ngày | Static assets (JS/CSS/JSON/500 figures/176 PDFs) do Cloudflare Assets phục vụ trực tiếp, **không tiêu tốn** Worker invocation quota. Guest Mode phát sinh `0` request `/api/sync/*`. | **PASS** |
| **D1 Storage** | `5 GB` / DB · tối đa `10` DB / tài khoản | Hiện dùng `2/10` DB trên tài khoản (Prod + v1.2 preview); preview `exam-studio-oop-preview` chạy Guest-mode dùng **`0` DB mới**. | **PASS** |
| **D1 Rows Read / ngày** | `5,000,000` rows/ngày | Không tăng so với RC1 (query-plan R3 giữ nguyên). | **PASS** |
| **D1 Rows Written / ngày** *(Nút thắt chính)* | `100,000` rows/ngày | Không đổi mô hình tải (~52–63 DAU đăng nhập cường độ cao, ~26–31 DAU cao điểm tuần thi 2×). Bản vá chống double-submit `UX-003` giảm thêm lượt ghi thừa vào outbox. | **PASS** |
