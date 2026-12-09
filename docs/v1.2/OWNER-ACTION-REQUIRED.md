# Hướng dẫn Thao tác của Chủ dự án (Owner Action Required) — Exam Studio v1.2.0

Tài liệu này liệt kê **đúng 5 bước** cần chính Product Owner thực hiện trực tiếp để kích hoạt đăng nhập Google thật trên môi trường **Preview** (`https://exam-studio-sync-preview.exam-studio.workers.dev`), kiểm thử đồng bộ đa thiết bị, và phê duyệt trước khi phát hành lên **Production**.

> **Nguyên tắc bảo mật bắt buộc:**
> - **TUYỆT ĐỐI KHÔNG** chia sẻ mật khẩu Google, mã 2FA/OTP, backup code, hay session cookie với bất kỳ agent hoặc người thứ ba nào.
> - **TUYỆT ĐỐI KHÔNG** dán `GOOGLE_CLIENT_ID` secret, `GOOGLE_CLIENT_SECRET`, API token, hay danh sách email thật vào khung chat, file Git hoặc log.
> - Tài khoản Cloudflare sử dụng: **`S***@icloud.com's Account (...026e)`** (100% Free Tier, không cần bật thanh toán).

---

## Bước 1 — Cấu hình OAuth Consent Screen trên Google Cloud Console

1. Truy cập **Google Cloud Console** (`https://console.cloud.google.com/`), chọn (hoặc tạo mới) một project, ví dụ `Exam Studio Auth`.
2. Vào **Google Auth Platform → Branding / Audience** *(hoặc giao diện cũ: **APIs & Services → OAuth consent screen**)*.
3. Chọn loại người dùng (**User Type**): **`External`**.
4. Điền thông tin ứng dụng tối giản:
   - **App name:** `Exam Studio`
   - **User support email:** email quản trị của bạn.
   - **Application home page:** `https://exam-studio.exam-studio.workers.dev`
   - **Privacy policy / Terms / Support link:** `https://github.com/yuhmad/Exam-Studio/issues`
   - **Developer contact information:** email quản trị của bạn.
5. Cấu hình **Scopes (Data Access)** — **CHỈ** chọn đúng **3 non-sensitive scopes** tối thiểu:
   - `openid`
   - `.../auth/userinfo.email` (`email`)
   - `.../auth/userinfo.profile` (`profile`)
   - **KHÔNG** thêm bất kỳ scope nào của Gmail, Google Drive, Google Calendar, Contacts hay Docs!
6. Chế độ phát hành (**Publishing status**):
   - **Khuyến nghị ngay lúc này (cho Preview & tự ôn thi):** giữ chế độ **`Testing`**, vào mục **Test users → Add users**, thêm rõ các tài khoản Google bạn dùng để kiểm thử (tối đa 100 test users, **không** cần chờ Google duyệt verification, chạy được ngay lập tức).
   - **Lưu ý khi muốn mở rộng Production công khai:** nếu muốn mọi sinh viên có tài khoản Google bất kỳ tự đăng nhập (không cần thêm sẵn vào `Test users`), bạn cần bấm **`Publish app`** sang `In production`. Vì ứng dụng chỉ xin 3 non-sensitive scopes (`openid`, `email`, `profile`), Google thường **không** yêu cầu audit bảo mật phức tạp (tuy nhiên vẫn nên duy trì link hỗ trợ/chính sách hợp lệ; lưu ý giới hạn Cloudflare D1 Free Tier `100,000 rows written/ngày` phù hợp ~150–200 sinh viên hoạt động hàng ngày — xem `docs/v1.2/FREE-TIER-COST-ANALYSIS.md`).

---

## Bước 2 — Tạo OAuth 2.0 Client ID (Web application)

1. Vào **Google Auth Platform → Clients → Create client** *(hoặc **APIs & Services → Credentials → Create Credentials → OAuth client ID**)*.
2. **Application type:** chọn **`Web application`**.
3. **Name:** `Exam Studio Cloud Sync` *(hoặc tách riêng 2 client cho Preview và Production nếu muốn cô lập quota/secret tuyệt đối)*.
4. **Authorized JavaScript origins** — nhập chính xác từng dòng (không có dấu `/` ở cuối):
   - `https://exam-studio-sync-preview.exam-studio.workers.dev` *(Preview — bắt buộc)*
   - `https://exam-studio.exam-studio.workers.dev` *(Production tương lai)*
   - `http://127.0.0.1:8787` *(Tùy chọn, chỉ khi chạy `wrangler dev` cục bộ)*
