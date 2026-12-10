import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  ChevronDown,
  ChevronRight,
  FileSpreadsheet,
  Printer,
  RefreshCw,
  Search,
  Star,
  X,
} from 'lucide-react';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { EmptyState } from '@/components/EmptyState';
import { FigureViewer } from '@/components/FigureViewer';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { CodeBlockView } from '@/components/CodeBlockView';
import { MathText, wrapDisplayLatex } from '@/components/MathText';
import { SectionTabs, type SectionTabItem } from '@/components/SectionTabs';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import { resolveMaterialAccess } from '@/core/engine/packLoader';
import {
  SUBJECT_REGISTRY,
  type Chapter,
  type CheatSheetEntry,
  type CheatSheetEntryKind,
  type MaterialRecord,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import { formatDateVi } from '@/core/utils/format';
import { sanitizeStudentText, stripSubjectPrefix } from '@/core/utils/studentText';
import { matchesVietnameseSearch, normalizeSearchQuery } from '@/core/utils/vietnamese';
import '@/features/study.css';

export interface CheatSheetPageProps {
  subjectId?: SubjectId;
  pack?: SubjectPack;
}

const DEFAULT_EXPANDED_GROUPS = 2;

const ENTRY_KIND_ORDER: readonly CheatSheetEntryKind[] = [
  'FORMULA',
  'TERM',
  'DEFINITION',
  'COMPARISON',
  'ALGORITHM',
  'TIP',
  'PITFALL',
  'DIAGRAM',
] as const;

const ENTRY_KIND_META: Record<
  CheatSheetEntryKind,
  { label: string; cardModifier: string }
> = {
  FORMULA: { label: 'Công thức', cardModifier: 'cheatsheet-card--formula' },
  TERM: { label: 'Thuật ngữ', cardModifier: '' },
  DEFINITION: { label: 'Định nghĩa', cardModifier: '' },
  COMPARISON: { label: 'Bảng phân biệt', cardModifier: 'cheatsheet-card--comparison' },
  ALGORITHM: { label: 'Quy trình', cardModifier: 'cheatsheet-card--algorithm' },
  TIP: { label: 'Mẹo làm bài', cardModifier: 'cheatsheet-card--tip' },
  PITFALL: { label: 'Lỗi dễ nhầm', cardModifier: 'cheatsheet-card--pitfall' },
  DIAGRAM: { label: 'Sơ đồ', cardModifier: '' },
};

const CHAPTER_PREFIX_RE = /^(?:chương|chuong|ch|c)\s*\.?\s*(\d+)\s*(?:[.:—–-]\s*)?(.*)$/i;
const MULTI_CHAPTER_SPAN_RE = /(?:chương|chuong|ch|c)\s*\d+\s*[–-]\s*(?:chương|chuong|ch|c)?\s*\d+/i;

function cleanText(raw: string): string {
  return sanitizeStudentText(raw)
    .replace(/`([^`\n]+\.pdf)`/gi, '$1')
    .replace(/([`*_$\])]) +([,.;:!?])/g, '$1$2');
}

function formatGroupHeading(
  rawGroupTitle: string,
  chapterMeta: Chapter | undefined,
  subjectId: SubjectId,
): string {
  const cleaned = stripSubjectPrefix(cleanText(rawGroupTitle), subjectId).trim();
  const prefixMatch = cleaned.match(CHAPTER_PREFIX_RE);
  if (prefixMatch) {
    const num = prefixMatch[1];
    const rest = (prefixMatch[2] ?? '').trim();
    return rest ? `Chương ${num} — ${rest}` : `Chương ${num}`;
  }

  if (!chapterMeta) return cleaned;

  const normGroup = normalizeSearchQuery(cleaned.replace(/\([^)]*\)/g, ' '));
  const normChapter = normalizeSearchQuery(
    stripSubjectPrefix(chapterMeta.title, subjectId).replace(/\([^)]*\)/g, ' '),
  );
  if (normGroup === normChapter || normGroup.includes(normChapter)) {
    return `Chương ${chapterMeta.order} — ${cleaned}`;
  }
  return cleaned;
}

