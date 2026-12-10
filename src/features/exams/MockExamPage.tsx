import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, Navigate, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Clock,
  FileText,
  GitCompareArrows,
  History,
  Minus,
  Play,
  RotateCcw,
  ShieldCheck,
  Sliders,
  Sparkles,
  Timer,
  Trash2,
} from 'lucide-react';
import { ConfirmModal } from '@/components/ConfirmModal';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { SectionTabs } from '@/components/SectionTabs';
import { CompletenessBadge } from '@/components/StatusBadge';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import {
  buildCustomMockExam,
  buildMockExamFromOriginal,
  buildSimulatedMockExam,
  compareExamAttempts,
  createExamAttemptRecord,
  dedupeCanonicalQuestions,
  evaluateExamAttempt,
  getEffectiveExamCompleteness,
  getExamCountdownState,
  type BuiltMockExam,
} from '@/core/engine';
import {
  SUBJECT_REGISTRY,
  type Difficulty,
  type ExamAttemptRecord,
  type ExamScoreSnapshot,
  type OriginalExam,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import {
  compareSemestersDesc,
  formatDateVi,
  formatDurationSeconds,
  formatSemesterLabel,
  matchesVietnameseSearch,
} from '@/core/utils';
import {
  VERIFICATION_LABELS,
  sanitizeStudentText,
  stripSubjectPrefix,
} from '@/core/utils/studentText';
import { db, observeClosedExamAttempts, saveExamAttemptAtomic } from '@/storage/db';
import './exams.css';

// Shared preset constants referenced by both presets and UI selects (REG-010).
export const QUESTION_COUNT_OPTIONS = [10, 15, 20, 25, 30, 40, 50, 60] as const;
export const DURATION_OPTIONS = [15, 20, 30, 45, 60, 75, 90, 120] as const;

const ATTEMPT_OPTS_PREFIX = 'exam-studio:mock-opts:';

interface StoredAttemptClientOptions {
  readonly autoSubmitOnTimeout: boolean;
  readonly optionOrderByQuestion: Readonly<Record<string, string[]>>;
  readonly durationIsEstimated: boolean;
  readonly shuffleQuestions: boolean;
  readonly shuffleOptions: boolean;
}

function persistAttemptClientOptions(
  attemptId: string,
  options: StoredAttemptClientOptions,
): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(
      `${ATTEMPT_OPTS_PREFIX}${attemptId}`,
      JSON.stringify(options),
    );
  } catch {
    // Non-fatal in private/restricted storage contexts
  }
}

function removeAttemptClientOptions(attemptId: string): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.removeItem(`${ATTEMPT_OPTS_PREFIX}${attemptId}`);
  } catch {
    // Ignore storage cleanup errors
  }
}

const DIFFICULTY_OPTIONS: ReadonlyArray<{ readonly value: Difficulty; readonly label: string }> = [
  { value: 'FOUNDATION', label: 'Nền tảng' },
  { value: 'STANDARD', label: 'Chuẩn' },
  { value: 'ADVANCED', label: 'Nâng cao' },
  { value: 'UNCLASSIFIED', label: 'Chưa phân loại' },
];

type SetupMode = 'simulated' | 'original_exam' | 'custom';
type HistoryFilter = 'all' | 'original_exam' | 'custom';

function formatDateTimeVi(tsMs: number): string {
  const date = new Date(tsMs);
  const d = formatDateVi(date);
  const hh = String(date.getHours()).padStart(2, '0');
  const mm = String(date.getMinutes()).padStart(2, '0');
  return `${d} · ${hh}:${mm}`;
}

function formatSemesterShort(semester: string): string {
  return formatSemesterLabel(semester);
}

function formatSimulatedTen(snapshot: ExamScoreSnapshot): string {
  if (snapshot.verifiedTotal <= 0) return '—';
  const score = Math.round((snapshot.verifiedCorrect / snapshot.verifiedTotal) * 1000) / 100;
  return `${score.toFixed(2)}/10`;
}

function createAttemptSeed(): number {
  return ((Date.now() & 0xffffffff) ^ Math.floor(Math.random() * 0x7fffffff)) >>> 0;
}

function getExamDefaultDuration(exam: OriginalExam): number {
  if (exam.durationMinutes !== undefined) return exam.durationMinutes;
  return Math.max(15, Math.min(90, Math.ceil(exam.actualQuestionCount * 1.5)));
}

function cleanExamTitle(title: string, subjectId: SubjectId): string {
  return stripSubjectPrefix(sanitizeStudentText(title), subjectId);
}

export interface MockExamPageProps {
  subjectId?: SubjectId;
  pack?: SubjectPack;
}