5. **Authorized redirect URIs** — nhập chính xác từng dòng (khớp từng ký tự, không có dấu `/` thừa):
   - `https://exam-studio-sync-preview.exam-studio.workers.dev/api/auth/google/callback` *(Preview — bắt buộc)*
   - `https://exam-studio.exam-studio.workers.dev/api/auth/google/callback` *(Production tương lai)*
   - `http://127.0.0.1:8787/api/auth/google/callback` *(Tùy chọn, chỉ khi chạy `wrangler dev` cục bộ)*
6. Nhấn **Create**. Giữ mở cửa sổ hiển thị **Client ID** và **Client secret** để nạp trực tiếp ở Bước 3 (không chụp màn hình/dán vào chat).

---

## Bước 3 — Nạp Secrets trực tiếp vào Preview Worker bằng Terminal

Mở Terminal tại thư mục worktree **`<worktree>`** (`exam-studio-cloud-sync`, nhánh `feature/cloud-sync`) và chạy từng lệnh dưới đây. Khi `wrangler` nhắc `Enter a secret value:`, dán trực tiếp từ Google Cloud Console rồi nhấn `Enter`:

```bash
# 1. Nạp Google OAuth Client ID (bắt buộc)
npx wrangler secret put GOOGLE_CLIENT_ID --config wrangler.preview.jsonc

# 2. Nạp Google OAuth Client Secret (bắt buộc)
npx wrangler secret put GOOGLE_CLIENT_SECRET --config wrangler.preview.jsonc

# 3. (Tùy chọn, KHUYẾN NGHỊ cho Preview) Giới hạn danh sách email được phép đăng nhập preview
#    Định dạng: chữ thường, cách nhau bởi dấu phẩy, không khoảng trắng thừa (vd: <owner-email>,<tester-email>)
npx wrangler secret put PREVIEW_ALLOWED_EMAILS --config wrangler.preview.jsonc

# 4. (Tùy chọn) Ghim cứng Redirect URI cho Preview
#    Giá trị: https://exam-studio-sync-preview.exam-studio.workers.dev/api/auth/google/callback
npx wrangler secret put GOOGLE_REDIRECT_URI --config wrangler.preview.jsonc
```

### Kiểm tra nhanh secrets đã nhận (chỉ in trạng thái, KHÔNG in giá trị)

```bash
npx wrangler secret list --config wrangler.preview.jsonc
curl -sS "https://exam-studio-sync-preview.exam-studio.workers.dev/api/health"
```

Kết quả mong đợi từ `/api/health`: `"status":"ok"`, `"appEnv":"preview"`, `"dbConnected":true`, **`"authConfigured":true`**.

*(Lưu ý: sau khi bạn tạo OAuth Client trên Google Cloud Console, đôi khi Google mất **2–5 phút** để đồng bộ cấu hình redirect URI trước khi lần đăng nhập đầu tiên thành công.)*

---

## Bước 4 — Checklist kiểm thử thủ công đa thiết bị (7 bước bắt buộc)

Thực hiện giữa **MacBook (Chrome hoặc Safari)** và **iPhone (Safari) hoặc Android (Chrome)** trên URL preview:
**`https://exam-studio-sync-preview.exam-studio.workers.dev`**

> *Nhắc lại:* Bạn tự đăng nhập trực tiếp trên trình duyệt của mình — **không** gửi mật khẩu Google hay mã 2FA cho agent.

