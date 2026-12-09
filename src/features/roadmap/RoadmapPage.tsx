import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { liveQuery } from 'dexie';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Circle,
  FileText,
  Info,
  Lock,
  RefreshCw,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import {
  buildCustomMockExam,
  createExamAttemptRecord,
} from '@/core/engine/mockExam';
import { resolveMaterialAccess } from '@/core/engine/packLoader';
import {
  generateStudyRoadmap,
  type RoadmapDayBlock,
  type RoadmapMaterialLink,
  type RoadmapMode,
  type RoadmapTask,
  type RoadmapTaskKind,
} from '@/core/engine/roadmap';
import {
  SUBJECT_REGISTRY,
  type ExamAttemptRecord,
  type LessonProgressRecord,
  type MaterialRecord,
  type QuestionProgressRecord,
  type RoadmapPlanRecord,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import { formatDateVi, formatRelativeDaysUntil } from '@/core/utils/format';
import {
  STUDY_MINUTES_MAX,
  STUDY_MINUTES_MIN,
  STUDY_MINUTES_PRESETS,
  sanitizeStudentText,
  stripSubjectPrefix,
} from '@/core/utils/studentText';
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
const UPCOMING_PREVIEW_COUNT = 5;
const ISO_DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

const TASK_KIND_LABELS: Record<RoadmapTaskKind, string> = {
  LESSON: 'Bài học',
  MATERIAL_READING: 'Tài liệu gốc',
  PRACTICE_QUEUE: 'Luyện tập',
  CHECKPOINT_QUIZ: 'Kiểm tra chương',
  MOCK_EXAM: 'Thi thử cuối kỳ',
  MISTAKE_REVIEW: 'Ôn lỗi sai',
};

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

function dedupeMaterialLinks(refs: readonly RoadmapMaterialLink[]): RoadmapMaterialLink[] {
  const seen = new Set<string>();
  const out: RoadmapMaterialLink[] = [];
  for (const ref of refs) {
    if (seen.has(ref.materialId)) continue;
    seen.add(ref.materialId);
    out.push(ref);
    if (out.length >= 2) break;
  }
  return out;
}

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
  const [editOpen, setEditOpen] = useState(false);
  const [savingPlan, setSavingPlan] = useState(false);
  const [launchingTaskId, setLaunchingTaskId] = useState<string | null>(null);
  const [expandedDays, setExpandedDays] = useState<Record<number, boolean>>({});
  const [pastOpen, setPastOpen] = useState(false);
  const [showAllUpcoming, setShowAllUpcoming] = useState(false);
  const [chaptersOpen, setChaptersOpen] = useState(false);
  const hydratedPlanKeyRef = useRef<string>('');

  const subjectExamDate = subjectId ? (examDates[subjectId] ?? null) : null;
  const defaultMinutes = subjectId
    ? clampInt(settingsDailyMinutes[subjectId], STUDY_MINUTES_MIN, STUDY_MINUTES_MAX, 60)
    : 60;

  useEffect(() => {
    if (!subjectId) return;
    const pref = readLocalRoadmapPref(subjectId);
    setMode(pref.mode);
    setScheduleSource(pref.scheduleSource);
    setCustomDaysInput(pref.customDays);
    setEditOpen(false);
    setExpandedDays({});
    setPastOpen(false);
    setShowAllUpcoming(false);
    setChaptersOpen(false);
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
          STUDY_MINUTES_MIN,
          STUDY_MINUTES_MAX,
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
    }): Promise<boolean> => {
      if (!subjectId) return false;
      const safeDays = clampInt(
        next.customDays,
        MIN_CUSTOM_DAYS,
        MAX_CUSTOM_DAYS,
        DEFAULT_CUSTOM_DAYS,
      );
      const safeMinutes = clampInt(
        next.dailyMinutes,
        STUDY_MINUTES_MIN,
        STUDY_MINUTES_MAX,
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
                ? `${safeDays} ngày · ${safeMinutes} phút/ngày.`
                : `${next.examDateIso ? `Ngày thi ${formatDateVi(next.examDateIso)}` : 'Chưa đặt ngày thi'} · ${safeMinutes} phút/ngày.`,
          });
        }
        return true;
      } catch {
        if (next.notify) {
          pushToast({
            tone: 'error',
            title: 'Không thể lưu kế hoạch',
            description: 'Trình duyệt đang hạn chế quyền lưu trữ.',
          });
        }
        return false;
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
      STUDY_MINUTES_MIN,
      STUDY_MINUTES_MAX,
      60,
    );
    setCustomDaysInput(safeDays);
    setDailyMinutesInput(safeMinutes);

    const saved = await persistPlan({
      mode,
      scheduleSource,
      customDays: safeDays,
      dailyMinutes: safeMinutes,
      examDateIso: trimmedDate.length > 0 ? trimmedDate : null,
      notify: true,
    });
    if (saved) {
      setEditOpen(false);
    }
  }, [
    customDaysInput,
    dailyMinutesInput,
    examDateDraft,
    mode,
    persistPlan,
    pushToast,
    scheduleSource,
  ]);

  const handleCancelEdit = useCallback(() => {
    if (subjectId) {
      const pref = readLocalRoadmapPref(subjectId);
      setMode(pref.mode);
      setScheduleSource(pref.scheduleSource);
      setCustomDaysInput(pref.customDays);
    }
    setExamDateDraft(subjectExamDate ?? '');
    setDailyMinutesInput(
      isolatedDb?.plan
        ? clampInt(
            isolatedDb.plan.dailyMinutes,
            STUDY_MINUTES_MIN,
            STUDY_MINUTES_MAX,
            defaultMinutes,
          )
        : defaultMinutes,
    );
    setEditOpen(false);
  }, [defaultMinutes, isolatedDb?.plan, subjectExamDate, subjectId]);

  const roadmap = useMemo(() => {
    if (!subjectId || !pack || !isolatedDb) return null;
    const effectiveExamDate = scheduleSource === 'exam_date' ? subjectExamDate : null;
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
      dailyMinutes: clampInt(dailyMinutesInput, STUDY_MINUTES_MIN, STUDY_MINUTES_MAX, 60),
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

  const chapterOrderById = useMemo(() => {
    const map = new Map<string, number>();
    if (!pack || !subjectId) return map;
    for (const ch of pack.chapters) {
      if (ch.subjectId === subjectId) {
        map.set(ch.id, ch.order);
      }
    }
    return map;
  }, [pack, subjectId]);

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
          description: 'Hãy hoàn tất hoặc nộp bài thi thử đang làm trước khi tạo bài mới.',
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
          title: 'Chưa có câu đã xác minh cho bài kiểm tra bấm giờ',
          description: 'Chuyển sang luyện tập theo chuyên đề để ôn các câu hiện có.',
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
        navigate(routes.subjectMockAttempt(subjectId, attempt.attemptId, { mode: 'take' }));
      } catch {
        pushToast({
          tone: 'error',
          title: 'Không thể khởi tạo bài kiểm tra',
          description: 'Vui lòng thử lại hoặc mở qua mục Thi thử.',
        });
      } finally {
        setLaunchingTaskId(null);
      }
    },
    [isolatedDb?.activeMockAttempt, navigate, pack, pushToast, subjectId],
  );

  const toggleDay = useCallback((dayIndex: number) => {
    setExpandedDays((prev) => ({
      ...prev,
      [dayIndex]: !(prev[dayIndex] ?? false),
    }));
  }, []);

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
        <nav className="lesson-back-bar" aria-label="Điều hướng quay lại">
          <Link to={routes.subjectOverview(subjectId)} className="study-back-link">
            <ArrowLeft size={15} aria-hidden="true" />
            Tổng quan
          </Link>
        </nav>
        <LoadingSkeleton variant="card" lines={2} label={`Đang tạo lộ trình ${meta.courseCode}…`} />
        <LoadingSkeleton variant="card" lines={5} />
      </div>
    );
  }

  if (error || !pack || !roadmap) {
    return (
      <div className="study-page">
        <nav className="lesson-back-bar" aria-label="Điều hướng quay lại">
          <Link to={routes.subjectOverview(subjectId)} className="study-back-link">
            <ArrowLeft size={15} aria-hidden="true" />
            Tổng quan
          </Link>
        </nav>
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

  const overall = roadmap.overallCompletion;
  const modeLabel = mode === 'INTENSIVE' ? 'Cấp tốc' : 'Thông thường';

  let planSummaryPrefix = 'Chưa đặt ngày thi';
  if (scheduleSource === 'custom_days') {
    planSummaryPrefix = `${roadmap.daysRemaining ?? customDaysInput} ngày`;
  } else if (subjectExamDate) {
    const rel = formatRelativeDaysUntil(subjectExamDate);
    if (rel) {
      if (rel.isPast) {
        planSummaryPrefix = `Ngày thi đã qua (${formatDateVi(subjectExamDate)})`;
      } else if (rel.isToday) {
        planSummaryPrefix = 'Thi hôm nay';
      } else {
        planSummaryPrefix = `Còn ${rel.daysLeft} ngày`;
      }
    }
  }
  const planSummaryLine = `${planSummaryPrefix} · ${roadmap.dailyMinutes} phút/ngày · ${modeLabel}`;

  const firstIncompleteIdx = roadmap.days.findIndex((d) => d.completedTasks < d.totalTasks);
  const currentIdx =
    roadmap.days.length === 0
      ? -1
      : firstIncompleteIdx >= 0
        ? firstIncompleteIdx
        : roadmap.days.length - 1;

  const pastDays = currentIdx > 0 ? roadmap.days.slice(0, currentIdx) : [];
  const todayDay = currentIdx >= 0 ? roadmap.days[currentIdx] ?? null : null;
  const upcomingDays = currentIdx >= 0 ? roadmap.days.slice(currentIdx + 1) : [];
  const visibleUpcomingDays = showAllUpcoming
    ? upcomingDays
    : upcomingDays.slice(0, UPCOMING_PREVIEW_COUNT);
  const hiddenUpcomingDays = showAllUpcoming
    ? []
    : upcomingDays.slice(UPCOMING_PREVIEW_COUNT);

  const editPanelId = `roadmap-edit-panel-${subjectId}`;
  const pastPanelId = `roadmap-past-panel-${subjectId}`;
  const chaptersPanelId = `roadmap-chapters-panel-${subjectId}`;

  const renderSourceLinks = (refs: readonly RoadmapMaterialLink[], returnLabel: string) => {
    const deduped = dedupeMaterialLinks(refs);
    if (deduped.length === 0) return null;

    return (
      <div className="roadmap-source-list">
        {deduped.map((ref) => {
          const mat = materialMap.get(ref.materialId);
          const access = mat ? resolveMaterialAccess(mat) : null;
          const label = stripSubjectPrefix(ref.displayTitle, subjectId);
          const pageSuffix = ref.pdfPage && ref.pdfPage > 1 ? `, tr. ${ref.pdfPage}` : '';
          const href = routes.subjectMaterial(subjectId, ref.materialId, {
            page: ref.pdfPage,
            returnTo: currentReturnTo,
            returnLabel,
          });
          const unavailable = access ? !access.viewable : false;

          return (
            <Link
              key={ref.materialId}
              to={href}
              className={`roadmap-source-link${unavailable ? ' is-unavailable' : ''}`}
              title={unavailable ? (access?.noteVi ?? 'Tệp PDF chưa công khai') : label}
            >
              {unavailable ? (
                <Lock size={12} aria-hidden="true" />
              ) : (
                <FileText size={12} aria-hidden="true" />
              )}
              <span>
                {label}
                {pageSuffix}
              </span>
            </Link>
          );
        })}
      </div>
    );
  };

  const renderTaskRow = (task: RoadmapTask, day: RoadmapDayBlock) => {
    const isLessonRead =
      task.kind === 'LESSON' && task.lessonId
        ? completedLessonIds.has(task.lessonId)
        : task.isCompleted;
    const isDone = task.isCompleted || isLessonRead;
    const chapterNum = task.chapterId ? chapterOrderById.get(task.chapterId) : undefined;
    const cleanTitle = stripSubjectPrefix(sanitizeStudentText(task.title), subjectId);

    const metaParts: string[] = [TASK_KIND_LABELS[task.kind]];
    if (chapterNum !== undefined) metaParts.push(`Chương ${chapterNum}`);
    if (task.priority === 'CORE') metaParts.push('Trọng tâm');
    metaParts.push(`~${task.estimatedMinutes} phút`);
    if (task.totalCount > 0 && task.kind !== 'LESSON') {
      metaParts.push(`${task.completedCount}/${task.totalCount} câu`);
    } else if (task.kind === 'CHECKPOINT_QUIZ' && task.checkpointConfig) {
      metaParts.push(`${task.checkpointConfig.count} câu đã xác minh`);
    }

    return (
      <li key={task.id} className={`roadmap-task-row${isDone ? ' is-done' : ''}`}>
        <span className="roadmap-task-row__status" aria-hidden="true">
          {isDone ? (
            <CheckCircle2 size={17} className="roadmap-task-row__icon--done" />
          ) : (
            <Circle size={17} className="roadmap-task-row__icon--pending" />
          )}
        </span>

        <div className="roadmap-task-row__main">
          <span className="roadmap-task-row__title prose-safe">{cleanTitle}</span>
          <span className="roadmap-task-row__meta study-tabular">{metaParts.join(' · ')}</span>
          {renderSourceLinks(task.materialRefs, `Quay lại ${day.labelVi}`)}
        </div>

        <div className="roadmap-task-row__actions">
          {task.kind === 'LESSON' && task.lessonId && (
            <Link
              to={routes.subjectLesson(subjectId, task.lessonId)}
              className="roadmap-task-action"
            >
              {isLessonRead ? 'Đọc lại' : 'Mở bài'}
              <ArrowRight size={13} aria-hidden="true" />
            </Link>
          )}

          {task.kind === 'PRACTICE_QUEUE' && task.practiceFilter && (
            <Link
              to={routes.subjectPractice(subjectId, {
                chapter: task.practiceFilter.chapterId,
                topic: task.practiceFilter.topicId,
                roadmapDay: day.dayIndex,
              })}
              className="roadmap-task-action"
            >
              Luyện tập
              <ArrowRight size={13} aria-hidden="true" />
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
                className="study-quiet-action"
              >
                Luyện đề
              </Link>
              <button
                type="button"
                className="roadmap-task-action roadmap-task-action--btn"
                disabled={launchingTaskId === task.id}
                onClick={() => {
                  void handleLaunchCheckpointMock(task);
                }}
              >
                {launchingTaskId === task.id ? 'Đang tạo…' : 'Kiểm tra nhanh'}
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
              className="roadmap-task-action"
            >
              {task.examId ? 'Mở đề gốc' : 'Vào thi thử'}
              <ArrowRight size={13} aria-hidden="true" />
            </Link>
          )}

          {task.kind === 'MISTAKE_REVIEW' && (
            <Link to={routes.subjectMistakes(subjectId)} className="roadmap-task-action">
              Ôn lỗi sai
              <ArrowRight size={13} aria-hidden="true" />
            </Link>
          )}

          {task.kind === 'MATERIAL_READING' && task.materialRefs.length === 0 && (
            <Link to={routes.subjectLibrary(subjectId)} className="roadmap-task-action">
              Mở học liệu
              <ArrowRight size={13} aria-hidden="true" />
            </Link>
          )}
        </div>
      </li>
    );
  };

  const renderCollapsibleDayRow = (day: RoadmapDayBlock) => {
    const isExpanded = expandedDays[day.dayIndex] ?? false;
    const isComplete = day.totalTasks > 0 && day.completedTasks === day.totalTasks;
    const bodyId = `roadmap-day-body-${day.dayIndex}`;

    return (
      <div key={day.dayIndex} className="roadmap-day-item">
        <h3 className="roadmap-day-item__heading">
          <button
            type="button"
            className="roadmap-day-item__toggle"
            aria-expanded={isExpanded}
            aria-controls={bodyId}
            onClick={() => toggleDay(day.dayIndex)}
          >
            <span className="roadmap-day-item__lead">
              {isExpanded ? (
                <ChevronDown size={15} className="knowledge-chapter__chevron" aria-hidden="true" />
              ) : (
                <ChevronRight size={15} className="knowledge-chapter__chevron" aria-hidden="true" />
              )}
              <span className="roadmap-day-item__label">{day.labelVi}</span>
              <span className="roadmap-day-item__sub study-tabular">
                {day.totalTasks} mục · ~{day.estimatedMinutes} phút
              </span>
            </span>
            <span
              className={`knowledge-chapter__count study-tabular${isComplete ? ' is-done' : ''}`}
            >
              {day.completedTasks}/{day.totalTasks}
            </span>
          </button>
        </h3>

        {isExpanded && (
          <ul id={bodyId} className="roadmap-task-list roadmap-task-list--nested">
            {day.tasks.map((task) => renderTaskRow(task, day))}
          </ul>
        )}
      </div>
    );
  };

  return (
    <div className="study-page" data-testid="roadmap-page">
      <nav className="lesson-back-bar" aria-label="Điều hướng quay lại">
        <Link to={routes.subjectOverview(subjectId)} className="study-back-link">
          <ArrowLeft size={15} aria-hidden="true" />
          Tổng quan
        </Link>
      </nav>

      <header className="study-compact-header">
        <div className="study-compact-header__row">
          <h1 className="study-compact-header__title">Lộ trình ôn thi</h1>
          <span className="study-compact-header__meta study-tabular">
            {overall.completionPercent}% · {overall.completedLessons}/{overall.totalLessons} bài ·{' '}
            {overall.attemptedQuestions}/{overall.totalQuestions} câu
          </span>
        </div>
        <div
          className="study-progress study-progress--thin"
          role="progressbar"
          aria-valuenow={overall.completionPercent}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label={`Tiến độ ôn tập ${overall.completionPercent}%`}
        >
          <div
            className="study-progress__fill"
            style={{ width: `${overall.completionPercent}%` }}
          />
        </div>
      </header>

      {/* Compact inline plan bar + collapsible edit form */}
      <section className="roadmap-plan-shell" aria-label="Thiết lập kế hoạch ôn tập">
        <div className="roadmap-plan-bar">
          <span className="roadmap-plan-bar__text study-tabular">{planSummaryLine}</span>
          <button
            type="button"
            className="study-quiet-action"
            aria-expanded={editOpen}
            aria-controls={editPanelId}
            onClick={() => setEditOpen((prev) => !prev)}
          >
            {editOpen ? 'Đóng' : 'Chỉnh sửa'}
          </button>
        </div>

        {editOpen && (
          <form
            id={editPanelId}
            className="roadmap-edit-panel"
            onSubmit={(e) => {
              e.preventDefault();
              void handleSaveControls();
            }}
          >
            <div className="roadmap-edit-switches">
              <div className="study-segmented" role="group" aria-label="Chọn chế độ ôn tập">
                <button
                  type="button"
                  className="study-segmented__btn"
                  aria-pressed={mode === 'STANDARD'}
                  onClick={() => setMode('STANDARD')}
                >
                  Thông thường
                </button>
                <button
                  type="button"
                  className="study-segmented__btn"
                  aria-pressed={mode === 'INTENSIVE'}
                  onClick={() => setMode('INTENSIVE')}
                >
                  Cấp tốc
                </button>
              </div>

              <div className="study-segmented" role="group" aria-label="Nguồn tính số ngày ôn">
                <button
                  type="button"
                  className="study-segmented__btn"
                  aria-pressed={scheduleSource === 'exam_date'}
                  onClick={() => setScheduleSource('exam_date')}
                >
                  Theo ngày thi
                </button>
                <button
                  type="button"
                  className="study-segmented__btn"
                  aria-pressed={scheduleSource === 'custom_days'}
                  onClick={() => setScheduleSource('custom_days')}
                >
                  Số ngày tùy chỉnh
                </button>
              </div>
            </div>

            <div className="roadmap-controls-grid">
              {scheduleSource === 'exam_date' ? (
                <div className="study-field">
                  <label className="study-field__label" htmlFor={`roadmap-date-${subjectId}`}>
                    Ngày thi của bạn
                  </label>
                  <div className="roadmap-date-row">
                    <input
                      id={`roadmap-date-${subjectId}`}
                      type="date"
                      className="study-input roadmap-date-input"
                      value={examDateDraft}
                      onChange={(e) => setExamDateDraft(e.target.value)}
                    />
                    {examDateDraft && (
                      <button
                        type="button"
                        className="study-btn study-btn--ghost study-btn--sm"
                        onClick={() => setExamDateDraft('')}
                      >
                        Xóa ngày
                      </button>
                    )}
                  </div>
                </div>
              ) : (
                <div className="study-field">
                  <label className="study-field__label" htmlFor={`roadmap-days-${subjectId}`}>
                    Số ngày còn lại ({MIN_CUSTOM_DAYS}–{MAX_CUSTOM_DAYS} ngày)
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
                  Thời lượng mỗi ngày ({STUDY_MINUTES_MIN}–{STUDY_MINUTES_MAX} phút)
                </label>
                <input
                  id={`roadmap-minutes-${subjectId}`}
                  type="number"
                  className="study-input study-tabular"
                  min={STUDY_MINUTES_MIN}
                  max={STUDY_MINUTES_MAX}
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
            </div>

            <div className="roadmap-edit-footer">
              <div className="study-pills" role="group" aria-label="Chọn nhanh số phút học mỗi ngày">
                {STUDY_MINUTES_PRESETS.map((preset) => (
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

              <div className="study-page-header__actions">
                <button
                  type="button"
                  className="study-btn study-btn--ghost study-btn--sm"
                  onClick={handleCancelEdit}
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  className="study-btn study-btn--primary study-btn--sm"
                  disabled={savingPlan}
                >
                  {savingPlan ? 'Đang lưu…' : 'Lưu kế hoạch'}
                </button>
              </div>
            </div>
          </form>
        )}
      </section>

      {/* Main Daily Focus */}
      {!todayDay ? (
        <EmptyState
          icon={<Info size={26} />}
          title="Chưa có đầu việc trong lộ trình"
          description="Gói dữ liệu môn học chưa có bài học hoặc câu hỏi để phân bổ theo ngày."
        />
      ) : (
        <>
          <section className="roadmap-today" aria-labelledby="roadmap-today-heading">
            <div className="roadmap-today__head">
              <h2 id="roadmap-today-heading" className="roadmap-section-title">
                Hôm nay · {todayDay.labelVi}
              </h2>
              <span className="study-compact-header__meta study-tabular">
                ~{todayDay.estimatedMinutes} phút · {todayDay.completedTasks}/{todayDay.totalTasks} xong
              </span>
            </div>
            <ul className="roadmap-task-list">
              {todayDay.tasks.map((task) => renderTaskRow(task, todayDay))}
            </ul>
          </section>

          {pastDays.length > 0 && (
            <section className="roadmap-disclosure-card">
              <h2 className="roadmap-disclosure__heading">
                <button
                  type="button"
                  className="roadmap-disclosure__toggle"
                  aria-expanded={pastOpen}
                  aria-controls={pastPanelId}
                  onClick={() => setPastOpen((prev) => !prev)}
                >
                  <span className="roadmap-day-item__lead">
                    {pastOpen ? (
                      <ChevronDown size={16} className="knowledge-chapter__chevron" aria-hidden="true" />
                    ) : (
                      <ChevronRight size={16} className="knowledge-chapter__chevron" aria-hidden="true" />
                    )}
                    <span>Ngày đã qua</span>
                  </span>
                  <span className="knowledge-chapter__count study-tabular">
                    {pastDays.length} ngày
                  </span>
                </button>
              </h2>
              {pastOpen && (
                <div id={pastPanelId} className="roadmap-day-list roadmap-day-list--embedded">
                  {pastDays.map((day) => renderCollapsibleDayRow(day))}
                </div>
              )}
            </section>
          )}

          {upcomingDays.length > 0 && (
            <section className="roadmap-section-block" aria-labelledby="roadmap-upcoming-heading">
              <div className="roadmap-section-bar">
                <h2 id="roadmap-upcoming-heading" className="roadmap-section-title">
                  Các ngày tiếp theo
                </h2>
                <span className="study-compact-header__meta study-tabular">
                  {upcomingDays.length} ngày
                </span>
              </div>

              <div className="roadmap-day-list">
                {visibleUpcomingDays.map((day) => renderCollapsibleDayRow(day))}

                {hiddenUpcomingDays.length > 0 && (
                  <button
                    type="button"
                    className="roadmap-day-list__more"
                    onClick={() => setShowAllUpcoming(true)}
                  >
                    Xem thêm {hiddenUpcomingDays.length} ngày (Ngày {hiddenUpcomingDays[0]!.dayIndex}
                    –{hiddenUpcomingDays[hiddenUpcomingDays.length - 1]!.dayIndex})
                  </button>
                )}

                {showAllUpcoming && upcomingDays.length > UPCOMING_PREVIEW_COUNT && (
                  <button
                    type="button"
                    className="roadmap-day-list__more"
                    onClick={() => setShowAllUpcoming(false)}
                  >
                    Thu gọn bớt
                  </button>
                )}
              </div>
            </section>
          )}
        </>
      )}

      {/* Secondary Collapsible Chapter Progress */}
      {roadmap.chapterProgress.length > 0 && (
        <section className="roadmap-disclosure-card">
          <h2 className="roadmap-disclosure__heading">
            <button
              type="button"
              className="roadmap-disclosure__toggle"
              aria-expanded={chaptersOpen}
              aria-controls={chaptersPanelId}
              onClick={() => setChaptersOpen((prev) => !prev)}
            >
              <span className="roadmap-day-item__lead">
                {chaptersOpen ? (
                  <ChevronDown size={16} className="knowledge-chapter__chevron" aria-hidden="true" />
                ) : (
                  <ChevronRight size={16} className="knowledge-chapter__chevron" aria-hidden="true" />
                )}
                <span>Tiến độ theo chương</span>
              </span>
              <span className="knowledge-chapter__count study-tabular">
                {roadmap.chapterProgress.length} chương
              </span>
            </button>
          </h2>

          {chaptersOpen && (
            <div id={chaptersPanelId} className="roadmap-chapter-grid">
              {roadmap.chapterProgress.map((ch) => (
                <div key={ch.chapterId} className="roadmap-chapter-item">
                  <div className="roadmap-chapter-item__head">
                    <h3 className="roadmap-chapter-item__title prose-safe">
                      Chương {ch.order}: {stripSubjectPrefix(ch.title, subjectId)}
                    </h3>
                    <span className="knowledge-chapter__count study-tabular">
                      {ch.completionPercent}%
                    </span>
                  </div>
                  <div className="study-progress study-progress--thin">
                    <div
                      className="study-progress__fill"
                      style={{ width: `${ch.completionPercent}%` }}
                    />
                  </div>
                  <p className="roadmap-task-row__meta study-tabular">
                    Bài học {ch.lessonsCompleted}/{ch.lessonsTotal} · Đã làm {ch.questionsAttempted}
                    /{ch.questionsTotal} · Đúng đã xác minh {ch.verifiedCorrectOnce}/
                    {ch.verifiedTotal}
                  </p>
                  {renderSourceLinks(ch.materialRefs, 'Quay lại lộ trình')}
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