export function MockExamPage({
  subjectId: propSubjectId,
  pack: propPack,
}: MockExamPageProps = {}) {
  const params = useParams<{ subjectId?: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const subjectId = propSubjectId ?? parseSubjectId(params.subjectId);
  const { dataVersion, pushToast } = useApp();

  const packState = useSubjectPack(subjectId, {
    enabled: propPack === undefined && subjectId !== null,
  });
  const pack = propPack ?? packState.pack;

  const queryExamId = searchParams.get('exam');

  // Active & historical attempts from Dexie
  const [inProgressAttempts, setInProgressAttempts] = useState<ExamAttemptRecord[]>([]);
  const [closedAttempts, setClosedAttempts] = useState<ExamAttemptRecord[]>([]);
  const [nowMs, setNowMs] = useState<number>(() => Date.now());
  const [discardTarget, setDiscardTarget] = useState<ExamAttemptRecord | null>(null);
  const [starting, setStarting] = useState(false);

  const simulatedProfile = subjectId ? SUBJECT_REGISTRY[subjectId].mockExamProfile : undefined;

  // Setup mode state
  const [setupMode, setSetupMode] = useState<SetupMode>(() =>
    queryExamId ? 'original_exam' : simulatedProfile ? 'simulated' : 'original_exam',
  );

  // Mode S: Simulated Blueprint Profile (IT3100 OOP: 40–45 MCQ + 1–2 written / 60–70 min)
  const [simMcqCount, setSimMcqCount] = useState<number>(
    simulatedProfile?.defaultMcqCount ?? 45,
  );
  const [simWrittenCount, setSimWrittenCount] = useState<number>(
    simulatedProfile?.defaultWrittenCount ?? 2,
  );
  const [simDurationMinutes, setSimDurationMinutes] = useState<number>(
    simulatedProfile?.defaultDurationMinutes ?? 70,
  );
  const [simShuffleOptions, setSimShuffleOptions] = useState(true);
  const [simAutoSubmit, setSimAutoSubmit] = useState(true);

  // Mode A: Original Exam config
  const [selectedExamId, setSelectedExamId] = useState<string>(queryExamId ?? '');
  const [examSearch, setExamSearch] = useState('');
  const [origShuffleQuestions, setOrigShuffleQuestions] = useState(false);
  const [origShuffleOptions, setOrigShuffleOptions] = useState(false);
  const [origUseCustomDuration, setOrigUseCustomDuration] = useState(false);
  const [origDurationMinutes, setOrigDurationMinutes] = useState<number>(60);
  const [origAutoSubmit, setOrigAutoSubmit] = useState(true);

  // Mode B: Custom Mock config (preserves explicit user counts/durations verbatim per REG-010)
  const [selectedChapterIds, setSelectedChapterIds] = useState<string[]>([]);
  const [selectedTopicIds, setSelectedTopicIds] = useState<string[]>([]);
  const [selectedDifficulties, setSelectedDifficulties] = useState<Difficulty[]>([]);
  const [requestedCount, setRequestedCount] = useState<number>(20);
  const [customDurationMinutes, setCustomDurationMinutes] = useState<number>(30);
  const [customShuffleOptions, setCustomShuffleOptions] = useState(true);
  const [customAutoSubmit, setCustomAutoSubmit] = useState(true);
  const [customTitle, setCustomTitle] = useState('');
  const [useBlueprintQuotas, setUseBlueprintQuotas] = useState(false);

  // History filter & optional 2-attempt comparison (NEW-011)
  const [historyFilter, setHistoryFilter] = useState<HistoryFilter>('all');
  const [compareOpen, setCompareOpen] = useState(false);
  const [compareIdA, setCompareIdA] = useState('');
  const [compareIdB, setCompareIdB] = useState('');

  // Reset state immediately on subjectId switch (strict subject isolation).
  useEffect(() => {
    setInProgressAttempts([]);
    setClosedAttempts([]);
    setDiscardTarget(null);
    setExamSearch('');
    setOrigShuffleQuestions(false);
    setOrigShuffleOptions(false);
    setOrigUseCustomDuration(false);
    setSelectedChapterIds([]);
    setSelectedTopicIds([]);
    setSelectedDifficulties([]);
    setCustomShuffleOptions(true);
    setCustomAutoSubmit(true);
    setCustomTitle('');
    setUseBlueprintQuotas(false);
    setHistoryFilter('all');
    setCompareOpen(false);
    setCompareIdA('');
    setCompareIdB('');
    const profile = subjectId ? SUBJECT_REGISTRY[subjectId].mockExamProfile : undefined;
    if (profile) {
      setSimMcqCount(profile.defaultMcqCount);
      setSimWrittenCount(profile.defaultWrittenCount);
      setSimDurationMinutes(profile.defaultDurationMinutes);
      setSimShuffleOptions(true);
      setSimAutoSubmit(true);
    }
    if (queryExamId) {
      setSetupMode('original_exam');
      setSelectedExamId(queryExamId);
    } else if (profile) {
      setSetupMode('simulated');
      setSelectedExamId('');
    } else {
      setSetupMode('original_exam');
      setSelectedExamId('');
    }
  }, [subjectId, queryExamId]);

  // Synchronize default selected exam & duration once pack loads.
  const availableExams = useMemo(() => {
    if (!pack || !subjectId) return [];
    return pack.exams
      .filter((e) => e.subjectId === subjectId && e.actualQuestionCount > 0)
      .slice()
      .sort(
        (a, b) =>
          compareSemestersDesc(a.semester, b.semester) || a.title.localeCompare(b.title, 'vi'),
      );
  }, [pack, subjectId]);

  useEffect(() => {
    if (!pack || !subjectId) return;
    if (queryExamId && availableExams.some((e) => e.id === queryExamId)) {
      const target = availableExams.find((e) => e.id === queryExamId);
      setSetupMode('original_exam');
      setSelectedExamId(queryExamId);
      if (target) {
        setOrigUseCustomDuration(false);
        setOrigDurationMinutes(getExamDefaultDuration(target));
      }
      return;
    }
    if (!selectedExamId || !availableExams.some((e) => e.id === selectedExamId)) {
      const first = availableExams[0];
      if (first) {
        setSelectedExamId(first.id);
        setOrigUseCustomDuration(false);
        setOrigDurationMinutes(getExamDefaultDuration(first));
      } else {
        setSelectedExamId('');
        setSetupMode('custom');
      }
    }
  }, [pack, subjectId, availableExams, queryExamId, selectedExamId]);

  // Load in-progress attempts & observe closed attempts for active subjectId.
  const loadInProgress = useCallback(async () => {
    if (!subjectId) {
      setInProgressAttempts([]);
      return;
    }
    try {
      const rows = await db.examAttempts
        .where('[subjectId+status]')
        .equals([subjectId, 'in_progress'])
        .toArray();
      rows.sort((a, b) => b.updatedAt - a.updatedAt);
      setInProgressAttempts(rows);
    } catch {
      setInProgressAttempts([]);
    }
  }, [subjectId]);

  useEffect(() => {
    let cancelled = false;
    if (!subjectId) {
      setInProgressAttempts([]);
      setClosedAttempts([]);
      return undefined;
    }

    void db.examAttempts
      .where('[subjectId+status]')
      .equals([subjectId, 'in_progress'])
      .toArray()
      .then((rows) => {
        if (cancelled) return;
        rows.sort((a, b) => b.updatedAt - a.updatedAt);
        setInProgressAttempts(rows);
      })
      .catch(() => {
        if (!cancelled) setInProgressAttempts([]);
      });

    const unsubscribe = observeClosedExamAttempts(subjectId, (rows) => {
      if (cancelled) return;
      const sorted = rows
        .filter((r) => r.subjectId === subjectId)
        .slice()
        .sort((a, b) => (b.submittedAt ?? b.updatedAt) - (a.submittedAt ?? a.updatedAt));
      setClosedAttempts(sorted);
    });

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [subjectId, dataVersion]);

  // Live 1s countdown ticker ONLY when there is an active in-progress attempt.
  useEffect(() => {
    if (inProgressAttempts.length === 0) return undefined;
    setNowMs(Date.now());
    const id = window.setInterval(() => {
      setNowMs(Date.now());
    }, 1000);
    return () => window.clearInterval(id);
  }, [inProgressAttempts.length]);

  const filteredExamPicker = useMemo(() => {
    const q = examSearch.trim();
    if (!q) return availableExams;
    return availableExams.filter((exam) =>
      matchesVietnameseSearch(
        `${exam.title} ${exam.semester} ${exam.examCode ?? ''} ${exam.id}`,
        q,
      ),
    );
  }, [availableExams, examSearch]);

  const selectedExam = useMemo(
    () => availableExams.find((e) => e.id === selectedExamId) ?? null,
    [availableExams, selectedExamId],
  );

  // Preview of original exam mock build
  const originalPreview = useMemo<BuiltMockExam | null>(() => {
    if (!pack || !selectedExam) return null;
    return buildMockExamFromOriginal(selectedExam, pack.questions, {
      shuffleQuestions: origShuffleQuestions,
      shuffleOptions: origShuffleOptions,
      durationMinutesOverride: origUseCustomDuration ? origDurationMinutes : undefined,
    });
  }, [
    pack,
    selectedExam,
    origShuffleQuestions,
    origShuffleOptions,
    origUseCustomDuration,
    origDurationMinutes,
  ]);

  // Sorted chapters & pool stats for custom mode
  const chapters = useMemo(() => {
    if (!pack || !subjectId) return [];
    return pack.chapters
      .filter((c) => c.subjectId === subjectId)
      .slice()
      .sort((a, b) => a.order - b.order);
  }, [pack, subjectId]);

  const chapterPoolCounts = useMemo(() => {
    const map = new Map<string, { verified: number; provisional: number; ungraded: number }>();
    if (!pack || !subjectId) return map;
    const subjectQuestions = pack.questions.filter((q) => q.subjectId === subjectId);
    const { canonical: dedupedSubject } = dedupeCanonicalQuestions(subjectQuestions);
    for (const q of dedupedSubject) {
      const cur = map.get(q.chapterId) ?? { verified: 0, provisional: 0, ungraded: 0 };
      if (q.verificationStatus === 'VERIFIED') cur.verified += 1;
      else if (q.verificationStatus === 'PROVISIONAL') cur.provisional += 1;
      else cur.ungraded += 1;
      map.set(q.chapterId, cur);
    }
    return map;
  }, [pack, subjectId]);

  const visibleTopics = useMemo(() => {
    const selectedSet = new Set(selectedChapterIds);
    const activeChapters =
      selectedSet.size > 0 ? chapters.filter((c) => selectedSet.has(c.id)) : chapters;
    return activeChapters.flatMap((c) => c.topics.slice().sort((a, b) => a.order - b.order));
  }, [chapters, selectedChapterIds]);

  const topicPoolCounts = useMemo(() => {
    const map = new Map<string, { verified: number; provisional: number }>();
    if (!pack || !subjectId) return map;
    const subjectQuestions = pack.questions.filter((q) => q.subjectId === subjectId);
    const { canonical: dedupedSubject } = dedupeCanonicalQuestions(subjectQuestions);
    for (const q of dedupedSubject) {
      const cur = map.get(q.topicId) ?? { verified: 0, provisional: 0 };
      if (q.verificationStatus === 'VERIFIED') cur.verified += 1;
      else if (q.verificationStatus === 'PROVISIONAL') cur.provisional += 1;
      map.set(q.topicId, cur);
    }
    return map;
  }, [pack, subjectId]);

  // Exact eligible pool matching custom criteria: strict VERIFIED-only with 16-pair canonical dedupe.
  const customPoolStats = useMemo(() => {
    if (!pack || !subjectId) {
      return {
        rawVerified: 0,
        verified: 0,
        collapsedDuplicates: 0,
        provisional: 0,
        excludedUngraded: 0,
        totalEligible: 0,
      };
    }
    const chSet = selectedChapterIds.length > 0 ? new Set(selectedChapterIds) : null;
    const tpSet = selectedTopicIds.length > 0 ? new Set(selectedTopicIds) : null;
    const diffSet = selectedDifficulties.length > 0 ? new Set(selectedDifficulties) : null;

    const matchingVerified = [];
    let provisional = 0;
    let excludedUngraded = 0;

    for (const q of pack.questions) {
      if (q.subjectId !== subjectId) continue;
      if (chSet && !chSet.has(q.chapterId)) continue;
      if (tpSet && !tpSet.has(q.topicId)) continue;
      if (diffSet && !diffSet.has(q.difficulty)) continue;

      if (q.verificationStatus === 'VERIFIED') matchingVerified.push(q);
      else if (q.verificationStatus === 'PROVISIONAL') provisional += 1;
      else excludedUngraded += 1;
    }

    const { canonical, collapsedCount } = dedupeCanonicalQuestions(matchingVerified);
    return {
      rawVerified: matchingVerified.length,
      verified: canonical.length,
      collapsedDuplicates: collapsedCount,
      provisional,
      excludedUngraded,
      totalEligible: canonical.length,
    };
  }, [pack, subjectId, selectedChapterIds, selectedTopicIds, selectedDifficulties]);

  const normalizedRequestedCount = Math.max(0, Math.floor(requestedCount));
  const hasShortfall =
    customPoolStats.totalEligible > 0 && normalizedRequestedCount > customPoolStats.totalEligible;
  const hasCustomFilters =
    selectedChapterIds.length > 0 ||
    selectedTopicIds.length > 0 ||
    selectedDifficulties.length > 0;

  const handleSelectExam = (exam: OriginalExam) => {
    setSelectedExamId(exam.id);
    setOrigUseCustomDuration(false);
    setOrigDurationMinutes(getExamDefaultDuration(exam));
    const nextParams = new URLSearchParams(searchParams);
    nextParams.set('exam', exam.id);
    setSearchParams(nextParams, { replace: true });
  };

  const handleToggleChapter = (chapterId: string) => {
    setUseBlueprintQuotas(false);
    setSelectedChapterIds((prev) => {
      const exists = prev.includes(chapterId);
      const next = exists ? prev.filter((id) => id !== chapterId) : [...prev, chapterId];
      // Drop selected topics that no longer belong to active chapters.
      if (next.length > 0) {
        const nextSet = new Set(next);
        const validTopics = new Set(
          chapters
            .filter((c) => nextSet.has(c.id))
            .flatMap((c) => c.topics.map((t) => t.id)),
        );
        setSelectedTopicIds((prevTopics) => prevTopics.filter((tid) => validTopics.has(tid)));
      }
      return next;
    });
  };

  const handleToggleTopic = (topicId: string) => {
    setUseBlueprintQuotas(false);
    setSelectedTopicIds((prev) =>
      prev.includes(topicId) ? prev.filter((id) => id !== topicId) : [...prev, topicId],
    );
  };

  const handleToggleDifficulty = (diff: Difficulty) => {
    setUseBlueprintQuotas(false);
    setSelectedDifficulties((prev) =>
      prev.includes(diff) ? prev.filter((d) => d !== diff) : [...prev, diff],
    );
  };

  const handleApplyBlueprint = () => {
    if (!pack) return;
    const bp = pack.manifest.defaultMockBlueprint;
    setSelectedChapterIds([]);
    setSelectedTopicIds([]);
    setSelectedDifficulties([]);
    setRequestedCount(bp.questionCount);
    setCustomDurationMinutes(bp.durationMinutes);
    setUseBlueprintQuotas(true);
    setCustomTitle(`Đề mô phỏng theo ma trận ${pack.manifest.courseCode}`);
    pushToast({
      tone: 'info',
      title: 'Đã áp dụng ma trận đề mặc định',
      description: `Mục tiêu ${bp.questionCount} câu · ${bp.durationMinutes} phút (tự động giới hạn theo quỹ câu khả dụng).`,
    });
  };

  const launchAttempt = async (
    built: BuiltMockExam,
    opts: {
      autoSubmitOnTimeout: boolean;
      shuffleQuestions: boolean;
      shuffleOptions: boolean;
    },
  ) => {
    if (!subjectId || built.questionOrder.length === 0 || starting) return;
    setStarting(true);
    try {
      const record = createExamAttemptRecord(built, {
        accessMode: 'strict_exam',
        nowMs: Date.now(),
      });
      await saveExamAttemptAtomic(record, null);
      persistAttemptClientOptions(record.attemptId, {
        autoSubmitOnTimeout: opts.autoSubmitOnTimeout,
        optionOrderByQuestion: built.optionOrderByQuestion,
        durationIsEstimated: built.durationIsEstimated,
        shuffleQuestions: opts.shuffleQuestions,
        shuffleOptions: opts.shuffleOptions,
      });
      navigate(routes.subjectMockAttempt(subjectId, record.attemptId, { mode: 'take' }));
    } catch (err) {
      pushToast({
        tone: 'error',
        title: 'Không thể khởi tạo phiên thi thử',
        description: err instanceof Error ? err.message : 'Vui lòng thử lại.',
      });
    } finally {
      setStarting(false);
    }
  };

  const simulatedPreview = useMemo<BuiltMockExam | null>(() => {
    if (!pack || !subjectId || !simulatedProfile) return null;
    return buildSimulatedMockExam(pack.questions, {
      subjectId,
      mcqCount: simMcqCount,
      writtenCount: simWrittenCount,
      durationMinutes: simDurationMinutes,
      includeProvisional: false,
      shuffleOptions: simShuffleOptions,
      seed: 1337,
    });
  }, [
    pack,
    subjectId,
    simulatedProfile,
    simMcqCount,
    simWrittenCount,
    simDurationMinutes,
    simShuffleOptions,
  ]);

  const handleStartSimulatedMock = async () => {
    if (!pack || !subjectId || !simulatedProfile) return;
    const seed = createAttemptSeed();
    const built = buildSimulatedMockExam(pack.questions, {
      subjectId,
      mcqCount: simMcqCount,
      writtenCount: simWrittenCount,
      durationMinutes: simDurationMinutes,
      includeProvisional: false,
      shuffleOptions: simShuffleOptions,
      seed,
    });
    if (built.actualCount === 0) {
      pushToast({
        tone: 'warning',
        title: 'Chưa đủ câu hỏi đã xác minh',
        description:
          'Ngân hàng câu hỏi đã xác minh hiện chưa đủ để tạo đề mô phỏng. Hệ thống không tự động bù bằng câu chưa xác minh.',
      });
      return;
    }
    await launchAttempt(built, {
      autoSubmitOnTimeout: simAutoSubmit,
      shuffleQuestions: true,
      shuffleOptions: simShuffleOptions,
    });
  };

  const handleStartOriginalMock = async () => {
    if (!pack || !selectedExam || !subjectId) return;
    // UX-016: clean up any untouched (0-answered) duplicate in-progress attempt for the same exam
    const untouchedDupes = inProgressAttempts.filter((att) => {
      if (att.mode !== 'original_exam' || att.examId !== selectedExam.id) return false;
      const hasChoice = Object.values(att.answers).some((arr) => arr.length > 0);
      const hasText = Object.values(att.textAnswers ?? {}).some((t) => t.trim().length > 0);
      return !hasChoice && !hasText;
    });
    for (const stale of untouchedDupes) {
      try {
        await db.examAttempts.delete(stale.attemptId);
        removeAttemptClientOptions(stale.attemptId);
      } catch {
        // Non-fatal cleanup
      }
    }

    const seed = createAttemptSeed();
    const built = buildMockExamFromOriginal(selectedExam, pack.questions, {
      shuffleQuestions: origShuffleQuestions,
      shuffleOptions: origShuffleOptions,
      seed,
      durationMinutesOverride: origUseCustomDuration ? origDurationMinutes : undefined,
    });
    await launchAttempt(built, {
      autoSubmitOnTimeout: origAutoSubmit,
      shuffleQuestions: origShuffleQuestions,
      shuffleOptions: origShuffleOptions,
    });
  };

  const handleStartCustomMock = async () => {
    if (!pack || !subjectId || normalizedRequestedCount <= 0 || customPoolStats.totalEligible <= 0 || hasShortfall) {
      return;
    }
    const seed = createAttemptSeed();
    const built = buildCustomMockExam(pack.questions, {
      subjectId,
      chapterIds: selectedChapterIds.length > 0 ? selectedChapterIds : undefined,
      topicIds: selectedTopicIds.length > 0 ? selectedTopicIds : undefined,
      difficulty: selectedDifficulties.length > 0 ? selectedDifficulties : undefined,
      count: normalizedRequestedCount,
      durationMinutes: customDurationMinutes,
      includeProvisional: false,
      chapterQuotas: useBlueprintQuotas
        ? pack.manifest.defaultMockBlueprint.chapterQuotas
        : undefined,
      shuffleOptions: customShuffleOptions,
      seed,
      title: customTitle.trim() || undefined,
    });
    await launchAttempt(built, {
      autoSubmitOnTimeout: customAutoSubmit,
      shuffleQuestions: true,
      shuffleOptions: customShuffleOptions,
    });
  };

  const handleRetakeAttempt = async (previous: ExamAttemptRecord) => {
    if (!pack || !subjectId) return;
    if (previous.mode === 'original_exam' && previous.examId) {
      const targetExam = pack.exams.find(
        (e) => e.id === previous.examId && e.subjectId === subjectId,
      );
      if (targetExam) {
        const built = buildMockExamFromOriginal(targetExam, pack.questions, {
          shuffleQuestions: false,
          shuffleOptions: false,
          seed: createAttemptSeed(),
          durationMinutesOverride: previous.durationMinutes,
        });
        await launchAttempt(built, {
          autoSubmitOnTimeout: true,
          shuffleQuestions: false,
          shuffleOptions: false,
        });
        return;
      }
    }

    // Retake custom/blueprint attempt: strictly keep unique VERIFIED questions in current pack.
    const qMap = new Map(
      pack.questions.filter((q) => q.subjectId === subjectId).map((q) => [q.id, q]),
    );
    const verifiedPrevious = previous.questionOrder
      .map((qid) => qMap.get(qid))
      .filter((q): q is NonNullable<typeof q> => q !== undefined && q.verificationStatus === 'VERIFIED');
    const { canonical: dedupedRetake } = dedupeCanonicalQuestions(verifiedPrevious);
    const retakeOrder = dedupedRetake.map((q) => q.id);
    if (retakeOrder.length === 0) {
      pushToast({
        tone: 'warning',
        title: 'Không thể thi lại đề cũ',
        description: `Không còn câu ${VERIFICATION_LABELS.VERIFIED.toLowerCase()} nào của lần thi này trong gói dữ liệu hiện tại.`,
      });
      return;
    }
    const droppedCount = previous.questionOrder.length - retakeOrder.length;
    if (droppedCount > 0) {
      pushToast({
        tone: 'info',
        title: `Đã loại ${droppedCount} câu khỏi lượt thi lại`,
        description: `Chỉ giữ ${retakeOrder.length} câu ${VERIFICATION_LABELS.VERIFIED.toLowerCase()} duy nhất (đã bỏ câu không còn xác minh hoặc bản sao trùng).`,
      });
    }
    const optionOrder: Record<string, string[]> = {};
    for (const q of dedupedRetake) {
      optionOrder[q.id] = q.options.map((o) => o.id);
    }
    const built: BuiltMockExam = {
      mode: previous.mode,
      subjectId,
      examId: previous.examId,
      title: previous.title,
      durationMinutes: previous.durationMinutes,
      durationIsEstimated: false,
      includeProvisional: false,
      questionOrder: retakeOrder,
      optionOrderByQuestion: optionOrder,
      verifiedIds: retakeOrder.slice(),
      provisionalIds: [],
      ungradedReviewOnlyIds: [],
      missingQuestionIds: [],
      requestedCount: previous.questionOrder.length,
      actualCount: retakeOrder.length,
      shortfallCount: Math.max(0, previous.questionOrder.length - retakeOrder.length),
      bannerCounts: {
        total: retakeOrder.length,
        verified: retakeOrder.length,
        provisional: 0,
        conflicting: 0,
        unverified: 0,
        ungradedReviewOnly: 0,
      },
      bannerNoticeVi: null,
      seed: createAttemptSeed(),
    };
    await launchAttempt(built, {
      autoSubmitOnTimeout: true,
      shuffleQuestions: false,
      shuffleOptions: false,
    });
  };

  const handleConfirmDiscard = async () => {
    if (!discardTarget) return;
    try {
      await db.examAttempts.delete(discardTarget.attemptId);
      removeAttemptClientOptions(discardTarget.attemptId);
      setDiscardTarget(null);
      await loadInProgress();
      pushToast({
        tone: 'info',
        title: 'Đã hủy phiên thi đang làm dở',
      });
    } catch {
      pushToast({
        tone: 'error',
        title: 'Không thể xóa phiên thi dở',
      });
    }
  };

  // Snapshot lookup shared by history rows & 2-attempt comparison (NEW-011).
  const snapshotByAttempt = useMemo(() => {
    const map = new Map<string, ExamScoreSnapshot>();
    if (!pack) return map;
    for (const att of closedAttempts) {
      if (att.snapshot) {
        map.set(att.attemptId, att.snapshot);
      } else {
        map.set(
          att.attemptId,
          evaluateExamAttempt(att, pack.questions, pack.chapters).snapshot,
        );
      }
    }
    return map;
  }, [closedAttempts, pack]);

  // Keep selected comparison pair valid whenever closed attempts update.
  useEffect(() => {
    if (closedAttempts.length < 2) {
      setCompareOpen(false);
      setCompareIdA('');
      setCompareIdB('');
      return;
    }
    const ids = new Set(closedAttempts.map((a) => a.attemptId));
    const latestId = closedAttempts[0]?.attemptId ?? '';
    const secondId = closedAttempts[1]?.attemptId ?? '';
    setCompareIdA((prev) => (prev && ids.has(prev) ? prev : latestId));
    setCompareIdB((prev) => (prev && ids.has(prev) ? prev : secondId));
  }, [closedAttempts]);

  const chapterTitleById = useMemo(() => {
    const map = new Map<string, string>();
    for (const ch of chapters) {
      map.set(ch.id, ch.code ? `${ch.code}: ${ch.title}` : `Ch.${ch.order}: ${ch.title}`);
    }
    return map;
  }, [chapters]);

  const pairComparison = useMemo(() => {
    if (!compareOpen || closedAttempts.length < 2 || !compareIdA || !compareIdB) {
      return null;
    }
    if (compareIdA === compareIdB) return null;
    const attA = closedAttempts.find((a) => a.attemptId === compareIdA);
    const attB = closedAttempts.find((a) => a.attemptId === compareIdB);
    if (!attA || !attB) return null;
    const snapA = snapshotByAttempt.get(attA.attemptId);
    const snapB = snapshotByAttempt.get(attB.attemptId);
    if (!snapA || !snapB) return null;
    const diff = compareExamAttempts(snapA, snapB);
    const chapterRows = [
      ...diff.improvedChapters,
      ...diff.regressedChapters,
      ...diff.unchangedChapters,
    ].sort((x, y) => {
      const ox = chapters.findIndex((c) => c.id === x.chapterId);
      const oy = chapters.findIndex((c) => c.id === y.chapterId);
      const sx = ox >= 0 ? ox : Number.MAX_SAFE_INTEGER;
      const sy = oy >= 0 ? oy : Number.MAX_SAFE_INTEGER;
      return sx - sy || x.chapterId.localeCompare(y.chapterId);
    });
    return { attA, attB, snapA, snapB, diff, chapterRows };
  }, [compareOpen, closedAttempts, compareIdA, compareIdB, snapshotByAttempt, chapters]);

  // Enrich closed attempts with snapshots & delta vs previous attempt of same exam/mode.
  const historyRows = useMemo(() => {
    if (!pack) return [];

    return closedAttempts
      .map((att, idx) => {
        const snapshot = snapshotByAttempt.get(att.attemptId);
        // Find previous attempt (older -> higher index in descending list) of same examId or same mode.
        const prev = closedAttempts.slice(idx + 1).find((candidate) => {
          if (att.mode === 'original_exam' && att.examId) {
            return candidate.mode === 'original_exam' && candidate.examId === att.examId;
          }
          return candidate.mode === att.mode;
        });
        const prevSnap = prev ? snapshotByAttempt.get(prev.attemptId) : undefined;
        const comparison =
          snapshot && prevSnap ? compareExamAttempts(snapshot, prevSnap) : null;
        return {
          attempt: att,
          snapshot,
          deltaPercent: comparison?.deltaOfficialPercent ?? null,
          hasPrevious: Boolean(prev),
        };
      })
      .filter((row) => {
        if (historyFilter === 'all') return true;
        if (historyFilter === 'original_exam') return row.attempt.mode === 'original_exam';
        return row.attempt.mode === 'custom' || row.attempt.mode === 'blueprint';
      });
  }, [closedAttempts, pack, historyFilter, snapshotByAttempt]);

  if (!subjectId) {
    return <Navigate to={routes.home()} replace />;
  }

  const subjectMeta = SUBJECT_REGISTRY[subjectId];

  if (!propPack && packState.loading) {
    return (
      <div className="page-container ex-page">
        <LoadingSkeleton variant="heading" width="44%" label="Đang tải phòng thi thử…" />
        <LoadingSkeleton variant="card" lines={5} />
      </div>
    );
  }

  if ((!propPack && packState.error) || !pack) {
    return (
      <div className="page-container ex-page">
        <EmptyState
          icon={<AlertTriangle size={28} />}
          title="Chưa thể tải cấu hình thi thử"
          description={
            packState.error ??
            `Gói dữ liệu môn ${subjectMeta.courseCode} hiện chưa sẵn sàng.`
          }
          action={
            <button type="button" className="ex-btn ex-btn--primary" onClick={packState.retry}>
              <RotateCcw size={15} aria-hidden="true" />
              Thử tải lại
            </button>
          }
        />
      </div>
    );
  }

  const renderDeltaBadge = (delta: number | null) => {
    if (delta === null) {
      return <span className="ex-muted ex-mono">—</span>;
    }
    if (delta > 0) {
      return (
        <span className="ex-delta ex-delta--up" title="So với lần thi liền trước cùng đề/chế độ">
          <ArrowUpRight size={12} aria-hidden="true" />+{delta.toFixed(1)}%
        </span>
      );
    }
    if (delta < 0) {
      return (
        <span className="ex-delta ex-delta--down" title="So với lần thi liền trước cùng đề/chế độ">
          <ArrowDownRight size={12} aria-hidden="true" />
          {delta.toFixed(1)}%
        </span>
      );
    }
    return (
      <span className="ex-delta ex-delta--flat" title="Bằng lần thi liền trước cùng đề/chế độ">
        <Minus size={11} aria-hidden="true" />
        0.0%
      </span>
    );
  };

  const sectionTabs = [
    {
      id: 'exams',
      label: 'Đề thi gốc',
      to: routes.subjectExams(subjectId),
      active: false,
    },
    {
      id: 'mock',
      label: 'Thi thử',
      to: routes.subjectMock(subjectId),
      active: true,
    },
  ] as const;

  const selectedDefaultDuration = selectedExam ? getExamDefaultDuration(selectedExam) : null;
  const originalDurationChoices =
    selectedDefaultDuration !== null &&
    !(DURATION_OPTIONS as readonly number[]).includes(selectedDefaultDuration)
      ? [...DURATION_OPTIONS, selectedDefaultDuration].sort((a, b) => a - b)
      : [...DURATION_OPTIONS];

  const mergedOriginalSummaryNotice = (() => {
    if (!selectedExam || !originalPreview) return null;
    const notes: string[] = [];
    const { verified, provisional, conflicting, unverified, total } = originalPreview.bannerCounts;
    const ungraded = conflicting + unverified;
    if (provisional > 0 || ungraded > 0) {
      const breakdown: string[] = [];
      if (provisional > 0) {
        breakdown.push(`${provisional} câu ${VERIFICATION_LABELS.PROVISIONAL.toLowerCase()} chấm tách riêng`);
      }
      if (conflicting > 0) {
        breakdown.push(`${conflicting} câu ${VERIFICATION_LABELS.CONFLICTING.toLowerCase()}`);
      }
      if (unverified > 0) {
        breakdown.push(`${unverified} câu ${VERIFICATION_LABELS.UNVERIFIED.toLowerCase()}`);
      }
      notes.push(
        `Đề có ${verified}/${total} câu ${VERIFICATION_LABELS.VERIFIED.toLowerCase()} tính vào điểm chính thức; ${breakdown.join(', ')}${ungraded > 0 ? ' (không bị chấm trừ điểm)' : ''}.`,
      );
    }
    const effectiveCompleteness = getEffectiveExamCompleteness(selectedExam);
    if (effectiveCompleteness !== 'COMPLETE') {
      notes.push(
        effectiveCompleteness === 'EXCERPT'
          ? 'Đây là bản trích đoạn một số câu từ đề gốc.'
          : selectedExam.expectedQuestionCount !== undefined &&
              selectedExam.actualQuestionCount < selectedExam.expectedQuestionCount
            ? `Đề hiện có ${selectedExam.actualQuestionCount}/${selectedExam.expectedQuestionCount} câu so với số câu dự kiến của đề gốc.`
            : 'Đây là đề khôi phục một phần, chưa đủ toàn bộ câu của đề gốc.',
      );
    }
    return notes.length > 0 ? notes.join(' ') : null;
  })();

  return (
    <div className="page-container ex-page">
      <SectionTabs ariaLabel="Đề thi và thi thử" items={sectionTabs} />

      <header className="ex-header ex-header--compact">
        <div className="ex-header__main">
          <h1 className="ex-title">Phòng thi thử mô phỏng</h1>
          <p className="ex-subtitle">
            Làm bài với đồng hồ đếm ngược tự khôi phục khi tải lại trang; gợi ý và đáp án được ẩn
            hoàn toàn cho tới khi nộp bài.
          </p>
        </div>
        <div className="ex-header__actions">
          <Link to={routes.subjectMistakes(subjectId)} className="ex-btn ex-btn--sm">
            <BookOpen size={14} aria-hidden="true" />
            Sổ tay lỗi sai
          </Link>
        </div>
      </header>

      {/* Compact inline resume strip — rendered only when an active timed attempt exists */}
      {inProgressAttempts.map((att) => {
        const cd = getExamCountdownState(att.deadlineAt, nowMs);
        const answeredCount = att.questionOrder.filter((qid) => {
          const sel = att.answers[qid];
          const txt = att.textAnswers?.[qid];
          return (sel && sel.length > 0) || (txt !== undefined && txt.trim().length > 0);
        }).length;
        const timerClass = cd.shouldAutoSubmit
          ? 'ex-timer ex-timer--compact ex-timer--expired'
          : cd.isUrgent1m
            ? 'ex-timer ex-timer--compact ex-timer--urgent'
            : cd.isWarning5m
              ? 'ex-timer ex-timer--compact ex-timer--warning'
              : 'ex-timer ex-timer--compact';

        return (
          <div
            key={att.attemptId}
            className="ex-resume-strip"
            role="status"
            aria-live="polite"
          >
            <div className="ex-resume-strip__info">
              <Timer size={16} className="ex-resume-strip__icon" aria-hidden="true" />
              <div className="ex-resume-strip__text">
                <span className="ex-resume-strip__title">
                  Đang làm dở: <strong>{cleanExamTitle(att.title, subjectId)}</strong>
                </span>
                <span className="ex-resume-strip__meta">
                  <span className="ex-mono">
                    {answeredCount}/{att.questionOrder.length}
                  </span>{' '}
                  câu
                  {att.flaggedQuestionIds.length > 0
                    ? ` · ${att.flaggedQuestionIds.length} phân vân`
                    : ''}
                  {cd.shouldAutoSubmit ? ' · Đã hết giờ, mở để nộp bài' : ''}
                </span>
              </div>
            </div>
            <div className="ex-resume-strip__actions">
              <span className={timerClass} aria-label={`Thời gian còn lại ${cd.formatted}`}>
                <Clock size={14} aria-hidden="true" />
                {cd.shouldAutoSubmit ? '00:00' : cd.formatted}
              </span>
              <Link
                to={routes.subjectMockAttempt(subjectId, att.attemptId, { mode: 'take' })}
                className="ex-btn ex-btn--primary ex-btn--sm"
              >
                <Play size={13} aria-hidden="true" />
                {cd.shouldAutoSubmit ? 'Mở & nộp bài' : 'Tiếp tục làm bài'}
              </Link>
              <button
                type="button"
                className="ex-btn ex-btn--ghost ex-btn--sm"
                onClick={() => setDiscardTarget(att)}
                title="Hủy bài thi đang làm dở"
              >
                <Trash2 size={14} aria-hidden="true" />
                Hủy
              </button>
            </div>
          </div>
        );
      })}

      {/* Mode Switcher Tabs */}
      <div className="ex-tabs-row">
        <div className="ex-tabs" role="tablist" aria-label="Chế độ tạo đề thi thử">
          {simulatedProfile && (
            <button
              type="button"
              role="tab"
              aria-selected={setupMode === 'simulated'}
              className={`ex-tab${setupMode === 'simulated' ? ' ex-tab--active' : ''}`}
              onClick={() => setSetupMode('simulated')}
            >
              <Sparkles size={15} aria-hidden="true" />
              Đề thi thử mô phỏng {subjectMeta.courseCode}
            </button>
          )}
          <button
            type="button"
            role="tab"
            aria-selected={setupMode === 'original_exam'}
            className={`ex-tab${setupMode === 'original_exam' ? ' ex-tab--active' : ''}`}
            onClick={() => setSetupMode('original_exam')}
          >
            <FileText size={15} aria-hidden="true" />
            Thi thử theo đề thật ({availableExams.length})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={setupMode === 'custom'}
            className={`ex-tab${setupMode === 'custom' ? ' ex-tab--active' : ''}`}
            onClick={() => setSetupMode('custom')}
          >
            <Sliders size={15} aria-hidden="true" />
            Thi thử tổng hợp tùy chỉnh
          </button>
        </div>
      </div>

      {/* MODE S: SIMULATED PROFILE (IT3100 OOP) */}
      {setupMode === 'simulated' && simulatedProfile ? (
        <div className="ex-config-grid" role="tabpanel">
          <div className="ex-config-section">
            <div className="ex-card">
              <div className="ex-nav-header" style={{ flexWrap: 'wrap', gap: '0.5rem' }}>
                <h2>Cấu hình đề thi thử mô phỏng {subjectMeta.courseCode}</h2>
                <span className="ex-badge ex-badge--warning ex-badge--wrap">
                  Cấu hình mô phỏng theo thông báo giảng viên — không phải quy định điểm chính thức
                </span>
              </div>

              <div className="ex-banner ex-banner--info" role="note">
                <ShieldCheck size={17} className="ex-banner__icon" aria-hidden="true" />
                <div className="ex-banner__body">
                  <span>{simulatedProfile.disclaimerVi}</span>
                </div>
              </div>

              <div className="ex-sim-controls">
                <div className="ex-field">
                  <label className="ex-field__label" htmlFor="sim-mcq-count">
                    Phần I — Số câu trắc nghiệm / trả lời ngắn ({simulatedProfile.mcqRange.min}–
                    {simulatedProfile.mcqRange.max} câu)
                  </label>
                  <select
                    id="sim-mcq-count"
                    className="ex-select"
                    value={simMcqCount}
                    onChange={(e) => setSimMcqCount(Number(e.target.value))}
                  >
                    {Array.from(
                      {
                        length: simulatedProfile.mcqRange.max - simulatedProfile.mcqRange.min + 1,
                      },
                      (_, i) => simulatedProfile.mcqRange.min + i,
                    ).map((n) => (
                      <option key={n} value={n}>
                        {n} câu{n === simulatedProfile.defaultMcqCount ? ' (Mặc định)' : ''}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="ex-field">
                  <label className="ex-field__label" htmlFor="sim-written-count">
                    Phần II — Số câu tự luận / viết mã ({simulatedProfile.writtenRange.min}–
                    {simulatedProfile.writtenRange.max} câu · Tự chấm barem)
                  </label>
                  <select
                    id="sim-written-count"
                    className="ex-select"
                    value={simWrittenCount}
                    onChange={(e) => setSimWrittenCount(Number(e.target.value))}
                  >
                    {Array.from(
                      {
                        length:
                          simulatedProfile.writtenRange.max -
                          simulatedProfile.writtenRange.min +
                          1,
                      },
                      (_, i) => simulatedProfile.writtenRange.min + i,
                    ).map((n) => (
                      <option key={n} value={n}>
                        {n} câu tự luận{n === simulatedProfile.defaultWrittenCount ? ' (Mặc định)' : ''}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="ex-field">
                  <label className="ex-field__label" htmlFor="sim-duration">
                    Thời lượng làm bài ({simulatedProfile.durationRange.min}–
                    {simulatedProfile.durationRange.max} phút)
                  </label>
                  <select
                    id="sim-duration"
                    className="ex-select"
                    value={simDurationMinutes}
                    onChange={(e) => setSimDurationMinutes(Number(e.target.value))}
                  >
                    {Array.from(
                      {
                        length:
                          Math.floor(
                            (simulatedProfile.durationRange.max -
                              simulatedProfile.durationRange.min) /
                              5,
                          ) + 1,
                      },
                      (_, i) => simulatedProfile.durationRange.min + i * 5,
                    ).map((m) => (
                      <option key={m} value={m}>
                        {m} phút{m === simulatedProfile.defaultDurationMinutes ? ' (Mặc định)' : ''}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <label className="ex-toggle-row">
                <input
                  type="checkbox"
                  checked={simShuffleOptions}
                  onChange={(e) => setSimShuffleOptions(e.target.checked)}
                />
                <span className="ex-toggle-row__text">
                  <span className="ex-toggle-row__title">Xáo trộn thứ tự phương án trắc nghiệm</span>
                  <span className="ex-toggle-row__desc">
                    Giữ nguyên thứ tự các câu có phương án phụ thuộc vị trí (ví dụ: “Tất cả đều đúng”).
                  </span>
                </span>
              </label>

              <label className="ex-toggle-row">
                <input
                  type="checkbox"
                  checked={simAutoSubmit}
                  onChange={(e) => setSimAutoSubmit(e.target.checked)}
                />
                <span className="ex-toggle-row__text">
                  <span className="ex-toggle-row__title">Tự động nộp bài khi hết giờ</span>
                  <span className="ex-toggle-row__desc">
                    Tự động chốt bài làm và mở lời giải + barem tự luận khi đồng hồ chạm 00:00.
                  </span>
                </span>
              </label>
            </div>
          </div>

          <aside className="ex-config-summary" aria-label="Tóm tắt đề thi thử mô phỏng">
            <h3>Tóm tắt đề mô phỏng</h3>
            <div className="ex-config-rows">
              <div className="ex-config-row">
                <span className="ex-config-row__k">Phần I — Khách quan (chỉ Đã xác minh)</span>
                <span className="ex-config-row__v" style={{ color: 'var(--success-fg)' }}>
                  {simulatedPreview?.mcqQuestionIds?.length ?? 0}/{simMcqCount} câu
                </span>
              </div>
              <div className="ex-config-row">
                <span className="ex-config-row__k">Phần II — Tự luận / Viết mã (Tự chấm)</span>
                <span className="ex-config-row__v">
                  {simulatedPreview?.writtenQuestionIds?.length ?? 0}/{simWrittenCount} câu
                </span>
              </div>
              <div className="ex-config-row">
                <span className="ex-config-row__k">Tổng câu trong đề</span>
                <span className="ex-config-row__v">
                  {simulatedPreview?.actualCount ?? 0} câu
                </span>
              </div>
              <div className="ex-config-row">
                <span className="ex-config-row__k">Thời lượng</span>
                <span className="ex-config-row__v">{simDurationMinutes} phút</span>
              </div>
              <div className="ex-config-row">
                <span className="ex-config-row__k">Chế độ phòng thi</span>
                <span className="ex-config-row__v">Đóng sách (ẩn gợi ý &amp; đáp án)</span>
              </div>
            </div>

            {simulatedPreview && simulatedPreview.shortfallCount > 0 ? (
              <div className="ex-summary-notice ex-summary-notice--warning" role="status">
                <AlertTriangle size={15} className="ex-summary-notice__icon" aria-hidden="true" />
                <span>
                  Thiếu câu đã xác minh:{' '}
                  {(simulatedPreview.mcqShortfallCount ?? 0) > 0
                    ? `thiếu ${simulatedPreview.mcqShortfallCount} câu khách quan`
                    : ''}
                  {(simulatedPreview.mcqShortfallCount ?? 0) > 0 &&
                  (simulatedPreview.writtenShortfallCount ?? 0) > 0
                    ? ' và '
                    : ''}
                  {(simulatedPreview.writtenShortfallCount ?? 0) > 0
                    ? `thiếu ${simulatedPreview.writtenShortfallCount} câu tự luận`
                    : ''}
                  . Hệ thống <strong>không tự động bù</strong> bằng câu chưa xác minh hoặc mâu thuẫn.
                </span>
              </div>
            ) : null}

            <button
              type="button"
              className="ex-btn ex-btn--primary ex-btn--lg"
              disabled={starting || !simulatedPreview || simulatedPreview.actualCount === 0}
              onClick={() => void handleStartSimulatedMock()}
            >
              <Play size={17} aria-hidden="true" />
              {starting
                ? 'Đang tạo đề…'
                : simulatedPreview && simulatedPreview.actualCount > 0
                  ? `Bắt đầu thi (${simulatedPreview.mcqQuestionIds?.length ?? 0} TN${
                      (simulatedPreview.writtenQuestionIds?.length ?? 0) > 0
                        ? ` + ${simulatedPreview.writtenQuestionIds?.length} TL`
                        : ''
                    })`
                  : 'Chưa đủ câu đã xác minh'}
            </button>
          </aside>
        </div>
      ) : /* MODE A: ORIGINAL EXAM */
      setupMode === 'original_exam' ? (
        availableExams.length === 0 ? (
          <EmptyState
            icon={<FileText size={28} />}
            title="Chưa có đề thật nào để thi thử"
            description="Hãy chuyển sang chế độ Thi thử tổng hợp tùy chỉnh từ ngân hàng câu hỏi đã xác minh."
            action={
              <button
                type="button"
                className="ex-btn ex-btn--primary"
                onClick={() => setSetupMode('custom')}
              >
                Chuyển sang đề tổng hợp
              </button>
            }
          />
        ) : (
          <div className="ex-config-grid" role="tabpanel">
            <div className="ex-config-section">
              <div className="ex-card">
                <div className="ex-nav-header">
                  <h2>1. Chọn đề gốc</h2>
                  <span className="ex-badge ex-badge--mono">{availableExams.length} đề</span>
                </div>

                {availableExams.length > 8 && (
                  <input
                    type="search"
                    className="ex-input"
                    value={examSearch}
                    onChange={(e) => setExamSearch(e.target.value)}
                    placeholder="Lọc nhanh theo tên đề, học kỳ, mã đề…"
                  />
                )}

                <div
                  className="ex-picker-list"
                  data-scrollable={filteredExamPicker.length > 10 ? 'true' : 'false'}
                  role="radiogroup"
                  aria-label="Danh sách đề gốc"
                >
                  {filteredExamPicker.map((exam) => {
                    const isSelected = exam.id === selectedExamId;
                    const dur = getExamDefaultDuration(exam);
                    const est = exam.durationMinutes === undefined || Boolean(exam.durationIsEstimated);
                    return (
                      <button
                        key={exam.id}
                        type="button"
                        role="radio"
                        aria-checked={isSelected}
                        className={`ex-picker-item${isSelected ? ' ex-picker-item--selected' : ''}`}
                        onClick={() => handleSelectExam(exam)}
                      >
                        <div className="ex-picker-item__top">
                          <span className="ex-picker-item__title">
                            {cleanExamTitle(exam.title, subjectId)}
                          </span>
                          <CompletenessBadge value={getEffectiveExamCompleteness(exam)} size="sm" compact />
                        </div>
                        <div className="ex-picker-item__meta">
                          <span>{formatSemesterShort(exam.semester)}</span>
                          {exam.examCode && <span className="ex-mono">Mã {exam.examCode}</span>}
                          <span className="ex-mono">
                            {exam.expectedQuestionCount !== undefined
                              ? `${exam.actualQuestionCount}/${exam.expectedQuestionCount} câu`
                              : `${exam.actualQuestionCount} câu`}
                          </span>
                          <span>
                            {dur} phút{est ? ' (ước tính)' : ''}
                          </span>
                        </div>
                      </button>
                    );
                  })}
                  {filteredExamPicker.length === 0 && (
                    <p className="ex-field__hint">Không tìm thấy đề phù hợp với từ khóa.</p>
                  )}
                </div>
              </div>

              <div className="ex-card">
                <h2>2. Tùy chọn làm bài</h2>

                <div className="ex-field">
                  <span className="ex-field__label">
                    Thời lượng làm bài (phút)
                    {selectedExam &&
                      !origUseCustomDuration &&
                      (selectedExam.durationMinutes === undefined ||
                        selectedExam.durationIsEstimated) && (
                        <span
                          className="ex-badge ex-badge--warning"
                          style={{ marginLeft: '0.5rem' }}
                        >
                          Thời lượng ước tính
                        </span>
                      )}
                  </span>
                  <div className="ex-preset-row">
                    {originalDurationChoices.map((mins) => {
                      const isDefault = selectedDefaultDuration === mins;
                      const isActive = isDefault
                        ? !origUseCustomDuration || origDurationMinutes === mins
                        : origUseCustomDuration && origDurationMinutes === mins;
                      return (
                        <button
                          key={mins}
                          type="button"
                          className={`ex-pill${isActive ? ' ex-pill--active' : ''}`}
                          onClick={() => {
                            setOrigUseCustomDuration(!isDefault);
                            setOrigDurationMinutes(mins);
                          }}
                        >
                          {isDefault ? `${mins}p (mặc định)` : `${mins}p`}
                        </button>
                      );
                    })}
                  </div>
                  <div style={{ maxWidth: '180px', marginTop: '0.35rem' }}>
                    <input
                      type="number"
                      min={1}
                      max={300}
                      className="ex-input ex-mono"
                      aria-label="Nhập số phút tùy chỉnh"
                      value={origDurationMinutes}
                      onChange={(e) => {
                        const val = Number.parseInt(e.target.value, 10);
                        if (Number.isFinite(val)) {
                          setOrigUseCustomDuration(true);
                          setOrigDurationMinutes(Math.max(1, Math.min(300, val)));
                        }
                      }}
                    />
                  </div>
                  {selectedExam &&
                    !origUseCustomDuration &&
                    (selectedExam.durationMinutes === undefined ||
                      selectedExam.durationIsEstimated) && (
                      <span className="ex-field__hint">
                        Đề gốc không ghi rõ thời lượng làm bài; thời gian mặc định là mức ước tính
                        để luyện tập và bạn có thể chỉnh lại tự do.
                      </span>
                    )}
                </div>

                <label className="ex-toggle-row">
                  <input
                    type="checkbox"
                    checked={origShuffleQuestions}
                    onChange={(e) => setOrigShuffleQuestions(e.target.checked)}
                  />
                  <span className="ex-toggle-row__text">
                    <span className="ex-toggle-row__title">
                      Trộn thứ tự câu hỏi (bỏ chọn để giữ nguyên thứ tự đề gốc)
                    </span>
                    <span className="ex-toggle-row__desc">
                      Mặc định tắt để mô phỏng chính xác thứ tự câu trên giấy thi thật.
                    </span>
                  </span>
                </label>

                <label className="ex-toggle-row">
                  <input
                    type="checkbox"
                    checked={origShuffleOptions}
                    onChange={(e) => setOrigShuffleOptions(e.target.checked)}
                  />
                  <span className="ex-toggle-row__text">
                    <span className="ex-toggle-row__title">Trộn thứ tự phương án A/B/C/D</span>
                    <span className="ex-toggle-row__desc">
                      Các câu Đúng/Sai hoặc câu có phương án phụ thuộc thứ tự ("Tất cả đáp án trên")
                      được giữ nguyên tự động.
                    </span>
                  </span>
                </label>

                <label className="ex-toggle-row">
                  <input
                    type="checkbox"
                    checked={origAutoSubmit}
                    onChange={(e) => setOrigAutoSubmit(e.target.checked)}
                  />
                  <span className="ex-toggle-row__text">
                    <span className="ex-toggle-row__title">Tự động nộp bài khi hết giờ</span>
                    <span className="ex-toggle-row__desc">
                      Nếu tắt, bài làm sẽ tự khóa chỉnh sửa khi đồng hồ về 00:00 và hiển thị hộp
                      thoại xác nhận nộp bài.
                    </span>
                  </span>
                </label>
              </div>
            </div>

            <aside className="ex-config-summary" aria-label="Tóm tắt đề thi thử">
              <h3>Tóm tắt phiên thi</h3>
              {originalPreview && selectedExam ? (
                <>
                  <div className="ex-config-rows">
                    <div className="ex-config-row">
                      <span className="ex-config-row__k">Đề đã chọn</span>
                      <span
                        className="ex-config-row__v"
                        style={{
                          fontFamily: 'var(--font-sans)',
                          textAlign: 'right',
                          maxWidth: '65%',
                        }}
                      >
                        {cleanExamTitle(selectedExam.title, subjectId)}
                      </span>
                    </div>
                    <div className="ex-config-row">
                      <span className="ex-config-row__k">Tổng số câu</span>
                      <span className="ex-config-row__v">
                        {originalPreview.actualCount}
                        {selectedExam.expectedQuestionCount !== undefined
                          ? ` / ${selectedExam.expectedQuestionCount}`
                          : ''}{' '}
                        câu
                      </span>
                    </div>
                    <div className="ex-config-row">
                      <span className="ex-config-row__k">Thời lượng</span>
                      <span className="ex-config-row__v">
                        {originalPreview.durationMinutes} phút
                        {originalPreview.durationIsEstimated ? ' (ước tính)' : ''}
                      </span>
                    </div>
                    <div className="ex-config-row">
                      <span className="ex-config-row__k">
                        {VERIFICATION_LABELS.VERIFIED} (chấm điểm)
                      </span>
                      <span className="ex-config-row__v" style={{ color: 'var(--success-fg)' }}>
                        {originalPreview.bannerCounts.verified} câu
                      </span>
                    </div>
                    <div className="ex-config-row">
                      <span className="ex-config-row__k">
                        {VERIFICATION_LABELS.PROVISIONAL} (tách riêng)
                      </span>
                      <span className="ex-config-row__v" style={{ color: 'var(--warning-fg)' }}>
                        {originalPreview.bannerCounts.provisional} câu
                      </span>
                    </div>
                    <div className="ex-config-row">
                      <span className="ex-config-row__k">
                        {VERIFICATION_LABELS.CONFLICTING} / {VERIFICATION_LABELS.UNVERIFIED}
                      </span>
                      <span className="ex-config-row__v">
                        {originalPreview.bannerCounts.conflicting} /{' '}
                        {originalPreview.bannerCounts.unverified} câu
                      </span>
                    </div>
                    <div className="ex-config-row">
                      <span className="ex-config-row__k">Thứ tự câu</span>
                      <span className="ex-config-row__v">
                        {origShuffleQuestions ? 'Trộn ngẫu nhiên' : 'Nguyên bản đề gốc'}
                      </span>
                    </div>
                  </div>

                  {mergedOriginalSummaryNotice && (
                    <div className="ex-summary-notice" role="note">
                      <ShieldCheck size={15} className="ex-summary-notice__icon" aria-hidden="true" />
                      <span>{mergedOriginalSummaryNotice}</span>
                    </div>
                  )}

                  <button
                    type="button"
                    className="ex-btn ex-btn--primary ex-btn--lg"
                    disabled={starting || originalPreview.actualCount === 0}
                    onClick={() => void handleStartOriginalMock()}
                  >
                    <Play size={17} aria-hidden="true" />
                    {starting ? 'Đang khởi tạo…' : 'Bắt đầu thi thử'}
                  </button>
                </>
              ) : (
                <p className="ex-field__hint">Hãy chọn một đề thi gốc ở danh sách bên trái.</p>
              )}
            </aside>
          </div>
        )
      ) : (
        /* MODE B: CUSTOM SYNTHETIC/MIXED MOCK EXAM */
        <div className="ex-config-grid" role="tabpanel">
          <div className="ex-config-section">
            <div className="ex-card">
              <div className="ex-nav-header">
                <h2>1. Phạm vi chương &amp; chủ đề</h2>
                <div className="ex-preset-row">
                  <button
                    type="button"
                    className="ex-btn ex-btn--sm ex-btn--tint"
                    onClick={handleApplyBlueprint}
                  >
                    <Sparkles size={13} aria-hidden="true" />
                    Ma trận mặc định ({pack.manifest.defaultMockBlueprint.questionCount} câu)
                  </button>
                  {selectedChapterIds.length > 0 && (
                    <button
                      type="button"
                      className="ex-btn ex-btn--sm ex-btn--ghost"
                      onClick={() => {
                        setSelectedChapterIds([]);
                        setSelectedTopicIds([]);
                        setUseBlueprintQuotas(false);
                      }}
                    >
                      Chọn tất cả chương
                    </button>
                  )}
                </div>
              </div>
              <p className="ex-field__hint">
                Không chọn chương nào đồng nghĩa lấy từ <strong>tất cả các chương</strong>. Mỗi ô
                hiển thị số câu thực tế trong ngân hàng.
              </p>

              <div className="ex-chapter-checklist">
                {chapters.map((ch) => {
                  const counts = chapterPoolCounts.get(ch.id) ?? {
                    verified: 0,
                    provisional: 0,
                    ungraded: 0,
                  };
                  const checked = selectedChapterIds.includes(ch.id);
                  return (
                    <label key={ch.id} className="ex-toggle-row">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => handleToggleChapter(ch.id)}
                      />
                      <span className="ex-toggle-row__text">
                        <span className="ex-toggle-row__title">
                          {ch.code ? `${ch.code}: ` : `Ch.${ch.order}: `}
                          {ch.title}
                        </span>
                        <span className="ex-toggle-row__desc ex-mono">
                          {counts.verified} {VERIFICATION_LABELS.VERIFIED.toLowerCase()}
                          {counts.provisional > 0
                            ? ` · ${counts.provisional} ${VERIFICATION_LABELS.PROVISIONAL.toLowerCase()}`
                            : ''}
                        </span>
                      </span>
                    </label>
                  );
                })}
              </div>

              {visibleTopics.length > 0 && (
                <div className="ex-field">
                  <span className="ex-field__label">
                    Lọc sâu theo chủ đề (tùy chọn — bỏ trống để lấy toàn bộ)
                  </span>
                  <div className="ex-pill-strip">
                    {visibleTopics.map((tp) => {
                      const active = selectedTopicIds.includes(tp.id);
                      const tc = topicPoolCounts.get(tp.id) ?? { verified: 0, provisional: 0 };
                      const eligible = tc.verified;
                      return (
                        <button
                          key={tp.id}
                          type="button"
                          className={`ex-pill${active ? ' ex-pill--active' : ''}`}
                          onClick={() => handleToggleTopic(tp.id)}
                        >
                          <span>{tp.title}</span>
                          <span className="ex-pill__count">({eligible})</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              <div className="ex-field">
                <span className="ex-field__label">Mức độ khó (tùy chọn)</span>
                <div className="ex-pill-strip">
                  {DIFFICULTY_OPTIONS.map((opt) => {
                    const active = selectedDifficulties.includes(opt.value);
                    return (
                      <button
                        key={opt.value}
                        type="button"
                        className={`ex-pill${active ? ' ex-pill--active' : ''}`}
                        onClick={() => handleToggleDifficulty(opt.value)}
                      >
                        {opt.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>

            <div className="ex-card">
              <h2>2. Số câu, thời lượng &amp; quy tắc</h2>

              <div className="ex-two-col">
                <div className="ex-field">
                  <span className="ex-field__label">
                    Số câu hỏi (tối đa khả dụng: {customPoolStats.totalEligible})
                  </span>
                  <div className="ex-preset-row">
                    {QUESTION_COUNT_OPTIONS.map((cnt) => (
                      <button
                        key={cnt}
                        type="button"
                        className={`ex-pill${requestedCount === cnt ? ' ex-pill--active' : ''}`}
                        onClick={() => {
                          setUseBlueprintQuotas(false);
                          setRequestedCount(cnt);
                        }}
                      >
                        {cnt}
                      </button>
                    ))}
                  </div>
                  <input
                    type="number"
                    min={1}
                    max={Math.max(1, customPoolStats.totalEligible)}
                    className="ex-input ex-mono"
                    aria-label="Nhập số câu hỏi"
                    value={requestedCount}
                    onChange={(e) => {
                      const val = Number.parseInt(e.target.value, 10);
                      if (Number.isFinite(val) && val >= 1) {
                        setUseBlueprintQuotas(false);
                        setRequestedCount(Math.min(200, val));
                      }
                    }}
                  />
                </div>

                <div className="ex-field">
                  <span className="ex-field__label">Thời lượng (phút)</span>
                  <div className="ex-preset-row">
                    {DURATION_OPTIONS.map((mins) => (
                      <button
                        key={mins}
                        type="button"
                        className={`ex-pill${
                          customDurationMinutes === mins ? ' ex-pill--active' : ''
                        }`}
                        onClick={() => setCustomDurationMinutes(mins)}
                      >
                        {mins}p
                      </button>
                    ))}
                  </div>
                  <input
                    type="number"
                    min={1}
                    max={300}
                    className="ex-input ex-mono"
                    aria-label="Nhập số phút làm bài"
                    value={customDurationMinutes}
                    onChange={(e) => {
                      const val = Number.parseInt(e.target.value, 10);
                      if (Number.isFinite(val) && val >= 1) {
                        setCustomDurationMinutes(Math.min(300, val));
                      }
                    }}
                  />
                </div>
              </div>

              {hasShortfall && (
                <div className="ex-banner ex-banner--warning" role="status" data-testid="mock-shortfall-banner">
                  <AlertTriangle size={16} className="ex-banner__icon" aria-hidden="true" />
                  <div className="ex-banner__body">
                    <span>
                      Bạn yêu cầu <strong>{normalizedRequestedCount}</strong> câu nhưng phạm vi đã
                      lọc hiện chỉ có <strong>{customPoolStats.totalEligible}</strong> câu{' '}
                      <strong>{VERIFICATION_LABELS.VERIFIED.toLowerCase()}</strong> duy nhất. Hệ
                      thống <strong>không</strong> tự động bù bằng câu{' '}
                      {VERIFICATION_LABELS.PROVISIONAL.toLowerCase()},{' '}
                      {VERIFICATION_LABELS.CONFLICTING.toLowerCase()} hoặc{' '}
                      {VERIFICATION_LABELS.UNVERIFIED.toLowerCase()}. Vui lòng chọn cách điều chỉnh:
                    </span>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', marginTop: '0.5rem' }}>
                      <button
                        type="button"
                        className="ex-btn ex-btn--sm ex-btn--primary"
                        onClick={() => {
                          setUseBlueprintQuotas(false);
                          setRequestedCount(customPoolStats.totalEligible);
                        }}
                      >
                        Dùng {customPoolStats.totalEligible} câu đã xác minh
                      </button>
                      {hasCustomFilters && (
                        <button
                          type="button"
                          className="ex-btn ex-btn--sm"
                          onClick={() => {
                            setUseBlueprintQuotas(false);
                            setSelectedChapterIds([]);
                            setSelectedTopicIds([]);
                            setSelectedDifficulties([]);
                          }}
                        >
                          Xóa bộ lọc để mở rộng quỹ câu
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              )}

              <label className="ex-field">
                <span className="ex-field__label">Tên gợi nhớ cho bài thi (tùy chọn)</span>
                <input
                  type="text"
                  maxLength={120}
                  className="ex-input"
                  value={customTitle}
                  onChange={(e) => setCustomTitle(e.target.value)}
                  placeholder={`VD: Đề tổng ôn ${subjectMeta.courseCode} (${normalizedRequestedCount} câu)`}
                />
              </label>

              <p className="ex-field__hint" role="note">
                Đề thi thử tạo tự động chỉ lấy câu{' '}
                <strong>{VERIFICATION_LABELS.VERIFIED.toLowerCase()}</strong> duy nhất (đã loại{' '}
                <strong className="ex-mono">
                  {customPoolStats.provisional + customPoolStats.excludedUngraded}
                </strong>{' '}
                câu chưa xác minh chính thức). Để ôn thêm câu{' '}
                {VERIFICATION_LABELS.PROVISIONAL.toLowerCase()},{' '}
                {VERIFICATION_LABELS.CONFLICTING.toLowerCase()} hoặc{' '}
                {VERIFICATION_LABELS.UNVERIFIED.toLowerCase()}, hãy dùng Bộ lọc nâng cao trong mục
                Luyện tập hoặc mở trực tiếp Đề thi thật.
              </p>

              <label className="ex-toggle-row">
                <input
                  type="checkbox"
                  checked={customShuffleOptions}
                  onChange={(e) => setCustomShuffleOptions(e.target.checked)}
                />
                <span className="ex-toggle-row__text">
                  <span className="ex-toggle-row__title">Trộn thứ tự phương án A/B/C/D</span>
                  <span className="ex-toggle-row__desc">
                    Tự động giữ nguyên thứ tự cho câu Đúng/Sai hoặc câu có lựa chọn tham chiếu chéo.
                  </span>
                </span>
              </label>

              <label className="ex-toggle-row">
                <input
                  type="checkbox"
                  checked={customAutoSubmit}
                  onChange={(e) => setCustomAutoSubmit(e.target.checked)}
                />
                <span className="ex-toggle-row__text">
                  <span className="ex-toggle-row__title">Tự động nộp bài khi hết giờ</span>
                  <span className="ex-toggle-row__desc">
                    Tự động chấm và lưu kết quả khi đồng hồ đếm ngược chạm 00:00.
                  </span>
                </span>
              </label>
            </div>
          </div>

          <aside className="ex-config-summary" aria-label="Tóm tắt quỹ câu và bài thi tùy chỉnh">
            <h3>Tóm tắt đề tùy chỉnh</h3>
            <div className="ex-config-rows">
              <div className="ex-config-row">
                <span className="ex-config-row__k">
                  Quỹ câu {VERIFICATION_LABELS.VERIFIED.toLowerCase()} duy nhất
                </span>
                <span className="ex-config-row__v" style={{ color: 'var(--success-fg)' }}>
                  {customPoolStats.verified} câu
                  {customPoolStats.collapsedDuplicates > 0
                    ? ` (gộp ${customPoolStats.collapsedDuplicates} trùng)`
                    : ''}
                </span>
              </div>
              <div className="ex-config-row">
                <span className="ex-config-row__k">
                  {VERIFICATION_LABELS.PROVISIONAL} (không đưa vào đề)
                </span>
                <span className="ex-config-row__v" style={{ color: 'var(--warning-fg)' }}>
                  {customPoolStats.provisional} câu
                </span>
              </div>
              <div className="ex-config-row">
                <span className="ex-config-row__k">Không đưa vào đề (mâu thuẫn / thiếu dữ kiện)</span>
                <span className="ex-config-row__v">{customPoolStats.excludedUngraded} câu</span>
              </div>
              <div className="ex-config-row">
                <span className="ex-config-row__k">Số câu yêu cầu</span>
                <span className="ex-config-row__v">
                  {normalizedRequestedCount} câu
                  {hasShortfall ? ` (thiếu ${normalizedRequestedCount - customPoolStats.totalEligible})` : ''}
                </span>
              </div>
              <div className="ex-config-row">
                <span className="ex-config-row__k">Thời lượng</span>
                <span className="ex-config-row__v">{customDurationMinutes} phút</span>
              </div>
              <div className="ex-config-row">
                <span className="ex-config-row__k">Chế độ hết giờ</span>
                <span className="ex-config-row__v">
                  {customAutoSubmit ? 'Tự động nộp' : 'Khóa & hỏi nộp'}
                </span>
              </div>
            </div>

            {customPoolStats.totalEligible === 0 && (
              <div className="ex-summary-notice" role="status">
                <AlertTriangle size={15} className="ex-summary-notice__icon" aria-hidden="true" />
                <span>
                  Không có câu hỏi {VERIFICATION_LABELS.VERIFIED.toLowerCase()} theo bộ lọc hiện
                  tại. Hãy mở rộng chương, chủ đề hoặc độ khó.
                </span>
              </div>
            )}

            <button
              type="button"
              className="ex-btn ex-btn--primary ex-btn--lg"
              disabled={
                starting ||
                normalizedRequestedCount <= 0 ||
                customPoolStats.totalEligible <= 0 ||
                hasShortfall
              }
              onClick={() => void handleStartCustomMock()}
            >
              <Play size={17} aria-hidden="true" />
              {starting
                ? 'Đang tạo đề…'
                : hasShortfall
                  ? `Cần điều chỉnh (tối đa ${customPoolStats.totalEligible} câu)`
                  : `Bắt đầu thi (${normalizedRequestedCount} câu)`}
            </button>
          </aside>
        </div>
      )}

      <p className="ex-quiet-note" role="note">
        <ShieldCheck size={14} className="ex-quiet-note__icon" aria-hidden="true" />
        <span>
          Thang điểm 10 mô phỏng chỉ tính đều trên câu{' '}
          {VERIFICATION_LABELS.VERIFIED.toLowerCase()}, không thay thế biểu điểm chính thức của
          giảng viên. Câu {VERIFICATION_LABELS.PROVISIONAL.toLowerCase()} được tách riêng; câu{' '}
          {VERIFICATION_LABELS.CONFLICTING.toLowerCase()} và{' '}
          {VERIFICATION_LABELS.UNVERIFIED.toLowerCase()} không bị chấm trừ điểm.
        </span>
      </p>

      {/* HISTORY & COMPARISON */}
      <section className="ex-card" aria-label="Lịch sử và so sánh kết quả thi thử">
        <div className="ex-nav-header" style={{ flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <History size={18} aria-hidden="true" />
            <h2>Lịch sử &amp; so sánh kết quả</h2>
            <span className="ex-badge ex-badge--mono">{closedAttempts.length} lượt</span>
          </div>

          {closedAttempts.length > 0 && (
            <div className="ex-pill-strip">
              <button
                type="button"
                className={`ex-pill${historyFilter === 'all' ? ' ex-pill--active' : ''}`}
                onClick={() => setHistoryFilter('all')}
              >
                Tất cả
              </button>
              <button
                type="button"
                className={`ex-pill${historyFilter === 'original_exam' ? ' ex-pill--active' : ''}`}
                onClick={() => setHistoryFilter('original_exam')}
              >
                Theo đề thật
              </button>
              <button
                type="button"
                className={`ex-pill${historyFilter === 'custom' ? ' ex-pill--active' : ''}`}
                onClick={() => setHistoryFilter('custom')}
              >
                Tổng hợp / Ma trận
              </button>
              {closedAttempts.length >= 2 && (
                <button
                  type="button"
                  className={`ex-btn ex-btn--sm${compareOpen ? ' ex-btn--tint' : ''}`}
                  aria-expanded={compareOpen}
                  onClick={() => setCompareOpen((prev) => !prev)}
                >
                  <GitCompareArrows size={14} aria-hidden="true" />
                  {compareOpen ? 'Ẩn so sánh 2 lần thi' : 'So sánh 2 lần thi'}
                </button>
              )}
            </div>
          )}
        </div>

        {/* NEW-011: Optional 2-attempt side-by-side comparison */}
        {compareOpen && closedAttempts.length >= 2 && (
          <div className="ex-compare-panel" aria-label="So sánh 2 lượt thi đã hoàn thành">
            <div className="ex-two-col">
              <label className="ex-field">
                <span className="ex-field__label">Lần thi A (đang xét)</span>
                <select
                  className="ex-select"
                  value={compareIdA}
                  onChange={(e) => setCompareIdA(e.target.value)}
                >
                  {closedAttempts.map((att) => {
                    const snap = snapshotByAttempt.get(att.attemptId);
                    const pct =
                      snap?.officialAccuracyPercent !== null &&
                      snap?.officialAccuracyPercent !== undefined
                        ? `${snap.officialAccuracyPercent.toFixed(1)}%`
                        : 'Chưa chấm';
                    return (
                      <option key={att.attemptId} value={att.attemptId}>
                        {formatDateTimeVi(att.submittedAt ?? att.updatedAt)} —{' '}
                        {cleanExamTitle(att.title, subjectId)} ({pct})
                      </option>
                    );
                  })}
                </select>
              </label>

              <label className="ex-field">
                <span className="ex-field__label">Lần thi B (mốc đối chiếu)</span>
                <select
                  className="ex-select"
                  value={compareIdB}
                  onChange={(e) => setCompareIdB(e.target.value)}
                >
                  {closedAttempts.map((att) => {
                    const snap = snapshotByAttempt.get(att.attemptId);
                    const pct =
                      snap?.officialAccuracyPercent !== null &&
                      snap?.officialAccuracyPercent !== undefined
                        ? `${snap.officialAccuracyPercent.toFixed(1)}%`
                        : 'Chưa chấm';
                    return (
                      <option key={att.attemptId} value={att.attemptId}>
                        {formatDateTimeVi(att.submittedAt ?? att.updatedAt)} —{' '}
                        {cleanExamTitle(att.title, subjectId)} ({pct})
                      </option>
                    );
                  })}
                </select>
              </label>
            </div>

            {compareIdA === compareIdB ? (
              <p className="ex-field__hint">
                Hãy chọn hai lượt thi khác nhau để xem chênh lệch điểm, thời gian và từng chương.
              </p>
            ) : pairComparison ? (
              <>
                <div className="ex-kpi-strip">
                  <div className="ex-kpi">
                    <span className="ex-kpi__label">Tỉ lệ đúng (A so với B)</span>
                    <span className="ex-kpi__value ex-kpi__value--accent">
                      {pairComparison.diff.currentOfficialPercent !== null
                        ? `${pairComparison.diff.currentOfficialPercent.toFixed(1)}%`
                        : '—'}
                    </span>
                    <span className="ex-kpi__sub">
                      Mốc B:{' '}
                      <span className="ex-mono">
                        {pairComparison.diff.previousOfficialPercent !== null
                          ? `${pairComparison.diff.previousOfficialPercent.toFixed(1)}%`
                          : '—'}
                      </span>{' '}
                      {renderDeltaBadge(pairComparison.diff.deltaOfficialPercent)}
                    </span>
                  </div>

                  <div className="ex-kpi">
                    <span className="ex-kpi__label">Câu đã xác minh đúng</span>
                    <span className="ex-kpi__value">
                      {pairComparison.snapA.verifiedCorrect}/{pairComparison.snapA.verifiedTotal}
                    </span>
                    <span className="ex-kpi__sub ex-mono">
                      Mốc B: {pairComparison.snapB.verifiedCorrect}/
                      {pairComparison.snapB.verifiedTotal} (
                      {pairComparison.diff.deltaVerifiedCorrect >= 0 ? '+' : ''}
                      {pairComparison.diff.deltaVerifiedCorrect} câu)
                    </span>
                  </div>

                  <div className="ex-kpi">
                    <span className="ex-kpi__label">Thang 10 mô phỏng</span>
                    <span className="ex-kpi__value">
                      {formatSimulatedTen(pairComparison.snapA)}
                    </span>
                    <span className="ex-kpi__sub ex-mono">
                      Mốc B: {formatSimulatedTen(pairComparison.snapB)}
                    </span>
                  </div>

                  <div className="ex-kpi">
                    <span className="ex-kpi__label">Thời gian làm bài (A − B)</span>
                    <span className="ex-kpi__value">
                      {formatDurationSeconds(pairComparison.snapA.elapsedSeconds)}
                    </span>
                    <span className="ex-kpi__sub ex-mono">
                      Mốc B: {formatDurationSeconds(pairComparison.snapB.elapsedSeconds)} (
                      {pairComparison.diff.deltaElapsedSeconds > 0
                        ? `+${formatDurationSeconds(pairComparison.diff.deltaElapsedSeconds)}`
                        : pairComparison.diff.deltaElapsedSeconds < 0
                          ? `-${formatDurationSeconds(Math.abs(pairComparison.diff.deltaElapsedSeconds))}`
                          : '00:00'}
                      )
                    </span>
                  </div>
                </div>

                {pairComparison.chapterRows.length > 0 && (
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>Chương</th>
                          <th>Lần B (mốc)</th>
                          <th>Lần A (đang xét)</th>
                          <th>Chênh lệch (A − B)</th>
                        </tr>
                      </thead>
                      <tbody>
                        {pairComparison.chapterRows.map((chRow) => (
                          <tr key={chRow.chapterId}>
                            <td>
                              {chapterTitleById.get(chRow.chapterId) ?? 'Chương khác'}
                            </td>
                            <td className="ex-mono">
                              {chRow.previousPercent !== null
                                ? `${chRow.previousPercent.toFixed(1)}%`
                                : '—'}
                            </td>
                            <td className="ex-mono">
                              <strong>
                                {chRow.currentPercent !== null
                                  ? `${chRow.currentPercent.toFixed(1)}%`
                                  : '—'}
                              </strong>
                            </td>
                            <td>{renderDeltaBadge(chRow.deltaPercent)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </>
            ) : null}
          </div>
        )}

        {closedAttempts.length === 0 ? (
          <EmptyState
            compact
            icon={<History size={22} />}
            title="Chưa có lượt thi thử nào hoàn thành"
            description={`Kết quả chấm điểm tách bạch câu ${VERIFICATION_LABELS.VERIFIED.toLowerCase()} và ${VERIFICATION_LABELS.PROVISIONAL.toLowerCase()} cùng mức tiến bộ qua từng lần thi sẽ hiển thị tại đây sau khi bạn nộp bài.`}
          />
        ) : historyRows.length === 0 ? (
          <EmptyState
            compact
            icon={<History size={22} />}
            title="Không có lượt thi trong bộ lọc này"
            action={
              <button
                type="button"
                className="ex-btn ex-btn--sm"
                onClick={() => setHistoryFilter('all')}
              >
                Xem tất cả lượt thi
              </button>
            }
          />
        ) : (
          <>
            <div className="table-scroll ex-history-table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Thời gian</th>
                    <th className="ex-history-title-col">Đề / Chế độ</th>
                    <th>{VERIFICATION_LABELS.VERIFIED}</th>
                    <th>Thang 10</th>
                    <th>So lần trước</th>
                    <th>Thời lượng</th>
                    <th>Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {historyRows.map(({ attempt, snapshot, deltaPercent }) => {
                    const modeLabel =
                      attempt.mode === 'original_exam'
                        ? 'Đề thật'
                        : attempt.mode === 'blueprint'
                          ? 'Ma trận'
                          : 'Tự chọn';
                    return (
                      <tr key={attempt.attemptId}>
                        <td className="ex-mono" style={{ whiteSpace: 'nowrap' }}>
                          {formatDateTimeVi(attempt.submittedAt ?? attempt.updatedAt)}
                          {attempt.status === 'expired' && (
                            <div>
                              <span className="ex-badge ex-badge--warning">Hết giờ</span>
                            </div>
                          )}
                        </td>
                        <td>
                          <div style={{ fontWeight: 600 }}>
                            {cleanExamTitle(attempt.title, subjectId)}
                          </div>
                          <div style={{ display: 'flex', gap: '0.35rem', marginTop: '0.2rem', flexWrap: 'wrap' }}>
                            <span className="ex-badge ex-badge--accent">{modeLabel}</span>
                            {snapshot && snapshot.provisionalTotal > 0 && (
                              <span className="ex-badge ex-badge--provisional ex-mono">
                                {VERIFICATION_LABELS.PROVISIONAL}: {snapshot.provisionalMatch}/
                                {snapshot.provisionalTotal}
                              </span>
                            )}
                            {snapshot &&
                              snapshot.conflictingCount + snapshot.unverifiedCount > 0 && (
                                <span className="ex-badge ex-badge--neutral ex-mono">
                                  {snapshot.conflictingCount + snapshot.unverifiedCount} chưa chấm
                                </span>
                              )}
                          </div>
                        </td>
                        <td className="ex-mono" style={{ whiteSpace: 'nowrap' }}>
                          {snapshot && snapshot.verifiedTotal > 0 ? (
                            <>
                              <strong>
                                {snapshot.verifiedCorrect}/{snapshot.verifiedTotal}
                              </strong>{' '}
                              <span className="ex-muted">
                                ({snapshot.officialAccuracyPercent?.toFixed(1) ?? '0.0'}%)
                              </span>
                            </>
                          ) : (
                            <span className="ex-muted">0 câu xác minh</span>
                          )}
                        </td>
                        <td className="ex-mono" style={{ whiteSpace: 'nowrap' }}>
                          {snapshot ? <strong>{formatSimulatedTen(snapshot)}</strong> : '—'}
                        </td>
                        <td>{renderDeltaBadge(deltaPercent)}</td>
                        <td className="ex-mono" style={{ whiteSpace: 'nowrap' }}>
                          {snapshot ? formatDurationSeconds(snapshot.elapsedSeconds) : '—'} /{' '}
                          {attempt.durationMinutes}p
                        </td>
                        <td>
                          <span className="ex-table-actions">
                            <Link
                              to={routes.subjectMockAttempt(subjectId, attempt.attemptId, {
                                mode: 'review',
                              })}
                              className="ex-btn ex-btn--sm ex-btn--primary"
                              aria-label="Xem lại bài"
                            >
                              Xem lại
                              <ArrowRight size={13} aria-hidden="true" />
                            </Link>
                            <button
                              type="button"
                              className="ex-btn ex-btn--sm"
                              disabled={starting}
                              onClick={() => void handleRetakeAttempt(attempt)}
                            >
                              <RotateCcw size={13} aria-hidden="true" />
                              Thi lại
                            </button>
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className="ex-history-cards">
              {historyRows.map(({ attempt, snapshot, deltaPercent }) => (
                <article key={attempt.attemptId} className="ex-card ex-card--compact ex-card--subtle">
                  <div className="ex-picker-item__top">
                    <span className="ex-badge ex-badge--accent">
                      {attempt.mode === 'original_exam'
                        ? 'Đề thật'
                        : attempt.mode === 'blueprint'
                          ? 'Ma trận'
                          : 'Tự chọn'}
                    </span>
                    <span className="ex-mono ex-muted" style={{ fontSize: 'var(--text-xs)' }}>
                      {formatDateTimeVi(attempt.submittedAt ?? attempt.updatedAt)}
                    </span>
                  </div>
                  <strong>{cleanExamTitle(attempt.title, subjectId)}</strong>
                  <div className="ex-exam-card__meta">
                    <span className="ex-mono">
                      {VERIFICATION_LABELS.VERIFIED}:{' '}
                      <strong>
                        {snapshot && snapshot.verifiedTotal > 0
                          ? `${snapshot.verifiedCorrect}/${snapshot.verifiedTotal} (${snapshot.officialAccuracyPercent?.toFixed(1)}%)`
                          : '0 câu'}
                      </strong>
                    </span>
                    <span className="ex-mono">
                      Mô phỏng: <strong>{snapshot ? formatSimulatedTen(snapshot) : '—'}</strong>
                    </span>
                    {renderDeltaBadge(deltaPercent)}
                    <span className="ex-mono">
                      {snapshot ? formatDurationSeconds(snapshot.elapsedSeconds) : '—'}
                    </span>
                  </div>
                  <div className="ex-preset-row">
                    <Link
                      to={routes.subjectMockAttempt(subjectId, attempt.attemptId, {
                        mode: 'review',
                      })}
                      className="ex-btn ex-btn--sm ex-btn--primary"
                    >
                      Xem lại bài
                    </Link>
                    <button
                      type="button"
                      className="ex-btn ex-btn--sm"
                      disabled={starting}
                      onClick={() => void handleRetakeAttempt(attempt)}
                    >
                      Thi lại đề này
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </>
        )}
      </section>

      <ConfirmModal
        open={discardTarget !== null}
        title="Hủy bài thi đang làm dở?"
        tone="danger"
        initialFocus="cancel"
        confirmLabel="Xóa phiên đang làm"
        cancelLabel="Giữ lại"
        description={
          discardTarget
            ? `Toàn bộ đáp án tạm của phiên "${cleanExamTitle(discardTarget.title, subjectId)}" sẽ bị xóa khỏi trình duyệt và không thể khôi phục.`
            : undefined
        }
        onConfirm={() => void handleConfirmDiscard()}
        onCancel={() => setDiscardTarget(null)}
      />
    </div>
  );
}
