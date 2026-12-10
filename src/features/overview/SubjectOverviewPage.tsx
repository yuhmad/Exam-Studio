import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { liveQuery } from 'dexie';
import {
  AlertCircle,
  BookOpen,
  Calendar,
  CheckSquare,
  Clock,
  FileText,
  RefreshCw,
  RotateCcw,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { computeSubjectAnalytics } from '@/core/engine/analytics';
import {
  SUBJECT_REGISTRY,
  type BookmarkRecord,
  type ExamAttemptRecord,
  type FlashcardProgressRecord,
  type LessonProgressRecord,
  type MistakeRecord,
  type PracticeSessionRecord,
  type QuestionProgressRecord,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import {
  computeRemainingSeconds,
  formatDateVi,
  formatDurationSeconds,
  formatRelativeDaysUntil,
} from '@/core/utils/format';
import { sanitizeStudentText, stripSubjectPrefix } from '@/core/utils/studentText';
import { db } from '@/storage/db';
import '@/features/overview/overview-v11.css';

export interface SubjectOverviewPageProps {
  subjectId?: SubjectId;
  pack?: SubjectPack;
}

interface SubjectDbSnapshot {
  readonly subjectId: SubjectId;
  readonly loaded: boolean;
  readonly questionProgress: QuestionProgressRecord[];
  readonly lessonProgress: LessonProgressRecord[];
  readonly flashcardProgress: FlashcardProgressRecord[];
  readonly bookmarks: BookmarkRecord[];
  readonly mistakes: MistakeRecord[];
  readonly practiceSessions: PracticeSessionRecord[];
  readonly examAttempts: ExamAttemptRecord[];
}

interface ProgressStripItem {
  readonly key: string;
  readonly value: string;
  readonly total?: string;
  readonly label: string;
}

function createEmptySnapshot(subjectId: SubjectId): SubjectDbSnapshot {
  return {
    subjectId,
    loaded: false,
    questionProgress: [],
    lessonProgress: [],
    flashcardProgress: [],
    bookmarks: [],
    mistakes: [],
    practiceSessions: [],
    examAttempts: [],
  };
}

function formatExamDateLabel(examDateIso: string | null): {
  readonly text: string;
  readonly isSet: boolean;
  readonly title?: string;
} {
  if (!examDateIso) {
    return { text: 'Đặt ngày thi', isSet: false };
  }
  const relative = formatRelativeDaysUntil(examDateIso);
  const formatted = formatDateVi(examDateIso);
  if (!relative) {
    return { text: 'Đặt ngày thi', isSet: false };
  }
  if (relative.daysLeft > 1) {
    return {
      text: `Còn ${relative.daysLeft} ngày thi`,
      isSet: true,
      title: `Ngày thi ${formatted}`,
    };
  }
  if (relative.daysLeft === 1) {
    return { text: 'Ngày mai thi', isSet: true, title: `Ngày thi ${formatted}` };
  }
  if (relative.isToday) {
    return { text: 'Hôm nay thi', isSet: true, title: `Ngày thi ${formatted}` };
  }
  return {
    text: `Ngày thi ${formatted}`,
    isSet: true,
    title: relative.label,
  };
}

function formatReviewInlineCount(mistakes: number, dueCards: number): string | null {
  if (mistakes > 0 && dueCards > 0) {
    return `${mistakes} lỗi · ${dueCards} thẻ`;
  }
  if (mistakes > 0) {
    return `${mistakes} lỗi cần ôn`;
  }
  if (dueCards > 0) {
    return `${dueCards} thẻ đến hạn`;
  }
  return null;
}

export function SubjectOverviewPage({
  subjectId: subjectIdProp,
  pack: packProp,
}: SubjectOverviewPageProps = {}) {
  const params = useParams<{ subjectId: string }>();
  const subjectId = subjectIdProp ?? parseSubjectId(params.subjectId);
  const { examDates, dataVersion } = useApp();

  const useExternalPack = Boolean(
    packProp && subjectId && packProp.manifest.subjectId === subjectId,
  );
  const packState = useSubjectPack(subjectId, { enabled: !useExternalPack });
  const pack = useExternalPack ? (packProp ?? null) : packState.pack;
  const loading = useExternalPack ? false : packState.loading;
  const error = useExternalPack ? null : packState.error;

  const [snapshot, setSnapshot] = useState<SubjectDbSnapshot | null>(() =>
    subjectId ? createEmptySnapshot(subjectId) : null,
  );
  const requestIdRef = useRef(0);
  const [nowMs, setNowMs] = useState(() => Date.now());

  // Live Dexie query scoped strictly to active subjectId with stale-request guard
  useEffect(() => {
    requestIdRef.current += 1;
    const reqId = requestIdRef.current;

    if (!subjectId) {
      setSnapshot(null);
      return undefined;
    }

    setSnapshot(createEmptySnapshot(subjectId));
    let cancelled = false;

    const subscription = liveQuery(async () => {
      const [
        questionProgress,
        lessonProgress,
        flashcardProgress,
        bookmarks,
        mistakes,
        practiceSessions,
        examAttempts,
      ] = await Promise.all([
        db.questionProgress.where('subjectId').equals(subjectId).toArray(),
        db.lessonProgress.where('subjectId').equals(subjectId).toArray(),
        db.flashcardProgress.where('subjectId').equals(subjectId).toArray(),
        db.bookmarks.where('subjectId').equals(subjectId).toArray(),
        db.mistakes.where('subjectId').equals(subjectId).toArray(),
        db.practiceSessions.where('subjectId').equals(subjectId).toArray(),
        db.examAttempts.where('subjectId').equals(subjectId).toArray(),
      ]);

      return {
        subjectId,
        loaded: true,
        questionProgress,
        lessonProgress,
        flashcardProgress,
        bookmarks,
        mistakes,
        practiceSessions,
        examAttempts,
      } satisfies SubjectDbSnapshot;
    }).subscribe({
      next: (nextSnap) => {
        if (cancelled || requestIdRef.current !== reqId) return;
        if (nextSnap.subjectId !== subjectId) return;
        setSnapshot(nextSnap);
      },
      error: () => {
        if (cancelled || requestIdRef.current !== reqId) return;
        setSnapshot({ ...createEmptySnapshot(subjectId), loaded: true });
      },
    });

    return () => {
      cancelled = true;
      subscription.unsubscribe();
    };
  }, [subjectId, dataVersion]);

  // Synchronous render-time isolation guard so previous subject data never flashes
  const isolatedSnapshot = useMemo<SubjectDbSnapshot | null>(() => {
    if (!subjectId) return null;
    if (snapshot && snapshot.subjectId === subjectId) return snapshot;
    return createEmptySnapshot(subjectId);
  }, [snapshot, subjectId]);

  const analytics = useMemo(() => {
    if (!subjectId || !pack || !isolatedSnapshot) return null;
    return computeSubjectAnalytics({
      subjectId,
      chapters: pack.chapters,
      lessons: pack.lessons,
      questions: pack.questions,
      flashcards: pack.flashcards,
      questionProgress: isolatedSnapshot.questionProgress,
      lessonProgress: isolatedSnapshot.lessonProgress,
      flashcardProgress: isolatedSnapshot.flashcardProgress,
      bookmarks: isolatedSnapshot.bookmarks,
      mistakes: isolatedSnapshot.mistakes,
      practiceSessions: isolatedSnapshot.practiceSessions,
      examAttempts: isolatedSnapshot.examAttempts,
      nowMs,
    });
  }, [subjectId, pack, isolatedSnapshot, nowMs]);

  const activeMockDeadline = analytics?.activeMockAttempt?.deadlineAt;
  useEffect(() => {
    if (activeMockDeadline === undefined) return undefined;
    setNowMs(Date.now());
    const id = window.setInterval(() => {
      setNowMs(Date.now());
    }, 1000);
    return () => window.clearInterval(id);
  }, [activeMockDeadline]);

  const currentExamDate = subjectId ? (examDates[subjectId] ?? null) : null;
  const examDateChip = useMemo(
    () => formatExamDateLabel(currentExamDate),
    [currentExamDate],
  );

  const reviewedCards = useMemo(() => {
    if (!isolatedSnapshot) return 0;
    return isolatedSnapshot.flashcardProgress.filter(
      (row) => row.reviewCount > 0 || row.lastReviewedAt !== undefined,
    ).length;
  }, [isolatedSnapshot]);

  const progressItems = useMemo<readonly ProgressStripItem[]>(() => {
    if (!analytics || !isolatedSnapshot?.loaded) return [];
    const answered = analytics.attemptedQuestions;
    const completedLessons = analytics.lessonsCompleted;
    const completedMocks = analytics.completedExamCount;

    if (
      answered <= 0 &&
      completedLessons <= 0 &&
      completedMocks <= 0 &&
      reviewedCards <= 0
    ) {
      return [];
    }

    const items: ProgressStripItem[] = [];
    if (answered > 0) {
      items.push({
        key: 'answered',
        value: answered.toLocaleString('vi-VN'),
        total: `/${analytics.totalQuestions.toLocaleString('vi-VN')}`,
        label: 'Câu đã làm',
      });
    }
    if (analytics.accuracyPercent !== null) {
      items.push({
        key: 'accuracy',
        value: `${Math.round(analytics.accuracyPercent)}%`,
        label: 'Độ chính xác',
      });
    }
    if (completedLessons > 0) {
      items.push({
        key: 'lessons',
        value: completedLessons.toLocaleString('vi-VN'),
        total: `/${analytics.lessonsTotal.toLocaleString('vi-VN')}`,
        label: 'Bài lý thuyết',
      });
    }
    if (completedMocks > 0) {
      items.push({
        key: 'mocks',
        value: completedMocks.toLocaleString('vi-VN'),
        label: 'Đề thi thử đã nộp',
      });
    }
    if (reviewedCards > 0) {
      items.push({
        key: 'cards',
        value: reviewedCards.toLocaleString('vi-VN'),
        label: 'Thẻ đã ôn',
      });
    }
    return items.slice(0, 4);
  }, [analytics, isolatedSnapshot?.loaded, reviewedCards]);

  if (!subjectId) {
    return (
      <div className="ov-overview">
        <EmptyState
          icon={<AlertCircle size={28} />}
          title="Không tìm thấy học phần"
          description="Mã môn học không nằm trong các học phần cuối kỳ (IT3190, IT3180, IT3120, IT3100)."
          action={
            <Link to={routes.home()} className="ov-btn ov-btn--primary">
              Về trang chủ
            </Link>
          }
        />
      </div>
    );
  }

  const meta = SUBJECT_REGISTRY[subjectId];

  if (loading) {
    return (
      <div className="ov-overview" aria-busy="true">
        <LoadingSkeleton
          variant="heading"
          width="58%"
          label={`Đang tải tổng quan ${meta.courseCode}…`}
        />
        <div className="ov-overview-skeleton-grid">
          <LoadingSkeleton variant="card" lines={2} />
          <LoadingSkeleton variant="card" lines={2} />
          <LoadingSkeleton variant="card" lines={2} />
          <LoadingSkeleton variant="card" lines={2} />
        </div>
      </div>
    );
  }

  if (error || !pack || !analytics) {
    return (
      <div className="ov-overview">
        <EmptyState
          icon={<AlertCircle size={28} />}
          title={`Chưa tải được học phần ${meta.courseCode}`}
          description={error ?? 'Dữ liệu môn học hiện chưa khả dụng.'}
          action={
            <button
              type="button"
              className="ov-btn ov-btn--primary"
              onClick={packState.retry}
            >
              <RefreshCw size={15} aria-hidden="true" />
              Thử tải lại
            </button>
          }
          secondaryAction={
            <Link to={routes.home()} className="ov-btn">
              Về trang chủ
            </Link>
          }
        />
      </div>
    );
  }

  const activeMock = analytics.activeMockAttempt;
  const activePractice = activeMock ? null : analytics.activePracticeSession;
  const mockRemainingSeconds =
    activeMock?.deadlineAt !== undefined
      ? computeRemainingSeconds(activeMock.deadlineAt, nowMs)
      : null;

  const primaryCta = activeMock
    ? { to: activeMock.targetRoute, label: 'Tiếp tục thi thử', hint: null }
    : activePractice
      ? {
          to: routes.subjectPractice(
            subjectId,
            activePractice.activeQuestionId
              ? { question: activePractice.activeQuestionId }
              : undefined,
          ),
          label: 'Tiếp tục luyện tập',
          hint: sanitizeStudentText(stripSubjectPrefix(activePractice.titleVi, subjectId)),
        }
      : {
          to: routes.subjectPractice(subjectId),
          label: 'Bắt đầu luyện tập',
          hint: null,
        };

  const reviewInlineCount = isolatedSnapshot?.loaded
    ? formatReviewInlineCount(analytics.unresolvedMistakeCount, analytics.flashcardsDue)
    : null;

  return (
    <div className="ov-overview" data-testid="subject-overview-page">
      <header className="ov-overview-header">
        <div className="ov-overview-header__meta">
          <span className={`ov-dot ov-dot--${subjectId}`} aria-hidden="true" />
          <span className="ov-course-code">{meta.courseCode}</span>
          <span className="ov-sep" aria-hidden="true">
            ·
          </span>
          <Link
            to={routes.subjectRoadmap(subjectId)}
            className={`ov-date-link${examDateChip.isSet ? ' ov-date-link--set' : ''}`}
            title={examDateChip.title}
          >
            <Calendar size={13} strokeWidth={1.9} className="ov-shrink-0" aria-hidden="true" />
            <span>{examDateChip.text}</span>
          </Link>
        </div>
        <h1 className="ov-overview-title">{meta.nameVi}</h1>
      </header>

      {activeMock && (
        <div
          className="ov-exam-alert"
          role="status"
          aria-label="Bài thi thử đang dang dở"
        >
          <Clock size={16} strokeWidth={2} className="ov-exam-alert__icon" aria-hidden="true" />
          <div className="ov-exam-alert__text">
            <span>Đang có bài thi thử chưa nộp: </span>
            <span className="ov-exam-alert__title">
              {stripSubjectPrefix(activeMock.titleVi, subjectId)}
            </span>
            <span className="ov-exam-alert__meta">
              {' '}
              · Đã trả lời {activeMock.answeredCount ?? 0}/{activeMock.totalQuestions} câu
              {mockRemainingSeconds !== null
                ? mockRemainingSeconds > 0
                  ? ` · Còn ${formatDurationSeconds(mockRemainingSeconds)}`
                  : ' · Đã hết giờ'
                : ''}
            </span>
          </div>
        </div>
      )}

      <div className="ov-primary-cta-row">
        <Link to={primaryCta.to} className="ov-btn ov-btn--primary ov-btn--lg">
          {primaryCta.label}
        </Link>
        {primaryCta.hint && (
          <span className="ov-primary-cta-hint">{primaryCta.hint}</span>
        )}
      </div>

      <section className="ov-entry-grid" aria-label="Bắt đầu học">
        <Link to={routes.subjectKnowledge(subjectId)} className="ov-entry-card">
          <div className="ov-entry-card__head">
            <span className="ov-entry-card__label-wrap">
              <BookOpen
                size={18}
                strokeWidth={1.85}
                className="ov-entry-card__icon"
                aria-hidden="true"
              />
              <span className="ov-entry-card__title">Lý thuyết</span>
            </span>
          </div>
          <p className="ov-entry-card__desc">Bài học theo chương và bản tóm tắt in</p>
        </Link>

        <Link to={routes.subjectPractice(subjectId)} className="ov-entry-card">
          <div className="ov-entry-card__head">
            <span className="ov-entry-card__label-wrap">
              <CheckSquare
                size={18}
                strokeWidth={1.85}
                className="ov-entry-card__icon"
                aria-hidden="true"
              />
              <span className="ov-entry-card__title">Luyện trắc nghiệm</span>
            </span>
          </div>
          <p className="ov-entry-card__desc">Làm câu hỏi kèm gợi ý và giải thích</p>
        </Link>

        <Link to={routes.subjectExams(subjectId)} className="ov-entry-card">
          <div className="ov-entry-card__head">
            <span className="ov-entry-card__label-wrap">
              <FileText
                size={18}
                strokeWidth={1.85}
                className="ov-entry-card__icon"
                aria-hidden="true"
              />
              <span className="ov-entry-card__title">Đề &amp; Thi thử</span>
            </span>
          </div>
          <p className="ov-entry-card__desc">Đề thi gốc các học kỳ và thi thử tính giờ</p>
        </Link>

        <Link to={routes.subjectFlashcards(subjectId)} className="ov-entry-card">
          <div className="ov-entry-card__head">
            <span className="ov-entry-card__label-wrap">
              <RotateCcw
                size={18}
                strokeWidth={1.85}
                className="ov-entry-card__icon"
                aria-hidden="true"
              />
              <span className="ov-entry-card__title">Ôn lại</span>
            </span>
            {reviewInlineCount && (
              <span className="ov-entry-card__count">{reviewInlineCount}</span>
            )}
          </div>
          <p className="ov-entry-card__desc">Flashcard, sổ tay lỗi sai và câu đã lưu</p>
        </Link>
      </section>

      {progressItems.length > 0 && (
        <dl className="ov-progress-strip" aria-label="Tiến độ cá nhân">
          {progressItems.map((item) => (
            <div key={item.key} className="ov-progress-stat">
              <dt className="ov-progress-stat__label">{item.label}</dt>
              <dd className="ov-progress-stat__value">
                {item.value}
                {item.total && (
                  <span className="ov-progress-stat__total">{item.total}</span>
                )}
              </dd>
            </div>
          ))}
        </dl>
      )}

      <nav className="ov-secondary-links" aria-label="Liên kết khác của học phần">
        <Link to={routes.subjectRoadmap(subjectId)} className="ov-secondary-link">
          Lộ trình ôn thi
        </Link>
        <Link to={routes.subjectLibrary(subjectId)} className="ov-secondary-link">
          Học liệu
        </Link>
        <Link to={routes.subjectStats(subjectId)} className="ov-secondary-link">
          Thống kê chi tiết
        </Link>
      </nav>
    </div>
  );
}
