import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowLeft,
  ArrowUpRight,
  BarChart3,
  Bookmark,
  BookOpen,
  CheckCircle2,
  ExternalLink,
  FileCheck2,
  Layers,
  Minus,
  Play,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Target,
  Timer,
  TrendingUp,
  XCircle,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { computeSubjectAnalytics } from '@/core/engine/analytics';
import { summarizeFlashcardsByChapter } from '@/core/engine/flashcards';
import {
  SUBJECT_REGISTRY,
  type BookmarkRecord,
  type ExamAttemptRecord,
  type FlashcardProgressRecord,
  type LessonProgressRecord,
  type MistakeRecord,
  type PracticeSessionRecord,
  type QuestionProgressRecord,
  type QuestionSourceType,
  type SubjectId,
  type SubjectPack,
  type VerificationStatus,
} from '@/core/types';
import {
  formatDateVi,
  formatDurationSeconds,
  formatPercent,
} from '@/core/utils/format';
import { VERIFICATION_LABELS, stripSubjectPrefix } from '@/core/utils/studentText';
import { db } from '@/storage/db';
import '../library-notes.css';
import '@/features/overview/overview-v11.css';

interface LoadedSubjectDexieData {
  questionProgress: QuestionProgressRecord[];
  lessonProgress: LessonProgressRecord[];
  flashcardProgress: FlashcardProgressRecord[];
  bookmarks: BookmarkRecord[];
  mistakes: MistakeRecord[];
  practiceSessions: PracticeSessionRecord[];
  examAttempts: ExamAttemptRecord[];
}

function createEmptyDexieData(): LoadedSubjectDexieData {
  return {
    questionProgress: [],
    lessonProgress: [],
    flashcardProgress: [],
    bookmarks: [],
    mistakes: [],
    practiceSessions: [],
    examAttempts: [],
  };
}

const VERIFICATION_SERIES: readonly {
  key: VerificationStatus;
  label: string;
  segClass: string;
  dotClass: string;
}[] = [
  {
    key: 'VERIFIED',
    label: VERIFICATION_LABELS.VERIFIED,
    segClass: 'ln-stacked-seg--verified',
    dotClass: 'ln-legend-dot--verified',
  },
  {
    key: 'PROVISIONAL',
    label: VERIFICATION_LABELS.PROVISIONAL,
    segClass: 'ln-stacked-seg--provisional',
    dotClass: 'ln-legend-dot--provisional',
  },
  {
    key: 'CONFLICTING',
    label: VERIFICATION_LABELS.CONFLICTING,
    segClass: 'ln-stacked-seg--conflicting',
    dotClass: 'ln-legend-dot--conflicting',
  },
  {
    key: 'UNVERIFIED',
    label: VERIFICATION_LABELS.UNVERIFIED,
    segClass: 'ln-stacked-seg--unverified',
    dotClass: 'ln-legend-dot--unverified',
  },
];

const SOURCE_SERIES: readonly {
  key: QuestionSourceType;
  label: string;
  fillClass: string;
}[] = [
  { key: 'ORIGINAL_FINAL_EXAM', label: 'Đề thi thật', fillClass: '' },
  { key: 'ORIGINAL_QUIZ', label: 'Quiz LMS', fillClass: 'ln-bar-fill--info' },
  {
    key: 'ORIGINAL_OTHER_SOURCE',
    label: 'Tài liệu gốc',
    fillClass: 'ln-bar-fill--infra',
  },
  {
    key: 'ADAPTED_SOURCE',
    label: 'Chuyển thể',
    fillClass: 'ln-bar-fill--warning',
  },
  {
    key: 'GENERATED_PRACTICE',
    label: 'Tự biên soạn',
    fillClass: 'ln-bar-fill--neutral',
  },
];

const EXAM_MODE_LABELS: Record<ExamAttemptRecord['mode'], string> = {
  original_exam: 'Theo đề gốc',
  blueprint: 'Theo ma trận chuẩn',
  custom: 'Tổng hợp tùy chỉnh',
};

const VERIFIED_LOWER = VERIFICATION_LABELS.VERIFIED.toLowerCase();
const PROVISIONAL_LOWER = VERIFICATION_LABELS.PROVISIONAL.toLowerCase();
const CONFLICTING_LOWER = VERIFICATION_LABELS.CONFLICTING.toLowerCase();
const UNVERIFIED_LOWER = VERIFICATION_LABELS.UNVERIFIED.toLowerCase();

function computeSimulatedTen(
  correct: number,
  total: number,
): string | null {
  if (total <= 0 || !Number.isFinite(correct) || !Number.isFinite(total)) {
    return null;
  }
  const score = (correct / total) * 10;
  return score.toFixed(2);
}

function formatShortDayMonth(ms: number): string {
  const d = new Date(ms);
  if (Number.isNaN(d.getTime())) return '--/--';
  const dd = String(d.getDate()).padStart(2, '0');
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  return `${dd}/${mm}`;
}

function getAccuracyFillClass(pct: number | null): string {
  if (pct === null) return 'ln-bar-fill--neutral';
  if (pct >= 80) return 'ln-bar-fill--success';
  if (pct >= 55) return 'ln-bar-fill--warning';
  return 'ln-bar-fill--error';
}

