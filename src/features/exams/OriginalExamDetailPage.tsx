import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Link,
  Navigate,
  useParams,
  useSearchParams,
} from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Bookmark,
  CheckCheck,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Clock,
  Eye,
  FileText,
  Info,
  LayoutGrid,
  Lightbulb,
  List,
  Lock,
  RotateCcw,
  Timer,
} from 'lucide-react';
import {
  CollapsiblePanel,
  CollapsiblePanelReopenButton,
  type CollapsiblePanelMode,
} from '@/components/CollapsiblePanel';
import { ConfirmModal } from '@/components/ConfirmModal';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { MathText } from '@/components/MathText';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import { SourceTriggerButton } from '@/components/SourceTriggerButton';
import {
  SourceViewerSplitLayout,
  useSourceViewer,
} from '@/components/SourceViewerSplitLayout';
import { resolveQuestionSources } from '@/core/engine/sourceViewer';
import { CompletenessBadge } from '@/components/StatusBadge';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import {
  detectAnswerContractStaleness,
  getEffectiveExamCompleteness,
  gradeQuestion,
  resolveMaterialAccess,
  type QuestionGradeResult,
} from '@/core/engine';
import {
  SUBJECT_REGISTRY,
  type BookmarkRecord,
  type ExamAnswerKeyStatus,
  type Lesson,
  type MaterialRecord,
  type MistakeRecord,
  type OriginalExam,
  type Question,
  type QuestionDraftRecord,
  type QuestionHint,
  type QuestionProgressRecord,
  type SelfCheckOutcome,
  type SharedContext,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import { formatSemesterLabel, isEditableTarget, normalizeShortcut } from '@/core/utils';
import {
  VERIFICATION_LABELS,
  sanitizeStudentText,
  stripSubjectPrefix,
} from '@/core/utils/studentText';
import { QuestionCard } from '@/features/practice/QuestionCard';
import { db, makeScopedId, savePostExamSelfCheck } from '@/storage/db';
import './exams.css';

type ExamViewMode = 'single' | 'full';

const ANSWER_KEY_LABELS: Record<
  ExamAnswerKeyStatus,
  { readonly label: string; readonly tone: 'success' | 'warning' | 'info' | 'neutral' }
> = {
  COMPLETE_OFFICIAL: { label: 'Đáp án chính thức đầy đủ', tone: 'success' },
  PARTIAL_KEY: { label: 'Đáp án một phần', tone: 'warning' },
  COMMUNITY_KEY: { label: 'Đáp án tham khảo', tone: 'warning' },
  MIXED: { label: 'Nhiều nguồn đáp án', tone: 'info' },
  NO_KEY: { label: VERIFICATION_LABELS.UNVERIFIED, tone: 'neutral' },
};

function cleanExamTitle(title: string, subjectId: SubjectId): string {
  return stripSubjectPrefix(sanitizeStudentText(title), subjectId);
}

function cleanExamCopy(raw: string): string {
  const base = sanitizeStudentText(raw);
  if (!base) return '';
  return base
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\banswerContractVersion\b/g, 'phiên bản đáp án')
    .replace(/\bVERIFIED\b/g, VERIFICATION_LABELS.VERIFIED.toLowerCase())
    .replace(/\bPROVISIONAL\b/g, VERIFICATION_LABELS.PROVISIONAL.toLowerCase())
    .replace(/\bCONFLICTING\b/g, VERIFICATION_LABELS.CONFLICTING.toLowerCase())
    .replace(/\bUNVERIFIED\b/g, VERIFICATION_LABELS.UNVERIFIED.toLowerCase())
    .replace(/\bChưa có key\b/gi, VERIFICATION_LABELS.UNVERIFIED)
    .replace(/\(\s*#[0-9a-f]{5,8}\s*[,;—–-]\s*/gi, '(')
    .replace(/\(\s*#[0-9a-f]{5,8}\s*\)/gi, '')
    .replace(/#[0-9a-f]{5,8}\b/gi, '')
    .replace(/:\s*\d+\s*[×x]\s*\d+đ(?:\s*\+\s*Q\d+\s*\d+đ)?(?:\s*=\s*\d+đ)?/gi, '')
    .replace(/\b\d+\s*[×x]\s*\d+đ(?:\s*\+\s*Q\d+\s*\d+đ)?(?:\s*=\s*\d+đ)?/gi, '')
    .replace(/,\s*results hidden\s*(?:—|–|-)\s*/gi, ', ')
    .replace(/\s*\(\s*results hidden\s*\)/gi, '')
    .replace(/'ungraded,\s*results hidden'/gi, "'chưa công bố đáp án'")
    .replace(/\bresults hidden\b/gi, 'chưa công bố đáp án')
    .replace(/trang\s+ảnh chụp màn hình Moodle/gi, 'trang đề Moodle')
    .replace(/ảnh chụp màn hình Moodle/gi, 'trang đề Moodle')
    .replace(/\s*từ hình học vector PDF và sửa thứ tự công thức MathJax/gi, ' từ tài liệu gốc')
    .replace(/\(\s*không có text layer,\s*/gi, '(')
    .replace(/văn bản vector-outlined\s*\(OCR Apple Vision bổ sung ([^)]+)\)/gi, 'bản quét (bổ sung $1)')
    .replace(/\bpixel-identical\b/gi, 'trùng khớp')
    .replace(/\b(?:ID|câu)\s+canonical\b/gi, 'câu hỏi gốc')
    .replace(/\bcanonical\b/gi, 'dùng chung')
    .replace(/\(\s*>=\s*85%\s*confidence,\s*/gi, '(')
    .replace(/\btrùng byte\s*MD5\b/gi, 'trùng lặp hoàn toàn')
    .replace(/,?\s*đã OCR lưu tại\s+\.work\/[^\s)]+/gi, ', đã tách riêng')
    .replace(/\.work\/[^\s)]+/gi, 'kho lưu trữ nội bộ')
    .replace(/\(\s*[,;—–-]\s*/g, '(')
    .replace(/[,;—–-]\s*\)/g, ')')
    .replace(/\(\s*\)/g, '')
    .replace(/\/\s*\)/g, ')')
    .replace(/[ \t]{2,}/g, ' ')
    .replace(/ +([,.;:!?])/g, '$1')
    .trim();
}

function formatOrigQuestionNumber(
  question: Question,
  examId: string,
  fallbackIndex: number,
): { readonly label: string; readonly shortNum: string; readonly section?: string } {
  const ref = question.originalExamRefs.find((r) => r.examId === examId);
  const raw =
    ref?.questionNumber ??
    question.sourceRefs.find((s) => s.originalQuestionNumber)?.originalQuestionNumber;
  if (raw && raw.trim().length > 0) {
    const cleaned = raw.trim();
    const label = /^(câu|q|bài)\b/i.test(cleaned) ? cleaned : `Câu ${cleaned}`;
    const shortNum = cleaned.replace(/^(câu|bài)\s+/i, '');
    return { label, shortNum, section: ref?.section };
  }
  const num = String(fallbackIndex + 1);
  return { label: `Câu ${num}`, shortNum: num, section: ref?.section };
}

function getQuestionPdfPage(question: Question, exam: OriginalExam): number | undefined {
  const sameMat = question.sourceRefs.find(
    (s) => s.materialId === exam.sourceMaterialId && s.pdfPage !== undefined,
  );
  if (sameMat?.pdfPage !== undefined) return sameMat.pdfPage;
  const anyPage = question.sourceRefs.find((s) => s.pdfPage !== undefined);
  return anyPage?.pdfPage ?? exam.pdfPageStart;
}

function verdictToLabel(verdict: QuestionDraftRecord['lastVerdict']): string {
  switch (verdict) {
    case 'correct':
      return 'Đúng';
    case 'incorrect':
      return 'Sai';
    case 'provisional_match':
      return 'Khớp đáp án tham khảo';
    case 'provisional_mismatch':
      return 'Khác đáp án tham khảo';
    case 'ungraded_conflicting':
      return `${VERIFICATION_LABELS.CONFLICTING} (không chấm)`;
    case 'ungraded_unverified':
      return `${VERIFICATION_LABELS.UNVERIFIED} (không chấm)`;
    default:
      return 'Đã kiểm tra';
  }
}

export interface OriginalExamDetailPageProps {
  subjectId?: SubjectId;
  examId?: string;
  pack?: SubjectPack;
}

export function OriginalExamDetailPage({
  subjectId: propSubjectId,
  examId: propExamId,
  pack: propPack,
}: OriginalExamDetailPageProps = {}) {
  const params = useParams<{ subjectId?: string; examId?: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const subjectId = propSubjectId ?? parseSubjectId(params.subjectId);
  const examId = propExamId ?? params.examId ?? '';
  const { dataVersion, pushToast } = useApp();

  const packState = useSubjectPack(subjectId, {
    enabled: propPack === undefined && subjectId !== null,
  });
  const pack = propPack ?? packState.pack;

  const initialView: ExamViewMode = searchParams.get('view') === 'full' ? 'full' : 'single';
  const queryQid = searchParams.get('q');

  const [viewMode, setViewMode] = useState<ExamViewMode>(initialView);
  const [activeIndex, setActiveIndex] = useState(0);
  const [mobileRailOpen, setMobileRailOpen] = useState(false);
  const [infoOpen, setInfoOpen] = useState(false);
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false);

  // Per-question decoupled state maps (REG-002 & REG-008)
  const [draftsByQid, setDraftsByQid] = useState<Record<string, QuestionDraftRecord>>({});
  const draftsRef = useRef<Record<string, QuestionDraftRecord>>({});
  draftsRef.current = draftsByQid;

  const [gradeResultsByQid, setGradeResultsByQid] = useState<
    Record<string, QuestionGradeResult>
  >({});
  const [revealedSolutionByQid, setRevealedSolutionByQid] = useState<Record<string, boolean>>({});
  const [panelModeByQid, setPanelModeByQid] = useState<Record<string, CollapsiblePanelMode>>({});
  const [hintPanelModeByQid, setHintPanelModeByQid] = useState<
    Record<string, CollapsiblePanelMode>
  >({});
  const [bookmarkedIds, setBookmarkedIds] = useState<ReadonlySet<string>>(() => new Set());

  const exam = useMemo<OriginalExam | null>(() => {
    if (!pack || !subjectId || !examId) return null;
    return pack.exams.find((e) => e.subjectId === subjectId && e.id === examId) ?? null;
  }, [pack, subjectId, examId]);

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

  const chapterTitleById = useMemo(() => {
    const map = new Map<string, string>();
    const topicMap = new Map<string, string>();
    if (!pack || !subjectId) return { chapters: map, topics: topicMap };
    for (const ch of pack.chapters) {
      if (ch.subjectId !== subjectId) continue;
      map.set(ch.id, ch.code ? `${ch.code} · ${ch.title}` : ch.title);
      for (const tp of ch.topics) {
        topicMap.set(tp.id, tp.title);
      }
    }
    return { chapters: map, topics: topicMap };
  }, [pack, subjectId]);

  // Resolve EXACT exam.questionOrder (never mixing GENERATED_PRACTICE).
  const { orderedQuestions, missingOrderIds } = useMemo(() => {
    if (!pack || !exam || !subjectId) {
      return { orderedQuestions: [] as Question[], missingOrderIds: [] as string[] };
    }
    const qMap = new Map<string, Question>();
    for (const q of pack.questions) {
      if (q.subjectId === subjectId && q.sourceType !== 'GENERATED_PRACTICE') {
        qMap.set(q.id, q);
      }
    }
    const resolved: Question[] = [];
    const missing: string[] = [];
    for (const qid of exam.questionOrder) {
      const q = qMap.get(qid);
      if (q) resolved.push(q);
      else missing.push(qid);
    }
    return { orderedQuestions: resolved, missingOrderIds: missing };
  }, [pack, exam, subjectId]);

  // Reset per-exam UI state cleanly when subjectId or examId changes.
  useEffect(() => {
    setDraftsByQid({});
    draftsRef.current = {};
    setGradeResultsByQid({});
    setRevealedSolutionByQid({});
    setPanelModeByQid({});
    setHintPanelModeByQid({});
    setBookmarkedIds(new Set());
    setActiveIndex(0);
    setMobileRailOpen(false);
    setInfoOpen(false);
    setResetConfirmOpen(false);
  }, [subjectId, examId]);

  // Honor `?q=<questionId>` deep-link returning from PDF viewer or bookmark.
  useEffect(() => {
    if (!queryQid || orderedQuestions.length === 0) return;
    const idx = orderedQuestions.findIndex((q) => q.id === queryQid);
    if (idx >= 0) {
      setActiveIndex(idx);
      if (viewMode === 'full' && typeof document !== 'undefined') {
        window.requestAnimationFrame(() => {
          const el = document.getElementById(`orig-q-${queryQid}`);
          el?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        });
      }
    }
  }, [queryQid, orderedQuestions, viewMode]);

  // Load persisted drafts & bookmarks from Dexie strictly for this subject & exam (REG-003).
  useEffect(() => {
    if (!subjectId || !exam || orderedQuestions.length === 0) return undefined;
    let cancelled = false;
    const qidSet = new Set(orderedQuestions.map((q) => q.id));
    const qById = new Map(orderedQuestions.map((q) => [q.id, q]));

    void Promise.all([
      db.questionDrafts.where('subjectId').equals(subjectId).toArray(),
      db.bookmarks.where('subjectId').equals(subjectId).toArray(),
    ])
      .then(([drafts, bookmarks]) => {
        if (cancelled) return;
        const nextDrafts: Record<string, QuestionDraftRecord> = {};
        const nextGrades: Record<string, QuestionGradeResult> = {};
        const nextPanels: Record<string, CollapsiblePanelMode> = {};
        const nextHintPanels: Record<string, CollapsiblePanelMode> = {};

        for (const d of drafts) {
          if (d.subjectId !== subjectId || !qidSet.has(d.questionId)) continue;
          nextDrafts[d.questionId] = d;
          const q = qById.get(d.questionId);
          if (q && d.lastVerdict && d.lastVerdict !== 'invalid_input' && d.selectedOptionIds.length > 0) {
            nextGrades[d.questionId] = gradeQuestion(q, d.selectedOptionIds);
            nextPanels[d.questionId] = 'expanded';
          }
          if (d.revealedHintLevel > 0) {
            nextHintPanels[d.questionId] = 'expanded';
          }
        }

        const bmSet = new Set<string>();
        for (const b of bookmarks) {
          if (b.subjectId === subjectId && qidSet.has(b.questionId)) {
            bmSet.add(b.questionId);
          }
        }

        draftsRef.current = nextDrafts;
        setDraftsByQid(nextDrafts);
        setGradeResultsByQid(nextGrades);
        setPanelModeByQid(nextPanels);
        setHintPanelModeByQid(nextHintPanels);
        setBookmarkedIds(bmSet);
      })
      .catch(() => {
        // Non-fatal in restricted storage mode
      });

    return () => {
      cancelled = true;
    };
  }, [subjectId, exam, orderedQuestions, dataVersion]);

  const updateUrlParams = useCallback(
    (patch: { q?: string; view?: ExamViewMode }) => {
      const next = new URLSearchParams(searchParams);
      if (patch.q !== undefined) next.set('q', patch.q);
      if (patch.view !== undefined) {
        if (patch.view === 'full') next.set('view', 'full');
        else next.delete('view');
      }
      setSearchParams(next, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  const selectQuestionByIndex = useCallback(
    (idx: number) => {
      const clamped = Math.max(0, Math.min(orderedQuestions.length - 1, idx));
      const target = orderedQuestions[clamped];
      setActiveIndex(clamped);
      setMobileRailOpen(false);
      if (target) {
        updateUrlParams({ q: target.id });
        if (viewMode === 'full' && typeof document !== 'undefined') {
          const el = document.getElementById(`orig-q-${target.id}`);
          el?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      }
    },
    [orderedQuestions, updateUrlParams, viewMode],
  );

  const buildBaseDraft = useCallback(
    (question: Question, now: number): QuestionDraftRecord => {
      const existing = draftsRef.current[question.id];
      if (existing) return existing;
      return {
        id: makeScopedId(question.subjectId, question.id),
        subjectId: question.subjectId,
        questionId: question.id,
        selectedOptionIds: [],
        scratchpad: '',
        revealedHintLevel: 0,
        collapsedHintLevels: [],
        answerContractVersion: question.answerContractVersion,
        contentVersion: question.contentVersion,
        updatedAt: now,
      };
    },
    [],
  );

  // REG-008: Editing selection immediately clears active verdict & archives to previousCheck.
  const handleChangeSelection = useCallback(
    (question: Question, nextOptionIds: string[]) => {
      const now = Date.now();
      const base = buildBaseDraft(question, now);
      const hadVerdict = base.lastVerdict !== undefined;
      const previousCheck =
        hadVerdict && base.lastVerdict
          ? {
              selectedOptionIds: base.selectedOptionIds,
              verdict: base.lastVerdict,
              message: base.lastVerdictMessage ?? verdictToLabel(base.lastVerdict),
              checkedAt: base.updatedAt,
            }
          : base.previousCheck;

      const updated: QuestionDraftRecord = {
        ...base,
        selectedOptionIds: nextOptionIds,
        lastVerdict: undefined,
        lastVerdictMessage: undefined,
        previousCheck,
        answerContractVersion: question.answerContractVersion,
        contentVersion: question.contentVersion,
        updatedAt: now,
      };

      draftsRef.current = { ...draftsRef.current, [question.id]: updated };
      setDraftsByQid(draftsRef.current);

      setGradeResultsByQid((prev) => {
        if (!(question.id in prev)) return prev;
        const copy = { ...prev };
        delete copy[question.id];
        return copy;
      });
      setRevealedSolutionByQid((prev) => {
        if (!prev[question.id]) return prev;
        const copy = { ...prev };
        delete copy[question.id];
        return copy;
      });

      void db.questionDrafts.put(updated).catch(() => undefined);
    },
    [buildBaseDraft],
  );

  const persistProgressAndMistake = useCallback(
    async (question: Question, result: QuestionGradeResult, now: number) => {
      if (!subjectId || !exam || result.verdict === 'unanswered') return;
      const scopedId = makeScopedId(subjectId, question.id);

      await db.transaction('rw', db.questionProgress, db.mistakes, async () => {
        const existingProg = await db.questionProgress.get(scopedId);
        const isCorrect = result.outcome === 'CORRECT';
        const isWrong = result.outcome === 'INCORRECT';

        const nextProg: QuestionProgressRecord = {
          id: scopedId,
          subjectId,
          questionId: question.id,
          attemptCount: (existingProg?.attemptCount ?? 0) + 1,
          correctCount: (existingProg?.correctCount ?? 0) + (isCorrect ? 1 : 0),
          wrongCount: (existingProg?.wrongCount ?? 0) + (isWrong ? 1 : 0),
          lastSelectedOptionIds: result.selectedOptionIds,
          lastVerdict: result.verdict === 'unanswered' ? undefined : result.verdict,
          lastVerificationStatus: question.verificationStatus,
          answerContractVersion: question.answerContractVersion,
          contentVersion: question.contentVersion,
          firstAttemptAt: existingProg?.firstAttemptAt ?? now,
          lastAttemptAt: now,
          updatedAt: now,
        };
        await db.questionProgress.put(nextProg);

        // STRICT REG-018: only log VERIFIED incorrect answers as mistakes.
        if (result.shouldRecordMistake) {
          const attemptKey = `orig:${subjectId}:${exam.id}:${question.id}:${now}`;
          const existingMistake = await db.mistakes.get(scopedId);
          const entry = {
            attemptKey,
            context: 'practice' as const,
            selectedOptionIds: result.selectedOptionIds,
            timestamp: now,
          };
          if (!existingMistake) {
            const created: MistakeRecord = {
              id: scopedId,
              subjectId,
              questionId: question.id,
              chapterId: question.chapterId,
              topicId: question.topicId,
              wrongCount: 1,
              lastWrongAt: now,
              lastSelectedOptionIds: result.selectedOptionIds,
              history: [entry],
              reviewStatus: 'unresolved',
              personalNote: '',
              updatedAt: now,
            };
            await db.mistakes.put(created);
          } else {
            await db.mistakes.put({
              ...existingMistake,
              wrongCount: existingMistake.wrongCount + 1,
              lastWrongAt: now,
              lastSelectedOptionIds: result.selectedOptionIds,
              history: [entry, ...existingMistake.history].slice(0, 30),
              reviewStatus:
                existingMistake.reviewStatus === 'resolved'
                  ? 'reviewing'
                  : existingMistake.reviewStatus,
              updatedAt: now,
            });
          }
        }
      });
    },
    [subjectId, exam],
  );

  const [savingSelfCheckQid, setSavingSelfCheckQid] = useState<string | null>(null);
  const pendingTextTimersRef = useRef<Map<string, number>>(new Map());

  useEffect(() => {
    const timers = pendingTextTimersRef.current;
    return () => {
      for (const timerId of timers.values()) {
        window.clearTimeout(timerId);
      }
      timers.clear();
    };
  }, []);

  const handleChangeTextAnswer = useCallback(
    (question: Question, nextText: string) => {
      const now = Date.now();
      const base = buildBaseDraft(question, now);
      if ((base.textAnswer ?? '') === nextText) return;

      const updated: QuestionDraftRecord = {
        ...base,
        textAnswer: nextText,
        lastVerdict: question.questionType === 'short_answer' ? undefined : base.lastVerdict,
        lastVerdictMessage:
          question.questionType === 'short_answer' ? undefined : base.lastVerdictMessage,
        answerContractVersion: question.answerContractVersion,
        contentVersion: question.contentVersion,
        updatedAt: now,
      };
      draftsRef.current = { ...draftsRef.current, [question.id]: updated };
      setDraftsByQid(draftsRef.current);

      if (question.questionType === 'short_answer') {
        setGradeResultsByQid((prev) => {
          if (!(question.id in prev)) return prev;
          const copy = { ...prev };
          delete copy[question.id];
          return copy;
        });
      }

      const existingTimer = pendingTextTimersRef.current.get(question.id);
      if (existingTimer !== undefined) {
        window.clearTimeout(existingTimer);
      }
      const timerId = window.setTimeout(() => {
        pendingTextTimersRef.current.delete(question.id);
        const latest = draftsRef.current[question.id];
        if (latest) {
          void db.questionDrafts.put(latest).catch(() => undefined);
        }
      }, 1000);
      pendingTextTimersRef.current.set(question.id, timerId);
    },
    [buildBaseDraft],
  );

  const handleSaveSelfCheck = useCallback(
    async (question: Question, outcome: SelfCheckOutcome, rubricIds: string[]) => {
      if (!subjectId) return;
      setSavingSelfCheckQid(question.id);
      try {
        const textAnswer = draftsRef.current[question.id]?.textAnswer ?? '';
        const { draft } = await savePostExamSelfCheck({
          subjectId,
          questionId: question.id,
          textAnswer,
          selfCheckOutcome: outcome,
          selfCheckRubricIds: rubricIds,
          verificationStatus: question.verificationStatus,
          answerContractVersion: question.answerContractVersion,
          contentVersion: question.contentVersion,
        });
        draftsRef.current = { ...draftsRef.current, [question.id]: draft };
        setDraftsByQid(draftsRef.current);
        pushToast({
          tone: 'success',
          title: 'Đã lưu kết quả tự chấm barem',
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
    [subjectId, pushToast],
  );

  const handleCheckQuestion = useCallback(
    async (question: Question) => {
      const currentDraft = draftsRef.current[question.id];
      const selected = currentDraft?.selectedOptionIds ?? [];
      const textAnswer = currentDraft?.textAnswer ?? '';

      if (question.questionType === 'written_code') {
        setRevealedSolutionByQid((prev) => ({ ...prev, [question.id]: true }));
        setPanelModeByQid((prev) => ({ ...prev, [question.id]: 'expanded' }));
        return;
      }

      if (question.questionType === 'short_answer') {
        if (textAnswer.trim().length === 0) {
          pushToast({
            tone: 'warning',
            title: 'Chưa nhập đáp án',
            description: 'Hãy nhập câu trả lời ngắn trước khi kiểm tra (hoặc nhấn "Xem lời giải").',
          });
          return;
        }
      } else if (selected.length === 0) {
        pushToast({
          tone: 'warning',
          title: 'Chưa chọn phương án',
          description: 'Hãy chọn ít nhất một đáp án trước khi kiểm tra (hoặc nhấn "Xem lời giải").',
        });
        return;
      }

      const now = Date.now();
      const result =
        question.questionType === 'short_answer'
          ? gradeQuestion(question, { selectedOptionIds: [], textAnswer })
          : gradeQuestion(question, selected);
      const base = buildBaseDraft(question, now);
      const updatedDraft: QuestionDraftRecord = {
        ...base,
        selectedOptionIds: result.selectedOptionIds,
        ...(question.questionType === 'short_answer' ? { textAnswer } : {}),
        lastVerdict: result.verdict === 'unanswered' ? undefined : result.verdict,
        lastVerdictMessage: result.messageVi,
        answerContractVersion: question.answerContractVersion,
        contentVersion: question.contentVersion,
        updatedAt: now,
      };

      draftsRef.current = { ...draftsRef.current, [question.id]: updatedDraft };
      setDraftsByQid(draftsRef.current);
      setGradeResultsByQid((prev) => ({ ...prev, [question.id]: result }));
      setPanelModeByQid((prev) => ({ ...prev, [question.id]: 'expanded' }));

      try {
        await db.questionDrafts.put(updatedDraft);
        await persistProgressAndMistake(question, result, now);
      } catch {
        // Non-fatal in private browsing
      }
    },
    [buildBaseDraft, persistProgressAndMistake, pushToast],
  );

  const handleBatchCheckAll = useCallback(async () => {
    const candidates = orderedQuestions.filter((q) => {
      if (q.questionType === 'written_code') return false;
      const d = draftsRef.current[q.id];
      const hasInput =
        q.questionType === 'short_answer'
          ? Boolean(d?.textAnswer && d.textAnswer.trim().length > 0)
          : (d?.selectedOptionIds?.length ?? 0) > 0;
      return hasInput && !gradeResultsByQid[q.id];
    });
    if (candidates.length === 0) {
      pushToast({
        tone: 'info',
        title: 'Không có câu mới cần kiểm tra',
        description: 'Hãy chọn đáp án cho ít nhất một câu chưa kiểm tra.',
      });
      return;
    }

    const now = Date.now();
    const nextDrafts = { ...draftsRef.current };
    const nextGrades = { ...gradeResultsByQid };
    const nextPanels = { ...panelModeByQid };

    for (const q of candidates) {
      const sel = nextDrafts[q.id]?.selectedOptionIds ?? [];
      const txt = nextDrafts[q.id]?.textAnswer ?? '';
      const res =
        q.questionType === 'short_answer'
          ? gradeQuestion(q, { selectedOptionIds: [], textAnswer: txt })
          : gradeQuestion(q, sel);
      const base = buildBaseDraft(q, now);
      nextDrafts[q.id] = {
        ...base,
        selectedOptionIds: res.selectedOptionIds,
        lastVerdict: res.verdict === 'unanswered' ? undefined : res.verdict,
        lastVerdictMessage: res.messageVi,
        answerContractVersion: q.answerContractVersion,
        contentVersion: q.contentVersion,
        updatedAt: now,
      };
      nextGrades[q.id] = res;
      nextPanels[q.id] = 'expanded';
    }

    draftsRef.current = nextDrafts;
    setDraftsByQid(nextDrafts);
    setGradeResultsByQid(nextGrades);
    setPanelModeByQid(nextPanels);

    try {
      await Promise.all(
        candidates.map(async (q) => {
          const d = nextDrafts[q.id];
          const r = nextGrades[q.id];
          if (d) await db.questionDrafts.put(d);
          if (r) await persistProgressAndMistake(q, r, now);
        }),
      );
      pushToast({
        tone: 'success',
        title: `Đã kiểm tra ${candidates.length} câu`,
        description: 'Các câu đã xác minh trả lời sai đã tự động lưu vào Sổ tay lỗi sai.',
      });
    } catch {
      pushToast({
        tone: 'warning',
        title: `Đã chấm ${candidates.length} câu trên màn hình`,
        description: 'Không thể lưu đầy đủ vào IndexedDB.',
      });
    }
  }, [
    orderedQuestions,
    gradeResultsByQid,
    panelModeByQid,
    buildBaseDraft,
    persistProgressAndMistake,
    pushToast,
  ]);

  const handleRevealSolution = useCallback((questionId: string) => {
    setRevealedSolutionByQid((prev) => ({ ...prev, [questionId]: true }));
    setPanelModeByQid((prev) => ({ ...prev, [questionId]: 'expanded' }));
  }, []);

  const handleRevealNextHint = useCallback(
    (question: Question) => {
      if (question.hints.length === 0) return;
      const now = Date.now();
      const base = buildBaseDraft(question, now);
      const maxLevel = Math.min(3, question.hints.length) as 0 | 1 | 2 | 3;
      const nextLevel = Math.min(maxLevel, base.revealedHintLevel + 1) as 0 | 1 | 2 | 3;
      const updated: QuestionDraftRecord = {
        ...base,
        revealedHintLevel: nextLevel,
        updatedAt: now,
      };
      draftsRef.current = { ...draftsRef.current, [question.id]: updated };
      setDraftsByQid(draftsRef.current);
      setHintPanelModeByQid((prev) => ({ ...prev, [question.id]: 'expanded' }));
      void db.questionDrafts.put(updated).catch(() => undefined);
    },
    [buildBaseDraft],
  );

  const handleRetryQuestion = useCallback(
    (question: Question) => {
      const now = Date.now();
      const base = buildBaseDraft(question, now);
      const updated: QuestionDraftRecord = {
        ...base,
        selectedOptionIds: [],
        revealedHintLevel: 0,
        lastVerdict: undefined,
        lastVerdictMessage: undefined,
        previousCheck: undefined,
        updatedAt: now,
      };
      draftsRef.current = { ...draftsRef.current, [question.id]: updated };
      setDraftsByQid(draftsRef.current);
      setGradeResultsByQid((prev) => {
        const copy = { ...prev };
        delete copy[question.id];
        return copy;
      });
      setRevealedSolutionByQid((prev) => {
        const copy = { ...prev };
        delete copy[question.id];
        return copy;
      });
      setHintPanelModeByQid((prev) => {
        const copy = { ...prev };
        delete copy[question.id];
        return copy;
      });
      void db.questionDrafts.put(updated).catch(() => undefined);
    },
    [buildBaseDraft],
  );

  const handleResetAllDrafts = useCallback(async () => {
    if (!subjectId) return;
    const keys = orderedQuestions.map((q) => makeScopedId(subjectId, q.id));
    draftsRef.current = {};
    setDraftsByQid({});
    setGradeResultsByQid({});
    setRevealedSolutionByQid({});
    setPanelModeByQid({});
    setHintPanelModeByQid({});
    setResetConfirmOpen(false);
    try {
      await db.questionDrafts.bulkDelete(keys);
      pushToast({
        tone: 'info',
        title: 'Đã đặt lại bài làm nháp của đề này',
        description: 'Lịch sử thống kê và Sổ tay lỗi sai vẫn được giữ nguyên.',
      });
    } catch {
      // Non-fatal
    }
  }, [subjectId, orderedQuestions, pushToast]);

  const handleToggleBookmark = useCallback(
    async (question: Question) => {
      if (!subjectId) return;
      const scopedId = makeScopedId(subjectId, question.id);
      const already = bookmarkedIds.has(question.id);
      setBookmarkedIds((prev) => {
        const next = new Set(prev);
        if (already) next.delete(question.id);
        else next.add(question.id);
        return next;
      });
      try {
        if (already) {
          await db.bookmarks.delete(scopedId);
        } else {
          const now = Date.now();
          const record: BookmarkRecord = {
            id: scopedId,
            subjectId,
            questionId: question.id,
            chapterId: question.chapterId,
            note: '',
            createdAt: now,
            updatedAt: now,
          };
          await db.bookmarks.put(record);
        }
      } catch {
        // Revert quietly on storage failure
      }
    },
    [subjectId, bookmarkedIds],
  );

  const activeQuestion = orderedQuestions[activeIndex] ?? null;

  // Keyboard shortcuts in single-question mode (guarded against editable inputs).
  useEffect(() => {
    if (viewMode !== 'single' || !activeQuestion || resetConfirmOpen) return undefined;
    const onKeyDown = (e: KeyboardEvent) => {
      if (isEditableTarget(e.target) || e.ctrlKey || e.metaKey || e.altKey) return;
      const key = normalizeShortcut(e);
      if (key === 'arrowleft') {
        e.preventDefault();
        if (activeIndex > 0) selectQuestionByIndex(activeIndex - 1);
      } else if (key === 'arrowright') {
        e.preventDefault();
        if (activeIndex < orderedQuestions.length - 1) {
          selectQuestionByIndex(activeIndex + 1);
        }
      } else if (key === 'enter') {
        const sel = draftsRef.current[activeQuestion.id]?.selectedOptionIds ?? [];
        if (sel.length > 0 && !gradeResultsByQid[activeQuestion.id]) {
          e.preventDefault();
          void handleCheckQuestion(activeQuestion);
        }
      } else if (key === 'h') {
        if (activeQuestion.hints.length > 0) {
          e.preventDefault();
          handleRevealNextHint(activeQuestion);
        }
      } else if (key === 'b') {
        e.preventDefault();
        void handleToggleBookmark(activeQuestion);
      } else if (/^[a-f1-6]$/.test(key)) {
        const optIdx =
          key >= '1' && key <= '6'
            ? Number.parseInt(key, 10) - 1
            : key.charCodeAt(0) - 97;
        const opt = activeQuestion.options[optIdx];
        if (!opt) return;
        e.preventDefault();
        const cur = draftsRef.current[activeQuestion.id]?.selectedOptionIds ?? [];
        if (activeQuestion.questionType === 'multiple_choice') {
          const next = cur.includes(opt.id)
            ? cur.filter((id) => id !== opt.id)
            : [...cur, opt.id];
          handleChangeSelection(activeQuestion, next);
        } else {
          handleChangeSelection(activeQuestion, [opt.id]);
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [
    viewMode,
    activeQuestion,
    activeIndex,
    orderedQuestions.length,
    resetConfirmOpen,
    gradeResultsByQid,
    selectQuestionByIndex,
    handleCheckQuestion,
    handleRevealNextHint,
    handleToggleBookmark,
    handleChangeSelection,
  ]);

  // Counters for toolbar
  const counters = useMemo(() => {
    let answered = 0;
    let checked = 0;
    let verifiedTotal = 0;
    let verifiedChecked = 0;
    let verifiedCorrect = 0;
    let provisionalTotal = 0;
    let ungradedTotal = 0;
    for (const q of orderedQuestions) {
      if (q.verificationStatus === 'VERIFIED') verifiedTotal += 1;
      else if (q.verificationStatus === 'PROVISIONAL') provisionalTotal += 1;
      else ungradedTotal += 1;
      const sel = draftsByQid[q.id]?.selectedOptionIds ?? [];
      if (sel.length > 0) answered += 1;
      const g = gradeResultsByQid[q.id];
      if (g) {
        checked += 1;
        if (q.verificationStatus === 'VERIFIED') {
          verifiedChecked += 1;
          if (g.outcome === 'CORRECT') verifiedCorrect += 1;
        }
      }
    }
    return {
      total: orderedQuestions.length,
      answered,
      checked,
      uncheckedAnswered: Math.max(0, answered - checked),
      verifiedTotal,
      verifiedChecked,
      verifiedCorrect,
      provisionalTotal,
      ungradedTotal,
      excludedFromOfficial: provisionalTotal + ungradedTotal,
      bookmarked: bookmarkedIds.size,
    };
  }, [orderedQuestions, draftsByQid, gradeResultsByQid, bookmarkedIds]);

  const activeSingleSources = useMemo(() => {
    if (!exam || !activeQuestion) return null;
    const orig = formatOrigQuestionNumber(activeQuestion, exam.id, activeIndex);
    const pdfPage = getQuestionPdfPage(activeQuestion, exam);
    const revealed = Boolean(
      gradeResultsByQid[activeQuestion.id] || revealedSolutionByQid[activeQuestion.id],
    );
    return resolveQuestionSources(activeQuestion, materialsById, {
      includeAnswerProvenance: revealed,
      fallbackRef: {
        materialId: exam.sourceMaterialId,
        pdfPage,
        originalQuestionNumber: orig.shortNum,
        section: orig.section,
        evidenceType: 'EXAM_PAPER',
      },
      questionLabel: orig.label,
    });
  }, [exam, activeQuestion, activeIndex, gradeResultsByQid, revealedSolutionByQid, materialsById]);

  const sourceViewer = useSourceViewer({
    subjectId: subjectId ?? 'it3190',
    activeSources: viewMode === 'single' ? activeSingleSources : undefined,
    materialsById,
  });

  if (!subjectId) {
    return <Navigate to={routes.home()} replace />;
  }

  const subjectMeta = SUBJECT_REGISTRY[subjectId];

  if (!propPack && packState.loading) {
    return (
      <div className="page-container page-container--wide ex-page">
        <LoadingSkeleton variant="heading" width="52%" label="Đang tải đề thi gốc…" />
        <LoadingSkeleton variant="question" />
      </div>
    );
  }

  if ((!propPack && packState.error) || !pack) {
    return (
      <div className="page-container ex-page">
        <EmptyState
          icon={<AlertTriangle size={28} />}
          title="Không thể tải đề thi gốc"
          description={packState.error ?? `Gói dữ liệu môn ${subjectMeta.courseCode} chưa sẵn sàng.`}
          action={
            <button type="button" className="ex-btn ex-btn--primary" onClick={packState.retry}>
              Thử tải lại
            </button>
          }
          secondaryAction={
            <Link to={routes.subjectExams(subjectId)} className="ex-btn">
              Về danh sách đề
            </Link>
          }
        />
      </div>
    );
  }

  if (!exam) {
    return (
      <div className="page-container ex-page">
        <EmptyState
          icon={<FileText size={28} />}
          title="Không tìm thấy đề thi gốc"
          description={`Mã đề "${examId}" không tồn tại trong học phần ${subjectMeta.courseCode}.`}
          action={
            <Link to={routes.subjectExams(subjectId)} className="ex-btn ex-btn--primary">
              <ArrowLeft size={15} aria-hidden="true" />
              Quay về danh sách đề thi thật
            </Link>
          }
        />
      </div>
    );
  }

  const cleanTitle = cleanExamTitle(exam.title, subjectId);
  const cleanGradingNote = cleanExamCopy(exam.gradingNote);
  const cleanMissingNotes = (exam.missingQuestionNotes ?? [])
    .map((note) => cleanExamCopy(note))
    .filter((note) => note.length > 0);
  const sourceMaterial = materialsById.get(exam.sourceMaterialId);
  const matAccess = sourceMaterial ? resolveMaterialAccess(sourceMaterial) : null;
  const keyMeta = ANSWER_KEY_LABELS[exam.answerKeyStatus];

  const activeOrigInfo = activeQuestion
    ? formatOrigQuestionNumber(activeQuestion, exam.id, activeIndex)
    : null;
  const activePdfPage = activeQuestion
    ? getQuestionPdfPage(activeQuestion, exam)
    : exam.pdfPageStart;
  const activeReturnTo = routes.subjectExam(subjectId, exam.id, {
    q: activeQuestion?.id,
  });
  const activePdfHref = routes.subjectMaterial(subjectId, exam.sourceMaterialId, {
    page: activePdfPage,
    returnTo: activeReturnTo,
    returnLabel: activeOrigInfo ? `${cleanTitle} · ${activeOrigInfo.label}` : cleanTitle,
  });

  const missingCount =
    exam.expectedQuestionCount !== undefined &&
    exam.expectedQuestionCount > exam.actualQuestionCount
      ? exam.expectedQuestionCount - exam.actualQuestionCount
      : null;

  const showMissingBanner =
    exam.completeness !== 'COMPLETE' ||
    cleanMissingNotes.length > 0 ||
    missingOrderIds.length > 0 ||
    (missingCount !== null && missingCount > 0);

  const compactCompletenessLine =
    missingCount !== null && missingCount > 0
      ? `Đề chưa đầy đủ: hiện có ${exam.actualQuestionCount}/${exam.expectedQuestionCount} câu (thiếu ${missingCount} câu từ nguồn gốc).`
      : exam.completeness === 'EXCERPT'
        ? 'Bản trích đoạn — chỉ gồm một số câu trích từ đề thi gốc.'
        : exam.completeness === 'PARTIAL'
          ? 'Đề khôi phục một phần — chưa đủ toàn bộ số câu của đề gốc.'
          : 'Có ghi chú đối chiếu về đề gốc — xem thêm trong Thông tin đề gốc.';

  const renderHintsBlock = (question: Question) => {
    const sortedHints: QuestionHint[] = question.hints
      .slice()
      .sort((a, b) => a.level - b.level);
    if (sortedHints.length === 0) return null;
    const revealed = draftsByQid[question.id]?.revealedHintLevel ?? 0;
    if (revealed <= 0) return null;

    const visible = sortedHints.slice(0, revealed);
    const hMode: CollapsiblePanelMode = hintPanelModeByQid[question.id] ?? 'expanded';

    if (hMode === 'closed') {
      return (
        <div>
          <CollapsiblePanelReopenButton
            label={`Mở lại gợi ý (${revealed}/${sortedHints.length})`}
            onReopen={() =>
              setHintPanelModeByQid((prev) => ({ ...prev, [question.id]: 'expanded' }))
            }
          />
        </div>
      );
    }

    return (
      <CollapsiblePanel
        mode={hMode}
        onModeChange={(next) =>
          setHintPanelModeByQid((prev) => ({ ...prev, [question.id]: next }))
        }
        tone="info"
        icon={<Lightbulb size={15} aria-hidden="true" />}
        title={`Gợi ý từng bước (${revealed}/${sortedHints.length})`}
        headerActions={
          revealed < sortedHints.length ? (
            <button
              type="button"
              className="ex-btn ex-btn--sm ex-btn--tint"
              onClick={() => handleRevealNextHint(question)}
            >
              Gợi ý mức {revealed + 1}
            </button>
          ) : undefined
        }
      >
        <div className="ex-hints-stack">
          {visible.map((hint) => (
            <div key={hint.level} className="ex-card ex-card--compact ex-card--subtle">
              <div style={{ fontSize: 'var(--text-xs)', fontWeight: 700, color: 'var(--info-fg)' }}>
                Mức {hint.level}: {hint.title}
              </div>
              <MathText text={hint.content} />
            </div>
          ))}
        </div>
      </CollapsiblePanel>
    );
  };

  const renderNavGrid = () => (
    <>
      <div className="ex-nav-header">
        <span className="ex-nav-title">Thứ tự đề gốc ({orderedQuestions.length})</span>
        <span className="ex-badge ex-badge--mono">
          {counters.answered}/{counters.total}
        </span>
      </div>
      <div className="ex-nav-grid" role="navigation" aria-label="Bảng nhảy câu hỏi đề gốc">
        {orderedQuestions.map((q, idx) => {
          const orig = formatOrigQuestionNumber(q, exam.id, idx);
          const sel = draftsByQid[q.id]?.selectedOptionIds ?? [];
          const grade = gradeResultsByQid[q.id];
          const isBm = bookmarkedIds.has(q.id);
          const isCurrent = viewMode === 'single' && idx === activeIndex;

          const stateClass = grade
            ? grade.outcome === 'CORRECT'
              ? 'ex-nav-btn--correct'
              : grade.outcome === 'INCORRECT'
                ? 'ex-nav-btn--incorrect'
                : grade.outcome === 'PROVISIONAL_MATCH' ||
                    grade.outcome === 'PROVISIONAL_MISMATCH'
                  ? 'ex-nav-btn--provisional'
                  : 'ex-nav-btn--ungraded'
            : sel.length > 0
              ? 'ex-nav-btn--answered'
              : '';

          return (
            <button
              key={q.id}
              type="button"
              className={[
                'ex-nav-btn',
                stateClass,
                isBm ? 'ex-nav-btn--flagged' : '',
                isCurrent ? 'ex-nav-btn--current' : '',
              ]
                .filter(Boolean)
                .join(' ')}
              aria-current={isCurrent ? 'step' : undefined}
              title={`${orig.label}${isBm ? ' · Đã đánh dấu' : ''}${
                grade ? ` · ${grade.messageVi}` : sel.length > 0 ? ' · Đã chọn đáp án' : ' · Chưa làm'
              }`}
              onClick={() => selectQuestionByIndex(idx)}
            >
              {orig.shortNum}
            </button>
          );
        })}
      </div>
      <div className="ex-nav-legend">
        <span className="ex-nav-legend__item">
          <span className="ex-nav-swatch ex-nav-swatch--current" />
          Đang xem
        </span>
        <span className="ex-nav-legend__item">
          <span className="ex-nav-swatch ex-nav-swatch--answered" />
          Đã chọn
        </span>
        <span className="ex-nav-legend__item">
          <span className="ex-nav-swatch ex-nav-swatch--correct" />
          Đúng
        </span>
        <span className="ex-nav-legend__item">
          <span className="ex-nav-swatch ex-nav-swatch--incorrect" />
          Sai
        </span>
        <span className="ex-nav-legend__item">
          <span className="ex-nav-swatch ex-nav-swatch--flagged" />
          Đánh dấu ({counters.bookmarked})
        </span>
      </div>
    </>
  );

  const renderQuestionBlock = (question: Question, idx: number, showFullBar: boolean) => {
    const orig = formatOrigQuestionNumber(question, exam.id, idx);
    const draft = draftsByQid[question.id];
    const selected = draft?.selectedOptionIds ?? [];
    const grade = gradeResultsByQid[question.id] ?? null;
    const showSolution = Boolean(revealedSolutionByQid[question.id]);
    const isBm = bookmarkedIds.has(question.id);
    const hintCount = question.hints.length;
    const revealedHints = draft?.revealedHintLevel ?? 0;

    const staleness = draft ? detectAnswerContractStaleness(question, draft) : null;
    const prevNote =
      !grade && draft?.previousCheck
        ? `Bạn đã thay đổi lựa chọn sau lần kiểm tra trước (${verdictToLabel(draft.previousCheck.verdict)}). Hãy nhấn "Kiểm tra đáp án" lại.`
        : null;

    const qReturnTo = routes.subjectExam(subjectId, exam.id, { q: question.id });
    const qPdfPage = getQuestionPdfPage(question, exam);

    const sharedCtx = question.sharedContextId
      ? contextsById.get(question.sharedContextId) ?? null
      : null;

    const numberLabel = `${orig.label} (${idx + 1}/${orderedQuestions.length})`;
    const hasUtilityActions =
      (!grade && !showSolution) ||
      selected.length > 0 ||
      Boolean(grade) ||
      showSolution ||
      revealedHints > 0;

    const qSources = resolveQuestionSources(question, materialsById, {
      includeAnswerProvenance: Boolean(grade || showSolution),
      fallbackRef: {
        materialId: exam.sourceMaterialId,
        pdfPage: qPdfPage,
        originalQuestionNumber: orig.shortNum,
        section: orig.section,
        evidenceType: 'EXAM_PAPER',
      },
      questionLabel: orig.label,
    });

    return (
      <div
        key={question.id}
        id={`orig-q-${question.id}`}
        className="ex-paper-item"
      >
        {showFullBar && (
          <div className="ex-paper-item__bar">
            <span className="ex-q-orig-num">{orig.label}</span>
            <SourceTriggerButton
              label={qSources.triggerLabel}
              active={sourceViewer.isQuestionOpen(question.id)}
              title={qSources.targets[0]?.optionLabel}
              onClick={() => sourceViewer.toggleForQuestion(qSources)}
            />
          </div>
        )}

        <QuestionCard
          question={question}
          sharedContext={sharedCtx}
          mode="practice"
          selectedOptionIds={selected}
          onChangeSelection={(next) => handleChangeSelection(question, next)}
          textAnswer={draft?.textAnswer ?? ''}
          onChangeTextAnswer={(next) => handleChangeTextAnswer(question, next)}
          onSubmitShortAnswer={() => void handleCheckQuestion(question)}
          selfCheckOutcome={draft?.selfCheckOutcome}
          selfCheckRubricIds={draft?.selfCheckRubricIds}
          onSaveSelfCheck={
            question.questionType === 'written_code'
              ? (outcome, rubricIds) => handleSaveSelfCheck(question, outcome, rubricIds)
              : undefined
          }
          savingSelfCheck={savingSelfCheckQid === question.id}
          gradeResult={grade}
          showSolution={showSolution}
          questionNumberLabel={numberLabel}
          chapterLabel={chapterTitleById.chapters.get(question.chapterId)}
          topicLabel={chapterTitleById.topics.get(question.topicId)}
          materialsById={materialsById}
          lessonsById={lessonsById}
          examsById={examsById}
          returnTo={qReturnTo}
          returnLabel={`${cleanTitle} · ${orig.label}`}
          onOpenSource={(ref) => sourceViewer.openForQuestion(qSources, ref)}
          isBookmarked={isBm}
          staleContractNote={
            staleness?.isStale && staleness.reasonVi ? cleanExamCopy(staleness.reasonVi) : null
          }
          previousCheckNote={prevNote}
          explanationPanelMode={panelModeByQid[question.id] ?? 'expanded'}
          onExplanationPanelModeChange={(nextMode) =>
            setPanelModeByQid((prev) => ({ ...prev, [question.id]: nextMode }))
          }
          headerActions={
            <div className="ex-q-header-actions">
              {!showFullBar && (
                <SourceTriggerButton
                  label={qSources.triggerLabel}
                  active={sourceViewer.isQuestionOpen(question.id)}
                  title={qSources.targets[0]?.optionLabel}
                  onClick={() => sourceViewer.toggleForQuestion(qSources)}
                />
              )}
              <button
                type="button"
                className={`ex-btn ex-btn--sm${isBm ? ' ex-btn--flagged' : ' ex-btn--ghost'}`}
                onClick={() => void handleToggleBookmark(question)}
                aria-pressed={isBm}
                title={isBm ? 'Bỏ đánh dấu ôn lại' : 'Đánh dấu ôn lại'}
              >
                <Bookmark size={14} aria-hidden="true" />
                {isBm ? 'Đã đánh dấu' : 'Đánh dấu'}
              </button>
            </div>
          }
          footerSlot={
            showFullBar ? (
              <div className="ex-q-actions__group">
                {hintCount > 0 && revealedHints < hintCount && (
                  <button
                    type="button"
                    className="ex-btn ex-btn--sm ex-btn--tint"
                    onClick={() => handleRevealNextHint(question)}
                  >
                    <Lightbulb size={14} aria-hidden="true" />
                    {revealedHints === 0
                      ? `Gợi ý (0/${hintCount})`
                      : `Gợi ý (${revealedHints}/${hintCount})`}
                  </button>
                )}

                {!grade && !showSolution && (
                  <button
                    type="button"
                    className="ex-btn ex-btn--sm ex-btn--ghost"
                    onClick={() => handleRevealSolution(question.id)}
                  >
                    <Eye size={14} aria-hidden="true" />
                    Xem lời giải
                  </button>
                )}

                {(selected.length > 0 || grade || showSolution || revealedHints > 0) && (
                  <button
                    type="button"
                    className="ex-btn ex-btn--sm ex-btn--ghost"
                    onClick={() => handleRetryQuestion(question)}
                  >
                    <RotateCcw size={13} aria-hidden="true" />
                    Làm lại
                  </button>
                )}

                <button
                  type="button"
                  className={`ex-btn ex-btn--sm${grade ? '' : ' ex-btn--primary'}`}
                  onClick={() => void handleCheckQuestion(question)}
                  disabled={
                    question.questionType === 'written_code'
                      ? showSolution
                      : question.questionType === 'short_answer'
                        ? (draft?.textAnswer ?? '').trim().length === 0
                        : selected.length === 0
                  }
                >
                  <CheckCircle2 size={14} aria-hidden="true" />
                  {question.questionType === 'written_code' ? 'Đối chiếu barem' : 'Kiểm tra đáp án'}
                </button>
              </div>
            ) : hasUtilityActions ? (
              <div className="ex-q-utility-row">
                {!grade && !showSolution && (
                  <button
                    type="button"
                    className="ex-btn ex-btn--sm ex-btn--ghost"
                    onClick={() => handleRevealSolution(question.id)}
                  >
                    <Eye size={14} aria-hidden="true" />
                    Xem lời giải
                  </button>
                )}
                {(selected.length > 0 || grade || showSolution || revealedHints > 0) && (
                  <button
                    type="button"
                    className="ex-btn ex-btn--sm ex-btn--ghost"
                    onClick={() => handleRetryQuestion(question)}
                  >
                    <RotateCcw size={13} aria-hidden="true" />
                    Làm lại
                  </button>
                )}
              </div>
            ) : undefined
          }
        />

        {renderHintsBlock(question)}
      </div>
    );
  };

  const activeDraft = activeQuestion ? draftsByQid[activeQuestion.id] : undefined;
  const activeSelected = activeDraft?.selectedOptionIds ?? [];
  const activeGrade = activeQuestion ? gradeResultsByQid[activeQuestion.id] ?? null : null;
  const activeHintCount = activeQuestion?.hints.length ?? 0;
  const activeRevealedHints = activeDraft?.revealedHintLevel ?? 0;
  const activeHintMode: CollapsiblePanelMode = activeQuestion
    ? hintPanelModeByQid[activeQuestion.id] ?? 'expanded'
    : 'expanded';
  const activeOptCount = Math.min(6, activeQuestion?.options.length ?? 0);
  const activeEndLetter = String.fromCharCode(64 + Math.max(1, activeOptCount));
  const promoteNextAction = Boolean(activeGrade) && activeIndex < orderedQuestions.length - 1;

  return (
    <div className="page-container page-container--wide ex-page">
      <nav className="ex-breadcrumb" aria-label="Quay lại">
        <Link to={routes.subjectExams(subjectId)} className="ex-back-link">
          <ArrowLeft size={15} aria-hidden="true" />
          <span>Đề thi gốc</span>
        </Link>
      </nav>

      {/* Single concise exam detail header with collapsible provenance info */}
      <header className="ex-detail-header">
        <div className="ex-detail-header__top">
          <h1 className="ex-detail-header__title">{cleanTitle}</h1>

          <div className="ex-detail-header__controls">
            <div className="ex-tabs" role="tablist" aria-label="Chế độ xem đề gốc">
              <button
                type="button"
                role="tab"
                aria-selected={viewMode === 'single'}
                className={`ex-tab${viewMode === 'single' ? ' ex-tab--active' : ''}`}
                onClick={() => {
                  setViewMode('single');
                  updateUrlParams({ view: 'single' });
                }}
              >
                <LayoutGrid size={14} aria-hidden="true" />
                Từng câu
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={viewMode === 'full'}
                className={`ex-tab${viewMode === 'full' ? ' ex-tab--active' : ''}`}
                onClick={() => {
                  setViewMode('full');
                  updateUrlParams({ view: 'full' });
                }}
              >
                <List size={14} aria-hidden="true" />
                Toàn bộ đề
              </button>
            </div>

            <Link
              to={activePdfHref}
              className="ex-btn ex-btn--sm"
              title={
                matAccess && !matAccess.viewable
                  ? matAccess.noteVi
                  : `Mở PDF gốc${activePdfPage ? ` tại trang ${activePdfPage}` : ''}`
              }
            >
              {matAccess?.viewable ? (
                <FileText size={14} aria-hidden="true" />
              ) : (
                <Lock size={14} aria-hidden="true" />
              )}
              {matAccess?.viewable ? 'PDF gốc' : 'Nguồn & tệp cục bộ'}
            </Link>

            <Link
              to={`${routes.subjectMock(subjectId)}?exam=${encodeURIComponent(exam.id)}`}
              className="ex-btn ex-btn--tint ex-btn--sm"
            >
              <Timer size={14} aria-hidden="true" />
              Thi thử đề này
            </Link>

            <button
              type="button"
              className="ex-btn ex-btn--sm ex-rail-toggle-mobile"
              aria-expanded={mobileRailOpen}
              onClick={() => setMobileRailOpen((o) => !o)}
            >
              Bảng câu ({counters.answered}/{counters.total})
              {mobileRailOpen ? (
                <ChevronUp size={14} aria-hidden="true" />
              ) : (
                <ChevronDown size={14} aria-hidden="true" />
              )}
            </button>
          </div>
        </div>

        <div className="ex-detail-header__meta">
          <span>{formatSemesterLabel(exam.semester)}</span>
          {exam.examCode && <span className="ex-mono">Mã {exam.examCode}</span>}
          <span className="ex-mono">
            {exam.expectedQuestionCount !== undefined
              ? `${exam.actualQuestionCount}/${exam.expectedQuestionCount} câu`
              : `${exam.actualQuestionCount} câu`}
          </span>
          <span>
            <strong className="ex-mono">
              {counters.verifiedTotal}/{counters.total}
            </strong>{' '}
            {VERIFICATION_LABELS.VERIFIED.toLowerCase()}
            {counters.excludedFromOfficial > 0
              ? ` · ${counters.excludedFromOfficial} tách riêng / không chấm`
              : ''}
          </span>
          {exam.durationMinutes !== undefined && (
            <span className="ex-exam-card__meta-item">
              <Clock size={13} aria-hidden="true" />
              {exam.durationMinutes} phút{exam.durationIsEstimated ? ' (ước tính)' : ''}
            </span>
          )}
          <span>
            Đã chọn <strong className="ex-mono">{counters.answered}/{counters.total}</strong>
            {counters.checked > 0 ? ` · Đã kiểm tra ${counters.checked}` : ''}
            {counters.verifiedChecked > 0
              ? ` · Đúng ${counters.verifiedCorrect}/${counters.verifiedChecked} câu xác minh`
              : ''}
          </span>

          <span className="ex-detail-header__meta-actions">
            <button
              type="button"
              className="ex-inline-toggle"
              aria-expanded={infoOpen}
              aria-controls="ex-orig-detail-info"
              onClick={() => setInfoOpen((prev) => !prev)}
            >
              <Info size={13} aria-hidden="true" />
              <span>Thông tin đề gốc</span>
              {infoOpen ? (
                <ChevronUp size={13} aria-hidden="true" />
              ) : (
                <ChevronDown size={13} aria-hidden="true" />
              )}
            </button>

            {counters.answered > 0 && (
              <button
                type="button"
                className="ex-inline-toggle"
                onClick={() => setResetConfirmOpen(true)}
              >
                <RotateCcw size={12} aria-hidden="true" />
                <span>Đặt lại nháp</span>
              </button>
            )}
          </span>
        </div>

        {showMissingBanner && (
          <p className="ex-detail-completeness" role="status">
            <AlertTriangle size={14} className="ex-exam-card__partial-icon" aria-hidden="true" />
            <span>{compactCompletenessLine}</span>
          </p>
        )}

        {infoOpen && (
          <div id="ex-orig-detail-info" className="ex-detail-info-panel">
            <div className="ex-exam-card__badges">
              <CompletenessBadge value={getEffectiveExamCompleteness(exam)} size="sm" compact />
              <span
                className={`ex-badge ex-badge--${keyMeta.tone}`}
                title={
                  exam.answerKeyStatus === 'NO_KEY' && counters.verifiedTotal > 0
                    ? `Tài liệu gốc không đính kèm barem; ${counters.verifiedTotal}/${counters.total} câu đã được chứng minh & đối chiếu độc lập từ slide/giáo trình.`
                    : undefined
                }
              >
                {exam.answerKeyStatus === 'NO_KEY' && counters.verifiedTotal > 0
                  ? 'Đề gốc không kèm barem'
                  : keyMeta.label}
              </span>
              {counters.bookmarked > 0 && (
                <span className="ex-badge ex-badge--flagged">
                  Đã đánh dấu {counters.bookmarked}
                </span>
              )}
            </div>
            <p className="ex-detail-info-panel__text">
              Đề giữ đúng thứ tự gốc, không chèn câu tự biên soạn để bù số lượng. Bài làm nháp được
              tự động lưu trên trình duyệt của bạn.
            </p>
            {sourceMaterial && matAccess && !matAccess.viewable && (
              <p className="ex-detail-info-panel__text">
                <strong>Nguồn tài liệu gốc ({sourceMaterial.displayTitle}):</strong>{' '}
                {matAccess.noteVi ??
                  'Tệp gốc chỉ lưu tham chiếu nguồn (LOCAL_ONLY) và không phân phối công khai.'}{' '}
                Bạn có thể mở mục{' '}
                <Link to={activePdfHref}>Nguồn &amp; tệp cục bộ</Link> để xem thông tin xuất xứ
                hoặc chọn tệp PDF từ máy của bạn.
              </p>
            )}
            {exam.answerKeyStatus === 'NO_KEY' && counters.verifiedTotal > 0 && (
              <p className="ex-detail-info-panel__text">
                Lưu ý về đáp án: tài liệu đề gốc không đính kèm barem chấm sẵn, nhưng{' '}
                <strong>
                  {counters.verifiedTotal}/{counters.total}
                </strong>{' '}
                câu đã được chứng minh và thẩm định độc lập từ slide/giáo trình gốc
                {counters.excludedFromOfficial > 0
                  ? `; ${counters.excludedFromOfficial} câu còn lại được tách riêng khỏi mẫu số điểm chính thức`
                  : ''}
                .
              </p>
            )}
            {cleanGradingNote && (
              <p className="ex-detail-info-panel__text">{cleanGradingNote}</p>
            )}
            {cleanMissingNotes.length > 0 && (
              <ul className="ex-banner__list">
                {cleanMissingNotes.map((note, i) => (
                  <li key={`miss-${i}`}>{note}</li>
                ))}
              </ul>
            )}
            {missingOrderIds.length > 0 && (
              <p className="ex-field__hint">
                Lưu ý: có {missingOrderIds.length} câu chưa có nội dung chi tiết trong gói câu hỏi.
              </p>
            )}
            {sourceMaterial && (
              <div>
                <SourceLinkChip
                  subjectId={subjectId}
                  materialId={exam.sourceMaterialId}
                  title={sourceMaterial.displayTitle}
                  page={exam.pdfPageStart}
                  returnTo={activeReturnTo}
                  returnLabel={cleanTitle}
                  to={activePdfHref}
                  unavailable={matAccess ? !matAccess.viewable : false}
                  unavailableReason={matAccess && !matAccess.viewable ? matAccess.noteVi : undefined}
                  size="sm"
                />
              </div>
            )}
          </div>
        )}
      </header>

      {orderedQuestions.length === 0 ? (
        <EmptyState
          icon={<FileText size={28} />}
          title="Đề gốc này chưa có câu hỏi số hóa"
          description="Bạn có thể mở trực tiếp tệp PDF gốc để xem và tự đối chiếu."
          action={
            <Link to={activePdfHref} className="ex-btn ex-btn--primary">
              <FileText size={15} aria-hidden="true" />
              Mở PDF gốc
            </Link>
          }
        />
      ) : (
        <SourceViewerSplitLayout
          subjectId={subjectId}
          controller={sourceViewer}
          showPreCheckAnswerNotice={Boolean(
            sourceViewer.displayedSources?.questionId &&
              !(
                gradeResultsByQid[sourceViewer.displayedSources.questionId] ||
                revealedSolutionByQid[sourceViewer.displayedSources.questionId]
              ),
          )}
        >
        {viewMode === 'single' ? (
        <div className="ex-workspace">
          <div className="ex-workspace__main">
            {activeQuestion && renderQuestionBlock(activeQuestion, activeIndex, false)}

            {activeQuestion && (
              <div className="ex-q-actions" role="toolbar" aria-label="Thao tác câu hỏi">
                <div className="ex-q-actions__group">
                  <button
                    type="button"
                    className="ex-btn"
                    disabled={activeIndex <= 0}
                    onClick={() => selectQuestionByIndex(activeIndex - 1)}
                    title="Câu trước (←)"
                  >
                    <ChevronLeft size={16} aria-hidden="true" />
                    Câu trước
                  </button>

                  {activeHintCount > 0 && (
                    <button
                      type="button"
                      className="ex-btn ex-btn--tint"
                      onClick={() => {
                        if (activeRevealedHints < activeHintCount) {
                          handleRevealNextHint(activeQuestion);
                        } else {
                          setHintPanelModeByQid((prev) => ({
                            ...prev,
                            [activeQuestion.id]:
                              activeHintMode === 'expanded' ? 'collapsed' : 'expanded',
                          }));
                        }
                      }}
                      title="Gợi ý (phím H)"
                    >
                      <Lightbulb size={15} aria-hidden="true" />
                      {activeRevealedHints === 0
                        ? `Gợi ý (0/${activeHintCount})`
                        : activeRevealedHints < activeHintCount
                          ? `Gợi ý (${activeRevealedHints}/${activeHintCount})`
                          : activeHintMode === 'expanded'
                            ? `Ẩn gợi ý (${activeHintCount}/${activeHintCount})`
                            : `Gợi ý (${activeHintCount}/${activeHintCount})`}
                    </button>
                  )}
                </div>

                <div className="ex-q-actions__group">
                  <button
                    type="button"
                    className={`ex-btn${promoteNextAction ? ' ex-btn--primary' : ''}`}
                    disabled={activeIndex >= orderedQuestions.length - 1}
                    onClick={() => selectQuestionByIndex(activeIndex + 1)}
                    title="Câu tiếp (→)"
                  >
                    Câu tiếp
                    <ChevronRight size={16} aria-hidden="true" />
                  </button>

                  <button
                    type="button"
                    className={`ex-btn${activeGrade ? '' : ' ex-btn--primary'}`}
                    disabled={
                      activeQuestion.questionType === 'written_code'
                        ? Boolean(revealedSolutionByQid[activeQuestion.id])
                        : activeQuestion.questionType === 'short_answer'
                          ? (activeDraft?.textAnswer ?? '').trim().length === 0
                          : activeSelected.length === 0
                    }
                    onClick={() => void handleCheckQuestion(activeQuestion)}
                    title={
                      activeQuestion.questionType === 'written_code'
                        ? 'Mở lời giải mẫu và barem tự chấm'
                        : 'Kiểm tra đáp án (phím Enter)'
                    }
                  >
                    <CheckCircle2 size={15} aria-hidden="true" />
                    {activeQuestion.questionType === 'written_code'
                      ? 'Đối chiếu barem'
                      : 'Kiểm tra đáp án'}
                  </button>
                </div>
              </div>
            )}

            <div className="ex-shortcut-hint" aria-label="Phím tắt nhanh">
              {activeOptCount >= 2 && (
                <span>
                  <kbd className="ex-kbd">A</kbd>–<kbd className="ex-kbd">{activeEndLetter}</kbd> /{' '}
                  <kbd className="ex-kbd">1</kbd>–<kbd className="ex-kbd">{activeOptCount}</kbd> Chọn đáp án
                </span>
              )}
              <span>
                <kbd className="ex-kbd">Enter</kbd> Kiểm tra
              </span>
              <span>
                <kbd className="ex-kbd">←</kbd> <kbd className="ex-kbd">→</kbd> Chuyển câu
              </span>
              {activeHintCount > 0 && (
                <span>
                  <kbd className="ex-kbd">H</kbd> Gợi ý
                </span>
              )}
              <span>
                <kbd className="ex-kbd">B</kbd> Đánh dấu
              </span>
            </div>
          </div>

          <aside
            className={`ex-workspace__rail${
              mobileRailOpen ? '' : ' ex-workspace__rail--collapsed-mobile'
            }`}
            aria-label="Điều hướng câu hỏi đề gốc"
          >
            {renderNavGrid()}
          </aside>
        </div>
      ) : (
        /* FULL PAPER MODE preserving EXACT original order + section headings + batch check */
        <div className="ex-workspace">
          <div className="ex-workspace__main">
            <div className="ex-q-actions">
              <div className="ex-q-actions__group">
                <button
                  type="button"
                  className="ex-btn ex-btn--primary"
                  disabled={counters.uncheckedAnswered === 0}
                  onClick={() => void handleBatchCheckAll()}
                >
                  <CheckCheck size={16} aria-hidden="true" />
                  Kiểm tra tất cả câu đã chọn ({counters.uncheckedAnswered})
                </button>
                <button
                  type="button"
                  className="ex-btn ex-btn--sm"
                  onClick={() => {
                    const next: Record<string, CollapsiblePanelMode> = {};
                    for (const q of orderedQuestions) {
                      if (gradeResultsByQid[q.id] || revealedSolutionByQid[q.id]) {
                        next[q.id] = 'collapsed';
                      }
                    }
                    setPanelModeByQid((prev) => ({ ...prev, ...next }));
                  }}
                >
                  Thu gọn lời giải
                </button>
                <button
                  type="button"
                  className="ex-btn ex-btn--sm"
                  onClick={() => {
                    const next: Record<string, CollapsiblePanelMode> = {};
                    for (const q of orderedQuestions) {
                      if (gradeResultsByQid[q.id] || revealedSolutionByQid[q.id]) {
                        next[q.id] = 'expanded';
                      }
                    }
                    setPanelModeByQid((prev) => ({ ...prev, ...next }));
                  }}
                >
                  Mở rộng lời giải
                </button>
              </div>
              <Link to={activePdfHref} className="ex-btn ex-btn--sm">
                <FileText size={14} aria-hidden="true" />
                Đối chiếu PDF gốc
                <ArrowRight size={13} aria-hidden="true" />
              </Link>
            </div>

            <div className="ex-paper-list">
              {orderedQuestions.map((question, idx) => {
                const orig = formatOrigQuestionNumber(question, exam.id, idx);
                const prevQ = idx > 0 ? orderedQuestions[idx - 1] : undefined;
                const prevSection = prevQ
                  ? formatOrigQuestionNumber(prevQ, exam.id, idx - 1).section
                  : undefined;
                const showSectionHeader =
                  Boolean(orig.section) && orig.section !== prevSection;

                return (
                  <div key={question.id} style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)' }}>
                    {showSectionHeader && (
                      <h2 className="ex-paper-section">{orig.section}</h2>
                    )}
                    {renderQuestionBlock(question, idx, true)}
                  </div>
                );
              })}
            </div>
          </div>

          <aside
            className={`ex-workspace__rail${
              mobileRailOpen ? '' : ' ex-workspace__rail--collapsed-mobile'
            }`}
            aria-label="Mục lục câu hỏi toàn bộ đề"
          >
            {renderNavGrid()}
          </aside>
        </div>
        )}
        </SourceViewerSplitLayout>
      )}

      <ConfirmModal
        open={resetConfirmOpen}
        title="Đặt lại toàn bộ bài làm nháp của đề này?"
        tone="warning"
        initialFocus="cancel"
        confirmLabel="Xóa nháp đề này"
        cancelLabel="Hủy"
        description="Các lựa chọn tạm và trạng thái kiểm tra trên đề này sẽ được xóa để bạn luyện lại từ đầu. Tiến độ tổng và Sổ tay lỗi sai không bị ảnh hưởng."
        onConfirm={() => void handleResetAllDrafts()}
        onCancel={() => setResetConfirmOpen(false)}
      />
    </div>
  );
}