- [ ] **1. Mở preview:** Mở `https://exam-studio-sync-preview.exam-studio.workers.dev` trên cả MacBook và iPhone/Android; xác nhận trang tải bình thường ở chế độ Khách và hiện nút **Đăng nhập với Google**.
- [ ] **2. Đăng nhập cùng tài khoản Google:** Đăng nhập cùng một tài khoản Google (đã thêm vào `Test users` / `PREVIEW_ALLOWED_EMAILS`) trên cả MacBook và iPhone/Android; xác nhận chuyển hướng quay lại đúng trang, không lỗi `invalid_state` hay `403`, và nếu có dữ liệu Khách thì hộp thoại chuyển/hợp nhất dữ liệu hiển thị rõ ràng.
- [ ] **3. Xác nhận tiến độ từ MacBook:** Trên MacBook, trả lời/kiểm tra một câu hỏi, đánh dấu bookmark, hoàn thành 1 bài học hoặc ôn 1 flashcard; đợi ~5 giây (hoặc bấm **Đồng bộ ngay**). Mở iPhone/Android (bấm **Đồng bộ ngay** hoặc tải lại trang) và xác nhận toàn bộ tiến độ vừa làm từ MacBook xuất hiện chính xác.
- [ ] **4. Trả lời một câu hỏi trên iPhone/Android:** Chọn một câu hỏi khác trên điện thoại, chọn đáp án và bấm **Kiểm tra**; xác nhận chỉ báo đồng bộ chuyển sang trạng thái đã lưu đám mây (không báo lỗi đỏ).
- [ ] **5. Xác nhận MacBook nhận được tiến độ:** Quay lại tab MacBook (chờ tự pull khi focus/online hoặc bấm **Đồng bộ ngay**); xác nhận câu hỏi vừa làm trên điện thoại cùng thống kê/lỗi sai tương ứng cập nhật đầy đủ trên MacBook.
- [ ] **6. Đăng xuất và đăng nhập lại:** Thực hiện **Đăng xuất** trên một thiết bị (thử kiểm tra hộp thoại chọn giữ hay xóa bản sao cục bộ), xác nhận quay về chế độ Khách sạch tách biệt; sau đó **Đăng nhập lại** bằng cùng tài khoản Google và xác nhận dữ liệu đám mây khôi phục đầy đủ, không trùng lặp bộ đếm.
- [ ] **7. Kiểm tra Original Exam PDF Viewer & bố cục mobile:** Mở mục **Đề gốc / Học liệu** kiểm tra trình xem PDF (PDF cá nhân nạp cục bộ trên preview vẫn ghi nhãn lưu tại máy và **không** đồng bộ sang thiết bị kia; nếu preview đã stage PDF thì kiểm tra tải trang PDF bình thường) và xác nhận bố cục mobile (không tràn ngang, công thức KaTeX cuộn ngang mượt, modal/drawer đóng mở bình thường, không khóa cuộn trang).

### Phản hồi lại sau Bước 4
Chỉ cần báo ngắn gọn trong chat:
- Đạt `7/7` bước hay gặp lỗi ở bước nào (mô tả màn hình + tên thiết bị/trình duyệt + `requestId` nếu có trên thông báo lỗi — **không** dán cookie/email thật).

---

## Bước 5 — Phê duyệt Release Gate `G-S8` (trước khi lên Production)

Môi trường Production `https://exam-studio.exam-studio.workers.dev` (v1.1.0, version `c923e68e-602f-45d4-8341-7c26d7cfd5a5`, kèm `139` PDF) **vẫn được giữ nguyên hoàn toàn** cho đến khi bạn xác nhận rõ **từng mục** dưới đây:

- [ ] Đồng ý **merge** nhánh `feature/cloud-sync` → `main` (từ baseline `d162be605ee2da094d39ca589c7f7278fdc03287`).
- [ ] Đồng ý tạo annotated tag **`v1.2.0`**.
- [ ] Đồng ý **push** nhánh `main` và tag `v1.2.0` lên remote public GitHub.
- [ ] Đồng ý tạo Cloudflare D1 production độc lập (**`exam-studio-prod-db`**, region `APAC`, tách biệt khỏi `exam-studio-sync-preview-db`) và áp dụng `migrations/0001_init.sql --remote`.
- [ ] Đã sẵn sàng nạp `GOOGLE_CLIENT_ID` và `GOOGLE_CLIENT_SECRET` (và tùy chọn `GOOGLE_REDIRECT_URI`) cho `wrangler.jsonc` bằng `npx wrangler secret put` và chạy **production deploy** thay thế version v1.1.0 `c923e68e-602f-45d4-8341-7c26d7cfd5a5` (build từ `<main-repo>/` kèm **đủ 139 PDF** + `26` bản `.sanitized-materials/` theo `docs/v1.2/PRODUCTION-RELEASE-PLAN.md`).
