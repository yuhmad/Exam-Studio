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
  ClipboardCheck,
  Clock,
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
import { MathText } from '@/components/MathText';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import { StatusBadge } from '@/components/StatusBadge';
import { SubjectBadge } from '@/components/SubjectBadge';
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
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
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

function wrapDisplayLatex(latex: string): string {
  const trimmed = latex.trim();
  if (
    (trimmed.startsWith('$$') && trimmed.endsWith('$$')) ||
    (trimmed.startsWith('\\[') && trimmed.endsWith('\\]'))
  ) {
    return trimmed;
  }
  return `$$${trimmed}$$`;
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
  const reqIdRef = useRef(0);

  // Reset inline self-check state strictly on subject or lesson switch
  useEffect(() => {
    setSelfChecks({});
    setLessonProg(null);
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
  const topic = useMemo(
    () => (lesson && chapter ? (chapter.topics.find((t) => t.id === lesson.topicId) ?? null) : null),
    [chapter, lesson],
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
        description: lesson.title,
      });
    } catch {
      pushToast({
        tone: 'error',
        title: 'Không thể lưu tiến độ bài học',
        description: 'Vui lòng kiểm tra quyền IndexedDB trên trình duyệt.',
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
    if (lesson.sourceRefs.length > 0) {
      raw.push({ key: 'sourceRefs', id: 'sec-sources', title: 'Tài liệu gốc & trang PDF' });
    }

    return raw.map((item, idx) => ({
      ...item,
      letter: String.fromCharCode(65 + idx),
    }));
  }, [lesson, selfCheckQuestions.length]);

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
              Về danh mục Kiến thức {meta.courseCode}
            </Link>
          }
        />
      </div>
    );
  }

  const practiceHref = routes.subjectPractice(subjectId, {
    chapter: lesson.practiceTopicFilter.chapterId ?? lesson.chapterId,
    topic: lesson.practiceTopicFilter.topicId ?? lesson.topicId,
  });

  const returnLabel = `Bài học: ${lesson.title}`;

  return (
    <div className="study-page study-page--wide" data-testid="lesson-detail-page">
      {/* Breadcrumb */}
      <nav className="lesson-breadcrumb" aria-label="Đường dẫn bài học">
        <Link to={routes.subjectKnowledge(subjectId)}>Kiến thức {meta.courseCode}</Link>
        {chapter && (
          <>
            <span aria-hidden="true">/</span>
            <Link
              to={`${routes.subjectKnowledge(subjectId)}?chapter=${encodeURIComponent(chapter.id)}`}
            >
              Chương {chapter.order}: {chapter.title}
            </Link>
          </>
        )}
        {topic && (
          <>
            <span aria-hidden="true">/</span>
            <span>{topic.title}</span>
          </>
        )}
      </nav>

      {/* Textbook Header */}
      <header className="study-page-header">
        <div className="study-page-header__row">
          <div className="study-page-header__title-group">
            <div className="study-pills">
              <SubjectBadge subjectId={subjectId} variant="code" size="sm" active />
              {chapter && <span className="study-tag">Chương {chapter.order}</span>}
              <span className="study-tag study-tabular">
                <Clock size={11} aria-hidden="true" />
                ~{lesson.estimatedMinutes} phút đọc
              </span>
              {isCompleted && (
                <span className="study-tag study-tag--success">
                  <CheckCircle2 size={11} aria-hidden="true" />
                  Đã học
                </span>
              )}
            </div>
            <h1 className="prose-safe">{lesson.title}</h1>
            <p className="lesson-prose" style={{ color: 'var(--text-secondary)', marginTop: 4 }}>
              <MathText text={lesson.summary} inline />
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
              {isCompleted ? 'Đã học (bỏ đánh dấu)' : 'Đánh dấu đã học'}
            </button>
            <Link to={practiceHref} className="study-btn study-btn--tint">
              <ClipboardCheck size={15} aria-hidden="true" />
              Luyện chuyên đề
            </Link>
          </div>
        </div>
      </header>

      {/* Main 2-column Textbook Layout (Article + Right TOC) */}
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
                <Target size={17} aria-hidden="true" />
                <h2 id="heading-objectives" className="lesson-section__title">
                  Mục tiêu bài học
                </h2>
              </div>
              <ul className="lesson-list">
                {lesson.objectives.map((obj, idx) => (
                  <li key={idx}>
                    <MathText text={obj} inline />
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
                <BookOpen size={17} aria-hidden="true" />
                <h2 id="heading-foundations" className="lesson-section__title">
                  Giải thích từ nền tảng
                </h2>
              </div>
              <div className="lesson-prose">
                {lesson.foundations.map((para, idx) => (
                  <div key={idx} style={{ marginTop: idx > 0 ? 'var(--space-3)' : 0 }}>
                    <MathText text={para} />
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
                      <span>{def.term}</span>
                      {def.symbol && (
                        <span className="lesson-def-card__symbol">
                          <MathText text={def.symbol} inline />
                        </span>
                      )}
                    </div>
                    <div className="lesson-prose">
                      <MathText text={def.definition} />
                    </div>
                    {def.note && (
                      <p className="lesson-def-card__note">
                        Lưu ý: <MathText text={def.note} inline />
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
                <Lightbulb size={17} aria-hidden="true" />
                <h2 id="heading-keypoints" className="lesson-section__title">
                  Kiến thức trọng tâm
                </h2>
              </div>
              <ul className="lesson-list">
                {lesson.keyPoints.map((pt, idx) => (
                  <li key={idx}>
                    <MathText text={pt} inline />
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
                <Sigma size={17} aria-hidden="true" />
                <h2 id="heading-formulas" className="lesson-section__title">
                  Công thức &amp; giải thích ký hiệu
                </h2>
              </div>
              {lesson.formulas.map((formula, idx) => (
                <div key={`${formula.name}-${idx}`} className="formula-card">
                  <div className="formula-card__name">{formula.name}</div>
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
                            {formula.variables.some((v) => v.unit) && (
                              <th scope="col">Đơn vị / miền</th>
                            )}
                          </tr>
                        </thead>
                        <tbody>
                          {formula.variables.map((v, vIdx) => (
                            <tr key={`${v.symbol}-${vIdx}`}>
                              <td>
                                <MathText text={v.symbol} inline />
                              </td>
                              <td>
                                <MathText text={v.meaning} inline />
                              </td>
                              {formula.variables.some((x) => x.unit) && (
                                <td>{v.unit ?? '—'}</td>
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
                          <MathText text={formula.conditions} inline />
                        </p>
                      )}
                      {formula.note && (
                        <p>
                          <strong>Ghi chú:</strong> <MathText text={formula.note} inline />
                        </p>
                      )}
                    </div>
                  )}
                </div>
              ))}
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
                  <h3 style={{ fontSize: 'var(--text-base)' }}>
                    Ví dụ {idx + 1}: {ex.title}
                  </h3>
                  <div className="lesson-prose">
                    <p>
                      <strong>Bối cảnh:</strong> <MathText text={ex.context} inline />
                    </p>
                    <div style={{ marginTop: 'var(--space-2)' }}>
                      <strong>Phân tích:</strong> <MathText text={ex.analysis} />
                    </div>
                  </div>
                  {ex.takeaway && (
                    <div className="lesson-example-card__takeaway">
                      <strong>Rút ra:</strong> <MathText text={ex.takeaway} inline />
                    </div>
                  )}
                </div>
              ))}
            </section>
          )}

          {/* Worked Calculations (collapsible step-by-step cards) */}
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
                <Calculator size={17} aria-hidden="true" />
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
                  title={`Bài mẫu ${idx + 1}: ${wc.title}`}
                  subtitle={`${wc.steps.length} bước giải chi tiết`}
                >
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
                    <div className="lesson-prose">
                      <strong>Đề bài:</strong> <MathText text={wc.problem} />
                    </div>
                    <ol className="lesson-worked-steps">
                      {wc.steps.map((step, sIdx) => (
                        <li key={sIdx} className="lesson-worked-step">
                          <span className="lesson-worked-step__num">{sIdx + 1}</span>
                          <div className="math-scroll" style={{ padding: 0 }}>
                            <MathText text={step} />
                          </div>
                        </li>
                      ))}
                    </ol>
                    <div className="lesson-worked-result">
                      <strong>Kết quả:</strong> <MathText text={wc.result} inline />
                    </div>
                    {wc.note && (
                      <p className="lesson-def-card__note">
                        Lưu ý: <MathText text={wc.note} inline />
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
                <Table2 size={17} aria-hidden="true" />
                <h2 id="heading-tables" className="lesson-section__title">
                  Bảng so sánh
                </h2>
              </div>
              {lesson.comparisonTables.map((tbl, idx) => (
                <div
                  key={`${tbl.title}-${idx}`}
                  style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)' }}
                >
                  <h3 style={{ fontSize: 'var(--text-base)' }}>{tbl.title}</h3>
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          {tbl.headers.map((h, hIdx) => (
                            <th key={hIdx} scope="col">
                              <MathText text={h} inline />
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {tbl.rows.map((row, rIdx) => (
                          <tr key={rIdx}>
                            {row.map((cell, cIdx) => (
                              <td key={cIdx}>
                                <MathText text={cell} inline />
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {tbl.note && (
                    <p className="lesson-def-card__note">
                      Ghi chú: <MathText text={tbl.note} inline />
                    </p>
                  )}
                </div>
              ))}
            </section>
          )}

          {/* Diagrams (Zoomable FigureViewer on #FAF8F3 matte) */}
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
                <ImageIcon size={17} aria-hidden="true" />
                <h2 id="heading-diagrams" className="lesson-section__title">
                  Sơ đồ &amp; hình minh họa
                </h2>
              </div>
              <div className="lesson-diagram-grid">
                {lesson.diagrams.map((fig) => {
                  const figMat = fig.sourceRef
                    ? materialMap.get(fig.sourceRef.materialId)
                    : undefined;
                  const figSourceLabel = fig.sourceRef
                    ? `${figMat?.displayTitle ?? fig.sourceRef.materialId}${
                        fig.sourceRef.pdfPage ? ` · tr. ${fig.sourceRef.pdfPage}` : ''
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
                      caption={fig.caption}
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
                <AlertTriangle size={17} aria-hidden="true" />
                <h2 id="heading-mistakes" className="lesson-section__title">
                  Lỗi thường gặp
                </h2>
              </div>
              <ul className="lesson-list">
                {lesson.commonMistakes.map((m, idx) => (
                  <li key={idx}>
                    <MathText text={m} inline />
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
                <AlertCircle size={17} aria-hidden="true" />
                <h2 id="heading-traps" className="lesson-section__title">
                  Bẫy trắc nghiệm cần tránh
                </h2>
              </div>
              <ul className="lesson-list">
                {lesson.mcqTraps.map((trap, idx) => (
                  <li key={idx}>
                    <MathText text={trap} inline />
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
                <HelpCircle size={17} aria-hidden="true" />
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
                    <div
                      className="study-filter-bar__row"
                      style={{ justifyContent: 'space-between' }}
                    >
                      <div className="study-pills">
                        <span className="study-tag study-tag--accent study-tabular">
                          Câu {qIdx + 1}
                        </span>
                        <StatusBadge kind="verification" value={q.verificationStatus} compact />
                        <StatusBadge kind="source" value={q.sourceType} compact />
                        {isMulti && <span className="study-tag">Chọn nhiều đáp án</span>}
                      </div>
                      <Link
                        to={routes.subjectPractice(subjectId, { question: q.id })}
                        className="study-btn study-btn--sm study-btn--ghost"
                      >
                        Mở trong Luyện tập
                      </Link>
                    </div>

                    <div className="lesson-prose">
                      <MathText text={q.stem} />
                    </div>

                    <div
                      className="selfcheck-options"
                      role={isMulti ? 'group' : 'radiogroup'}
                      aria-label={`Lựa chọn cho câu tự kiểm tra ${qIdx + 1}`}
                    >
                      {q.options.map((opt) => {
                        const isSelected = selectedSet.has(opt.id);
                        let optClass = 'selfcheck-option';
                        if (result && (result.countsTowardOfficialScore || result.countsTowardProvisionalScore)) {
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
                            <span className="min-w-0 prose-safe">
                              <MathText text={opt.text} inline />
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
                        <div style={{ color: 'var(--text-primary)' }}>
                          <MathText text={q.explanation.summary} />
                          {q.explanation.correctReasoning &&
                            q.explanation.correctReasoning !== q.explanation.summary && (
                              <div style={{ marginTop: 'var(--space-1)' }}>
                                <MathText text={q.explanation.correctReasoning} />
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
                                    <p style={{ marginTop: 4 }}>
                                      <MathText text={ca.rationale} inline />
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

          {/* Source References with PDF page jump & return link */}
          {lesson.sourceRefs.length > 0 && (
            <section
              id="sec-sources"
              className="lesson-section"
              aria-labelledby="heading-sources"
            >
              <div className="lesson-section__head">
                <span className="lesson-section__letter">
                  {sectionLetterByKey.get('sourceRefs')}
                </span>
                <FileText size={17} aria-hidden="true" />
                <h2 id="heading-sources" className="lesson-section__title">
                  Tài liệu gốc &amp; đối chiếu PDF
                </h2>
              </div>
              <p className="study-section-subtitle" style={{ marginTop: 0 }}>
                Nhấn vào thẻ nguồn để mở đúng trang PDF trong trình xem tài liệu kèm nút quay lại
                đúng bài học này.
              </p>
              <div className="study-source-row">
                {lesson.sourceRefs.map((ref, idx) => {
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
              {lesson.sourceRefs.some((r) => r.quote) && (
                <ul className="lesson-list" style={{ fontSize: 'var(--text-xs)' }}>
                  {lesson.sourceRefs
                    .filter((r) => r.quote)
                    .map((r, idx) => (
                      <li key={idx} style={{ color: 'var(--text-secondary)' }}>
                        <em>“{r.quote}”</em>
                        {r.pdfPage ? ` (tr. ${r.pdfPage})` : ''}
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
                <Link
                  to={routes.subjectLesson(subjectId, prevLesson.id)}
                  className="study-btn"
                >
                  <ArrowLeft size={15} aria-hidden="true" />
                  Bài trước
                </Link>
              ) : (
                <Link to={routes.subjectKnowledge(subjectId)} className="study-btn">
                  <ArrowLeft size={15} aria-hidden="true" />
                  Danh mục bài học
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
                {isCompleted ? 'Đã học ✓' : 'Đánh dấu đã học'}
              </button>
              <Link to={practiceHref} className="study-btn study-btn--tint">
                <ClipboardCheck size={15} aria-hidden="true" />
                Luyện trắc nghiệm chuyên đề này
              </Link>
            </div>

            <div>
              {nextLesson && (
                <Link
                  to={routes.subjectLesson(subjectId, nextLesson.id)}
                  className="study-btn"
                >
                  Bài tiếp
                  <ArrowRight size={15} aria-hidden="true" />
                </Link>
              )}
            </div>
          </footer>
        </article>

        {/* Sticky Table of Contents Rail */}
        {sections.length > 2 && (
          <aside className="lesson-toc" aria-label="Mục lục bài học">
            <span className="lesson-toc__title">Mục lục bài học</span>
            {sections.map((sec) => (
              <a key={sec.id} href={`#${sec.id}`} className="lesson-toc__link">
                <span className="lesson-toc__letter">{sec.letter}</span>
                <span>{sec.title}</span>
              </a>
            ))}
          </aside>
        )}
      </div>
    </div>
  );
}
