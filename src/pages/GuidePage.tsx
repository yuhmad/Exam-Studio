import { Link } from 'react-router-dom';
import { Keyboard } from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { routes } from '@/app/routes';
import { VERIFICATION_LABELS } from '@/core/utils/studentText';
import './home-settings.css';

const TRUST_ROWS = [
  {
    tone: 'verified',
    label: VERIFICATION_LABELS.VERIFIED,
    meaning: 'Có đáp án chính thức hoặc đối chiếu rõ ràng từ slide, giáo trình gốc.',
    scoring: 'Tính vào điểm thi thử.',
  },
  {
    tone: 'provisional',
    label: VERIFICATION_LABELS.PROVISIONAL,
    meaning: 'Tổng hợp từ tài liệu học tập hoặc lời giải độc lập, chưa có đáp án chính thức.',
    scoring: 'Hiển thị tách riêng để tham khảo.',
  },
  {
    tone: 'conflicting',
    label: VERIFICATION_LABELS.CONFLICTING,
    meaning: 'Nhiều nguồn đưa ra đáp án khác nhau; hiển thị các nguồn để bạn tự đối chiếu.',
    scoring: 'Không bao giờ bị trừ điểm.',
  },
  {
    tone: 'unverified',
    label: VERIFICATION_LABELS.UNVERIFIED,
    meaning: 'Chưa có đáp án xác nhận hoặc đề gốc mờ, thiếu hình hay thiếu dữ kiện.',
    scoring: 'Không bao giờ bị trừ điểm.',
  },
] as const;

const SHORTCUT_ITEMS = [
  { keys: ['1–6', 'A–F'], label: 'Chọn hoặc bỏ chọn phương án' },
  { keys: ['Enter'], label: 'Kiểm tra đáp án (luyện tập)' },
  { keys: ['←', '→'], label: 'Câu hỏi, thẻ hoặc trang trước / sau' },
  { keys: ['H'], label: 'Mở gợi ý tiếp theo (luyện tập)' },
  { keys: ['B'], label: 'Đánh dấu câu hỏi (luyện tập)' },
  { keys: ['F'], label: 'Đánh dấu phân vân (thi thử)' },
  { keys: ['Z'], label: 'Bật / tắt chế độ tập trung' },
  { keys: ['Space'], label: 'Lật xem đáp án thẻ ghi nhớ' },
  { keys: ['?'], label: 'Mở bảng phím tắt' },
  { keys: ['Esc'], label: 'Đóng hộp thoại hoặc ảnh phóng to' },
] as const;

