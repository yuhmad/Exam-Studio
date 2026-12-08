import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { liveQuery } from 'dexie';
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Bookmark,
  BookOpen,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  FileCheck2,
  FileSpreadsheet,
  FileText,
  FolderOpen,
  Layers,
  Map as MapIcon,
  Pencil,
  Play,
  RefreshCw,
  Sparkles,
  Target,
  Timer,
  X,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import {
  parseSubjectId,
  routes,
  SUBJECT_NAV_ITEMS,
  type SubjectSection,
} from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { SubjectBadge } from '@/components/SubjectBadge';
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
  formatPercent,
  formatRelativeDaysUntil,
} from '@/core/utils/format';
import { db } from '@/storage/db';
import '@/features/study.css';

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

const ISO_DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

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

function renderSectionIcon(section: SubjectSection) {
  const props = { size: 18, strokeWidth: 1.9, 'aria-hidden': true as const };
  switch (section) {
    case 'roadmap':
      return <MapIcon {...props} />;
    case 'knowledge':
      return <BookOpen {...props} />;
    case 'practice':
      return <ClipboardCheck {...props} />;
    case 'exams':
      return <FileText {...props} />;
    case 'mock':
      return <Timer {...props} />;
    case 'mistakes':
      return <AlertTriangle {...props} />;
    case 'bookmarks':
      return <Bookmark {...props} />;
    case 'cheatsheet':
      return <FileSpreadsheet {...props} />;
    case 'flashcards':
      return <Layers {...props} />;
    case 'library':
      return <FolderOpen {...props} />;
    case 'stats':
      return <BarChart3 {...props} />;
    case 'overview':
    default:
      return <Target {...props} />;
  }
}

function getRecommendationBadge(priority: 'HIGH' | 'MEDIUM' | 'LOW'): {
  label: string;
  className: string;
} {
  if (priority === 'HIGH') {
    return { label: 'Ưu tiên cao', className: 'study-tag study-tag--warning' };
  }
  if (priority === 'MEDIUM') {
    return { label: 'Nên làm', className: 'study-tag study-tag--accent' };
  }
  return { label: 'Gợi ý', className: 'study-tag' };
}

