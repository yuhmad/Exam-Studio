import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { liveQuery } from 'dexie';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Calculator,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ClipboardCheck,
  FileText,
  HelpCircle,
  Image as ImageIcon,
  Lightbulb,
  RefreshCw,
  RotateCcw,
  Sigma,
  Table2,
  Target,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { CollapsiblePanel } from '@/components/CollapsiblePanel';
import { EmptyState } from '@/components/EmptyState';
import { FigureViewer } from '@/components/FigureViewer';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { CodeBlockView } from '@/components/CodeBlockView';
import { collectCodeBlocks } from '@/components/javaSyntax';
import { MathText, wrapDisplayLatex, wrapMathSymbol } from '@/components/MathText';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import { StatusBadge } from '@/components/StatusBadge';
import {
  gradeQuestion,
  type QuestionGradeResult,
} from '@/core/engine/grading';
import { resolveMaterialAccess } from '@/core/engine/packLoader';
import {
  SUBJECT_REGISTRY,
  type LessonProgressRecord,
  type MaterialRecord,
  type Question,
  type QuestionProgressRecord,
  type SourceReference,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import { sanitizeStudentText, stripSubjectPrefix } from '@/core/utils/studentText';
import { db, makeScopedId } from '@/storage/db';
import '@/features/study.css';

export interface LessonDetailPageProps {
  subjectId?: SubjectId;
  lessonId?: string;
  pack?: SubjectPack;
}

interface SelfCheckState {
  selectedOptionIds: string[];
  gradeResult: QuestionGradeResult | null;
}

interface DynamicSectionEntry {
  readonly key: string;
  readonly id: string;
  readonly title: string;
  readonly letter: string;
}

function cleanLessonText(raw: string): string {
  return sanitizeStudentText(raw)
    .replace(/`([^`\n]+\.pdf)`/gi, '$1')
    .replace(/([`*_$\])]) +([,.;:!?])/g, '$1$2');
}

