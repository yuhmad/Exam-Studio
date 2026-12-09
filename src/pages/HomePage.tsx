import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type MouseEvent,
  type ReactNode,
} from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Clock, Timer } from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { ExamStudioMonogram } from '@/app/Layout';
import { SUBJECT_IDS, routes } from '@/app/routes';
import { ThemeToggle } from '@/components/ThemeToggle';
import { AccountMenu } from '@/features/account';
import {
  SUBJECT_REGISTRY,
  type ExamAttemptRecord,
  type PracticeSessionRecord,
  type SubjectId,
} from '@/core/types';
import { computeRemainingSeconds, formatDurationSeconds } from '@/core/utils/format';
import { sanitizeStudentText, stripSubjectPrefix } from '@/core/utils/studentText';
import { db } from '@/storage/db';
import '@/features/overview/overview-v11.css';

interface SubjectActivitySummary {
  readonly attempted: number;
  readonly completedLessons: number;
  readonly completedMocks: number;
  readonly reviewedCards: number;
  readonly inProgressAttempt: ExamAttemptRecord | null;
  readonly latestPracticeSession: PracticeSessionRecord | null;
}

function createEmptyActivity(): SubjectActivitySummary {
  return {
    attempted: 0,
    completedLessons: 0,
    completedMocks: 0,
    reviewedCards: 0,
    inProgressAttempt: null,
    latestPracticeSession: null,
  };
}

function createEmptyActivityMap(): Record<SubjectId, SubjectActivitySummary> {
  return {
    it3190: createEmptyActivity(),
    it3180: createEmptyActivity(),
    it3120: createEmptyActivity(),
  };
}

function countAnsweredInAttempt(attempt: ExamAttemptRecord): number {
  let count = 0;
  for (const qid of attempt.questionOrder) {
    const selected = attempt.answers[qid];
    if (selected && selected.length > 0) {
      count += 1;
    }
  }
  return count;
}

function formatSubjectProgressLine(summary: SubjectActivitySummary): string | null {
  const parts: string[] = [];
  if (summary.attempted > 0) {
    parts.push(`${summary.attempted.toLocaleString('vi-VN')} câu đã làm`);
  }
  if (summary.completedLessons > 0) {
    parts.push(`${summary.completedLessons.toLocaleString('vi-VN')} bài đã học`);
  }
  if (summary.completedMocks > 0) {
    parts.push(`${summary.completedMocks.toLocaleString('vi-VN')} đề đã thi`);
  }
  if (summary.reviewedCards > 0) {
    parts.push(`${summary.reviewedCards.toLocaleString('vi-VN')} thẻ đã ôn`);
  }
  return parts.length > 0 ? parts.slice(0, 2).join(' · ') : null;
}

interface HomeGuardedLinkProps {
  readonly to: string;
  readonly className: string;
  readonly onNavigate: (to: string) => void;
  readonly children: ReactNode;
}

function HomeGuardedLink({ to, className, onNavigate, children }: HomeGuardedLinkProps) {
  const handleClick = (event: MouseEvent<HTMLAnchorElement>) => {
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) {
      return;
    }
    event.preventDefault();
    onNavigate(to);
  };

  return (
    <Link to={to} className={className} onClick={handleClick}>
      {children}
    </Link>
  );
}

