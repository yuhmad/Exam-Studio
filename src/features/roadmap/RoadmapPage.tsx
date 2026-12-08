import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { liveQuery } from 'dexie';
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Circle,
  ClipboardCheck,
  Clock,
  FileText,
  Flame,
  Info,
  Map as MapIcon,
  RefreshCw,
  ShieldCheck,
  Timer,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { CollapsiblePanel } from '@/components/CollapsiblePanel';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import { SubjectBadge } from '@/components/SubjectBadge';
import {
  buildCustomMockExam,
  createExamAttemptRecord,
} from '@/core/engine/mockExam';
import { resolveMaterialAccess } from '@/core/engine/packLoader';
import {
  generateStudyRoadmap,
  type RoadmapMode,
  type RoadmapPhaseId,
  type RoadmapTask,
  type RoadmapTaskKind,
} from '@/core/engine/roadmap';
import {
  SUBJECT_REGISTRY,
  type ExamAttemptRecord,
  type ExamPriority,
  type LessonProgressRecord,
  type MaterialRecord,
  type QuestionProgressRecord,
  type RoadmapPlanRecord,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import { formatDateVi, formatRelativeDaysUntil } from '@/core/utils/format';
import { db, saveExamAttemptAtomic } from '@/storage/db';
import '@/features/study.css';

export interface RoadmapPageProps {
  subjectId?: SubjectId;
  pack?: SubjectPack;
}

type ScheduleSource = 'exam_date' | 'custom_days';

interface LocalRoadmapPref {
  mode: RoadmapMode;
  scheduleSource: ScheduleSource;
  customDays: number;
}

interface RoadmapDbState {
  readonly subjectId: SubjectId;
  readonly loaded: boolean;
  readonly lessonProgress: LessonProgressRecord[];
  readonly questionProgress: QuestionProgressRecord[];
  readonly plan: RoadmapPlanRecord | null;
  readonly activeMockAttempt: ExamAttemptRecord | null;
}

const MIN_CUSTOM_DAYS = 1;
const MAX_CUSTOM_DAYS = 90;
const DEFAULT_CUSTOM_DAYS = 14;
const MIN_DAILY_MINUTES = 30;
const MAX_DAILY_MINUTES = 360;
const DAILY_MINUTE_PRESETS = [45, 60, 90, 120, 180] as const;
const ISO_DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

function clampInt(value: number, min: number, max: number, fallback: number): number {
  if (!Number.isFinite(value)) return fallback;
  return Math.max(min, Math.min(max, Math.round(value)));
}

function toLocalIsoDate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function addDaysIso(baseDate: Date, days: number): string {
  const copy = new Date(baseDate.getFullYear(), baseDate.getMonth(), baseDate.getDate());
  copy.setDate(copy.getDate() + days);
  return toLocalIsoDate(copy);
}

function prefStorageKey(subjectId: SubjectId): string {
  return `exam-studio-roadmap-pref:${subjectId}`;
}

function readLocalRoadmapPref(subjectId: SubjectId): LocalRoadmapPref {
  const fallback: LocalRoadmapPref = {
    mode: 'STANDARD',
    scheduleSource: 'exam_date',
    customDays: DEFAULT_CUSTOM_DAYS,
  };
  if (typeof window === 'undefined') return fallback;
  try {
    const raw = window.localStorage.getItem(prefStorageKey(subjectId));
    if (!raw) return fallback;
    const parsed = JSON.parse(raw) as Partial<LocalRoadmapPref>;
    return {
      mode: parsed.mode === 'INTENSIVE' ? 'INTENSIVE' : 'STANDARD',
      scheduleSource: parsed.scheduleSource === 'custom_days' ? 'custom_days' : 'exam_date',
      customDays: clampInt(
        Number(parsed.customDays),
        MIN_CUSTOM_DAYS,
        MAX_CUSTOM_DAYS,
        DEFAULT_CUSTOM_DAYS,
      ),
    };
  } catch {
    return fallback;
  }
}

function writeLocalRoadmapPref(subjectId: SubjectId, pref: LocalRoadmapPref): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(prefStorageKey(subjectId), JSON.stringify(pref));
  } catch {
    // Non-fatal in private browsing
  }
}

function createEmptyDbState(subjectId: SubjectId): RoadmapDbState {
  return {
    subjectId,
    loaded: false,
    lessonProgress: [],
    questionProgress: [],
    plan: null,
    activeMockAttempt: null,
  };
}

const TASK_KIND_META: Record<
  RoadmapTaskKind,
  { label: string; tagClass: string }
> = {
  LESSON: { label: 'Bài học', tagClass: 'study-tag study-tag--accent' },
  MATERIAL_READING: { label: 'Tài liệu gốc', tagClass: 'study-tag study-tag--info' },
  PRACTICE_QUEUE: { label: 'Luyện trắc nghiệm', tagClass: 'study-tag' },
  CHECKPOINT_QUIZ: { label: 'Checkpoint chương', tagClass: 'study-tag study-tag--warning' },
  MOCK_EXAM: { label: 'Thi thử cuối kỳ', tagClass: 'study-tag study-tag--accent' },
  MISTAKE_REVIEW: { label: 'Ôn lỗi sai', tagClass: 'study-tag study-tag--error' },
};

const PRIORITY_LABELS: Record<ExamPriority, string> = {
  CORE: 'Trọng tâm',
  IMPORTANT: 'Quan trọng',
  SUPPORTING: 'Bổ trợ',
};

