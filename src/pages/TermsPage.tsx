import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { ExternalLink } from 'lucide-react';
import { routes } from '@/app/routes';
import './home-settings.css';

const DEFAULT_TITLE = 'Exam Studio — Ôn thi cuối kỳ trắc nghiệm';
const PAGE_TITLE = 'Điều khoản sử dụng — Exam Studio';
const EFFECTIVE_DATE = '09/12/2026';
const SUPPORT_ISSUES_URL = 'https://github.com/yuhmad/Exam-Studio/issues';

export function TermsPage() {
  useEffect(() => {
    document.title = PAGE_TITLE;
    return () => {
      document.title = DEFAULT_TITLE;
    };
  }, []);

  return (
    <article className="es-doc-page" data-testid="terms-page">
      <header className="es-doc-header">
        <h1>Điều khoản sử dụng</h1>
        <p className="es-doc-lead">
          Các điều khoản cơ bản khi truy cập và sử dụng ứng dụng ôn thi Exam Studio cùng tính năng
          đồng bộ tiến độ tùy chọn qua tài khoản Google.
        </p>
        <p className="es-muted-note">
          Hiệu lực từ ngày {EFFECTIVE_DATE} · Áp dụng cho website{' '}
          <span className="es-legal-mono">https://exam-studio.exam-studio.workers.dev</span>
        </p>
      </header>

      <section className="es-doc-section" aria-labelledby="terms-scope">
        <h2 id="terms-scope" className="es-doc-section__title">
          1. Giới thiệu &amp; phạm vi dịch vụ
        </h2>
        <p className="es-guide-text">
          Exam Studio là nền tảng web ôn thi cuối kỳ độc lập, miễn phí và phi thương mại, hỗ trợ 4
          học phần: <strong>IT3190</strong> (Nhập môn Học máy &amp; Khai phá dữ liệu),{' '}
          <strong>IT3180</strong> (Nhập môn Công nghệ phần mềm), <strong>IT3120</strong> (Phân tích
          &amp; Thiết kế hệ thống) và <strong>IT3100</strong> (Lập trình hướng đối tượng). Đây{' '}
          <strong>không</strong> phải cổng đào tạo hay hệ thống
          khảo thí chính thức của bất kỳ trường đại học nào.
        </p>
      </section>

      <section className="es-doc-section" aria-labelledby="terms-account">
        <h2 id="terms-account" className="es-doc-section__title">
          2. Chế độ Khách &amp; tài khoản Google tùy chọn
        </h2>
        <ul className="es-legal-list">
          <li>
            Bạn có thể sử dụng toàn bộ chức năng học tập mà không cần đăng nhập. Khi ở chế độ Khách,
            dữ liệu phụ thuộc vào bộ nhớ trình duyệt trên thiết bị hiện tại; bạn nên định kỳ xuất
            bản sao lưu JSON trong trang{' '}
            <Link to={routes.settings()} className="es-inline-link">
              Cài đặt
            </Link>
            .
          </li>
          <li>
            Nếu chọn đăng nhập Google để bật đồng bộ đám mây, bạn chịu trách nhiệm bảo vệ tài khoản
            Google của mình và nên đăng xuất (kèm tùy chọn xóa bản sao cục bộ) khi sử dụng máy tính
            hoặc trình duyệt dùng chung.
          </li>
          <li>
            Bạn không được phép sử dụng tài khoản của người khác hoặc tìm cách truy cập trái phép dữ
            liệu đồng bộ của người dùng khác.
          </li>
        </ul>
      </section>

      <section className="es-doc-section" aria-labelledby="terms-content">
        <h2 id="terms-content" className="es-doc-section__title">
          3. Nội dung học tập &amp; mức độ xác minh đáp án
        </h2>
        <p className="es-guide-text">
          Mỗi câu hỏi trong Exam Studio đều được gắn nhãn minh bạch theo 4 trạng thái xác minh:{' '}
          <strong>Đã xác minh</strong>, <strong>Tạm tính</strong>, <strong>Còn tranh luận</strong>{' '}
          và <strong>Chưa xác minh</strong>. Trong chế độ thi thử, điểm chấm tự động chính thức chỉ
          tính trên các câu đã xác minh; các bài thi thử đã nộp được lưu nguyên bản kết quả tại thời
          điểm làm bài.
        </p>
        <p className="es-guide-text">
          Nội dung được biên soạn và tổng hợp cho mục đích tự ôn tập, không thay thế giáo trình,
          slide bài giảng hoặc thông báo chính thức của giảng viên. Dù đã rà soát kỹ, ứng dụng không
          cam kết tuyệt đối không có sai sót đánh máy hay thay đổi chương trình đào tạo theo học kỳ.
          Nếu phát hiện lỗi nội dung hoặc yêu cầu gỡ bỏ tài liệu liên quan đến bản quyền, vui lòng
          báo tại kênh hỗ trợ bên dưới.
        </p>
      </section>

      <section className="es-doc-section" aria-labelledby="terms-pdfs">
        <h2 id="terms-pdfs" className="es-doc-section__title">
          4. Tệp PDF cá nhân người dùng tự thêm
        </h2>
        <p className="es-guide-text">
          Tính năng mở PDF cá nhân chỉ lưu tệp trực tiếp trong <code>IndexedDB</code> trên trình
          duyệt của bạn và không tải lên máy chủ Exam Studio. Bạn tự chịu trách nhiệm về quyền sử
          dụng hợp pháp đối với các tệp bạn lưu vào trình duyệt cá nhân.
        </p>
      </section>

      <section className="es-doc-section" aria-labelledby="terms-aup">
        <h2 id="terms-aup" className="es-doc-section__title">
          5. Quy tắc sử dụng hợp lệ
        </h2>
        <p className="es-guide-text">Khi sử dụng Exam Studio, bạn đồng ý không thực hiện:</p>
        <ul className="es-legal-list">
          <li>
            Gửi yêu cầu tự động hóa tần suất cao, spam API đồng bộ hoặc cố ý làm cạn kiệt hạn mức
            tài nguyên miễn phí gây gián đoạn cho sinh viên khác.
          </li>
          <li>
            Can thiệp, dò quét trái phép, vượt qua cơ chế giới hạn tốc độ, CSRF hay ranh giới phiên
            đăng nhập của máy chủ.
          </li>
          <li>
            Sử dụng ứng dụng cho mục đích thương mại trái phép hoặc phân phối lại dữ liệu kèm thông
            tin sai lệch.
          </li>
        </ul>
      </section>

      <section className="es-doc-section" aria-labelledby="terms-availability">
        <h2 id="terms-availability" className="es-doc-section__title">
          6. Tính sẵn sàng &amp; giới hạn trách nhiệm
        </h2>
        <p className="es-guide-text">
          Exam Studio được cung cấp miễn phí theo hiện trạng (<em>&ldquo;as is&rdquo;</em>) trên hạn
          mức miễn phí của hạ tầng Cloudflare Workers &amp; D1, không đi kèm cam kết thời gian hoạt
          động tuyệt đối (SLA). Trong trường hợp hệ thống bảo trì, mất kết nối hoặc tạm chạm hạn mức
          đồng bộ trong ngày, các thay đổi của bạn vẫn tiếp tục được lưu cục bộ trên trình duyệt để
          đồng bộ lại khi dịch vụ sẵn sàng.
        </p>
        <p className="es-guide-text">
          Chúng tôi không chịu trách nhiệm đối với kết quả thi thực tế, thiệt hại gián tiếp hoặc mất
          dữ liệu cục bộ phát sinh do bạn tự xóa bộ nhớ trình duyệt khi chưa đồng bộ hoặc chưa xuất
          bản sao lưu.
        </p>
      </section>

      <section className="es-doc-section" aria-labelledby="terms-termination">
        <h2 id="terms-termination" className="es-doc-section__title">
          7. Ngừng sử dụng, quyền riêng tư &amp; thay đổi điều khoản
        </h2>
        <p className="es-guide-text">
          Bạn có thể ngừng sử dụng dịch vụ, xuất toàn bộ dữ liệu hoặc xóa vĩnh viễn dữ liệu đám mây
          của tài khoản bất cứ lúc nào trong trang{' '}
          <Link to="/settings#account-sync" className="es-inline-link">
            Cài đặt
          </Link>
          . Chi tiết về cách xử lý dữ liệu được quy định tại{' '}
          <Link to={routes.privacy()} className="es-inline-link">
            Chính sách quyền riêng tư
          </Link>
          .
        </p>
        <p className="es-guide-text">
          Chúng tôi có thể tạm khóa hoặc hạn chế truy cập nếu phát hiện hành vi lạm dụng kỹ thuật
          nhằm bảo vệ hệ thống chung, và có thể cập nhật điều khoản này khi nâng cấp tính năng kèm
          ngày hiệu lực mới ở đầu trang. Việc tiếp tục sử dụng sau khi điều khoản được cập nhật đồng
          nghĩa bạn chấp nhận phiên bản mới.
        </p>
      </section>

      <section className="es-doc-section" aria-labelledby="terms-contact">
        <h2 id="terms-contact" className="es-doc-section__title">
          8. Liên hệ &amp; phản hồi
        </h2>
        <p className="es-guide-text">
          Mọi góp ý, báo lỗi kỹ thuật, phản hồi nội dung hoặc yêu cầu liên quan đến bản quyền xin
          gửi về:{' '}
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
          <Link to={routes.privacy()} className="es-inline-link">
            Chính sách quyền riêng tư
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
