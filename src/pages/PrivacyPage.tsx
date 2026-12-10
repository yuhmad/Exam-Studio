import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { ExternalLink } from 'lucide-react';
import {
  ACCOUNT_DELETE_CONFIRMATION,
  DEFAULT_SESSION_IDLE_DAYS,
  DEFAULT_SESSION_TTL_DAYS,
  TOMBSTONE_RETENTION_DAYS,
} from '@shared/sync-contract';
import { routes } from '@/app/routes';
import './home-settings.css';

const DEFAULT_TITLE = 'Exam Studio — Ôn thi cuối kỳ trắc nghiệm';
const PAGE_TITLE = 'Chính sách quyền riêng tư — Exam Studio';
const EFFECTIVE_DATE = '09/12/2026';
const SUPPORT_ISSUES_URL = 'https://github.com/yuhmad/Exam-Studio/issues';

const DATA_INVENTORY_ROWS = [
  {
    group: 'Hồ sơ tài khoản Google (chỉ khi đăng nhập)',
    location: 'Đám mây (Cloudflare D1)',
    detail:
      'Mã định danh nội bộ sinh từ Google OIDC subject (sub), địa chỉ email đã xác minh, tên hiển thị và đường dẫn ảnh đại diện (nếu có). Không lưu mật khẩu và không lưu Google access/refresh token.',
  },
  {
    group: 'Thông tin thiết bị đồng bộ',
    location: 'Đám mây (Cloudflare D1)',
    detail:
      'Mã thiết bị ngẫu nhiên tạo trên trình duyệt, nhãn thiết bị ngắn gọn và mốc thời gian đồng bộ gần nhất để phân biệt nguồn thay đổi và tránh ghi đè xung đột.',
  },
  {
    group: 'Tiến độ ôn tập 4 học phần (IT3190, IT3180, IT3120, IT3100)',
    location: 'Cục bộ + Đám mây (khi đăng nhập)',
    detail:
      'Tiến độ câu hỏi, lịch sử lượt luyện tập, nháp bài làm đang soạn, phiên luyện tập, lịch sử đề thi thử kèm bản chụp kết quả đã chốt, sổ tay lỗi sai, câu đánh dấu và ghi chú, tiến độ bài học, lịch lặp lại flashcard, lộ trình ôn thi, tiến độ đọc học liệu chuẩn trong ứng dụng và báo lỗi câu hỏi.',
  },
  {
    group: 'Cài đặt học tập dùng chung',
    location: 'Cục bộ + Đám mây (khi đăng nhập)',
    detail: 'Ngày thi dự kiến và mục tiêu số phút ôn tập mỗi ngày cho từng học phần.',
  },
  {
    group: 'Tệp PDF cá nhân & tiến độ đọc PDF cá nhân',
    location: 'Chỉ lưu cục bộ (IndexedDB)',
    detail:
      'Mọi tệp PDF bạn tự tải lên trình duyệt cùng vị trí trang đọc của tệp đó không bao giờ được gửi lên máy chủ hay rời khỏi thiết bị của bạn.',
  },
  {
    group: 'Tùy chọn hiển thị & bản sao lưu cục bộ',
    location: 'Chỉ lưu cục bộ (trình duyệt)',
    detail:
      'Chế độ giao diện Sáng/Tối/Theo hệ thống, cỡ chữ, chế độ gọn, chế độ tập trung, mức thu phóng PDF, độ rộng khung chia, hàng đợi ngoại tuyến và bản sao lưu dự phòng tự động trước khi gộp dữ liệu Khách.',
  },
] as const;