function getTrendBarClass(pct: number | null): string {
  if (pct === null) return '';
  if (pct >= 80) return 'ln-trend-col__bar--high';
  if (pct >= 55) return 'ln-trend-col__bar--mid';
  return 'ln-trend-col__bar--low';
}

export interface StatsPageProps {
  subjectId?: SubjectId;
  pack?: SubjectPack | null;
}

export function StatsPage({
  subjectId: injectedSubjectId,
  pack: injectedPack,
}: StatsPageProps = {}) {
  const params = useParams<{ subjectId: string }>();
  const { dataVersion } = useApp();

  const subjectId = injectedSubjectId ?? parseSubjectId(params.subjectId);
  const packResult = useSubjectPack(subjectId, {
    enabled: injectedPack === undefined,
  });
  const pack = injectedPack !== undefined ? injectedPack : packResult.pack;
  const packLoading = injectedPack !== undefined ? false : packResult.loading;
  const packError = injectedPack !== undefined ? null : packResult.error;

  const loadTokenRef = useRef(0);
  const [dexieData, setDexieData] = useState<LoadedSubjectDexieData>(
    createEmptyDexieData,
  );
  const [dexieLoading, setDexieLoading] = useState(true);

  // Strict subject isolation: clear stale data immediately when switching subjects
  useEffect(() => {
    setDexieData(createEmptyDexieData());
    setDexieLoading(Boolean(subjectId));
  }, [subjectId]);

  const loadStatsData = useCallback(async () => {
    loadTokenRef.current += 1;
    const token = loadTokenRef.current;

    if (!subjectId) {
      setDexieData(createEmptyDexieData());
      setDexieLoading(false);
      return;
    }

    setDexieLoading(true);
    try {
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

      if (loadTokenRef.current !== token) return;

      setDexieData({
        questionProgress: questionProgress.filter((r) => r.subjectId === subjectId),
        lessonProgress: lessonProgress.filter((r) => r.subjectId === subjectId),
        flashcardProgress: flashcardProgress.filter((r) => r.subjectId === subjectId),
        bookmarks: bookmarks.filter((r) => r.subjectId === subjectId),
        mistakes: mistakes.filter((r) => r.subjectId === subjectId),
        practiceSessions: practiceSessions.filter((r) => r.subjectId === subjectId),
        examAttempts: examAttempts.filter((r) => r.subjectId === subjectId),
      });
    } catch {
      if (loadTokenRef.current !== token) return;
      setDexieData(createEmptyDexieData());
    } finally {
      if (loadTokenRef.current === token) {
        setDexieLoading(false);
      }
    }
  }, [subjectId]);

  useEffect(() => {
    void loadStatsData();
  }, [loadStatsData, dataVersion]);

  const analytics = useMemo(() => {
    if (!pack || !subjectId) return null;
    return computeSubjectAnalytics({
      subjectId,
      chapters: pack.chapters,
      lessons: pack.lessons,
      questions: pack.questions,
      flashcards: pack.flashcards,
      questionProgress: dexieData.questionProgress,
      lessonProgress: dexieData.lessonProgress,
      flashcardProgress: dexieData.flashcardProgress,
      bookmarks: dexieData.bookmarks,
      mistakes: dexieData.mistakes,
      practiceSessions: dexieData.practiceSessions,
      examAttempts: dexieData.examAttempts,
    });
  }, [pack, subjectId, dexieData]);

  const flashcardSummary = useMemo(() => {
    if (!pack || !subjectId) return null;
    const scopedCards = pack.flashcards.filter((f) => f.subjectId === subjectId);
    const scopedChapters = pack.chapters.filter((c) => c.subjectId === subjectId);
    return summarizeFlashcardsByChapter(
      scopedCards,
      scopedChapters,
      dexieData.flashcardProgress,
    );
  }, [pack, subjectId, dexieData.flashcardProgress]);

  const chapterCodeById = useMemo(() => {
    const map = new Map<string, string>();
    if (pack && subjectId) {
      for (const ch of pack.chapters) {
        if (ch.subjectId === subjectId && ch.code) {
          map.set(ch.id, ch.code);
        }
      }
    }
    return map;
  }, [pack, subjectId]);

  const weakestChapter = useMemo(() => {
    if (!analytics) return null;
    const candidates = analytics.chapterAccuracy.filter(
      (row) =>
        row.unresolvedMistakes > 0 ||
        (row.accuracyPercent !== null && row.accuracyPercent < 80),
    );
    if (candidates.length === 0) return null;
    const sorted = candidates.slice().sort((a, b) => {
      const aAcc = a.accuracyPercent ?? 101;
      const bAcc = b.accuracyPercent ?? 101;
      if (aAcc !== bAcc) return aAcc - bAcc;
      if (b.unresolvedMistakes !== a.unresolvedMistakes) {
        return b.unresolvedMistakes - a.unresolvedMistakes;
      }
      return a.order - b.order;
    });
    return sorted[0] ?? null;
  }, [analytics]);

  // Chronological closed mock exam attempts with delta vs previous attempt
  const mockHistory = useMemo(() => {
    if (!subjectId) return [];
    const closed = dexieData.examAttempts
      .filter(
        (a) =>
          a.subjectId === subjectId &&
          (a.status === 'submitted' || a.status === 'expired'),
      )
      .slice()
      .sort(
        (a, b) =>
          (a.submittedAt ?? a.updatedAt) - (b.submittedAt ?? b.updatedAt),
      );

    return closed.map((attempt, index) => {
      const snap = attempt.snapshot;
      const verifiedCorrect = snap?.verifiedCorrect ?? 0;
      const verifiedTotal = snap?.verifiedTotal ?? 0;
      const verifiedPct =
        snap?.officialAccuracyPercent !== undefined
          ? snap.officialAccuracyPercent
          : verifiedTotal > 0
            ? Math.round((verifiedCorrect / verifiedTotal) * 1000) / 10
            : null;
      const prev = index > 0 ? closed[index - 1] : undefined;
      const prevSnap = prev?.snapshot;
      const prevPct =
        prevSnap?.officialAccuracyPercent !== undefined
          ? prevSnap.officialAccuracyPercent
          : prevSnap && prevSnap.verifiedTotal > 0
            ? Math.round(
                (prevSnap.verifiedCorrect / prevSnap.verifiedTotal) * 1000,
              ) / 10
            : null;

      const deltaPct =
        verifiedPct !== null && prevPct !== null
          ? Math.round((verifiedPct - prevPct) * 10) / 10
          : null;

      const submittedAt = attempt.submittedAt ?? attempt.updatedAt;
      const elapsedSeconds =
        snap?.elapsedSeconds ??
        Math.max(0, Math.round((submittedAt - attempt.startedAt) / 1000));

      return {
        index: index + 1,
        attempt,
        submittedAt,
        verifiedCorrect,
        verifiedTotal,
        verifiedPct,
        simulatedTen: computeSimulatedTen(verifiedCorrect, verifiedTotal),
        deltaPct,
        elapsedSeconds,
        ungradedCount:
          (snap?.conflictingCount ?? 0) + (snap?.unverifiedCount ?? 0),
      };
    });
  }, [subjectId, dexieData.examAttempts]);

  if (!subjectId) {
    return (
      <div className="ln-page ov-stats-page">
        <EmptyState
          title="Không tìm thấy học phần"
          description="Vui lòng chọn môn học hợp lệ từ trang chủ."
          action={
            <Link to={routes.home()} className="ln-btn ln-btn--primary">
              Về trang chủ
            </Link>
          }
        />
      </div>
    );
  }

  const subjectMeta = SUBJECT_REGISTRY[subjectId];

  if (packLoading || dexieLoading) {
    return (
      <div className="ln-page ov-stats-page">
        <LoadingSkeleton variant="heading" width="48%" />
        <div className="ln-kpi-grid ov-stats-kpi-grid">
          <LoadingSkeleton variant="card" lines={2} />
          <LoadingSkeleton variant="card" lines={2} />
          <LoadingSkeleton variant="card" lines={2} />
          <LoadingSkeleton variant="card" lines={2} />
        </div>
        <LoadingSkeleton variant="card" lines={5} />
      </div>
    );
  }

  if (packError || !pack || !analytics || !flashcardSummary) {
    return (
      <div className="ln-page ov-stats-page">
        <EmptyState
          icon={<AlertTriangle size={28} />}
          title="Không thể tải dữ liệu thống kê"
          description={packError ?? 'Dữ liệu học phần chưa sẵn sàng.'}
          action={
            <button
              type="button"
              className="ln-btn ln-btn--primary"
              onClick={packResult.retry}
            >
              <RefreshCw size={15} aria-hidden="true" />
              <span>Thử lại</span>
            </button>
          }
        />
      </div>
    );
  }

  const verifiedCount = analytics.byVerification.VERIFIED;
  const totalQ = analytics.totalQuestions;
  const latestMock = analytics.latestMockExam;
  const latestMockTen = latestMock
    ? computeSimulatedTen(latestMock.verifiedCorrect, latestMock.verifiedTotal)
    : null;
  const mockHistoryNewestFirst = mockHistory.slice().reverse();

  return (
    <div className="ln-page ov-stats-page">
      <Link to={routes.subjectOverview(subjectId)} className="ov-back-link">
        <ArrowLeft size={15} strokeWidth={1.9} className="ov-shrink-0" aria-hidden="true" />
        <span>Tổng quan</span>
      </Link>

      {/* Header */}
      <header className="ln-header">
        <div className="ln-header__main">
          <div className="ln-header__eyebrow">
            <span className={`ov-dot ov-dot--${subjectId}`} aria-hidden="true" />
            <span className="ov-course-code">{subjectMeta.courseCode}</span>
          </div>
          <h1 className="ln-header__title">
            Thống kê chi tiết
          </h1>
          <p className="ln-header__desc">
            Tiến độ ôn tập, hiệu suất theo chương và lịch sử thi thử của môn{' '}
            <strong>{subjectMeta.nameVi}</strong>.
          </p>
        </div>
        <div className="ln-header__actions">
          <Link
            to={routes.subjectPractice(subjectId)}
            className="ln-btn ln-btn--primary"
          >
            <Play size={15} aria-hidden="true" />
            <span>Luyện trắc nghiệm</span>
          </Link>
          <Link to={routes.subjectMock(subjectId)} className="ln-btn">
            <Timer size={15} aria-hidden="true" />
            <span>Thi thử</span>
          </Link>
        </div>
      </header>

      {/* Starter notice when no activity yet */}
      {!analytics.hasAnyActivity && (
        <div className="ln-banner ln-banner--accent" role="status">
          <div className="ln-banner__body">
            <Sparkles size={18} className="ln-banner__icon" aria-hidden="true" />
            <div className="ln-banner__text">
              <span className="ln-banner__title">
                Bạn chưa có lượt luyện tập nào cho {subjectMeta.courseCode}
              </span>
              <span>
                Độ chính xác, hiệu suất theo chương và biểu đồ thi thử sẽ tự động cập nhật ngay khi
                bạn bắt đầu làm bài, hoàn thành lý thuyết hoặc ôn Flashcard.
              </span>
            </div>
          </div>
          <div className="ln-banner__actions">
            <Link
              to={routes.subjectRoadmap(subjectId)}
              className="ln-btn ln-btn--sm"
            >
              <span>Xem lộ trình</span>
            </Link>
            <Link
              to={routes.subjectKnowledge(subjectId)}
              className="ln-btn ln-btn--primary ln-btn--sm"
            >
              <span>Học lý thuyết</span>
            </Link>
          </div>
        </div>
      )}

      {/* Single concise focus link for the weakest chapter when present */}
      {weakestChapter && (
        <p className="ov-weak-note">
          Chương cần ưu tiên ôn lại:{' '}
          <span className="ov-weak-note__title">
            {chapterCodeById.get(weakestChapter.chapterId) ??
              `Chương ${weakestChapter.order}`}{' '}
            · {weakestChapter.title}
          </span>{' '}
          (
          {[
            weakestChapter.accuracyPercent !== null
              ? `đúng ${weakestChapter.accuracyPercent.toFixed(0)}%`
              : null,
            weakestChapter.unresolvedMistakes > 0
              ? `${weakestChapter.unresolvedMistakes} lỗi chưa khắc phục`
              : null,
          ]
            .filter(Boolean)
            .join(', ')}
          ).{' '}
          <Link
            to={routes.subjectPractice(subjectId, { chapter: weakestChapter.chapterId })}
            className="ov-weak-note__link"
          >
            Luyện chương này
          </Link>
        </p>
      )}

      {/* Balanced 4x2 Summary KPI Grid */}
      <section className="ln-kpi-grid ov-stats-kpi-grid" aria-label="Chỉ số tổng quan học phần">
        <div className="ln-kpi ln-kpi--accent">
          <span className="ln-kpi__label">
            <FileCheck2 size={14} className="ov-shrink-0" aria-hidden="true" />
            Ngân hàng câu hỏi
          </span>
          <span className="ln-kpi__value">{totalQ}</span>
          <span className="ln-kpi__sub">
            {verifiedCount} {VERIFIED_LOWER} ({formatPercent(verifiedCount, totalQ)})
          </span>
        </div>

        <div className="ln-kpi">
          <span className="ln-kpi__label">
            <Target size={14} className="ov-shrink-0" aria-hidden="true" />
            Đã luyện tập
          </span>
          <span className="ln-kpi__value">
            {analytics.attemptedQuestions}
            <span className="ov-stats-kpi-total">/{totalQ}</span>
          </span>
          <span className="ln-kpi__sub">
            Độ phủ {formatPercent(analytics.attemptedQuestions, totalQ)} ngân hàng
          </span>
        </div>

        <div
          className={`ln-kpi ${
            analytics.accuracyPercent === null
              ? ''
              : analytics.accuracyPercent >= 80
                ? 'ln-kpi--success'
                : analytics.accuracyPercent >= 55
                  ? 'ln-kpi--warning'
                  : 'ln-kpi--error'
          }`}
        >
          <span className="ln-kpi__label">
            <CheckCircle2 size={14} className="ov-shrink-0" aria-hidden="true" />
            Độ chính xác
          </span>
          <span className="ln-kpi__value">
            {analytics.accuracyPercent !== null
              ? `${analytics.accuracyPercent.toFixed(1)}%`
              : '—'}
          </span>
          <span className="ln-kpi__sub">
            {analytics.verifiedAttempted > 0
              ? `${analytics.verifiedCorrect} đúng · ${analytics.verifiedWrong} sai (${VERIFIED_LOWER})`
              : `Chưa có câu ${VERIFIED_LOWER}`}
          </span>
        </div>

        <div className={`ln-kpi ${analytics.unresolvedMistakeCount > 0 ? 'ln-kpi--error' : ''}`}>
          <span className="ln-kpi__label">
            <XCircle size={14} className="ov-shrink-0" aria-hidden="true" />
            Lỗi chưa khắc phục
          </span>
          <span className="ln-kpi__value">{analytics.unresolvedMistakeCount}</span>
          <span className="ln-kpi__sub">
            {analytics.resolvedMistakeCount} câu đã khắc phục
          </span>
        </div>

        <div className="ln-kpi">
          <span className="ln-kpi__label">
            <Bookmark size={14} className="ov-shrink-0" aria-hidden="true" />
            Câu đã đánh dấu
          </span>
          <span className="ln-kpi__value">{analytics.bookmarkedCount}</span>
          <span className="ln-kpi__sub">Quản lý riêng với sổ lỗi</span>
        </div>

        <div className="ln-kpi">
          <span className="ln-kpi__label">
            <BookOpen size={14} className="ov-shrink-0" aria-hidden="true" />
            Lý thuyết hoàn thành
          </span>
          <span className="ln-kpi__value">
            {analytics.lessonProgressPercent.toFixed(0)}%
          </span>
          <span className="ln-kpi__sub">
            {analytics.lessonsCompleted}/{analytics.lessonsTotal} bài học
          </span>
        </div>

        <div className="ln-kpi">
          <span className="ln-kpi__label">
            <Layers size={14} className="ov-shrink-0" aria-hidden="true" />
            Flashcard thành thạo
          </span>
          <span className="ln-kpi__value">
            {flashcardSummary.masteryPercent.toFixed(0)}%
          </span>
          <span className="ln-kpi__sub">
            {flashcardSummary.masteredCount}/{flashcardSummary.total} thẻ ·{' '}
            {flashcardSummary.dueCount} cần ôn
          </span>
        </div>

        <div className="ln-kpi ln-kpi--accent">
          <span className="ln-kpi__label">
            <TrendingUp size={14} className="ov-shrink-0" aria-hidden="true" />
            Thi thử gần nhất
          </span>
          <span className="ln-kpi__value">
            {latestMock?.officialAccuracyPercent !== null &&
            latestMock?.officialAccuracyPercent !== undefined
              ? `${latestMock.officialAccuracyPercent.toFixed(1)}%`
              : '—'}
          </span>
          <span className="ln-kpi__sub">
            {latestMock
              ? `${latestMockTen !== null ? `${latestMockTen}/10 mô phỏng · ` : ''}${analytics.completedExamCount} lần đã nộp`
              : 'Chưa có bài thi thử nào'}
          </span>
        </div>
      </section>

      {/* Bank Composition: Verification Status + Source Breakdown */}
      <div className="ln-two-col">
        <section className="ln-section" aria-labelledby="stats-verify-heading">
          <div className="ln-section__head">
            <h2 id="stats-verify-heading" className="ln-section__title">
              <ShieldCheck size={18} aria-hidden="true" />
              <span>Trạng thái xác minh đáp án</span>
            </h2>
            <span className="ln-section__sub ln-num">{totalQ} câu</span>
          </div>

          <div
            className="ln-stacked-bar"
            role="img"
            aria-label={`Phân bố xác minh: ${analytics.byVerification.VERIFIED} ${VERIFIED_LOWER}, ${analytics.byVerification.PROVISIONAL} ${PROVISIONAL_LOWER}, ${analytics.byVerification.CONFLICTING} ${CONFLICTING_LOWER}, ${analytics.byVerification.UNVERIFIED} ${UNVERIFIED_LOWER}`}
          >
            {VERIFICATION_SERIES.map((item) => {
              const count = analytics.byVerification[item.key];
              if (count <= 0 || totalQ <= 0) return null;
              const widthPct = (count / totalQ) * 100;
              return (
                <div
                  key={item.key}
                  className={`ln-stacked-seg ${item.segClass}`}
                  style={{ width: `${widthPct}%` }}
                  title={`${item.label}: ${count} câu (${formatPercent(count, totalQ, 1)})`}
                />
              );
            })}
          </div>

          <div className="ln-legend ov-stats-legend">
            {VERIFICATION_SERIES.map((item) => {
              const count = analytics.byVerification[item.key];
              return (
                <div key={item.key} className="ln-legend-item">
                  <span className="ln-legend-item__left">
                    <span className={`ln-legend-dot ${item.dotClass}`} />
                    <span>{item.label}</span>
                  </span>
                  <span className="ln-legend-item__val">
                    {count} ({formatPercent(count, totalQ)})
                  </span>
                </div>
              );
            })}
          </div>

          <p className="ln-muted">
            Chỉ câu <strong>{VERIFICATION_LABELS.VERIFIED}</strong> được tính vào điểm chấm tự động
            chính thức. Câu <strong>{VERIFICATION_LABELS.CONFLICTING}</strong> và{' '}
            <strong>{VERIFICATION_LABELS.UNVERIFIED}</strong> không bao giờ bị trừ điểm.
          </p>
        </section>

        <section className="ln-section" aria-labelledby="stats-source-heading">
          <div className="ln-section__head">
            <h2 id="stats-source-heading" className="ln-section__title">
              <BarChart3 size={18} aria-hidden="true" />
              <span>Phân bố nguồn câu hỏi</span>
            </h2>
            <span className="ln-section__sub ln-num">{totalQ} câu</span>
          </div>

          <div className="ln-bar-list">
            {SOURCE_SERIES.map((src) => {
              const count = analytics.bySourceType[src.key];
              const pct = totalQ > 0 ? (count / totalQ) * 100 : 0;
              return (
                <div key={src.key} className="ln-bar-row">
                  <div className="ln-bar-row__top">
                    <span className="ln-bar-row__label">{src.label}</span>
                    <span className="ln-bar-row__val">
                      {count} câu ({formatPercent(count, totalQ, 1)})
                    </span>
                  </div>
                  <div className="ln-bar-track">
                    <div
                      className={`ln-bar-fill ${src.fillClass}`}
                      style={{ width: `${count > 0 ? Math.max(2, pct) : 0}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      </div>

      {/* Chapter Performance Table & CSS Bar Chart */}
      <section className="ln-section" aria-labelledby="stats-chapters-heading">
        <div className="ln-section__head">
          <h2 id="stats-chapters-heading" className="ln-section__title">
            <Target size={18} aria-hidden="true" />
            <span>Hiệu suất theo chương</span>
          </h2>
          <span className="ln-section__sub">
            {analytics.chapterAccuracy.length} chương · tính trên câu {VERIFIED_LOWER}
          </span>
        </div>

        {analytics.chapterAccuracy.length === 0 ? (
          <EmptyState
            compact
            title="Chưa có dữ liệu chương"
            description="Học phần chưa có chương nào được thiết lập."
          />
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Chương</th>
                  <th>Tổng câu</th>
                  <th>{VERIFICATION_LABELS.VERIFIED}</th>
                  <th>Đã làm</th>
                  <th>Đúng</th>
                  <th>Sai</th>
                  <th>Độ chính xác</th>
                  <th>Lỗi chưa xong</th>
                  <th>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {analytics.chapterAccuracy.map((row) => {
                  const code = chapterCodeById.get(row.chapterId);
                  return (
                    <tr key={row.chapterId}>
                      <td className="ln-ch-title-cell">
                        <span className="ln-ch-title-cell__code">
                          {code ?? `Ch.${String(row.order).padStart(2, '0')}`}
                        </span>
                        <span className="ln-ch-title-cell__name">{row.title}</span>
                      </td>
                      <td className="ln-num">{row.totalQuestions}</td>
                      <td className="ln-num">{row.verifiedQuestions}</td>
                      <td className="ln-num">
                        {row.attemptedQuestions}/{row.totalQuestions}
                      </td>
                      <td className="ln-num">{row.verifiedCorrectLatest}</td>
                      <td className="ln-num">{row.verifiedWrongLatest}</td>
                      <td>
                        <div className="ln-acc-cell">
                          <div className="ln-bar-track">
                            <div
                              className={`ln-bar-fill ${getAccuracyFillClass(row.accuracyPercent)}`}
                              style={{
                                width: `${
                                  row.accuracyPercent !== null
                                    ? Math.max(row.accuracyPercent > 0 ? 3 : 0, row.accuracyPercent)
                                    : 0
                                }%`,
                              }}
                            />
                          </div>
                          <span className="ln-num">
                            {row.accuracyPercent !== null
                              ? `${row.accuracyPercent.toFixed(0)}%`
                              : '—'}
                          </span>
                        </div>
                      </td>
                      <td className="ln-num">
                        {row.unresolvedMistakes > 0 ? (
                          <span className="ln-chip ln-chip--error ln-num">
                            {row.unresolvedMistakes}
                          </span>
                        ) : (
                          '0'
                        )}
                      </td>
                      <td>
                        <Link
                          to={routes.subjectPractice(subjectId, {
                            chapter: row.chapterId,
                          })}
                          className="ln-btn ln-btn--tint ln-btn--sm"
                        >
                          Luyện chương
                        </Link>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Mock Exam History Progress */}
      <section className="ln-section" aria-labelledby="stats-mock-heading">
        <div className="ln-section__head">
          <h2 id="stats-mock-heading" className="ln-section__title">
            <TrendingUp size={18} aria-hidden="true" />
            <span>Tiến trình lịch sử thi thử</span>
          </h2>
          <span className="ln-section__sub">
            {mockHistory.length} bài thi đã hoàn thành
          </span>
        </div>

        {mockHistory.length === 0 ? (
          <EmptyState
            compact
            icon={<Timer size={24} />}
            title="Chưa có bài thi thử nào được nộp"
            description={`Thực hiện một bài thi thử tính giờ cho môn ${subjectMeta.courseCode} để theo dõi kết quả câu ${VERIFIED_LOWER} và điểm thang 10 mô phỏng qua từng lần.`}
            action={
              <Link
                to={routes.subjectMock(subjectId)}
                className="ln-btn ln-btn--primary ln-btn--sm"
              >
                Tạo bài thi thử đầu tiên
              </Link>
            }
          />
        ) : (
          <div className="ln-trend-wrap">
            <p className="ln-muted">
              Biểu đồ theo thứ tự thời gian (từ cũ đến mới). Thang điểm 10 là{' '}
              <strong>điểm mô phỏng</strong> tính riêng trên các câu {VERIFIED_LOWER}, không thay
              thế quy chế chấm điểm chính thức của giảng viên.
            </p>

            <div
              className="ln-trend-chart"
              role="img"
              aria-label={`Biểu đồ điểm câu ${VERIFIED_LOWER} của ${mockHistory.length} lần thi thử`}
            >
              {mockHistory.map((item) => {
                const heightPct =
                  item.verifiedPct !== null
                    ? Math.max(4, Math.min(100, item.verifiedPct))
                    : 4;
                const cleanTitle = stripSubjectPrefix(item.attempt.title, subjectId);
                return (
                  <div
                    key={item.attempt.attemptId}
                    className="ln-trend-col"
                    title={`Lần #${item.index} (${formatDateVi(new Date(item.submittedAt))}) · ${cleanTitle}: ${
                      item.verifiedPct !== null
                        ? `${item.verifiedPct.toFixed(1)}% (${item.simulatedTen ?? '—'}/10 mô phỏng)`
                        : `Không có câu ${VERIFIED_LOWER}`
                    }`}
                  >
                    <span className="ln-trend-col__pct">
                      {item.verifiedPct !== null
                        ? `${Math.round(item.verifiedPct)}%`
                        : '—'}
                    </span>
                    <div className="ln-trend-col__bar-area">
                      <div
                        className={`ln-trend-col__bar ${getTrendBarClass(item.verifiedPct)}`}
                        style={{ height: `${heightPct}%` }}
                      />
                    </div>
                    <span className="ln-trend-col__date">
                      #{item.index} · {formatShortDayMonth(item.submittedAt)}
                    </span>
                  </div>
                );
              })}
            </div>

            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Lần</th>
                    <th>Ngày nộp</th>
                    <th>Đề / Chế độ</th>
                    <th>{VERIFICATION_LABELS.VERIFIED}</th>
                    <th>Tỷ lệ %</th>
                    <th>Thang 10 (mô phỏng)</th>
                    <th>Biến động</th>
                    <th>Thời gian</th>
                    <th>Xem lại</th>
                  </tr>
                </thead>
                <tbody>
                  {mockHistoryNewestFirst.map((item) => (
                    <tr key={item.attempt.attemptId}>
                      <td className="ln-num">#{item.index}</td>
                      <td className="ln-num">
                        {formatDateVi(new Date(item.submittedAt))}
                      </td>
                      <td className="ln-ch-title-cell">
                        <div className="ln-ch-title-cell__name">
                          {stripSubjectPrefix(item.attempt.title, subjectId)}
                        </div>
                        <div className="ln-muted">
                          {EXAM_MODE_LABELS[item.attempt.mode]}
                          {item.attempt.status === 'expired' ? ' · Hết giờ' : ''}
                          {item.ungradedCount > 0
                            ? ` · ${item.ungradedCount} câu chưa chấm`
                            : ''}
                        </div>
                      </td>
                      <td className="ln-num">
                        {item.verifiedCorrect}/{item.verifiedTotal}
                      </td>
                      <td className="ln-num">
                        {item.verifiedPct !== null
                          ? `${item.verifiedPct.toFixed(1)}%`
                          : '—'}
                      </td>
                      <td className="ln-num">
                        {item.simulatedTen !== null ? `${item.simulatedTen}/10` : '—'}
                      </td>
                      <td>
                        {item.deltaPct === null ? (
                          <span className="ln-muted">Lần đầu</span>
                        ) : item.deltaPct > 0 ? (
                          <span className="ln-delta ln-delta--up">
                            <ArrowUpRight size={12} aria-hidden="true" />
                            +{item.deltaPct.toFixed(1)}%
                          </span>
                        ) : item.deltaPct < 0 ? (
                          <span className="ln-delta ln-delta--down">
                            <ArrowDownRight size={12} aria-hidden="true" />
                            {item.deltaPct.toFixed(1)}%
                          </span>
                        ) : (
                          <span className="ln-delta ln-delta--flat">
                            <Minus size={11} aria-hidden="true" />
                            0.0%
                          </span>
                        )}
                      </td>
                      <td className="ln-num">
                        {formatDurationSeconds(item.elapsedSeconds)}
                      </td>
                      <td>
                        <Link
                          to={routes.subjectMockAttempt(
                            subjectId,
                            item.attempt.attemptId,
                            { mode: 'review' },
                          )}
                          className="ln-btn ln-btn--sm"
                        >
                          <ExternalLink size={12} aria-hidden="true" />
                          <span>Xem lại</span>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>

      {/* Theory Completion & Flashcard Mastery Bars */}
      <div className="ln-two-col">
        <section className="ln-section" aria-labelledby="stats-theory-heading">
          <div className="ln-section__head">
            <h2 id="stats-theory-heading" className="ln-section__title">
              <BookOpen size={18} aria-hidden="true" />
              <span>Tiến độ lý thuyết</span>
            </h2>
            <Link
              to={routes.subjectKnowledge(subjectId)}
              className="ln-btn ln-btn--ghost ln-btn--sm"
            >
              <span>Mở lý thuyết</span>
            </Link>
          </div>

          <div className="ln-bar-row">
            <div className="ln-bar-row__top">
              <span className="ln-bar-row__label">Tổng thể học phần</span>
              <span className="ln-bar-row__val">
                {analytics.lessonsCompleted}/{analytics.lessonsTotal} bài (
                {analytics.lessonProgressPercent.toFixed(1)}%)
              </span>
            </div>
            <div className="ln-bar-track">
              <div
                className="ln-bar-fill ln-bar-fill--success"
                style={{
                  width: `${
                    analytics.lessonsCompleted > 0
                      ? Math.max(2, analytics.lessonProgressPercent)
                      : 0
                  }%`,
                }}
              />
            </div>
          </div>

          {analytics.chapterAccuracy.length > 0 && (
            <div className="ln-bar-list">
              {analytics.chapterAccuracy.map((ch) => {
                const pct =
                  ch.lessonsTotal > 0
                    ? (ch.lessonsCompleted / ch.lessonsTotal) * 100
                    : 0;
                const code = chapterCodeById.get(ch.chapterId);
                return (
                  <div key={`les-${ch.chapterId}`} className="ln-bar-row">
                    <div className="ln-bar-row__top">
                      <span className="ln-bar-row__label">
                        {code ?? `Ch.${String(ch.order).padStart(2, '0')}`} ·{' '}
                        {ch.title}
                      </span>
                      <span className="ln-bar-row__val">
                        {ch.lessonsCompleted}/{ch.lessonsTotal}
                      </span>
                    </div>
                    <div className="ln-bar-track">
                      <div
                        className="ln-bar-fill"
                        style={{
                          width: `${ch.lessonsCompleted > 0 ? Math.max(3, pct) : 0}%`,
                        }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>

        <section className="ln-section" aria-labelledby="stats-fc-heading">
          <div className="ln-section__head">
            <h2 id="stats-fc-heading" className="ln-section__title">
              <Layers size={18} aria-hidden="true" />
              <span>Thành thạo Flashcard</span>
            </h2>
            <Link
              to={routes.subjectFlashcards(subjectId)}
              className="ln-btn ln-btn--ghost ln-btn--sm"
            >
              <span>Ôn Flashcard</span>
            </Link>
          </div>

          {flashcardSummary.total === 0 ? (
            <EmptyState
              compact
              title="Chưa có bộ Flashcard"
              description="Học phần chưa có thẻ ghi nhớ nào."
            />
          ) : (
            <>
              <div
                className="ln-stacked-bar"
                role="img"
                aria-label={`Flashcard: ${flashcardSummary.masteredCount} thành thạo, ${flashcardSummary.reviewCount} đang ôn, ${flashcardSummary.learningCount} đang học, ${flashcardSummary.newCount} thẻ mới`}
              >
                {flashcardSummary.masteredCount > 0 && (
                  <div
                    className="ln-stacked-seg ln-stacked-seg--mastered"
                    style={{
                      width: `${(flashcardSummary.masteredCount / flashcardSummary.total) * 100}%`,
                    }}
                    title={`Thành thạo: ${flashcardSummary.masteredCount}`}
                  />
                )}
                {flashcardSummary.reviewCount > 0 && (
                  <div
                    className="ln-stacked-seg ln-stacked-seg--review"
                    style={{
                      width: `${(flashcardSummary.reviewCount / flashcardSummary.total) * 100}%`,
                    }}
                    title={`Đang ôn: ${flashcardSummary.reviewCount}`}
                  />
                )}
                {flashcardSummary.learningCount > 0 && (
                  <div
                    className="ln-stacked-seg ln-stacked-seg--learning"
                    style={{
                      width: `${(flashcardSummary.learningCount / flashcardSummary.total) * 100}%`,
                    }}
                    title={`Đang học: ${flashcardSummary.learningCount}`}
                  />
                )}
                {flashcardSummary.newCount > 0 && (
                  <div
                    className="ln-stacked-seg ln-stacked-seg--new"
                    style={{
                      width: `${(flashcardSummary.newCount / flashcardSummary.total) * 100}%`,
                    }}
                    title={`Thẻ mới: ${flashcardSummary.newCount}`}
                  />
                )}
              </div>

              <div className="ln-legend ov-stats-legend">
                <div className="ln-legend-item">
                  <span className="ln-legend-item__left">
                    <span className="ln-legend-dot ln-legend-dot--mastered" />
                    <span>Thành thạo</span>
                  </span>
                  <span className="ln-legend-item__val">
                    {flashcardSummary.masteredCount}
                  </span>
                </div>
                <div className="ln-legend-item">
                  <span className="ln-legend-item__left">
                    <span className="ln-legend-dot ln-legend-dot--review" />
                    <span>Đang ôn</span>
                  </span>
                  <span className="ln-legend-item__val">
                    {flashcardSummary.reviewCount}
                  </span>
                </div>
                <div className="ln-legend-item">
                  <span className="ln-legend-item__left">
                    <span className="ln-legend-dot ln-legend-dot--learning" />
                    <span>Đang học</span>
                  </span>
                  <span className="ln-legend-item__val">
                    {flashcardSummary.learningCount}
                  </span>
                </div>
                <div className="ln-legend-item">
                  <span className="ln-legend-item__left">
                    <span className="ln-legend-dot ln-legend-dot--new" />
                    <span>Thẻ mới</span>
                  </span>
                  <span className="ln-legend-item__val">
                    {flashcardSummary.newCount}
                  </span>
                </div>
              </div>

              <div className="ln-bar-list">
                {flashcardSummary.byChapter.map((ch) => (
                  <div key={`fc-${ch.chapterId}`} className="ln-bar-row">
                    <div className="ln-bar-row__top">
                      <span className="ln-bar-row__label">
                        {chapterCodeById.get(ch.chapterId) ??
                          `Ch.${String(ch.chapterOrder).padStart(2, '0')}`}{' '}
                        · {ch.chapterTitle}
                      </span>
                      <span className="ln-bar-row__val">
                        {ch.masteredCount}/{ch.total} ({ch.masteryPercent.toFixed(0)}%)
                      </span>
                    </div>
                    <div className="ln-bar-track">
                      <div
                        className="ln-bar-fill ln-bar-fill--success"
                        style={{
                          width: `${
                            ch.masteredCount > 0 ? Math.max(3, ch.masteryPercent) : 0
                          }%`,
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
