import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import {
  Link,
  Navigate,
  useNavigate,
  useParams,
  useSearchParams,
} from 'react-router-dom';
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Clock,
  Eraser,
  Flag,
  ListChecks,
  Minus,
  RotateCcw,
  Send,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { ConfirmModal } from '@/components/ConfirmModal';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { SourceTriggerButton } from '@/components/SourceTriggerButton';
import {
  SourceViewerSplitLayout,
  useSourceViewer,
} from '@/components/SourceViewerSplitLayout';
import { SubjectBadge } from '@/components/SubjectBadge';
import { resolveQuestionSources } from '@/core/engine/sourceViewer';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import {
  buildMockExamFromOriginal,
  buildReportFromSnapshot,
  compareExamAttempts,
  createExamAttemptRecord,
  evaluateExamAttempt,
  formatOriginalExamQuestionLabel,
  getExamCountdownState,
  type BuiltMockExam,
  type EvaluatedExamReport,
} from '@/core/engine';
import {
  SUBJECT_REGISTRY,
  type ExamAttemptRecord,
  type Lesson,
  type MaterialRecord,
  type MistakeRecord,
  type OriginalExam,
  type Question,
  type QuestionOption,
  type QuestionProgressRecord,
  type SelfCheckOutcome,
  type SharedContext,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import {
  formatDateVi,
  formatDurationSeconds,
  isEditableTarget,
  normalizeShortcut,
} from '@/core/utils';
import {
  VERIFICATION_LABELS,
  sanitizeStudentText,
  stripSubjectPrefix,
} from '@/core/utils/studentText';
import { QuestionCard } from '@/features/practice/QuestionCard';
import {
  db,
  ExamAttemptConflictError,
  makeScopedId,
  observeClosedExamAttempts,
  saveExamAttemptAtomic,
  savePostExamSelfCheck,
} from '@/storage/db';
import './exams.css';

const ATTEMPT_OPTS_PREFIX = 'exam-studio:mock-opts:';
const ATTEMPT_SYNC_CHANNEL = 'exam-studio:attempt-closed';
const EXAM_TEXT_DEBOUNCE_MS = 1000;

function isQuestionAnsweredInAttempt(
  attempt: ExamAttemptRecord,
  question: Question,
): boolean {
  if (question.questionType === 'short_answer' || question.questionType === 'written_code') {
    return (attempt.textAnswers?.[question.id] ?? '').trim().length > 0;
  }
  return (attempt.answers[question.id]?.length ?? 0) > 0;
}

function resolveResultTabFromSearch(params: URLSearchParams): ResultTab {
  const tab = params.get('tab');
  if (tab === 'summary') return 'summary';
  if (tab === 'review') return 'review';
  return params.get('mode') === 'review' ? 'review' : 'summary';
}

interface StoredAttemptClientOptions {
  readonly autoSubmitOnTimeout: boolean;
  readonly optionOrderByQuestion: Readonly<Record<string, string[]>>;
  readonly durationIsEstimated: boolean;
  readonly shuffleQuestions: boolean;
  readonly shuffleOptions: boolean;
}

function readAttemptClientOptions(attemptId: string): StoredAttemptClientOptions {
  const fallback: StoredAttemptClientOptions = {
    autoSubmitOnTimeout: true,
    optionOrderByQuestion: {},
    durationIsEstimated: false,
    shuffleQuestions: false,
    shuffleOptions: false,
  };
  if (typeof window === 'undefined' || !attemptId) return fallback;
  try {
    const raw = window.localStorage.getItem(`${ATTEMPT_OPTS_PREFIX}${attemptId}`);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw) as Partial<StoredAttemptClientOptions>;
    return {
      autoSubmitOnTimeout:
        typeof parsed.autoSubmitOnTimeout === 'boolean'
          ? parsed.autoSubmitOnTimeout
          : true,
      optionOrderByQuestion:
        parsed.optionOrderByQuestion && typeof parsed.optionOrderByQuestion === 'object'
          ? parsed.optionOrderByQuestion
          : {},
      durationIsEstimated: Boolean(parsed.durationIsEstimated),
      shuffleQuestions: Boolean(parsed.shuffleQuestions),
      shuffleOptions: Boolean(parsed.shuffleOptions),
    };
  } catch {
    return fallback;
  }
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
    // Non-fatal in private browsing
  }
}

type NavFilter = 'all' | 'unanswered' | 'flagged';
type ResultTab = 'summary' | 'review';
type ReviewFilter =
  | 'all'
  | 'wrong'
  | 'correct'
  | 'flagged'
  | 'ungraded'
  | 'provisional'
  | 'written'
  | 'blank';

function resolveDisplayOptions(
  question: Question,
  optionOrderMap: Readonly<Record<string, string[]>>,
): { readonly options: QuestionOption[]; readonly isShuffled: boolean } {
  const savedOrder = optionOrderMap[question.id];
  if (!savedOrder || savedOrder.length !== question.options.length) {
    return { options: question.options, isShuffled: false };
  }
  const byId = new Map(question.options.map((o) => [o.id, o]));
  const ordered: QuestionOption[] = [];
  for (const id of savedOrder) {
    const opt = byId.get(id);
    if (!opt) return { options: question.options, isShuffled: false };
    ordered.push(opt);
  }
  const isShuffled = ordered.some((opt, idx) => opt.id !== question.options[idx]?.id);
  return { options: ordered, isShuffled };
}

function getOuterScrollContainer(): HTMLElement | null {
  if (typeof document === 'undefined') return null;
  const main = document.querySelector<HTMLElement>('main.scroll-region, [data-scroll-root="true"]');
  if (main && main.scrollHeight > main.clientHeight) return main;
  return (document.scrollingElement as HTMLElement | null) ?? document.documentElement;
}

function buildWrongMistakeRecords(
  attempt: ExamAttemptRecord,
  report: EvaluatedExamReport,
  questionById: ReadonlyMap<string, Question>,
  submittedAt: number,
): MistakeRecord[] {
  const records: MistakeRecord[] = [];
  const resByQid = new Map(report.scorecard.results.map((r) => [r.questionId, r]));

  for (const qid of report.wrongQuestionIds) {
    const q = questionById.get(qid);
    const res = resByQid.get(qid);
    if (!q || !res) continue;
    // STRICT REG-018: only VERIFIED auto-graded incorrect items become mistakes.
    if (q.verificationStatus !== 'VERIFIED' || !res.shouldRecordMistake) continue;

    // Deterministic attemptKey guarantees idempotent deduplication (REG-012).
    const attemptKey = `mock:${attempt.subjectId}:${attempt.attemptId}:${qid}`;
    records.push({
      id: makeScopedId(attempt.subjectId, qid),
      subjectId: attempt.subjectId,
      questionId: qid,
      chapterId: q.chapterId,
      topicId: q.topicId,
      wrongCount: 1,
      lastWrongAt: submittedAt,
      lastSelectedOptionIds: res.selectedOptionIds,
      history: [
        {
          attemptKey,
          context: 'mock_exam',
          attemptId: attempt.attemptId,
          selectedOptionIds: res.selectedOptionIds,
          timestamp: submittedAt,
        },
      ],
      reviewStatus: 'unresolved',
      personalNote: '',
      updatedAt: submittedAt,
    });
  }
  return records;
}

function formatDateTimeVi(tsMs: number): string {
  const d = new Date(tsMs);
  const hh = String(d.getHours()).padStart(2, '0');
  const mm = String(d.getMinutes()).padStart(2, '0');
  return `${formatDateVi(d)} · ${hh}:${mm}`;
}

function cleanExamTitle(title: string, subjectId: SubjectId): string {
  return stripSubjectPrefix(sanitizeStudentText(title), subjectId);
}

export interface MockExamRunnerPageProps {
  subjectId?: SubjectId;
  attemptId?: string;
  pack?: SubjectPack;
}

