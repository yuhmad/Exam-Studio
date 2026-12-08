import { Link } from 'react-router-dom';
import {
  BookMarked,
  Compass,
  FileCheck2,
  HardDrive,
  Keyboard,
  Scale,
  ShieldCheck,
  Timer,
} from 'lucide-react';
import { SUBJECT_IDS, routes } from '@/app/routes';
import { SourceTypeBadge, VerificationBadge } from '@/components/StatusBadge';
import { SubjectBadge } from '@/components/SubjectBadge';
import { SUBJECT_REGISTRY } from '@/core/types';
import './home-settings.css';

const GUIDE_SECTIONS = [
  { id: 'navigation', label: 'Điều hướng' },
  { id: 'verification', label: '4 mức xác minh' },
  { id: 'sources', label: 'Nhãn nguồn' },
  { id: 'scoring', label: 'Chấm điểm thi thử' },
  { id: 'shortcuts', label: 'Phím tắt' },
  { id: 'storage', label: 'Sao lưu & PDF' },
  { id: 'disclaimer', label: 'Tuyên bố học thuật' },
] as const;

const SHORTCUT_ROWS = [
  { keys: ['1', '2', '3', '4'], alt: 'A – D', action: 'Chọn / bỏ chọn phương án trả lời trong Luyện tập & Thi thử' },
  { keys: ['Enter'], alt: null, action: 'Kiểm tra đáp án hiện tại (hoặc xác nhận trong hộp thoại)' },
  { keys: ['←', '→'], alt: null, action: 'Chuyển sang câu hỏi / thẻ trước hoặc sau' },
  { keys: ['Space'], alt: null, action: 'Lật mặt trước / mặt sau của Flashcard' },
  { keys: ['Esc'], alt: null, action: 'Đóng hộp thoại xác nhận, menu di động hoặc phóng to sơ đồ' },
] as const;

