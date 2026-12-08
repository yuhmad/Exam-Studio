import { useEffect, useMemo, useState } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Calendar,
  Clock,
  FileText,
  Filter,
  Lock,
  RotateCcw,
  Search,
  ShieldCheck,
  Timer,
} from 'lucide-react';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { CompletenessBadge } from '@/components/StatusBadge';
import { SubjectBadge } from '@/components/SubjectBadge';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { resolveMaterialAccess } from '@/core/engine';
import {
  SUBJECT_REGISTRY,
  type ExamAnswerKeyStatus,
  type ExamCompleteness,
  type MaterialRecord,
  type OriginalExam,
  type OriginalExamSourceType,
  type Question,
  type QuestionProgressRecord,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import { formatPercent, matchesVietnameseSearch } from '@/core/utils';
import { db } from '@/storage/db';
import './exams.css';

type GroupSortMode = 'semester_desc' | 'source_type' | 'question_count_desc';

interface ExamSourceTypeMeta {
  readonly label: string;
  readonly shortLabel: string;
  readonly tone: 'accent' | 'info' | 'neutral';
  readonly order: number;
}

const EXAM_SOURCE_TYPE_META: Record<OriginalExamSourceType, ExamSourceTypeMeta> = {
  ORIGINAL_FINAL_EXAM: {
    label: 'Đề thi cuối kỳ gốc',
    shortLabel: 'Cuối kỳ gốc',
    tone: 'accent',
    order: 0,
  },
  SAMPLE_EXAM: {
    label: 'Đề mẫu / tham khảo',
    shortLabel: 'Đề mẫu',
    tone: 'info',
    order: 1,
  },
  ORIGINAL_QUIZ: {
    label: 'Quiz LMS gốc',
    shortLabel: 'Quiz LMS',
    tone: 'neutral',
    order: 2,
  },
};

interface AnswerKeyStatusMeta {
  readonly label: string;
  readonly shortLabel: string;
  readonly tone: 'success' | 'warning' | 'info' | 'neutral';
  readonly description: string;
}

const ANSWER_KEY_STATUS_META: Record<ExamAnswerKeyStatus, AnswerKeyStatusMeta> = {
  COMPLETE_OFFICIAL: {
    label: 'Đáp án chính thức đầy đủ',
    shortLabel: 'Key chính thức',
    tone: 'success',
    description: 'Toàn bộ câu trong đề có đáp án chính thức hoặc đối chiếu xác minh.',
  },
  PARTIAL_KEY: {
    label: 'Đáp án một phần',
    shortLabel: 'Key một phần',
    tone: 'warning',
    description: 'Chỉ một phần câu hỏi có đáp án xác minh; các câu còn lại chỉ để tự đối chiếu.',
  },
  COMMUNITY_KEY: {
    label: 'Đáp án cộng đồng / sinh viên',
    shortLabel: 'Key cộng đồng',
    tone: 'warning',
    description: 'Nguồn đáp án từ sinh viên hoặc cộng đồng, chưa có key chính thức từ giảng viên.',
  },
  MIXED: {
    label: 'Đáp án hỗn hợp nhiều nguồn',
    shortLabel: 'Key hỗn hợp',
    tone: 'info',
    description: 'Kết hợp nhiều loại nguồn đáp án (xác minh, tạm tính, hoặc có mâu thuẫn cần đối chiếu).',
  },
  NO_KEY: {
    label: 'Chưa có đáp án',
    shortLabel: 'Chưa có key',
    tone: 'neutral',
    description: 'Đề gốc chưa kèm đáp án. Bạn vẫn có thể xem, tự làm và đối chiếu PDF gốc.',
  },
};

interface ExamComputedStats {
  readonly exam: OriginalExam;
  readonly material: MaterialRecord | undefined;
  readonly materialViewable: boolean;
  readonly materialLockReason: string | undefined;
  readonly totalInOrder: number;
  readonly resolvedCount: number;
  readonly verifiedCount: number;
  readonly provisionalCount: number;
  readonly conflictingCount: number;
  readonly unverifiedCount: number;
  readonly attemptedCount: number;
  readonly verifiedCorrectCount: number;
  readonly isIncomplete: boolean;
  readonly missingCount: number | null;
}

function compareSemestersDesc(a: string, b: string): number {
  const numA = Number.parseInt(a.replace(/\D+/g, ''), 10);
  const numB = Number.parseInt(b.replace(/\D+/g, ''), 10);
  const hasA = Number.isFinite(numA);
  const hasB = Number.isFinite(numB);
  if (hasA && hasB && numA !== numB) {
    return numB - numA;
  }
  return b.localeCompare(a, 'vi');
}

function formatSemesterLabel(semester: string): string {
  const trimmed = semester.trim();
  if (/^\d{5}$/.test(trimmed)) {
    return `HK ${trimmed.slice(0, 4)}.${trimmed.slice(4)}`;
  }
  if (/^\d{4}\.\d$/.test(trimmed)) {
    return `HK ${trimmed}`;
  }
  return trimmed;
}

export interface OriginalExamsPageProps {
  subjectId?: SubjectId;
  pack?: SubjectPack;
}

export function OriginalExamsPage({
  subjectId: propSubjectId,
  pack: propPack,
}: OriginalExamsPageProps = {}) {
  const params = useParams<{ subjectId?: string }>();
  const subjectId = propSubjectId ?? parseSubjectId(params.subjectId);
  const { dataVersion } = useApp();

  const packState = useSubjectPack(subjectId, {
    enabled: propPack === undefined && subjectId !== null,
  });
  const pack = propPack ?? packState.pack;

  const [searchQuery, setSearchQuery] = useState('');
  const [semesterFilter, setSemesterFilter] = useState<string>('ALL');
  const [sourceTypeFilter, setSourceTypeFilter] = useState<'ALL' | OriginalExamSourceType>('ALL');
  const [completenessFilter, setCompletenessFilter] = useState<'ALL' | ExamCompleteness>('ALL');
  const [answerKeyFilter, setAnswerKeyFilter] = useState<'ALL' | ExamAnswerKeyStatus>('ALL');
  const [groupMode, setGroupMode] = useState<GroupSortMode>('semester_desc');
  const [progressByQuestion, setProgressByQuestion] = useState<
    ReadonlyMap<string, QuestionProgressRecord>
  >(() => new Map());

  // Reset filters and progress immediately on subject switch to prevent cross-subject bleed.
  useEffect(() => {
    setSearchQuery('');
    setSemesterFilter('ALL');
    setSourceTypeFilter('ALL');
    setCompletenessFilter('ALL');
    setAnswerKeyFilter('ALL');
    setGroupMode('semester_desc');
    setProgressByQuestion(new Map());
  }, [subjectId]);

  // Load question progress from Dexie strictly for active subjectId (REG-003 stale guard).
  useEffect(() => {
    if (!subjectId) {
      setProgressByQuestion(new Map());
      return undefined;
    }
    let cancelled = false;
    void db.questionProgress
      .where('subjectId')
      .equals(subjectId)
      .toArray()
      .then((rows) => {
        if (cancelled) return;
        const next = new Map<string, QuestionProgressRecord>();
        for (const row of rows) {
          if (row.subjectId === subjectId) {
            next.set(row.questionId, row);
          }
        }
        setProgressByQuestion(next);
      })
      .catch(() => {
        if (!cancelled) {
          setProgressByQuestion(new Map());
        }
      });
    return () => {
      cancelled = true;
    };
  }, [subjectId, dataVersion]);

  const questionById = useMemo(() => {
    const map = new Map<string, Question>();
    if (!pack || !subjectId) return map;
    for (const q of pack.questions) {
      if (q.subjectId === subjectId) {
        map.set(q.id, q);
      }
    }
    return map;
  }, [pack, subjectId]);

  const materialById = useMemo(() => {
    const map = new Map<string, MaterialRecord>();
    if (!pack || !subjectId) return map;
    for (const mat of pack.materials) {
      if (mat.subjectId === subjectId) {
        map.set(mat.materialId, mat);
      }
    }
    return map;
  }, [pack, subjectId]);

  const examStatsList = useMemo<ExamComputedStats[]>(() => {
    if (!pack || !subjectId) return [];
    return pack.exams
      .filter((exam) => exam.subjectId === subjectId)
      .map((exam) => {
        let resolvedCount = 0;
        let verifiedCount = 0;
        let provisionalCount = 0;
        let conflictingCount = 0;
        let unverifiedCount = 0;
        let attemptedCount = 0;
        let verifiedCorrectCount = 0;

        for (const qid of exam.questionOrder) {
          const q = questionById.get(qid);
          if (q) {
            resolvedCount += 1;
            switch (q.verificationStatus) {
              case 'VERIFIED':
                verifiedCount += 1;
                break;
              case 'PROVISIONAL':
                provisionalCount += 1;
                break;
              case 'CONFLICTING':
                conflictingCount += 1;
                break;
              case 'UNVERIFIED':
                unverifiedCount += 1;
                break;
            }
          }
          const prog = progressByQuestion.get(qid);
          if (prog && prog.attemptCount > 0) {
            attemptedCount += 1;
            if (q?.verificationStatus === 'VERIFIED' && prog.lastVerdict === 'correct') {
              verifiedCorrectCount += 1;
            }
          }
        }

        const totalInOrder = exam.actualQuestionCount;
        const missingCount =
          exam.expectedQuestionCount !== undefined &&
          exam.expectedQuestionCount > totalInOrder
            ? exam.expectedQuestionCount - totalInOrder
            : null;
        const isIncomplete =
          exam.completeness !== 'COMPLETE' || (missingCount !== null && missingCount > 0);

        const material = materialById.get(exam.sourceMaterialId);
        const access = material ? resolveMaterialAccess(material) : null;

        return {
          exam,
          material,
          materialViewable: access ? access.viewable : false,
          materialLockReason: access && !access.viewable ? access.noteVi : undefined,
          totalInOrder,
          resolvedCount,
          verifiedCount,
          provisionalCount,
          conflictingCount,
          unverifiedCount,
          attemptedCount,
          verifiedCorrectCount,
          isIncomplete,
          missingCount,
        };
      });
  }, [pack, subjectId, questionById, materialById, progressByQuestion]);

  const semesterOptions = useMemo(() => {
    const unique = new Set<string>();
    for (const item of examStatsList) {
      unique.add(item.exam.semester);
    }
    return Array.from(unique).sort(compareSemestersDesc);
  }, [examStatsList]);

  const summaryKpis = useMemo(() => {
    const totalExams = examStatsList.length;
    const finalExams = examStatsList.filter(
      (i) => i.exam.sourceType === 'ORIGINAL_FINAL_EXAM',
    ).length;
    const completeExams = examStatsList.filter((i) => !i.isIncomplete).length;
    const uniqueQids = new Set<string>();
    const uniqueVerified = new Set<string>();
    const uniqueAttempted = new Set<string>();

    for (const item of examStatsList) {
      for (const qid of item.exam.questionOrder) {
        uniqueQids.add(qid);
        const q = questionById.get(qid);
        if (q?.verificationStatus === 'VERIFIED') {
          uniqueVerified.add(qid);
        }
        const prog = progressByQuestion.get(qid);
        if (prog && prog.attemptCount > 0) {
          uniqueAttempted.add(qid);
        }
      }
    }

    return {
      totalExams,
      finalExams,
      completeExams,
      uniqueQuestions: uniqueQids.size,
      uniqueVerified: uniqueVerified.size,
      uniqueAttempted: uniqueAttempted.size,
    };
  }, [examStatsList, questionById, progressByQuestion]);

  const filteredExams = useMemo(() => {
    const trimmed = searchQuery.trim();
    return examStatsList.filter((item) => {
      const { exam, material } = item;
      if (semesterFilter !== 'ALL' && exam.semester !== semesterFilter) {
        return false;
      }
      if (sourceTypeFilter !== 'ALL' && exam.sourceType !== sourceTypeFilter) {
        return false;
      }
      if (completenessFilter !== 'ALL' && exam.completeness !== completenessFilter) {
        return false;
      }
      if (answerKeyFilter !== 'ALL' && exam.answerKeyStatus !== answerKeyFilter) {
        return false;
      }
      if (trimmed.length > 0) {
        const haystack = [
          exam.title,
          exam.semester,
          exam.academicYear ?? '',
          exam.examCode ?? '',
          exam.gradingNote,
          exam.id,
          material?.displayTitle ?? '',
          material?.originalFilename ?? '',
        ].join(' ');
        if (!matchesVietnameseSearch(haystack, trimmed)) {
          return false;
        }
      }
      return true;
    });
  }, [
    examStatsList,
    semesterFilter,
    sourceTypeFilter,
    completenessFilter,
    answerKeyFilter,
    searchQuery,
  ]);

  const groupedExams = useMemo(() => {
    const sortByTypeThenTitle = (a: ExamComputedStats, b: ExamComputedStats) => {
      const typeDelta =
        EXAM_SOURCE_TYPE_META[a.exam.sourceType].order -
        EXAM_SOURCE_TYPE_META[b.exam.sourceType].order;
      if (typeDelta !== 0) return typeDelta;
      const semDelta = compareSemestersDesc(a.exam.semester, b.exam.semester);
      if (semDelta !== 0) return semDelta;
      return a.exam.title.localeCompare(b.exam.title, 'vi');
    };

    if (groupMode === 'question_count_desc') {
      const sorted = filteredExams.slice().sort((a, b) => {
        if (b.totalInOrder !== a.totalInOrder) return b.totalInOrder - a.totalInOrder;
        return sortByTypeThenTitle(a, b);
      });
      return sorted.length > 0
        ? [{ key: 'all', title: 'Sắp xếp theo số câu hỏi thực tế', items: sorted }]
        : [];
    }

    if (groupMode === 'source_type') {
      const order: OriginalExamSourceType[] = [
        'ORIGINAL_FINAL_EXAM',
        'SAMPLE_EXAM',
        'ORIGINAL_QUIZ',
      ];
      return order
        .map((typeKey) => {
          const items = filteredExams
            .filter((i) => i.exam.sourceType === typeKey)
            .sort((a, b) => {
              const semDelta = compareSemestersDesc(a.exam.semester, b.exam.semester);
              if (semDelta !== 0) return semDelta;
              return a.exam.title.localeCompare(b.exam.title, 'vi');
            });
          return {
            key: typeKey,
            title: EXAM_SOURCE_TYPE_META[typeKey].label,
            items,
          };
        })
        .filter((group) => group.items.length > 0);
    }

    const bySemester = new Map<string, ExamComputedStats[]>();
    for (const item of filteredExams) {
      const bucket = bySemester.get(item.exam.semester) ?? [];
      bucket.push(item);
      bySemester.set(item.exam.semester, bucket);
    }
    return Array.from(bySemester.entries())
      .sort(([semA], [semB]) => compareSemestersDesc(semA, semB))
      .map(([semester, items]) => ({
        key: semester,
        title: formatSemesterLabel(semester),
        items: items.slice().sort(sortByTypeThenTitle),
      }));
  }, [filteredExams, groupMode]);

  const hasActiveFilters =
    searchQuery.trim().length > 0 ||
    semesterFilter !== 'ALL' ||
    sourceTypeFilter !== 'ALL' ||
    completenessFilter !== 'ALL' ||
    answerKeyFilter !== 'ALL';

  const resetFilters = () => {
    setSearchQuery('');
    setSemesterFilter('ALL');
    setSourceTypeFilter('ALL');
    setCompletenessFilter('ALL');
    setAnswerKeyFilter('ALL');
  };

  if (!subjectId) {
    return <Navigate to={routes.home()} replace />;
  }

  const subjectMeta = SUBJECT_REGISTRY[subjectId];

  if (!propPack && packState.loading) {
    return (
      <div className="page-container ex-page">
        <LoadingSkeleton variant="heading" width="48%" label="Đang tải danh sách đề thi thật…" />
        <div className="ex-exam-grid">
          <LoadingSkeleton variant="card" lines={4} />
          <LoadingSkeleton variant="card" lines={4} />
          <LoadingSkeleton variant="card" lines={4} />
        </div>
      </div>
    );
  }

  if ((!propPack && packState.error) || !pack) {
    return (
      <div className="page-container ex-page">
        <EmptyState
          icon={<AlertTriangle size={28} />}
          title="Chưa thể tải danh sách đề thi thật"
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
          secondaryAction={
            <Link to={routes.subjectOverview(subjectId)} className="ex-btn">
              Về tổng quan môn
            </Link>
          }
        />
      </div>
    );
  }

  const returnToExams = routes.subjectExams(subjectId);

  return (
    <div className="page-container ex-page">
      <header className="ex-header">
        <div className="ex-header__main">
          <div className="ex-eyebrow">
            <SubjectBadge subjectId={subjectId} size="sm" />
            <span>Hệ thống đề thi gốc</span>
          </div>
          <h1 className="ex-title">Đề thi thật &amp; Quiz gốc</h1>
          <p className="ex-subtitle">
            Ôn tập trực tiếp trên đề thi cuối kỳ, đề mẫu và quiz LMS gốc của học phần{' '}
            <strong>
              {subjectMeta.courseCode} — {subjectMeta.nameVi}
            </strong>
            , giữ nguyên cấu trúc và đối chiếu trực tiếp trang PDF nguồn.
          </p>
        </div>
        <div className="ex-header__actions">
          <Link to={routes.subjectMock(subjectId)} className="ex-btn ex-btn--primary">
            <Timer size={16} aria-hidden="true" />
            Vào phòng thi thử
          </Link>
          <Link to={routes.subjectLibrary(subjectId)} className="ex-btn">
            <FileText size={16} aria-hidden="true" />
            Thư viện PDF gốc
          </Link>
        </div>
      </header>

      <div className="ex-banner ex-banner--info" role="note">
        <ShieldCheck size={18} className="ex-banner__icon" aria-hidden="true" />
        <div className="ex-banner__body">
          <span className="ex-banner__title">Nguyên tắc liêm chính học thuật</span>
          <span>
            Đề gốc giữ nguyên thứ tự và số câu; tuyệt đối không trộn câu tự biên soạn vào đề thật.
            Các đề chỉ khôi phục được một phần hoặc thiếu trang gốc luôn được gắn nhãn trung thực.
          </span>
        </div>
      </div>

      <section className="ex-kpi-strip" aria-label="Tổng quan đề thi gốc">
        <div className="ex-kpi">
          <span className="ex-kpi__label">Tổng số đề / bộ quiz</span>
          <span className="ex-kpi__value">{summaryKpis.totalExams}</span>
          <span className="ex-kpi__sub">
            {summaryKpis.finalExams} đề cuối kỳ · {summaryKpis.completeExams} đủ đề
          </span>
        </div>
        <div className="ex-kpi">
          <span className="ex-kpi__label">Tổng câu gốc (duy nhất)</span>
          <span className="ex-kpi__value">{summaryKpis.uniqueQuestions}</span>
          <span className="ex-kpi__sub">Không gồm câu tự biên soạn</span>
        </div>
        <div className="ex-kpi">
          <span className="ex-kpi__label">Câu đã xác minh đáp án</span>
          <span className="ex-kpi__value ex-kpi__value--success">
            {summaryKpis.uniqueVerified}
          </span>
          <span className="ex-kpi__sub">
            {summaryKpis.uniqueQuestions > 0
              ? `${formatPercent(summaryKpis.uniqueVerified, summaryKpis.uniqueQuestions)} trong các đề gốc`
              : 'Chưa có câu số hóa'}
          </span>
        </div>
        <div className="ex-kpi">
          <span className="ex-kpi__label">Tiến độ đã làm</span>
          <span className="ex-kpi__value ex-kpi__value--accent">
            {summaryKpis.uniqueAttempted}/{summaryKpis.uniqueQuestions}
          </span>
          <span className="ex-kpi__sub">
            {summaryKpis.uniqueQuestions > 0
              ? formatPercent(summaryKpis.uniqueAttempted, summaryKpis.uniqueQuestions)
              : '0%'}{' '}
            câu gốc đã thử
          </span>
        </div>
      </section>

      <section className="ex-filter-bar" aria-label="Bộ lọc đề thi gốc">
        <div className="ex-filter-grid">
          <label className="ex-field">
            <span className="ex-field__label">Tìm kiếm đề</span>
            <span className="ex-search-wrap">
              <Search size={15} className="ex-search-wrap__icon" aria-hidden="true" />
              <input
                type="search"
                className="ex-input"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Tên đề, mã đề, học kỳ, tên tệp…"
              />
            </span>
          </label>

          <label className="ex-field">
            <span className="ex-field__label">Học kỳ</span>
            <select
              className="ex-select"
              value={semesterFilter}
              onChange={(e) => setSemesterFilter(e.target.value)}
            >
              <option value="ALL">Tất cả học kỳ ({semesterOptions.length})</option>
              {semesterOptions.map((sem) => (
                <option key={sem} value={sem}>
                  {formatSemesterLabel(sem)}
                </option>
              ))}
            </select>
          </label>

          <label className="ex-field">
            <span className="ex-field__label">Loại đề</span>
            <select
              className="ex-select"
              value={sourceTypeFilter}
              onChange={(e) =>
                setSourceTypeFilter(e.target.value as 'ALL' | OriginalExamSourceType)
              }
            >
              <option value="ALL">Tất cả loại đề</option>
              <option value="ORIGINAL_FINAL_EXAM">Đề thi cuối kỳ gốc</option>
              <option value="SAMPLE_EXAM">Đề mẫu / tham khảo</option>
              <option value="ORIGINAL_QUIZ">Quiz LMS gốc</option>
            </select>
          </label>

          <label className="ex-field">
            <span className="ex-field__label">Độ đầy đủ</span>
            <select
              className="ex-select"
              value={completenessFilter}
              onChange={(e) =>
                setCompletenessFilter(e.target.value as 'ALL' | ExamCompleteness)
              }
            >
              <option value="ALL">Tất cả mức độ</option>
              <option value="COMPLETE">Đầy đủ (COMPLETE)</option>
              <option value="PARTIAL">Một phần (PARTIAL)</option>
              <option value="EXCERPT">Trích đoạn (EXCERPT)</option>
            </select>
          </label>

          <label className="ex-field">
            <span className="ex-field__label">Tình trạng đáp án</span>
            <select
              className="ex-select"
              value={answerKeyFilter}
              onChange={(e) =>
                setAnswerKeyFilter(e.target.value as 'ALL' | ExamAnswerKeyStatus)
              }
            >
              <option value="ALL">Tất cả trạng thái key</option>
              <option value="COMPLETE_OFFICIAL">Chính thức đầy đủ</option>
              <option value="PARTIAL_KEY">Đáp án một phần</option>
              <option value="COMMUNITY_KEY">Đáp án cộng đồng</option>
              <option value="MIXED">Hỗn hợp nhiều nguồn</option>
              <option value="NO_KEY">Chưa có đáp án</option>
            </select>
          </label>

          <label className="ex-field">
            <span className="ex-field__label">Sắp xếp / Nhóm</span>
            <select
              className="ex-select"
              value={groupMode}
              onChange={(e) => setGroupMode(e.target.value as GroupSortMode)}
            >
              <option value="semester_desc">Nhóm theo học kỳ (mới → cũ)</option>
              <option value="source_type">Nhóm theo loại đề</option>
              <option value="question_count_desc">Số câu (nhiều → ít)</option>
            </select>
          </label>
        </div>

        <div className="ex-filter-footer">
          <span>
            <Filter size={13} style={{ verticalAlign: '-2px', marginRight: '0.3rem' }} aria-hidden="true" />
            Đang hiển thị <strong className="ex-mono">{filteredExams.length}</strong> /{' '}
            <span className="ex-mono">{examStatsList.length}</span> đề thi gốc
          </span>
          {hasActiveFilters && (
            <button type="button" className="ex-btn ex-btn--sm ex-btn--ghost" onClick={resetFilters}>
              <RotateCcw size={13} aria-hidden="true" />
              Xóa bộ lọc
            </button>
          )}
        </div>
      </section>

      {examStatsList.length === 0 ? (
        <EmptyState
          icon={<BookOpen size={28} />}
          title="Chưa có đề thi gốc nào được số hóa cho môn này"
          description="Bạn có thể xem trực tiếp các tệp PDF gốc trong Thư viện học liệu hoặc luyện tập trong Ngân hàng câu hỏi."
          action={
            <Link to={routes.subjectLibrary(subjectId)} className="ex-btn ex-btn--primary">
              Mở thư viện học liệu
            </Link>
          }
          secondaryAction={
            <Link to={routes.subjectPractice(subjectId)} className="ex-btn">
              Luyện trắc nghiệm
            </Link>
          }
        />
      ) : groupedExams.length === 0 ? (
        <EmptyState
          icon={<Search size={26} />}
          title="Không có đề thi nào khớp bộ lọc"
          description="Hãy nới rộng bộ lọc học kỳ, độ đầy đủ, trạng thái đáp án hoặc xóa từ khóa tìm kiếm."
          action={
            <button type="button" className="ex-btn ex-btn--primary" onClick={resetFilters}>
              <RotateCcw size={15} aria-hidden="true" />
              Xóa toàn bộ bộ lọc
            </button>
          }
        />
      ) : (
        groupedExams.map((group) => (
          <section key={group.key} className="ex-group" aria-label={group.title}>
            <div className="ex-group__header">
              <h2 className="ex-group__title">{group.title}</h2>
              <span className="ex-group__count">{group.items.length} đề</span>
            </div>

            <div className="ex-exam-grid">
              {group.items.map((item) => {
                const { exam } = item;
                const typeMeta = EXAM_SOURCE_TYPE_META[exam.sourceType];
                const keyMeta = ANSWER_KEY_STATUS_META[exam.answerKeyStatus];
                const pdfHref = routes.subjectMaterial(subjectId, exam.sourceMaterialId, {
                  page: exam.pdfPageStart,
                  returnTo: returnToExams,
                  returnLabel: 'Danh sách đề thi thật',
                });
                const mockHref = `${routes.subjectMock(subjectId)}?exam=${encodeURIComponent(exam.id)}`;

                const progressPct =
                  item.totalInOrder > 0
                    ? Math.round((item.attemptedCount / item.totalInOrder) * 100)
                    : 0;

                const denom = Math.max(1, item.resolvedCount);
                const vPct = (item.verifiedCount / denom) * 100;
                const pPct = (item.provisionalCount / denom) * 100;
                const cPct = (item.conflictingCount / denom) * 100;
                const uPct = (item.unverifiedCount / denom) * 100;

                return (
                  <article
                    key={exam.id}
                    className={`ex-exam-card${item.isIncomplete ? ' ex-exam-card--partial' : ''}`}
                  >
                    <div className="ex-exam-card__badges">
                      <span className={`ex-badge ex-badge--${typeMeta.tone}`}>
                        {typeMeta.shortLabel}
                      </span>
                      <CompletenessBadge value={exam.completeness} size="sm" />
                      <span
                        className={`ex-badge ex-badge--${keyMeta.tone}`}
                        title={keyMeta.description}
                      >
                        {keyMeta.shortLabel}
                      </span>
                      {exam.examCode && (
                        <span className="ex-badge ex-badge--mono">Mã {exam.examCode}</span>
                      )}
                    </div>

                    <h3 className="ex-exam-card__title">
                      <Link to={routes.subjectExam(subjectId, exam.id)}>{exam.title}</Link>
                    </h3>

                    <div className="ex-exam-card__meta">
                      <span className="ex-exam-card__meta-item">
                        <Calendar size={13} aria-hidden="true" />
                        {formatSemesterLabel(exam.semester)}
                        {exam.academicYear ? ` (${exam.academicYear})` : ''}
                      </span>

                      <span className="ex-exam-card__meta-item ex-mono">
                        <BookOpen size={13} aria-hidden="true" />
                        {exam.expectedQuestionCount !== undefined ? (
                          <>
                            <strong>{exam.actualQuestionCount}</strong> /{' '}
                            {exam.expectedQuestionCount} câu
                          </>
                        ) : (
                          <>
                            <strong>{exam.actualQuestionCount}</strong> câu
                          </>
                        )}
                      </span>

                      {exam.durationMinutes !== undefined && (
                        <span className="ex-exam-card__meta-item">
                          <Clock size={13} aria-hidden="true" />
                          {exam.durationMinutes} phút
                          {exam.durationIsEstimated ? ' (ước tính)' : ''}
                        </span>
                      )}

                      {exam.pdfPageStart !== undefined && (
                        <span className="ex-exam-card__meta-item ex-mono">
                          PDF tr. {exam.pdfPageStart}
                          {exam.pdfPageEnd && exam.pdfPageEnd > exam.pdfPageStart
                            ? `–${exam.pdfPageEnd}`
                            : ''}
                        </span>
                      )}
                    </div>

                    {item.isIncomplete && (
                      <div className="ex-exam-card__partial-note">
                        <AlertTriangle
                          size={12}
                          style={{ verticalAlign: '-1px', marginRight: '0.3rem' }}
                          aria-hidden="true"
                        />
                        {item.missingCount !== null && item.missingCount > 0 ? (
                          <>
                            Đề chưa đầy đủ: hiện có <strong>{exam.actualQuestionCount}</strong>/
                            <strong>{exam.expectedQuestionCount}</strong> câu (thiếu{' '}
                            {item.missingCount} câu do nguồn gốc không đầy đủ/bị mờ).
                          </>
                        ) : exam.completeness === 'EXCERPT' ? (
                          'Bản trích đoạn — chỉ chứa một số câu trích từ đề gốc, không phải trọn bộ đề.'
                        ) : (
                          'Đề khôi phục một phần — không đủ toàn bộ số câu của đề gốc.'
                        )}
                      </div>
                    )}

                    <div className="ex-progress">
                      <div className="ex-progress__row">
                        <span>
                          Xác minh đáp án:{' '}
                          <strong className="ex-mono">
                            {item.verifiedCount}/{item.totalInOrder}
                          </strong>{' '}
                          VERIFIED
                        </span>
                        <span className="ex-mono">
                          {formatPercent(item.verifiedCount, item.totalInOrder)}
                        </span>
                      </div>
                      <div
                        className="ex-progress__track"
                        role="img"
                        aria-label={`Phân bố xác minh: ${item.verifiedCount} xác minh, ${item.provisionalCount} tạm tính, ${item.conflictingCount} mâu thuẫn, ${item.unverifiedCount} chưa xác minh`}
                      >
                        {item.verifiedCount > 0 && (
                          <span
                            className="ex-progress__fill ex-progress__fill--verified"
                            style={{ width: `${vPct}%` }}
                          />
                        )}
                        {item.provisionalCount > 0 && (
                          <span
                            className="ex-progress__fill ex-progress__fill--provisional"
                            style={{ width: `${pPct}%` }}
                          />
                        )}
                        {item.conflictingCount > 0 && (
                          <span
                            className="ex-progress__fill ex-progress__fill--conflicting"
                            style={{ width: `${cPct}%` }}
                          />
                        )}
                        {item.unverifiedCount > 0 && (
                          <span
                            className="ex-progress__fill ex-progress__fill--unverified"
                            style={{ width: `${uPct}%` }}
                          />
                        )}
                      </div>
                      <div className="ex-exam-card__verify-legend">
                        <span>
                          <span className="ex-dot ex-dot--verified" />
                          Xác minh: {item.verifiedCount}
                        </span>
                        {item.provisionalCount > 0 && (
                          <span>
                            <span className="ex-dot ex-dot--provisional" />
                            Tạm tính: {item.provisionalCount}
                          </span>
                        )}
                        {item.conflictingCount > 0 && (
                          <span>
                            <span className="ex-dot ex-dot--conflicting" />
                            Mâu thuẫn: {item.conflictingCount}
                          </span>
                        )}
                        {item.unverifiedCount > 0 && (
                          <span>
                            <span className="ex-dot ex-dot--unverified" />
                            Chưa XM: {item.unverifiedCount}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="ex-progress">
                      <div className="ex-progress__row">
                        <span>
                          Tiến độ đã làm:{' '}
                          <strong className="ex-mono">
                            {item.attemptedCount}/{item.totalInOrder}
                          </strong>{' '}
                          câu
                          {item.verifiedCorrectCount > 0
                            ? ` (${item.verifiedCorrectCount} đúng)`
                            : ''}
                        </span>
                        <span className="ex-mono">{progressPct}%</span>
                      </div>
                      <div
                        className="ex-progress__track"
                        role="progressbar"
                        aria-valuenow={progressPct}
                        aria-valuemin={0}
                        aria-valuemax={100}
                        aria-label={`Đã làm ${item.attemptedCount} trên ${item.totalInOrder} câu`}
                      >
                        <span
                          className="ex-progress__fill"
                          style={{ width: `${progressPct}%` }}
                        />
                      </div>
                    </div>

                    <p className="ex-exam-card__note">{exam.gradingNote}</p>

                    <div className="ex-exam-card__actions">
                      <Link
                        to={routes.subjectExam(subjectId, exam.id)}
                        className="ex-btn ex-btn--primary ex-btn--sm"
                      >
                        Mở đề gốc
                        <ArrowRight size={14} aria-hidden="true" />
                      </Link>

                      <Link
                        to={pdfHref}
                        className="ex-btn ex-btn--sm"
                        title={
                          item.materialLockReason ??
                          `Mở PDF gốc${exam.pdfPageStart ? ` tại trang ${exam.pdfPageStart}` : ''}`
                        }
                      >
                        {item.materialViewable ? (
                          <FileText size={14} aria-hidden="true" />
                        ) : (
                          <Lock size={14} aria-hidden="true" />
                        )}
                        Xem PDF gốc
                      </Link>

                      {exam.actualQuestionCount > 0 ? (
                        <Link to={mockHref} className="ex-btn ex-btn--tint ex-btn--sm">
                          <Timer size={14} aria-hidden="true" />
                          Thi thử theo đề này
                        </Link>
                      ) : (
                        <button
                          type="button"
                          className="ex-btn ex-btn--sm"
                          disabled
                          title="Đề chưa có câu hỏi số hóa để tạo bài thi thử"
                        >
                          <Timer size={14} aria-hidden="true" />
                          Thi thử theo đề này
                        </button>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          </section>
        ))
      )}
    </div>
  );
}
