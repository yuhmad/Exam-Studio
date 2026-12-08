import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  Bookmark,
  BookOpen,
  Calendar,
  CheckCircle2,
  Clock,
  Compass,
  HardDrive,
  PlayCircle,
  RefreshCw,
  Sparkles,
  Timer,
  X,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { SUBJECT_IDS, routes } from '@/app/routes';
import { useSubjectManifests } from '@/app/useSubjectPack';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { SubjectBadge } from '@/components/SubjectBadge';
import {
  SUBJECT_REGISTRY,
  type ExamAttemptRecord,
  type PracticeSessionRecord,
  type SubjectId,
} from '@/core/types';
import {
  computeRemainingSeconds,
  formatDateVi,
  formatDurationSeconds,
  formatPercent,
  formatRelativeDaysUntil,
} from '@/core/utils/format';
import { db } from '@/storage/db';
import './home-settings.css';

interface WeakChapterItem {
  readonly subjectId: SubjectId;
  readonly chapterId: string;
  readonly chapterLabel: string;
  readonly unresolvedCount: number;
  readonly totalWrongHits: number;
}

interface SubjectHubStats {
  readonly attempted: number;
  readonly correct: number;
  readonly wrong: number;
  readonly bookmarked: number;
  readonly unresolvedMistakes: number;
  readonly completedLessons: number;
  readonly latestSubmittedAttempt: ExamAttemptRecord | null;
  readonly inProgressAttempt: ExamAttemptRecord | null;
  readonly latestPracticeSession: PracticeSessionRecord | null;
  readonly weakChapters: readonly WeakChapterItem[];
}

function createEmptySubjectStats(): SubjectHubStats {
  return {
    attempted: 0,
    correct: 0,
    wrong: 0,
    bookmarked: 0,
    unresolvedMistakes: 0,
    completedLessons: 0,
    latestSubmittedAttempt: null,
    inProgressAttempt: null,
    latestPracticeSession: null,
    weakChapters: [],
  };
}

function createEmptyStatsMap(): Record<SubjectId, SubjectHubStats> {
  return {
    it3190: createEmptySubjectStats(),
    it3180: createEmptySubjectStats(),
    it3120: createEmptySubjectStats(),
  };
}

/**
 * Converts a canonical chapter ID such as `it3190-ch-03` into a readable
 * Vietnamese label so raw internal slugs never leak into the Hub UI (`REG-018`).
 */