export function MockExamRunnerPage({
  subjectId: propSubjectId,
  attemptId: propAttemptId,
  pack: propPack,
}: MockExamRunnerPageProps = {}) {
  const params = useParams<{ subjectId?: string; attemptId?: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const subjectId = propSubjectId ?? parseSubjectId(params.subjectId);
  const attemptId = propAttemptId ?? params.attemptId ?? '';
  const { setExamNavigationLock, clearExamNavigationLock, pushToast } = useApp();

  const packState = useSubjectPack(subjectId, {
    enabled: propPack === undefined && subjectId !== null,
  });
  const pack = propPack ?? packState.pack;

  const [attempt, setAttempt] = useState<ExamAttemptRecord | null>(null);
  const [attemptLoaded, setAttemptLoaded] = useState(false);
  const [wrongSubjectRedirect, setWrongSubjectRedirect] = useState(false);
  const [previousAttempt, setPreviousAttempt] = useState<ExamAttemptRecord | null>(null);
  const [conflictNotice, setConflictNotice] = useState<string | null>(null);

  const [activeIndex, setActiveIndex] = useState(0);
  const [navFilter, setNavFilter] = useState<NavFilter>('all');
  const [mobileRailOpen, setMobileRailOpen] = useState(false);
  const [submitModalOpen, setSubmitModalOpen] = useState(false);
  const [timeoutModalDismissed, setTimeoutModalDismissed] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [retaking, setRetaking] = useState(false);
  const [nowMs, setNowMs] = useState<number>(() => Date.now());

  // FP-040: Accept both `?mode=review` and `?tab=review` (with explicit `?tab=summary` override).
  const [resultTab, setResultTab] = useState<ResultTab>(() =>
    resolveResultTabFromSearch(searchParams),
  );
  const [reviewFilter, setReviewFilter] = useState<ReviewFilter>('all');
  const [compareLatestKeys, setCompareLatestKeys] = useState(false);

  // Refs for serialized Dexie revision queue (REG-012), quick-jump focus (FP-038), & scroll stability (REG-005)
  const attemptRef = useRef<ExamAttemptRecord | null>(null);
  attemptRef.current = attempt;
  const committedRevisionRef = useRef<number | null>(null);
  const writeQueueRef = useRef<Promise<void>>(Promise.resolve());
  const submittingRef = useRef(false);
  const autoSubmittedRef = useRef(false);
  const savedOuterScrollRef = useRef<number | null>(null);
  const reviewPaneRef = useRef<HTMLDivElement | null>(null);
  const activeQuestionWrapRef = useRef<HTMLDivElement | null>(null);

  const queryTabParam = searchParams.get('tab');
  const queryModeParam = searchParams.get('mode');

  // Sync result tab when navigating with `?mode=review`, `?tab=review`, or `?tab=summary` (FP-040).
  useEffect(() => {
    if (queryTabParam === 'summary') {
      setResultTab('summary');
    } else if (queryTabParam === 'review' || queryModeParam === 'review') {
      setResultTab('review');
    }
  }, [attemptId, queryTabParam, queryModeParam]);

  useEffect(() => {
    setCompareLatestKeys(false);
  }, [attemptId]);

  const handleSwitchResultTab = useCallback(
    (nextTab: ResultTab) => {
      setResultTab(nextTab);
      const nextParams = new URLSearchParams(searchParams);
      nextParams.set('tab', nextTab);
      if (nextTab === 'review') {
        nextParams.set('mode', 'review');
      } else {
        nextParams.delete('mode');
      }
      setSearchParams(nextParams, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  const clientOptions = useMemo(
    () => readAttemptClientOptions(attemptId),
    [attemptId],
  );

  // Load attempt strictly checking subjectId (REG-003 stale async guard).
  useEffect(() => {
    let cancelled = false;
    setAttempt(null);
    attemptRef.current = null;
    setAttemptLoaded(false);
    setWrongSubjectRedirect(false);
    setPreviousAttempt(null);
    setConflictNotice(null);
    setSubmitModalOpen(false);
    setTimeoutModalDismissed(false);
    setSubmitting(false);
    committedRevisionRef.current = null;
    submittingRef.current = false;
    autoSubmittedRef.current = false;
    setNavFilter('all');
    setReviewFilter('all');
    setMobileRailOpen(false);

    if (!subjectId || !attemptId) {
      setAttemptLoaded(true);
      return undefined;
    }

    void db.examAttempts
      .get(attemptId)
      .then((found) => {
        if (cancelled) return;
        if (!found) {
          setAttempt(null);
          setAttemptLoaded(true);
          return;
        }
        // Strict subjectId isolation check!
        if (found.subjectId !== subjectId) {
          pushToast({
            tone: 'warning',
            title: 'Phiên thi thuộc học phần khác',
            description: `Đã chuyển hướng về trang Thi thử của ${SUBJECT_REGISTRY[subjectId].courseCode}.`,
          });
          setWrongSubjectRedirect(true);
          setAttemptLoaded(true);
          return;
        }

        attemptRef.current = found;
        committedRevisionRef.current = found.revision;
        setAttempt(found);
        const startIdx = found.activeQuestionId
          ? Math.max(0, found.questionOrder.indexOf(found.activeQuestionId))
          : 0;
        setActiveIndex(startIdx);
        setAttemptLoaded(true);
      })
      .catch(() => {
        if (!cancelled) {
          setAttempt(null);
          setAttemptLoaded(true);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [subjectId, attemptId, pushToast]);

  // Load previous completed attempt of same examId/mode for delta comparison when closed.
  useEffect(() => {
    if (!subjectId || !attempt || attempt.status === 'in_progress') {
      setPreviousAttempt(null);
      return undefined;
    }
    let cancelled = false;
    const currentEnd = attempt.submittedAt ?? attempt.updatedAt;

    void db.examAttempts
      .where('subjectId')
      .equals(subjectId)
      .filter((candidate) => {
        if (candidate.attemptId === attempt.attemptId) return false;
        if (candidate.status !== 'submitted' && candidate.status !== 'expired') return false;
        const candEnd = candidate.submittedAt ?? candidate.updatedAt;
        if (candEnd > currentEnd) return false;
        if (attempt.mode === 'original_exam' && attempt.examId) {
          return candidate.mode === 'original_exam' && candidate.examId === attempt.examId;
        }
        return candidate.mode === attempt.mode;
      })
      .toArray()
      .then((rows) => {
        if (cancelled) return;
        rows.sort((a, b) => (b.submittedAt ?? b.updatedAt) - (a.submittedAt ?? a.updatedAt));
        setPreviousAttempt(rows[0] ?? null);
      })
      .catch(() => {
        if (!cancelled) setPreviousAttempt(null);
      });

    return () => {
      cancelled = true;
    };
  }, [subjectId, attempt]);

  const isInProgress = attempt?.status === 'in_progress';
  const activeAttemptId = attempt?.attemptId ?? null;
  const activeAttemptTitle = attempt?.title ?? '';

  // Engage AppContext examNavigationLock (REG-009 / REG-010) + beforeunload guard while IN_PROGRESS.
  useEffect(() => {
    if (!isInProgress || !activeAttemptId || !subjectId) {
      clearExamNavigationLock();
      return undefined;
    }

    setExamNavigationLock({
      active: true,
      attemptId: activeAttemptId,
      subjectId,
      title: activeAttemptTitle,
      warningMessage: `Bạn đang trong phiên thi thử "${activeAttemptTitle}". Đáp án đã chọn đã được lưu cục bộ, nhưng đồng hồ đếm ngược vẫn chạy theo thời gian thực khi bạn rời khỏi màn hình này.`,
    });

    const onBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = '';
    };
    window.addEventListener('beforeunload', onBeforeUnload);

    return () => {
      window.removeEventListener('beforeunload', onBeforeUnload);
      clearExamNavigationLock();
    };
  }, [
    isInProgress,
    activeAttemptId,
    activeAttemptTitle,
    subjectId,
    setExamNavigationLock,
    clearExamNavigationLock,
  ]);

  // FP-036: Observe closed attempts (`liveQuery` + BroadcastChannel) while `in_progress`
  // so submission in another browser tab auto-transitions this tab to the scorecard cleanly.
  useEffect(() => {
    if (!isInProgress || !activeAttemptId || !subjectId) {
      return undefined;
    }

    let cancelled = false;
    const transitionFromExternalClose = (closedAttempt: ExamAttemptRecord) => {
      if (cancelled || submittingRef.current) return;
      if (attemptRef.current?.attemptId !== closedAttempt.attemptId) return;
      if (attemptRef.current.status !== 'in_progress') return;

      attemptRef.current = closedAttempt;
      committedRevisionRef.current = closedAttempt.revision;
      setAttempt(closedAttempt);
      setSubmitModalOpen(false);
      setTimeoutModalDismissed(false);
      clearExamNavigationLock();
      setResultTab('summary');
      setConflictNotice(
        'Bài thi này vừa được nộp từ một tab khác. Đã tự động đồng bộ bảng điểm và kết quả mới nhất.',
      );
      pushToast({
        tone: 'info',
        title: 'Bài thi đã được nộp từ tab khác',
        description: 'Đã tự động chuyển sang báo cáo kết quả mới nhất.',
      });
    };

    const unsubscribe = observeClosedExamAttempts(subjectId, (closedList) => {
      const match = closedList.find((item) => item.attemptId === activeAttemptId);
      if (match) {
        transitionFromExternalClose(match);
      }
    });

    let channel: BroadcastChannel | null = null;
    if (typeof BroadcastChannel !== 'undefined') {
      try {
        channel = new BroadcastChannel(ATTEMPT_SYNC_CHANNEL);
        channel.onmessage = (event: MessageEvent<unknown>) => {
          const data = event.data as { attemptId?: unknown; subjectId?: unknown } | null;
          if (data?.attemptId !== activeAttemptId || data?.subjectId !== subjectId) {
            return;
          }
          void db.examAttempts
            .get(activeAttemptId)
            .then((latest) => {
              if (latest && latest.status !== 'in_progress') {
                transitionFromExternalClose(latest);
              }
            })
            .catch(() => undefined);
        };
      } catch {
        channel = null;
      }
    }

    return () => {
      cancelled = true;
      unsubscribe();
      channel?.close();
    };
  }, [isInProgress, activeAttemptId, subjectId, clearExamNavigationLock, pushToast]);

  const [textSavedState, setTextSavedState] = useState<'idle' | 'saving' | 'saved'>('idle');
  const [selfCheckByQid, setSelfCheckByQid] = useState<
    Record<string, { outcome?: SelfCheckOutcome; rubricIds?: string[] }>
  >({});
  const [savingSelfCheckQid, setSavingSelfCheckQid] = useState<string | null>(null);
  const pendingTextTimerRef = useRef<number | null>(null);

  // Wall-clock 1s countdown ticker while in_progress.
  useEffect(() => {
    if (!isInProgress) return undefined;
    setNowMs(Date.now());
    const id = window.setInterval(() => {
      setNowMs(Date.now());
    }, 1000);
    return () => window.clearInterval(id);
  }, [isInProgress]);

  // Lookup maps
  const questionById = useMemo(() => {
    const map = new Map<string, Question>();
    if (!pack || !subjectId) return map;
    for (const q of pack.questions) {
      if (q.subjectId === subjectId) map.set(q.id, q);
    }
    return map;
  }, [pack, subjectId]);

  const orderedQuestions = useMemo(() => {
    if (!attempt) return [] as Question[];
    const list: Question[] = [];
    for (const qid of attempt.questionOrder) {
      const q = questionById.get(qid);
      if (q) list.push(q);
    }
    return list;
  }, [attempt, questionById]);

  const materialsById = useMemo(() => {
    const map = new Map<string, MaterialRecord>();
    if (!pack || !subjectId) return map;
    for (const m of pack.materials) {
      if (m.subjectId === subjectId) map.set(m.materialId, m);
    }
    return map;
  }, [pack, subjectId]);

  const lessonsById = useMemo(() => {
    const map = new Map<string, Lesson>();
    if (!pack || !subjectId) return map;
    for (const l of pack.lessons) {
      if (l.subjectId === subjectId) map.set(l.id, l);
    }
    return map;
  }, [pack, subjectId]);

  const examsById = useMemo(() => {
    const map = new Map<string, OriginalExam>();
    if (!pack || !subjectId) return map;
    for (const e of pack.exams) {
      if (e.subjectId === subjectId) map.set(e.id, e);
    }
    return map;
  }, [pack, subjectId]);

  const contextsById = useMemo(() => {
    const map = new Map<string, SharedContext>();
    if (!pack || !subjectId) return map;
    for (const c of pack.contexts) {
      if (c.subjectId === subjectId) map.set(c.id, c);
    }
    return map;
  }, [pack, subjectId]);

  const chapterLabels = useMemo(() => {
    const chMap = new Map<string, string>();
    const tpMap = new Map<string, string>();
    if (!pack || !subjectId) return { chapters: chMap, topics: tpMap };
    for (const ch of pack.chapters) {
      if (ch.subjectId !== subjectId) continue;
      chMap.set(ch.id, ch.code ? `${ch.code} · ${ch.title}` : ch.title);
      for (const tp of ch.topics) tpMap.set(tp.id, tp.title);
    }
    return { chapters: chMap, topics: tpMap };
  }, [pack, subjectId]);

  // Serialized optimistic write queue preventing revision races & multi-tab conflicts (REG-012).
  const enqueueMutation = useCallback(
    (updater: (current: ExamAttemptRecord) => ExamAttemptRecord) => {
      const current = attemptRef.current;
      if (!current || current.status !== 'in_progress') return;

      const optimistic = updater(current);
      attemptRef.current = optimistic;
      setAttempt(optimistic);

      writeQueueRef.current = writeQueueRef.current.then(async () => {
        const storedLatest = await db.examAttempts.get(optimistic.attemptId);
        if (!storedLatest) return;
        if (storedLatest.status !== 'in_progress') {
          attemptRef.current = storedLatest;
          committedRevisionRef.current = storedLatest.revision;
          setAttempt(storedLatest);
          setConflictNotice(
            'Phiên thi này đã được nộp ở một tab khác. Đã tự động đồng bộ kết quả mới nhất.',
          );
          return;
        }

        const expectedRev = committedRevisionRef.current ?? storedLatest.revision;
        const latestLocal = attemptRef.current;
        if (!latestLocal || latestLocal.attemptId !== storedLatest.attemptId) return;

        // Detect true cross-tab concurrent mutation without false-positiving rapid local clicks.
        if (storedLatest.revision !== expectedRev) {
          attemptRef.current = storedLatest;
          committedRevisionRef.current = storedLatest.revision;
          setAttempt(storedLatest);
          setConflictNotice(
            'Phát hiện thay đổi đồng thời từ một tab khác — đã đồng bộ trạng thái bài làm mới nhất.',
          );
          return;
        }

        const toPersist: ExamAttemptRecord = {
          ...latestLocal,
          revision: expectedRev + 1,
          updatedAt: Date.now(),
        };

        try {
          const saved = await saveExamAttemptAtomic(toPersist, expectedRev);
          committedRevisionRef.current = saved.revision;
          if (attemptRef.current?.attemptId === saved.attemptId) {
            attemptRef.current = {
              ...attemptRef.current,
              revision: saved.revision,
              updatedAt: saved.updatedAt,
            };
            setAttempt((prev) =>
              prev && prev.attemptId === saved.attemptId && prev.status === 'in_progress'
                ? { ...prev, revision: saved.revision, updatedAt: saved.updatedAt }
                : prev,
            );
          }
        } catch (err) {
          if (err instanceof ExamAttemptConflictError && err.storedAttempt) {
            attemptRef.current = err.storedAttempt;
            committedRevisionRef.current = err.storedAttempt.revision;
            setAttempt(err.storedAttempt);
            setConflictNotice(
              err.storedAttempt.status === 'in_progress'
                ? 'Phát hiện xung đột sửa bài từ tab khác (REG-012) — đã tải lại phiên bản mới nhất.'
                : 'Bài thi đã được nộp từ tab khác — đã chuyển sang màn hình kết quả.',
            );
          }
        }
      });
    },
    [],
  );

  // Hydrate post-exam SELF_CHECK rubric state from Dexie drafts/progress when attempt is closed.
  useEffect(() => {
    if (!subjectId || !attempt || attempt.status === 'in_progress') return undefined;
    let cancelled = false;
    void Promise.all([
      db.questionDrafts.where('subjectId').equals(subjectId).toArray(),
      db.questionProgress.where('subjectId').equals(subjectId).toArray(),
    ])
      .then(([drafts, progs]) => {
        if (cancelled) return;
        const next: Record<string, { outcome?: SelfCheckOutcome; rubricIds?: string[] }> = {};
        for (const p of progs) {
          if (p.lastSelfCheckOutcome) {
            next[p.questionId] = { outcome: p.lastSelfCheckOutcome };
          }
        }
        for (const d of drafts) {
          if (d.selfCheckOutcome || d.selfCheckRubricIds) {
            next[d.questionId] = {
              outcome: d.selfCheckOutcome ?? next[d.questionId]?.outcome,
              rubricIds: d.selfCheckRubricIds,
            };
          }
        }
        setSelfCheckByQid(next);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [subjectId, attempt]);

  const flushPendingTextMutation = useCallback(() => {
    if (pendingTextTimerRef.current !== null) {
      window.clearTimeout(pendingTextTimerRef.current);
      pendingTextTimerRef.current = null;
      const latest = attemptRef.current;
      if (latest && latest.status === 'in_progress') {
        enqueueMutation((prev) => ({
          ...prev,
          textAnswers: latest.textAnswers,
          updatedAt: Date.now(),
        }));
        setTextSavedState('saved');
      }
    }
  }, [enqueueMutation]);

  useEffect(() => {
    return () => {
      if (pendingTextTimerRef.current !== null) {
        window.clearTimeout(pendingTextTimerRef.current);
        pendingTextTimerRef.current = null;
      }
    };
  }, []);

  // Sync questionProgress once upon finalization (never on page reload).
  const recordQuestionProgressOnSubmit = useCallback(
    async (report: EvaluatedExamReport, submittedAt: number) => {
      if (!subjectId) return;
      await db.transaction('rw', db.questionProgress, async () => {
        for (const res of report.scorecard.results) {
          if (!res.isAnswered || res.verdict === 'unanswered') continue;
          const q = questionById.get(res.questionId);
          if (!q) continue;
          const scopedId = makeScopedId(subjectId, q.id);
          const existing = await db.questionProgress.get(scopedId);
          const nextProg: QuestionProgressRecord = {
            id: scopedId,
            subjectId,
            questionId: q.id,
            attemptCount: (existing?.attemptCount ?? 0) + 1,
            correctCount: (existing?.correctCount ?? 0) + (res.outcome === 'CORRECT' ? 1 : 0),
            wrongCount: (existing?.wrongCount ?? 0) + (res.outcome === 'INCORRECT' ? 1 : 0),
            lastSelectedOptionIds: res.selectedOptionIds,
            ...(res.textAnswer !== undefined ? { lastTextAnswer: res.textAnswer } : {}),
            lastVerdict: res.verdict,
            lastVerificationStatus: q.verificationStatus,
            answerContractVersion: q.answerContractVersion,
            contentVersion: q.contentVersion,
            firstAttemptAt: existing?.firstAttemptAt ?? submittedAt,
            lastAttemptAt: submittedAt,
            updatedAt: submittedAt,
          };
          await db.questionProgress.put(nextProg);
        }
      });
    },
    [subjectId, questionById],
  );

  // Atomic finalization (manual submit or timeout auto-submit) with idempotent mistake sync.
  const finalizeAttempt = useCallback(
    async (targetStatus: 'submitted' | 'expired') => {
      if (!pack || !subjectId || submittingRef.current) return;
      const cur = attemptRef.current;
      if (!cur || cur.status !== 'in_progress') return;

      submittingRef.current = true;
      setSubmitting(true);
      setSubmitModalOpen(false);

      try {
        // Flush any debounced text/code answer edits & wait for in-flight writes first.
        flushPendingTextMutation();
        await writeQueueRef.current;

        const stored = await db.examAttempts.get(cur.attemptId);
        if (stored && stored.status !== 'in_progress') {
          attemptRef.current = stored;
          setAttempt(stored);
          clearExamNavigationLock();
          setConflictNotice(
            'Bài thi đã được nộp trước đó (có thể từ một tab khác). Đã hiển thị kết quả đã lưu.',
          );
          return;
        }

        const latest = attemptRef.current ?? stored ?? cur;
        const expectedRev = stored ? stored.revision : null;
        const submittedAt =
          targetStatus === 'expired'
            ? Math.min(Date.now(), latest.deadlineAt)
            : Date.now();

        const report = evaluateExamAttempt(
          latest,
          pack.questions,
          pack.chapters,
          submittedAt,
        );
        const wrongMistakes = buildWrongMistakeRecords(
          latest,
          report,
          questionById,
          submittedAt,
        );

        const finalized: ExamAttemptRecord = {
          ...latest,
          status: targetStatus,
          submittedAt,
          snapshot: report.snapshot,
          // If 0 mistakes, mark synced immediately; otherwise saveExamAttemptAtomic marks true inside rw txn.
          mistakesSynced: wrongMistakes.length === 0,
          revision: (expectedRev ?? latest.revision) + 1,
          updatedAt: Date.now(),
        };

        const saved = await saveExamAttemptAtomic(finalized, expectedRev, wrongMistakes);
        attemptRef.current = saved;
        committedRevisionRef.current = saved.revision;
        setAttempt(saved);
        clearExamNavigationLock();
        setResultTab('summary');

        const nextParams = new URLSearchParams(searchParams);
        nextParams.set('tab', 'summary');
        nextParams.delete('mode');
        setSearchParams(nextParams, { replace: true });

        if (typeof BroadcastChannel !== 'undefined') {
          try {
            const ch = new BroadcastChannel(ATTEMPT_SYNC_CHANNEL);
            ch.postMessage({ attemptId: saved.attemptId, subjectId });
            ch.close();
          } catch {
            // Non-fatal in restricted contexts
          }
        }

        await recordQuestionProgressOnSubmit(report, submittedAt).catch(() => undefined);

        pushToast({
          tone: targetStatus === 'expired' ? 'warning' : 'success',
          title:
            targetStatus === 'expired'
              ? 'Đã hết giờ — bài thi được nộp tự động'
              : 'Đã nộp bài thi thử thành công',
          description:
            wrongMistakes.length > 0
              ? `Đã lưu ${wrongMistakes.length} câu ${VERIFICATION_LABELS.VERIFIED.toLowerCase()} làm sai vào Sổ tay lỗi sai.`
              : undefined,
        });
      } catch (err) {
        if (err instanceof ExamAttemptConflictError && err.storedAttempt) {
          attemptRef.current = err.storedAttempt;
          setAttempt(err.storedAttempt);
          clearExamNavigationLock();
          setConflictNotice(
            'Bài thi đã thay đổi/được nộp trong tab khác — đã đồng bộ trạng thái cuối cùng.',
          );
        } else {
          pushToast({
            tone: 'error',
            title: 'Lỗi khi nộp bài',
            description: err instanceof Error ? err.message : 'Vui lòng thử nộp lại.',
          });
        }
      } finally {
        submittingRef.current = false;
        setSubmitting(false);
      }
    },
    [
      pack,
      subjectId,
      questionById,
      clearExamNavigationLock,
      searchParams,
      setSearchParams,
      flushPendingTextMutation,
      recordQuestionProgressOnSubmit,
      pushToast,
    ],
  );

  // Wall-clock countdown state
  const countdown = useMemo(() => {
    if (!attempt) return null;
    return getExamCountdownState(attempt.deadlineAt, nowMs);
  }, [attempt, nowMs]);

  const isTimedOutLocked = Boolean(isInProgress && countdown?.shouldAutoSubmit);

  // Auto-submit once when timer hits 0 and autoSubmitOnTimeout is enabled.
  useEffect(() => {
    if (
      isInProgress &&
      pack &&
      countdown?.shouldAutoSubmit &&
      clientOptions.autoSubmitOnTimeout &&
      !autoSubmittedRef.current &&
      !submittingRef.current
    ) {
      autoSubmittedRef.current = true;
      void finalizeAttempt('expired');
    }
  }, [
    isInProgress,
    pack,
    countdown?.shouldAutoSubmit,
    clientOptions.autoSubmitOnTimeout,
    finalizeAttempt,
  ]);

  const handleSelectOption = useCallback(
    (questionId: string, nextOptionIds: string[]) => {
      if (isTimedOutLocked || submitting) return;
      enqueueMutation((prev) => {
        const nextAnswers = { ...prev.answers };
        if (nextOptionIds.length === 0) {
          delete nextAnswers[questionId];
        } else {
          nextAnswers[questionId] = nextOptionIds;
        }
        return {
          ...prev,
          answers: nextAnswers,
          activeQuestionId: questionId,
          updatedAt: Date.now(),
        };
      });
    },
    [isTimedOutLocked, submitting, enqueueMutation],
  );

  const handleToggleFlag = useCallback(
    (questionId: string) => {
      if (isTimedOutLocked || submitting) return;
      enqueueMutation((prev) => {
        const exists = prev.flaggedQuestionIds.includes(questionId);
        const nextFlags = exists
          ? prev.flaggedQuestionIds.filter((id) => id !== questionId)
          : [...prev.flaggedQuestionIds, questionId];
        return {
          ...prev,
          flaggedQuestionIds: nextFlags,
          updatedAt: Date.now(),
        };
      });
    },
    [isTimedOutLocked, submitting, enqueueMutation],
  );

  const handleChangeTextAnswer = useCallback(
    (questionId: string, nextText: string) => {
      if (isTimedOutLocked || submitting) return;
      const cur = attemptRef.current;
      if (!cur || cur.status !== 'in_progress') return;
      const nextTextMap = { ...(cur.textAnswers ?? {}) };
      if (nextText.length === 0) {
        delete nextTextMap[questionId];
      } else {
        nextTextMap[questionId] = nextText;
      }
      const optimistic: ExamAttemptRecord = {
        ...cur,
        textAnswers: nextTextMap,
        activeQuestionId: questionId,
        updatedAt: Date.now(),
      };
      attemptRef.current = optimistic;
      setAttempt(optimistic);
      setTextSavedState('saving');

      if (pendingTextTimerRef.current !== null) {
        window.clearTimeout(pendingTextTimerRef.current);
      }
      pendingTextTimerRef.current = window.setTimeout(() => {
        pendingTextTimerRef.current = null;
        const latest = attemptRef.current;
        if (!latest || latest.status !== 'in_progress') return;
        enqueueMutation((prev) => ({
          ...prev,
          textAnswers: latest.textAnswers,
          activeQuestionId: questionId,
          updatedAt: Date.now(),
        }));
        setTextSavedState('saved');
      }, EXAM_TEXT_DEBOUNCE_MS);
    },
    [isTimedOutLocked, submitting, enqueueMutation],
  );

  const handleSavePostExamSelfCheck = useCallback(
    async (question: Question, outcome: SelfCheckOutcome, rubricIds: string[]) => {
      if (!subjectId || !attempt) return;
      setSavingSelfCheckQid(question.id);
      try {
        await savePostExamSelfCheck({
          subjectId,
          questionId: question.id,
          examAttemptId: attempt.attemptId,
          textAnswer: attempt.textAnswers?.[question.id] ?? '',
          selfCheckOutcome: outcome,
          selfCheckRubricIds: rubricIds,
          verificationStatus: question.verificationStatus,
          answerContractVersion: question.answerContractVersion,
          contentVersion: question.contentVersion,
        });
        setSelfCheckByQid((prev) => ({
          ...prev,
          [question.id]: { outcome, rubricIds },
        }));
        pushToast({
          tone: 'success',
          title: 'Đã lưu tự chấm câu tự luận',
          description: 'Bản chụp điểm trắc nghiệm của bài thi giữ nguyên không bị thay đổi.',
        });
      } catch (err) {
        pushToast({
          tone: 'error',
          title: 'Không thể lưu tự chấm',
          description: err instanceof Error ? err.message : 'Vui lòng thử lại.',
        });
      } finally {
        setSavingSelfCheckQid(null);
      }
    },
    [subjectId, attempt, pushToast],
  );

  const handleJumpTo = useCallback(
    (idx: number) => {
      flushPendingTextMutation();
      setTextSavedState('idle');
      const clamped = Math.max(0, Math.min(orderedQuestions.length - 1, idx));
      const target = orderedQuestions[clamped];
      setActiveIndex(clamped);
      setMobileRailOpen(false);
      if (target && attemptRef.current?.status === 'in_progress') {
        enqueueMutation((prev) => ({
          ...prev,
          activeQuestionId: target.id,
          updatedAt: Date.now(),
        }));
      }
    },
    [orderedQuestions, enqueueMutation, flushPendingTextMutation],
  );

  const activeQuestion = orderedQuestions[activeIndex] ?? null;

  // Keyboard shortcuts while actively taking the exam (guarded by isEditableTarget).
  useEffect(() => {
    if (!isInProgress || !activeQuestion || submitModalOpen || isTimedOutLocked) {
      return undefined;
    }
    const onKeyDown = (e: KeyboardEvent) => {
      if (isEditableTarget(e.target) || e.ctrlKey || e.metaKey || e.altKey) return;
      const key = normalizeShortcut(e);
      if (key === 'arrowleft') {
        e.preventDefault();
        if (activeIndex > 0) handleJumpTo(activeIndex - 1);
      } else if (key === 'arrowright') {
        e.preventDefault();
        if (activeIndex < orderedQuestions.length - 1) handleJumpTo(activeIndex + 1);
      } else if (key === 'f') {
        e.preventDefault();
        handleToggleFlag(activeQuestion.id);
      } else if (/^[a-f1-6]$/.test(key)) {
        if (
          activeQuestion.questionType === 'short_answer' ||
          activeQuestion.questionType === 'written_code'
        ) {
          return;
        }
        const { options: disp } = resolveDisplayOptions(
          activeQuestion,
          clientOptions.optionOrderByQuestion,
        );
        const optIdx =
          key >= '1' && key <= '6'
            ? Number.parseInt(key, 10) - 1
            : key.charCodeAt(0) - 97;
        const opt = disp[optIdx];
        if (!opt) return;
        e.preventDefault();
        const curSel = attemptRef.current?.answers[activeQuestion.id] ?? [];
        if (activeQuestion.questionType === 'multiple_choice') {
          const next = curSel.includes(opt.id)
            ? curSel.filter((id) => id !== opt.id)
            : [...curSel, opt.id];
          handleSelectOption(activeQuestion.id, next);
        } else {
          handleSelectOption(activeQuestion.id, [opt.id]);
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [
    isInProgress,
    activeQuestion,
    activeIndex,
    orderedQuestions.length,
    submitModalOpen,
    isTimedOutLocked,
    clientOptions.optionOrderByQuestion,
    handleJumpTo,
    handleToggleFlag,
    handleSelectOption,
  ]);

  // Evaluated report & comparison when closed (submitted | expired).
  // Preserves frozen historical `attempt.snapshot` by default; optional read-only compare mode
  // previews grading against the latest pack keys without mutating Dexie history.
  const frozenReport = useMemo<EvaluatedExamReport | null>(() => {
    if (!pack || !attempt || attempt.status === 'in_progress') return null;
    return buildReportFromSnapshot(attempt, pack.questions, pack.chapters);
  }, [pack, attempt]);

  const liveCompareReport = useMemo<EvaluatedExamReport | null>(() => {
    if (!compareLatestKeys || !pack || !attempt || attempt.status === 'in_progress' || !attempt.snapshot) {
      return null;
    }
    return evaluateExamAttempt(attempt, pack.questions, pack.chapters, attempt.submittedAt);
  }, [compareLatestKeys, pack, attempt]);

  const report = liveCompareReport ?? frozenReport;

  const comparison = useMemo(() => {
    if (!pack || !report || !previousAttempt) return null;
    const prevSnap =
      previousAttempt.snapshot ??
      evaluateExamAttempt(
        previousAttempt,
        pack.questions,
        pack.chapters,
        previousAttempt.submittedAt,
      ).snapshot;
    return compareExamAttempts(report, prevSnap);
  }, [pack, report, previousAttempt]);

  const chapterDeltaMap = useMemo(() => {
    const map = new Map<string, number | null>();
    if (!comparison) return map;
    for (const row of [
      ...comparison.improvedChapters,
      ...comparison.regressedChapters,
      ...comparison.unchangedChapters,
    ]) {
      map.set(row.chapterId, row.deltaPercent);
    }
    return map;
  }, [comparison]);

  // Strictly locked during active closed-book mock exam and outside post-submit review (REG-009).
  const sourceViewer = useSourceViewer({
    subjectId: subjectId ?? 'it3190',
    locked: Boolean(!attempt || isInProgress || resultTab !== 'review'),
    materialsById,
  });

  // Preserve outer scrollTop on review filter change (REG-005).
  const handleSelectReviewFilter = (next: ReviewFilter) => {
    const outer = getOuterScrollContainer();
    if (outer) {
      savedOuterScrollRef.current = outer.scrollTop;
    }
    setReviewFilter(next);
  };

  useLayoutEffect(() => {
    if (savedOuterScrollRef.current === null) return;
    const outer = getOuterScrollContainer();
    if (outer) {
      outer.scrollTop = savedOuterScrollRef.current;
    }
    savedOuterScrollRef.current = null;
  }, [reviewFilter]);

  const reviewItems = useMemo(() => {
    if (!attempt || !report) return [];
    const flagSet = new Set(attempt.flaggedQuestionIds);
    const resByQid = new Map(report.scorecard.results.map((r) => [r.questionId, r]));
    return orderedQuestions.map((q, idx) => ({
      question: q,
      index: idx,
      result: resByQid.get(q.id) ?? null,
      selected: attempt.answers[q.id] ?? [],
      textAnswer: attempt.textAnswers?.[q.id] ?? '',
      isAnswered: isQuestionAnsweredInAttempt(attempt, q),
      isFlagged: flagSet.has(q.id),
    }));
  }, [attempt, report, orderedQuestions]);

  const reviewCounts = useMemo(() => {
    let wrong = 0;
    let correct = 0;
    let flagged = 0;
    let ungraded = 0;
    let provisional = 0;
    let written = 0;
    let blank = 0;
    for (const item of reviewItems) {
      if (item.isFlagged) flagged += 1;
      if (!item.isAnswered) blank += 1;
      if (item.question.questionType === 'written_code') {
        written += 1;
      } else if (item.question.verificationStatus === 'VERIFIED') {
        if (item.result?.outcome === 'INCORRECT') wrong += 1;
        else if (item.result?.outcome === 'CORRECT') correct += 1;
      } else if (item.question.verificationStatus === 'PROVISIONAL') {
        provisional += 1;
      } else {
        ungraded += 1;
      }
    }
    return {
      all: reviewItems.length,
      wrong,
      correct,
      flagged,
      ungraded,
      provisional,
      written,
      blank,
    };
  }, [reviewItems]);

  const filteredReviewItems = useMemo(() => {
    return reviewItems.filter((item) => {
      switch (reviewFilter) {
        case 'all':
          return true;
        case 'wrong':
          return (
            item.question.questionType !== 'written_code' &&
            item.question.verificationStatus === 'VERIFIED' &&
            item.result?.outcome === 'INCORRECT'
          );
        case 'correct':
          return (
            item.question.questionType !== 'written_code' &&
            item.question.verificationStatus === 'VERIFIED' &&
            item.result?.outcome === 'CORRECT'
          );
        case 'flagged':
          return item.isFlagged;
        case 'ungraded':
          return (
            item.question.questionType !== 'written_code' &&
            (item.question.verificationStatus === 'CONFLICTING' ||
              item.question.verificationStatus === 'UNVERIFIED')
          );
        case 'provisional':
          return (
            item.question.questionType !== 'written_code' &&
            item.question.verificationStatus === 'PROVISIONAL'
          );
        case 'written':
          return item.question.questionType === 'written_code';
        case 'blank':
          return !item.isAnswered;
      }
    });
  }, [reviewItems, reviewFilter]);

  const handleRetake = async () => {
    if (!pack || !subjectId || !attempt || retaking) return;
    setRetaking(true);
    try {
      const seed = ((Date.now() & 0xffffffff) ^ Math.floor(Math.random() * 0x7fffffff)) >>> 0;
      let built: BuiltMockExam | null = null;
      if (attempt.mode === 'original_exam' && attempt.examId) {
        const exam = pack.exams.find(
          (e) => e.id === attempt.examId && e.subjectId === subjectId,
        );
        if (exam) {
          built = buildMockExamFromOriginal(exam, pack.questions, {
            shuffleQuestions: clientOptions.shuffleQuestions,
            shuffleOptions: clientOptions.shuffleOptions,
            durationMinutesOverride: attempt.durationMinutes,
            seed,
          });
        }
      }
      if (!built) {
        const order = orderedQuestions.map((q) => q.id);
        const optMap: Record<string, string[]> = {};
        const vIds: string[] = [];
        const pIds: string[] = [];
        const uIds: string[] = [];
        let cCount = 0;
        let unvCount = 0;
        for (const q of orderedQuestions) {
          optMap[q.id] = q.options.map((o) => o.id);
          if (q.verificationStatus === 'VERIFIED') vIds.push(q.id);
          else if (q.verificationStatus === 'PROVISIONAL') pIds.push(q.id);
          else {
            uIds.push(q.id);
            if (q.verificationStatus === 'CONFLICTING') cCount += 1;
            else unvCount += 1;
          }
        }
        built = {
          mode: attempt.mode,
          subjectId,
          examId: attempt.examId,
          title: attempt.title,
          durationMinutes: attempt.durationMinutes,
          durationIsEstimated: clientOptions.durationIsEstimated,
          includeProvisional: attempt.includeProvisional,
          questionOrder: order,
          optionOrderByQuestion: optMap,
          verifiedIds: vIds,
          provisionalIds: pIds,
          ungradedReviewOnlyIds: uIds,
          missingQuestionIds: [],
          requestedCount: order.length,
          actualCount: order.length,
          shortfallCount: 0,
          bannerCounts: {
            total: order.length,
            verified: vIds.length,
            provisional: pIds.length,
            conflicting: cCount,
            unverified: unvCount,
            ungradedReviewOnly: uIds.length,
          },
          bannerNoticeVi: null,
          seed,
        };
      }

      const nextRecord = createExamAttemptRecord(built, {
        accessMode: 'strict_exam',
        nowMs: Date.now(),
      });
      await saveExamAttemptAtomic(nextRecord, null);
      persistAttemptClientOptions(nextRecord.attemptId, {
        autoSubmitOnTimeout: clientOptions.autoSubmitOnTimeout,
        optionOrderByQuestion: built.optionOrderByQuestion,
        durationIsEstimated: built.durationIsEstimated,
        shuffleQuestions: clientOptions.shuffleQuestions,
        shuffleOptions: clientOptions.shuffleOptions,
      });
      navigate(routes.subjectMockAttempt(subjectId, nextRecord.attemptId, { mode: 'take' }));
    } catch {
      pushToast({
        tone: 'error',
        title: 'Không thể tạo lượt thi lại',
      });
    } finally {
      setRetaking(false);
    }
  };

  if (!subjectId) {
    return <Navigate to={routes.home()} replace />;
  }

  if (wrongSubjectRedirect) {
    return <Navigate to={routes.subjectMock(subjectId)} replace />;
  }

  const subjectMeta = SUBJECT_REGISTRY[subjectId];

  if (!attemptLoaded || (!propPack && packState.loading)) {
    return (
      <div className="page-container page-container--wide ex-page ex-runner">
        <LoadingSkeleton variant="heading" width="46%" label="Đang tải phiên thi thử…" />
        <LoadingSkeleton variant="question" />
      </div>
    );
  }

  if ((!propPack && packState.error) || !pack) {
    return (
      <div className="page-container ex-page">
        <EmptyState
          icon={<AlertTriangle size={28} />}
          title="Không thể tải gói dữ liệu học phần"
          description={packState.error ?? `Gói dữ liệu môn ${subjectMeta.courseCode} chưa sẵn sàng.`}
          action={
            <button type="button" className="ex-btn ex-btn--primary" onClick={packState.retry}>
              Thử tải lại
            </button>
          }
          secondaryAction={
            <Link to={routes.subjectMock(subjectId)} className="ex-btn">
              Quay về trang Thi thử
            </Link>
          }
        />
      </div>
    );
  }

  if (!attempt) {
    return (
      <div className="page-container ex-page">
        <EmptyState
          icon={<Clock size={28} />}
          title="Không tìm thấy phiên thi thử"
          description="Phiên thi này có thể đã bị xóa khỏi trình duyệt hoặc không thuộc học phần hiện tại."
          action={
            <Link to={routes.subjectMock(subjectId)} className="ex-btn ex-btn--primary">
              <ArrowLeft size={15} aria-hidden="true" />
              Quay về trang Thi thử
            </Link>
          }
        />
      </div>
    );
  }

  const displayTitle = cleanExamTitle(attempt.title, subjectId);

  // =========================================================================
  // VIEW 1: ACTIVE TIMED EXAM (`status === 'in_progress'`)
  // STRICT: Zero hints, zero verification status, zero answers, zero source proofs!
  // =========================================================================
  if (attempt.status === 'in_progress') {
    const flagSet = new Set(attempt.flaggedQuestionIds);
    const answeredCount = orderedQuestions.filter((q) =>
      isQuestionAnsweredInAttempt(attempt, q),
    ).length;
    const unansweredCount = orderedQuestions.length - answeredCount;
    const flaggedCount = attempt.flaggedQuestionIds.length;

    const timerClass = !countdown
      ? 'ex-timer'
      : countdown.shouldAutoSubmit
        ? 'ex-timer ex-timer--expired'
        : countdown.isUrgent1m
          ? 'ex-timer ex-timer--urgent'
          : countdown.isWarning5m
            ? 'ex-timer ex-timer--warning'
            : 'ex-timer';

    const activeSel = activeQuestion ? attempt.answers[activeQuestion.id] ?? [] : [];
    const activeTextAns = activeQuestion ? attempt.textAnswers?.[activeQuestion.id] ?? '' : '';
    const activeFlagged = activeQuestion ? flagSet.has(activeQuestion.id) : false;
    const activeDisp = activeQuestion
      ? resolveDisplayOptions(activeQuestion, clientOptions.optionOrderByQuestion)
      : null;
    const activeSharedCtx =
      activeQuestion?.sharedContextId
        ? contextsById.get(activeQuestion.sharedContextId) ?? null
        : null;

    const visibleNavIndices = orderedQuestions
      .map((q, idx) => ({ q, idx }))
      .filter(({ q }) => {
        if (navFilter === 'unanswered') return !isQuestionAnsweredInAttempt(attempt, q);
        if (navFilter === 'flagged') return flagSet.has(q.id);
        return true;
      });

    const totalShortcutOpts = Math.min(6, activeDisp?.options.length ?? 0);
    const maxLetterShortcutOpts = Math.min(5, totalShortcutOpts);
    const shortcutEndLetter = String.fromCharCode(64 + Math.max(1, maxLetterShortcutOpts));

    return (
      <div className="page-container page-container--wide ex-page ex-runner">
        {/* Sticky Active Exam Bar (REG-006: auto-unsticks on short viewports <=620px) */}
        <header
          className="ex-toolbar ex-runner-toolbar sticky-bar"
          aria-label="Thanh điều khiển bài thi đang tính giờ"
        >
          <div className="ex-toolbar__left">
            <SubjectBadge subjectId={subjectId} size="sm" variant="code" />
            <div className="ex-runner-toolbar__meta">
              <span className="ex-toolbar__title ex-runner-toolbar__title">{displayTitle}</span>
              <span className="ex-runner-toolbar__sub">
                Đã làm{' '}
                <strong className="ex-mono">
                  {answeredCount}/{orderedQuestions.length}
                </strong>
                {flaggedCount > 0 ? ` · Phân vân ${flaggedCount}` : ''}
                <span className="ex-runner-mode-hint">
                  {' · '}Chế độ thi nghiêm túc (ẩn gợi ý &amp; đáp án)
                </span>
              </span>
            </div>
          </div>

          <div className="ex-toolbar__right">
            <div
              className={timerClass}
              role="timer"
              aria-live={countdown?.isUrgent1m ? 'assertive' : 'off'}
              aria-label={`Thời gian còn lại ${countdown?.formatted ?? '00:00'}`}
            >
              <Clock size={15} aria-hidden="true" />
              <span>
                {countdown?.shouldAutoSubmit
                  ? '00:00'
                  : countdown?.formatted ?? '00:00'}
              </span>
            </div>

            <button
              type="button"
              className="ex-btn ex-btn--sm ex-rail-toggle-mobile"
              aria-expanded={mobileRailOpen}
              aria-label={`Bảng câu hỏi (${answeredCount}/${orderedQuestions.length})`}
              onClick={() => setMobileRailOpen((o) => !o)}
            >
              <span className="ex-label-full">Câu hỏi</span>
              <span className="ex-label-compact" aria-hidden="true">Câu</span>
              <span className="ex-mono">
                ({answeredCount}/{orderedQuestions.length})
              </span>
              {mobileRailOpen ? (
                <ChevronUp size={14} aria-hidden="true" />
              ) : (
                <ChevronDown size={14} aria-hidden="true" />
              )}
            </button>

            <button
              type="button"
              className="ex-btn ex-btn--primary ex-runner-submit"
              disabled={submitting}
              onClick={() => setSubmitModalOpen(true)}
            >
              <Send size={15} aria-hidden="true" />
              <span>{submitting ? 'Đang nộp…' : 'Nộp bài'}</span>
            </button>
          </div>
        </header>

        {conflictNotice && (
          <div className="ex-banner ex-banner--warning" role="alert">
            <AlertTriangle size={17} className="ex-banner__icon" aria-hidden="true" />
            <div className="ex-banner__body">{conflictNotice}</div>
          </div>
        )}

        {isTimedOutLocked && !clientOptions.autoSubmitOnTimeout && (
          <div className="ex-banner ex-banner--error" role="alert">
            <ShieldAlert size={18} className="ex-banner__icon" aria-hidden="true" />
            <div className="ex-banner__body">
              <span className="ex-banner__title">Đã hết thời gian làm bài</span>
              <span>
                Chỉnh sửa đáp án đã bị khóa. Vui lòng nhấn nút Nộp bài để chấm điểm và lưu kết quả.
              </span>
            </div>
            <div className="ex-banner__actions">
              <button
                type="button"
                className="ex-btn ex-btn--primary"
                disabled={submitting}
                onClick={() => void finalizeAttempt('expired')}
              >
                <Send size={14} aria-hidden="true" />
                Nộp bài ngay
              </button>
            </div>
          </div>
        )}

        <div className="ex-workspace">
          <div
            ref={activeQuestionWrapRef}
            tabIndex={-1}
            className="ex-workspace__main ex-workspace__main--focusable"
          >
            {activeQuestion && activeDisp ? (
              <QuestionCard
                question={activeQuestion}
                sharedContext={activeSharedCtx}
                mode="exam"
                selectedOptionIds={activeSel}
                onChangeSelection={(next) => handleSelectOption(activeQuestion.id, next)}
                textAnswer={activeTextAns}
                onChangeTextAnswer={(next) => handleChangeTextAnswer(activeQuestion.id, next)}
                draftSavedState={textSavedState}
                disabled={isTimedOutLocked || submitting}
                gradeResult={null}
                showSolution={false}
                displayOptions={activeDisp.options}
                optionsShuffled={activeDisp.isShuffled}
                questionNumberLabel={formatOriginalExamQuestionLabel(
                  activeQuestion,
                  attempt.mode === 'original_exam' ? attempt.examId : null,
                  activeIndex,
                  orderedQuestions.length,
                )}
                isFlagged={activeFlagged}
                headerActions={
                  <button
                    type="button"
                    className={`ex-btn ex-btn--sm${activeFlagged ? ' ex-btn--flagged' : ''}`}
                    disabled={isTimedOutLocked || submitting}
                    aria-pressed={activeFlagged}
                    onClick={() => handleToggleFlag(activeQuestion.id)}
                  >
                    <Flag size={14} aria-hidden="true" />
                    {activeFlagged ? 'Đã đánh dấu phân vân' : 'Đánh dấu phân vân'}
                  </button>
                }
                footerSlot={
                  (activeSel.length > 0 || activeTextAns.length > 0) && !isTimedOutLocked ? (
                    <button
                      type="button"
                      className="ex-btn ex-btn--sm ex-btn--ghost"
                      onClick={() => {
                        if (
                          activeQuestion.questionType === 'short_answer' ||
                          activeQuestion.questionType === 'written_code'
                        ) {
                          handleChangeTextAnswer(activeQuestion.id, '');
                        } else {
                          handleSelectOption(activeQuestion.id, []);
                        }
                      }}
                    >
                      <Eraser size={13} aria-hidden="true" />
                      Xóa bài làm câu này
                    </button>
                  ) : undefined
                }
              />
            ) : (
              <EmptyState
                title="Không có câu hỏi trong phiên thi"
                action={
                  <Link to={routes.subjectMock(subjectId)} className="ex-btn ex-btn--primary">
                    Quay về trang Thi thử
                  </Link>
                }
              />
            )}

            <div className="ex-q-actions">
              <button
                type="button"
                className="ex-btn"
                disabled={activeIndex <= 0}
                onClick={() => handleJumpTo(activeIndex - 1)}
              >
                <ChevronLeft size={16} aria-hidden="true" />
                Câu trước
              </button>

              <span className="ex-mono ex-muted" style={{ fontSize: 'var(--text-sm)' }}>
                Câu {activeIndex + 1}/{orderedQuestions.length}
              </span>

              <button
                type="button"
                className="ex-btn ex-btn--tint"
                disabled={activeIndex >= orderedQuestions.length - 1}
                onClick={() => handleJumpTo(activeIndex + 1)}
              >
                Câu tiếp
                <ChevronRight size={16} aria-hidden="true" />
              </button>
            </div>

            <div className="ex-shortcut-hint" aria-label="Phím tắt làm bài">
              {totalShortcutOpts >= 2 && (
                <span>
                  <kbd className="ex-kbd">A</kbd>–<kbd className="ex-kbd">{shortcutEndLetter}</kbd>{' '}
                  / <kbd className="ex-kbd">1</kbd>–<kbd className="ex-kbd">{totalShortcutOpts}</kbd>{' '}
                  Chọn đáp án
                </span>
              )}
              <span>
                <kbd className="ex-kbd">←</kbd> <kbd className="ex-kbd">→</kbd> Chuyển câu
              </span>
              <span>
                <kbd className="ex-kbd">F</kbd> Đánh dấu phân vân
              </span>
            </div>
          </div>

          <aside
            className={`ex-workspace__rail${
              mobileRailOpen ? '' : ' ex-workspace__rail--collapsed-mobile'
            }`}
            aria-label="Bảng điều hướng câu hỏi"
          >
            <div className="ex-nav-header">
              <span className="ex-nav-title">Bảng câu hỏi</span>
              <span className="ex-badge ex-badge--mono">
                {answeredCount}/{orderedQuestions.length}
              </span>
            </div>

            <div className="ex-pill-strip ex-nav-filters">
              <button
                type="button"
                className={`ex-pill${navFilter === 'all' ? ' ex-pill--active' : ''}`}
                onClick={() => setNavFilter('all')}
              >
                Tất cả <span className="ex-pill__count">{orderedQuestions.length}</span>
              </button>
              <button
                type="button"
                className={`ex-pill${navFilter === 'unanswered' ? ' ex-pill--active' : ''}`}
                onClick={() => setNavFilter('unanswered')}
              >
                Chưa làm <span className="ex-pill__count">{unansweredCount}</span>
              </button>
              <button
                type="button"
                className={`ex-pill${navFilter === 'flagged' ? ' ex-pill--active' : ''}`}
                onClick={() => setNavFilter('flagged')}
              >
                Phân vân <span className="ex-pill__count">{flaggedCount}</span>
              </button>
            </div>

            {visibleNavIndices.length === 0 ? (
              <p className="ex-field__hint">Không có câu nào trong nhóm lọc này.</p>
            ) : (
              <div className="ex-nav-grid">
                {visibleNavIndices.map(({ q, idx }) => {
                  const isAns = isQuestionAnsweredInAttempt(attempt, q);
                  const isFlag = flagSet.has(q.id);
                  const isCur = idx === activeIndex;
                  const isWritten = q.questionType === 'written_code';
                  return (
                    <button
                      key={q.id}
                      type="button"
                      className={[
                        'ex-nav-btn',
                        isAns ? 'ex-nav-btn--answered' : '',
                        isFlag ? 'ex-nav-btn--flagged' : '',
                        isWritten ? 'ex-nav-btn--written' : '',
                        isCur ? 'ex-nav-btn--current' : '',
                      ]
                        .filter(Boolean)
                        .join(' ')}
                      aria-current={isCur ? 'step' : undefined}
                      aria-label={`Câu ${idx + 1}${isWritten ? ' (Tự luận)' : ''}${isAns ? ', đã trả lời' : ', chưa trả lời'}${isFlag ? ', đã đánh dấu phân vân' : ''}`}
                      title={isWritten ? `Câu ${idx + 1} · Tự luận / Viết mã` : `Câu ${idx + 1}`}
                      onClick={() => handleJumpTo(idx)}
                    >
                      {idx + 1}
                    </button>
                  );
                })}
              </div>
            )}

            <div className="ex-nav-legend">
              <span className="ex-nav-legend__item">
                <span className="ex-nav-swatch ex-nav-swatch--current" />
                Đang làm
              </span>
              <span className="ex-nav-legend__item">
                <span className="ex-nav-swatch ex-nav-swatch--answered" />
                Đã chọn ({answeredCount})
              </span>
              <span className="ex-nav-legend__item">
                <span className="ex-nav-swatch" />
                Chưa làm ({unansweredCount})
              </span>
              <span className="ex-nav-legend__item">
                <span className="ex-nav-swatch ex-nav-swatch--flagged" />
                Phân vân ({flaggedCount})
              </span>
            </div>
          </aside>
        </div>

        {/* Submit Confirmation Modal */}
        <ConfirmModal
          open={submitModalOpen}
          title="Xác nhận nộp bài thi thử?"
          tone={unansweredCount > 0 || flaggedCount > 0 ? 'warning' : 'default'}
          confirmLabel="Xác nhận nộp bài"
          cancelLabel="Quay lại làm tiếp"
          loading={submitting}
          description={`Sau khi nộp bài, bạn sẽ không thể thay đổi đáp án. Hệ thống sẽ chấm tách bạch câu ${VERIFICATION_LABELS.VERIFIED.toLowerCase()}, hiển thị giải thích chi tiết và tự động lưu câu sai vào Sổ tay lỗi sai.`}
          onConfirm={() => void finalizeAttempt('submitted')}
          onCancel={() => setSubmitModalOpen(false)}
        >
          <div className="ex-confirm-stats">
            <div className="ex-confirm-stat">
              <span className="ex-confirm-stat__num" style={{ color: 'var(--accent-text)' }}>
                {answeredCount}
              </span>
              <span className="ex-confirm-stat__label">Đã trả lời</span>
            </div>
            <div className="ex-confirm-stat">
              <span
                className="ex-confirm-stat__num"
                style={{ color: unansweredCount > 0 ? 'var(--error-fg)' : 'var(--success-fg)' }}
              >
                {unansweredCount}
              </span>
              <span className="ex-confirm-stat__label">Chưa trả lời</span>
            </div>
            <div className="ex-confirm-stat">
              <span
                className="ex-confirm-stat__num"
                style={{ color: flaggedCount > 0 ? 'var(--flagged-fg)' : 'var(--text-muted)' }}
              >
                {flaggedCount}
              </span>
              <span className="ex-confirm-stat__label">Đánh dấu phân vân</span>
            </div>
          </div>
          {(() => {
            const firstUnansweredIdx = orderedQuestions.findIndex(
              (q) => !isQuestionAnsweredInAttempt(attempt, q),
            );
            const firstFlaggedIdx = orderedQuestions.findIndex((q) => flagSet.has(q.id));
            const jumpFromModal = (idx: number) => {
              setSubmitModalOpen(false);
              handleJumpTo(idx);
              window.requestAnimationFrame(() => {
                window.requestAnimationFrame(() => {
                  activeQuestionWrapRef.current?.focus({ preventScroll: false });
                  activeQuestionWrapRef.current?.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start',
                  });
                });
              });
            };
            if (firstUnansweredIdx < 0 && firstFlaggedIdx < 0) return null;
            return (
              <div className="ex-confirm-jumps">
                <p className="ex-field__hint">
                  {unansweredCount > 0 && (
                    <>
                      Còn <strong>{unansweredCount}</strong> câu chưa chọn đáp án.{' '}
                    </>
                  )}
                  {flaggedCount > 0 && (
                    <>
                      Có <strong>{flaggedCount}</strong> câu đang đánh dấu phân vân.
                    </>
                  )}
                </p>
                <div className="ex-confirm-jumps__actions">
                  {firstUnansweredIdx >= 0 && (
                    <button
                      type="button"
                      className="ex-btn ex-btn--sm"
                      onClick={() => jumpFromModal(firstUnansweredIdx)}
                    >
                      Tới câu chưa làm đầu tiên (Câu {firstUnansweredIdx + 1})
                    </button>
                  )}
                  {firstFlaggedIdx >= 0 && (
                    <button
                      type="button"
                      className="ex-btn ex-btn--sm ex-btn--flagged"
                      onClick={() => jumpFromModal(firstFlaggedIdx)}
                    >
                      <Flag size={13} aria-hidden="true" />
                      Tới câu phân vân đầu tiên (Câu {firstFlaggedIdx + 1})
                    </button>
                  )}
                </div>
              </div>
            );
          })()}
        </ConfirmModal>

        {/* Timeout submit prompt when autoSubmitOnTimeout is OFF (edits stay strictly locked) */}
        <ConfirmModal
          open={
            isTimedOutLocked &&
            !clientOptions.autoSubmitOnTimeout &&
            !submitModalOpen &&
            !timeoutModalDismissed
          }
          title="Hết giờ làm bài"
          tone="warning"
          closeOnBackdrop={false}
          closeOnEscape={false}
          confirmLabel="Nộp bài & xem kết quả"
          cancelLabel="Xem lại bài (đã khóa sửa)"
          loading={submitting}
          description="Đồng hồ đếm ngược đã về 00:00 nên toàn bộ lựa chọn đã được khóa. Hãy nộp bài để hệ thống chấm điểm và lưu lịch sử."
          onConfirm={() => void finalizeAttempt('expired')}
          onCancel={() => setTimeoutModalDismissed(true)}
        >
          <div className="ex-confirm-stats">
            <div className="ex-confirm-stat">
              <span className="ex-confirm-stat__num">{answeredCount}</span>
              <span className="ex-confirm-stat__label">Đã trả lời</span>
            </div>
            <div className="ex-confirm-stat">
              <span className="ex-confirm-stat__num">{unansweredCount}</span>
              <span className="ex-confirm-stat__label">Bỏ trống</span>
            </div>
            <div className="ex-confirm-stat">
              <span className="ex-confirm-stat__num">{flaggedCount}</span>
              <span className="ex-confirm-stat__label">Phân vân</span>
            </div>
          </div>
        </ConfirmModal>
      </div>
    );
  }

  // =========================================================================
  // VIEW 2: SUBMITTED / EXPIRED SCORECARD REPORT & REVIEW
  // =========================================================================
  if (!report) {
    return null;
  }

  const sc = report.scorecard;
  const reviewReturnTo = routes.subjectMockAttempt(subjectId, attempt.attemptId, {
    mode: 'review',
  });

  // Separated objective MCQ vs deterministic short-answer vs SELF_CHECK written metrics
  let mcqVerifiedTotal = 0;
  let mcqVerifiedCorrect = 0;
  let shortTotal = 0;
  let shortVerifiedTotal = 0;
  let shortVerifiedCorrect = 0;
  let writtenSelfCheckedCount = 0;

  for (const res of sc.results) {
    if (res.questionType === 'written_code') {
      if (selfCheckByQid[res.questionId]?.outcome) {
        writtenSelfCheckedCount += 1;
      }
      continue;
    }
    if (res.questionType === 'short_answer') {
      shortTotal += 1;
      if (res.verificationStatus === 'VERIFIED') {
        shortVerifiedTotal += 1;
        if (res.outcome === 'CORRECT') shortVerifiedCorrect += 1;
      }
    } else if (res.verificationStatus === 'VERIFIED') {
      mcqVerifiedTotal += 1;
      if (res.outcome === 'CORRECT') mcqVerifiedCorrect += 1;
    }
  }
  const hasMixedAssessment = sc.selfCheckCount > 0 || shortTotal > 0;

  const renderDelta = (delta: number | null | undefined, label?: string) => {
    if (delta === null || delta === undefined) return null;
    if (delta > 0) {
      return (
        <span className="ex-delta ex-delta--up" title={label ?? 'So với lần thi liền trước'}>
          <ArrowUpRight size={12} aria-hidden="true" />+{delta.toFixed(1)}%
        </span>
      );
    }
    if (delta < 0) {
      return (
        <span className="ex-delta ex-delta--down" title={label ?? 'So với lần thi liền trước'}>
          <ArrowDownRight size={12} aria-hidden="true" />
          {delta.toFixed(1)}%
        </span>
      );
    }
    return (
      <span className="ex-delta ex-delta--flat" title={label ?? 'Bằng lần thi liền trước'}>
        <Minus size={11} aria-hidden="true" />
        0.0%
      </span>
    );
  };

  return (
    <div className="page-container page-container--wide ex-page">
      <nav className="ex-breadcrumb" aria-label="Đường dẫn">
        <Link to={routes.subjectMock(subjectId)}>
          <ArrowLeft size={14} aria-hidden="true" />
          Thi thử ({subjectMeta.courseCode})
        </Link>
        <span aria-hidden="true">/</span>
        <span>Kết quả &amp; Xem lại</span>
      </nav>

      <header className="ex-header">
        <div className="ex-header__main">
          <div className="ex-eyebrow">
            <SubjectBadge subjectId={subjectId} size="sm" />
            <span>
              {attempt.status === 'expired' ? 'Đã nộp (hết giờ)' : 'Đã nộp bài'} ·{' '}
              {formatDateTimeVi(attempt.submittedAt ?? attempt.updatedAt)}
            </span>
          </div>
          <h1 className="ex-title">{displayTitle}</h1>
          <p className="ex-subtitle">
            Báo cáo điểm tách bạch câu{' '}
            <strong>{VERIFICATION_LABELS.VERIFIED.toLowerCase()}</strong> khỏi câu{' '}
            {VERIFICATION_LABELS.PROVISIONAL.toLowerCase()} và câu chưa xác minh.
          </p>
        </div>

        <div className="ex-header__actions">
          <button
            type="button"
            className="ex-btn ex-btn--primary"
            disabled={retaking}
            onClick={() => void handleRetake()}
          >
            <RotateCcw size={15} aria-hidden="true" />
            {retaking ? 'Đang tạo…' : 'Thi lại đề này'}
          </button>
          <Link to={routes.subjectMistakes(subjectId)} className="ex-btn ex-btn--tint">
            <BookOpen size={15} aria-hidden="true" />
            Mở Sổ tay lỗi sai
          </Link>
          <Link to={routes.subjectMock(subjectId)} className="ex-btn">
            Quay về trang Thi thử
          </Link>
        </div>
      </header>

      {conflictNotice && (
        <div className="ex-banner ex-banner--warning" role="status">
          <AlertTriangle size={17} className="ex-banner__icon" aria-hidden="true" />
          <div className="ex-banner__body">{conflictNotice}</div>
        </div>
      )}

      {report.staleContractQuestionIds.length > 0 && (
        <div className="ex-banner ex-banner--warning" role="status">
          <AlertTriangle size={17} className="ex-banner__icon" aria-hidden="true" />
          <div className="ex-banner__body">
            <span className="ex-banner__title">Phiên bản đáp án đã được cập nhật</span>
            <span>
              {compareLatestKeys ? (
                <>
                  Đang xem <strong>đối chiếu chỉ đọc</strong> theo đáp án mới nhất cho{' '}
                  <strong>{report.staleContractQuestionIds.length}</strong> câu đã cập nhật. Điểm
                  lịch sử đã lưu trong trình duyệt không bị thay đổi.
                </>
              ) : (
                <>
                  Có <strong>{report.staleContractQuestionIds.length}</strong> câu hỏi trong lượt
                  thi này đã được cập nhật đáp án kể từ lúc nộp. Điểm lịch sử bên dưới được{' '}
                  <strong>giữ nguyên</strong> theo phiên bản tại thời điểm nộp bài.
                </>
              )}
            </span>
            {attempt.snapshot && (
              <div style={{ marginTop: '0.5rem' }}>
                <button
                  type="button"
                  className="ex-btn ex-btn--sm"
                  onClick={() => setCompareLatestKeys((prev) => !prev)}
                >
                  {compareLatestKeys
                    ? 'Quay lại điểm lịch sử đã lưu'
                    : 'So sánh với đáp án mới nhất'}
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Result View Switcher */}
      <div className="ex-tabs" role="tablist" aria-label="Xem báo cáo hoặc từng câu">
        <button
          type="button"
          role="tab"
          aria-selected={resultTab === 'summary'}
          className={`ex-tab${resultTab === 'summary' ? ' ex-tab--active' : ''}`}
          onClick={() => handleSwitchResultTab('summary')}
        >
          <BarChart3 size={15} aria-hidden="true" />
          Tổng quan kết quả
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={resultTab === 'review'}
          className={`ex-tab${resultTab === 'review' ? ' ex-tab--active' : ''}`}
          onClick={() => handleSwitchResultTab('review')}
        >
          <ListChecks size={15} aria-hidden="true" />
          Xem lại từng câu ({orderedQuestions.length})
        </button>
      </div>

      {resultTab === 'summary' ? (
        <>
          {/* HERO SCORECARD */}
          <section className="ex-report-hero" aria-label="Bảng điểm tổng hợp">
            <div className="ex-score-dial">
              <span className="ex-score-dial__label">
                {sc.selfCheckCount > 0
                  ? 'Phần khách quan (đã xác minh)'
                  : `Điểm câu ${VERIFICATION_LABELS.VERIFIED.toLowerCase()}`}
              </span>
              <span className="ex-score-dial__main">
                {sc.verifiedPercent !== null ? `${sc.verifiedPercent.toFixed(1)}%` : '—'}
              </span>
              <span className="ex-score-dial__scale">
                {sc.verifiedTotal > 0
                  ? `${sc.verifiedCorrect}/${sc.verifiedTotal} câu khách quan đúng`
                  : 'Chưa có câu xác minh'}
              </span>
              {sc.simulatedScaleOfficial.score !== null && sc.selfCheckCount === 0 && (
                <span className="ex-badge ex-badge--accent ex-badge--mono">
                  {sc.simulatedScaleOfficial.score.toFixed(2)} / 10 (mô phỏng)
                </span>
              )}
              {sc.selfCheckCount > 0 && (
                <span className="ex-badge ex-badge--warning ex-badge--wrap">
                  Chưa có điểm tổng cuối kỳ (còn {sc.selfCheckCount} câu tự luận chờ tự chấm)
                </span>
              )}
              {comparison &&
                renderDelta(
                  comparison.deltaOfficialPercent,
                  'Chênh lệch tỉ lệ đúng so với lần thi liền trước',
                )}
              <span className="ex-score-dial__note">
                {sc.selfCheckCount > 0
                  ? `Chỉ chấm tự động phần khách quan đã xác minh. ${sc.selfCheckCount} câu tự luận/viết mã tách riêng để tự đối chiếu barem và KHÔNG quy đổi thành điểm tổng chính thức.`
                  : 'Thang 10 chỉ mang tính mô phỏng (chia đều trên câu đã xác minh), không phải biểu điểm chính thức của giảng viên.'}
              </span>
            </div>

            <div className="ex-report-metrics">
              <div className="ex-report-grid">
                <div className="ex-kpi">
                  <span className="ex-kpi__label">Đúng</span>
                  <span className="ex-kpi__value ex-kpi__value--success">
                    {sc.verifiedCorrect}
                  </span>
                  <span className="ex-kpi__sub">trên {sc.verifiedTotal} câu xác minh</span>
                </div>
                <div className="ex-kpi">
                  <span className="ex-kpi__label">Sai</span>
                  <span className="ex-kpi__value ex-kpi__value--error">{sc.verifiedWrong}</span>
                  <span className="ex-kpi__sub">
                    {sc.verifiedWrong > 0 ? 'Đã lưu Sổ lỗi sai' : 'Không có câu sai'}
                  </span>
                </div>
                <div className="ex-kpi">
                  <span className="ex-kpi__label">Bỏ trống</span>
                  <span className="ex-kpi__value">{sc.verifiedUnanswered}</span>
                  <span className="ex-kpi__sub">
                    Tổng bỏ trống: {sc.unansweredCount}/{sc.totalQuestions}
                  </span>
                </div>
                <div className="ex-kpi">
                  <span className="ex-kpi__label">Thời gian làm bài</span>
                  <span className="ex-kpi__value ex-kpi__value--accent">
                    {formatDurationSeconds(report.elapsedSeconds)}
                  </span>
                  <span className="ex-kpi__sub">
                    Giới hạn {attempt.durationMinutes} phút
                    {comparison
                      ? ` (${comparison.deltaElapsedSeconds >= 0 ? '+' : ''}${Math.round(comparison.deltaElapsedSeconds / 60)}p)`
                      : ''}
                  </span>
                </div>
              </div>

              {/* Separated Assessment Sections for IT3100 (MCQ vs Short Answer vs Written SELF_CHECK) */}
              {hasMixedAssessment && (
                <div className="ex-card ex-card--compact ex-card--subtle" data-separated-scorecard="true">
                  <div className="ex-separated-heading">
                    Tách bạch kết quả theo từng phần đánh giá (không gộp trọng số chưa xác nhận)
                  </div>
                  <div className="ex-separated-grid">
                    <div className="ex-separated-part">
                      <span className="ex-separated-part__kicker">
                        (a) Trắc nghiệm khách quan (Tự động chấm)
                      </span>
                      <span className="ex-separated-part__val">
                        {mcqVerifiedCorrect}/{mcqVerifiedTotal} đúng
                      </span>
                      <span className="ex-separated-part__note">
                        Chỉ tính câu đã xác minh (không trừ điểm câu chưa xác minh)
                      </span>
                    </div>

                    {shortTotal > 0 && (
                      <div className="ex-separated-part">
                        <span className="ex-separated-part__kicker">
                          (b) Trả lời ngắn (Chấm tất định Java)
                        </span>
                        <span className="ex-separated-part__val">
                          {shortVerifiedCorrect}/{shortVerifiedTotal} đúng
                        </span>
                        <span className="ex-separated-part__note">
                          Tổng {shortTotal} câu trả lời ngắn trong đề
                        </span>
                      </div>
                    )}

                    {sc.selfCheckCount > 0 && (
                      <div className="ex-separated-part ex-separated-part--written">
                        <span className="ex-separated-part__kicker">
                          {shortTotal > 0 ? '(c)' : '(b)'} Tự luận / Viết mã (Chờ tự chấm barem)
                        </span>
                        <span className="ex-separated-part__val">
                          {writtenSelfCheckedCount}/{sc.selfCheckCount} đã tự chấm
                        </span>
                        <span className="ex-separated-part__note">
                          Đã viết bài {sc.writtenAnsweredCount}/{sc.selfCheckCount} câu · Tách riêng
                          khỏi điểm khách quan
                        </span>
                        <button
                          type="button"
                          className="ex-btn ex-btn--sm ex-btn--primary"
                          style={{ marginTop: '0.35rem', alignSelf: 'flex-start' }}
                          onClick={() => {
                            setReviewFilter('written');
                            handleSwitchResultTab('review');
                          }}
                        >
                          Mở barem tự chấm ({sc.selfCheckCount} câu)
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* Strictly separated non-VERIFIED counters (REG-009) */}
              {(sc.provisionalTotal > 0 || sc.conflictingCount > 0 || sc.unverifiedCount > 0) && (
                <div className="ex-card ex-card--compact ex-card--subtle">
                  <div className="ex-separated-heading">
                    Nhóm câu tách riêng (không gộp vào điểm đã xác minh ở trên)
                  </div>
                  <div className="ex-exam-card__badges">
                    {sc.provisionalTotal > 0 && (
                      <span className="ex-badge ex-badge--provisional ex-mono">
                        {VERIFICATION_LABELS.PROVISIONAL}: khớp {sc.provisionalMatched}/
                        {sc.provisionalTotal}
                        {sc.provisionalPercent !== null ? ` (${sc.provisionalPercent.toFixed(1)}%)` : ''}
                        {' · '}khác {sc.provisionalMismatched}
                        {sc.provisionalUnanswered > 0 ? ` · trống ${sc.provisionalUnanswered}` : ''}
                      </span>
                    )}
                    {sc.conflictingCount > 0 && (
                      <span className="ex-badge ex-badge--conflicting ex-mono">
                        {VERIFICATION_LABELS.CONFLICTING} (không chấm): {sc.conflictingCount} câu
                      </span>
                    )}
                    {sc.unverifiedCount > 0 && (
                      <span className="ex-badge ex-badge--unverified ex-mono">
                        {VERIFICATION_LABELS.UNVERIFIED} (không chấm): {sc.unverifiedCount} câu
                      </span>
                    )}
                  </div>
                  {sc.simulatedScaleIndicative?.score !== null &&
                    sc.simulatedScaleIndicative && (
                      <p className="ex-field__hint">
                        Tham khảo mở rộng ({VERIFICATION_LABELS.VERIFIED.toLowerCase()} +{' '}
                        {VERIFICATION_LABELS.PROVISIONAL.toLowerCase()}):{' '}
                        <strong className="ex-mono">
                          {sc.simulatedScaleIndicative.score.toFixed(2)}/10
                        </strong>{' '}
                        — {sc.simulatedScaleIndicative.noteVi}
                      </p>
                    )}
                  {report.ungradedExcluded.noteVi && (
                    <p className="ex-field__hint">{report.ungradedExcluded.noteVi}</p>
                  )}
                </div>
              )}

              {report.wrongQuestionIds.length > 0 ? (
                <div className="ex-banner ex-banner--success">
                  <CheckCircle2 size={17} className="ex-banner__icon" aria-hidden="true" />
                  <div className="ex-banner__body">
                    <span>
                      Đã tự động lưu <strong>{report.wrongQuestionIds.length}</strong> câu{' '}
                      {VERIFICATION_LABELS.VERIFIED.toLowerCase()} trả lời sai vào{' '}
                      <strong>Sổ tay lỗi sai</strong> (không tạo trùng khi tải lại trang).
                    </span>
                  </div>
                  <div className="ex-banner__actions">
                    <button
                      type="button"
                      className="ex-btn ex-btn--sm ex-btn--primary"
                      onClick={() => {
                        setReviewFilter('wrong');
                        handleSwitchResultTab('review');
                      }}
                    >
                      Xem {report.wrongQuestionIds.length} câu sai
                    </button>
                  </div>
                </div>
              ) : (
                <div className="ex-banner ex-banner--info">
                  <ShieldCheck size={17} className="ex-banner__icon" aria-hidden="true" />
                  <div className="ex-banner__body">
                    <span>
                      {sc.verifiedTotal > 0 && sc.verifiedCorrect === sc.verifiedTotal
                        ? 'Xuất sắc! Bạn đã trả lời đúng toàn bộ câu đã xác minh trong đề.'
                        : 'Không có câu đã xác minh nào bị chọn sai trong lượt thi này.'}
                    </span>
                  </div>
                  <div className="ex-banner__actions">
                    <button
                      type="button"
                      className="ex-btn ex-btn--sm"
                      onClick={() => handleSwitchResultTab('review')}
                    >
                      Xem lại chi tiết
                      <ArrowRight size={13} aria-hidden="true" />
                    </button>
                  </div>
                </div>
              )}
            </div>
          </section>

          {/* CHAPTER-BY-CHAPTER BREAKDOWN */}
          <section className="ex-card" aria-label="Phân tích kết quả theo chương">
            <div className="ex-nav-header">
              <h2>Phân tích theo chương</h2>
              <span className="ex-badge ex-badge--mono">
                {report.chapterBreakdown.length} chương
              </span>
            </div>

            {report.chapterBreakdown.length === 0 ? (
              <p className="ex-field__hint">Chưa có dữ liệu phân bố theo chương.</p>
            ) : (
              <div className="ex-breakdown-list">
                {report.chapterBreakdown.map((row) => {
                  const pct = row.verifiedPercent;
                  const fillTone =
                    pct === null
                      ? 'ex-progress__fill--unverified'
                      : pct >= 80
                        ? 'ex-progress__fill--success'
                        : pct >= 50
                          ? 'ex-progress__fill--warning'
                          : 'ex-progress__fill--error';
                  const delta = chapterDeltaMap.get(row.chapterId);

                  return (
                    <div key={row.chapterId} className="ex-breakdown-row">
                      <div className="ex-breakdown-row__info">
                        <span className="ex-breakdown-row__title">{row.chapterTitle}</span>
                        <span className="ex-breakdown-row__sub ex-mono">
                          Tổng {row.total} câu · {VERIFICATION_LABELS.VERIFIED}:{' '}
                          {row.verifiedCorrect}/{row.verifiedTotal}
                          {row.wrongQuestionIds.length > 0
                            ? ` · Sai: ${row.wrongQuestionIds.length}`
                            : ''}
                          {row.provisionalTotal > 0
                            ? ` · ${VERIFICATION_LABELS.PROVISIONAL}: ${row.provisionalMatch}/${row.provisionalTotal}`
                            : ''}
                          {row.ungradedTotal > 0 ? ` · Chưa chấm: ${row.ungradedTotal}` : ''}
                        </span>
                      </div>

                      <div className="ex-breakdown-row__bar">
                        <div className="ex-breakdown-row__pct">
                          <span>{pct !== null ? `${pct.toFixed(1)}%` : 'Chưa có câu xác minh'}</span>
                          {renderDelta(delta, 'So với lần thi liền trước ở chương này')}
                        </div>
                        <div
                          className="ex-progress__track ex-progress__track--lg"
                          role="progressbar"
                          aria-valuenow={pct ?? 0}
                          aria-valuemin={0}
                          aria-valuemax={100}
                          aria-label={`${row.chapterTitle}: ${pct !== null ? `${pct.toFixed(1)}%` : 'chưa chấm'}`}
                        >
                          <span
                            className={`ex-progress__fill ${fillTone}`}
                            style={{ width: `${pct ?? 0}%` }}
                          />
                        </div>
                      </div>

                      <div>
                        <Link
                          to={routes.subjectPractice(subjectId, { chapter: row.chapterId })}
                          className="ex-btn ex-btn--sm"
                        >
                          Ôn chương này
                          <ArrowRight size={13} aria-hidden="true" />
                        </Link>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
        </>
      ) : (
        /* REVIEW TAB — REG-004 (width: 100%) + REG-005 (scrollTop stability) */
        <section className="ex-review-shell" aria-label="Xem lại chi tiết từng câu hỏi">
          <div className="ex-filter-bar">
            <div className="ex-pill-strip" role="group" aria-label="Lọc câu hỏi xem lại">
              <button
                type="button"
                className={`ex-pill${reviewFilter === 'all' ? ' ex-pill--active' : ''}`}
                onClick={() => handleSelectReviewFilter('all')}
              >
                Tất cả <span className="ex-pill__count">{reviewCounts.all}</span>
              </button>
              <button
                type="button"
                className={`ex-pill${reviewFilter === 'wrong' ? ' ex-pill--active' : ''}`}
                onClick={() => handleSelectReviewFilter('wrong')}
              >
                Câu sai <span className="ex-pill__count">{reviewCounts.wrong}</span>
              </button>
              <button
                type="button"
                className={`ex-pill${reviewFilter === 'correct' ? ' ex-pill--active' : ''}`}
                onClick={() => handleSelectReviewFilter('correct')}
              >
                Câu đúng <span className="ex-pill__count">{reviewCounts.correct}</span>
              </button>
              <button
                type="button"
                className={`ex-pill${reviewFilter === 'flagged' ? ' ex-pill--active' : ''}`}
                onClick={() => handleSelectReviewFilter('flagged')}
              >
                Đã đánh dấu <span className="ex-pill__count">{reviewCounts.flagged}</span>
              </button>
              <button
                type="button"
                className={`ex-pill${reviewFilter === 'ungraded' ? ' ex-pill--active' : ''}`}
                onClick={() => handleSelectReviewFilter('ungraded')}
              >
                Chưa chấm (chưa xác minh){' '}
                <span className="ex-pill__count">{reviewCounts.ungraded}</span>
              </button>
              {reviewCounts.provisional > 0 && (
                <button
                  type="button"
                  className={`ex-pill${reviewFilter === 'provisional' ? ' ex-pill--active' : ''}`}
                  onClick={() => handleSelectReviewFilter('provisional')}
                >
                  {VERIFICATION_LABELS.PROVISIONAL}{' '}
                  <span className="ex-pill__count">{reviewCounts.provisional}</span>
                </button>
              )}
              {reviewCounts.written > 0 && (
                <button
                  type="button"
                  className={`ex-pill${reviewFilter === 'written' ? ' ex-pill--active' : ''}`}
                  onClick={() => handleSelectReviewFilter('written')}
                >
                  Tự luận (Tự chấm) <span className="ex-pill__count">{reviewCounts.written}</span>
                </button>
              )}
              {reviewCounts.blank > 0 && (
                <button
                  type="button"
                  className={`ex-pill${reviewFilter === 'blank' ? ' ex-pill--active' : ''}`}
                  onClick={() => handleSelectReviewFilter('blank')}
                >
                  Bỏ trống <span className="ex-pill__count">{reviewCounts.blank}</span>
                </button>
              )}
            </div>
          </div>

          <SourceViewerSplitLayout
            subjectId={subjectId}
            controller={sourceViewer}
            showPreCheckAnswerNotice={false}
          >
          <div ref={reviewPaneRef} className="ex-review-pane">
            {filteredReviewItems.length === 0 ? (
              <EmptyState
                compact
                icon={<CheckCircle2 size={24} />}
                title="Không có câu hỏi nào trong bộ lọc này"
                description="Chọn bộ lọc khác hoặc xem lại toàn bộ đề thi."
                action={
                  <button
                    type="button"
                    className="ex-btn ex-btn--sm ex-btn--primary"
                    onClick={() => handleSelectReviewFilter('all')}
                  >
                    Hiển thị tất cả ({reviewCounts.all})
                  </button>
                }
              />
            ) : (
              filteredReviewItems.map(
                ({ question, index, result, selected, textAnswer, isFlagged }) => {
                  const disp = resolveDisplayOptions(
                    question,
                    clientOptions.optionOrderByQuestion,
                  );
                  const sharedCtx = question.sharedContextId
                    ? contextsById.get(question.sharedContextId) ?? null
                    : null;
                  const qNumLabel = formatOriginalExamQuestionLabel(
                    question,
                    attempt.mode === 'original_exam' ? attempt.examId : null,
                    index,
                    orderedQuestions.length,
                  );
                  const qSources = resolveQuestionSources(question, materialsById, {
                    includeAnswerProvenance: true,
                    questionLabel: qNumLabel,
                  });
                  const savedSelfCheck = selfCheckByQid[question.id];
                  return (
                    <QuestionCard
                      key={question.id}
                      question={question}
                      sharedContext={sharedCtx}
                      mode="review"
                      selectedOptionIds={selected}
                      textAnswer={textAnswer}
                      selfCheckOutcome={savedSelfCheck?.outcome}
                      selfCheckRubricIds={savedSelfCheck?.rubricIds}
                      onSaveSelfCheck={
                        question.questionType === 'written_code'
                          ? (outcome, rubricIds) =>
                              handleSavePostExamSelfCheck(question, outcome, rubricIds)
                          : undefined
                      }
                      savingSelfCheck={savingSelfCheckQid === question.id}
                      disabled
                      gradeResult={result}
                      showSolution
                      displayOptions={disp.options}
                      optionsShuffled={disp.isShuffled}
                      questionNumberLabel={qNumLabel}
                      chapterLabel={chapterLabels.chapters.get(question.chapterId)}
                      topicLabel={chapterLabels.topics.get(question.topicId)}
                      materialsById={materialsById}
                      lessonsById={lessonsById}
                      examsById={examsById}
                      returnTo={reviewReturnTo}
                      returnLabel={`Xem lại: ${displayTitle}`}
                      onOpenSource={(ref) => sourceViewer.openForQuestion(qSources, ref)}
                      headerActions={
                        <SourceTriggerButton
                          label={qSources.triggerLabel}
                          active={sourceViewer.isQuestionOpen(question.id)}
                          title={qSources.targets[0]?.optionLabel}
                          onClick={() => sourceViewer.toggleForQuestion(qSources)}
                        />
                      }
                      isFlagged={isFlagged}
                    />
                  );
                },
              )
            )}
          </div>
          </SourceViewerSplitLayout>
        </section>
      )}
    </div>
  );
}