export function PrivacyPage() {
  useEffect(() => {
    document.title = PAGE_TITLE;
    return () => {
      document.title = DEFAULT_TITLE;
    };
  }, []);

  return (
    <article className="es-doc-page" data-testid="privacy-page">
      <header className="es-doc-header">
        <h1>Chính sách quyền riêng tư</h1>
        <p className="es-doc-lead">
          Giải thích minh bạch cách Exam Studio (phiên bản 1.2.0 — Cloud Sync Edition) thu thập,
          lưu trữ, đồng bộ, bảo vệ, xuất và xóa dữ liệu học tập của bạn.
        </p>
        <p className="es-muted-note">
          Hiệu lực từ ngày {EFFECTIVE_DATE} · Áp dụng cho website{' '}
          <span className="es-legal-mono">https://exam-studio.exam-studio.workers.dev</span>
        </p>
      </header>

      <section className="es-doc-section" aria-labelledby="priv-overview">
        <h2 id="priv-overview" className="es-doc-section__title">
          1. Phạm vi &amp; nguyên tắc ưu tiên cục bộ
        </h2>
        <p className="es-guide-text">
          Exam Studio là công cụ ôn thi cuối kỳ độc lập, miễn phí và phi thương mại cho 4 học phần{' '}
          <strong>IT3190</strong>, <strong>IT3180</strong>, <strong>IT3120</strong> và{' '}
          <strong>IT3100</strong>. Bạn có thể
          sử dụng toàn bộ chức năng ôn tập ở <strong>chế độ Khách (không cần đăng nhập)</strong> —
          khi đó toàn bộ tiến độ chỉ lưu trong cơ sở dữ liệu trình duyệt (<code>IndexedDB</code>)
          và không gửi bất kỳ dữ liệu học tập nào lên máy chủ.
        </p>
        <p className="es-guide-text">
          Đăng nhập Google hoàn toàn <strong>tùy chọn</strong> và chỉ được kích hoạt khi bạn chủ
          động chọn đồng bộ tiến độ giữa nhiều thiết bị (máy tính, điện thoại, máy tính bảng).
        </p>
      </section>

      <section className="es-doc-section" aria-labelledby="priv-google">
        <h2 id="priv-google" className="es-doc-section__title">
          2. Quyền đăng nhập Google &amp; phạm vi dữ liệu OAuth
        </h2>
        <p className="es-guide-text">
          Khi bạn đăng nhập bằng Google thông qua chuẩn OpenID Connect (Authorization Code Flow kèm
          PKCE phía máy chủ), Exam Studio chỉ yêu cầu 3 quyền cơ bản tối thiểu:
        </p>
        <ul className="es-legal-list">
          <li>
            <code>openid</code> — xác thực danh tính và liên kết tài khoản bằng mã định danh{' '}
            <code>sub</code> ổn định.
          </li>
          <li>
            <code>email</code> — hiển thị địa chỉ email tài khoản bạn đang đăng nhập trong giao diện
            quản lý tài khoản.
          </li>
          <li>
            <code>profile</code> — hiển thị tên và ảnh đại diện (nếu có) trên nút tài khoản.
          </li>
        </ul>
        <p className="es-guide-text">
          Exam Studio <strong>không</strong> yêu cầu quyền truy cập Gmail, Google Drive, Google
          Calendar hay bất kỳ dịch vụ Google nào khác. Sau khi xác minh ID token ở máy chủ, ứng dụng{' '}
          <strong>không lưu</strong> Google access token hoặc refresh token lâu dài.
        </p>
        <p className="es-guide-text">
          Việc Exam Studio sử dụng và chuyển giao thông tin nhận được từ Google APIs tuân thủ{' '}
          <a
            href="https://developers.google.com/terms/api-services-user-data-policy"
            target="_blank"
            rel="noopener noreferrer"
            className="es-inline-link es-legal-ext"
          >
            <span>Chính sách dữ liệu người dùng của Dịch vụ API Google</span>
            <ExternalLink size={12} strokeWidth={2} aria-hidden="true" />
          </a>
          , bao gồm các yêu cầu về Sử dụng có giới hạn (Limited Use).
        </p>
      </section>

      <section className="es-doc-section" aria-labelledby="priv-inventory">
        <h2 id="priv-inventory" className="es-doc-section__title">
          3. Chi tiết dữ liệu lưu trên đám mây và chỉ lưu cục bộ
        </h2>
        <div className="es-legal-table-wrap">
          <table className="es-legal-table">
            <thead>
              <tr>
                <th scope="col">Nhóm dữ liệu</th>
                <th scope="col">Nơi lưu trữ</th>
                <th scope="col">Nội dung cụ thể</th>
              </tr>
            </thead>
            <tbody>
              {DATA_INVENTORY_ROWS.map((row) => (
                <tr key={row.group}>
                  <th scope="row">{row.group}</th>
                  <td>{row.location}</td>
                  <td>{row.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="es-doc-section" aria-labelledby="priv-purpose">
        <h2 id="priv-purpose" className="es-doc-section__title">
          4. Mục đích xử lý, cookie &amp; không theo dõi
        </h2>
        <ul className="es-legal-list">
          <li>
            Dữ liệu chỉ được xử lý cho hai mục đích duy nhất: xác thực phiên đăng nhập của bạn và
            đồng bộ tiến độ ôn tập giữa chính các thiết bị bạn đăng nhập.
          </li>
          <li>
            Ứng dụng <strong>không</strong> cài công cụ phân tích hành vi (analytics), không pixel
            theo dõi, không hiển thị quảng cáo, không bán, cho thuê hay chia sẻ dữ liệu người dùng
            cho bên thứ ba hoặc dùng để huấn luyện mô hình AI.
          </li>
          <li>
            <strong>Cookie thiết yếu:</strong> khi bạn đăng nhập trên HTTPS, ứng dụng chỉ sử dụng
            cookie phiên bảo mật (<code>HttpOnly</code>, <code>Secure</code>,{' '}
            <code>SameSite=Lax</code>) và cookie trạng thái ngắn hạn trong quá trình chuyển hướng
            OAuth (tự hủy sau tối đa 10 phút) để chống tấn công CSRF. Cookie xác thực không bao giờ
            lưu trong <code>localStorage</code>.
          </li>
        </ul>
      </section>

      <section className="es-doc-section" aria-labelledby="priv-infra">
        <h2 id="priv-infra" className="es-doc-section__title">
          5. Hạ tầng lưu trữ, nhà cung cấp &amp; bảo vệ cách ly
        </h2>
        <ul className="es-legal-list">
          <li>
            <strong>Google LLC:</strong> cung cấp dịch vụ xác thực Google OAuth 2.0 / OpenID
            Connect khi bạn chủ động nhấn đăng nhập.
          </li>
          <li>
            <strong>Cloudflare, Inc.:</strong> vận hành hạ tầng web (Cloudflare Workers Static
            Assets) và cơ sở dữ liệu đám mây (Cloudflare D1, vùng ưu tiên châu Á – Thái Bình Dương{' '}
            <code>APAC</code>). Mọi kết nối đều được mã hóa qua HTTPS/TLS.
          </li>
          <li>
            <strong>Cách ly theo tài khoản:</strong> phía máy chủ, mọi truy vấn đồng bộ đều xác định
            chủ sở hữu hoàn toàn từ phiên đã băm mật mã (SHA-256) trên D1 và không tin mã người dùng
            từ trình duyệt gửi lên. Phía trình duyệt, dữ liệu chế độ Khách và dữ liệu của từng tài
            khoản Google được tách thành các kho <code>IndexedDB</code> độc lập để tránh lẫn dữ liệu
            khi đăng xuất hoặc chuyển tài khoản.
          </li>
          <li>
            <strong>Gộp dữ liệu an toàn:</strong> khi đăng nhập lần đầu từ thiết bị đã có tiến độ ở
            chế độ Khách, ứng dụng hiển thị tóm tắt và chỉ gộp khi bạn xác nhận, đồng thời tạo sẵn
            bản sao lưu dự phòng cục bộ trên trình duyệt.
          </li>
        </ul>
      </section>

      <section className="es-doc-section" aria-labelledby="priv-retention">
        <h2 id="priv-retention" className="es-doc-section__title">
          6. Thời gian lưu giữ &amp; sao lưu dữ liệu
        </h2>
        <ul className="es-legal-list">
          <li>
            Tiến độ học tập đồng bộ được lưu giữ cho đến khi bạn tự xóa từng mục hoặc xóa toàn bộ dữ
            liệu đám mây của tài khoản.
          </li>
          <li>
            Dấu vết bản ghi đã xóa (<em>tombstone</em> — không chứa nội dung bài làm gốc, chỉ dùng
            để đồng bộ thao tác xóa tới thiết bị ngoại tuyến lâu ngày) được tự động dọn dẹp sau{' '}
            <strong>{TOMBSTONE_RETENTION_DAYS} ngày</strong>.
          </li>
          <li>
            Nhật ký chống gửi trùng yêu cầu đồng bộ (<em>idempotency key</em>) được dọn sau{' '}
            <strong>7 ngày</strong>; bộ đếm giới hạn tốc độ tạm thời được dọn sau{' '}
            <strong>24 giờ</strong>; trạng thái xác thực OAuth tạm thời hết hạn sau{' '}
            <strong>10 phút</strong>.
          </li>
          <li>
            Phiên đăng nhập có thời hạn tối đa <strong>{DEFAULT_SESSION_TTL_DAYS} ngày</strong> và
            tự hết hạn sau <strong>{DEFAULT_SESSION_IDLE_DAYS} ngày</strong> không hoạt động, hoặc
            bị thu hồi ngay khi bạn nhấn Đăng xuất.
          </li>
          <li>
            Bản sao lưu dự phòng trước khi gộp dữ liệu Khách chỉ được lưu cục bộ trên trình duyệt
            của bạn, không tải lên máy chủ.
          </li>
        </ul>
      </section>

      <section className="es-doc-section" aria-labelledby="priv-rights">
        <h2 id="priv-rights" className="es-doc-section__title">
          7. Quyền kiểm soát, xuất và xóa dữ liệu
        </h2>
        <ul className="es-legal-list">
          <li>
            <strong>Xuất dữ liệu:</strong> khi đang đăng nhập, mở{' '}
            <Link to="/settings#account-sync" className="es-inline-link">
              Cài đặt → Tài khoản &amp; đồng bộ
            </Link>{' '}
            (hoặc menu tài khoản) và chọn <strong>Xuất dữ liệu đám mây</strong> để tải tệp JSON đầy
            đủ. Ở chế độ Khách, bạn có thể xuất/nhập bản sao lưu cục bộ ngay trong trang{' '}
            <Link to={routes.settings()} className="es-inline-link">
              Cài đặt
            </Link>
            .
          </li>
          <li>
            <strong>Đăng xuất an toàn:</strong> khi đăng xuất, nếu vẫn còn thay đổi chưa kịp gửi lên
            máy chủ, ứng dụng sẽ cảnh báo trước và cho bạn chọn giữ lại kho cục bộ của tài khoản để
            đồng bộ sau hoặc xóa sạch bản sao trên thiết bị dùng chung.
          </li>
          <li>
            <strong>Xóa vĩnh viễn dữ liệu đám mây:</strong> trong mục{' '}
            <Link to="/settings#account-sync" className="es-inline-link">
              Cài đặt → Tài khoản &amp; đồng bộ
            </Link>
            , chọn <strong>Xóa dữ liệu đám mây</strong> và nhập xác nhận{' '}
            <code>{ACCOUNT_DELETE_CONFIRMATION}</code>. Máy chủ sẽ xóa ngay hồ sơ tài khoản, danh
            sách thiết bị, toàn bộ phiên đăng nhập, nhật ký đồng bộ và mọi bản ghi học tập trên D1;
            trình duyệt đồng thời xóa kho cục bộ của tài khoản đó và đưa ứng dụng về chế độ Khách
            (không xóa dữ liệu Khách riêng biệt hay tệp PDF cá nhân của bạn).
          </li>
        </ul>
      </section>

      <section className="es-doc-section" aria-labelledby="priv-contact">
        <h2 id="priv-contact" className="es-doc-section__title">
          8. Cập nhật chính sách &amp; liên hệ hỗ trợ
        </h2>
        <p className="es-guide-text">
          Khi có thay đổi đáng kể về phạm vi dữ liệu hoặc cách vận hành đồng bộ, ngày hiệu lực ở đầu
          trang này sẽ được cập nhật rõ ràng. Nếu bạn có câu hỏi về quyền riêng tư hoặc cần hỗ trợ về
          dữ liệu, vui lòng tạo yêu cầu tại kênh hỗ trợ công khai:{' '}
          <a
            href={SUPPORT_ISSUES_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="es-inline-link es-legal-ext"
          >
            <span>github.com/yuhmad/Exam-Studio/issues</span>
            <ExternalLink size={12} strokeWidth={2} aria-hidden="true" />
          </a>
          .
        </p>
        <p className="es-muted-note">
          Xem thêm:{' '}
          <Link to={routes.terms()} className="es-inline-link">
            Điều khoản sử dụng
          </Link>{' '}
          ·{' '}
          <Link to={routes.guide()} className="es-inline-link">
            Hướng dẫn sử dụng
          </Link>{' '}
          ·{' '}
          <Link to={routes.home()} className="es-inline-link">
            Về trang chủ
          </Link>
        </p>
      </section>
    </article>
  );
}
