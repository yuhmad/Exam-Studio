# Owner Action Required — Exam Studio v1.3.0 (IT3100 OOP Expansion)

- **Ngày lập:** `2026-12-10`
- **Nhánh phát triển:** `feature/oop-expansion` (dựa trên v1.2.0 `3dc8143`)
- **Môi trường Preview cô lập (chuẩn bị sẵn):** `exam-studio-oop-preview` (`wrangler.oop-preview.jsonc`)
- **Trạng thái Production:** **KHÔNG BỊ ẢNH HƯỞNG** (`exam-studio` v1.2.0, `exam-studio-sync-db`, nhánh `main`, và v1.2 preview `exam-studio-sync-preview` đều giữ nguyên 100%).
- **Chính sách bảo mật:** Không lưu/in raw token, OAuth secret, email cá nhân hay MSSV trong tài liệu này.

---

## Tổng quan các hạng mục cần Chủ sở hữu (Product Owner) quyết định

| # | Hạng mục | Mức độ | Bắt buộc trước Preview? | Bắt buộc trước Production v1.3.0? |
| :-: | :--- | :---: | :---: | :---: |
| **1** | Duyệt bản quyền & quyền riêng tư **56 tệp tài liệu IT3100** | Quan trọng | Không *(default-deny = 0 PDF công khai)* | **Có quyết định** *(chọn giữ 0 PDF công khai hoặc duyệt danh sách con)* |
| **2** | Xác nhận quy chuẩn học thuật IT3100 (trọng số đề, JDK, điểm thành phần, 9 câu `CONFLICTING`) | Khuyến nghị | Không | Khuyến nghị *(đã gắn nhãn mô phỏng rõ ràng)* |
| **3** | Nạp D1 & Google OAuth cho `exam-studio-oop-preview` *(tùy chọn)* | Tùy chọn | Không *(Guest-mode preview chạy sẵn)* | Chỉ cần nếu muốn test Google Login trên preview |
| **4** | Phê duyệt merge `main`, gắn tag `v1.3.0` và deploy Production `exam-studio` | **Bắt buộc** | Không | **Bắt buộc** |

---

## 1. Duyệt bản quyền & quyền riêng tư 56 tệp nguồn IT3100

Chi tiết từng tệp nằm tại [`docs/v1.3/PUBLICATION-REVIEW.md`](./PUBLICATION-REVIEW.md) và `docs/content/PUBLICATION-MANIFEST.json`. Hiện tại toàn bộ **56 tệp IT3100** đang ở chế độ **default-deny (`0 APPROVED_PUBLIC`)**.

