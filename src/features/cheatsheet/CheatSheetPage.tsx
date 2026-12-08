import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  Columns2,
  FileSpreadsheet,
  Printer,
  RefreshCw,
  Rows2,
  Search,
  Star,
  X,
} from 'lucide-react';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { EmptyState } from '@/components/EmptyState';
import { FigureViewer } from '@/components/FigureViewer';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { MathText } from '@/components/MathText';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import { SubjectBadge } from '@/components/SubjectBadge';
import { resolveMaterialAccess } from '@/core/engine/packLoader';
import {
  SUBJECT_REGISTRY,
  type CheatSheetEntry,
  type CheatSheetEntryKind,
  type MaterialRecord,
  type SubjectId,
  type SubjectPack,
} from '@/core/types';
import { formatDateVi } from '@/core/utils/format';
import { matchesVietnameseSearch } from '@/core/utils/vietnamese';
import '@/features/study.css';

export interface CheatSheetPageProps {
  subjectId?: SubjectId;
  pack?: SubjectPack;
}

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
  { label: string; tagClass: string; cardModifier: string }
> = {
  FORMULA: {
    label: 'Công thức',
    tagClass: 'study-tag study-tag--accent',
    cardModifier: 'cheatsheet-card--formula',
  },
  TERM: {
    label: 'Thuật ngữ',
    tagClass: 'study-tag',
    cardModifier: '',
  },
  DEFINITION: {
    label: 'Định nghĩa',
    tagClass: 'study-tag study-tag--info',
    cardModifier: '',
  },
  COMPARISON: {
    label: 'Bảng phân biệt',
    tagClass: 'study-tag study-tag--info',
    cardModifier: 'cheatsheet-card--comparison',
  },
  ALGORITHM: {
    label: 'Quy trình thuật toán',
    tagClass: 'study-tag study-tag--warning',
    cardModifier: 'cheatsheet-card--algorithm',
  },
  TIP: {
    label: 'Mẹo làm bài',
    tagClass: 'study-tag study-tag--success',
    cardModifier: 'cheatsheet-card--tip',
  },
  PITFALL: {
    label: 'Lỗi dễ nhầm',
    tagClass: 'study-tag study-tag--error',
    cardModifier: 'cheatsheet-card--pitfall',
  },
  DIAGRAM: {
    label: 'Sơ đồ',
    tagClass: 'study-tag study-tag--accent',
    cardModifier: '',
  },
};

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
  const [topicFilter, setTopicFilter] = useState('');
  const [selectedKinds, setSelectedKinds] = useState<CheatSheetEntryKind[]>([]);
  const [highYieldOnly, setHighYieldOnly] = useState(false);
  const [columns, setColumns] = useState<1 | 2>(2);

  // Strict subject isolation: reset filters cleanly on subject switch
  useEffect(() => {
    setSearchQuery('');
    setChapterFilter('');
    setTopicFilter('');
    setSelectedKinds([]);
    setHighYieldOnly(false);
    setColumns(2);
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

  const topicTitleById = useMemo(() => {
    const map = new Map<string, string>();
    for (const ch of sortedChapters) {
      for (const t of ch.topics) {
        map.set(t.id, t.title);
      }
    }
    return map;
  }, [sortedChapters]);

  const chapterMetaById = useMemo(
    () => new Map(sortedChapters.map((ch) => [ch.id, ch])),
    [sortedChapters],
  );

  const availableTopics = useMemo(() => {
    const sourceChapters = chapterFilter
      ? sortedChapters.filter((ch) => ch.id === chapterFilter)
      : sortedChapters;
    return sourceChapters.flatMap((ch) =>
      ch.topics
        .slice()
        .sort((a, b) => a.order - b.order)
        .map((t) => ({ id: t.id, title: t.title, chapterOrder: ch.order })),
    );
  }, [chapterFilter, sortedChapters]);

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

  // Flatten all groups with resolved chapterId for filtering & kind counts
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
              topicId: group.topicId,
              entries: group.entries,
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

  // Live entry-kind counts respecting search, chapter, topic, and high-yield filters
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
      if (topicFilter && g.topicId !== topicFilter) continue;
      for (const entry of g.entries) {
        if (highYieldOnly && !entry.highYield) continue;
        if (q && !matchesVietnameseSearch(buildEntrySearchHaystack(entry, g.groupTitle, g.sheetTitle), q)) {
          continue;
        }
        counts[entry.kind] += 1;
      }
    }
    return counts;
  }, [chapterFilter, highYieldOnly, normalizedGroups, searchQuery, topicFilter]);

  const filteredGroups = useMemo(() => {
    const q = searchQuery.trim();
    const kindSet = selectedKinds.length > 0 ? new Set(selectedKinds) : null;
    return normalizedGroups
      .filter((g) => {
        if (chapterFilter && g.chapterId !== chapterFilter) return false;
        if (topicFilter && g.topicId !== topicFilter) return false;
        return true;
      })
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
  }, [chapterFilter, highYieldOnly, normalizedGroups, searchQuery, selectedKinds, topicFilter]);

  const visibleEntriesCount = useMemo(
    () => filteredGroups.reduce((sum, g) => sum + g.entries.length, 0),
    [filteredGroups],
  );

  const toggleKind = useCallback((kind: CheatSheetEntryKind) => {
    setSelectedKinds((prev) =>
      prev.includes(kind) ? prev.filter((k) => k !== kind) : [...prev, kind],
    );
  }, []);

  const handleChapterChange = useCallback((nextChapter: string) => {
    setChapterFilter(nextChapter);
    setTopicFilter('');
  }, []);

  const handleResetFilters = useCallback(() => {
    setSearchQuery('');
    setChapterFilter('');
    setTopicFilter('');
    setSelectedKinds([]);
    setHighYieldOnly(false);
  }, []);

  const handlePrint = useCallback(() => {
    if (typeof window !== 'undefined' && typeof window.print === 'function') {
      window.print();
    }
  }, []);

  const hasActiveFilter =
    searchQuery.trim().length > 0 ||
    chapterFilter.length > 0 ||
    topicFilter.length > 0 ||
    selectedKinds.length > 0 ||
    highYieldOnly;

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
        <LoadingSkeleton variant="card" lines={3} label={`Đang tải Cheat Sheet ${meta.courseCode}…`} />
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
        <EmptyState
          icon={<AlertCircle size={28} />}
          title={`Không thể tải Cheat Sheet ${meta.courseCode}`}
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
  const activeTopicTitle = topicFilter ? topicTitleById.get(topicFilter) : undefined;
  const printDateStr = formatDateVi(new Date());

  return (
    <div className="study-page study-page--wide cheatsheet-page" data-testid="cheatsheet-page">
      {/* Print-only Compact Academic A4 Header */}
      <div className="cheatsheet-print-header">
        <div>
          <h1>
            {meta.courseCode} — Cheat Sheet Ôn thi Cuối kỳ
          </h1>
          <div style={{ fontSize: '8.5pt' }}>
            {meta.nameVi} ({meta.nameEn})
          </div>
        </div>
        <div className="cheatsheet-print-header__meta">
          <div>
            In ngày: {printDateStr} · {visibleEntriesCount} mục
          </div>
          {activeChapterObj && <div>Chương {activeChapterObj.order}: {activeChapterObj.title}</div>}
          {activeTopicTitle && <div>Chủ đề: {activeTopicTitle}</div>}
          {highYieldOnly && <div>Lọc: Chỉ mục trọng tâm</div>}
        </div>
      </div>

      {/* Screen Header */}
      <header className="study-page-header no-print">
        <div className="study-page-header__row">
          <div className="study-page-header__title-group">
            <div className="study-pills">
              <SubjectBadge subjectId={subjectId} variant="short" size="sm" active />
              <span className="study-tag study-tabular">
                <FileSpreadsheet size={12} aria-hidden="true" />
                {totalEntriesCount} mục tóm tắt
              </span>
            </div>
            <h1>Cheat Sheet ôn tập &amp; in ấn</h1>
            <p className="study-section-subtitle">
              Tổng hợp mật độ cao công thức KaTeX, thuật ngữ, bảng phân biệt, quy trình thuật toán,
              mẹo làm bài và lỗi dễ nhầm. Hỗ trợ in A4 sạch sẽ.
            </p>
          </div>

          <div className="study-page-header__actions">
            <div className="study-segmented" role="group" aria-label="Bố cục số cột">
              <button
                type="button"
                className="study-segmented__btn"
                aria-pressed={columns === 2}
                onClick={() => setColumns(2)}
                title="Hiển thị 2 cột trên màn hình rộng và khi in A4"
              >
                <Columns2 size={14} aria-hidden="true" />
                2 cột
              </button>
              <button
                type="button"
                className="study-segmented__btn"
                aria-pressed={columns === 1}
                onClick={() => setColumns(1)}
                title="Hiển thị 1 cột rộng"
              >
                <Rows2 size={14} aria-hidden="true" />
                1 cột
              </button>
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
        </div>
      </header>

      {/* Search & Multi-Facet Filter Toolbar (hidden when printing) */}
      <section className="study-filter-bar no-print" aria-label="Bộ lọc Cheat Sheet">
        <div className="study-filter-bar__row">
          <div className="study-search-box">
            <Search size={16} className="study-search-box__icon" aria-hidden="true" />
            <label className="sr-only" htmlFor={`cheatsheet-search-${subjectId}`}>
              Tìm nhanh trong Cheat Sheet
            </label>
            <input
              id={`cheatsheet-search-${subjectId}`}
              type="search"
              className="study-search-box__input"
              placeholder="Tìm công thức, định nghĩa, thuật ngữ, mẹo làm bài (không cần dấu)…"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
            {searchQuery && (
              <button
                type="button"
                className="study-search-box__clear"
                aria-label="Xóa từ khóa"
                onClick={() => setSearchQuery('')}
              >
                <X size={15} aria-hidden="true" />
              </button>
            )}
          </div>

          <select
            aria-label="Lọc theo chương"
            className="study-select"
            value={chapterFilter}
            onChange={(e) => handleChapterChange(e.target.value)}
          >
            <option value="">Tất cả chương ({sortedChapters.length})</option>
            {sortedChapters.map((ch) => (
              <option key={ch.id} value={ch.id}>
                Chương {ch.order}: {ch.title}
              </option>
            ))}
          </select>

          <select
            aria-label="Lọc theo chủ đề"
            className="study-select"
            value={topicFilter}
            onChange={(e) => setTopicFilter(e.target.value)}
          >
            <option value="">Tất cả chủ đề ({availableTopics.length})</option>
            {availableTopics.map((t) => (
              <option key={t.id} value={t.id}>
                Ch.{t.chapterOrder} · {t.title}
              </option>
            ))}
          </select>

          <button
            type="button"
            className={`study-pill${highYieldOnly ? ' study-pill--active' : ''}`}
            aria-pressed={highYieldOnly}
            onClick={() => setHighYieldOnly((prev) => !prev)}
          >
            <Star size={12} aria-hidden="true" />
            Chỉ mục trọng tâm
          </button>
        </div>

        {/* 8 Entry Kind Filter Pills */}
        <div className="study-pills" role="group" aria-label="Lọc theo loại mục tóm tắt">
          <button
            type="button"
            className={`study-pill${selectedKinds.length === 0 ? ' study-pill--active' : ''}`}
            aria-pressed={selectedKinds.length === 0}
            onClick={() => setSelectedKinds([])}
          >
            Tất cả loại
          </button>
          {ENTRY_KIND_ORDER.map((kind) => {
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

        <div
          className="study-filter-bar__row"
          style={{ justifyContent: 'space-between', fontSize: 'var(--text-xs)' }}
        >
          <span className="study-tabular" style={{ color: 'var(--text-secondary)' }}>
            Đang hiển thị <strong>{visibleEntriesCount}</strong> / {totalEntriesCount} mục (khi in
            sẽ xuất đúng các mục đang lọc).
          </span>
          {hasActiveFilter && (
            <button
              type="button"
              className="study-btn study-btn--sm study-btn--tint"
              onClick={handleResetFilters}
            >
              Xóa bộ lọc
            </button>
          )}
        </div>
      </section>

      {/* Cheat Sheet Groups & High-Density Cards */}
      {filteredGroups.length === 0 ? (
        <EmptyState
          icon={<FileSpreadsheet size={28} />}
          title="Không có mục Cheat Sheet nào khớp bộ lọc"
          description={
            hasActiveFilter
              ? 'Thử bỏ bớt điều kiện lọc hoặc tìm bằng từ khóa khác.'
              : 'Học phần này chưa có mục Cheat Sheet nào.'
          }
          action={
            hasActiveFilter ? (
              <button
                type="button"
                className="study-btn study-btn--primary"
                onClick={handleResetFilters}
              >
                Hiển thị tất cả mục
              </button>
            ) : undefined
          }
        />
      ) : (
        filteredGroups.map((group) => {
          const chMeta = group.chapterId ? chapterMetaById.get(group.chapterId) : undefined;
          return (
            <section
              key={group.key}
              className="cheatsheet-group"
              aria-labelledby={`cs-group-${group.key}`}
            >
              <div className="cheatsheet-group-heading">
                <div className="min-w-0">
                  {chMeta && (
                    <span className="study-eyebrow" style={{ display: 'block' }}>
                      Chương {chMeta.order} · {chMeta.title}
                    </span>
                  )}
                  <h2 id={`cs-group-${group.key}`} className="study-section-title">
                    {group.groupTitle}
                  </h2>
                </div>
                <span className="study-tag study-tabular no-print">
                  {group.entries.length} mục
                </span>
              </div>

              <div
                className={`cheatsheet-grid${columns === 2 ? ' cheatsheet-grid--2' : ''}`}
              >
                {group.entries.map((entry) => {
                  const kMeta = ENTRY_KIND_META[entry.kind];
                  const srcMat = entry.sourceRef
                    ? materialMap.get(entry.sourceRef.materialId)
                    : undefined;
                  const srcAccess = srcMat ? resolveMaterialAccess(srcMat) : null;

                  const figMat = entry.figureRef?.sourceRef
                    ? materialMap.get(entry.figureRef.sourceRef.materialId)
                    : undefined;
                  const figSourceHref = entry.figureRef?.sourceRef
                    ? routes.subjectMaterial(subjectId, entry.figureRef.sourceRef.materialId, {
                        page: entry.figureRef.sourceRef.pdfPage,
                        returnTo: currentReturnTo,
                        returnLabel: `Cheat Sheet ${meta.courseCode}`,
                      })
                    : undefined;

                  return (
                    <article
                      key={entry.id}
                      className={`cheatsheet-card cheat-card ${kMeta.cardModifier}`.trim()}
                    >
                      <div className="cheatsheet-card__head">
                        <h3 className="cheatsheet-card__title prose-safe">{entry.title}</h3>
                        <div className="study-pills" style={{ flexShrink: 0, gap: '0.25rem' }}>
                          {entry.highYield && (
                            <span
                              className="study-tag study-tag--warning"
                              title="Kiến thức trọng tâm hay gặp trong đề cuối kỳ"
                            >
                              <Star size={10} aria-hidden="true" />
                              Trọng tâm
                            </span>
                          )}
                          <span className={kMeta.tagClass}>{kMeta.label}</span>
                        </div>
                      </div>

                      <div
                        className="prose-safe"
                        style={{ fontSize: 'var(--text-sm)', lineHeight: 1.58 }}
                      >
                        <MathText text={entry.body} />
                      </div>

                      {entry.latex && (
                        <div className="cheatsheet-card__formula math-scroll">
                          <MathText text={wrapDisplayLatex(entry.latex)} />
                        </div>
                      )}

                      {entry.tableData && (
                        <div className="table-scroll">
                          <table>
                            {entry.tableData.caption && (
                              <caption
                                style={{
                                  captionSide: 'bottom',
                                  fontSize: 'var(--text-xs)',
                                  color: 'var(--text-muted)',
                                  padding: 'var(--space-1)',
                                }}
                              >
                                {entry.tableData.caption}
                              </caption>
                            )}
                            <thead>
                              <tr>
                                {entry.tableData.headers.map((header, hIdx) => (
                                  <th key={hIdx} scope="col">
                                    <MathText text={header} inline />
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
                                        <MathText text={String(cell)} inline />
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
                        <figure style={{ margin: 0 }}>
                          <pre className="cheatsheet-card__code">
                            <code>{entry.codeBlock.code}</code>
                          </pre>
                          {entry.codeBlock.caption && (
                            <figcaption
                              style={{
                                fontSize: 'var(--text-xs)',
                                color: 'var(--text-muted)',
                                marginTop: 4,
                              }}
                            >
                              {entry.codeBlock.caption}
                            </figcaption>
                          )}
                        </figure>
                      )}

                      {entry.figureRef && (
                        <FigureViewer
                          src={entry.figureRef.src}
                          alt={entry.figureRef.alt}
                          caption={entry.figureRef.caption}
                          kind={entry.figureRef.kind}
                          isDerivative={entry.figureRef.isDerivative}
                          size="compact"
                          sourceRef={
                            entry.figureRef.sourceRef
                              ? `${figMat?.displayTitle ?? entry.figureRef.sourceRef.materialId}${
                                  entry.figureRef.sourceRef.pdfPage
                                    ? ` · tr. ${entry.figureRef.sourceRef.pdfPage}`
                                    : ''
                                }`
                              : undefined
                          }
                          onOpenSource={
                            figSourceHref ? () => navigate(figSourceHref) : undefined
                          }
                        />
                      )}

                      {(entry.sourceRef || (entry.tags && entry.tags.length > 0)) && (
                        <footer className="cheatsheet-card__footer">
                          {entry.sourceRef ? (
                            <SourceLinkChip
                              subjectId={subjectId}
                              materialId={entry.sourceRef.materialId}
                              title={srcMat?.displayTitle ?? entry.sourceRef.materialId}
                              page={entry.sourceRef.pdfPage}
                              printedPage={entry.sourceRef.printedPage}
                              section={entry.sourceRef.section}
                              returnTo={currentReturnTo}
                              returnLabel={`Cheat Sheet ${meta.courseCode}`}
                              to={routes.subjectMaterial(subjectId, entry.sourceRef.materialId, {
                                page: entry.sourceRef.pdfPage,
                                returnTo: currentReturnTo,
                                returnLabel: `Cheat Sheet ${meta.courseCode}`,
                              })}
                              unavailable={srcAccess ? !srcAccess.viewable : false}
                              unavailableReason={srcAccess?.noteVi}
                            />
                          ) : (
                            <span />
                          )}

                          {entry.tags && entry.tags.length > 0 && (
                            <div className="study-pills no-print" style={{ gap: '0.25rem' }}>
                              {entry.tags.slice(0, 3).map((tag) => (
                                <span key={tag} className="study-tag">
                                  #{tag}
                                </span>
                              ))}
                            </div>
                          )}
                        </footer>
                      )}
                    </article>
                  );
                })}
              </div>
            </section>
          );
        })
      )}
    </div>
  );
}