function formatChapterLabel(chapterId: string): string {
  const numMatch = /-ch-0*(\d+)$/i.exec(chapterId);
  if (numMatch && numMatch[1]) {
    return `Chương ${numMatch[1]}`;
  }
  const altMatch = /ch(?:apter)?[-_]?0*(\d+)/i.exec(chapterId);
  if (altMatch && altMatch[1]) {
    return `Chương ${altMatch[1]}`;
  }
  return 'Chủ đề cần ôn lại';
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

export function HomePage() {
  const { examDates, setExamDate, dataVersion, pushToast } = useApp();
  const { manifests, errors: manifestErrors, loading: manifestsLoading, retry } =
    useSubjectManifests();

  const [statsBySubject, setStatsBySubject] = useState<Record<SubjectId, SubjectHubStats>>(
    createEmptyStatsMap,
  );
  const [statsLoaded, setStatsLoaded] = useState(false);
  const [editingDateFor, setEditingDateFor] = useState<SubjectId | null>(null);
  const [draftDate, setDraftDate] = useState('');
  const [nowMs, setNowMs] = useState(() => Date.now());

  const loadLocalStats = useCallback(async (isCancelled: () => boolean) => {
    try {
      const [
        questionProgress,
        lessonProgress,
        bookmarks,
        mistakes,
        examAttempts,
        practiceSessions,
      ] = await Promise.all([
        db.questionProgress.toArray(),
        db.lessonProgress.toArray(),
        db.bookmarks.toArray(),
        db.mistakes.toArray(),
        db.examAttempts.toArray(),
        db.practiceSessions.toArray(),
      ]);

      if (isCancelled()) return;

      const next = createEmptyStatsMap();

      for (const subjectId of SUBJECT_IDS) {
        let attempted = 0;
        let correct = 0;
        let wrong = 0;

        for (const row of questionProgress) {
          if (row.subjectId !== subjectId || row.attemptCount <= 0) continue;
          attempted += 1;
          if (row.lastVerdict === 'correct') {
            correct += 1;
          } else if (row.lastVerdict === 'incorrect') {
            wrong += 1;
          }
        }

        const completedLessons = lessonProgress.filter(
          (row) => row.subjectId === subjectId && row.completedAt !== undefined,
        ).length;

        const bookmarked = bookmarks.filter((row) => row.subjectId === subjectId).length;

        const chapterMistakeMap = new Map<
          string,
          { unresolvedCount: number; totalWrongHits: number }
        >();
        let unresolvedMistakes = 0;
        for (const m of mistakes) {
          if (m.subjectId !== subjectId || m.reviewStatus === 'resolved') continue;
          unresolvedMistakes += 1;
          const prev = chapterMistakeMap.get(m.chapterId) ?? {
            unresolvedCount: 0,
            totalWrongHits: 0,
          };
          prev.unresolvedCount += 1;
          prev.totalWrongHits += m.wrongCount;
          chapterMistakeMap.set(m.chapterId, prev);
        }

        const weakChapters: WeakChapterItem[] = Array.from(chapterMistakeMap.entries())
          .map(([chapterId, agg]) => ({
            subjectId,
            chapterId,
            chapterLabel: formatChapterLabel(chapterId),
            unresolvedCount: agg.unresolvedCount,
            totalWrongHits: agg.totalWrongHits,
          }))
          .sort(
            (a, b) =>
              b.unresolvedCount - a.unresolvedCount ||
              b.totalWrongHits - a.totalWrongHits,
          );

        const subjectAttempts = examAttempts.filter((a) => a.subjectId === subjectId);
        const inProgressAttempt =
          subjectAttempts
            .filter((a) => a.status === 'in_progress')
            .sort((a, b) => b.updatedAt - a.updatedAt)[0] ?? null;

        const latestSubmittedAttempt =
          subjectAttempts
            .filter((a) => a.status === 'submitted' || a.status === 'expired')
            .sort(
              (a, b) =>
                (b.submittedAt ?? b.updatedAt) - (a.submittedAt ?? a.updatedAt),
            )[0] ?? null;

        const latestPracticeSession =
          practiceSessions
            .filter((s) => s.subjectId === subjectId && s.questionIds.length > 0)
            .sort((a, b) => b.updatedAt - a.updatedAt)[0] ?? null;

        next[subjectId] = {
          attempted,
          correct,
          wrong,
          bookmarked,
          unresolvedMistakes,
          completedLessons,
          latestSubmittedAttempt,
          inProgressAttempt,
          latestPracticeSession,
          weakChapters,
        };
      }

      setStatsBySubject(next);
      setStatsLoaded(true);
    } catch {
      if (isCancelled()) return;
      setStatsBySubject(createEmptyStatsMap());
      setStatsLoaded(true);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void loadLocalStats(() => cancelled);
    return () => {
      cancelled = true;
    };
  }, [dataVersion, loadLocalStats]);

  // Active unfinished sessions across all 3 subjects
  const activeMockAttempt = useMemo(() => {
    const candidates = SUBJECT_IDS.map((id) => statsBySubject[id].inProgressAttempt).filter(
      (item): item is ExamAttemptRecord => item !== null,
    );
    return candidates.sort((a, b) => b.updatedAt - a.updatedAt)[0] ?? null;
  }, [statsBySubject]);

  const activePracticeSession = useMemo(() => {
    const candidates = SUBJECT_IDS.map(
      (id) => statsBySubject[id].latestPracticeSession,
    ).filter((item): item is PracticeSessionRecord => item !== null);
    return candidates.sort((a, b) => b.updatedAt - a.updatedAt)[0] ?? null;
  }, [statsBySubject]);

  // Tick wall-clock timer ONLY when an active in-progress timed mock exam exists.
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

  // Real cross-subject aggregate counts (never fabricated)
  const totals = useMemo(() => {
    let totalQuestions = 0;
    let totalVerified = 0;
    let manifestsReady = 0;
    let totalAttempted = 0;
    let totalUnresolvedMistakes = 0;
    let totalSubmittedExams = 0;

    for (const id of SUBJECT_IDS) {
      const m = manifests[id];
      if (m) {
        manifestsReady += 1;
        totalQuestions += m.counts.questions;
        totalVerified += m.counts.questionsByVerification.VERIFIED;
      }
      const s = statsBySubject[id];
      totalAttempted += s.attempted;
      totalUnresolvedMistakes += s.unresolvedMistakes;
      if (s.latestSubmittedAttempt) {
        totalSubmittedExams += 1;
      }
    }

    return {
      totalQuestions,
      totalVerified,
      manifestsReady,
      totalAttempted,
      totalUnresolvedMistakes,
      totalSubmittedExams,
    };
  }, [manifests, statsBySubject]);

  const allWeakChapters = useMemo(() => {
    return SUBJECT_IDS.flatMap((id) => statsBySubject[id].weakChapters)
      .sort(
        (a, b) =>
          b.unresolvedCount - a.unresolvedCount || b.totalWrongHits - a.totalWrongHits,
      )
      .slice(0, 4);
  }, [statsBySubject]);

  const openDateEditor = (subjectId: SubjectId) => {
    setEditingDateFor(subjectId);
    setDraftDate(examDates[subjectId] ?? '');
  };

  const handleSaveExamDate = async (subjectId: SubjectId) => {
    const trimmed = draftDate.trim();
    const nextValue = trimmed.length > 0 ? trimmed : null;
    await setExamDate(subjectId, nextValue);
    setEditingDateFor(null);
    pushToast({
      tone: 'success',
      title: nextValue
        ? `Đã cập nhật ngày thi ${SUBJECT_REGISTRY[subjectId].courseCode}`
        : `Đã xóa ngày thi ${SUBJECT_REGISTRY[subjectId].courseCode}`,
      description: nextValue ? `Ngày thi mục tiêu: ${formatDateVi(nextValue)}` : undefined,
    });
  };

  const handleClearExamDate = async (subjectId: SubjectId) => {
    await setExamDate(subjectId, null);
    if (editingDateFor === subjectId) {
      setEditingDateFor(null);
    }
    pushToast({
      tone: 'info',
      title: `Đã xóa ngày thi ${SUBJECT_REGISTRY[subjectId].courseCode}`,
    });
  };

  const activeMockRemaining = activeMockAttempt
    ? computeRemainingSeconds(activeMockAttempt.deadlineAt, nowMs)
    : 0;
  const activeMockAnswered = activeMockAttempt
    ? countAnsweredInAttempt(activeMockAttempt)
    : 0;

  const hasResumeBanner = activeMockAttempt !== null || activePracticeSession !== null;
  const anyManifestError = SUBJECT_IDS.some((id) => manifestErrors[id] !== null);

  return (
    <div className="page-container es-hs-page">
      {/* Multi-Subject Overview Header */}
      <header className="es-hub-hero">
        <div className="es-hub-hero__copy">
          <span className="es-hs-eyebrow">Ôn thi cuối kỳ trắc nghiệm · 3 học phần</span>
          <h1 className="es-hub-hero__title">Exam Studio</h1>
          <p className="es-hub-hero__lead">
            Không gian ôn tập tập trung cho <strong>IT3190</strong> (Học máy &amp; Khai phá
            dữ liệu), <strong>IT3180</strong> (Công nghệ phần mềm) và{' '}
            <strong>IT3120</strong> (Phân tích &amp; Thiết kế Hệ thống) với minh bạch 4 mức
            xác minh đáp án và đối chiếu học liệu gốc.
          </p>
        </div>

        <div className="es-hub-hero__metrics" aria-label="Thống kê nhanh toàn hệ thống">
          <div className="es-hub-metric">
            <span className="es-hub-metric__value">
              {manifestsLoading && totals.manifestsReady === 0
                ? '—'
                : totals.totalQuestions.toLocaleString('vi-VN')}
            </span>
            <span className="es-hub-metric__label">Tổng câu hỏi</span>
          </div>
          <div className="es-hub-metric">
            <span className="es-hub-metric__value es-hub-metric__value--verified">
              {manifestsLoading && totals.manifestsReady === 0
                ? '—'
                : totals.totalVerified.toLocaleString('vi-VN')}
            </span>
            <span className="es-hub-metric__label">Đã xác minh</span>
          </div>
          <div className="es-hub-metric">
            <span className="es-hub-metric__value">
              {statsLoaded ? totals.totalAttempted.toLocaleString('vi-VN') : '—'}
            </span>
            <span className="es-hub-metric__label">Câu đã làm</span>
          </div>
          <div className="es-hub-metric">
            <span className="es-hub-metric__value">
              {statsLoaded ? totals.totalUnresolvedMistakes.toLocaleString('vi-VN') : '—'}
            </span>
            <span className="es-hub-metric__label">Lỗi cần ôn</span>
          </div>
        </div>
      </header>

      {/* Subtle Local-Storage Notice (§04.1) */}
      <div className="es-notice-strip" role="note">
        <div className="es-notice-strip__body">
          <HardDrive
            size={15}
            strokeWidth={1.9}
            className="es-notice-strip__icon"
            aria-hidden="true"
          />
          <span>
            Tiến độ lưu cục bộ trên trình duyệt — không tự đồng bộ giữa các thiết bị. Dùng{' '}
            <Link to={routes.settings()} className="es-inline-link">
              Cài đặt
            </Link>{' '}
            để sao lưu JSON.
          </span>
        </div>
        <Link to={routes.guide()} className="es-notice-strip__action">
          Xem hướng dẫn
        </Link>
      </div>

      {/* Active Unfinished Session Resume Banner (hidden when none!) */}
      {hasResumeBanner && (
        <section
          className="es-resume-stack"
          aria-label="Tiếp tục phiên học đang dang dở"
        >
          {activeMockAttempt && (
            <div className="es-resume-card es-resume-card--exam">
              <div className="es-resume-card__info">
                <div className="es-resume-card__meta">
                  <span className="es-resume-card__tag">
                    <Timer size={13} strokeWidth={2} aria-hidden="true" />
                    Thi thử đang dang dở
                  </span>
                  <SubjectBadge
                    subjectId={activeMockAttempt.subjectId}
                    variant="code"
                    size="sm"
                  />
                </div>
                <h2 className="es-resume-card__title">{activeMockAttempt.title}</h2>
                <p className="es-resume-card__sub">
                  Đã trả lời{' '}
                  <strong className="font-mono">
                    {activeMockAnswered}/{activeMockAttempt.questionOrder.length}
                  </strong>{' '}
                  câu ·{' '}
                  {activeMockRemaining > 0 ? (
                    <>
                      Còn lại{' '}
                      <strong className="font-mono">
                        {formatDurationSeconds(activeMockRemaining)}
                      </strong>
                    </>
                  ) : (
                    <strong className="es-text-warning">
                      Đã hết thời gian — vào bài để nộp và xem kết quả
                    </strong>
                  )}
                </p>
              </div>
              <Link
                to={routes.subjectMockAttempt(
                  activeMockAttempt.subjectId,
                  activeMockAttempt.attemptId,
                  { mode: 'take' },
                )}
                className="es-hs-btn es-hs-btn--primary"
              >
                <PlayCircle size={16} strokeWidth={2} aria-hidden="true" />
                <span>Tiếp tục thi thử</span>
              </Link>
            </div>
          )}

          {activePracticeSession && (
            <div className="es-resume-card">
              <div className="es-resume-card__info">
                <div className="es-resume-card__meta">
                  <span className="es-resume-card__tag es-resume-card__tag--practice">
                    <Clock size={13} strokeWidth={2} aria-hidden="true" />
                    Tiếp tục phiên học đang dang dở
                  </span>
                  <SubjectBadge
                    subjectId={activePracticeSession.subjectId}
                    variant="code"
                    size="sm"
                  />
                </div>
                <h2 className="es-resume-card__title">
                  {activePracticeSession.scopeLabel?.trim() ||
                    `Phiên luyện tập ${SUBJECT_REGISTRY[activePracticeSession.subjectId].courseCode}`}
                </h2>
                <p className="es-resume-card__sub">
                  Hàng đợi{' '}
                  <strong className="font-mono">
                    {activePracticeSession.questionIds.length}
                  </strong>{' '}
                  câu · Cập nhật {formatDateVi(new Date(activePracticeSession.updatedAt))}
                </p>
              </div>
              <Link
                to={routes.subjectPractice(activePracticeSession.subjectId, {
                  question: activePracticeSession.activeQuestionId ?? undefined,
                })}
                className="es-hs-btn es-hs-btn--secondary"
              >
                <span>Tiếp tục luyện tập</span>
                <ArrowRight size={15} strokeWidth={2} aria-hidden="true" />
              </Link>
            </div>
          )}
        </section>
      )}

      {/* 3 Subject Cards */}
      <section className="es-hs-section" aria-labelledby="hub-subjects-heading">
        <div className="es-hs-section__head">
          <div>
            <h2 id="hub-subjects-heading" className="es-hs-section__title">
              Chọn học phần ôn thi
            </h2>
            <p className="es-hs-section__desc">
              Tiến độ, sổ lỗi sai, đánh dấu, lộ trình và học liệu được cô lập hoàn toàn theo
              từng môn.
            </p>
          </div>
          {anyManifestError && (
            <button
              type="button"
              className="es-hs-btn es-hs-btn--ghost es-hs-btn--sm"
              onClick={retry}
            >
              <RefreshCw size={14} strokeWidth={2} aria-hidden="true" />
              <span>Tải lại thông tin môn</span>
            </button>
          )}
        </div>

        <div className="es-subject-grid">
          {SUBJECT_IDS.map((subjectId) => {
            const meta = SUBJECT_REGISTRY[subjectId];
            const manifest = manifests[subjectId];
            const manifestError = manifestErrors[subjectId];
            const stats = statsBySubject[subjectId];
            const savedDate = examDates[subjectId];
            const countdown = formatRelativeDaysUntil(savedDate);
            const isEditingDate = editingDateFor === subjectId;

            const totalLessons = manifest?.counts.lessons ?? 0;
            const lessonPctNum =
              totalLessons > 0
                ? Math.min(100, Math.round((stats.completedLessons / totalLessons) * 100))
                : 0;

            const latestAttempt = stats.latestSubmittedAttempt;
            const latestSnap = latestAttempt?.snapshot;

            const nonVerifiedCount = manifest
              ? manifest.counts.questions - manifest.counts.questionsByVerification.VERIFIED
              : 0;

            return (
              <article
                key={subjectId}
                className={`es-subject-card es-subject-card--${subjectId}`}
                data-subject-card={subjectId}
              >
                <div className="es-subject-card__stripe" aria-hidden="true" />

                <div className="es-subject-card__body">
                  {/* Top identity row */}
                  <div className="es-subject-card__top">
                    <span className="es-subject-card__code">
                      <span className="es-subject-card__dot" aria-hidden="true" />
                      {meta.courseCode}
                    </span>
                    <span className="es-subject-card__short">{meta.shortName}</span>
                  </div>

                  <div className="es-subject-card__titles">
                    <h3 className="es-subject-card__name-vi">{meta.nameVi}</h3>
                    <p className="es-subject-card__name-en">{meta.nameEn}</p>
                  </div>

                  {/* Pack question counts & VERIFIED badge */}
                  {manifestsLoading && !manifest && !manifestError ? (
                    <div className="es-subject-card__skeleton">
                      <LoadingSkeleton
                        variant="line"
                        lines={2}
                        label={`Đang tải thống kê môn ${meta.courseCode}`}
                      />
                    </div>
                  ) : manifest ? (
                    <div className="es-subject-card__bank-row">
                      <span className="es-pill es-pill--neutral">
                        <strong className="font-mono">{manifest.counts.questions}</strong> câu
                        hỏi
                      </span>
                      <span
                        className="es-pill es-pill--verified"
                        title="Số câu đã xác minh đáp án và đủ điều kiện chấm điểm tự động chính thức"
                      >
                        <CheckCircle2 size={12} strokeWidth={2.2} aria-hidden="true" />
                        <strong className="font-mono">
                          {manifest.counts.questionsByVerification.VERIFIED}
                        </strong>{' '}
                        đã xác minh
                      </span>
                      {nonVerifiedCount > 0 && (
                        <span
                          className="es-pill es-pill--muted"
                          title={`Tạm thời: ${manifest.counts.questionsByVerification.PROVISIONAL}, Mâu thuẫn: ${manifest.counts.questionsByVerification.CONFLICTING}, Chưa xác minh: ${manifest.counts.questionsByVerification.UNVERIFIED}`}
                        >
                          +{nonVerifiedCount} tham khảo/chờ
                        </span>
                      )}
                    </div>
                  ) : (
                    <div className="es-subject-card__pack-note" role="status">
                      <AlertCircle size={14} strokeWidth={1.9} aria-hidden="true" />
                      <span>Gói dữ liệu môn đang được biên soạn hoặc chưa tải được.</span>
                    </div>
                  )}

                  {/* 4 Real Local KPI cells */}
                  <dl className="es-subject-kpis">
                    <div className="es-subject-kpi">
                      <dt className="es-subject-kpi__label">Đã làm</dt>
                      <dd className="es-subject-kpi__val">{stats.attempted}</dd>
                    </div>
                    <div className="es-subject-kpi">
                      <dt className="es-subject-kpi__label">Đúng</dt>
                      <dd className="es-subject-kpi__val es-subject-kpi__val--ok">
                        {stats.correct}
                      </dd>
                    </div>
                    <div className="es-subject-kpi">
                      <dt className="es-subject-kpi__label">Sai</dt>
                      <dd className="es-subject-kpi__val es-subject-kpi__val--err">
                        {stats.wrong}
                      </dd>
                    </div>
                    <div className="es-subject-kpi">
                      <dt className="es-subject-kpi__label">
                        <Bookmark size={11} strokeWidth={2} aria-hidden="true" /> Lưu
                      </dt>
                      <dd className="es-subject-kpi__val">{stats.bookmarked}</dd>
                    </div>
                  </dl>

                  {/* Theory progress bar */}
                  <div className="es-progress-block">
                    <div className="es-progress-block__head">
                      <span className="es-progress-block__label">
                        <BookOpen size={13} strokeWidth={1.9} aria-hidden="true" />
                        Lý thuyết
                      </span>
                      <span className="es-progress-block__value font-mono">
                        {manifest
                          ? `${stats.completedLessons}/${totalLessons} bài (${formatPercent(stats.completedLessons, totalLessons)})`
                          : `${stats.completedLessons} bài`}
                      </span>
                    </div>
                    <div
                      className="es-progress-bar"
                      role="progressbar"
                      aria-label={`Tiến độ lý thuyết ${meta.courseCode}`}
                      aria-valuenow={lessonPctNum}
                      aria-valuemin={0}
                      aria-valuemax={100}
                    >
                      <div
                        className="es-progress-bar__fill"
                        style={{ width: `${lessonPctNum}%` }}
                      />
                    </div>
                  </div>

                  {/* Latest mock exam score */}
                  <div className="es-subject-meta-row">
                    <span className="es-subject-meta-row__label">
                      <Timer size={13} strokeWidth={1.9} aria-hidden="true" />
                      Thi thử gần nhất
                    </span>
                    <span className="es-subject-meta-row__val">
                      {latestAttempt && latestSnap ? (
                        latestSnap.officialAccuracyPercent !== null ? (
                          <>
                            <strong className="font-mono">
                              {Math.round(latestSnap.officialAccuracyPercent)}%
                            </strong>{' '}
                            <span className="es-muted">
                              ({latestSnap.verifiedCorrect}/{latestSnap.verifiedTotal} X/M)
                            </span>
                          </>
                        ) : (
                          <span className="es-muted">Đã nộp (chưa có câu X/M)</span>
                        )
                      ) : (
                        <span className="es-muted">Chưa thi thử</span>
                      )}
                    </span>
                  </div>

                  {/* Optional Inline Exam Date Setter (never invented!) */}
                  <div className="es-exam-date-row">
                    {isEditingDate ? (
                      <form
                        className="es-exam-date-form"
                        onSubmit={(event) => {
                          event.preventDefault();
                          void handleSaveExamDate(subjectId);
                        }}
                      >
                        <label
                          htmlFor={`exam-date-${subjectId}`}
                          className="sr-only"
                        >
                          Ngày thi cuối kỳ {meta.courseCode}
                        </label>
                        <input
                          id={`exam-date-${subjectId}`}
                          type="date"
                          className="es-input es-input--sm"
                          value={draftDate}
                          onChange={(event) => setDraftDate(event.target.value)}
                          autoFocus
                        />
                        <button
                          type="submit"
                          className="es-hs-btn es-hs-btn--primary es-hs-btn--xs"
                        >
                          Lưu
                        </button>
                        <button
                          type="button"
                          className="es-hs-btn es-hs-btn--ghost es-hs-btn--xs"
                          onClick={() => setEditingDateFor(null)}
                        >
                          Hủy
                        </button>
                      </form>
                    ) : savedDate && countdown ? (
                      <div className="es-exam-date-display">
                        <span className="es-exam-date-display__left">
                          <Calendar size={13} strokeWidth={1.9} aria-hidden="true" />
                          <span className="font-mono">{formatDateVi(savedDate)}</span>
                          <span
                            className={`es-countdown-chip${
                              countdown.isToday
                                ? ' es-countdown-chip--today'
                                : countdown.isPast
                                  ? ' es-countdown-chip--past'
                                  : ''
                            }`}
                          >
                            {countdown.label}
                          </span>
                        </span>
                        <span className="es-exam-date-display__actions">
                          <button
                            type="button"
                            className="es-link-btn"
                            onClick={() => openDateEditor(subjectId)}
                          >
                            Đổi
                          </button>
                          <button
                            type="button"
                            className="es-icon-clear-btn"
                            aria-label={`Xóa ngày thi ${meta.courseCode}`}
                            title="Xóa ngày thi"
                            onClick={() => {
                              void handleClearExamDate(subjectId);
                            }}
                          >
                            <X size={13} strokeWidth={2} aria-hidden="true" />
                          </button>
                        </span>
                      </div>
                    ) : (
                      <div className="es-exam-date-empty">
                        <span className="es-muted">
                          <Calendar size={13} strokeWidth={1.9} aria-hidden="true" /> Chưa đặt
                          ngày thi
                        </span>
                        <button
                          type="button"
                          className="es-link-btn"
                          onClick={() => openDateEditor(subjectId)}
                        >
                          Đặt ngày thi
                        </button>
                      </div>
                    )}
                  </div>
                </div>

                {/* Direct CTA Footer */}
                <footer className="es-subject-card__footer">
                  <Link
                    to={routes.subjectOverview(subjectId)}
                    className="es-hs-btn es-hs-btn--subject es-subject-card__cta"
                  >
                    <span>Vào học phần</span>
                    <ArrowRight size={15} strokeWidth={2} aria-hidden="true" />
                  </Link>
                  <div className="es-subject-card__quick">
                    <Link
                      to={routes.subjectPractice(subjectId)}
                      className="es-hs-btn es-hs-btn--ghost es-hs-btn--sm"
                    >
                      Luyện tập
                    </Link>
                    <Link
                      to={routes.subjectMock(subjectId)}
                      className="es-hs-btn es-hs-btn--ghost es-hs-btn--sm"
                    >
                      Thi thử
                    </Link>
                  </div>
                </footer>
              </article>
            );
          })}
        </div>
      </section>

      {/* Evidence-Based Study Recommendations (zero fake stats!) */}
      <section className="es-hs-section" aria-labelledby="hub-rec-heading">
        <div className="es-hs-section__head">
          <div>
            <h2 id="hub-rec-heading" className="es-hs-section__title">
              Gợi ý ôn tập từ dữ liệu thực tế
            </h2>
            <p className="es-hs-section__desc">
              Chỉ tổng hợp từ câu làm sai và tiến độ thật đã lưu trên trình duyệt của bạn.
            </p>
          </div>
        </div>

        {!statsLoaded ? (
          <LoadingSkeleton variant="card" lines={2} label="Đang đọc tiến độ cục bộ" />
        ) : allWeakChapters.length > 0 ? (
          <div className="es-rec-grid">
            {allWeakChapters.map((item) => (
              <div
                key={`${item.subjectId}:${item.chapterId}`}
                className="es-rec-card"
              >
                <div className="es-rec-card__head">
                  <SubjectBadge subjectId={item.subjectId} variant="code" size="sm" />
                  <span className="es-pill es-pill--error">
                    {item.unresolvedCount} câu sai chưa khắc phục
                  </span>
                </div>
                <h3 className="es-rec-card__title">
                  Ôn trọng tâm {item.chapterLabel}
                </h3>
                <p className="es-rec-card__desc">
                  Tổng <strong className="font-mono">{item.totalWrongHits}</strong> lượt chọn
                  sai ở chương này. Xem lại giải thích chi tiết và làm lại để chuyển sang đã
                  khắc phục.
                </p>
                <div className="es-rec-card__actions">
                  <Link
                    to={routes.subjectPractice(item.subjectId, {
                      chapter: item.chapterId,
                      filter: 'wrong',
                    })}
                    className="es-hs-btn es-hs-btn--secondary es-hs-btn--sm"
                  >
                    Luyện lại chương này
                  </Link>
                  <Link
                    to={routes.subjectMistakes(item.subjectId)}
                    className="es-hs-btn es-hs-btn--ghost es-hs-btn--sm"
                  >
                    Mở sổ lỗi sai
                  </Link>
                </div>
              </div>
            ))}
          </div>
        ) : totals.totalAttempted > 0 ? (
          <div className="es-starter-panel">
            <div className="es-starter-panel__icon" aria-hidden="true">
              <Sparkles size={20} strokeWidth={1.9} />
            </div>
            <div className="es-starter-panel__body">
              <h3 className="es-starter-panel__title">
                Chưa có lỗi sai tồn đọng trên {totals.totalAttempted} câu đã làm
              </h3>
              <p className="es-starter-panel__desc">
                {totals.totalSubmittedExams === 0
                  ? 'Bạn có thể thử một đề thi thử tính giờ (chỉ chấm câu đã xác minh) để kiểm tra tốc độ và phát hiện lỗ hổng kiến thức.'
                  : 'Tiếp tục mở rộng sang các chương chưa luyện hoặc ôn nhanh bằng Flashcard và Cheat Sheet.'}
              </p>
            </div>
          </div>
        ) : (
          <div className="es-starter-grid">
            <div className="es-starter-step">
              <span className="es-starter-step__num font-mono">01</span>
              <h3 className="es-starter-step__title">Đặt ngày thi (tùy chọn)</h3>
              <p className="es-starter-step__desc">
                Nhập ngày thi thật của từng môn ngay trên thẻ môn học hoặc trong Cài đặt để
                tạo lộ trình đếm ngược phù hợp.
              </p>
            </div>
            <div className="es-starter-step">
              <span className="es-starter-step__num font-mono">02</span>
              <h3 className="es-starter-step__title">Bắt đầu từ câu đã xác minh</h3>
              <p className="es-starter-step__desc">
                Chưa có lượt làm bài nào. Vào một học phần và luyện 10–15 câu{' '}
                <strong>Đã xác minh</strong> — hệ thống sẽ tự ghi nhận chủ đề yếu tại đây.
              </p>
            </div>
            <div className="es-starter-step">
              <span className="es-starter-step__num font-mono">03</span>
              <h3 className="es-starter-step__title">Đối chiếu học liệu gốc</h3>
              <p className="es-starter-step__desc">
                Mỗi câu hỏi đều gắn nguồn tài liệu và số trang. Câu mâu thuẫn hoặc chưa xác
                minh luôn được tách bạch, không trừ điểm tự động.
              </p>
              <Link to={routes.guide()} className="es-inline-link es-starter-step__link">
                <Compass size={13} strokeWidth={2} aria-hidden="true" />
                Tìm hiểu 4 mức xác minh
              </Link>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