### 1.1. Hai lộ trình công bố cho v1.3.0
- [ ] **Lựa chọn A (Khuyến nghị cho phát hành nhanh v1.3.0):** Giữ nguyên `0` PDF IT3100 công khai ở đợt phát hành đầu (100% an toàn bản quyền & PII; toàn bộ 485 câu hỏi, 18 đề thi, 13 bài học, 126 flashcards, 3 cheat sheets vẫn hoạt động đầy đủ; sinh viên tự mở PDF cục bộ trong IndexedDB khi cần). Duyệt công bố PDF sạch ở bản `v1.3.1` sau khi rà soát xong.
- [ ] **Lựa chọn B (Công bố một tập con PDF HUST sạch ngay trong v1.3.0):** Ký duyệt từng mục trong danh sách sau:
  1. **`27` tệp `PENDING_OWNER_REVIEW` (`CLEAN`):** Xác nhận quyền phân phối công khai.
     - Lưu ý bắt buộc xử lý kỹ thuật trước khi stage: nén **`it3100-mat-002`** (`46.92 MiB`) và **`it3100-mat-011`** (`44.65 MiB`) xuống `<= 20 MiB` (trần Cloudflare Workers Static Assets là `25 MiB`); chuyển đổi `6` ảnh `.jpg` sạch (`m017`, `018`, `020`, `021`, `032`, `047`) sang PDF nếu muốn mở trong trình xem PDF.
  2. **`10` tệp `PENDING_OWNER_REVIEW` (`NEEDS_MANUAL_REVIEW`):**
     - Đề xuất **giữ `LOCAL_ONLY` vĩnh viễn** cho `it3100-mat-025` (trùng 117/117 trang `m024`) và `it3100-mat-044` (đề ngoài PTIT tải từ Scribd).
     - Với `8` tệp HUST còn lại (`m016`, `022`, `023`, `024`, `034`, `036`, `045`, `049`): xóa metadata tác giả / URL MOOC nội bộ / kiểm tra ảnh chụp màn hình trước khi đánh dấu `APPROVED_PUBLIC`.
  3. **`17` tệp `HOLD_PRIVACY` (`REDACTION_REQUIRED`) + `1` `DUPLICATE_ALIAS` (`m028`) + `1` `LOCAL_ONLY` (`m038`):**
     - Đề xuất **giữ `LOCAL_ONLY` vĩnh viễn** cho: `m028` (trùng SHA-256 `m029`), `m038` (`53.69 MiB`, trùng `m024`), `4` bản tải Studocu trùng bản sạch (`m013`, `m039`, `m040`, `m041`), và `7` tệp trường ngoài chứa watermark Studocu/TailieuVNU/UIT (`m050`–`m056`).
     - Quyết định giữ `LOCAL_ONLY` hay cho phép biên tập xóa PII vào `.sanitized-materials/` đối với `6` tệp HUST duy nhất (`m014`, `m015`, `m019`, `m026`, `m027`, `m029`).

---

## 2. Xác nhận quy chuẩn học thuật môn IT3100 (HUST)

- [ ] **Cấu trúc & trọng số đề thi cuối kỳ HUST IT3100:** Xác nhận cấu hình mặc định mô phỏng hiện tại (`45 MCQ + 2 tự luận / 70 phút`, dải tùy chỉnh `40–45` / `1–2` / `60–70`, gắn nhãn `isSimulatedConfig: true`) đã phù hợp cho sinh viên ôn luyện hay cần điều chỉnh biên cấu hình.
- [ ] **Phiên bản JDK chuẩn dùng trong kỳ thi IT3100:** Hiện toàn bộ bài kiểm chứng mã nguồn chạy trên **`javac 25.0.1`**. Vui lòng xác nhận phiên bản JDK chính thức (ví dụ JDK 8 / 11 / 17 / 21) nếu muốn khóa thêm cờ `--release <N>` cho các đợt kiểm chứng sau.
- [ ] **Chính sách chấm câu nhiều đáp án (`multiple_choice`):** Hiện dùng khớp chính xác toàn tập (`EXACT_SET`, không tính điểm thành phần). Xác nhận giữ nguyên hay bổ sung tùy chọn điểm thành phần ở bản sau.
- [ ] **Rà soát `9` câu `CONFLICTING` (tùy chọn):** Xem [`docs/v1.3/ANSWER-CONFLICTS.md`](./ANSWER-CONFLICTS.md) — hiện cả 9 câu đã bị loại an toàn khỏi auto-grade và hiển thị đủ các phương án đối chiếu.

---

## 3. (Tùy chọn) Bật Cloud Sync + Google Login trên Preview `exam-studio-oop-preview`

Preview `exam-studio-oop-preview` mặc định chạy ở **chế độ Khách (Guest-mode Static Preview)** để hoàn toàn không đụng vào production hay v1.2 preview. Bạn **không cần làm bước này** nếu chỉ cần kiểm thử giao diện, học liệu IT3100, đề thi thử và hồi quy 3 môn cũ.

Nếu muốn kiểm thử **Google Login & Cloud Sync thật** trực tiếp trên `exam-studio-oop-preview`:

1. **Tạo D1 preview riêng thứ 3** *(tài khoản Free Tier hiện dùng `2/10` D1; tuyệt đối KHÔNG dùng lại `exam-studio-sync-db` hay `exam-studio-sync-preview-db`)*:
   ```bash
   npx wrangler d1 create exam-studio-oop-preview-db --location apac
   ```
