import { useEffect, useMemo, useState } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  ChevronDown,
  ChevronUp,
  FileText,
  Lock,
  RotateCcw,
  Search,
  SlidersHorizontal,
  Timer,
} from 'lucide-react';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { SectionTabs } from '@/components/SectionTabs';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { getEffectiveExamCompleteness, resolveMaterialAccess } from '@/core/engine';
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
import {
  VERIFICATION_LABELS,
  sanitizeStudentText,
  stripSubjectPrefix,
} from '@/core/utils/studentText';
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

function cleanExamTitle(title: string, subjectId: SubjectId): string {
  return stripSubjectPrefix(sanitizeStudentText(title), subjectId);
}

function cleanExamCopy(raw: string): string {
  const base = sanitizeStudentText(raw);
  if (!base) return '';
  return base
    .replace(/`([^`]+)`/g, '$1')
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
  const [filtersOpen, setFiltersOpen] = useState(false);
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
    setFiltersOpen(false);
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
        const effectiveCompleteness = getEffectiveExamCompleteness(exam);
        const isIncomplete = effectiveCompleteness !== 'COMPLETE';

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
      if (
        completenessFilter !== 'ALL' &&
        getEffectiveExamCompleteness(exam) !== completenessFilter
      ) {
        return false;
      }
      if (answerKeyFilter !== 'ALL' && exam.answerKeyStatus !== answerKeyFilter) {
        return false;
      }
      if (trimmed.length > 0) {
        const haystack = [
          exam.title,
          subjectId ? cleanExamTitle(exam.title, subjectId) : exam.title,
          exam.semester,
          formatSemesterLabel(exam.semester),
          exam.academicYear ?? '',
          exam.examCode ?? '',
          cleanExamCopy(exam.gradingNote),
          material?.displayTitle ?? '',
        ].join(' ');
        if (!matchesVietnameseSearch(haystack, trimmed)) {
          return false;
        }
      }
      return true;
    });
  }, [
    examStatsList,
    subjectId,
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
      .map(([semester, items]) => {
        const years = Array.from(
          new Set(items.map((item) => item.exam.academicYear?.trim()).filter(Boolean)),
        );
        const semLabel = formatSemesterLabel(semester);
        const title = years.length === 1 ? `${semLabel} · ${years[0]}` : semLabel;
        return {
          key: semester,
          title,
          items: items.slice().sort(sortByTypeThenTitle),
        };
      });
  }, [filteredExams, groupMode]);

  const activeSecondaryFilterCount =
    (semesterFilter !== 'ALL' ? 1 : 0) +
    (sourceTypeFilter !== 'ALL' ? 1 : 0) +
    (completenessFilter !== 'ALL' ? 1 : 0) +
    (answerKeyFilter !== 'ALL' ? 1 : 0);

  const hasActiveFilters = searchQuery.trim().length > 0 || activeSecondaryFilterCount > 0;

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

  const sectionTabs = [
    {
      id: 'exams',
      label: 'Đề thi gốc',
      to: routes.subjectExams(subjectId),
      active: true,
    },
    {
      id: 'mock',
      label: 'Thi thử',
      to: routes.subjectMock(subjectId),
      active: false,
    },
  ] as const;

  if (!propPack && packState.loading) {
    return (
      <div className="page-container ex-page">
        <SectionTabs ariaLabel="Đề thi và thi thử" items={sectionTabs} />
        <LoadingSkeleton variant="heading" width="48%" label="Đang tải danh sách đề thi gốc…" />
        <div className="ex-exam-grid" data-count={2}>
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
      <SectionTabs ariaLabel="Đề thi và thi thử" items={sectionTabs} />

      <header className="ex-header ex-header--compact ex-header--with-summary">
        <div className="ex-header__main">
          <h1 className="ex-title">Đề thi gốc</h1>
          <p className="ex-subtitle">
            Giữ nguyên thứ tự đề thi cuối kỳ, đề mẫu và quiz LMS gốc; không trộn câu tự biên soạn
            và gắn nhãn rõ khi tài liệu gốc thiếu câu.
          </p>
        </div>
        <div className="ex-header__actions">
          <Link to={routes.subjectLibrary(subjectId)} className="ex-btn ex-btn--sm">
            <FileText size={14} aria-hidden="true" />
            Thư viện PDF gốc
          </Link>
        </div>
      </header>

      <p className="ex-summary-line" aria-label="Tổng quan đề thi gốc">
        <span>
          <strong className="ex-mono">{summaryKpis.totalExams}</strong> đề
          {summaryKpis.finalExams > 0 ? ` (${summaryKpis.finalExams} cuối kỳ)` : ''}
        </span>
        <span className="ex-summary-line__sep" aria-hidden="true">·</span>
        <span>
          <strong className="ex-mono">{summaryKpis.uniqueQuestions}</strong> câu gốc
        </span>
        <span className="ex-summary-line__sep" aria-hidden="true">·</span>
        <span>
          <strong className="ex-mono">{summaryKpis.uniqueVerified}</strong>{' '}
          {VERIFICATION_LABELS.VERIFIED.toLowerCase()}
          {summaryKpis.uniqueQuestions > 0
            ? ` (${formatPercent(summaryKpis.uniqueVerified, summaryKpis.uniqueQuestions)})`
            : ''}
        </span>
        <span className="ex-summary-line__sep" aria-hidden="true">·</span>
        <span>
          Đã làm{' '}
          <strong className="ex-mono">
            {summaryKpis.uniqueAttempted}/{summaryKpis.uniqueQuestions}
          </strong>
        </span>
      </p>

      <section className="ex-filter-bar ex-filter-bar--compact" aria-label="Tìm kiếm và lọc đề thi gốc">
        <div className="ex-filter-row">
          <span className="ex-search-wrap ex-filter-row__search">
            <Search size={15} className="ex-search-wrap__icon" aria-hidden="true" />
            <input
              type="search"
              className="ex-input"
              aria-label="Tìm theo kỳ thi hoặc tên đề"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Tìm theo kỳ thi hoặc tên đề…"
            />
          </span>

          <select
            className="ex-select ex-filter-row__sort"
            aria-label="Sắp xếp và nhóm đề thi"
            value={groupMode}
            onChange={(e) => setGroupMode(e.target.value as GroupSortMode)}
          >
            <option value="semester_desc">Theo học kỳ (mới nhất)</option>
            <option value="source_type">Theo loại đề</option>
            <option value="question_count_desc">Số câu (nhiều nhất)</option>
          </select>

          <button
            type="button"
            className={`ex-btn ex-filter-toggle${filtersOpen || activeSecondaryFilterCount > 0 ? ' ex-btn--tint' : ''}`}
            aria-expanded={filtersOpen}
            aria-controls="ex-exam-secondary-filters"
            onClick={() => setFiltersOpen((open) => !open)}
          >
            <SlidersHorizontal size={15} aria-hidden="true" />
            <span>Bộ lọc</span>
            {activeSecondaryFilterCount > 0 && (
              <span className="ex-filter-toggle__count">{activeSecondaryFilterCount}</span>
            )}
            {filtersOpen ? (
              <ChevronUp size={14} aria-hidden="true" />
            ) : (
              <ChevronDown size={14} aria-hidden="true" />
            )}
          </button>
        </div>

        {filtersOpen && (
          <div id="ex-exam-secondary-filters" className="ex-filter-drawer-grid">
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
                <option value="COMPLETE">Đầy đủ</option>
                <option value="PARTIAL">Một phần</option>
                <option value="EXCERPT">Trích đoạn</option>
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
                <option value="ALL">Tất cả trạng thái</option>
                <option value="COMPLETE_OFFICIAL">Đáp án chính thức đầy đủ</option>
                <option value="PARTIAL_KEY">Đáp án một phần</option>
                <option value="COMMUNITY_KEY">Đáp án tham khảo</option>
                <option value="MIXED">Nhiều nguồn đáp án</option>
                <option value="NO_KEY">{VERIFICATION_LABELS.UNVERIFIED}</option>
              </select>
            </label>
          </div>
        )}

        {(hasActiveFilters || filtersOpen) && (
          <div className="ex-filter-footer">
            <span>
              Hiển thị <strong className="ex-mono">{filteredExams.length}</strong> /{' '}
              <span className="ex-mono">{examStatsList.length}</span> đề thi gốc
            </span>
            {hasActiveFilters && (
              <button type="button" className="ex-btn ex-btn--sm ex-btn--ghost" onClick={resetFilters}>
                <RotateCcw size={13} aria-hidden="true" />
                Xóa bộ lọc
              </button>
            )}
          </div>
        )}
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

            <div className="ex-exam-grid" data-count={Math.min(group.items.length, 3)}>
              {group.items.map((item) => {
                const { exam } = item;
                const displayTitle = cleanExamTitle(exam.title, subjectId);
                const typeMeta = EXAM_SOURCE_TYPE_META[exam.sourceType];
                const pdfHref = routes.subjectMaterial(subjectId, exam.sourceMaterialId, {
                  page: exam.pdfPageStart,
                  returnTo: returnToExams,
                  returnLabel: 'Đề thi gốc',
                });
                const mockHref = `${routes.subjectMock(subjectId)}?exam=${encodeURIComponent(exam.id)}`;

                const progressPct =
                  item.totalInOrder > 0
                    ? Math.round((item.attemptedCount / item.totalInOrder) * 100)
                    : 0;

                const partialCue = item.isIncomplete
                  ? item.missingCount !== null && item.missingCount > 0
                    ? `Thiếu ${item.missingCount} câu`
                    : exam.completeness === 'EXCERPT'
                      ? 'Trích đoạn'
                      : 'Một phần'
                  : null;

                return (
                  <article key={exam.id} className="ex-exam-card">
                    <h3 className="ex-exam-card__title">
                      <Link to={routes.subjectExam(subjectId, exam.id)}>{displayTitle}</Link>
                    </h3>

                    <div className="ex-exam-card__meta">
                      <span>{typeMeta.shortLabel}</span>
                      <span>{formatSemesterLabel(exam.semester)}</span>
                      {exam.examCode && <span className="ex-mono">Mã {exam.examCode}</span>}
                      <span className="ex-mono">
                        {exam.expectedQuestionCount !== undefined
                          ? `${exam.actualQuestionCount}/${exam.expectedQuestionCount} câu`
                          : `${exam.actualQuestionCount} câu`}
                      </span>
                      {exam.durationMinutes !== undefined && (
                        <span>
                          {exam.durationMinutes} phút
                          {exam.durationIsEstimated ? ' (ước tính)' : ''}
                        </span>
                      )}
                      <span>
                        {item.verifiedCount > 0 ? (
                          <>
                            <span className="ex-mono">
                              {item.verifiedCount}/{item.totalInOrder}
                            </span>{' '}
                            {VERIFICATION_LABELS.VERIFIED.toLowerCase()}
                          </>
                        ) : (
                          VERIFICATION_LABELS.UNVERIFIED
                        )}
                      </span>
                      {partialCue && <span className="ex-exam-card__partial-cue">{partialCue}</span>}
                    </div>

                    {item.attemptedCount > 0 && (
                      <div className="ex-progress ex-progress--quiet">
                        <div className="ex-progress__row">
                          <span>
                            Đã làm{' '}
                            <span className="ex-mono">
                              {item.attemptedCount}/{item.totalInOrder}
                            </span>
                            {item.verifiedCorrectCount > 0
                              ? ` · ${item.verifiedCorrectCount} đúng`
                              : ''}
                          </span>
                          <span className="ex-mono">{progressPct}%</span>
                        </div>
                        <div
                          className="ex-progress__track ex-progress__track--thin"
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
                    )}

                    <div className="ex-exam-card__actions">
                      <Link
                        to={routes.subjectExam(subjectId, exam.id)}
                        className="ex-btn ex-btn--tint ex-btn--sm"
                      >
                        Mở đề gốc
                        <ArrowRight size={14} aria-hidden="true" />
                      </Link>

                      <Link
                        to={pdfHref}
                        className="ex-btn ex-btn--ghost ex-btn--sm"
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
                        <Link to={mockHref} className="ex-btn ex-btn--ghost ex-btn--sm">
                          <Timer size={14} aria-hidden="true" />
                          Thi thử
                        </Link>
                      ) : (
                        <button
                          type="button"
                          className="ex-btn ex-btn--ghost ex-btn--sm"
                          disabled
                          title="Đề chưa có câu hỏi số hóa để tạo bài thi thử"
                        >
                          <Timer size={14} aria-hidden="true" />
                          Thi thử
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
