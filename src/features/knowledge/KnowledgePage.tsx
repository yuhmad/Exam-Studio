import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom';
import { liveQuery } from 'dexie';
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  RefreshCw,
  Search,
  X,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { MathText } from '@/components/MathText';
import { SectionTabs, type SectionTabItem } from '@/components/SectionTabs';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import { resolveMaterialAccess } from '@/core/engine/packLoader';
import {
  SUBJECT_REGISTRY,
  type Lesson,
  type LessonDefinition,
  type LessonProgressRecord,
  type MaterialRecord,
  type SourceReference,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import { sanitizeStudentText, stripSubjectPrefix } from '@/core/utils/studentText';
import { matchesVietnameseSearch, normalizeSearchQuery } from '@/core/utils/vietnamese';
import { db, makeScopedId } from '@/storage/db';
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

function cleanDisplayText(raw: string): string {
  return sanitizeStudentText(raw)
    .replace(/`([^`\n]+\.pdf)`/gi, '$1')
    .replace(/([`*_$\])]) +([,.;:!?])/g, '$1$2');
}

function normalizeForSimilarity(raw: string): string {
  return normalizeSearchQuery(raw.replace(/\([^)]*\)/g, ' '))
    .replace(/[^a-z0-9\s]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function isTopicTitleRedundant(
  topicTitle: string,
  lessons: readonly { lesson: Lesson }[],
  subjectId: SubjectId,
): boolean {
  const first = lessons[0];
  if (!first) return false;
  const normTopic = normalizeForSimilarity(stripSubjectPrefix(topicTitle, subjectId));
  const normLesson = normalizeForSimilarity(stripSubjectPrefix(first.lesson.title, subjectId));
  if (!normTopic || !normLesson) return false;
  if (
    normTopic === normLesson ||
    normLesson.includes(normTopic) ||
    normTopic.includes(normLesson)
  ) {
    return true;
  }

  const topicTokens = new Set(normTopic.split(' ').filter((t) => t.length > 1));
  const lessonTokens = new Set(normLesson.split(' ').filter((t) => t.length > 1));
  if (topicTokens.size === 0 || lessonTokens.size === 0) return false;

  let shared = 0;
  for (const token of topicTokens) {
    if (lessonTokens.has(token)) shared += 1;
  }
  const union = topicTokens.size + lessonTokens.size - shared;
  const jaccard = union > 0 ? shared / union : 0;
  const recall = shared / topicTokens.size;

  if (lessons.length === 1) {
    return recall >= 0.65 || jaccard >= 0.52;
  }
  return jaccard >= 0.8;
}

function dedupeChapterSourceRefs(refs: readonly SourceReference[]): SourceReference[] {
  const seenPairs = new Set<string>();
  const byMaterial = new Map<string, SourceReference>();

  for (const ref of refs) {
    const pairKey = `${ref.materialId}::${ref.pdfPage ?? ''}`;
    if (seenPairs.has(pairKey)) continue;
    seenPairs.add(pairKey);

    const existing = byMaterial.get(ref.materialId);
    if (!existing) {
      byMaterial.set(ref.materialId, ref);
      continue;
    }
    if (
      ref.pdfPage !== undefined &&
      (existing.pdfPage === undefined || ref.pdfPage < existing.pdfPage)
    ) {
      byMaterial.set(ref.materialId, ref);
    }
  }

  return Array.from(byMaterial.values()).slice(0, 4);
}

function formatLessonMetadata(lesson: Lesson): string {
  const parts: string[] = [`${lesson.estimatedMinutes} phút`];
  if (lesson.formulas.length > 0) parts.push(`${lesson.formulas.length} công thức`);
  if (lesson.diagrams.length > 0) parts.push(`${lesson.diagrams.length} sơ đồ`);
  if (lesson.workedCalculations.length > 0) parts.push(`${lesson.workedCalculations.length} bài mẫu`);
  if (lesson.selfCheckQuestionIds.length > 0) {
    parts.push(`${lesson.selfCheckQuestionIds.length} câu kiểm tra`);
  }
  return parts.join(' · ');
}

function findMatchingDefinitions(lesson: Lesson, query: string): LessonDefinition[] {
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
  const { dataVersion, pushToast } = useApp();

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
  const [chapterOverrides, setChapterOverrides] = useState<Record<string, boolean>>({});
  const [togglingLessonIds, setTogglingLessonIds] = useState<Record<string, boolean>>({});
  const [progressState, setProgressState] = useState<ProgressState | null>(() =>
    subjectId ? { subjectId, records: [] } : null,
  );
  const reqIdRef = useRef(0);

  // Strict subject isolation: reset filters & accordion overrides on subject switch
  useEffect(() => {
    setSearchQuery('');
    setCompletionFilter('ALL');
    setChapterOverrides({});
    setTogglingLessonIds({});
  }, [subjectId]);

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

  const activeChapterObj = useMemo(
    () => sortedChapters.find((ch) => ch.id === activeChapterFilter) ?? null,
    [activeChapterFilter, sortedChapters],
  );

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

  const defaultExpandedChapterId = useMemo(() => {
    if (sortedChapters.length === 0) return '';
    for (const ch of sortedChapters) {
      const chLessons: Lesson[] = [
        ...ch.topics.flatMap((t) => lessonsByChapterAndTopic.byTopic.get(t.id) ?? []),
        ...(lessonsByChapterAndTopic.orphanByChapter.get(ch.id) ?? []),
      ];
      if (chLessons.some((l) => !completedLessonIds.has(l.id))) {
        return ch.id;
      }
    }
    return sortedChapters[0]?.id ?? '';
  }, [completedLessonIds, lessonsByChapterAndTopic, sortedChapters]);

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

  const handleToggleLessonComplete = useCallback(
    async (lesson: Lesson) => {
      if (!subjectId) return;
      const scopedId = makeScopedId(subjectId, lesson.id);
      const now = Date.now();
      setTogglingLessonIds((prev) => ({ ...prev, [lesson.id]: true }));
      try {
        const existing = await db.lessonProgress.get(scopedId);
        const nextCompleted = !(existing?.completedAt !== undefined);
        const record: LessonProgressRecord = {
          id: scopedId,
          subjectId,
          lessonId: lesson.id,
          openedAt: existing?.openedAt ?? now,
          lastViewedAt: existing?.lastViewedAt ?? now,
          ...(nextCompleted ? { completedAt: now } : {}),
          updatedAt: now,
        };
        await db.lessonProgress.put(record);
      } catch {
        pushToast({
          tone: 'error',
          title: 'Không thể lưu tiến độ bài học',
          description: 'Vui lòng kiểm tra quyền lưu trữ trên trình duyệt.',
        });
      } finally {
        setTogglingLessonIds((prev) => {
          const copy = { ...prev };
          delete copy[lesson.id];
          return copy;
        });
      }
    },
    [pushToast, subjectId],
  );

  const filteredChapters = useMemo(() => {
    const q = searchQuery.trim();
    const out: Array<{
      chapter: (typeof sortedChapters)[number];
      totalChapterLessons: number;
      completedChapterLessons: number;
      matchedLessonsCount: number;
      dedupedSourceRefs: SourceReference[];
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
        .filter((entry) => entry.lessons.length > 0);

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
          dedupedSourceRefs: dedupeChapterSourceRefs(ch.sourceRefs),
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

  const hasActiveFilter =
    searchQuery.trim().length > 0 ||
    activeChapterFilter.length > 0 ||
    completionFilter !== 'ALL';

  const forceExpandAll = hasActiveFilter;

  const isChapterExpanded = useCallback(
    (chapterId: string) => {
      if (forceExpandAll) return true;
      const override = chapterOverrides[chapterId];
      if (override !== undefined) return override;
      return chapterId === defaultExpandedChapterId;
    },
    [chapterOverrides, defaultExpandedChapterId, forceExpandAll],
  );

  const allVisibleExpanded =
    filteredChapters.length > 0 &&
    filteredChapters.every((item) => isChapterExpanded(item.chapter.id));

  const toggleChapter = useCallback(
    (chapterId: string) => {
      const currentlyExpanded = isChapterExpanded(chapterId);
      setChapterOverrides((prev) => ({
        ...prev,
        [chapterId]: !currentlyExpanded,
      }));
    },
    [isChapterExpanded],
  );

  const handleToggleAllChapters = useCallback(() => {
    const nextExpanded = !allVisibleExpanded;
    const next: Record<string, boolean> = {};
    for (const ch of sortedChapters) {
      next[ch.id] = nextExpanded;
    }
    setChapterOverrides(next);
  }, [allVisibleExpanded, sortedChapters]);

  const sectionTabs = useMemo<SectionTabItem[]>(() => {
    if (!subjectId) return [];
    return [
      {
        id: 'knowledge',
        label: 'Bài học',
        to: routes.subjectKnowledge(subjectId),
        active: true,
      },
      {
        id: 'cheatsheet',
        label: 'Tóm tắt in',
        to: routes.subjectCheatsheet(subjectId),
        active: false,
      },
      {
        id: 'library',
        label: 'Học liệu',
        to: routes.subjectLibrary(subjectId),
        active: false,
        mobileOnly: true,
      },
    ];
  }, [subjectId]);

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
        <SectionTabs items={sectionTabs} ariaLabel="Học kiến thức" />
        <LoadingSkeleton variant="card" lines={2} label={`Đang tải bài học ${meta.courseCode}…`} />
        <LoadingSkeleton variant="card" lines={5} />
      </div>
    );
  }

  if (error || !pack) {
    return (
      <div className="study-page">
        <SectionTabs items={sectionTabs} ariaLabel="Học kiến thức" />
        <EmptyState
          icon={<AlertCircle size={28} />}
          title={`Không thể tải bài học ${meta.courseCode}`}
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

  const renderLessonRow = (lesson: Lesson, matchedDefs: LessonDefinition[]) => {
    const isDone = completedLessonIds.has(lesson.id);
    const isBusy = Boolean(togglingLessonIds[lesson.id]);
    const cleanTitle = stripSubjectPrefix(cleanDisplayText(lesson.title), subjectId);
    const metaLine = formatLessonMetadata(lesson);

    return (
      <li key={lesson.id} className={`knowledge-lesson-item${isDone ? ' is-done' : ''}`}>
        <button
          type="button"
          role="checkbox"
          aria-checked={isDone}
          aria-label={isDone ? `Bỏ đánh dấu đã học: ${cleanTitle}` : `Đánh dấu đã học: ${cleanTitle}`}
          className={`knowledge-lesson-check${isDone ? ' is-checked' : ''}`}
          disabled={isBusy}
          onClick={() => {
            void handleToggleLessonComplete(lesson);
          }}
        >
          <span className="knowledge-lesson-check__circle" aria-hidden="true">
            {isDone && <Check size={12} strokeWidth={2.75} />}
          </span>
        </button>

        <Link to={routes.subjectLesson(subjectId, lesson.id)} className="knowledge-lesson-link">
          <div className="knowledge-lesson-link__main">
            <span className="knowledge-lesson-link__title prose-safe">{cleanTitle}</span>
            {lesson.summary && (
              <span className="knowledge-lesson-link__summary prose-safe">
                <MathText text={cleanDisplayText(lesson.summary)} inline />
              </span>
            )}
            <span className="knowledge-lesson-link__meta study-tabular">{metaLine}</span>

            {matchedDefs.length > 0 && (
              <div className="knowledge-def-snippet">
                <strong>Khớp định nghĩa:</strong>{' '}
                {matchedDefs.slice(0, 2).map((def, dIdx) => (
                  <span key={`${def.term}-${dIdx}`}>
                    {dIdx > 0 ? ' · ' : ''}
                    <em>
                      <MathText text={cleanDisplayText(def.term)} inline />
                    </em>:{' '}
                    <MathText text={cleanDisplayText(def.definition)} inline />
                  </span>
                ))}
              </div>
            )}
          </div>

          <span className="knowledge-lesson-link__cta" aria-hidden="true">
            {isDone ? 'Đọc lại' : 'Đọc'}
            <ArrowRight size={14} />
          </span>
        </Link>
      </li>
    );
  };

  return (
    <div className="study-page" data-testid="knowledge-page">
      <SectionTabs items={sectionTabs} ariaLabel="Học kiến thức" />

      <header className="study-compact-header">
        <div className="study-compact-header__row">
          <h1 className="study-compact-header__title">Học kiến thức</h1>
          <span className="study-compact-header__meta study-tabular">
            Đã học {totalCompleted}/{totalLessons} bài
          </span>
        </div>
        <div
          className="study-progress study-progress--thin"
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
      </header>

      <section className="study-toolbar" aria-label="Tìm kiếm và lọc bài học">
        <div className="study-search-box">
          <Search size={16} className="study-search-box__icon" aria-hidden="true" />
          <label className="sr-only" htmlFor={`knowledge-search-${subjectId}`}>
            Tìm bài học hoặc khái niệm
          </label>
          <input
            id={`knowledge-search-${subjectId}`}
            type="search"
            className="study-search-box__input"
            placeholder="Tìm bài học hoặc khái niệm…"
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

        {!forceExpandAll && filteredChapters.length > 1 && (
          <button
            type="button"
            className="study-quiet-action"
            onClick={handleToggleAllChapters}
          >
            {allVisibleExpanded ? 'Thu gọn' : 'Mở tất cả'}
          </button>
        )}
      </section>

      {hasActiveFilter && (
        <div className="study-filter-summary">
          <span className="study-tabular">
            {activeChapterObj ? `Chương ${activeChapterObj.order} · ` : ''}
            {totalMatchedLessons}/{totalLessons} bài trong {filteredChapters.length} chương
          </span>
          <button type="button" className="study-quiet-action" onClick={handleResetFilters}>
            Xóa bộ lọc
          </button>
        </div>
      )}

      {filteredChapters.length === 0 ? (
        <EmptyState
          icon={<BookOpen size={26} />}
          title="Không tìm thấy bài học phù hợp"
          description={
            hasActiveFilter
              ? 'Thử từ khóa khác hoặc bỏ bộ lọc đang chọn.'
              : 'Học phần này chưa có bài học lý thuyết.'
          }
          action={
            hasActiveFilter ? (
              <button
                type="button"
                className="study-btn study-btn--primary"
                onClick={handleResetFilters}
              >
                Xóa bộ lọc
              </button>
            ) : undefined
          }
        />
      ) : (
        <div className="knowledge-list">
          {filteredChapters.map(
            ({
              chapter,
              totalChapterLessons,
              completedChapterLessons,
              dedupedSourceRefs,
              topics,
              orphanLessons,
            }) => {
              const isExpanded = isChapterExpanded(chapter.id);
              const chapterDone =
                totalChapterLessons > 0 && completedChapterLessons === totalChapterLessons;
              const allPageOne = dedupedSourceRefs.every(
                (r) => !r.pdfPage || r.pdfPage === 1,
              );
              const bodyId = `knowledge-ch-body-${chapter.id}`;

              return (
                <section key={chapter.id} className="knowledge-chapter-row">
                  <h2 className="knowledge-chapter__heading">
                    <button
                      type="button"
                      className="knowledge-chapter__head"
                      aria-expanded={isExpanded}
                      aria-controls={bodyId}
                      onClick={() => toggleChapter(chapter.id)}
                    >
                      <span className="knowledge-chapter__lead">
                        {isExpanded ? (
                          <ChevronDown size={16} className="knowledge-chapter__chevron" aria-hidden="true" />
                        ) : (
                          <ChevronRight size={16} className="knowledge-chapter__chevron" aria-hidden="true" />
                        )}
                        <span className="knowledge-chapter__text">
                          <span className="knowledge-chapter__num study-tabular">
                            Chương {chapter.order}
                          </span>
                          <span className="knowledge-chapter__title prose-safe">
                            {stripSubjectPrefix(chapter.title, subjectId)}
                          </span>
                        </span>
                      </span>

                      <span
                        className={`knowledge-chapter__count study-tabular${chapterDone ? ' is-done' : ''}`}
                      >
                        {completedChapterLessons}/{totalChapterLessons}
                      </span>
                    </button>
                  </h2>

                  {isExpanded && (
                    <div id={bodyId} className="knowledge-chapter__body">
                      {(dedupedSourceRefs.length > 0 || totalChapterLessons > 0) && (
                        <div className="knowledge-chapter__bar">
                          <div className="study-source-row">
                            {dedupedSourceRefs.map((ref) => {
                              const mat = materialMap.get(ref.materialId);
                              const access = mat ? resolveMaterialAccess(mat) : null;
                              return (
                                <SourceLinkChip
                                  key={`${chapter.id}-${ref.materialId}`}
                                  subjectId={subjectId}
                                  materialId={ref.materialId}
                                  title={mat?.displayTitle ?? ref.materialId}
                                  page={allPageOne ? undefined : ref.pdfPage}
                                  printedPage={allPageOne ? undefined : ref.printedPage}
                                  section={ref.section}
                                  returnTo={currentReturnTo}
                                  returnLabel={`Bài học ${meta.courseCode}`}
                                  to={routes.subjectMaterial(subjectId, ref.materialId, {
                                    page: ref.pdfPage,
                                    returnTo: currentReturnTo,
                                    returnLabel: `Bài học ${meta.courseCode}`,
                                  })}
                                  unavailable={access ? !access.viewable : false}
                                  unavailableReason={access?.noteVi}
                                />
                              );
                            })}
                          </div>

                          <Link
                            to={routes.subjectPractice(subjectId, { chapter: chapter.id })}
                            className="knowledge-chapter__practice"
                          >
                            Luyện chương {chapter.order}
                            <ArrowRight size={13} aria-hidden="true" />
                          </Link>
                        </div>
                      )}

                      {topics.length === 0 && orphanLessons.length === 0 ? (
                        <p className="knowledge-chapter__empty">
                          Chưa có bài học số hóa riêng cho chương này.
                        </p>
                      ) : (
                        <>
                          {topics.map(({ topic, lessons }) => {
                            const hideTopicHead = isTopicTitleRedundant(
                              topic.title,
                              lessons,
                              subjectId,
                            );

                            return (
                              <div key={topic.id} className="knowledge-topic">
                                {!hideTopicHead && (
                                  <div className="knowledge-topic__head">
                                    <h3 className="knowledge-topic__title prose-safe">
                                      {stripSubjectPrefix(topic.title, subjectId)}
                                      {topic.examPriority === 'CORE' && (
                                        <span className="knowledge-topic__priority"> · Trọng tâm</span>
                                      )}
                                    </h3>
                                    <Link
                                      to={routes.subjectPractice(subjectId, {
                                        chapter: chapter.id,
                                        topic: topic.id,
                                      })}
                                      className="knowledge-topic__link"
                                    >
                                      Luyện chủ đề
                                    </Link>
                                  </div>
                                )}

                                <ul className="knowledge-lesson-list">
                                  {lessons.map(({ lesson, matchedDefs }) =>
                                    renderLessonRow(lesson, matchedDefs),
                                  )}
                                </ul>
                              </div>
                            );
                          })}

                          {orphanLessons.length > 0 && (
                            <div className="knowledge-topic">
                              {topics.length > 0 && (
                                <div className="knowledge-topic__head">
                                  <h3 className="knowledge-topic__title">Bài học bổ sung</h3>
                                </div>
                              )}
                              <ul className="knowledge-lesson-list">
                                {orphanLessons.map(({ lesson, matchedDefs }) =>
                                  renderLessonRow(lesson, matchedDefs),
                                )}
                              </ul>
                            </div>
                          )}
                        </>
                      )}
                    </div>
                  )}
                </section>
              );
            },
          )}
        </div>
      )}
    </div>
  );
}