export function HomePage() {
  const navigate = useNavigate();
  const { theme, setTheme, dataVersion, requestGuardedNavigation } = useApp();

  const [activityBySubject, setActivityBySubject] = useState<
    Record<SubjectId, SubjectActivitySummary>
  >(createEmptyActivityMap);
  const [nowMs, setNowMs] = useState(() => Date.now());

  const handleNavigate = useCallback(
    (targetPath: string) => {
      requestGuardedNavigation(targetPath, () => {
        navigate(targetPath);
      });
    },
    [navigate, requestGuardedNavigation],
  );

  useEffect(() => {
    let cancelled = false;

    const loadActivity = async () => {
      try {
        const [
          questionProgress,
          lessonProgress,
          flashcardProgress,
          examAttempts,
          practiceSessions,
        ] = await Promise.all([
          db.questionProgress.toArray(),
          db.lessonProgress.toArray(),
          db.flashcardProgress.toArray(),
          db.examAttempts.toArray(),
          db.practiceSessions.toArray(),
        ]);

        if (cancelled) return;

        const next = createEmptyActivityMap();

        for (const sid of SUBJECT_IDS) {
          const attempted = questionProgress.filter(
            (row) => row.subjectId === sid && row.attemptCount > 0,
          ).length;

          const completedLessons = lessonProgress.filter(
            (row) => row.subjectId === sid && row.completedAt !== undefined,
          ).length;

          const reviewedCards = flashcardProgress.filter(
            (row) =>
              row.subjectId === sid &&
              (row.reviewCount > 0 || row.lastReviewedAt !== undefined),
          ).length;

          const subjectAttempts = examAttempts.filter((a) => a.subjectId === sid);
          const inProgressAttempt =
            subjectAttempts
              .filter((a) => a.status === 'in_progress')
              .sort((a, b) => b.updatedAt - a.updatedAt)[0] ?? null;

          const completedMocks = subjectAttempts.filter(
            (a) => a.status === 'submitted' || a.status === 'expired',
          ).length;

          const latestPracticeSession =
            practiceSessions
              .filter((s) => s.subjectId === sid && s.questionIds.length > 0)
              .sort((a, b) => b.updatedAt - a.updatedAt)[0] ?? null;

          next[sid] = {
            attempted,
            completedLessons,
            completedMocks,
            reviewedCards,
            inProgressAttempt,
            latestPracticeSession,
          };
        }

        setActivityBySubject(next);
      } catch {
        if (!cancelled) {
          setActivityBySubject(createEmptyActivityMap());
        }
      }
    };

    void loadActivity();
    return () => {
      cancelled = true;
    };
  }, [dataVersion]);

  const activeMockAttempt = useMemo(() => {
    const candidates = SUBJECT_IDS.map(
      (sid) => activityBySubject[sid].inProgressAttempt,
    ).filter((item): item is ExamAttemptRecord => item !== null);
    return candidates.sort((a, b) => b.updatedAt - a.updatedAt)[0] ?? null;
  }, [activityBySubject]);

  const latestPracticeSession = useMemo(() => {
    if (activeMockAttempt !== null) return null;
    const candidates = SUBJECT_IDS.map(
      (sid) => activityBySubject[sid].latestPracticeSession,
    ).filter((item): item is PracticeSessionRecord => item !== null);
    return candidates.sort((a, b) => b.updatedAt - a.updatedAt)[0] ?? null;
  }, [activeMockAttempt, activityBySubject]);

  useEffect(() => {
    if (!activeMockAttempt) return undefined;
    setNowMs(Date.now());
    const timer = window.setInterval(() => {
      setNowMs(Date.now());
    }, 1000);
    return () => {
      window.clearInterval(timer);
    };
  }, [activeMockAttempt]);

  const activeMockRemaining = activeMockAttempt
    ? computeRemainingSeconds(activeMockAttempt.deadlineAt, nowMs)
    : 0;
  const activeMockAnswered = activeMockAttempt
    ? countAnsweredInAttempt(activeMockAttempt)
    : 0;

  return (
    <div className="ov-home">
      <header className="ov-home-header no-print">
        <div className="ov-home-header__inner">
          <div className="ov-home-brand">
            <ExamStudioMonogram size={26} />
            <h1 className="ov-home-brand__title">Exam Studio</h1>
          </div>

          <nav className="ov-home-nav" aria-label="Tiện ích chung">
            <HomeGuardedLink
              to={routes.settings()}
              className="ov-home-nav__link"
              onNavigate={handleNavigate}
            >
              Cài đặt
            </HomeGuardedLink>
            <HomeGuardedLink
              to={routes.guide()}
              className="ov-home-nav__link"
              onNavigate={handleNavigate}
            >
              Hướng dẫn
            </HomeGuardedLink>
            <ThemeToggle
              value={theme}
              onChange={(next) => {
                void setTheme(next);
              }}
              mode="cycle"
              includeSystem={false}
              size="sm"
            />
            <AccountMenu
              variant="icon"
              align="right"
              placement="bottom"
              onNavigate={handleNavigate}
            />
          </nav>
        </div>
      </header>

      <div className="ov-home-main">
        <p className="ov-home-lead">Chọn môn học để bắt đầu ôn thi cuối kỳ.</p>

        {activeMockAttempt !== null && (
          <section
            className="ov-resume-bar ov-resume-bar--exam"
            aria-label="Bài thi thử đang dang dở"
          >
            <div className="ov-resume-bar__summary">
              <Timer size={15} strokeWidth={2} className="ov-shrink-0" aria-hidden="true" />
              <span className="ov-resume-bar__code">
                {SUBJECT_REGISTRY[activeMockAttempt.subjectId].courseCode}
              </span>
              <span className="ov-resume-bar__title">
                {stripSubjectPrefix(activeMockAttempt.title, activeMockAttempt.subjectId)}
              </span>
              <span className="ov-resume-bar__meta ov-tabular">
                {activeMockAnswered}/{activeMockAttempt.questionOrder.length} câu ·{' '}
                {activeMockRemaining > 0
                  ? `Còn ${formatDurationSeconds(activeMockRemaining)}`
                  : 'Đã hết giờ'}
              </span>
            </div>
            <HomeGuardedLink
              to={routes.subjectMockAttempt(
                activeMockAttempt.subjectId,
                activeMockAttempt.attemptId,
                { mode: 'take' },
              )}
              className="ov-btn ov-btn--primary ov-btn--compact"
              onNavigate={handleNavigate}
            >
              Tiếp tục thi thử
            </HomeGuardedLink>
          </section>
        )}

        {activeMockAttempt === null && latestPracticeSession !== null && (
          <section
            className="ov-resume-bar"
            aria-label="Phiên luyện tập gần nhất"
          >
            <div className="ov-resume-bar__summary">
              <Clock size={15} strokeWidth={1.9} className="ov-shrink-0" aria-hidden="true" />
              <span
                className={`ov-dot ov-dot--${latestPracticeSession.subjectId}`}
                aria-hidden="true"
              />
              <span className="ov-resume-bar__code">
                {SUBJECT_REGISTRY[latestPracticeSession.subjectId].courseCode}
              </span>
              <span className="ov-resume-bar__title">
                {sanitizeStudentText(
                  stripSubjectPrefix(
                    latestPracticeSession.scopeLabel?.trim() || 'Phiên luyện tập gần nhất',
                    latestPracticeSession.subjectId,
                  ),
                )}
              </span>
              <span className="ov-resume-bar__meta ov-tabular">
                {latestPracticeSession.questionIds.length} câu
              </span>
            </div>
            <HomeGuardedLink
              to={routes.subjectPractice(
                latestPracticeSession.subjectId,
                latestPracticeSession.activeQuestionId
                  ? { question: latestPracticeSession.activeQuestionId }
                  : undefined,
              )}
              className="ov-btn ov-btn--compact"
              onNavigate={handleNavigate}
            >
              Tiếp tục luyện tập
            </HomeGuardedLink>
          </section>
        )}

        <section className="ov-subject-grid" aria-label="Danh sách học phần">
          {SUBJECT_IDS.map((sid) => {
            const meta = SUBJECT_REGISTRY[sid];
            const progressLine = formatSubjectProgressLine(activityBySubject[sid]);

            return (
              <article
                key={sid}
                className={`ov-subject-card ov-subject-card--${sid}`}
                data-subject-card={sid}
              >
                <div className="ov-subject-card__body">
                  <div className="ov-subject-card__identity">
                    <span className={`ov-dot ov-dot--${sid}`} aria-hidden="true" />
                    <span className="ov-course-code">{meta.courseCode}</span>
                  </div>
                  <h2 className="ov-subject-card__title">{meta.nameVi}</h2>
                  {progressLine && (
                    <p className="ov-subject-card__progress">{progressLine}</p>
                  )}
                </div>

                <div className="ov-subject-card__actions">
                  <HomeGuardedLink
                    to={routes.subjectPractice(sid)}
                    className="ov-btn ov-btn--subject"
                    onNavigate={handleNavigate}
                  >
                    Luyện tập ngay
                  </HomeGuardedLink>
                  <HomeGuardedLink
                    to={routes.subjectOverview(sid)}
                    className="ov-btn ov-btn--secondary ov-subject-card__secondary"
                    onNavigate={handleNavigate}
                  >
                    Vào học phần
                  </HomeGuardedLink>
                </div>
              </article>
            );
          })}
        </section>
      </div>

      <footer className="ov-home-footer" aria-label="Thông tin pháp lý">
        <div className="ov-home-footer__inner">
          <HomeGuardedLink
            to={routes.privacy()}
            className="ov-home-footer__link"
            onNavigate={handleNavigate}
          >
            Chính sách quyền riêng tư
          </HomeGuardedLink>
          <span className="ov-home-footer__sep" aria-hidden="true">
            ·
          </span>
          <HomeGuardedLink
            to={routes.terms()}
            className="ov-home-footer__link"
            onNavigate={handleNavigate}
          >
            Điều khoản sử dụng
          </HomeGuardedLink>
        </div>
      </footer>
    </div>
  );
}