function buildEntrySearchHaystack(
  entry: CheatSheetEntry,
  groupTitle: string,
  sheetTitle: string,
): string {
  const parts: string[] = [
    sheetTitle,
    groupTitle,
    entry.title,
    entry.body,
    ENTRY_KIND_META[entry.kind].label,
  ];
  if (entry.latex) parts.push(entry.latex);
  if (entry.tags && entry.tags.length > 0) parts.push(entry.tags.join(' '));
  if (entry.tableData) {
    if (entry.tableData.title) parts.push(entry.tableData.title);
    parts.push(entry.tableData.headers.join(' '));
    for (const row of entry.tableData.rows) {
      parts.push(row.map((cell) => (cell === null ? '' : String(cell))).join(' '));
    }
  }
  if (entry.codeBlock) {
    parts.push(entry.codeBlock.code);
    if (entry.codeBlock.caption) parts.push(entry.codeBlock.caption);
  }
  return parts.join(' ');
}

export function CheatSheetPage({
  subjectId: subjectIdProp,
  pack: packProp,
}: CheatSheetPageProps = {}) {
  const params = useParams<{ subjectId: string }>();
  const location = useLocation();
  const navigate = useNavigate();
  const subjectId = subjectIdProp ?? parseSubjectId(params.subjectId);

  const useExternalPack = Boolean(
    packProp && subjectId && packProp.manifest.subjectId === subjectId,
  );
  const packState = useSubjectPack(subjectId, { enabled: !useExternalPack });
  const pack = useExternalPack ? (packProp ?? null) : packState.pack;
  const loading = useExternalPack ? false : packState.loading;
  const error = useExternalPack ? null : packState.error;

  const [searchQuery, setSearchQuery] = useState('');
  const [chapterFilter, setChapterFilter] = useState('');
  const [selectedKinds, setSelectedKinds] = useState<CheatSheetEntryKind[]>([]);
  const [highYieldOnly, setHighYieldOnly] = useState(false);
  const [groupOverrides, setGroupOverrides] = useState<Record<string, boolean>>({});

  // Strict subject isolation: reset filters & accordion overrides on subject switch
  useEffect(() => {
    setSearchQuery('');
    setChapterFilter('');
    setSelectedKinds([]);
    setHighYieldOnly(false);
    setGroupOverrides({});
  }, [subjectId]);

  const sortedChapters = useMemo(() => {
    if (!pack || !subjectId) return [];
    return pack.chapters
      .filter((ch) => ch.subjectId === subjectId)
      .slice()
      .sort((a, b) => a.order - b.order);
  }, [pack, subjectId]);

  const topicToChapterId = useMemo(() => {
    const map = new Map<string, string>();
    for (const ch of sortedChapters) {
      for (const t of ch.topics) {
        map.set(t.id, ch.id);
      }
    }
    return map;
  }, [sortedChapters]);

  const chapterMetaById = useMemo(
    () => new Map(sortedChapters.map((ch) => [ch.id, ch])),
    [sortedChapters],
  );

  const materialMap = useMemo(() => {
    const map = new Map<string, MaterialRecord>();
    if (!pack) return map;
    for (const m of pack.materials) {
      map.set(m.materialId, m);
    }
    return map;
  }, [pack]);

  const subjectSheets = useMemo(() => {
    if (!pack || !subjectId) return [];
    return pack.cheatsheets.filter((cs) => cs.subjectId === subjectId);
  }, [pack, subjectId]);

  const normalizedGroups = useMemo(() => {
    const chOrder = new Map(sortedChapters.map((c) => [c.id, c.order]));
    return subjectSheets
      .flatMap((sheet) =>
        sheet.groups
          .slice()
          .sort((a, b) => a.order - b.order)
          .map((group) => {
            const resolvedChapterId =
              sheet.chapterId ??
              (group.topicId ? topicToChapterId.get(group.topicId) : undefined);
            return {
              key: `${sheet.id}:${group.id}`,
              sheetId: sheet.id,
              sheetTitle: sheet.title,
              groupId: group.id,
              groupTitle: group.title,
              groupOrder: group.order,
              chapterId: resolvedChapterId,
              chapterOrder: resolvedChapterId
                ? (chOrder.get(resolvedChapterId) ?? Number.MAX_SAFE_INTEGER)
                : Number.MAX_SAFE_INTEGER,
              entries: group.entries,
              isCrossChapter:
                !sheet.chapterId && MULTI_CHAPTER_SPAN_RE.test(group.title),
            };
          }),
      )
      .sort((a, b) => {
        if (a.chapterOrder !== b.chapterOrder) return a.chapterOrder - b.chapterOrder;
        if (a.groupOrder !== b.groupOrder) return a.groupOrder - b.groupOrder;
        return a.groupTitle.localeCompare(b.groupTitle, 'vi');
      });
  }, [sortedChapters, subjectSheets, topicToChapterId]);

  const totalEntriesCount = useMemo(
    () => normalizedGroups.reduce((sum, g) => sum + g.entries.length, 0),
    [normalizedGroups],
  );

  // Synced per-chapter entry counts (matching `cs.chapterId ?? topicToChapterId.get(group.topicId)`).
  const chapterEntryCounts = useMemo(() => {
    const counts = new Map<string, { primary: number; crossChapter: number; total: number }>();
    for (const g of normalizedGroups) {
      if (!g.chapterId) continue;
      const cur = counts.get(g.chapterId) ?? { primary: 0, crossChapter: 0, total: 0 };
      const len = g.entries.length;
      if (g.isCrossChapter) cur.crossChapter += len;
      else cur.primary += len;
      cur.total += len;
      counts.set(g.chapterId, cur);
    }
    return counts;
  }, [normalizedGroups]);

  // Live entry-kind counts respecting search, chapter, and high-yield filters
  const kindCounts = useMemo(() => {
    const counts: Record<CheatSheetEntryKind, number> = {
      FORMULA: 0,
      TERM: 0,
      DEFINITION: 0,
      COMPARISON: 0,
      ALGORITHM: 0,
      TIP: 0,
      PITFALL: 0,
      DIAGRAM: 0,
    };
    const q = searchQuery.trim();
    for (const g of normalizedGroups) {
      if (chapterFilter && g.chapterId !== chapterFilter) continue;
      for (const entry of g.entries) {
        if (highYieldOnly && !entry.highYield) continue;
        if (
          q &&
          !matchesVietnameseSearch(buildEntrySearchHaystack(entry, g.groupTitle, g.sheetTitle), q)
        ) {
          continue;
        }
        counts[entry.kind] += 1;
      }
    }
    return counts;
  }, [chapterFilter, highYieldOnly, normalizedGroups, searchQuery]);

  // Hide any entry-type chip with count === 0
  const visibleKinds = useMemo(
    () => ENTRY_KIND_ORDER.filter((kind) => kindCounts[kind] > 0),
    [kindCounts],
  );

  const filteredGroups = useMemo(() => {
    const q = searchQuery.trim();
    const kindSet = selectedKinds.length > 0 ? new Set(selectedKinds) : null;
    return normalizedGroups
      .filter((g) => (!chapterFilter ? true : g.chapterId === chapterFilter))
      .map((g) => ({
        ...g,
        entries: g.entries.filter((entry) => {
          if (kindSet && !kindSet.has(entry.kind)) return false;
          if (highYieldOnly && !entry.highYield) return false;
          if (
            q &&
            !matchesVietnameseSearch(
              buildEntrySearchHaystack(entry, g.groupTitle, g.sheetTitle),
              q,
            )
          ) {
            return false;
          }
          return true;
        }),
      }))
      .filter((g) => g.entries.length > 0);
  }, [chapterFilter, highYieldOnly, normalizedGroups, searchQuery, selectedKinds]);

  const visibleEntriesCount = useMemo(
    () => filteredGroups.reduce((sum, g) => sum + g.entries.length, 0),
    [filteredGroups],
  );

  const hasActiveFilter =
    searchQuery.trim().length > 0 ||
    chapterFilter.length > 0 ||
    selectedKinds.length > 0 ||
    highYieldOnly;

  const forceExpandAll = hasActiveFilter;

  const isGroupExpanded = useCallback(
    (key: string, index: number) => {
      if (forceExpandAll) return true;
      const override = groupOverrides[key];
      if (override !== undefined) return override;
      return index < DEFAULT_EXPANDED_GROUPS;
    },
    [forceExpandAll, groupOverrides],
  );

  const allGroupsExpanded =
    filteredGroups.length > 0 &&
    filteredGroups.every((group, index) => isGroupExpanded(group.key, index));

  const toggleGroup = useCallback((key: string, currentlyExpanded: boolean) => {
    setGroupOverrides((prev) => ({
      ...prev,
      [key]: !currentlyExpanded,
    }));
  }, []);

  const handleToggleAllGroups = useCallback(() => {
    const nextExpanded = !allGroupsExpanded;
    const next: Record<string, boolean> = {};
    for (const group of filteredGroups) {
      next[group.key] = nextExpanded;
    }
    setGroupOverrides(next);
  }, [allGroupsExpanded, filteredGroups]);

  const toggleKind = useCallback((kind: CheatSheetEntryKind) => {
    setSelectedKinds((prev) =>
      prev.includes(kind) ? prev.filter((k) => k !== kind) : [...prev, kind],
    );
  }, []);

  const handleResetFilters = useCallback(() => {
    setSearchQuery('');
    setChapterFilter('');
    setSelectedKinds([]);
    setHighYieldOnly(false);
  }, []);

  const handlePrint = useCallback(() => {
    if (typeof window !== 'undefined' && typeof window.print === 'function') {
      window.print();
    }
  }, []);

  const sectionTabs = useMemo<SectionTabItem[]>(() => {
    if (!subjectId) return [];
    return [
      {
        id: 'knowledge',
        label: 'Bài học',
        to: routes.subjectKnowledge(subjectId),
        active: false,
      },
      {
        id: 'cheatsheet',
        label: 'Tóm tắt in',
        to: routes.subjectCheatsheet(subjectId),
        active: true,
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
      <div className="study-page study-page--wide" aria-busy="true">
        <SectionTabs items={sectionTabs} ariaLabel="Học kiến thức" />
        <LoadingSkeleton variant="card" lines={2} label={`Đang tải tóm tắt nhanh ${meta.courseCode}…`} />
        <div className="cheatsheet-grid cheatsheet-grid--2">
          <LoadingSkeleton variant="card" lines={4} />
          <LoadingSkeleton variant="card" lines={4} />
        </div>
      </div>
    );
  }

  if (error || !pack) {
    return (
      <div className="study-page">
        <SectionTabs items={sectionTabs} ariaLabel="Học kiến thức" />
        <EmptyState
          icon={<AlertCircle size={28} />}
          title={`Không thể tải tóm tắt nhanh ${meta.courseCode}`}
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

  const activeChapterObj = chapterFilter ? chapterMetaById.get(chapterFilter) : undefined;
  const printDateStr = formatDateVi(new Date());

  return (
    <div className="study-page study-page--wide cheatsheet-page" data-testid="cheatsheet-page">
      <SectionTabs items={sectionTabs} ariaLabel="Học kiến thức" />

      {/* Print-only Compact Academic A4 Header */}
      <div className="cheatsheet-print-header">
        <div>
          <p className="cheatsheet-print-header__title">
            {meta.courseCode} — Tóm tắt nhanh ôn thi cuối kỳ
          </p>
          <p className="cheatsheet-print-header__sub">
            {meta.nameVi} ({meta.nameEn})
          </p>
        </div>
        <div className="cheatsheet-print-header__meta">
          <div>
            In ngày: {printDateStr} · {visibleEntriesCount} mục
          </div>
          {activeChapterObj && (
            <div>
              Chương {activeChapterObj.order}: {stripSubjectPrefix(activeChapterObj.title, subjectId)}
            </div>
          )}
          {highYieldOnly && <div>Chỉ mục trọng tâm</div>}
        </div>
      </div>

      {/* Screen Header */}
      <header className="study-compact-header no-print">
        <div className="study-compact-header__row">
          <div className="cheatsheet-title-wrap">
            <h1 className="study-compact-header__title">Tóm tắt nhanh</h1>
            <span className="study-compact-header__meta study-tabular">
              {totalEntriesCount} mục
            </span>
          </div>

          <button
            type="button"
            className="study-btn study-btn--primary"
            onClick={handlePrint}
          >
            <Printer size={15} aria-hidden="true" />
            In / Xuất PDF
          </button>
        </div>
      </header>

      {/* Compact Filter Toolbar */}
      <section className="cheatsheet-toolbar no-print" aria-label="Lọc tóm tắt nhanh">
        <div className="study-toolbar">
          <div className="study-search-box">
            <Search size={16} className="study-search-box__icon" aria-hidden="true" />
            <label className="sr-only" htmlFor={`cheatsheet-search-${subjectId}`}>
              Tìm công thức, định nghĩa hoặc thuật ngữ
            </label>
            <input
              id={`cheatsheet-search-${subjectId}`}
              type="search"
              className="study-search-box__input"
              placeholder="Tìm công thức, định nghĩa, thuật ngữ…"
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
            className="study-select cheatsheet-chapter-select"
            value={chapterFilter}
            onChange={(e) => setChapterFilter(e.target.value)}
          >
            <option value="">Tất cả chương ({totalEntriesCount} mục)</option>
            {sortedChapters.map((ch) => {
              const stat = chapterEntryCounts.get(ch.id);
              const countLabel = stat
                ? stat.crossChapter > 0
                  ? `${stat.total} mục, gồm ${stat.crossChapter} liên chương`
                  : `${stat.total} mục`
                : '0 mục';
              return (
                <option key={ch.id} value={ch.id}>
                  Chương {ch.order}: {stripSubjectPrefix(ch.title, subjectId)} ({countLabel})
                </option>
              );
            })}
          </select>

          <button
            type="button"
            className={`study-pill${highYieldOnly ? ' study-pill--active' : ''}`}
            aria-pressed={highYieldOnly}
            onClick={() => setHighYieldOnly((prev) => !prev)}
          >
            <Star size={12} aria-hidden="true" />
            Trọng tâm
          </button>
        </div>

        {(visibleKinds.length > 1 || hasActiveFilter || (!forceExpandAll && filteredGroups.length > DEFAULT_EXPANDED_GROUPS)) && (
          <div className="cheatsheet-toolbar__sub">
            {visibleKinds.length > 1 ? (
              <div className="study-pills" role="group" aria-label="Lọc theo loại mục">
                <button
                  type="button"
                  className={`study-pill${selectedKinds.length === 0 ? ' study-pill--active' : ''}`}
                  aria-pressed={selectedKinds.length === 0}
                  onClick={() => setSelectedKinds([])}
                >
                  Tất cả
                </button>
                {visibleKinds.map((kind) => {
                  const active = selectedKinds.includes(kind);
                  return (
                    <button
                      key={kind}
                      type="button"
                      className={`study-pill${active ? ' study-pill--active' : ''}`}
                      aria-pressed={active}
                      onClick={() => toggleKind(kind)}
                    >
                      {ENTRY_KIND_META[kind].label}
                      <span className="study-pill__count">{kindCounts[kind]}</span>
                    </button>
                  );
                })}
              </div>
            ) : (
              <span />
            )}

            <div className="cheatsheet-toolbar__actions">
              {hasActiveFilter && (
                <>
                  <span className="study-compact-header__meta study-tabular">
                    {visibleEntriesCount}/{totalEntriesCount} mục
                  </span>
                  <button
                    type="button"
                    className="study-quiet-action"
                    onClick={handleResetFilters}
                  >
                    Xóa bộ lọc
                  </button>
                </>
              )}
              {!forceExpandAll && filteredGroups.length > DEFAULT_EXPANDED_GROUPS && (
                <button
                  type="button"
                  className="study-quiet-action"
                  onClick={handleToggleAllGroups}
                >
                  {allGroupsExpanded ? 'Thu gọn chương' : 'Mở tất cả chương'}
                </button>
              )}
            </div>
          </div>
        )}
      </section>

      {/* Collapsible Chapter/Topic Groups (collapsed groups stay mounted for @media print) */}
      {filteredGroups.length === 0 ? (
        <EmptyState
          icon={<FileSpreadsheet size={26} />}
          title="Không có mục tóm tắt phù hợp"
          description={
            hasActiveFilter
              ? 'Thử bỏ bớt điều kiện lọc hoặc đổi từ khóa tìm kiếm.'
              : 'Học phần này chưa có nội dung tóm tắt nhanh.'
          }
          action={
            hasActiveFilter ? (
              <button
                type="button"
                className="study-btn study-btn--primary"
                onClick={handleResetFilters}
              >
                Hiển thị tất cả
              </button>
            ) : undefined
          }
        />
      ) : (
        <div className="cheatsheet-groups">
          {filteredGroups.map((group, groupIndex) => {
            const chMeta = group.chapterId ? chapterMetaById.get(group.chapterId) : undefined;
            const headingText = formatGroupHeading(group.groupTitle, chMeta, subjectId);
            const isExpanded = isGroupExpanded(group.key, groupIndex);
            const headingId = `cs-group-${group.key}`;
            const bodyId = `cs-group-body-${group.key}`;

            return (
              <section key={group.key} className="cheatsheet-group" aria-labelledby={headingId}>
                <h2 id={headingId} className="cheatsheet-group-heading">
                  <button
                    type="button"
                    className="cheatsheet-group__toggle print-keep"
                    aria-expanded={isExpanded}
                    aria-controls={bodyId}
                    onClick={() => toggleGroup(group.key, isExpanded)}
                  >
                    <span className="cheatsheet-group__toggle-lead">
                      <span className="cheatsheet-group__chevron no-print" aria-hidden="true">
                        {isExpanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                      </span>
                      <span className="cheatsheet-group__title prose-safe">{headingText}</span>
                    </span>
                    <span className="cheatsheet-group__count study-tabular no-print">
                      {group.entries.length} mục
                    </span>
                  </button>
                </h2>

                <div
                  id={bodyId}
                  className={`cheatsheet-group__body${isExpanded ? '' : ' is-collapsed'}`}
                >
                  <div className="cheatsheet-grid cheatsheet-grid--2">
                    {group.entries.map((entry) => {
                      const kMeta = ENTRY_KIND_META[entry.kind];
                      const srcMat = entry.sourceRef
                        ? materialMap.get(entry.sourceRef.materialId)
                        : undefined;
                      const srcAccess = srcMat ? resolveMaterialAccess(srcMat) : null;

                      const figMat = entry.figureRef?.sourceRef
                        ? materialMap.get(entry.figureRef.sourceRef.materialId)
                        : undefined;
                      const figRawTitle =
                        figMat?.displayTitle ?? entry.figureRef?.sourceRef?.materialId ?? '';
                      const figSourceHref = entry.figureRef?.sourceRef
                        ? routes.subjectMaterial(subjectId, entry.figureRef.sourceRef.materialId, {
                            page: entry.figureRef.sourceRef.pdfPage,
                            returnTo: currentReturnTo,
                            returnLabel: `Tóm tắt ${meta.courseCode}`,
                          })
                        : undefined;

                      return (
                        <article
                          key={entry.id}
                          className={`cheatsheet-card cheat-card ${kMeta.cardModifier}`.trim()}
                        >
                          <div className="cheatsheet-card__head">
                            <span
                              className={`cheatsheet-card__kicker${entry.highYield ? ' is-high-yield' : ''}`}
                            >
                              {entry.highYield ? `Trọng tâm · ${kMeta.label}` : kMeta.label}
                            </span>
                            <h3 className="cheatsheet-card__title prose-safe">
                              <MathText text={cleanText(entry.title)} inline />
                            </h3>
                          </div>

                          {entry.body && (
                            <div className="cheatsheet-card__body prose-safe">
                              <MathText text={cleanText(entry.body)} />
                            </div>
                          )}

                          {entry.latex && (
                            <div className="cheatsheet-card__formula math-scroll">
                              <MathText text={wrapDisplayLatex(entry.latex)} />
                            </div>
                          )}

                          {entry.tableData && (
                            <div className="table-scroll">
                              <table>
                                {entry.tableData.caption && (
                                  <caption className="cheatsheet-table-caption">
                                    <MathText text={cleanText(entry.tableData.caption)} inline />
                                  </caption>
                                )}
                                <thead>
                                  <tr>
                                    {entry.tableData.headers.map((header, hIdx) => (
                                      <th key={hIdx} scope="col">
                                        <MathText text={cleanText(header)} inline />
                                      </th>
                                    ))}
                                  </tr>
                                </thead>
                                <tbody>
                                  {entry.tableData.rows.map((row, rIdx) => (
                                    <tr key={rIdx}>
                                      {row.map((cell, cIdx) => (
                                        <td key={cIdx}>
                                          {cell === null ? (
                                            '—'
                                          ) : (
                                            <MathText text={cleanText(String(cell))} inline />
                                          )}
                                        </td>
                                      ))}
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            </div>
                          )}

                          {entry.codeBlock && (
                            <CodeBlockView
                              code={entry.codeBlock.code}
                              language={entry.codeBlock.language}
                              caption={
                                entry.codeBlock.caption
                                  ? cleanText(entry.codeBlock.caption)
                                  : undefined
                              }
                              filename={entry.codeBlock.filename}
                              highlightLines={entry.codeBlock.highlightLines}
                              showLineNumbers={entry.codeBlock.showLineNumbers}
                              compact
                            />
                          )}

                          {entry.figureRef && (
                            <FigureViewer
                              src={entry.figureRef.src}
                              alt={entry.figureRef.alt}
                              caption={
                                entry.figureRef.caption
                                  ? cleanText(entry.figureRef.caption)
                                  : undefined
                              }
                              kind={entry.figureRef.kind}
                              isDerivative={entry.figureRef.isDerivative}
                              size="compact"
                              sourceRef={
                                entry.figureRef.sourceRef
                                  ? `${stripSubjectPrefix(figRawTitle, subjectId)}${
                                      entry.figureRef.sourceRef.pdfPage
                                        ? `, tr. ${entry.figureRef.sourceRef.pdfPage}`
                                        : ''
                                    }`
                                  : undefined
                              }
                              onOpenSource={
                                figSourceHref ? () => navigate(figSourceHref) : undefined
                              }
                            />
                          )}

                          {entry.sourceRef && (
                            <footer className="cheatsheet-card__footer">
                              <SourceLinkChip
                                subjectId={subjectId}
                                materialId={entry.sourceRef.materialId}
                                title={srcMat?.displayTitle ?? entry.sourceRef.materialId}
                                page={entry.sourceRef.pdfPage}
                                printedPage={entry.sourceRef.printedPage}
                                section={entry.sourceRef.section}
                                returnTo={currentReturnTo}
                                returnLabel={`Tóm tắt ${meta.courseCode}`}
                                to={routes.subjectMaterial(subjectId, entry.sourceRef.materialId, {
                                  page: entry.sourceRef.pdfPage,
                                  returnTo: currentReturnTo,
                                  returnLabel: `Tóm tắt ${meta.courseCode}`,
                                })}
                                unavailable={srcAccess ? !srcAccess.viewable : false}
                                unavailableReason={srcAccess?.noteVi}
                              />
                            </footer>
                          )}
                        </article>
                      );
                    })}
                  </div>
                </div>
              </section>
            );
          })}
        </div>
      )}
    </div>
  );
}