function dedupeLessonSourceRefs(refs: readonly SourceReference[]): SourceReference[] {
  const seen = new Set<string>();
  const out: SourceReference[] = [];
  for (const ref of refs) {
    const key = `${ref.materialId}::${ref.pdfPage ?? ''}::${ref.printedPage ?? ''}::${ref.section ?? ''}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(ref);
  }
  return out;
}

function getVerdictCssClass(result: QuestionGradeResult): string {
  switch (result.outcome) {
    case 'CORRECT':
      return 'selfcheck-verdict selfcheck-verdict--correct';
    case 'INCORRECT':
      return 'selfcheck-verdict selfcheck-verdict--incorrect';
    case 'PROVISIONAL_MATCH':
    case 'PROVISIONAL_MISMATCH':
      return 'selfcheck-verdict selfcheck-verdict--provisional';
    case 'UNGRADED_CONFLICTING':
      return 'selfcheck-verdict selfcheck-verdict--conflicting';
    case 'UNGRADED_UNVERIFIED':
    default:
      return 'selfcheck-verdict selfcheck-verdict--unverified';
  }
}

export function LessonDetailPage({
  subjectId: subjectIdProp,
  lessonId: lessonIdProp,
  pack: packProp,
}: LessonDetailPageProps = {}) {
  const params = useParams<{ subjectId: string; lessonId: string }>();
  const location = useLocation();
  const navigate = useNavigate();
  const subjectId = subjectIdProp ?? parseSubjectId(params.subjectId);
  const lessonId = lessonIdProp ?? (params.lessonId ? decodeURIComponent(params.lessonId) : '');
  const { dataVersion, pushToast } = useApp();

  const useExternalPack = Boolean(
    packProp && subjectId && packProp.manifest.subjectId === subjectId,
  );
  const packState = useSubjectPack(subjectId, { enabled: !useExternalPack });
  const pack = useExternalPack ? (packProp ?? null) : packState.pack;
  const loading = useExternalPack ? false : packState.loading;
  const error = useExternalPack ? null : packState.error;

  const [lessonProg, setLessonProg] = useState<LessonProgressRecord | null>(null);
  const [togglingComplete, setTogglingComplete] = useState(false);
  const [selfChecks, setSelfChecks] = useState<Record<string, SelfCheckState>>({});
  const [activeSectionId, setActiveSectionId] = useState<string>('');
  const [mobileTocOpen, setMobileTocOpen] = useState(false);
  const reqIdRef = useRef(0);

  // Reset inline self-check state strictly on subject or lesson switch
  useEffect(() => {
    setSelfChecks({});
    setLessonProg(null);
    setActiveSectionId('');
    setMobileTocOpen(false);
  }, [subjectId, lessonId]);

  const orderedLessons = useMemo(() => {
    if (!pack || !subjectId) return [];
    const chOrder = new Map(pack.chapters.map((ch) => [ch.id, ch.order]));
    return pack.lessons
      .filter((l) => l.subjectId === subjectId)
      .slice()
      .sort((a, b) => {
        const oa = chOrder.get(a.chapterId) ?? Number.MAX_SAFE_INTEGER;
        const ob = chOrder.get(b.chapterId) ?? Number.MAX_SAFE_INTEGER;
        if (oa !== ob) return oa - ob;
        if (a.order !== b.order) return a.order - b.order;
        return a.id.localeCompare(b.id);
      });
  }, [pack, subjectId]);

  const lessonIndex = useMemo(
    () => orderedLessons.findIndex((l) => l.id === lessonId),
    [orderedLessons, lessonId],
  );
  const lesson = lessonIndex >= 0 ? (orderedLessons[lessonIndex] ?? null) : null;
  const prevLesson = lessonIndex > 0 ? (orderedLessons[lessonIndex - 1] ?? null) : null;
  const nextLesson =
    lessonIndex >= 0 && lessonIndex < orderedLessons.length - 1
      ? (orderedLessons[lessonIndex + 1] ?? null)
      : null;

  const chapter = useMemo(
    () => (lesson && pack ? (pack.chapters.find((c) => c.id === lesson.chapterId) ?? null) : null),
    [lesson, pack],
  );

  const materialMap = useMemo(() => {
    const map = new Map<string, MaterialRecord>();
    if (!pack) return map;
    for (const m of pack.materials) {
      map.set(m.materialId, m);
    }
    return map;
  }, [pack]);

  const selfCheckQuestions = useMemo(() => {
    if (!lesson || !pack || !subjectId) return [];
    const byId = new Map<string, Question>();
    for (const q of pack.questions) {
      if (q.subjectId === subjectId) {
        byId.set(q.id, q);
      }
    }
    return lesson.selfCheckQuestionIds
      .map((qid) => byId.get(qid))
      .filter((q): q is Question => q !== undefined);
  }, [lesson, pack, subjectId]);

  const dedupedSourceRefs = useMemo(
    () => (lesson ? dedupeLessonSourceRefs(lesson.sourceRefs) : []),
    [lesson],
  );

  // Observe Dexie lessonProgress for THIS subject + lesson
  useEffect(() => {
    reqIdRef.current += 1;
    const reqId = reqIdRef.current;

    if (!subjectId || !lessonId) {
      setLessonProg(null);
      return undefined;
    }

    const scopedId = makeScopedId(subjectId, lessonId);
    let cancelled = false;

    const sub = liveQuery(() => db.lessonProgress.get(scopedId)).subscribe({
      next: (rec) => {
        if (cancelled || reqIdRef.current !== reqId) return;
        setLessonProg(rec && rec.subjectId === subjectId ? rec : null);
      },
      error: () => {
        if (cancelled || reqIdRef.current !== reqId) return;
        setLessonProg(null);
      },
    });

    return () => {
      cancelled = true;
      sub.unsubscribe();
    };
  }, [subjectId, lessonId, dataVersion]);

  // Record lesson view timestamp without overwriting completedAt
  useEffect(() => {
    if (!subjectId || !lesson) return;
    const scopedId = makeScopedId(subjectId, lesson.id);
    const now = Date.now();
    void db.lessonProgress
      .get(scopedId)
      .then((existing) => {
        if (existing) {
          return db.lessonProgress.put({
            ...existing,
            lastViewedAt: now,
            updatedAt: now,
          });
        }
        return db.lessonProgress.put({
          id: scopedId,
          subjectId,
          lessonId: lesson.id,
          openedAt: now,
          lastViewedAt: now,
          updatedAt: now,
        });
      })
      .catch(() => {
        // Ignore read-only / restricted IndexedDB errors
      });
  }, [lesson, subjectId]);

  const isCompleted =
    lessonProg !== null &&
    lessonProg.subjectId === subjectId &&
    lessonProg.lessonId === lessonId &&
    lessonProg.completedAt !== undefined;

  const handleToggleComplete = useCallback(async () => {
    if (!subjectId || !lesson) return;
    const scopedId = makeScopedId(subjectId, lesson.id);
    const now = Date.now();
    setTogglingComplete(true);
    try {
      const existing = await db.lessonProgress.get(scopedId);
      const nextCompleted = !(existing?.completedAt !== undefined);
      const record: LessonProgressRecord = {
        id: scopedId,
        subjectId,
        lessonId: lesson.id,
        openedAt: existing?.openedAt ?? now,
        lastViewedAt: now,
        ...(nextCompleted ? { completedAt: now } : {}),
        updatedAt: now,
      };
      await db.lessonProgress.put(record);
      pushToast({
        tone: nextCompleted ? 'success' : 'info',
        title: nextCompleted ? 'Đã đánh dấu hoàn thành bài học' : 'Đã bỏ đánh dấu hoàn thành',
        description: stripSubjectPrefix(lesson.title, subjectId),
      });
    } catch {
      pushToast({
        tone: 'error',
        title: 'Không thể lưu tiến độ bài học',
        description: 'Vui lòng kiểm tra quyền lưu trữ trên trình duyệt.',
      });
    } finally {
      setTogglingComplete(false);
    }
  }, [lesson, pushToast, subjectId]);

  // Self-check option selection (clears stale verdict immediately — REG-008)
  const handleSelectSelfCheckOption = useCallback(
    (question: Question, optionId: string) => {
      setSelfChecks((prev) => {
        const curr = prev[question.id] ?? { selectedOptionIds: [], gradeResult: null };
        let nextSelected: string[];
        if (question.questionType === 'multiple_choice') {
          nextSelected = curr.selectedOptionIds.includes(optionId)
            ? curr.selectedOptionIds.filter((id) => id !== optionId)
            : [...curr.selectedOptionIds, optionId];
        } else {
          nextSelected = [optionId];
        }
        return {
          ...prev,
          [question.id]: {
            selectedOptionIds: nextSelected,
            gradeResult: null,
          },
        };
      });
    },
    [],
  );

  const handleCheckSelfCheck = useCallback(
    async (question: Question) => {
      if (!subjectId) return;
      const currentSelected = selfChecks[question.id]?.selectedOptionIds ?? [];
      if (currentSelected.length === 0) return;

      const result = gradeQuestion(question, currentSelected);
      setSelfChecks((prev) => ({
        ...prev,
        [question.id]: {
          selectedOptionIds: result.selectedOptionIds,
          gradeResult: result,
        },
      }));

      // Record real question attempt in Dexie questionProgress
      const scopedId = makeScopedId(subjectId, question.id);
      const now = Date.now();
      try {
        const existing = await db.questionProgress.get(scopedId);
        const record: QuestionProgressRecord = {
          id: scopedId,
          subjectId,
          questionId: question.id,
          attemptCount: (existing?.attemptCount ?? 0) + 1,
          correctCount:
            (existing?.correctCount ?? 0) + (result.isOfficialPointAwarded ? 1 : 0),
          wrongCount:
            (existing?.wrongCount ?? 0) + (result.shouldRecordMistake ? 1 : 0),
          lastSelectedOptionIds: result.selectedOptionIds,
          ...(result.verdict !== 'unanswered' ? { lastVerdict: result.verdict } : {}),
          lastVerificationStatus: question.verificationStatus,
          answerContractVersion: question.answerContractVersion,
          contentVersion: question.contentVersion,
          firstAttemptAt: existing?.firstAttemptAt ?? now,
          lastAttemptAt: now,
          updatedAt: now,
        };
        await db.questionProgress.put(record);
      } catch {
        // Non-fatal in restricted storage
      }
    },
    [selfChecks, subjectId],
  );

  const handleResetSelfCheck = useCallback((questionId: string) => {
    setSelfChecks((prev) => ({
      ...prev,
      [questionId]: { selectedOptionIds: [], gradeResult: null },
    }));
  }, []);

  // Dynamically assign sequential section letters A, B, C... only for present sections (REG-017)
  const sections = useMemo<DynamicSectionEntry[]>(() => {
    if (!lesson) return [];
    const raw: Array<{ key: string; id: string; title: string }> = [];
    if (lesson.objectives.length > 0) {
      raw.push({ key: 'objectives', id: 'sec-objectives', title: 'Mục tiêu bài học' });
    }
    if (lesson.foundations.length > 0) {
      raw.push({ key: 'foundations', id: 'sec-foundations', title: 'Giải thích từ nền tảng' });
    }
    if (lesson.definitions.length > 0) {
      raw.push({ key: 'definitions', id: 'sec-definitions', title: 'Định nghĩa chuẩn' });
    }
    if (lesson.keyPoints.length > 0) {
      raw.push({ key: 'keyPoints', id: 'sec-keypoints', title: 'Kiến thức trọng tâm' });
    }
    if (lesson.formulas.length > 0) {
      raw.push({ key: 'formulas', id: 'sec-formulas', title: 'Công thức & ký hiệu' });
    }
    if (lesson.examples.length > 0) {
      raw.push({ key: 'examples', id: 'sec-examples', title: 'Ví dụ minh họa' });
    }
    if (lesson.workedCalculations.length > 0) {
      raw.push({
        key: 'workedCalculations',
        id: 'sec-worked',
        title: 'Ví dụ tính toán từng bước',
      });
    }
    if (lesson.comparisonTables.length > 0) {
      raw.push({ key: 'comparisonTables', id: 'sec-tables', title: 'Bảng so sánh' });
    }
    if (lesson.diagrams.length > 0) {
      raw.push({ key: 'diagrams', id: 'sec-diagrams', title: 'Sơ đồ & hình minh họa' });
    }
    if (lesson.commonMistakes.length > 0) {
      raw.push({ key: 'commonMistakes', id: 'sec-mistakes', title: 'Lỗi thường gặp' });
    }
    if (lesson.mcqTraps.length > 0) {
      raw.push({ key: 'mcqTraps', id: 'sec-traps', title: 'Bẫy trắc nghiệm cần tránh' });
    }
    if (selfCheckQuestions.length > 0) {
      raw.push({ key: 'selfCheck', id: 'sec-selfcheck', title: 'Tự kiểm tra nhanh' });
    }
    if (dedupedSourceRefs.length > 0) {
      raw.push({ key: 'sourceRefs', id: 'sec-sources', title: 'Tài liệu gốc & trang PDF' });
    }

    return raw.map((item, idx) => ({
      ...item,
      letter: String.fromCharCode(65 + idx),
    }));
  }, [dedupedSourceRefs.length, lesson, selfCheckQuestions.length]);

  // Track active section in sticky table of contents
  useEffect(() => {
    if (sections.length === 0) return undefined;
    const hashId = location.hash ? location.hash.slice(1) : '';
    const initialId = sections.some((s) => s.id === hashId) ? hashId : sections[0]!.id;
    setActiveSectionId(initialId);

    if (typeof window === 'undefined' || typeof IntersectionObserver === 'undefined') {
      return undefined;
    }

    const elements = sections
      .map((s) => document.getElementById(s.id))
      .filter((el): el is HTMLElement => el !== null);
    if (elements.length === 0) return undefined;

    const visibleIds = new Set<string>();
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            visibleIds.add(entry.target.id);
          } else {
            visibleIds.delete(entry.target.id);
          }
        }
        const firstVisible = sections.find((s) => visibleIds.has(s.id));
        if (firstVisible) {
          setActiveSectionId(firstVisible.id);
          return;
        }
        let passedId = sections[0]!.id;
        for (const el of elements) {
          if (el.getBoundingClientRect().top <= 140) {
            passedId = el.id;
          }
        }
        setActiveSectionId(passedId);
      },
      { rootMargin: '-12% 0px -66% 0px', threshold: [0, 0.25] },
    );

    for (const el of elements) {
      observer.observe(el);
    }

    return () => {
      observer.disconnect();
    };
  }, [location.hash, sections]);

  const sectionLetterByKey = useMemo(
    () => new Map(sections.map((s) => [s.key, s.letter])),
    [sections],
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
      <div className="study-page study-page--wide" aria-busy="true">
        <LoadingSkeleton variant="card" lines={3} label="Đang tải bài học…" />
        <LoadingSkeleton variant="card" lines={6} />
        <LoadingSkeleton variant="card" lines={5} />
      </div>
    );
  }

  if (error || !pack) {
    return (
      <div className="study-page">
        <EmptyState
          icon={<AlertCircle size={28} />}
          title="Không thể tải bài học"
          description={error ?? 'Gói dữ liệu môn học chưa khả dụng.'}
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
        />
      </div>
    );
  }

  if (!lesson) {
    return (
      <div className="study-page">
        <EmptyState
          icon={<BookOpen size={28} />}
          title="Không tìm thấy bài học này"
          description={`Bài học không tồn tại trong học phần ${meta.courseCode} hoặc bạn vừa chuyển môn.`}
          action={
            <Link
              to={routes.subjectKnowledge(subjectId)}
              className="study-btn study-btn--primary"
            >
              <ArrowLeft size={15} aria-hidden="true" />
              Quay lại bài học
            </Link>
          }
        />
      </div>
    );
  }

  const cleanTitle = stripSubjectPrefix(cleanLessonText(lesson.title), subjectId);
  const practiceHref = routes.subjectPractice(subjectId, {
    chapter: lesson.practiceTopicFilter.chapterId ?? lesson.chapterId,
    topic: lesson.practiceTopicFilter.topicId ?? lesson.topicId,
  });
  const returnLabel = `Bài học: ${cleanTitle}`;

  return (
    <div className="study-page study-page--wide lesson-detail-page" data-testid="lesson-detail-page">
      {/* Quiet back navigation (no SectionTabs in detail view) */}
      <nav className="lesson-back-bar" aria-label="Điều hướng quay lại">
        <Link to={routes.subjectKnowledge(subjectId)} className="study-back-link">
          <ArrowLeft size={15} aria-hidden="true" />
          Bài học
        </Link>
      </nav>

      {/* Textbook Header */}
      <header className="study-page-header lesson-header">
        <div className="study-page-header__row">
          <div className="study-page-header__title-group">
            <p className="lesson-header__meta study-tabular">
              {chapter ? (
                <>
                  <Link
                    to={`${routes.subjectKnowledge(subjectId)}?chapter=${encodeURIComponent(chapter.id)}`}
                    className="lesson-header__chapter-link"
                  >
                    Chương {chapter.order}
                  </Link>
                  <span aria-hidden="true"> · </span>
                </>
              ) : null}
              <span>~{lesson.estimatedMinutes} phút đọc</span>
              {isCompleted && (
                <>
                  <span aria-hidden="true"> · </span>
                  <span className="lesson-header__done">Đã học</span>
                </>
              )}
            </p>
            <h1 className="prose-safe">{cleanTitle}</h1>
            <p className="lesson-prose lesson-header__summary">
              <MathText text={cleanLessonText(lesson.summary)} inline />
            </p>
          </div>

          <div className="study-page-header__actions">
            <button
              type="button"
              className={`study-btn${isCompleted ? ' study-btn--success' : ' study-btn--primary'}`}
              disabled={togglingComplete}
              onClick={() => {
                void handleToggleComplete();
              }}
            >
              <CheckCircle2 size={15} aria-hidden="true" />
              {isCompleted ? 'Đã học' : 'Đánh dấu đã học'}
            </button>
            <Link to={practiceHref} className="study-btn study-btn--tint">
              <ClipboardCheck size={15} aria-hidden="true" />
              Luyện chuyên đề
            </Link>
          </div>
        </div>
      </header>

      {/* Main 2-column Textbook Layout (Article + Right Sticky TOC) */}
      <div className={`lesson-layout${sections.length <= 2 ? ' lesson-layout--single' : ''}`}>
        <article className="lesson-article">
          {/* Objectives */}
          {lesson.objectives.length > 0 && (
            <section
              id="sec-objectives"
              className="lesson-section lesson-section--objectives"
              aria-labelledby="heading-objectives"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('objectives')}
                </span>
                <Target size={16} aria-hidden="true" className="lesson-section__icon" />
                <h2 id="heading-objectives" className="lesson-section__title">
                  Mục tiêu bài học
                </h2>
              </div>
              <ul className="lesson-list">
                {lesson.objectives.map((obj, idx) => (
                  <li key={idx}>
                    <span className="lesson-list__content">
                      <MathText text={cleanLessonText(obj)} inline />
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {/* Foundations */}
          {lesson.foundations.length > 0 && (
            <section
              id="sec-foundations"
              className="lesson-section"
              aria-labelledby="heading-foundations"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('foundations')}
                </span>
                <BookOpen size={16} aria-hidden="true" className="lesson-section__icon" />
                <h2 id="heading-foundations" className="lesson-section__title">
                  Giải thích từ nền tảng
                </h2>
              </div>
              <div className="lesson-prose">
                {lesson.foundations.map((para, idx) => (
                  <div key={idx} className={idx > 0 ? 'lesson-prose__block' : undefined}>
                    <MathText text={cleanLessonText(para)} />
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Definitions */}
          {lesson.definitions.length > 0 && (
            <section
              id="sec-definitions"
              className="lesson-section"
              aria-labelledby="heading-definitions"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('definitions')}
                </span>
                <h2 id="heading-definitions" className="lesson-section__title">
                  Định nghĩa chuẩn &amp; thuật ngữ
                </h2>
              </div>
              <div className="lesson-def-grid">
                {lesson.definitions.map((def, idx) => (
                  <div key={`${def.term}-${idx}`} className="lesson-def-card">
                    <div className="lesson-def-card__term">
                      <span>
                        <MathText text={cleanLessonText(def.term)} inline />
                      </span>
                      {def.symbol && (
                        <span className="lesson-def-card__symbol">
                          <MathText text={wrapMathSymbol(def.symbol, 'definition-symbol')} inline />
                        </span>
                      )}
                    </div>
                    <div className="lesson-prose">
                      <MathText text={cleanLessonText(def.definition)} />
                    </div>
                    {def.note && (
                      <p className="lesson-def-card__note">
                        Lưu ý: <MathText text={cleanLessonText(def.note)} inline />
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Key Points */}
          {lesson.keyPoints.length > 0 && (
            <section
              id="sec-keypoints"
              className="lesson-section"
              aria-labelledby="heading-keypoints"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('keyPoints')}
                </span>
                <Lightbulb size={16} aria-hidden="true" className="lesson-section__icon" />
                <h2 id="heading-keypoints" className="lesson-section__title">
                  Kiến thức trọng tâm
                </h2>
              </div>
              <ul className="lesson-list">
                {lesson.keyPoints.map((pt, idx) => (
                  <li key={idx}>
                    <span className="lesson-list__content">
                      <MathText text={cleanLessonText(pt)} inline />
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {/* Formulas (KaTeX display in .math-scroll + variables in .table-scroll) */}
          {lesson.formulas.length > 0 && (
            <section
              id="sec-formulas"
              className="lesson-section"
              aria-labelledby="heading-formulas"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('formulas')}
                </span>
                <Sigma size={16} aria-hidden="true" className="lesson-section__icon" />
                <h2 id="heading-formulas" className="lesson-section__title">
                  Công thức &amp; giải thích ký hiệu
                </h2>
              </div>
              {lesson.formulas.map((formula, idx) => {
                const hasUnits = formula.variables.some((v) => v.unit);
                return (
                  <div key={`${formula.name}-${idx}`} className="formula-card">
                    <div className="formula-card__name">
                      <MathText text={cleanLessonText(formula.name)} inline />
                    </div>
                    <div className="formula-card__equation math-scroll">
                      <MathText text={wrapDisplayLatex(formula.latex)} />
                    </div>
                    {formula.variables.length > 0 && (
                      <div className="table-scroll">
                        <table>
                          <thead>
                            <tr>
                              <th scope="col">Ký hiệu</th>
                              <th scope="col">Ý nghĩa</th>
                              {hasUnits && <th scope="col">Đơn vị / miền</th>}
                            </tr>
                          </thead>
                          <tbody>
                            {formula.variables.map((v, vIdx) => (
                              <tr key={`${v.symbol}-${vIdx}`}>
                                <td>
                                  <MathText text={wrapMathSymbol(v.symbol, 'formula-variable')} inline />
                                </td>
                                <td>
                                  <MathText text={cleanLessonText(v.meaning)} inline />
                                </td>
                                {hasUnits && (
                                  <td>
                                    {v.unit ? <MathText text={cleanLessonText(v.unit)} inline /> : '—'}
                                  </td>
                                )}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                    {(formula.conditions || formula.note) && (
                      <div className="formula-card__meta">
                        {formula.conditions && (
                          <p>
                            <strong>Điều kiện áp dụng:</strong>{' '}
                            <MathText text={cleanLessonText(formula.conditions)} inline />
                          </p>
                        )}
                        {formula.note && (
                          <p>
                            <strong>Ghi chú:</strong>{' '}
                            <MathText text={cleanLessonText(formula.note)} inline />
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </section>
          )}

          {/* Examples */}
          {lesson.examples.length > 0 && (
            <section
              id="sec-examples"
              className="lesson-section"
              aria-labelledby="heading-examples"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('examples')}
                </span>
                <h2 id="heading-examples" className="lesson-section__title">
                  Ví dụ minh họa
                </h2>
              </div>
              {lesson.examples.map((ex, idx) => (
                <div key={`${ex.title}-${idx}`} className="lesson-example-card">
                  <h3 className="lesson-subcard-title">
                    Ví dụ {idx + 1}: {cleanLessonText(ex.title)}
                  </h3>
                  <div className="lesson-prose">
                    <p>
                      <strong>Bối cảnh:</strong>{' '}
                      <MathText text={cleanLessonText(ex.context)} inline />
                    </p>
                    {collectCodeBlocks(ex.codeBlock, ex.codeBlocks).map((cb, cbIdx) => (
                      <CodeBlockView
                        key={`ex-${idx}-cb-${cbIdx}`}
                        code={cb.code}
                        language={cb.language}
                        caption={cb.caption ? cleanLessonText(cb.caption) : undefined}
                        filename={cb.filename}
                        highlightLines={cb.highlightLines}
                        showLineNumbers={cb.showLineNumbers}
                      />
                    ))}
                    <div className="lesson-prose__subblock">
                      <strong>Phân tích:</strong> <MathText text={cleanLessonText(ex.analysis)} />
                    </div>
                  </div>
                  {ex.takeaway && (
                    <div className="lesson-example-card__takeaway">
                      <strong>Rút ra:</strong>{' '}
                      <MathText text={cleanLessonText(ex.takeaway)} inline />
                    </div>
                  )}
                </div>
              ))}
            </section>
          )}

          {/* Worked Calculations */}
          {lesson.workedCalculations.length > 0 && (
            <section
              id="sec-worked"
              className="lesson-section"
              aria-labelledby="heading-worked"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('workedCalculations')}
                </span>
                <Calculator size={16} aria-hidden="true" className="lesson-section__icon" />
                <h2 id="heading-worked" className="lesson-section__title">
                  Ví dụ tính toán từng bước
                </h2>
              </div>
              {lesson.workedCalculations.map((wc, idx) => (
                <CollapsiblePanel
                  key={`${wc.title}-${idx}`}
                  defaultMode={idx === 0 ? 'expanded' : 'collapsed'}
                  closable={false}
                  tone="accent"
                  headingLevel="h3"
                  title={`Bài mẫu ${idx + 1}: ${cleanLessonText(wc.title)}`}
                  subtitle={`${wc.steps.length} bước giải chi tiết`}
                >
                  <div className="lesson-worked-body">
                    <div className="lesson-prose">
                      <strong>Đề bài:</strong> <MathText text={cleanLessonText(wc.problem)} />
                    </div>
                    <ol className="lesson-worked-steps">
                      {wc.steps.map((step, sIdx) => (
                        <li key={sIdx} className="lesson-worked-step">
                          <span className="lesson-worked-step__num">{sIdx + 1}</span>
                          <div className="math-scroll lesson-worked-step__math">
                            <MathText text={cleanLessonText(step)} />
                          </div>
                        </li>
                      ))}
                    </ol>
                    <div className="lesson-worked-result">
                      <strong>Kết quả:</strong>{' '}
                      <MathText text={cleanLessonText(wc.result)} inline />
                    </div>
                    {wc.note && (
                      <p className="lesson-def-card__note">
                        Lưu ý: <MathText text={cleanLessonText(wc.note)} inline />
                      </p>
                    )}
                  </div>
                </CollapsiblePanel>
              ))}
            </section>
          )}

          {/* Comparison Tables */}
          {lesson.comparisonTables.length > 0 && (
            <section
              id="sec-tables"
              className="lesson-section"
              aria-labelledby="heading-tables"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('comparisonTables')}
                </span>
                <Table2 size={16} aria-hidden="true" className="lesson-section__icon" />
                <h2 id="heading-tables" className="lesson-section__title">
                  Bảng so sánh
                </h2>
              </div>
              {lesson.comparisonTables.map((tbl, idx) => (
                <div key={`${tbl.title}-${idx}`} className="lesson-table-block">
                  <h3 className="lesson-subcard-title">{cleanLessonText(tbl.title)}</h3>
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          {tbl.headers.map((h, hIdx) => (
                            <th key={hIdx} scope="col">
                              <MathText text={cleanLessonText(h)} inline />
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {tbl.rows.map((row, rIdx) => (
                          <tr key={rIdx}>
                            {row.map((cell, cIdx) => (
                              <td key={cIdx}>
                                <MathText text={cleanLessonText(cell)} inline />
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {tbl.note && (
                    <p className="lesson-def-card__note">
                      Ghi chú: <MathText text={cleanLessonText(tbl.note)} inline />
                    </p>
                  )}
                </div>
              ))}
            </section>
          )}

          {/* Diagrams (Zoomable FigureViewer on fixed paper matte) */}
          {lesson.diagrams.length > 0 && (
            <section
              id="sec-diagrams"
              className="lesson-section"
              aria-labelledby="heading-diagrams"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('diagrams')}
                </span>
                <ImageIcon size={16} aria-hidden="true" className="lesson-section__icon" />
                <h2 id="heading-diagrams" className="lesson-section__title">
                  Sơ đồ &amp; hình minh họa
                </h2>
              </div>
              <div className="lesson-diagram-grid">
                {lesson.diagrams.map((fig) => {
                  const figMat = fig.sourceRef
                    ? materialMap.get(fig.sourceRef.materialId)
                    : undefined;
                  const rawTitle = figMat?.displayTitle ?? fig.sourceRef?.materialId ?? '';
                  const figSourceLabel = fig.sourceRef
                    ? `${stripSubjectPrefix(rawTitle, subjectId)}${
                        fig.sourceRef.pdfPage ? `, tr. ${fig.sourceRef.pdfPage}` : ''
                      }`
                    : undefined;
                  const figSourceHref = fig.sourceRef
                    ? routes.subjectMaterial(subjectId, fig.sourceRef.materialId, {
                        page: fig.sourceRef.pdfPage,
                        returnTo: currentReturnTo,
                        returnLabel,
                      })
                    : undefined;

                  return (
                    <FigureViewer
                      key={fig.id}
                      src={fig.src}
                      alt={fig.alt}
                      caption={fig.caption ? cleanLessonText(fig.caption) : undefined}
                      kind={fig.kind}
                      isDerivative={fig.isDerivative}
                      sourceRef={figSourceLabel}
                      onOpenSource={figSourceHref ? () => navigate(figSourceHref) : undefined}
                    />
                  );
                })}
              </div>
            </section>
          )}

          {/* Common Mistakes */}
          {lesson.commonMistakes.length > 0 && (
            <section
              id="sec-mistakes"
              className="lesson-section lesson-section--mistakes"
              aria-labelledby="heading-mistakes"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('commonMistakes')}
                </span>
                <AlertTriangle size={16} aria-hidden="true" className="lesson-section__icon" />
                <h2 id="heading-mistakes" className="lesson-section__title">
                  Lỗi thường gặp
                </h2>
              </div>
              <ul className="lesson-list">
                {lesson.commonMistakes.map((m, idx) => (
                  <li key={idx}>
                    <span className="lesson-list__content">
                      <MathText text={cleanLessonText(m)} inline />
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {/* MCQ Traps */}
          {lesson.mcqTraps.length > 0 && (
            <section
              id="sec-traps"
              className="lesson-section lesson-section--traps"
              aria-labelledby="heading-traps"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('mcqTraps')}
                </span>
                <AlertCircle size={16} aria-hidden="true" className="lesson-section__icon" />
                <h2 id="heading-traps" className="lesson-section__title">
                  Bẫy trắc nghiệm cần tránh
                </h2>
              </div>
              <ul className="lesson-list">
                {lesson.mcqTraps.map((trap, idx) => (
                  <li key={idx}>
                    <span className="lesson-list__content">
                      <MathText text={cleanLessonText(trap)} inline />
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {/* Interactive Inline Self-Check Questions */}
          {selfCheckQuestions.length > 0 && (
            <section
              id="sec-selfcheck"
              className="lesson-section"
              aria-labelledby="heading-selfcheck"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('selfCheck')}
                </span>
                <HelpCircle size={16} aria-hidden="true" className="lesson-section__icon" />
                <h2 id="heading-selfcheck" className="lesson-section__title">
                  Tự kiểm tra nhanh ({selfCheckQuestions.length} câu)
                </h2>
              </div>

              {selfCheckQuestions.map((q, qIdx) => {
                const state = selfChecks[q.id] ?? {
                  selectedOptionIds: [],
                  gradeResult: null,
                };
                const result = state.gradeResult;
                const isMulti = q.questionType === 'multiple_choice';
                const correctSet = new Set(result?.correctOptionIds ?? []);
                const selectedSet = new Set(state.selectedOptionIds);
                const optionLabelById = new Map(q.options.map((o) => [o.id, o.label]));

                return (
                  <div key={q.id} className="selfcheck-card">
                    <div className="selfcheck-card__head">
                      <div className="selfcheck-card__meta">
                        <span className="selfcheck-card__num study-tabular">Câu {qIdx + 1}</span>
                        <StatusBadge kind="verification" value={q.verificationStatus} compact />
                        {isMulti && (
                          <span className="selfcheck-card__hint">Chọn nhiều đáp án</span>
                        )}
                      </div>
                      <Link
                        to={routes.subjectPractice(subjectId, { question: q.id })}
                        className="study-quiet-action"
                      >
                        Mở trong luyện tập
                      </Link>
                    </div>

                    <div className="lesson-prose">
                      <MathText text={cleanLessonText(q.stem)} />
                    </div>

                    <div
                      className="selfcheck-options"
                      role={isMulti ? 'group' : 'radiogroup'}
                      aria-label={`Lựa chọn cho câu tự kiểm tra ${qIdx + 1}`}
                    >
                      {q.options.map((opt) => {
                        const isSelected = selectedSet.has(opt.id);
                        let optClass = 'selfcheck-option';
                        if (
                          result &&
                          (result.countsTowardOfficialScore ||
                            result.countsTowardProvisionalScore)
                        ) {
                          if (isSelected && correctSet.has(opt.id)) {
                            optClass += ' selfcheck-option--correct';
                          } else if (isSelected && !correctSet.has(opt.id)) {
                            optClass += ' selfcheck-option--wrong';
                          } else if (!isSelected && correctSet.has(opt.id)) {
                            optClass += ' selfcheck-option--missed';
                          }
                        } else if (isSelected) {
                          optClass += ' selfcheck-option--selected';
                        }

                        return (
                          <button
                            key={opt.id}
                            type="button"
                            role={isMulti ? 'checkbox' : 'radio'}
                            aria-checked={isSelected}
                            className={optClass}
                            onClick={() => handleSelectSelfCheckOption(q, opt.id)}
                          >
                            <span className="selfcheck-option__label">{opt.label}</span>
                            <span className="selfcheck-option__text prose-safe">
                              <MathText text={cleanLessonText(opt.text)} inline />
                            </span>
                          </button>
                        );
                      })}
                    </div>

                    <div className="study-page-header__actions">
                      <button
                        type="button"
                        className="study-btn study-btn--sm study-btn--primary"
                        disabled={state.selectedOptionIds.length === 0}
                        onClick={() => {
                          void handleCheckSelfCheck(q);
                        }}
                      >
                        Kiểm tra đáp án
                      </button>
                      {(state.selectedOptionIds.length > 0 || result !== null) && (
                        <button
                          type="button"
                          className="study-btn study-btn--sm study-btn--ghost"
                          onClick={() => handleResetSelfCheck(q.id)}
                        >
                          <RotateCcw size={13} aria-hidden="true" />
                          Làm lại
                        </button>
                      )}
                    </div>

                    {result && (
                      <div className={getVerdictCssClass(result)} role="status" aria-live="polite">
                        <strong>{result.messageVi}</strong>
                        <div className="selfcheck-verdict__body">
                          <MathText text={cleanLessonText(q.explanation.summary)} />
                          {q.explanation.correctReasoning &&
                            q.explanation.correctReasoning !== q.explanation.summary && (
                              <div className="selfcheck-verdict__detail">
                                <MathText text={cleanLessonText(q.explanation.correctReasoning)} />
                              </div>
                            )}
                        </div>

                        {q.verificationStatus === 'CONFLICTING' &&
                          q.answerProvenance.competingAnswers &&
                          q.answerProvenance.competingAnswers.length > 0 && (
                            <div className="selfcheck-competing-grid">
                              {q.answerProvenance.competingAnswers.map((ca, cIdx) => {
                                const labels = ca.optionIds
                                  .map((oid) => optionLabelById.get(oid) ?? oid)
                                  .join(', ');
                                return (
                                  <div key={cIdx} className="selfcheck-competing-card">
                                    <strong>
                                      {ca.sourceLabel}: chọn {labels}
                                    </strong>
                                    <p className="selfcheck-competing-card__text">
                                      <MathText text={cleanLessonText(ca.rationale)} inline />
                                    </p>
                                  </div>
                                );
                              })}
                            </div>
                          )}
                      </div>
                    )}
                  </div>
                );
              })}
            </section>
          )}

          {/* Source References with PDF page jump & return link (CF-02) */}
          {dedupedSourceRefs.length > 0 && (
            <section
              id="sec-sources"
              className="lesson-section"
              aria-labelledby="heading-sources"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('sourceRefs')}
                </span>
                <FileText size={16} aria-hidden="true" className="lesson-section__icon" />
                <h2 id="heading-sources" className="lesson-section__title">
                  Tài liệu gốc &amp; đối chiếu PDF
                </h2>
              </div>
              <div className="study-source-row">
                {dedupedSourceRefs.map((ref, idx) => {
                  const mat = materialMap.get(ref.materialId);
                  const access = mat ? resolveMaterialAccess(mat) : null;
                  return (
                    <SourceLinkChip
                      key={`${ref.materialId}-${ref.pdfPage ?? idx}`}
                      subjectId={subjectId}
                      materialId={ref.materialId}
                      title={mat?.displayTitle ?? ref.materialId}
                      page={ref.pdfPage}
                      printedPage={ref.printedPage}
                      section={ref.section}
                      size="md"
                      returnTo={currentReturnTo}
                      returnLabel={returnLabel}
                      to={routes.subjectMaterial(subjectId, ref.materialId, {
                        page: ref.pdfPage,
                        returnTo: currentReturnTo,
                        returnLabel,
                      })}
                      unavailable={access ? !access.viewable : false}
                      unavailableReason={access?.noteVi}
                    />
                  );
                })}
              </div>
              {dedupedSourceRefs.some((r) => r.quote) && (
                <ul className="lesson-list lesson-source-quotes">
                  {dedupedSourceRefs
                    .filter((r) => r.quote)
                    .map((r, idx) => (
                      <li key={idx}>
                        <span className="lesson-list__content">
                          <em>“{cleanLessonText(r.quote ?? '')}”</em>
                          {r.pdfPage ? `, tr. ${r.pdfPage}` : ''}
                        </span>
                      </li>
                    ))}
                </ul>
              )}
            </section>
          )}

          {/* Bottom Navigation & CTA Bar */}
          <footer className="lesson-nav-bar" aria-label="Điều hướng bài học">
            <div>
              {prevLesson ? (
                <Link to={routes.subjectLesson(subjectId, prevLesson.id)} className="study-btn">
                  <ArrowLeft size={15} aria-hidden="true" />
                  Bài trước
                </Link>
              ) : (
                <Link to={routes.subjectKnowledge(subjectId)} className="study-btn">
                  <ArrowLeft size={15} aria-hidden="true" />
                  Danh sách bài học
                </Link>
              )}
            </div>

            <div className="study-page-header__actions">
              <button
                type="button"
                className={`study-btn${isCompleted ? ' study-btn--success' : ' study-btn--primary'}`}
                disabled={togglingComplete}
                onClick={() => {
                  void handleToggleComplete();
                }}
              >
                <CheckCircle2 size={15} aria-hidden="true" />
                {isCompleted ? 'Đã học' : 'Đánh dấu đã học'}
              </button>
              <Link to={practiceHref} className="study-btn study-btn--tint">
                <ClipboardCheck size={15} aria-hidden="true" />
                Luyện chuyên đề
              </Link>
            </div>

            <div>
              {nextLesson && (
                <Link to={routes.subjectLesson(subjectId, nextLesson.id)} className="study-btn">
                  Bài tiếp
                  <ArrowRight size={15} aria-hidden="true" />
                </Link>
              )}
            </div>
          </footer>
        </article>

        {/* Sticky Table of Contents Rail (collapsible accordion closed by default on < 960px) */}
        {sections.length > 2 && (
          <aside className="lesson-toc" aria-label="Mục lục bài học">
            <span className="lesson-toc__title">Mục lục</span>
            <button
              type="button"
              className="lesson-toc__toggle"
              aria-expanded={mobileTocOpen}
              aria-controls={`lesson-toc-list-${lesson.id}`}
              onClick={() => setMobileTocOpen((prev) => !prev)}
            >
              <span className="study-tabular">Mục lục ({sections.length})</span>
              {mobileTocOpen ? (
                <ChevronDown size={16} className="lesson-toc__chevron" aria-hidden="true" />
              ) : (
                <ChevronRight size={16} className="lesson-toc__chevron" aria-hidden="true" />
              )}
            </button>
            <ul
              id={`lesson-toc-list-${lesson.id}`}
              className={`lesson-toc__list${mobileTocOpen ? ' is-open' : ''}`}
            >
              {sections.map((sec) => {
                const isActive = activeSectionId === sec.id;
                return (
                  <li key={sec.id}>
                    <a
                      href={`#${sec.id}`}
                      aria-current={isActive ? 'location' : undefined}
                      className={`lesson-toc__link${isActive ? ' is-active' : ''}`}
                      onClick={() => {
                        setActiveSectionId(sec.id);
                        setMobileTocOpen(false);
                      }}
                    >
                      <span className="lesson-toc__letter">{sec.letter}</span>
                      <span>{sec.title}</span>
                    </a>
                  </li>
                );
              })}
            </ul>
          </aside>
        )}
      </div>
    </div>
  );
}
