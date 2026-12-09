import { Link } from 'react-router-dom';
import { routes } from '@/app/routes';
import './home-settings.css';

export interface NotFoundPageProps {
  /** Optional contextual title (e.g. invalid subject code or missing resource). */
  title?: string;
  description?: string;
}

export function NotFoundPage({
  title = 'Không tìm thấy trang',
  description = 'Đường dẫn này không tồn tại hoặc đã thay đổi. Quay về trang chủ để chọn môn và tiếp tục ôn tập.',
}: NotFoundPageProps = {}) {
  return (
    <section className="es-notfound-page" aria-labelledby="not-found-title">
      <span className="es-notfound__code" aria-hidden="true">
        404
      </span>
      <h1 id="not-found-title">{title}</h1>
      <p className="es-notfound__desc">{description}</p>
      <div className="es-notfound__action">
        <Link to={routes.home()} className="es-hs-btn es-hs-btn--primary">
          Về trang chủ
        </Link>
      </div>
    </section>
  );
}
