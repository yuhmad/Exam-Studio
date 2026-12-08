import { Link, useLocation } from 'react-router-dom';
import { ArrowLeft, Compass, Home } from 'lucide-react';
import { SUBJECT_IDS, routes } from '@/app/routes';
import { SubjectBadge } from '@/components/SubjectBadge';
import { SUBJECT_REGISTRY } from '@/core/types';
import './home-settings.css';

export interface NotFoundPageProps {
  /** Optional contextual title (e.g. invalid subject code or missing resource). */
  title?: string;
  description?: string;
}

export function NotFoundPage({
  title = 'Không tìm thấy trang yêu cầu',
  description = 'Đường dẫn này không tồn tại hoặc thuộc học phần ngoài phạm vi của Exam Studio (IT3190, IT3180, IT3120).',
}: NotFoundPageProps = {}) {
  const location = useLocation();

  return (
    <div className="page-container es-hs-page es-guide-page">
      <section className="es-card" aria-labelledby="not-found-title">
        <div className="es-card__head">
          <div className="es-card__title-wrap">
            <Compass
              size={22}
              strokeWidth={1.85}
              className="es-card__icon"
              aria-hidden="true"
            />
            <div>
              <span className="es-hs-eyebrow">404 · Không tìm thấy đường dẫn</span>
              <h1 id="not-found-title">{title}</h1>
            </div>
          </div>
        </div>

        <p className="es-page-header__lead">{description}</p>

        <p className="es-muted-note">
          Đường dẫn hiện tại:{' '}
          <code className="inline-code">{location.pathname || '/'}</code>
        </p>

        <div className="es-import-preview__actions">
          <Link to={routes.home()} className="es-hs-btn es-hs-btn--primary">
            <Home size={16} strokeWidth={2} aria-hidden="true" />
            <span>Về trang chủ Hub 3 môn</span>
          </Link>
          <button
            type="button"
            className="es-hs-btn es-hs-btn--secondary"
            onClick={() => {
              if (typeof window !== 'undefined' && window.history.length > 1) {
                window.history.back();
              }
            }}
          >
            <ArrowLeft size={16} strokeWidth={2} aria-hidden="true" />
            <span>Quay lại trang trước</span>
          </button>
        </div>

        <div className="es-guide-subjects" aria-label="Truy cập nhanh 3 học phần">
          {SUBJECT_IDS.map((subjectId) => (
            <Link
              key={subjectId}
              to={routes.subjectOverview(subjectId)}
              className="es-guide-subject-link"
            >
              <SubjectBadge subjectId={subjectId} variant="code" size="sm" />
              <span>
                <strong>{SUBJECT_REGISTRY[subjectId].nameVi}</strong>{' '}
                <span className="es-muted">({SUBJECT_REGISTRY[subjectId].shortName})</span>
              </span>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