2. **Gắn `database_id` vừa tạo vào khối `d1_databases` (đang comment sẵn)** trong `wrangler.oop-preview.jsonc` rồi chạy migration *(chỉ dùng lại `migrations/0001_init.sql`, không có migration mới)*:
   ```bash
   npx wrangler d1 migrations apply exam-studio-oop-preview-db --remote --config wrangler.oop-preview.jsonc
   ```
3. **Khai báo Authorized Redirect URI** trong Google Cloud Console *(khuyến nghị tách OAuth client cho preview hoặc dùng tài khoản test giới hạn)*:
   ```text
   https://<preview-worker>.workers.dev/api/auth/google/callback
   ```
4. **Nạp secrets riêng cho `exam-studio-oop-preview`** *(không lưu vào git hay file cấu hình)*:
   ```bash
   npx wrangler secret put GOOGLE_CLIENT_ID --config wrangler.oop-preview.jsonc
   npx wrangler secret put GOOGLE_CLIENT_SECRET --config wrangler.oop-preview.jsonc
   npx wrangler secret put PREVIEW_ALLOWED_EMAILS --config wrangler.oop-preview.jsonc
   ```
5. **Deploy lại bản preview** và kiểm tra `GET /api/health` trả `200` (`dbConnected: true`, `authConfigured: true`).

---

## 4. Phê duyệt phát hành Production `v1.3.0` (Chỉ thực hiện sau khi Chủ sở hữu xác nhận)

Trước khi cho phép merge và triển khai lên production `https://<production-worker>.workers.dev`:

- [ ] **Kiểm tra trực tiếp bản preview `exam-studio-oop-preview`:**
  - Trang chủ 4 môn học (desktop & mobile 390px), chọn môn `IT3100` (Warm Terracotta) và kiểm tra chuyển qua lại `IT3190` / `IT3180` / `IT3120` không rò rỉ dữ liệu.
  - Thực hành đủ 5 dạng câu (`single_choice`, `multiple_choice`, `true_false`, `short_answer`, `written_code` `SELF_CHECK`), kiểm tra tô sáng cú pháp Java (generics `<List<String>>`), và kiểm tra đề thi thử mô phỏng `45 + 2 / 70 phút`.
  - Xác nhận Dark Mode, Flashcards, Cheat Sheet, và Original Exam Viewer (`LOCAL_ONLY` không lỗi 404).
- [ ] **Xác nhận không cần D1 migration trên Production:**
  - `migrations/0001_init.sql` đã dùng cột `subject_id TEXT` mở rộng tự nhiên cho `'it3100'`.
  - `worker/sync.ts` và `shared/sync-contract.ts` tương thích ngược 2 chiều giữa client v1.2 (3 môn) và client v1.3 (4 môn) thông qua header `X-Exam-Studio-Sync-Caps`.
- [ ] **Cấp phép thực thi các lệnh phát hành cuối cùng (hiện đang khóa chờ phê duyệt):**
  1. Merge nhánh `feature/oop-expansion` vào `main`.
  2. Tạo annotated tag `v1.3.0`, push lên GitHub và phát hành GitHub Release `v1.3.0 — OOP Expansion Edition`.
  3. Build production kèm `139` PDF nền đã duyệt (hoặc kèm tập con IT3100 nếu Chủ sở hữu chọn Lựa chọn B ở mục 1) và triển khai Worker production `exam-studio` (`wrangler.jsonc`).
  4. Kiểm thử tay sau phát hành trên thiết bị thật (MacBook Chrome + iPhone Safari): đăng nhập Google, xác nhận catch-up đồng bộ v1.2 → v1.3 giữ nguyên 100% tiến độ 3 môn cũ, làm 1 câu `IT3100` và kiểm tra đồng bộ sang thiết bị thứ 2.
