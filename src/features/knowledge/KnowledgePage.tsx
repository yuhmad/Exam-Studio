import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom';
import { liveQuery } from 'dexie';
import {
  AlertCircle,
  BookOpen,
  Calculator,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Circle,
  ClipboardCheck,
  Clock,
  HelpCircle,
  Image as ImageIcon,
  RefreshCw,
  Search,
  Sigma,
  X,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { MathText } from '@/components/MathText';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import { SubjectBadge } from '@/components/SubjectBadge';
import { resolveMaterialAccess } from '@/core/engine/packLoader';
import {
  SUBJECT_REGISTRY,
  type ExamPriority,
  type Lesson,
  type LessonDefinition,
  type LessonProgressRecord,
  type MaterialRecord,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import { formatPercent } from '@/core/utils/format';
import { matchesVietnameseSearch } from '@/core/utils/vietnamese';
import { db } from '@/storage/db';
import '@/features/study.css';

export interface KnowledgePageProps {
  subjectId?: SubjectId;
  pack?: SubjectPack;
}

type CompletionFilter = 'ALL' | 'UNREAD' | 'COMPLETED';

interface ProgressState {
  readonly subjectId: SubjectId;
  readonly records: LessonProgressRecord[];
}

const PRIORITY_META: Record<ExamPriority, { label: string; className: string }> = {
  CORE: { label: 'Trọng tâm', className: 'study-tag study-tag--warning' },
  IMPORTANT: { label: 'Quan trọng', className: 'study-tag study-tag--accent' },
  SUPPORTING: { label: 'Bổ trợ', className: 'study-tag' },
};

function findMatchingDefinitions(
  lesson: Lesson,
  query: string,
): LessonDefinition[] {
  const trimmed = query.trim();
  if (!trimmed) return [];
  return lesson.definitions.filter((def) =>
    matchesVietnameseSearch(
      `${def.term} ${def.symbol ?? ''} ${def.definition} ${def.note ?? ''}`,
      trimmed,
    ),
  );
}

function lessonMatchesQuery(lesson: Lesson, query: string): boolean {
  const trimmed = query.trim();
  if (!trimmed) return true;
  const parts = [
    lesson.title,
    lesson.summary,
    ...lesson.objectives,
    ...lesson.keyPoints,
    ...lesson.definitions.map(
      (d) => `${d.term} ${d.symbol ?? ''} ${d.definition} ${d.note ?? ''}`,
    ),
    ...lesson.formulas.map((f) => `${f.name} ${f.note ?? ''}`),
  ];
  return matchesVietnameseSearch(parts.join(' '), trimmed);
}

export function KnowledgePage({
  subjectId: subjectIdProp,
  pack: packProp,
}: KnowledgePageProps = {}) {
  const params = useParams<{ subjectId: string }>();
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const subjectId = subjectIdProp ?? parseSubjectId(params.subjectId);
  const { dataVersion } = useApp();

  const useExternalPack = Boolean(
    packProp && subjectId && packProp.manifest.subjectId === subjectId,
  );
  const packState = useSubjectPack(subjectId, { enabled: !useExternalPack });
  const pack = useExternalPack ? (packProp ?? null) : packState.pack;
  const loading = useExternalPack ? false : packState.loading;
  const error = useExternalPack ? null : packState.error;

  const urlChapter = searchParams.get('chapter')?.trim() ?? '';

  const [searchQuery, setSearchQuery] = useState('');
  const [chapterFilter, setChapterFilter] = useState<string>(urlChapter);
  const [completionFilter, setCompletionFilter] = useState<CompletionFilter>('ALL');
  const [collapsedChapters, setCollapsedChapters] = useState<Record<string, boolean>>({});
  const [progressState, setProgressState] = useState<ProgressState | null>(() =>
    subjectId ? { subjectId, records: [] } : null,
  );
  const reqIdRef = useRef(0);

  // Strict subject isolation: reset all filter/accordion state ONLY when switching subject
  useEffect(() => {
    setSearchQuery('');
    setCompletionFilter('ALL');
    setCollapsedChapters({});
  }, [subjectId]);

  // Keep chapter dropdown synchronized with URL ?chapter= without wiping active search
  useEffect(() => {
    setChapterFilter(urlChapter);
  }, [subjectId, urlChapter]);

  // Live Dexie lessonProgress query scoped strictly to subjectId
  useEffect(() => {
    reqIdRef.current += 1;
    const reqId = reqIdRef.current;

    if (!subjectId) {
      setProgressState(null);
      return undefined;
    }

    setProgressState({ subjectId, records: [] });
    let cancelled = false;

    const sub = liveQuery(() =>
      db.lessonProgress.where('subjectId').equals(subjectId).toArray(),
    ).subscribe({
      next: (records) => {
        if (cancelled || reqIdRef.current !== reqId) return;
        setProgressState({ subjectId, records });
      },
      error: () => {
        if (cancelled || reqIdRef.current !== reqId) return;
        setProgressState({ subjectId, records: [] });
      },
    });

    return () => {
      cancelled = true;
      sub.unsubscribe();
    };
  }, [subjectId, dataVersion]);

  const completedLessonIds = useMemo(() => {
    const set = new Set<string>();
    if (!subjectId || !progressState || progressState.subjectId !== subjectId) {
      return set;
    }
    for (const rec of progressState.records) {
      if (rec.completedAt !== undefined) {
        set.add(rec.lessonId);
      }
    }
    return set;
  }, [progressState, subjectId]);

  const materialMap = useMemo(() => {
    const map = new Map<string, MaterialRecord>();
    if (!pack) return map;
    for (const m of pack.materials) {
      map.set(m.materialId, m);
    }
    return map;
  }, [pack]);

  const sortedChapters = useMemo(() => {
    if (!pack || !subjectId) return [];
    return pack.chapters
      .filter((ch) => ch.subjectId === subjectId)
      .slice()
      .sort((a, b) => a.order - b.order);
  }, [pack, subjectId]);

  const activeChapterFilter = useMemo(() => {
    if (!chapterFilter) return '';
    return sortedChapters.some((ch) => ch.id === chapterFilter) ? chapterFilter : '';
  }, [chapterFilter, sortedChapters]);

  const lessonsByChapterAndTopic = useMemo(() => {
    const map = new Map<string, Lesson[]>();
    const orphanByChapter = new Map<string, Lesson[]>();
    if (!pack || !subjectId) return { byTopic: map, orphanByChapter };

    const validTopics = new Set(
      sortedChapters.flatMap((ch) => ch.topics.map((t) => t.id)),
    );

    const subjectLessons = pack.lessons
      .filter((l) => l.subjectId === subjectId)
      .slice()
      .sort((a, b) => a.order - b.order);

    for (const lesson of subjectLessons) {
      if (validTopics.has(lesson.topicId)) {
        const list = map.get(lesson.topicId) ?? [];
        list.push(lesson);
        map.set(lesson.topicId, list);
      } else {
        const list = orphanByChapter.get(lesson.chapterId) ?? [];
        list.push(lesson);
        orphanByChapter.set(lesson.chapterId, list);
      }
    }
    return { byTopic: map, orphanByChapter };
  }, [pack, sortedChapters, subjectId]);

  const handleSelectChapter = useCallback(
    (nextChapterId: string) => {
      setChapterFilter(nextChapterId);
      const next = new URLSearchParams(searchParams);
      if (nextChapterId) {
        next.set('chapter', nextChapterId);
      } else {
        next.delete('chapter');
      }
      setSearchParams(next, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  const handleResetFilters = useCallback(() => {
    setSearchQuery('');
    setCompletionFilter('ALL');
    handleSelectChapter('');
  }, [handleSelectChapter]);

  const toggleChapter = useCallback((chapterId: string) => {
    setCollapsedChapters((prev) => ({
      ...prev,
      [chapterId]: !(prev[chapterId] ?? false),
    }));
  }, []);

  const setAllCollapsed = useCallback(
    (collapsed: boolean) => {
      const next: Record<string, boolean> = {};
      for (const ch of sortedChapters) {
        next[ch.id] = collapsed;
      }
      setCollapsedChapters(next);
    },
    [sortedChapters],
  );

  const filteredChapters = useMemo(() => {
    const q = searchQuery.trim();
    const out: Array<{
      chapter: (typeof sortedChapters)[number];
      totalChapterLessons: number;
      completedChapterLessons: number;
      matchedLessonsCount: number;
      topics: Array<{
        topic: (typeof sortedChapters)[number]['topics'][number];
        lessons: Array<{ lesson: Lesson; matchedDefs: LessonDefinition[] }>;
      }>;
      orphanLessons: Array<{ lesson: Lesson; matchedDefs: LessonDefinition[] }>;
    }> = [];

    for (const ch of sortedChapters) {
      if (activeChapterFilter && ch.id !== activeChapterFilter) continue;

      const sortedTopics = ch.topics.slice().sort((a, b) => a.order - b.order);
      const allChapterLessons: Lesson[] = [
        ...sortedTopics.flatMap((t) => lessonsByChapterAndTopic.byTopic.get(t.id) ?? []),
        ...(lessonsByChapterAndTopic.orphanByChapter.get(ch.id) ?? []),
      ];
      const completedChapterLessons = allChapterLessons.filter((l) =>
        completedLessonIds.has(l.id),
      ).length;

      const chapterTextMatch =
        q.length > 0 && matchesVietnameseSearch(`${ch.title} ${ch.summary}`, q);

      const filterLesson = (lesson: Lesson, topicMatched: boolean) => {
        const isCompleted = completedLessonIds.has(lesson.id);
        if (completionFilter === 'COMPLETED' && !isCompleted) return null;
        if (completionFilter === 'UNREAD' && isCompleted) return null;

        if (!q) {
          return { lesson, matchedDefs: [] as LessonDefinition[] };
        }
        const matchedDefs = findMatchingDefinitions(lesson, q);
        if (
          chapterTextMatch ||
          topicMatched ||
          matchedDefs.length > 0 ||
          lessonMatchesQuery(lesson, q)
        ) {
          return { lesson, matchedDefs };
        }
        return null;
      };

      const topicsOut = sortedTopics
        .map((topic) => {
          const topicMatched =
            q.length > 0 &&
            matchesVietnameseSearch(
              `${topic.title} ${topic.summary} ${topic.keywords.join(' ')}`,
              q,
            );
          const rawLessons = lessonsByChapterAndTopic.byTopic.get(topic.id) ?? [];
          const filtered = rawLessons
            .map((l) => filterLesson(l, topicMatched))
            .filter((item): item is NonNullable<typeof item> => item !== null);
          return { topic, lessons: filtered };
        })
        .filter((entry) => entry.lessons.length > 0 || (!q && completionFilter === 'ALL'));

      const orphanFiltered = (lessonsByChapterAndTopic.orphanByChapter.get(ch.id) ?? [])
        .map((l) => filterLesson(l, false))
        .filter((item): item is NonNullable<typeof item> => item !== null);

      const matchedLessonsCount =
        topicsOut.reduce((sum, t) => sum + t.lessons.length, 0) + orphanFiltered.length;

      if (matchedLessonsCount > 0 || (!q && completionFilter === 'ALL')) {
        out.push({
          chapter: ch,
          totalChapterLessons: allChapterLessons.length,
          completedChapterLessons,
          matchedLessonsCount,
          topics: topicsOut,
          orphanLessons: orphanFiltered,
        });
      }
    }
    return out;
  }, [
    activeChapterFilter,
    completedLessonIds,
    completionFilter,
    lessonsByChapterAndTopic,
    searchQuery,
    sortedChapters,
  ]);

  const totalLessons = pack
    ? pack.lessons.filter((l) => l.subjectId === subjectId).length
    : 0;
  const totalCompleted = pack
    ? pack.lessons.filter(
        (l) => l.subjectId === subjectId && completedLessonIds.has(l.id),
      ).length
    : 0;
  const totalMatchedLessons = filteredChapters.reduce(
    (sum, item) => sum + item.matchedLessonsCount,
    0,
  );
  const totalDefinitions = useMemo(
    () =>
      pack && subjectId
        ? pack.lessons
            .filter((l) => l.subjectId === subjectId)
            .reduce((sum, l) => sum + l.definitions.length, 0)
        : 0,
    [pack, subjectId],
  );

  const hasActiveFilter =
    searchQuery.trim().length > 0 ||
    activeChapterFilter.length > 0 ||
    completionFilter !== 'ALL';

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
        <LoadingSkeleton variant="card" lines={3} label={`Đang tải kiến thức ${meta.courseCode}…`} />
        <LoadingSkeleton variant="card" lines={4} />
        <LoadingSkeleton variant="card" lines={4} />
      </div>
    );
  }

  if (error || !pack) {
    return (
      <div className="study-page">
        <EmptyState
          icon={<AlertCircle size={28} />}
          title={`Không thể tải thư viện kiến thức ${meta.courseCode}`}
          description={error ?? 'Gói dữ liệu môn học chưa sẵn sàng.'}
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

  const completionPct =
    totalLessons > 0 ? Math.round((totalCompleted / totalLessons) * 100) : 0;

  return (
    <div className="study-page" data-testid="knowledge-page">
      {/* Header */}
      <header className="study-page-header">
        <div className="study-page-header__row">
          <div className="study-page-header__title-group">
            <div className="study-pills">
              <SubjectBadge subjectId={subjectId} variant="short" size="sm" active />
              <span className="study-tag study-tabular">
                {sortedChapters.length} chương · {totalLessons} bài · {totalDefinitions} định nghĩa
              </span>
            </div>
            <h1>Kiến thức &amp; Bài học lý thuyết</h1>
            <p className="study-section-subtitle">
              Hệ thống bài giảng cô đọng theo đề cương cuối kỳ, kèm công thức KaTeX, ví dụ tính toán
              từng bước, sơ đồ zoomable và trích dẫn đúng trang PDF gốc.
            </p>
          </div>
          <div className="study-page-header__actions">
            <Link to={routes.subjectCheatsheet(subjectId)} className="study-btn">
              Cheat Sheet
            </Link>
            <Link to={routes.subjectFlashcards(subjectId)} className="study-btn study-btn--tint">
              Flashcard
            </Link>
          </div>
        </div>

        {/* Completion Progress Strip */}
        <div
          className="study-filter-bar__row"
          style={{ marginTop: 'var(--space-2)', justifyContent: 'space-between' }}
        >
          <span className="study-field__label study-tabular">
            Đã hoàn thành: <strong>{totalCompleted}</strong> / {totalLessons} bài (
            {formatPercent(totalCompleted, totalLessons)})
          </span>
          <div style={{ flex: '1 1 200px', maxWidth: 360 }}>
            <div
              className="study-progress study-progress--sm"
              role="progressbar"
              aria-valuenow={completionPct}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label={`Đã học ${completionPct}% bài lý thuyết`}
            >
              <div
                className="study-progress__fill study-progress__fill--success"
                style={{ width: `${completionPct}%` }}
              />
            </div>
          </div>
        </div>
      </header>

      {/* Search & Filter Toolbar */}
      <section className="study-filter-bar" aria-label="Tìm kiếm và lọc bài học">
        <div className="study-filter-bar__row">
          <div className="study-search-box">
            <Search size={16} className="study-search-box__icon" aria-hidden="true" />
            <label className="sr-only" htmlFor={`knowledge-search-${subjectId}`}>
              Tìm bài học, khái niệm hoặc định nghĩa
            </label>
            <input
              id={`knowledge-search-${subjectId}`}
              type="search"
              className="study-search-box__input"
              placeholder="Tìm bài học, thuật ngữ, định nghĩa, công thức (hỗ trợ không dấu)…"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
            {searchQuery && (
              <button
                type="button"
                className="study-search-box__clear"
                aria-label="Xóa từ khóa tìm kiếm"
                onClick={() => setSearchQuery('')}
              >
                <X size={15} aria-hidden="true" />
              </button>
            )}
          </div>

          <select
            aria-label="Lọc theo chương"
            className="study-select"
            value={activeChapterFilter}
            onChange={(e) => handleSelectChapter(e.target.value)}
          >
            <option value="">Tất cả chương ({sortedChapters.length})</option>
            {sortedChapters.map((ch) => (
              <option key={ch.id} value={ch.id}>
                Chương {ch.order}: {ch.title}
              </option>
            ))}
          </select>

          <div className="study-segmented" role="group" aria-label="Lọc theo trạng thái học">
            <button
              type="button"
              className="study-segmented__btn"
              aria-pressed={completionFilter === 'ALL'}
              onClick={() => setCompletionFilter('ALL')}
            >
              Tất cả
            </button>
            <button
              type="button"
              className="study-segmented__btn"
              aria-pressed={completionFilter === 'UNREAD'}
              onClick={() => setCompletionFilter('UNREAD')}
            >
              Chưa học
            </button>
            <button
              type="button"
              className="study-segmented__btn"
              aria-pressed={completionFilter === 'COMPLETED'}
              onClick={() => setCompletionFilter('COMPLETED')}
            >
              Đã học
            </button>
          </div>
        </div>

        <div
          className="study-filter-bar__row"
          style={{ justifyContent: 'space-between', fontSize: 'var(--text-xs)' }}
        >
          <span className="study-tabular" style={{ color: 'var(--text-secondary)' }}>
            Hiển thị <strong>{totalMatchedLessons}</strong> / {totalLessons} bài học trong{' '}
            <strong>{filteredChapters.length}</strong> chương
          </span>
          <div className="study-page-header__actions">
            {hasActiveFilter && (
              <button
                type="button"
                className="study-btn study-btn--sm study-btn--tint"
                onClick={handleResetFilters}
              >
                Xóa bộ lọc
              </button>
            )}
            <button
              type="button"
              className="study-btn study-btn--sm study-btn--ghost"
              onClick={() => setAllCollapsed(false)}
            >
              Mở tất cả
            </button>
            <button
              type="button"
              className="study-btn study-btn--sm study-btn--ghost"
              onClick={() => setAllCollapsed(true)}
            >
              Thu gọn tất cả
            </button>
          </div>
        </div>
      </section>

      {/* Chapter Accordions */}
      {filteredChapters.length === 0 ? (
        <EmptyState
          icon={<BookOpen size={28} />}
          title="Không tìm thấy bài học phù hợp"
          description={
            hasActiveFilter
              ? 'Hãy thử từ khóa ngắn hơn hoặc đặt lại bộ lọc chương / trạng thái.'
              : 'Học phần này chưa có bài học lý thuyết nào.'
          }
          action={
            hasActiveFilter ? (
              <button
                type="button"
                className="study-btn study-btn--primary"
                onClick={handleResetFilters}
              >
                Xóa toàn bộ bộ lọc
              </button>
            ) : undefined
          }
        />
      ) : (
        filteredChapters.map(
          ({
            chapter,
            totalChapterLessons,
            completedChapterLessons,
            topics,
            orphanLessons,
          }) => {
            const isSearching = searchQuery.trim().length > 0;
            const isCollapsed = isSearching
              ? false
              : (collapsedChapters[chapter.id] ?? false);

            return (
              <article key={chapter.id} className="knowledge-chapter">
                <button
                  type="button"
                  className="knowledge-chapter__head"
                  aria-expanded={!isCollapsed}
                  aria-controls={`knowledge-ch-body-${chapter.id}`}
                  onClick={() => toggleChapter(chapter.id)}
                >
                  <div className="roadmap-day-card__left">
                    {isCollapsed ? (
                      <ChevronRight size={18} aria-hidden="true" style={{ flexShrink: 0 }} />
                    ) : (
                      <ChevronDown size={18} aria-hidden="true" style={{ flexShrink: 0 }} />
                    )}
                    <div className="knowledge-chapter__info">
                      <div className="study-pills">
                        <span className="study-eyebrow">
                          Chương {chapter.order}
                          {chapter.code ? ` · ${chapter.code}` : ''}
                        </span>
                        {chapter.examWeightPercent !== undefined && (
                          <span className="study-tag study-tabular">
                            Trọng số ~{chapter.examWeightPercent}%
                          </span>
                        )}
                      </div>
                      <h2 className="knowledge-chapter__title">{chapter.title}</h2>
                      <p className="knowledge-chapter__summary prose-safe">{chapter.summary}</p>
                    </div>
                  </div>

                  <div className="roadmap-day-card__right">
                    <span
                      className={`study-tag study-tabular${
                        totalChapterLessons > 0 &&
                        completedChapterLessons === totalChapterLessons
                          ? ' study-tag--success'
                          : ' study-tag--accent'
                      }`}
                    >
                      {completedChapterLessons}/{totalChapterLessons} bài
                    </span>
                  </div>
                </button>

                {!isCollapsed && (
                  <div
                    id={`knowledge-ch-body-${chapter.id}`}
                    className="knowledge-chapter__body"
                  >
                    <div
                      className="study-filter-bar__row"
                      style={{ justifyContent: 'space-between' }}
                    >
                      <div className="study-source-row">
                        {chapter.sourceRefs.slice(0, 3).map((ref, idx) => {
                          const mat = materialMap.get(ref.materialId);
                          const access = mat ? resolveMaterialAccess(mat) : null;
                          return (
                            <SourceLinkChip
                              key={`${chapter.id}-src-${ref.materialId}-${ref.pdfPage ?? idx}`}
                              subjectId={subjectId}
                              materialId={ref.materialId}
                              title={mat?.displayTitle ?? ref.materialId}
                              page={ref.pdfPage}
                              printedPage={ref.printedPage}
                              section={ref.section}
                              returnTo={currentReturnTo}
                              returnLabel={`Kiến thức ${meta.courseCode}`}
                              to={routes.subjectMaterial(subjectId, ref.materialId, {
                                page: ref.pdfPage,
                                returnTo: currentReturnTo,
                                returnLabel: `Kiến thức ${meta.courseCode}`,
                              })}
                              unavailable={access ? !access.viewable : false}
                              unavailableReason={access?.noteVi}
                            />
                          );
                        })}
                      </div>

                      <Link
                        to={routes.subjectPractice(subjectId, { chapter: chapter.id })}
                        className="study-btn study-btn--sm study-btn--tint"
                      >
                        <ClipboardCheck size={13} aria-hidden="true" />
                        Luyện chương {chapter.order}
                      </Link>
                    </div>

                    {topics.map(({ topic, lessons }) => {
                      const pMeta = PRIORITY_META[topic.examPriority];
                      return (
                        <section key={topic.id} className="knowledge-topic">
                          <div className="knowledge-topic__head">
                            <div className="study-pills">
                              <span className="knowledge-topic__title">{topic.title}</span>
                              <span className={pMeta.className}>{pMeta.label}</span>
                            </div>
                            <Link
                              to={routes.subjectPractice(subjectId, {
                                chapter: chapter.id,
                                topic: topic.id,
                              })}
                              className="study-btn study-btn--sm study-btn--ghost"
                            >
                              Luyện chủ đề
                            </Link>
                          </div>

                          {lessons.length === 0 ? (
                            <p
                              className="study-section-subtitle"
                              style={{ marginTop: 0, fontStyle: 'italic' }}
                            >
                              Chưa có bài học số hóa riêng cho chủ đề này.
                            </p>
                          ) : (
                            <ul className="knowledge-lesson-list">
                              {lessons.map(({ lesson, matchedDefs }) => {
                                const isDone = completedLessonIds.has(lesson.id);
                                return (
                                  <li key={lesson.id}>
                                    <Link
                                      to={routes.subjectLesson(subjectId, lesson.id)}
                                      className="knowledge-lesson-row"
                                    >
                                      <div className="knowledge-lesson-row__main">
                                        <span className="knowledge-lesson-row__title">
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
                                          <span className="prose-safe">{lesson.title}</span>
                                        </span>
                                        <span className="roadmap-task__desc prose-safe">
                                          {lesson.summary}
                                        </span>

                                        <div className="knowledge-lesson-row__badges">
                                          <span
                                            className={
                                              isDone
                                                ? 'study-tag study-tag--success'
                                                : 'study-tag study-tag--muted'
                                            }
                                          >
                                            {isDone ? 'Đã học' : 'Chưa học'}
                                          </span>
                                          <span className="study-tag study-tabular">
                                            <Clock size={11} aria-hidden="true" />
                                            {lesson.estimatedMinutes} phút
                                          </span>
                                          {lesson.formulas.length > 0 && (
                                            <span className="study-tag study-tag--accent study-tabular">
                                              <Sigma size={11} aria-hidden="true" />
                                              {lesson.formulas.length} công thức
                                            </span>
                                          )}
                                          {lesson.diagrams.length > 0 && (
                                            <span className="study-tag study-tag--info study-tabular">
                                              <ImageIcon size={11} aria-hidden="true" />
                                              {lesson.diagrams.length} sơ đồ
                                            </span>
                                          )}
                                          {lesson.workedCalculations.length > 0 && (
                                            <span className="study-tag study-tabular">
                                              <Calculator size={11} aria-hidden="true" />
                                              {lesson.workedCalculations.length} bài mẫu
                                            </span>
                                          )}
                                          {lesson.selfCheckQuestionIds.length > 0 && (
                                            <span className="study-tag study-tabular">
                                              <HelpCircle size={11} aria-hidden="true" />
                                              {lesson.selfCheckQuestionIds.length} tự kiểm tra
                                            </span>
                                          )}
                                        </div>

                                        {matchedDefs.length > 0 && (
                                          <div className="knowledge-def-snippet">
                                            <strong>Định nghĩa khớp:</strong>{' '}
                                            {matchedDefs.slice(0, 2).map((def, dIdx) => (
                                              <span key={def.term}>
                                                {dIdx > 0 ? ' · ' : ''}
                                                <em>{def.term}</em>:{' '}
                                                <MathText text={def.definition} inline />
                                              </span>
                                            ))}
                                          </div>
                                        )}
                                      </div>

                                      <span className="study-btn study-btn--sm">
                                        {isDone ? 'Đọc lại' : 'Đọc bài'}
                                      </span>
                                    </Link>
                                  </li>
                                );
                              })}
                            </ul>
                          )}
                        </section>
                      );
                    })}

                    {orphanLessons.length > 0 && (
                      <section className="knowledge-topic">
                        <span className="knowledge-topic__title">Bài học bổ sung</span>
                        <ul className="knowledge-lesson-list">
                          {orphanLessons.map(({ lesson }) => {
                            const isDone = completedLessonIds.has(lesson.id);
                            return (
                              <li key={lesson.id}>
                                <Link
                                  to={routes.subjectLesson(subjectId, lesson.id)}
                                  className="knowledge-lesson-row"
                                >
                                  <div className="knowledge-lesson-row__main">
                                    <span className="knowledge-lesson-row__title">
                                      {lesson.title}
                                    </span>
                                    <span className="roadmap-task__desc">{lesson.summary}</span>
                                  </div>
                                  <span
                                    className={
                                      isDone
                                        ? 'study-tag study-tag--success'
                                        : 'study-tag study-tag--muted'
                                    }
                                  >
                                    {isDone ? 'Đã học' : 'Chưa học'}
                                  </span>
                                </Link>
                              </li>
                            );
                          })}
                        </ul>
                      </section>
                    )}
                  </div>
                )}
              </article>
            );
          },
        )
      )}
    </div>
  );
}