export function GuidePage() {
  const { openShortcutsModal } = useApp();

  return (
    <div className="es-doc-page">
      <header className="es-doc-header es-doc-header--row">
        <div className="es-doc-header__copy">
          <h1>Hướng dẫn sử dụng</h1>
          <p className="es-doc-lead">
            Cách ôn tập nhanh, làm đề hiệu quả và giữ an toàn tiến độ cho IT3190, IT3180, IT3120 và
            IT3100.
          </p>
        </div>
        <button
          type="button"
          className="es-hs-btn es-hs-btn--secondary"
          onClick={openShortcutsModal}
        >
          <Keyboard size={16} strokeWidth={1.9} aria-hidden="true" />
          <span>Xem bảng phím tắt</span>
        </button>
      </header>

      <section className="es-doc-section" aria-labelledby="guide-quick">
        <h2 id="guide-quick" className="es-doc-section__title">
          Ôn nhanh trước ngày thi
        </h2>
        <p className="es-guide-text">
          Từ <Link to={routes.home()} className="es-inline-link">trang chủ</Link>, chọn môn học
          rồi nhấn <strong>Luyện tập ngay</strong> để vào câu hỏi lập tức. Nếu muốn học theo
          kế hoạch từng ngày, đặt ngày thi trong{' '}
          <Link to={routes.settings()} className="es-inline-link">Cài đặt</Link> rồi mở mục{' '}
          <strong>Lộ trình</strong> để xem danh sách việc gợi ý cho hôm nay. Tiến độ của ba môn
          luôn được tách riêng hoàn toàn.
        </p>
      </section>

      <section className="es-doc-section" aria-labelledby="guide-theory">
        <h2 id="guide-theory" className="es-doc-section__title">
          Học lý thuyết &amp; in tờ tóm tắt
        </h2>
        <p className="es-guide-text">
          Vào <strong>Học kiến thức</strong> để xem bài học trọng tâm theo từng chương. Khi cần
          ôn lướt hoặc in giấy mang theo, chuyển sang mục <strong>Tóm tắt in</strong>. Để xem
          nguyên văn slide bài giảng hay đề mẫu, mở mục <strong>Học liệu</strong>.
        </p>
      </section>

      <section className="es-doc-section" aria-labelledby="guide-practice">
        <h2 id="guide-practice" className="es-doc-section__title">
          Luyện trắc nghiệm hiệu quả
        </h2>
        <p className="es-guide-text">
          Mở nút <strong>Lọc</strong> để chọn câu theo chương, mức độ hoặc trạng thái đã làm.
          Khi gặp câu khó, bạn có thể mở <strong>gợi ý 3 mức</strong> từng bước thay vì xem đáp
          án ngay. Mở menu <strong>⋯</strong> trên thanh câu hỏi để dùng{' '}
          <strong>nháp tính tay</strong> hoặc bật <strong>chế độ tập trung</strong>. Mọi câu
          làm sai và câu đã đánh dấu được gom gọn trong mục <strong>Ôn lại</strong>.
        </p>
      </section>

      <section className="es-doc-section" aria-labelledby="guide-mock">
        <h2 id="guide-mock" className="es-doc-section__title">
          Thi thử bấm giờ
        </h2>
        <p className="es-guide-text">
          Chọn một <strong>đề gốc</strong> theo học kỳ hoặc tạo <strong>đề tùy chỉnh</strong>{' '}
          theo số câu và thời gian mong muốn. Bài làm và đồng hồ đếm ngược được tự động lưu khi
          tải lại trang, và hệ thống tự nộp bài khi hết giờ. Với câu chọn nhiều đáp án, kết quả
          chỉ tính đúng khi bạn chọn khớp toàn bộ phương án đúng.
        </p>
      </section>

      <section className="es-doc-section" aria-labelledby="guide-trust">
        <div className="es-doc-section__heading">
          <h2 id="guide-trust" className="es-doc-section__title">
            Hiểu nhãn độ tin cậy đáp án
          </h2>
          <p className="es-doc-section__desc">
            Mọi câu hỏi đều ghi rõ nguồn và mức kiểm chứng. Câu thuộc nhóm{' '}
            <strong>{VERIFICATION_LABELS.CONFLICTING}</strong> hoặc{' '}
            <strong>{VERIFICATION_LABELS.UNVERIFIED}</strong> không bao giờ bị chấm trừ điểm.
          </p>
        </div>

        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Nhãn</th>
                <th>Ý nghĩa</th>
                <th>Khi thi thử</th>
              </tr>
            </thead>
            <tbody>
              {TRUST_ROWS.map((row) => (
                <tr key={row.tone}>
                  <td>
                    <span className={`es-trust-tag es-trust-tag--${row.tone}`}>
                      {row.label}
                    </span>
                  </td>
                  <td>{row.meaning}</td>
                  <td>{row.scoring}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <p className="es-muted-note">
          Thang điểm 10 chỉ phục vụ tự đánh giá. Slide bài giảng, giáo trình và hướng dẫn chính
          thức của giảng viên luôn là căn cứ cao nhất.
        </p>
      </section>

      <section className="es-doc-section" aria-labelledby="guide-files">
        <h2 id="guide-files" className="es-doc-section__title">
          Đọc tài liệu gốc &amp; chuyển thiết bị
        </h2>

        <div className="es-guide-subblock">
          <h3 className="es-guide-subtitle">Thêm tệp PDF cá nhân</h3>
          <p className="es-guide-text">
            Trong mục <strong>Học liệu</strong> của từng môn, bạn có thể đọc tài liệu được công
            bố hoặc mở thêm tệp PDF bài giảng, đề ôn cá nhân để tìm chữ và nhớ trang đang đọc.
            Tệp bạn thêm chỉ lưu trên trình duyệt của thiết bị này, không gửi lên mạng.
          </p>
        </div>

        <div className="es-guide-subblock">
          <h3 className="es-guide-subtitle">Chuyển tiến độ sang thiết bị khác</h3>
          <p className="es-guide-text">
            Dữ liệu ôn tập được lưu trực tiếp trên trình duyệt hiện tại và có thể mất nếu bạn
            dùng chế độ ẩn danh hoặc xóa dữ liệu web. Vào{' '}
            <Link to={routes.settings()} className="es-inline-link">Cài đặt</Link> để tải xuống
            tệp sao lưu (tối đa 10 MB), sau đó mở lại ở máy mới với lựa chọn{' '}
            <strong>Gộp với dữ liệu hiện tại</strong> hoặc{' '}
            <strong>Thay thế toàn bộ dữ liệu</strong>. Tệp PDF cá nhân cần thêm lại riêng trên
            thiết bị mới.
          </p>
        </div>
      </section>

      <section className="es-doc-section" aria-labelledby="guide-shortcuts">
        <div className="es-doc-section__heading">
          <h2 id="guide-shortcuts" className="es-doc-section__title">
            Phím tắt nhanh
          </h2>
          <p className="es-doc-section__desc">
            Tự động tạm dừng khi bạn đang gõ trong ô tìm kiếm hoặc ghi chú.
          </p>
        </div>

        <dl className="es-shortcut-grid">
          {SHORTCUT_ITEMS.map((item) => (
            <div key={item.label} className="es-shortcut-row">
              <dt>
                {item.keys.map((key) => (
                  <kbd key={key} className="es-kbd">
                    {key}
                  </kbd>
                ))}
              </dt>
              <dd>{item.label}</dd>
            </div>
          ))}
        </dl>
      </section>
    </div>
  );
}