export function RoadmapPage({
  subjectId: subjectIdProp,
  pack: packProp,
}: RoadmapPageProps = {}) {
  const params = useParams<{ subjectId: string }>();
  const location = useLocation();
  const navigate = useNavigate();
  const subjectId = subjectIdProp ?? parseSubjectId(params.subjectId);
  const {
    examDates,
    dailyMinutes: settingsDailyMinutes,
    setExamDate,
    setDailyMinutes,
    dataVersion,
    pushToast,
  } = useApp();

  const useExternalPack = Boolean(
    packProp && subjectId && packProp.manifest.subjectId === subjectId,
  );
  const packState = useSubjectPack(subjectId, { enabled: !useExternalPack });
  const pack = useExternalPack ? (packProp ?? null) : packState.pack;
  const loading = useExternalPack ? false : packState.loading;
  const error = useExternalPack ? null : packState.error;

  const [dbState, setDbState] = useState<RoadmapDbState | null>(() =>
    subjectId ? createEmptyDbState(subjectId) : null,
  );
  const reqIdRef = useRef(0);

  // Scoped UI state (reset cleanly whenever subjectId changes)
  const [mode, setMode] = useState<RoadmapMode>('STANDARD');
  const [scheduleSource, setScheduleSource] = useState<ScheduleSource>('exam_date');
  const [customDaysInput, setCustomDaysInput] = useState<number>(DEFAULT_CUSTOM_DAYS);
  const [dailyMinutesInput, setDailyMinutesInput] = useState<number>(60);
  const [examDateDraft, setExamDateDraft] = useState<string>('');
  const [savingPlan, setSavingPlan] = useState(false);
  const [launchingTaskId, setLaunchingTaskId] = useState<string | null>(null);
  const [activePhaseFilter, setActivePhaseFilter] = useState<RoadmapPhaseId | 'ALL'>('ALL');
  const [collapsedDays, setCollapsedDays] = useState<Record<number, boolean>>({});
  const hydratedPlanKeyRef = useRef<string>('');

  const subjectExamDate = subjectId ? (examDates[subjectId] ?? null) : null;
  const defaultMinutes = subjectId
    ? clampInt(settingsDailyMinutes[subjectId], MIN_DAILY_MINUTES, MAX_DAILY_MINUTES, 60)
    : 60;

  useEffect(() => {
    if (!subjectId) return;
    const pref = readLocalRoadmapPref(subjectId);
    setMode(pref.mode);
    setScheduleSource(pref.scheduleSource);
    setCustomDaysInput(pref.customDays);
    setActivePhaseFilter('ALL');
    setCollapsedDays({});
    hydratedPlanKeyRef.current = '';
  }, [subjectId]);

  useEffect(() => {
    setDailyMinutesInput(defaultMinutes);
  }, [subjectId, defaultMinutes]);

  useEffect(() => {
    setExamDateDraft(subjectExamDate ?? '');
  }, [subjectId, subjectExamDate]);

  // Live Dexie query scoped strictly to active subjectId
  useEffect(() => {
    reqIdRef.current += 1;
    const reqId = reqIdRef.current;

    if (!subjectId) {
      setDbState(null);
      return undefined;
    }

    setDbState(createEmptyDbState(subjectId));
    let cancelled = false;

    const sub = liveQuery(async () => {
      const [lessonProgress, questionProgress, plan, inProgressAttempts] = await Promise.all([
        db.lessonProgress.where('subjectId').equals(subjectId).toArray(),
        db.questionProgress.where('subjectId').equals(subjectId).toArray(),
        db.roadmapPlans.get(subjectId),
        db.examAttempts
          .where('[subjectId+status]')
          .equals([subjectId, 'in_progress'])
          .toArray(),
      ]);

      const activeMockAttempt =
        inProgressAttempts.sort((a, b) => b.updatedAt - a.updatedAt)[0] ?? null;

      return {
        subjectId,
        loaded: true,
        lessonProgress,
        questionProgress,
        plan: plan && plan.subjectId === subjectId ? plan : null,
        activeMockAttempt,
      } satisfies RoadmapDbState;
    }).subscribe({
      next: (nextState) => {
        if (cancelled || reqIdRef.current !== reqId) return;
        if (nextState.subjectId !== subjectId) return;
        setDbState(nextState);
      },
      error: () => {
        if (cancelled || reqIdRef.current !== reqId) return;
        setDbState({ ...createEmptyDbState(subjectId), loaded: true });
      },
    });

    return () => {
      cancelled = true;
      sub.unsubscribe();
    };
  }, [subjectId, dataVersion]);

  const isolatedDb = useMemo<RoadmapDbState | null>(() => {
    if (!subjectId) return null;
    if (dbState && dbState.subjectId === subjectId) return dbState;
    return createEmptyDbState(subjectId);
  }, [dbState, subjectId]);

  // Hydrate saved Dexie roadmapPlan once per subject load / backup version
  useEffect(() => {
    if (!subjectId || !isolatedDb?.loaded) return;
    const key = `${subjectId}:${dataVersion}:${isolatedDb.plan?.updatedAt ?? 0}`;
    if (hydratedPlanKeyRef.current === key) return;
    hydratedPlanKeyRef.current = key;

    if (isolatedDb.plan) {
      setDailyMinutesInput(
        clampInt(
          isolatedDb.plan.dailyMinutes,
          MIN_DAILY_MINUTES,
          MAX_DAILY_MINUTES,
          defaultMinutes,
        ),
      );
      if (
        isolatedDb.plan.targetExamDate &&
        isolatedDb.plan.targetExamDate !== subjectExamDate
      ) {
        const rel = formatRelativeDaysUntil(isolatedDb.plan.targetExamDate);
        if (rel && !rel.isPast && rel.daysLeft >= MIN_CUSTOM_DAYS) {
          setCustomDaysInput(
            clampInt(rel.daysLeft, MIN_CUSTOM_DAYS, MAX_CUSTOM_DAYS, DEFAULT_CUSTOM_DAYS),
          );
        }
      }
    }
  }, [dataVersion, defaultMinutes, isolatedDb, subjectExamDate, subjectId]);

  const persistPlan = useCallback(
    async (next: {
      mode: RoadmapMode;
      scheduleSource: ScheduleSource;
      customDays: number;
      dailyMinutes: number;
      examDateIso: string | null;
      notify?: boolean;
    }) => {
      if (!subjectId) return;
      const safeDays = clampInt(
        next.customDays,
        MIN_CUSTOM_DAYS,
        MAX_CUSTOM_DAYS,
        DEFAULT_CUSTOM_DAYS,
      );
      const safeMinutes = clampInt(
        next.dailyMinutes,
        MIN_DAILY_MINUTES,
        MAX_DAILY_MINUTES,
        60,
      );
      writeLocalRoadmapPref(subjectId, {
        mode: next.mode,
        scheduleSource: next.scheduleSource,
        customDays: safeDays,
      });

      const now = new Date();
      const targetExamDate =
        next.scheduleSource === 'custom_days'
          ? addDaysIso(now, safeDays)
          : next.examDateIso;

      const record: RoadmapPlanRecord = {
        id: subjectId,
        subjectId,
        startDate: toLocalIsoDate(now),
        targetExamDate,
        dailyMinutes: safeMinutes,
        // Never use manual checkbox IDs to inflate real completion metrics
        completedTaskIds: [],
        updatedAt: Date.now(),
      };

      setSavingPlan(true);
      try {
        await db.roadmapPlans.put(record);
        if (safeMinutes !== settingsDailyMinutes[subjectId]) {
          await setDailyMinutes(subjectId, safeMinutes);
        }
        if (
          next.scheduleSource === 'exam_date' &&
          next.examDateIso !== subjectExamDate
        ) {
          await setExamDate(subjectId, next.examDateIso);
        }
        if (next.notify) {
          pushToast({
            tone: 'success',
            title: 'Đã lưu kế hoạch ôn tập',
            description:
              next.scheduleSource === 'custom_days'
                ? `${safeDays} ngày tùy chỉnh · ${safeMinutes} phút/ngày (${next.mode === 'INTENSIVE' ? 'Cấp tốc' : 'Thông thường'}).`
                : `${next.examDateIso ? `Ngày thi ${formatDateVi(next.examDateIso)}` : 'Chưa đặt ngày thi'} · ${safeMinutes} phút/ngày.`,
          });
        }
      } catch {
        if (next.notify) {
          pushToast({
            tone: 'error',
            title: 'Không thể lưu kế hoạch',
            description: 'Trình duyệt đang hạn chế ghi vào IndexedDB.',
          });
        }
      } finally {
        setSavingPlan(false);
      }
    },
    [
      pushToast,
      setDailyMinutes,
      setExamDate,
      settingsDailyMinutes,
      subjectExamDate,
      subjectId,
    ],
  );

  const handleModeChange = useCallback(
    (nextMode: RoadmapMode) => {
      setMode(nextMode);
      void persistPlan({
        mode: nextMode,
        scheduleSource,
        customDays: customDaysInput,
        dailyMinutes: dailyMinutesInput,
        examDateIso: subjectExamDate,
      });
    },
    [customDaysInput, dailyMinutesInput, persistPlan, scheduleSource, subjectExamDate],
  );

  const handleScheduleSourceChange = useCallback(
    (nextSource: ScheduleSource) => {
      setScheduleSource(nextSource);
      void persistPlan({
        mode,
        scheduleSource: nextSource,
        customDays: customDaysInput,
        dailyMinutes: dailyMinutesInput,
        examDateIso: subjectExamDate,
      });
    },
    [customDaysInput, dailyMinutesInput, mode, persistPlan, subjectExamDate],
  );

  const handleSaveControls = useCallback(async () => {
    const trimmedDate = examDateDraft.trim();
    if (
      scheduleSource === 'exam_date' &&
      trimmedDate.length > 0 &&
      !ISO_DATE_PATTERN.test(trimmedDate)
    ) {
      pushToast({
        tone: 'error',
        title: 'Ngày thi không hợp lệ',
        description: 'Vui lòng chọn ngày đúng định dạng YYYY-MM-DD.',
      });
      return;
    }
    const safeDays = clampInt(
      customDaysInput,
      MIN_CUSTOM_DAYS,
      MAX_CUSTOM_DAYS,
      DEFAULT_CUSTOM_DAYS,
    );
    const safeMinutes = clampInt(
      dailyMinutesInput,
      MIN_DAILY_MINUTES,
      MAX_DAILY_MINUTES,
      60,
    );
    setCustomDaysInput(safeDays);
    setDailyMinutesInput(safeMinutes);

    await persistPlan({
      mode,
      scheduleSource,
      customDays: safeDays,
      dailyMinutes: safeMinutes,
      examDateIso: trimmedDate.length > 0 ? trimmedDate : null,
      notify: true,
    });
  }, [
    customDaysInput,
    dailyMinutesInput,
    examDateDraft,
    mode,
    persistPlan,
    pushToast,
    scheduleSource,
  ]);

  const roadmap = useMemo(() => {
    if (!subjectId || !pack || !isolatedDb) return null;
    const effectiveExamDate =
      scheduleSource === 'exam_date'
        ? subjectExamDate
        : null;
    const effectiveDaysRemaining =
      scheduleSource === 'custom_days'
        ? clampInt(customDaysInput, MIN_CUSTOM_DAYS, MAX_CUSTOM_DAYS, DEFAULT_CUSTOM_DAYS)
        : undefined;

    return generateStudyRoadmap({
      subjectId,
      chapters: pack.chapters,
      lessons: pack.lessons,
      questions: pack.questions,
      exams: pack.exams,
      materials: pack.materials,
      lessonProgress: isolatedDb.lessonProgress,
      questionProgress: isolatedDb.questionProgress,
      mode,
      dailyMinutes: clampInt(dailyMinutesInput, MIN_DAILY_MINUTES, MAX_DAILY_MINUTES, 60),
      targetExamDate: effectiveExamDate,
      daysRemaining: effectiveDaysRemaining,
    });
  }, [
    customDaysInput,
    dailyMinutesInput,
    isolatedDb,
    mode,
    pack,
    scheduleSource,
    subjectExamDate,
    subjectId,
  ]);

  const materialMap = useMemo(() => {
    const map = new Map<string, MaterialRecord>();
    if (!pack) return map;
    for (const m of pack.materials) {
      map.set(m.materialId, m);
    }
    return map;
  }, [pack]);

  const completedLessonIds = useMemo(() => {
    const set = new Set<string>();
    if (!isolatedDb) return set;
    for (const lp of isolatedDb.lessonProgress) {
      if (lp.completedAt !== undefined) {
        set.add(lp.lessonId);
      }
    }
    return set;
  }, [isolatedDb]);

  const handleLaunchCheckpointMock = useCallback(
    async (task: RoadmapTask) => {
      if (!subjectId || !pack || !task.checkpointConfig) return;

      if (isolatedDb?.activeMockAttempt) {
        pushToast({
          tone: 'warning',
          title: 'Đang có bài thi thử chưa nộp',
          description: 'Hãy hoàn tất hoặc nộp bài thi thử đang làm trước khi tạo checkpoint mới.',
          action: {
            label: 'Mở bài đang làm',
            onClick: () => {
              navigate(
                routes.subjectMockAttempt(
                  subjectId,
                  isolatedDb.activeMockAttempt!.attemptId,
                  { mode: 'take' },
                ),
              );
            },
          },
        });
        return;
      }

      const cfg = task.checkpointConfig;
      const built = buildCustomMockExam(pack.questions, {
        subjectId,
        chapterIds: [cfg.chapterId],
        topicIds: cfg.topicId ? [cfg.topicId] : undefined,
        count: cfg.count,
        durationMinutes: cfg.durationMinutes,
        includeProvisional: false,
        title: task.title,
      });

      if (built.actualCount === 0) {
        pushToast({
          tone: 'info',
          title: 'Chưa có câu VERIFIED cho checkpoint bấm giờ',
          description: 'Chuyển sang luyện trắc nghiệm theo chuyên đề để ôn các câu hiện có.',
        });
        navigate(
          routes.subjectPractice(subjectId, {
            chapter: cfg.chapterId,
            topic: cfg.topicId,
          }),
        );
        return;
      }

      setLaunchingTaskId(task.id);
      try {
        const attempt = createExamAttemptRecord(built, { accessMode: 'strict_exam' });
        await saveExamAttemptAtomic(attempt, null);
        navigate(
          routes.subjectMockAttempt(subjectId, attempt.attemptId, { mode: 'take' }),
        );
      } catch {
        pushToast({
          tone: 'error',
          title: 'Không thể khởi tạo bài checkpoint',
          description: 'Vui lòng thử lại hoặc mở qua mục Thi thử.',
        });
      } finally {
        setLaunchingTaskId(null);
      }
    },
    [isolatedDb?.activeMockAttempt, navigate, pack, pushToast, subjectId],
  );

  const toggleDay = useCallback((dayIndex: number) => {
    setCollapsedDays((prev) => ({
      ...prev,
      [dayIndex]: !(prev[dayIndex] ?? false),
    }));
  }, []);

  const setAllDaysCollapsed = useCallback(
    (collapsed: boolean) => {
      if (!roadmap) return;
      const next: Record<number, boolean> = {};
      for (const d of roadmap.days) {
        next[d.dayIndex] = collapsed;
      }
      setCollapsedDays(next);
    },
    [roadmap],
  );

  const currentReturnTo = `${location.pathname}${location.search}`;

  if (!subjectId) {
    return (
      <div className="study-page">
        <EmptyState
          icon={<AlertCircle size={28} />}
          title="Không tìm thấy học phần"
          description="Mã môn học không hợp lệ."
          action={
            <Link to={routes.home()} className="study-btn study-btn--primary">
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
      <div className="study-page" aria-busy="true">
        <LoadingSkeleton variant="card" lines={3} label={`Đang tạo lộ trình ${meta.courseCode}…`} />
        <LoadingSkeleton variant="card" lines={4} />
        <LoadingSkeleton variant="card" lines={4} />
      </div>
    );
  }

  if (error || !pack || !roadmap) {
    return (
      <div className="study-page">
        <EmptyState
          icon={<AlertCircle size={28} />}
          title={`Không thể tải lộ trình ${meta.courseCode}`}
          description={error ?? 'Dữ liệu học phần chưa sẵn sàng.'}
          action={
            <button
              type="button"
              className="study-btn study-btn--primary"
              onClick={packState.retry}
            >
              <RefreshCw size={15} aria-hidden="true" />
              Thử lại
            </button>
          }
        />
      </div>
    );
  }

  const visiblePhases =
    activePhaseFilter === 'ALL'
      ? roadmap.phases
      : roadmap.phases.filter((p) => p.id === activePhaseFilter);

  const overall = roadmap.overallCompletion;

  return (
    <div className="study-page" data-testid="roadmap-page">
      {/* Page Header */}
      <header className="study-page-header">
        <div className="study-page-header__row">
          <div className="study-page-header__title-group">
            <div className="study-pills">
              <SubjectBadge subjectId={subjectId} variant="short" size="sm" active />
              <span className="study-tag">
                <MapIcon size={12} aria-hidden="true" />
                Lộ trình thích ứng
              </span>
            </div>
            <h1>Lộ trình ôn thi cuối kỳ</h1>
            <p className="study-section-subtitle prose-safe">
              {scheduleSource === 'custom_days'
                ? `${roadmap.daysRemaining ?? customDaysInput} ngày tùy chỉnh (chưa đặt/không thay thế ngày thi chính thức) · ${roadmap.dailyMinutes} phút/ngày.`
                : roadmap.scheduleNoteVi}
            </p>
          </div>

          <div
            className="study-segmented"
            role="group"
            aria-label="Chọn chế độ ôn tập"
          >
            <button
              type="button"
              className="study-segmented__btn"
              aria-pressed={mode === 'STANDARD'}
              onClick={() => handleModeChange('STANDARD')}
            >
              <BookOpen size={14} aria-hidden="true" />
              Ôn thông thường
            </button>
            <button
              type="button"
              className="study-segmented__btn"
              aria-pressed={mode === 'INTENSIVE'}
              onClick={() => handleModeChange('INTENSIVE')}
            >
              <Flame size={14} aria-hidden="true" />
              Ôn cấp tốc
            </button>
          </div>
        </div>
      </header>

      {/* Schedule Configuration Bar (saved to Dexie roadmapPlans) */}
      <form
        className="study-filter-bar"
        onSubmit={(e) => {
          e.preventDefault();
          void handleSaveControls();
        }}
        aria-label="Cấu hình lịch ôn tập"
      >
        <div className="study-filter-bar__row" style={{ justifyContent: 'space-between' }}>
          <div
            className="study-segmented"
            role="group"
            aria-label="Nguồn tính số ngày ôn"
          >
            <button
              type="button"
              className="study-segmented__btn"
              aria-pressed={scheduleSource === 'exam_date'}
              onClick={() => handleScheduleSourceChange('exam_date')}
            >
              <Calendar size={14} aria-hidden="true" />
              Theo ngày thi
            </button>
            <button
              type="button"
              className="study-segmented__btn"
              aria-pressed={scheduleSource === 'custom_days'}
              onClick={() => handleScheduleSourceChange('custom_days')}
            >
              <Clock size={14} aria-hidden="true" />
              Số ngày tùy chỉnh (1–90)
            </button>
          </div>

          <span className="study-tag study-tabular">
            Kế hoạch hiện tại: {roadmap.plannedDays} ngày · {roadmap.overallCompletion.totalTasks}{' '}
            đầu việc
          </span>
        </div>

        <div className="roadmap-controls-grid">
          {scheduleSource === 'exam_date' ? (
            <div className="study-field">
              <label className="study-field__label" htmlFor={`roadmap-date-${subjectId}`}>
                Ngày thi của bạn (tùy chọn — không tự bịa)
              </label>
              <div className="study-filter-bar__row" style={{ gap: 'var(--space-2)' }}>
                <input
                  id={`roadmap-date-${subjectId}`}
                  type="date"
                  className="study-input"
                  style={{ flex: '1 1 150px' }}
                  value={examDateDraft}
                  onChange={(e) => setExamDateDraft(e.target.value)}
                />
                {examDateDraft && (
                  <button
                    type="button"
                    className="study-btn study-btn--ghost study-btn--sm"
                    onClick={() => {
                      setExamDateDraft('');
                      void persistPlan({
                        mode,
                        scheduleSource: 'exam_date',
                        customDays: customDaysInput,
                        dailyMinutes: dailyMinutesInput,
                        examDateIso: null,
                        notify: true,
                      });
                    }}
                  >
                    Xóa ngày
                  </button>
                )}
              </div>
            </div>
          ) : (
            <div className="study-field">
              <label className="study-field__label" htmlFor={`roadmap-days-${subjectId}`}>
                Số ngày còn lại tùy chỉnh (1–90 ngày)
              </label>
              <input
                id={`roadmap-days-${subjectId}`}
                type="number"
                className="study-input study-tabular"
                min={MIN_CUSTOM_DAYS}
                max={MAX_CUSTOM_DAYS}
                value={customDaysInput}
                onChange={(e) => {
                  const parsed = Number.parseInt(e.target.value, 10);
                  if (!Number.isNaN(parsed)) {
                    setCustomDaysInput(parsed);
                  }
                }}
              />
            </div>
          )}

          <div className="study-field">
            <label className="study-field__label" htmlFor={`roadmap-minutes-${subjectId}`}>
              Mục tiêu học mỗi ngày (30–360 phút)
            </label>
            <input
              id={`roadmap-minutes-${subjectId}`}
              type="number"
              className="study-input study-tabular"
              min={MIN_DAILY_MINUTES}
              max={MAX_DAILY_MINUTES}
              step={5}
              value={dailyMinutesInput}
              onChange={(e) => {
                const parsed = Number.parseInt(e.target.value, 10);
                if (!Number.isNaN(parsed)) {
                  setDailyMinutesInput(parsed);
                }
              }}
            />
          </div>

          <div className="study-field">
            <span className="study-field__label">Chọn nhanh &amp; lưu</span>
            <div className="study-filter-bar__row" style={{ gap: 'var(--space-2)' }}>
              <div className="study-pills" style={{ gap: '0.3rem' }}>
                {DAILY_MINUTE_PRESETS.map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    className={`study-pill${dailyMinutesInput === preset ? ' study-pill--active' : ''}`}
                    aria-pressed={dailyMinutesInput === preset}
                    onClick={() => setDailyMinutesInput(preset)}
                  >
                    {preset}p
                  </button>
                ))}
              </div>
              <button
                type="submit"
                className="study-btn study-btn--primary"
                disabled={savingPlan}
              >
                {savingPlan ? 'Đang lưu…' : 'Lưu kế hoạch'}
              </button>
            </div>
          </div>
        </div>
      </form>

      {/* Overall REAL Completion Summary */}
      <section className="roadmap-summary-card" aria-labelledby="roadmap-progress-heading">
        <div className="study-section-head" style={{ marginBottom: 0 }}>
          <div>
            <h2 id="roadmap-progress-heading" className="study-section-title">
              Tiến độ thực tế: <span className="study-tabular">{overall.completionPercent}%</span>
            </h2>
            <p className="study-section-subtitle">
              {mode === 'INTENSIVE'
                ? 'Chế độ Cấp tốc ưu tiên chương có nhiều câu sai, trọng số cao và chủ đề trọng tâm.'
                : 'Chế độ Thông thường sắp xếp tuần tự theo đề cương môn học từ nền tảng đến thi thử.'}
            </p>
          </div>
          <span className="study-tag study-tag--accent study-tabular">
            {overall.completedTasks}/{overall.totalTasks} mục đạt chuẩn
          </span>
        </div>

        <div
          className="study-progress"
          role="progressbar"
          aria-valuenow={overall.completionPercent}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label={`Tiến độ hoàn thành thực tế ${overall.completionPercent}%`}
        >
          <div
            className="study-progress__fill"
            style={{ width: `${overall.completionPercent}%` }}
          />
        </div>

        <div className="roadmap-summary-metrics">
          <div className="roadmap-metric">
            <span className="roadmap-metric__label">Bài lý thuyết đã học</span>
            <span className="roadmap-metric__value">
              {overall.completedLessons}/{overall.totalLessons}
            </span>
          </div>
          <div className="roadmap-metric">
            <span className="roadmap-metric__label">Câu hỏi đã làm</span>
            <span className="roadmap-metric__value">
              {overall.attemptedQuestions}/{overall.totalQuestions}
            </span>
          </div>
          <div className="roadmap-metric">
            <span className="roadmap-metric__label">VERIFIED làm đúng ≥1 lần</span>
            <span className="roadmap-metric__value">
              {overall.masteredVerifiedQuestions}/{overall.verifiedQuestions}
            </span>
          </div>
          <div className="roadmap-metric">
            <span className="roadmap-metric__label">Số ngày chia lộ trình</span>
            <span className="roadmap-metric__value">{roadmap.plannedDays} ngày</span>
          </div>
        </div>

        <div className="roadmap-honesty-note">
          <ShieldCheck size={16} aria-hidden="true" style={{ flexShrink: 0, marginTop: 1 }} />
          <span>
            <strong>Không có nút đánh dấu hoàn thành ảo:</strong> Mọi tỷ lệ % trên lộ trình được
            tính hoàn toàn tự động từ số bài lý thuyết bạn đã học và số câu trắc nghiệm bạn đã thực
            sự làm trong IndexedDB.
          </span>
        </div>
      </section>

      {/* Collapsible Chapter Progress Summary */}
      {roadmap.chapterProgress.length > 0 && (
        <CollapsiblePanel
          defaultMode="collapsed"
          closable={false}
          title={`Tổng hợp tiến độ ${roadmap.chapterProgress.length} chương`}
          subtitle="Theo thứ tự đề cương kèm liên kết slide/tài liệu gốc"
        >
          <div className="overview-chapter-grid">
            {roadmap.chapterProgress.map((ch) => (
              <div key={ch.chapterId} className="overview-chapter-card">
                <div className="overview-chapter-card__head">
                  <div className="min-w-0">
                    <div className="study-eyebrow">
                      Chương {ch.order}
                      {ch.examWeightPercent !== null ? ` · ~${ch.examWeightPercent}%` : ''}
                    </div>
                    <h3 className="overview-chapter-card__title">{ch.title}</h3>
                  </div>
                  <span className="study-tag study-tag--accent study-tabular">
                    {ch.completionPercent}%
                  </span>
                </div>
                <div className="study-progress study-progress--sm">
                  <div
                    className="study-progress__fill"
                    style={{ width: `${ch.completionPercent}%` }}
                  />
                </div>
                <div className="overview-chapter-card__stats">
                  <span>
                    Bài học: <strong>{ch.lessonsCompleted}</strong>/{ch.lessonsTotal}
                  </span>
                  <span>
                    Đã làm: <strong>{ch.questionsAttempted}</strong>/{ch.questionsTotal}
                  </span>
                  <span>
                    Đúng VERIFIED: <strong>{ch.verifiedCorrectOnce}</strong>/{ch.verifiedTotal}
                  </span>
                </div>
                {ch.materialRefs.length > 0 && (
                  <div className="study-source-row">
                    {ch.materialRefs.slice(0, 2).map((ref, idx) => {
                      const mat = materialMap.get(ref.materialId);
                      const access = mat ? resolveMaterialAccess(mat) : null;
                      return (
                        <SourceLinkChip
                          key={`${ch.chapterId}-${ref.materialId}-${ref.pdfPage ?? idx}`}
                          subjectId={subjectId}
                          materialId={ref.materialId}
                          title={ref.displayTitle}
                          page={ref.pdfPage}
                          section={ref.section}
                          returnTo={currentReturnTo}
                          returnLabel="Quay lại lộ trình"
                          to={routes.subjectMaterial(subjectId, ref.materialId, {
                            page: ref.pdfPage,
                            returnTo: currentReturnTo,
                            returnLabel: 'Quay lại lộ trình',
                          })}
                          unavailable={access ? !access.viewable : false}
                          unavailableReason={access?.noteVi}
                        />
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
          </div>
        </CollapsiblePanel>
      )}

      {/* Phase Filter Pills & Expand/Collapse Controls */}
      {roadmap.days.length > 0 && (
        <div
          className="study-filter-bar__row"
          style={{ justifyContent: 'space-between', gap: 'var(--space-3)' }}
        >
          <div className="study-pills" role="group" aria-label="Lọc theo giai đoạn">
            <button
              type="button"
              className={`study-pill${activePhaseFilter === 'ALL' ? ' study-pill--active' : ''}`}
              aria-pressed={activePhaseFilter === 'ALL'}
              onClick={() => setActivePhaseFilter('ALL')}
            >
              Tất cả giai đoạn
              <span className="study-pill__count">{roadmap.days.length} ngày</span>
            </button>
            {roadmap.phases.map((phase) => (
              <button
                key={phase.id}
                type="button"
                className={`study-pill${activePhaseFilter === phase.id ? ' study-pill--active' : ''}`}
                aria-pressed={activePhaseFilter === phase.id}
                onClick={() => setActivePhaseFilter(phase.id)}
              >
                Ngày {phase.startDay}
                {phase.endDay > phase.startDay ? `–${phase.endDay}` : ''}
                <span className="study-pill__count">{phase.dayCount}</span>
              </button>
            ))}
          </div>

          <div className="study-page-header__actions">
            <button
              type="button"
              className="study-btn study-btn--sm study-btn--ghost"
              onClick={() => setAllDaysCollapsed(false)}
            >
              Mở tất cả
            </button>
            <button
              type="button"
              className="study-btn study-btn--sm study-btn--ghost"
              onClick={() => setAllDaysCollapsed(true)}
            >
              Thu gọn tất cả
            </button>
          </div>
        </div>
      )}

      {/* Phases & Adaptive Daily Blocks */}
      {roadmap.days.length === 0 ? (
        <EmptyState
          icon={<Info size={26} />}
          title="Chưa có đầu việc trong lộ trình"
          description="Gói dữ liệu môn học chưa có bài học hoặc câu hỏi để phân bổ theo ngày."
        />
      ) : (
        visiblePhases.map((phase) => {
          const phaseDays = roadmap.days.filter((d) => d.phaseId === phase.id);
          const phaseTasksDone = phaseDays.reduce((s, d) => s + d.completedTasks, 0);
          const phaseTasksTotal = phaseDays.reduce((s, d) => s + d.totalTasks, 0);
          const phasePct =
            phaseTasksTotal > 0
              ? Math.round((phaseTasksDone / phaseTasksTotal) * 100)
              : 0;

          return (
            <section
              key={phase.id}
              className="roadmap-phase-section"
              aria-labelledby={`phase-heading-${phase.id}`}
            >
              <div className="roadmap-phase-header">
                <div className="min-w-0">
                  <h2 id={`phase-heading-${phase.id}`} className="roadmap-phase-header__title">
                    {phase.titleVi}
                  </h2>
                  <p className="study-section-subtitle" style={{ marginTop: 2 }}>
                    {phase.descriptionVi}
                  </p>
                </div>
                <span className="study-tag study-tag--accent study-tabular">
                  Ngày {phase.startDay}
                  {phase.endDay > phase.startDay ? `–${phase.endDay}` : ''} · {phasePct}%
                </span>
              </div>

              {phaseDays.map((day) => {
                const isCollapsed = collapsedDays[day.dayIndex] ?? false;
                return (
                  <article key={day.dayIndex} className="roadmap-day-card">
                    <button
                      type="button"
                      className="roadmap-day-card__toggle"
                      aria-expanded={!isCollapsed}
                      aria-controls={`roadmap-day-body-${day.dayIndex}`}
                      onClick={() => toggleDay(day.dayIndex)}
                    >
                      <div className="roadmap-day-card__left">
                        {isCollapsed ? (
                          <ChevronRight size={18} aria-hidden="true" />
                        ) : (
                          <ChevronDown size={18} aria-hidden="true" />
                        )}
                        <div className="min-w-0">
                          <strong style={{ fontSize: 'var(--text-base)' }}>{day.labelVi}</strong>
                          <div className="study-section-subtitle" style={{ marginTop: 0 }}>
                            {day.totalTasks} mục · ~{day.estimatedMinutes} phút dự kiến
                          </div>
                        </div>
                      </div>

                      <div className="roadmap-day-card__right">
                        <span
                          className={`study-tag study-tabular${
                            day.completionPercent === 100 && day.totalTasks > 0
                              ? ' study-tag--success'
                              : ''
                          }`}
                        >
                          {day.completedTasks}/{day.totalTasks} xong ({day.completionPercent}%)
                        </span>
                      </div>
                    </button>

                    {!isCollapsed && (
                      <div
                        id={`roadmap-day-body-${day.dayIndex}`}
                        className="roadmap-day-card__body"
                      >
                        {day.tasks.map((task) => {
                          const kindMeta = TASK_KIND_META[task.kind];
                          const isLessonRead =
                            task.kind === 'LESSON' && task.lessonId
                              ? completedLessonIds.has(task.lessonId)
                              : task.isCompleted;
                          const isDone = task.isCompleted || isLessonRead;

                          return (
                            <div
                              key={task.id}
                              className={`roadmap-task${isDone ? ' roadmap-task--done' : ''}`}
                            >
                              <div className="roadmap-task__top">
                                <div className="roadmap-task__title-wrap">
                                  <div className="study-pills">
                                    <span className={kindMeta.tagClass}>{kindMeta.label}</span>
                                    <span className="study-tag">
                                      {PRIORITY_LABELS[task.priority]}
                                    </span>
                                    {task.kind === 'LESSON' && (
                                      <span
                                        className={
                                          isLessonRead
                                            ? 'study-tag study-tag--success'
                                            : 'study-tag study-tag--muted'
                                        }
                                      >
                                        {isLessonRead ? 'Đã học' : 'Chưa học'}
                                      </span>
                                    )}
                                  </div>
                                  <div className="roadmap-task__title">
                                    {isDone ? (
                                      <CheckCircle2
                                        size={16}
                                        aria-hidden="true"
                                        style={{ color: 'var(--success-fg)', flexShrink: 0 }}
                                      />
                                    ) : (
                                      <Circle
                                        size={16}
                                        aria-hidden="true"
                                        style={{ color: 'var(--text-muted)', flexShrink: 0 }}
                                      />
                                    )}
                                    <span>{task.title}</span>
                                  </div>
                                  <p className="roadmap-task__desc prose-safe">
                                    {task.descriptionVi}
                                  </p>
                                </div>

                                <div className="roadmap-task__meta">
                                  <span>~{task.estimatedMinutes} phút</span>
                                  {task.totalCount > 0 && task.kind !== 'LESSON' && (
                                    <span className="study-tag study-tabular">
                                      {task.completedCount}/{task.totalCount} ({task.completionPercent}
                                      %)
                                    </span>
                                  )}
                                </div>
                              </div>

                              {task.totalCount > 1 && (
                                <div className="study-progress study-progress--sm">
                                  <div
                                    className={`study-progress__fill${
                                      isDone ? ' study-progress__fill--success' : ''
                                    }`}
                                    style={{ width: `${task.completionPercent}%` }}
                                  />
                                </div>
                              )}

                              {/* Original Source Materials & Exact PDF Page Jump Chips */}
                              {task.materialRefs.length > 0 && (
                                <div className="study-source-row">
                                  {task.materialRefs.map((ref, idx) => {
                                    const mat = materialMap.get(ref.materialId);
                                    const access = mat ? resolveMaterialAccess(mat) : null;
                                    return (
                                      <SourceLinkChip
                                        key={`${task.id}-${ref.materialId}-${ref.pdfPage ?? idx}`}
                                        subjectId={subjectId}
                                        materialId={ref.materialId}
                                        title={ref.displayTitle}
                                        page={ref.pdfPage}
                                        section={ref.section}
                                        returnTo={currentReturnTo}
                                        returnLabel={`Quay lại ${day.labelVi}`}
                                        to={routes.subjectMaterial(subjectId, ref.materialId, {
                                          page: ref.pdfPage,
                                          returnTo: currentReturnTo,
                                          returnLabel: `Quay lại ${day.labelVi}`,
                                        })}
                                        unavailable={access ? !access.viewable : false}
                                        unavailableReason={access?.noteVi}
                                      />
                                    );
                                  })}
                                </div>
                              )}

                              {/* Task Primary Actions */}
                              <div className="roadmap-task__footer">
                                <span className="roadmap-task__meta">
                                  {task.kind === 'PRACTICE_QUEUE' &&
                                    `Tiến độ thực tế: ${task.completedCount}/${task.totalCount} câu`}
                                  {task.kind === 'CHECKPOINT_QUIZ' &&
                                    task.checkpointConfig &&
                                    `Đề kiểm tra chốt: tối đa ${task.checkpointConfig.count} câu VERIFIED · ${task.checkpointConfig.durationMinutes} phút`}
                                  {task.kind === 'LESSON' &&
                                    (isLessonRead
                                      ? 'Đã đánh dấu hoàn thành bài học'
                                      : 'Mở bài học và đánh dấu hoàn thành sau khi đọc xong')}
                                  {task.kind === 'MATERIAL_READING' &&
                                    'Mở đúng trang PDF gốc để đối chiếu kiến thức'}
                                  {task.kind === 'MOCK_EXAM' &&
                                    'Thi thử bấm giờ tách bạch điểm câu đã xác minh'}
                                  {task.kind === 'MISTAKE_REVIEW' &&
                                    'Ôn lại câu làm sai trong Sổ tay lỗi sai'}
                                </span>

                                <div className="study-page-header__actions">
                                  {task.kind === 'LESSON' && task.lessonId && (
                                    <Link
                                      to={routes.subjectLesson(subjectId, task.lessonId)}
                                      className="study-btn study-btn--sm study-btn--tint"
                                    >
                                      <BookOpen size={13} aria-hidden="true" />
                                      {isLessonRead ? 'Đọc lại bài' : 'Mở bài học'}
                                    </Link>
                                  )}

                                  {task.kind === 'PRACTICE_QUEUE' && task.practiceFilter && (
                                    <Link
                                      to={routes.subjectPractice(subjectId, {
                                        chapter: task.practiceFilter.chapterId,
                                        topic: task.practiceFilter.topicId,
                                        roadmapDay: day.dayIndex,
                                      })}
                                      className="study-btn study-btn--sm study-btn--tint"
                                    >
                                      <ClipboardCheck size={13} aria-hidden="true" />
                                      Luyện câu ({task.completedCount}/{task.totalCount})
                                    </Link>
                                  )}

                                  {task.kind === 'CHECKPOINT_QUIZ' && task.checkpointConfig && (
                                    <>
                                      <Link
                                        to={routes.subjectPractice(subjectId, {
                                          chapter: task.checkpointConfig.chapterId,
                                          topic: task.checkpointConfig.topicId,
                                          status: 'VERIFIED',
                                          roadmapDay: day.dayIndex,
                                        })}
                                        className="study-btn study-btn--sm"
                                      >
                                        <ClipboardCheck size={13} aria-hidden="true" />
                                        Luyện chuyên đề
                                      </Link>
                                      <button
                                        type="button"
                                        className="study-btn study-btn--sm study-btn--primary"
                                        disabled={launchingTaskId === task.id}
                                        onClick={() => {
                                          void handleLaunchCheckpointMock(task);
                                        }}
                                      >
                                        <Timer size={13} aria-hidden="true" />
                                        {launchingTaskId === task.id
                                          ? 'Đang tạo đề…'
                                          : 'Thi thử Checkpoint'}
                                      </button>
                                    </>
                                  )}

                                  {task.kind === 'MOCK_EXAM' && (
                                    <Link
                                      to={
                                        task.examId
                                          ? routes.subjectExam(subjectId, task.examId)
                                          : routes.subjectMock(subjectId)
                                      }
                                      className="study-btn study-btn--sm study-btn--primary"
                                    >
                                      <FileText size={13} aria-hidden="true" />
                                      {task.examId ? 'Mở đề gốc' : 'Vào phòng thi thử'}
                                      <ArrowRight size={13} aria-hidden="true" />
                                    </Link>
                                  )}

                                  {task.kind === 'MISTAKE_REVIEW' && (
                                    <Link
                                      to={routes.subjectMistakes(subjectId)}
                                      className="study-btn study-btn--sm study-btn--tint"
                                    >
                                      <AlertTriangle size={13} aria-hidden="true" />
                                      Mở Sổ tay lỗi sai
                                    </Link>
                                  )}

                                  {task.kind === 'MATERIAL_READING' &&
                                    task.materialRefs.length === 0 && (
                                      <Link
                                        to={routes.subjectLibrary(subjectId)}
                                        className="study-btn study-btn--sm"
                                      >
                                        Mở thư viện học liệu
                                      </Link>
                                    )}
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </article>
                );
              })}
            </section>
          );
        })
      )}
    </div>
  );
}