export function SubjectOverviewPage({
  subjectId: subjectIdProp,
  pack: packProp,
}: SubjectOverviewPageProps = {}) {
  const params = useParams<{ subjectId: string }>();
  const subjectId = subjectIdProp ?? parseSubjectId(params.subjectId);
  const { examDates, setExamDate, dataVersion, pushToast } = useApp();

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

  // Inline exam date editor state (strictly reset on subject switch)
  const [editingDate, setEditingDate] = useState(false);
  const [dateDraft, setDateDraft] = useState('');
  const [savingDate, setSavingDate] = useState(false);
  const [nowMs, setNowMs] = useState(() => Date.now());

  const currentExamDate = subjectId ? (examDates[subjectId] ?? null) : null;

  useEffect(() => {
    setEditingDate(false);
    setSavingDate(false);
  }, [subjectId]);

  useEffect(() => {
    if (!editingDate) {
      setDateDraft(currentExamDate ?? '');
    }
  }, [subjectId, currentExamDate, editingDate]);

  // Live Dexie query scoped strictly to active subjectId (REG-003 stale guard)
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
    const id = window.setInterval(() => {
      setNowMs(Date.now());
    }, 1000);
    return () => window.clearInterval(id);
  }, [activeMockDeadline]);

  const relativeExam = useMemo(
    () => formatRelativeDaysUntil(currentExamDate),
    [currentExamDate],
  );

  const handleSaveExamDate = useCallback(async () => {
    if (!subjectId) return;
    const trimmed = dateDraft.trim();
    if (trimmed.length > 0 && !ISO_DATE_PATTERN.test(trimmed)) {
      pushToast({
        tone: 'error',
        title: 'Ngày thi không hợp lệ',
        description: 'Vui lòng chọn ngày đúng định dạng YYYY-MM-DD.',
      });
      return;
    }
    setSavingDate(true);
    try {
      await setExamDate(subjectId, trimmed.length > 0 ? trimmed : null);
      setEditingDate(false);
      pushToast({
        tone: 'success',
        title: trimmed.length > 0 ? 'Đã cập nhật ngày thi' : 'Đã xóa ngày thi',
        description:
          trimmed.length > 0
            ? `${SUBJECT_REGISTRY[subjectId].courseCode}: ${formatDateVi(trimmed)}`
            : `Bộ đếm ngược cho ${SUBJECT_REGISTRY[subjectId].courseCode} đã được đặt lại.`,
      });
    } catch {
      pushToast({
        tone: 'error',
        title: 'Không thể lưu ngày thi',
        description: 'Vui lòng kiểm tra quyền lưu trữ IndexedDB của trình duyệt.',
      });
    } finally {
      setSavingDate(false);
    }
  }, [dateDraft, pushToast, setExamDate, subjectId]);

  const handleClearExamDate = useCallback(async () => {
    if (!subjectId) return;
    setSavingDate(true);
    try {
      await setExamDate(subjectId, null);
      setDateDraft('');
      setEditingDate(false);
      pushToast({
        tone: 'info',
        title: 'Đã xóa ngày thi',
        description: 'Bạn có thể đặt lại ngày thi bất kỳ lúc nào.',
      });
    } finally {
      setSavingDate(false);
    }
  }, [pushToast, setExamDate, subjectId]);

  const workspaceTiles = useMemo(
    () => SUBJECT_NAV_ITEMS.filter((item) => item.section !== 'overview'),
    [],
  );

  const getTileCounter = useCallback(
    (section: SubjectSection): string => {
      if (!pack || !analytics) return '';
      switch (section) {
        case 'roadmap':
          return `${analytics.lessonProgressPercent}% lý thuyết`;
        case 'knowledge':
          return `${analytics.lessonsCompleted}/${analytics.lessonsTotal} bài`;
        case 'practice':
          return `${analytics.totalQuestions} câu (${analytics.byVerification.VERIFIED} X/M)`;
        case 'exams':
          return `${pack.exams.length} đề gốc`;
        case 'mock':
          return analytics.completedExamCount > 0
            ? `${analytics.completedExamCount} lần thi`
            : 'Chưa thi thử';
        case 'mistakes':
          return analytics.unresolvedMistakeCount > 0
            ? `${analytics.unresolvedMistakeCount} cần ôn`
            : '0 lỗi tồn';
        case 'bookmarks':
          return `${analytics.bookmarkedCount} đã lưu`;
        case 'cheatsheet':
          return `${pack.cheatsheets.reduce((sum, cs) => sum + cs.groups.reduce((gSum, g) => gSum + g.entries.length, 0), 0)} mục`;
        case 'flashcards':
          return `${analytics.flashcardsMastered}/${analytics.flashcardsTotal} thuộc`;
        case 'library':
          return `${pack.materials.length} tài liệu`;
        case 'stats':
          return analytics.accuracyPercent !== null
            ? `${analytics.accuracyPercent}% đúng`
            : 'Chưa có dữ liệu';
        default:
          return '';
      }
    },
    [analytics, pack],
  );

  if (!subjectId) {
    return (
      <div className="study-page">
        <EmptyState
          icon={<AlertCircle size={28} />}
          title="Không tìm thấy học phần"
          description="Mã môn học không nằm trong phạm vi 3 học phần cuối kỳ (IT3190, IT3180, IT3120)."
          action={
            <Link to={routes.home()} className="study-btn study-btn--primary">
              Quay về trang chủ
            </Link>
          }
        />
      </div>
    );
  }

  const meta = SUBJECT_REGISTRY[subjectId];

  if (loading) {
    return (
      <div className="study-page" aria-busy="true">
        <LoadingSkeleton variant="card" lines={3} label={`Đang tải tổng quan ${meta.courseCode}…`} />
        <div className="overview-kpi-grid">
          <LoadingSkeleton variant="card" lines={2} />
          <LoadingSkeleton variant="card" lines={2} />
          <LoadingSkeleton variant="card" lines={2} />
          <LoadingSkeleton variant="card" lines={2} />
        </div>
        <LoadingSkeleton variant="card" lines={4} />
      </div>
    );
  }

  if (error || !pack || !analytics) {
    return (
      <div className="study-page">
        <EmptyState
          icon={<AlertCircle size={28} />}
          title={`Chưa tải được học phần ${meta.courseCode}`}
          description={error ?? 'Gói dữ liệu môn học hiện chưa khả dụng.'}
          action={
            <button
              type="button"
              className="study-btn study-btn--primary"
              onClick={packState.retry}
            >
              <RefreshCw size={15} aria-hidden="true" />
              Thử tải lại
            </button>
          }
          secondaryAction={
            <Link to={routes.home()} className="study-btn">
              Về trang chủ
            </Link>
          }
        />
      </div>
    );
  }

  const activeMock = analytics.activeMockAttempt;
  const activePractice = analytics.activePracticeSession;
  const mockRemainingSeconds =
    activeMock?.deadlineAt !== undefined
      ? computeRemainingSeconds(activeMock.deadlineAt, nowMs)
      : null;

  const totalQs = analytics.totalQuestions;
  const latestMock = analytics.latestMockExam;
  const latestMockTenScale =
    latestMock?.officialAccuracyPercent !== null &&
    latestMock?.officialAccuracyPercent !== undefined
      ? ((latestMock.officialAccuracyPercent / 100) * 10).toFixed(2)
      : null;

  const chaptersById = new Map(pack.chapters.map((ch) => [ch.id, ch]));

  return (
    <div className="study-page" data-testid="subject-overview-page">
      {/* 1. Subject Hero Header */}
      <header className="overview-hero">
        <div className="overview-hero__top">
          <div className="overview-hero__identity">
            <div className="study-pills">
              <SubjectBadge subjectId={subjectId} variant="code" size="md" active />
              <span className="study-tag">Ôn thi cuối kỳ</span>
              <span className="study-tag study-tabular">
                Phiên bản gói {pack.manifest.packVersion}
              </span>
            </div>
            <h1>{meta.nameVi}</h1>
            <p className="overview-hero__en">{meta.nameEn}</p>
            {pack.manifest.description && (
              <p className="overview-hero__desc prose-safe">{pack.manifest.description}</p>
            )}
          </div>

          {/* Optional Exam Date & Honest Real Countdown */}
          <div className="overview-exam-box" aria-label="Ngày thi cuối kỳ cá nhân">
            <div className="study-eyebrow">
              <Calendar size={13} aria-hidden="true" />
              Lịch thi cá nhân
            </div>

            {!editingDate ? (
              <>
                {relativeExam && currentExamDate ? (
                  <>
                    <div className="overview-exam-box__countdown">{relativeExam.label}</div>
                    <div className="overview-exam-box__muted study-tabular">
                      Ngày thi bạn đặt: {formatDateVi(currentExamDate)}
                    </div>
                  </>
                ) : (
                  <div className="overview-exam-box__muted">
                    Chưa đặt ngày thi (không tự giả định lịch thi).
                  </div>
                )}
                <div className="overview-exam-box__editor">
                  <button
                    type="button"
                    className="study-btn study-btn--sm"
                    onClick={() => {
                      setDateDraft(currentExamDate ?? '');
                      setEditingDate(true);
                    }}
                  >
                    <Pencil size={13} aria-hidden="true" />
                    {currentExamDate ? 'Đổi ngày thi' : 'Đặt ngày thi'}
                  </button>
                  {currentExamDate && (
                    <button
                      type="button"
                      className="study-btn study-btn--ghost study-btn--sm"
                      onClick={() => {
                        void handleClearExamDate();
                      }}
                      disabled={savingDate}
                    >
                      <X size={13} aria-hidden="true" />
                      Xóa
                    </button>
                  )}
                </div>
              </>
            ) : (
              <form
                className="overview-exam-box__editor"
                onSubmit={(e) => {
                  e.preventDefault();
                  void handleSaveExamDate();
                }}
              >
                <label className="sr-only" htmlFor={`overview-exam-date-${subjectId}`}>
                  Chọn ngày thi {meta.courseCode}
                </label>
                <input
                  id={`overview-exam-date-${subjectId}`}
                  type="date"
                  className="study-input"
                  value={dateDraft}
                  onChange={(e) => setDateDraft(e.target.value)}
                />
                <button
                  type="submit"
                  className="study-btn study-btn--primary study-btn--sm"
                  disabled={savingDate}
                >
                  Lưu
                </button>
                <button
                  type="button"
                  className="study-btn study-btn--ghost study-btn--sm"
                  onClick={() => {
                    setEditingDate(false);
                    setDateDraft(currentExamDate ?? '');
                  }}
                  disabled={savingDate}
                >
                  Hủy
                </button>
              </form>
            )}
          </div>
        </div>

        <div className="study-page-header__actions">
          <Link
            to={routes.subjectPractice(subjectId)}
            className="study-btn study-btn--primary"
          >
            <Play size={15} aria-hidden="true" />
            Luyện trắc nghiệm
          </Link>
          <Link to={routes.subjectRoadmap(subjectId)} className="study-btn study-btn--tint">
            <MapIcon size={15} aria-hidden="true" />
            Xem lộ trình ôn thi
          </Link>
          <Link to={routes.subjectMock(subjectId)} className="study-btn">
            <Timer size={15} aria-hidden="true" />
            Thi thử bấm giờ
          </Link>
          <Link to={routes.subjectCheatsheet(subjectId)} className="study-btn">
            <FileSpreadsheet size={15} aria-hidden="true" />
            Cheat Sheet in ấn
          </Link>
        </div>
      </header>

      {/* 2. Resume Unfinished Session Banners (strictly for THIS subject) */}
      {activeMock && (
        <section
          className="overview-resume-banner overview-resume-banner--exam"
          role="region"
          aria-label="Phiên thi thử đang làm dở"
        >
          <div className="overview-resume-banner__info">
            <span className="overview-resume-banner__title">
              <Timer size={16} aria-hidden="true" />
              Đang có bài thi thử chưa nộp: {activeMock.titleVi}
            </span>
            <span className="overview-resume-banner__meta study-tabular">
              Đã trả lời {activeMock.answeredCount ?? 0}/{activeMock.totalQuestions} câu
              {mockRemainingSeconds !== null
                ? mockRemainingSeconds > 0
                  ? ` · Còn ${formatDurationSeconds(mockRemainingSeconds)}`
                  : ' · Đã hết giờ — mở để nộp bài'
                : ''}
            </span>
          </div>
          <Link to={activeMock.targetRoute} className="study-btn study-btn--primary">
            Tiếp tục thi thử
            <ArrowRight size={15} aria-hidden="true" />
          </Link>
        </section>
      )}

      {activePractice && (
        <section
          className="overview-resume-banner"
          role="region"
          aria-label="Phiên luyện tập đang làm dở"
        >
          <div className="overview-resume-banner__info">
            <span className="overview-resume-banner__title">
              <Clock size={16} aria-hidden="true" />
              Tiếp tục phiên luyện tập: {activePractice.titleVi}
            </span>
            <span className="overview-resume-banner__meta study-tabular">
              Hàng đợi {activePractice.totalQuestions} câu · Lưu cục bộ cho {meta.courseCode}
            </span>
          </div>
          <Link to={activePractice.targetRoute} className="study-btn study-btn--tint">
            Tiếp tục luyện tập
            <ArrowRight size={15} aria-hidden="true" />
          </Link>
        </section>
      )}

      {/* 3. Real KPI Stat Cards */}
      <section aria-labelledby="overview-kpi-heading">
        <div className="study-section-head">
          <div>
            <h2 id="overview-kpi-heading" className="study-section-title">
              Chỉ số ôn tập thực tế
            </h2>
            <p className="study-section-subtitle">
              Tính trực tiếp từ dữ liệu bài học, câu hỏi và kết quả lưu cục bộ trên trình duyệt của
              môn {meta.courseCode}.
            </p>
          </div>
        </div>

        <div className="overview-kpi-grid">
          <div className="overview-kpi">
            <div className="overview-kpi__head">
              <span>Ngân hàng câu hỏi</span>
              <FileCheck2 size={15} aria-hidden="true" />
            </div>
            <div className="overview-kpi__value">{analytics.totalQuestions}</div>
            <div className="overview-kpi__sub study-tabular">
              {analytics.byVerification.VERIFIED} đã xác minh (VERIFIED) ·{' '}
              {analytics.byVerification.PROVISIONAL} tạm tính
            </div>
          </div>

          <div className="overview-kpi">
            <div className="overview-kpi__head">
              <span>Đã làm / Độ chính xác</span>
              <CheckCircle2 size={15} aria-hidden="true" />
            </div>
            <div className="overview-kpi__value">
              {analytics.accuracyPercent !== null ? `${analytics.accuracyPercent}%` : '—'}
            </div>
            <div className="overview-kpi__sub study-tabular">
              Đã thử {analytics.attemptedQuestions}/{analytics.totalQuestions} · Đúng{' '}
              {analytics.verifiedCorrect} · Sai {analytics.verifiedWrong} (chỉ tính VERIFIED)
            </div>
          </div>

          <div className="overview-kpi">
            <div className="overview-kpi__head">
              <span>Lỗi sai chưa khắc phục</span>
              <AlertTriangle size={15} aria-hidden="true" />
            </div>
            <div className="overview-kpi__value">{analytics.unresolvedMistakeCount}</div>
            <div className="overview-kpi__sub study-tabular">
              Đã khắc phục: {analytics.resolvedMistakeCount} câu
            </div>
          </div>

          <div className="overview-kpi">
            <div className="overview-kpi__head">
              <span>Câu đã đánh dấu</span>
              <Bookmark size={15} aria-hidden="true" />
            </div>
            <div className="overview-kpi__value">{analytics.bookmarkedCount}</div>
            <div className="overview-kpi__sub">Tách biệt hoàn toàn với Sổ tay lỗi sai</div>
          </div>

          <div className="overview-kpi">
            <div className="overview-kpi__head">
              <span>Bài lý thuyết đã học</span>
              <BookOpen size={15} aria-hidden="true" />
            </div>
            <div className="overview-kpi__value">
              {analytics.lessonsCompleted}/{analytics.lessonsTotal}
            </div>
            <div className="overview-kpi__sub study-tabular">
              Hoàn thành {analytics.lessonProgressPercent}%
            </div>
          </div>

          <div className="overview-kpi">
            <div className="overview-kpi__head">
              <span>Flashcard thành thạo</span>
              <Layers size={15} aria-hidden="true" />
            </div>
            <div className="overview-kpi__value">
              {analytics.flashcardsMastered}/{analytics.flashcardsTotal}
            </div>
            <div className="overview-kpi__sub study-tabular">
              {analytics.flashcardMasteryPercent}% thuộc · {analytics.flashcardsDue} đến hạn ôn
            </div>
          </div>

          <div className="overview-kpi">
            <div className="overview-kpi__head">
              <span>Thi thử gần nhất</span>
              <Timer size={15} aria-hidden="true" />
            </div>
            <div className="overview-kpi__value">
              {latestMock?.officialAccuracyPercent !== null &&
              latestMock?.officialAccuracyPercent !== undefined
                ? `${latestMock.officialAccuracyPercent}%`
                : 'Chưa thi'}
            </div>
            <div className="overview-kpi__sub study-tabular">
              {latestMock
                ? `${latestMock.verifiedCorrect}/${latestMock.verifiedTotal} VERIFIED${
                    latestMockTenScale ? ` (~${latestMockTenScale}/10 mô phỏng)` : ''
                  }`
                : 'Chưa có lượt thi thử nào hoàn tất'}
            </div>
          </div>

          <div className="overview-kpi">
            <div className="overview-kpi__head">
              <span>Đề gốc &amp; học liệu</span>
              <FolderOpen size={15} aria-hidden="true" />
            </div>
            <div className="overview-kpi__value">{pack.exams.length} đề</div>
            <div className="overview-kpi__sub study-tabular">
              {pack.materials.length} tệp gốc · {pack.chapters.length} chương
            </div>
          </div>
        </div>

        {/* 4-tier Verification Status Distribution */}
        {totalQs > 0 && (
          <div className="study-card study-card--compact" style={{ marginTop: 'var(--space-3)' }}>
            <div
              className="study-section-head"
              style={{ marginBottom: 'var(--space-2)', alignItems: 'center' }}
            >
              <span className="study-field__label">
                Phân bố trạng thái xác minh đáp án ({totalQs} câu)
              </span>
              <Link to={routes.guide()} className="study-btn study-btn--ghost study-btn--sm">
                Hiểu 4 nhãn xác minh
              </Link>
            </div>
            <div
              className="study-verify-bar"
              role="img"
              aria-label={`Đã xác minh ${analytics.byVerification.VERIFIED}, tạm tính ${analytics.byVerification.PROVISIONAL}, mâu thuẫn ${analytics.byVerification.CONFLICTING}, chưa xác minh ${analytics.byVerification.UNVERIFIED}`}
            >
              {analytics.byVerification.VERIFIED > 0 && (
                <div
                  className="study-verify-bar__seg--verified"
                  style={{ width: `${(analytics.byVerification.VERIFIED / totalQs) * 100}%` }}
                />
              )}
              {analytics.byVerification.PROVISIONAL > 0 && (
                <div
                  className="study-verify-bar__seg--provisional"
                  style={{ width: `${(analytics.byVerification.PROVISIONAL / totalQs) * 100}%` }}
                />
              )}
              {analytics.byVerification.CONFLICTING > 0 && (
                <div
                  className="study-verify-bar__seg--conflicting"
                  style={{ width: `${(analytics.byVerification.CONFLICTING / totalQs) * 100}%` }}
                />
              )}
              {analytics.byVerification.UNVERIFIED > 0 && (
                <div
                  className="study-verify-bar__seg--unverified"
                  style={{ width: `${(analytics.byVerification.UNVERIFIED / totalQs) * 100}%` }}
                />
              )}
            </div>
            <div className="overview-verify-legend">
              <span className="overview-verify-legend__item">
                <span className="overview-verify-legend__dot overview-verify-legend__dot--verified" />
                Đã xác minh: <strong>{analytics.byVerification.VERIFIED}</strong> (
                {formatPercent(analytics.byVerification.VERIFIED, totalQs)})
              </span>
              <span className="overview-verify-legend__item">
                <span className="overview-verify-legend__dot overview-verify-legend__dot--provisional" />
                Tạm tính: <strong>{analytics.byVerification.PROVISIONAL}</strong> (
                {formatPercent(analytics.byVerification.PROVISIONAL, totalQs)})
              </span>
              <span className="overview-verify-legend__item">
                <span className="overview-verify-legend__dot overview-verify-legend__dot--conflicting" />
                Mâu thuẫn nguồn: <strong>{analytics.byVerification.CONFLICTING}</strong> (
                {formatPercent(analytics.byVerification.CONFLICTING, totalQs)})
              </span>
              <span className="overview-verify-legend__item">
                <span className="overview-verify-legend__dot overview-verify-legend__dot--unverified" />
                Chưa xác minh: <strong>{analytics.byVerification.UNVERIFIED}</strong> (
                {formatPercent(analytics.byVerification.UNVERIFIED, totalQs)})
              </span>
            </div>
          </div>
        )}
      </section>

      {/* 4. Honest Real-Data Study Recommendations */}
      <section className="study-card" aria-labelledby="overview-recs-heading">
        <div className="study-section-head">
          <div>
            <h2 id="overview-recs-heading" className="study-section-title">
              <Sparkles size={18} aria-hidden="true" />
              Gợi ý ôn tập tiếp theo
            </h2>
            <p className="study-section-subtitle">
              {analytics.hasAnyActivity
                ? 'Đề xuất dựa trên câu sai thực tế, bài chưa đọc và thẻ flashcard đến hạn.'
                : 'Bạn chưa có lượt làm bài nào — gợi ý bắt đầu theo chương trọng tâm của môn.'}
            </p>
          </div>
        </div>

        {analytics.recommendations.length === 0 ? (
          <p className="study-section-subtitle">
            Hiện chưa có mục tồn đọng. Bạn có thể làm thêm đề thi thử bấm giờ để duy trì phong độ.
          </p>
        ) : (
          <ul className="overview-rec-list">
            {analytics.recommendations.map((rec) => {
              const badge = getRecommendationBadge(rec.priority);
              return (
                <li key={rec.id} className="overview-rec-item">
                  <div className="overview-rec-item__body">
                    <div className="study-pills">
                      <span className={badge.className}>{badge.label}</span>
                      <span className="overview-rec-item__title">{rec.titleVi}</span>
                    </div>
                    <p className="overview-rec-item__reason prose-safe">{rec.rationaleVi}</p>
                  </div>
                  <Link to={rec.targetRoute} className="study-btn study-btn--sm study-btn--tint">
                    Mở ngay
                    <ArrowRight size={13} aria-hidden="true" />
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {/* 5. Chapter Mastery Overview Grid */}
      <section aria-labelledby="overview-chapters-heading">
        <div className="study-section-head">
          <div>
            <h2 id="overview-chapters-heading" className="study-section-title">
              Tiến độ theo chương ({analytics.chapterAccuracy.length})
            </h2>
            <p className="study-section-subtitle">
              Mở thẳng phần lý thuyết hoặc hàng đợi luyện trắc nghiệm lọc đúng từng chương.
            </p>
          </div>
          <Link to={routes.subjectStats(subjectId)} className="study-btn study-btn--sm">
            Phân tích chi tiết
            <ArrowRight size={13} aria-hidden="true" />
          </Link>
        </div>

        {analytics.chapterAccuracy.length === 0 ? (
          <EmptyState
            compact
            title="Chưa có dữ liệu chương"
            description="Nội dung chương của học phần này đang được cập nhật."
          />
        ) : (
          <div className="overview-chapter-grid">
            {analytics.chapterAccuracy.map((row) => {
              const chapterMeta = chaptersById.get(row.chapterId);
              const totalUnits = row.lessonsTotal + row.totalQuestions;
              const doneUnits = row.lessonsCompleted + row.attemptedQuestions;
              const completionPct =
                totalUnits > 0 ? Math.min(100, Math.round((doneUnits / totalUnits) * 100)) : 0;

              return (
                <article key={row.chapterId} className="overview-chapter-card">
                  <div className="overview-chapter-card__head">
                    <div className="min-w-0">
                      <div className="study-eyebrow">
                        Chương {row.order}
                        {chapterMeta?.examWeightPercent !== undefined
                          ? ` · Trọng số ~${chapterMeta.examWeightPercent}%`
                          : ''}
                      </div>
                      <h3 className="overview-chapter-card__title">{row.title}</h3>
                    </div>
                    <span className="study-tag study-tag--accent study-tabular">
                      {completionPct}%
                    </span>
                  </div>

                  <div
                    className="study-progress study-progress--sm"
                    role="progressbar"
                    aria-valuenow={completionPct}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-label={`Tiến độ chương ${row.order}: ${completionPct}%`}
                  >
                    <div
                      className="study-progress__fill"
                      style={{ width: `${completionPct}%` }}
                    />
                  </div>

                  <div className="overview-chapter-card__stats">
                    <span>
                      Bài học: <strong>{row.lessonsCompleted}</strong>/{row.lessonsTotal}
                    </span>
                    <span>
                      Câu hỏi: <strong>{row.attemptedQuestions}</strong>/{row.totalQuestions}
                    </span>
                    <span>
                      Chính xác:{' '}
                      <strong>
                        {row.accuracyPercent !== null ? `${row.accuracyPercent}%` : '—'}
                      </strong>
                    </span>
                    {row.unresolvedMistakes > 0 && (
                      <span className="study-tag study-tag--error">
                        {row.unresolvedMistakes} lỗi sai
                      </span>
                    )}
                  </div>

                  <div className="overview-chapter-card__actions">
                    <Link
                      to={`${routes.subjectKnowledge(subjectId)}?chapter=${encodeURIComponent(
                        row.chapterId,
                      )}`}
                      className="study-btn study-btn--sm"
                    >
                      <BookOpen size={13} aria-hidden="true" />
                      Kiến thức
                    </Link>
                    <Link
                      to={routes.subjectPractice(subjectId, { chapter: row.chapterId })}
                      className="study-btn study-btn--sm study-btn--tint"
                    >
                      <ClipboardCheck size={13} aria-hidden="true" />
                      Luyện tập
                    </Link>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      {/* 6. Quick-Action Tile Grid (all 11 other subject workspace sections) */}
      <section aria-labelledby="overview-tiles-heading">
        <div className="study-section-head">
          <div>
            <h2 id="overview-tiles-heading" className="study-section-title">
              Tất cả khu vực học tập ({workspaceTiles.length})
            </h2>
            <p className="study-section-subtitle">
              Truy cập nhanh toàn bộ không gian ôn thi của học phần {meta.courseCode}.
            </p>
          </div>
        </div>

        <div className="overview-tiles-grid">
          {workspaceTiles.map((item) => {
            const counter = getTileCounter(item.section);
            return (
              <Link
                key={item.section}
                to={routes.subjectSection(subjectId, item.section)}
                className="overview-tile"
              >
                <div className="overview-tile__head">
                  {renderSectionIcon(item.section)}
                  {counter && <span className="study-tag study-tabular">{counter}</span>}
                </div>
                <span className="overview-tile__title">{item.label}</span>
                <span className="overview-tile__meta">{item.description}</span>
              </Link>
            );
          })}
        </div>
      </section>
    </div>
  );
}