export function GuidePage() {
  return (
    <div className="page-container es-hs-page es-guide-page">
      <header className="es-page-header">
        <span className="es-hs-eyebrow">Tài liệu &amp; Phương pháp luận · v1.0.0</span>
        <h1>Hướng dẫn sử dụng</h1>
        <p className="es-page-header__lead">
          Tổng quan cách tổ chức 3 học phần, quy chuẩn minh bạch 4 mức xác minh đáp án, cách
          tính điểm thi thử mô phỏng và bảo toàn tiến độ cục bộ trên trình duyệt.
        </p>

        <nav className="es-toc" aria-label="Mục lục hướng dẫn">
          {GUIDE_SECTIONS.map((sec) => (
            <a key={sec.id} href={`#${sec.id}`} className="es-toc__pill">
              {sec.label}
            </a>
          ))}
        </nav>
      </header>

      {/* 1. Navigation & Scope */}
      <section id="navigation" className="es-card es-guide-section">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <Compass size={18} strokeWidth={1.9} className="es-card__icon" aria-hidden="true" />
            <div>
              <h2 className="es-card__title">1. Điều hướng &amp; 3 học phần ôn thi</h2>
              <p className="es-card__sub">
                Dữ liệu, bộ lọc, sổ lỗi sai, đánh dấu và tiến độ được tách riêng hoàn toàn
                giữa từng môn.
              </p>
            </div>
          </div>
        </div>

        <div className="es-guide-prose">
          <p>
            <strong>Exam Studio</strong> tập trung chuyên sâu cho ôn thi{' '}
            <strong>cuối kỳ trắc nghiệm</strong> của đúng 3 học phần:
          </p>
          <div className="es-guide-subjects">
            {SUBJECT_IDS.map((id) => (
              <Link
                key={id}
                to={routes.subjectOverview(id)}
                className="es-guide-subject-link"
              >
                <SubjectBadge subjectId={id} variant="code" size="sm" />
                <span>
                  <strong>{SUBJECT_REGISTRY[id].nameVi}</strong>{' '}
                  <span className="es-muted">({SUBJECT_REGISTRY[id].nameEn})</span>
                </span>
              </Link>
            ))}
          </div>
          <p>
            Dùng <strong>bộ chuyển môn (Subject Switcher)</strong> ở đầu thanh bên trái để
            chuyển nhanh giữa trang <Link to={routes.home()}>Hub 3 môn</Link> và từng học
            phần. Mỗi học phần gồm <strong>12 công cụ</strong>: Tổng quan, Lộ trình ôn thi,
            Kiến thức, Luyện trắc nghiệm, Đề thi thật, Thi thử, Sổ tay lỗi sai, Đánh dấu,
            Cheat Sheet, Flashcard, Học liệu gốc và Thống kê.
          </p>
        </div>
      </section>

      {/* 2. 4 Verification Statuses */}
      <section id="verification" className="es-card es-guide-section">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <ShieldCheck
              size={18}
              strokeWidth={1.9}
              className="es-card__icon"
              aria-hidden="true"
            />
            <div>
              <h2 className="es-card__title">2. Bốn mức độ xác minh đáp án</h2>
              <p className="es-card__sub">
                Exam Studio tuyệt đối không bịa đáp án hay gắn nhãn xác minh cho câu thiếu
                căn cứ.
              </p>
            </div>
          </div>
        </div>

        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Nhãn trạng thái</th>
                <th>Ý nghĩa &amp; Căn cứ</th>
                <th>Chấm điểm tự động</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>
                  <VerificationBadge value="VERIFIED" size="md" />
                </td>
                <td>
                  Có đáp án chính thức hoặc chứng minh rõ ràng từ slide, giáo trình, công thức
                  gốc và đã qua rà soát độc lập, không có mâu thuẫn.
                </td>
                <td>
                  <strong>Có</strong> — tính vào điểm xác minh chính thức.
                </td>
              </tr>
              <tr>
                <td>
                  <VerificationBadge value="PROVISIONAL" size="md" />
                </td>
                <td>
                  Lấy từ 1 nguồn cộng đồng/sinh viên hoặc suy luận hợp lý nhưng chưa có đáp án
                  chính thức từ giảng viên.
                </td>
                <td>
                  <strong>Tách riêng</strong> — chỉ hiển thị tham khảo, không trộn vào điểm
                  xác minh.
                </td>
              </tr>
              <tr>
                <td>
                  <VerificationBadge value="CONFLICTING" size="md" />
                </td>
                <td>
                  Nhiều nguồn bất đồng đáp án hoặc đáp án cộng đồng trái với slide/công thức
                  gốc. Hệ thống trình bày đầy đủ các nguồn đối chiếu.
                </td>
                <td>
                  <strong>Không chấm trừ</strong> — chỉ tự đối chiếu.
                </td>
              </tr>
              <tr>
                <td>
                  <VerificationBadge value="UNVERIFIED" size="md" />
                </td>
                <td>
                  Chưa có đáp án đáng tin cậy hoặc trang scan/OCR gốc quá mờ, thiếu hình/dữ
                  kiện để kết luận chắc chắn.
                </td>
                <td>
                  <strong>Không chấm trừ</strong> — chỉ tự đối chiếu.
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div className="es-callout-info">
          <Scale size={16} strokeWidth={2} aria-hidden="true" />
          <p>
            <strong>Vì sao câu Mâu thuẫn &amp; Chưa xác minh không bị trừ điểm?</strong> Để
            tránh tình trạng sinh viên học thuộc nhầm đáp án sai hoặc bị đánh giá lệch năng
            lực thật. Những câu này luôn được tách ra khỏi mẫu số điểm và không bị đẩy nhầm
            vào Sổ tay lỗi sai như câu sai chắc chắn.
          </p>
        </div>
      </section>

      {/* 3. Source Type Badges */}
      <section id="sources" className="es-card es-guide-section">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <FileCheck2
              size={18}
              strokeWidth={1.9}
              className="es-card__icon"
              aria-hidden="true"
            />
            <div>
              <h2 className="es-card__title">3. Nhãn nguồn gốc câu hỏi</h2>
              <p className="es-card__sub">
                Giúp phân biệt rạch ròi câu trích từ tài liệu gốc với câu luyện tập bổ sung.
              </p>
            </div>
          </div>
        </div>

        <ul className="es-badge-guide-list">
          <li>
            <SourceTypeBadge value="ORIGINAL_FINAL_EXAM" size="md" />
            <span>
              Trích từ đề thi cuối kỳ gốc của học phần, gắn mã tài liệu và số trang đối chiếu.
            </span>
          </li>
          <li>
            <SourceTypeBadge value="ORIGINAL_QUIZ" size="md" />
            <span>Trích từ bài kiểm tra nhanh (quiz) hoặc ngân hàng câu hỏi LMS gốc.</span>
          </li>
          <li>
            <SourceTypeBadge value="ORIGINAL_OTHER_SOURCE" size="md" />
            <span>Trích từ slide bài giảng, đề mẫu hoặc tờ bài tập chính thức.</span>
          </li>
          <li>
            <SourceTypeBadge value="ADAPTED_SOURCE" size="md" />
            <span>
              Chuyển thể từ ví dụ/bài tập gốc để phù hợp định dạng trắc nghiệm (có ghi rõ nguồn
              tham chiếu).
            </span>
          </li>
          <li>
            <SourceTypeBadge value="GENERATED_PRACTICE" size="md" />
            <span>
              Câu tự biên soạn bổ sung để luyện tập thêm theo slide;{' '}
              <strong>không bao giờ</strong> bị trộn vào danh sách câu của <em>Đề thi thật</em>.
            </span>
          </li>
        </ul>
      </section>

      {/* 4. Mock Exam Simulated Scoring Notice */}
      <section id="scoring" className="es-card es-guide-section">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <Timer size={18} strokeWidth={1.9} className="es-card__icon" aria-hidden="true" />
            <div>
              <h2 className="es-card__title">4. Quy ước chấm điểm thi thử mô phỏng</h2>
              <p className="es-card__sub">
                Thang điểm quy đổi 10 chỉ nhằm mục đích tự đánh giá quá trình ôn tập.
              </p>
            </div>
          </div>
        </div>

        <div className="es-guide-prose">
          <ul className="es-bullet-list">
            <li>
              <strong>Tách bạch báo cáo điểm:</strong> Mọi bài thi thử tách riêng số câu{' '}
              <code>VERIFIED</code> (đúng / sai / bỏ trống / tỉ lệ %), số câu{' '}
              <code>PROVISIONAL</code> (tham khảo nếu bạn bật tùy chọn), và số câu không chấm
              tự động (<code>CONFLICTING</code> / <code>UNVERIFIED</code>).
            </li>
            <li>
              <strong>Thang điểm 10 mô phỏng:</strong> Không thay thế barem chấm chính thức
              hay trọng số từng câu của giảng viên/bộ môn. Với câu chọn nhiều đáp án (
              <code>multiple_choice</code>), chỉ tính đúng khi khớp chính xác toàn bộ tập đáp
              án (nhưng vẫn hiển thị chi tiết chọn đúng / thiếu / thừa để bạn rút kinh
              nghiệm).
            </li>
            <li>
              <strong>Đếm ngược theo đồng hồ thực:</strong> Thời hạn nộp bài (
              <code>deadlineAt</code>) được lưu trong IndexedDB. Nếu tải lại trang hoặc đóng
              tab giữa chừng, các đáp án đã chọn vẫn được bảo toàn và đồng hồ tự tính đúng
              thời gian còn lại.
            </li>
            <li>
              <strong>Khóa điều hướng khi đang thi:</strong> Chuyển môn hoặc bấm mục khác trên
              thanh bên sẽ hiện hộp thoại xác nhận để tránh rời bài thi ngoài ý muốn.
            </li>
          </ul>
        </div>
      </section>

      {/* 5. Keyboard Shortcuts */}
      <section id="shortcuts" className="es-card es-guide-section">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <Keyboard
              size={18}
              strokeWidth={1.9}
              className="es-card__icon"
              aria-hidden="true"
            />
            <div>
              <h2 className="es-card__title">5. Phím tắt toàn cục</h2>
              <p className="es-card__sub">
                Tự động vô hiệu hóa khi con trỏ đang ở trong ô tìm kiếm, ô ghi chú hoặc thẻ
                nhập liệu.
              </p>
            </div>
          </div>
        </div>

        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Phím tắt</th>
                <th>Tác dụng</th>
              </tr>
            </thead>
            <tbody>
              {SHORTCUT_ROWS.map((row) => (
                <tr key={row.action}>
                  <td className="es-kbd-cell">
                    {row.keys.map((k) => (
                      <kbd key={k} className="es-kbd">
                        {k}
                      </kbd>
                    ))}
                    {row.alt && <span className="es-muted">({row.alt})</span>}
                  </td>
                  <td>{row.action}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* 6. Local Backup & Custom PDF */}
      <section id="storage" className="es-card es-guide-section">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <HardDrive
              size={18}
              strokeWidth={1.9}
              className="es-card__icon"
              aria-hidden="true"
            />
            <div>
              <h2 className="es-card__title">6. Sao lưu JSON &amp; PDF cá nhân</h2>
              <p className="es-card__sub">
                100% riêng tư, chạy tĩnh trên trình duyệt, không yêu cầu tài khoản.
              </p>
            </div>
          </div>
        </div>

        <div className="es-guide-prose">
          <ul className="es-bullet-list">
            <li>
              <strong>Lưu trữ cục bộ (IndexedDB):</strong> Tiến độ học gắn với từng trình
              duyệt và tên miền cụ thể. Nếu bạn dùng chế độ ẩn danh hoặc xóa dữ liệu web, dữ
              liệu có thể bị mất.
            </li>
            <li>
              <strong>Sao lưu &amp; khôi phục JSON:</strong> Vào{' '}
              <Link to={routes.settings()}>Cài đặt &amp; Sao lưu</Link> để xuất tệp{' '}
              <code>exam-studio-backup-YYYY-MM-DD.json</code>. Khi nhập lại (tối đa{' '}
              <strong>10 MiB</strong>), hệ thống kiểm tra cấu trúc Zod, cho xem trước số bản
              ghi và chọn <em>Gộp thêm (merge)</em> hoặc <em>Ghi đè toàn bộ (replace)</em> kèm
              hộp thoại xác nhận.
            </li>
            <li>
              <strong>Nạp PDF cá nhân:</strong> Trong mục <em>Học liệu gốc</em> của từng môn,
              bạn có thể nạp bản PDF bài giảng/đề thi cá nhân để đọc ngay bằng PDF.js (nhảy
              trang, phóng to, tìm chữ). Các tệp PDF này{' '}
              <strong>chỉ lưu trong IndexedDB trình duyệt</strong>, không bao giờ tải lên máy
              chủ và không nằm trong file JSON sao lưu (bạn cần nạp lại nếu đổi thiết bị).
            </li>
          </ul>
        </div>
      </section>

      {/* 7. Academic Disclaimer */}
      <section id="disclaimer" className="es-card es-guide-section">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <BookMarked
              size={18}
              strokeWidth={1.9}
              className="es-card__icon"
              aria-hidden="true"
            />
            <div>
              <h2 className="es-card__title">7. Tuyên bố học thuật &amp; Bản quyền</h2>
              <p className="es-card__sub">
                Lưu ý quan trọng khi sử dụng tài liệu ôn tập.
              </p>
            </div>
          </div>
        </div>

        <div className="es-guide-prose">
          <p>
            Exam Studio là công cụ hỗ trợ tự ôn tập phi thương mại. Dù mọi câu hỏi và lời giải
            đều được rà soát và gắn nhãn nguồn gốc/xác minh cẩn trọng,{' '}
            <strong>
              slide bài giảng, giáo trình và hướng dẫn chính thức của giảng viên phụ trách học
              phần luôn là căn cứ cao nhất
            </strong>
            .
          </p>
          <p>
            Đối với bản triển khai công khai, chỉ các học liệu đã được duyệt quyền công bố mới
            mở liên kết PDF trực tuyến. Các tài liệu đang chờ duyệt quyền công bố hoặc cần che
            thông tin cá nhân sẽ hiển thị trạng thái minh bạch; bạn vẫn có thể tự mở bản PDF
            cá nhân hợp pháp của mình thông qua trình xem cục bộ trong trình duyệt.
          </p>
        </div>
      </section>
    </div>
  );
}
