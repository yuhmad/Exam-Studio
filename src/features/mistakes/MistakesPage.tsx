import {
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
} from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  CircleAlert,
  CircleHelp,
  Clock,
  ExternalLink,
  GitCompareArrows,
  Play,
  RefreshCw,
  RotateCcw,
  Save,
  Search,
  SlidersHorizontal,
  StickyNote,
  X,
  XCircle,
} from 'lucide-react';
import { useApp } from '@/app/AppContext';
import { parseSubjectId, routes } from '@/app/routes';
import { useSubjectPack } from '@/app/useSubjectPack';
import { EmptyState } from '@/components/EmptyState';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { MathText } from '@/components/MathText';
import { SectionTabs, type SectionTabItem } from '@/components/SectionTabs';
import { SourceLinkChip } from '@/components/SourceLinkChip';
import { SourceTriggerButton } from '@/components/SourceTriggerButton';
import {
  SourceViewerSplitLayout,
  useSourceViewer,
} from '@/components/SourceViewerSplitLayout';
import { resolveMaterialAccess } from '@/core/engine/packLoader';
import { resolveQuestionSources } from '@/core/engine/sourceViewer';
import type {
  Chapter,
  MaterialRecord,
  MistakeRecord,
  Question,
  QuestionOption,
  SubjectId,
  SubjectPack,
  Topic,
} from '@/core/types';
import {
  formatDateVi,
  matchesVietnameseSearch,
  normalizeNfc,
} from '@/core/utils';
import {
  sanitizeStudentText,
  stripSubjectPrefix,
  VERIFICATION_LABELS,
} from '@/core/utils/studentText';
import { db } from '@/storage/db';
import '../library-notes.css';
import '../review-v11.css';

type MistakeTab = 'active' | 'resolved' | 'all';
type MistakeSort = 'most_wrong' | 'most_recent';

interface BookmarkCountState {
  readonly subjectId: SubjectId;
  readonly count?: number;
}

function formatTimestampVi(ms: number): string {
  const date = new Date(ms);
  if (Number.isNaN(date.getTime())) return '';
  const hh = String(date.getHours()).padStart(2, '0');
  const mm = String(date.getMinutes()).padStart(2, '0');
  return `${hh}:${mm} · ${formatDateVi(date)}`;
}

function buildChapterLabel(
  ch: Chapter | undefined,
  subjectId: SubjectId,
): string {
  if (!ch) return 'Chưa phân chương';
  const cleanTitle = sanitizeStudentText(
    stripSubjectPrefix(normalizeNfc(ch.title), subjectId),
  );
  return `Chương ${ch.order}: ${cleanTitle}`;
}

function resolveOptionsByIds(
  question: Question,
  ids: readonly string[],
): { found: QuestionOption[]; missingCount: number } {
  const byId = new Map(question.options.map((opt) => [opt.id, opt]));
  const found: QuestionOption[] = [];
  let missingCount = 0;
  for (const id of ids) {
    const opt = byId.get(id);
    if (opt) {
      found.push(opt);
    } else {
      missingCount += 1;
    }
  }
  return { found, missingCount };
}

export interface MistakesPageProps {
  subjectId?: SubjectId;
  pack?: SubjectPack | null;
}

export function MistakesPage({
  subjectId: injectedSubjectId,
  pack: injectedPack,
}: MistakesPageProps = {}) {
  const params = useParams<{ subjectId: string }>();
  const location = useLocation();
  const { pushToast, dataVersion, bumpDataVersion } = useApp();

  const subjectId = injectedSubjectId ?? parseSubjectId(params.subjectId);
  const packResult = useSubjectPack(subjectId, {
    enabled: injectedPack === undefined,
  });
  const pack = injectedPack !== undefined ? injectedPack : packResult.pack;
  const packLoading = injectedPack !== undefined ? false : packResult.loading;
  const packError = injectedPack !== undefined ? null : packResult.error;

  const searchInputId = useId();
  const chapterSelectId = useId();
  const sortSelectId = useId();

  const loadTokenRef = useRef(0);
  const bookmarkCountTokenRef = useRef(0);
  const noteDraftsRef = useRef<Record<string, string>>({});

  const [records, setRecords] = useState<MistakeRecord[]>([]);
  const [recordsLoading, setRecordsLoading] = useState(true);
  const [bookmarkCount, setBookmarkCount] = useState<BookmarkCountState | null>(null);
  const [activeTab, setActiveTab] = useState<MistakeTab>('active');
  const [chapterFilter, setChapterFilter] = useState<string>('ALL');
  const [sortBy, setSortBy] = useState<MistakeSort>('most_wrong');
  const [searchQuery, setSearchQuery] = useState('');
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);

  const [noteDrafts, setNoteDrafts] = useState<Record<string, string>>({});
  const [editingNoteIds, setEditingNoteIds] = useState<Record<string, boolean>>({});
  const [savingNoteIds, setSavingNoteIds] = useState<Record<string, boolean>>({});
  const [savedNoticeIds, setSavedNoticeIds] = useState<Record<string, boolean>>({});
  const [expandedExplanations, setExpandedExplanations] = useState<
    Record<string, boolean>
  >({});

  noteDraftsRef.current = noteDrafts;

  // Strict subject isolation on switch
  useEffect(() => {
    setRecords([]);
    setActiveTab('active');
    setChapterFilter('ALL');
    setSortBy('most_wrong');
    setSearchQuery('');
    setMobileFiltersOpen(false);
    setNoteDrafts({});
    setEditingNoteIds({});
    setSavingNoteIds({});
    setSavedNoticeIds({});
    setExpandedExplanations({});
  }, [subjectId]);

  const loadMistakes = useCallback(async () => {
    loadTokenRef.current += 1;
    const token = loadTokenRef.current;

    if (!subjectId) {
      setRecords([]);
      setRecordsLoading(false);
      return;
    }

    setRecordsLoading(true);
    try {
      const rows = await db.mistakes
        .where('subjectId')
        .equals(subjectId)
        .toArray();
      if (loadTokenRef.current !== token) return;
      const scoped = rows.filter((r) => r.subjectId === subjectId);
      setRecords(scoped);
      setNoteDrafts((prev) => {
        const next: Record<string, string> = {};
        for (const r of scoped) {
          next[r.id] = prev[r.id] !== undefined ? prev[r.id]! : r.personalNote;
        }
        return next;
      });
    } catch {
      if (loadTokenRef.current !== token) return;
      setRecords([]);
    } finally {
      if (loadTokenRef.current === token) {
        setRecordsLoading(false);
      }
    }
  }, [subjectId]);

  useEffect(() => {
    void loadMistakes();
  }, [loadMistakes, dataVersion]);

  // Independent numeric count only for the shared SectionTabs switcher
  useEffect(() => {
    bookmarkCountTokenRef.current += 1;
    const token = bookmarkCountTokenRef.current;
    if (!subjectId) {
      setBookmarkCount(null);
      return;
    }
    void db.bookmarks
      .where('subjectId')
      .equals(subjectId)
      .count()
      .then((count) => {
        if (bookmarkCountTokenRef.current !== token) return;
        setBookmarkCount({ subjectId, count });
      })
      .catch(() => {
        if (bookmarkCountTokenRef.current !== token) return;
        setBookmarkCount({ subjectId });
      });
  }, [subjectId, dataVersion]);

  const lookups = useMemo(() => {
    const questionsById = new Map<string, Question>();
    const chaptersById = new Map<string, Chapter>();
    const topicsById = new Map<string, Topic>();
    const materialsById = new Map<string, MaterialRecord>();

    if (pack && subjectId) {
      for (const ch of pack.chapters) {
        if (ch.subjectId !== subjectId) continue;
        chaptersById.set(ch.id, ch);
        for (const tp of ch.topics) {
          if (tp.subjectId === subjectId) {
            topicsById.set(tp.id, tp);
          }
        }
      }
      for (const q of pack.questions) {
        if (q.subjectId === subjectId) {
          questionsById.set(q.id, q);
        }
      }
      for (const m of pack.materials) {
        if (m.subjectId === subjectId) {
          materialsById.set(m.materialId, m);
        }
      }
    }

    return { questionsById, chaptersById, topicsById, materialsById };
  }, [pack, subjectId]);

  const sortedChapters = useMemo(() => {
    return Array.from(lookups.chaptersById.values()).sort(
      (a, b) => a.order - b.order,
    );
  }, [lookups.chaptersById]);

  const counts = useMemo(() => {
    let active = 0;
    let resolved = 0;
    for (const r of records) {
      if (r.reviewStatus === 'resolved') {
        resolved += 1;
      } else {
        active += 1;
      }
    }
    return { active, resolved, all: records.length };
  }, [records]);

  const filteredRecords = useMemo(() => {
    const matched = records.filter((rec) => {
      if (activeTab === 'active' && rec.reviewStatus === 'resolved') {
        return false;
      }
      if (activeTab === 'resolved' && rec.reviewStatus !== 'resolved') {
        return false;
      }
      const q = lookups.questionsById.get(rec.questionId);
      const effectiveChapterId = q?.chapterId ?? rec.chapterId;
      if (chapterFilter !== 'ALL' && effectiveChapterId !== chapterFilter) {
        return false;
      }
      if (searchQuery.trim().length > 0) {
        const ch = lookups.chaptersById.get(effectiveChapterId);
        const tp = lookups.topicsById.get(q?.topicId ?? rec.topicId);
        const currentNote = noteDrafts[rec.id] ?? rec.personalNote;
        const haystack = [
          q?.stem ?? '',
          ...(q?.options.map((o) => o.text) ?? []),
          ...(q?.tags ?? []),
          ch?.title ?? '',
          tp?.title ?? '',
          currentNote,
        ].join(' ');
        if (!matchesVietnameseSearch(haystack, searchQuery)) {
          return false;
        }
      }
      return true;
    });

    return matched.slice().sort((a, b) => {
      if (sortBy === 'most_wrong') {
        if (b.wrongCount !== a.wrongCount) return b.wrongCount - a.wrongCount;
        return b.lastWrongAt - a.lastWrongAt;
      }
      if (b.lastWrongAt !== a.lastWrongAt) return b.lastWrongAt - a.lastWrongAt;
      return b.wrongCount - a.wrongCount;
    });
  }, [
    records,
    activeTab,
    chapterFilter,
    searchQuery,
    sortBy,
    lookups,
    noteDrafts,
  ]);

  const handleOpenNoteEditor = useCallback((rec: MistakeRecord) => {
    setNoteDrafts((prev) => ({
      ...prev,
      [rec.id]: prev[rec.id] !== undefined ? prev[rec.id]! : rec.personalNote,
    }));
    setEditingNoteIds((prev) => ({ ...prev, [rec.id]: true }));
  }, []);

  const handleCancelNoteEditor = useCallback((rec: MistakeRecord) => {
    setNoteDrafts((prev) => ({ ...prev, [rec.id]: rec.personalNote }));
    setEditingNoteIds((prev) => {
      const copy = { ...prev };
      delete copy[rec.id];
      return copy;
    });
  }, []);

  const handleSaveNote = useCallback(
    async (rec: MistakeRecord, showToastOnSave: boolean) => {
      const draft = noteDraftsRef.current[rec.id] ?? rec.personalNote;
      if (draft === rec.personalNote) {
        setEditingNoteIds((prev) => {
          const copy = { ...prev };
          delete copy[rec.id];
          return copy;
        });
        return;
      }
      setSavingNoteIds((prev) => ({ ...prev, [rec.id]: true }));
      try {
        const now = Date.now();
        const latest = await db.mistakes.get(rec.id);
        if (!latest || latest.subjectId !== rec.subjectId) return;
        const updated: MistakeRecord = {
          ...latest,
          personalNote: draft,
          updatedAt: now,
        };
        await db.mistakes.put(updated);
        setRecords((prev) =>
          prev.map((item) => (item.id === rec.id ? updated : item)),
        );
        setEditingNoteIds((prev) => {
          const copy = { ...prev };
          delete copy[rec.id];
          return copy;
        });
        setSavedNoticeIds((prev) => ({ ...prev, [rec.id]: true }));
        window.setTimeout(() => {
          setSavedNoticeIds((prev) => {
            if (!prev[rec.id]) return prev;
            const copy = { ...prev };
            delete copy[rec.id];
            return copy;
          });
        }, 2000);
        if (showToastOnSave) {
          pushToast({
            tone: 'success',
            title: 'Đã lưu ghi chú cá nhân',
            durationMs: 2200,
          });
        }
      } catch (err) {
        pushToast({
          tone: 'error',
          title: 'Không thể lưu ghi chú',
          description: err instanceof Error ? err.message : 'Vui lòng thử lại.',
        });
      } finally {
        setSavingNoteIds((prev) => {
          const copy = { ...prev };
          delete copy[rec.id];
          return copy;
        });
      }
    },
    [pushToast],
  );

  const handleToggleResolved = useCallback(
    async (rec: MistakeRecord) => {
      const nextResolved = rec.reviewStatus !== 'resolved';
      try {
        const now = Date.now();
        const latest = await db.mistakes.get(rec.id);
        if (!latest || latest.subjectId !== rec.subjectId) return;
        const nextRecord: MistakeRecord = {
          ...latest,
          reviewStatus: nextResolved ? 'resolved' : 'reviewing',
          ...(nextResolved ? { selfMarkedResolvedAt: now } : {}),
          updatedAt: now,
        };
        if (!nextResolved) {
          delete nextRecord.selfMarkedResolvedAt;
        }
        await db.mistakes.put(nextRecord);
        setRecords((prev) =>
          prev.map((item) => (item.id === rec.id ? nextRecord : item)),
        );
        bumpDataVersion();
        pushToast({
          tone: nextResolved ? 'success' : 'info',
          title: nextResolved
            ? 'Đã đánh dấu khắc phục'
            : 'Đã chuyển về cần ôn lại',
          durationMs: 2400,
        });
      } catch (err) {
        pushToast({
          tone: 'error',
          title: 'Không thể cập nhật trạng thái',
          description: err instanceof Error ? err.message : 'Vui lòng thử lại.',
        });
      }
    },
    [bumpDataVersion, pushToast],
  );

  const sourceViewer = useSourceViewer({
    subjectId: subjectId ?? 'it3190',
    materialsById: lookups.materialsById,
  });

  const sectionTabItems = useMemo<readonly SectionTabItem[]>(() => {
    if (!subjectId) return [];
    const savedCount =
      bookmarkCount?.subjectId === subjectId ? bookmarkCount.count : undefined;
    return [
      {
        id: 'flashcards',
        label: 'Flashcard',
        to: routes.subjectFlashcards(subjectId),
        active: false,
      },
      {
        id: 'mistakes',
        label: 'Lỗi sai',
        to: routes.subjectMistakes(subjectId),
        active: true,
        count: counts.active,
      },
      {
        id: 'bookmarks',
        label: 'Đã lưu',
        to: routes.subjectBookmarks(subjectId),
        active: false,
        count: savedCount,
      },
    ];
  }, [bookmarkCount, counts.active, subjectId]);

  const hasFilters =
    chapterFilter !== 'ALL' || searchQuery.trim().length > 0;
  const hasSecondaryFilter = chapterFilter !== 'ALL' || sortBy !== 'most_wrong';

  if (!subjectId) {
    return (
      <div className="ln-page rv-page">
        <h1 className="rv-sr-only">Sổ tay lỗi sai</h1>
        <h2 className="rv-sr-only">Thông báo</h2>
        <EmptyState
          title="Không tìm thấy học phần"
          description="Vui lòng chọn môn học hợp lệ từ trang chủ."
          action={
            <Link to={routes.home()} className="ln-btn ln-btn--primary">
              Về trang chủ
            </Link>
          }
        />
      </div>
    );
  }

  const currentReturnTo = `${location.pathname}${location.search}`;
  const retryMistakesHref = `${routes.subjectPractice(subjectId)}?mode=mistakes`;

  return (
    <div className="ln-page rv-page">
      <SectionTabs items={sectionTabItems} ariaLabel="Khu vực ôn lại" />

      <header className="rv-header">
        <div className="rv-header__text">
          <h1 className="rv-title">Sổ tay lỗi sai</h1>
          <p className="rv-subtitle">
            Các câu bạn trả lời sai khi luyện tập và thi thử được gom lại tại đây để xem lại.
          </p>
        </div>
        {counts.active > 0 && (
          <div className="rv-header__action">
            <Link to={retryMistakesHref} className="ln-btn ln-btn--primary">
              <Play size={15} aria-hidden="true" />
              <span>Luyện lại câu sai</span>
            </Link>
          </div>
        )}
      </header>

      {records.length > 0 && (
        <section className="rv-controls" aria-label="Lọc và phân loại lỗi sai">
          <h2 className="rv-sr-only">Bộ lọc sổ tay lỗi sai</h2>
          <div className="ln-tabs" role="tablist" aria-label="Trạng thái lỗi sai">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'active'}
              className={`ln-tab ${activeTab === 'active' ? 'ln-tab--active' : ''}`}
              onClick={() => setActiveTab('active')}
            >
              <span>Cần khắc phục</span>
              <span className="ln-tab__count">{counts.active}</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'resolved'}
              className={`ln-tab ${activeTab === 'resolved' ? 'ln-tab--active' : ''}`}
              onClick={() => setActiveTab('resolved')}
            >
              <span>Đã khắc phục</span>
              <span className="ln-tab__count">{counts.resolved}</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'all'}
              className={`ln-tab ${activeTab === 'all' ? 'ln-tab--active' : ''}`}
              onClick={() => setActiveTab('all')}
            >
              <span>Tất cả</span>
              <span className="ln-tab__count">{counts.all}</span>
            </button>
          </div>

          <div className="rv-filter-bar">
            <div className="rv-filter-bar__main">
              <div className="ln-search-wrap">
                <Search size={16} className="ln-search-icon" aria-hidden="true" />
                <label htmlFor={searchInputId} className="rv-sr-only">
                  Tìm kiếm câu lỗi sai
                </label>
                <input
                  id={searchInputId}
                  type="search"
                  className="ln-search-input"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Tìm theo đề bài, đáp án, ghi chú hoặc chương…"
                />
                {searchQuery.length > 0 && (
                  <button
                    type="button"
                    className="ln-search-clear"
                    onClick={() => setSearchQuery('')}
                    aria-label="Xóa từ khóa tìm kiếm"
                  >
                    <X size={15} aria-hidden="true" />
                  </button>
                )}
              </div>

              <button
                type="button"
                className={`rv-tool-btn rv-mobile-filter-toggle${
                  mobileFiltersOpen || hasSecondaryFilter ? ' is-active' : ''
                }`}
                aria-expanded={mobileFiltersOpen}
                aria-controls="rv-mistakes-selects"
                onClick={() => setMobileFiltersOpen((prev) => !prev)}
              >
                <SlidersHorizontal size={14} aria-hidden="true" />
                <span>Lọc</span>
                {hasSecondaryFilter && <span className="rv-tool-btn__dot" aria-hidden="true" />}
              </button>

              <div
                id="rv-mistakes-selects"
                className={`rv-filter-bar__selects${mobileFiltersOpen ? ' is-open' : ''}`}
              >
                <label htmlFor={chapterSelectId} className="rv-sr-only">
                  Lọc theo chương
                </label>
                <select
                  id={chapterSelectId}
                  className="ln-select"
                  value={chapterFilter}
                  onChange={(e) => setChapterFilter(e.target.value)}
                >
                  <option value="ALL">Tất cả chương</option>
                  {sortedChapters.map((ch) => (
                    <option key={ch.id} value={ch.id}>
                      {buildChapterLabel(ch, subjectId)}
                    </option>
                  ))}
                </select>

                <label htmlFor={sortSelectId} className="rv-sr-only">
                  Sắp xếp theo
                </label>
                <select
                  id={sortSelectId}
                  className="ln-select"
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as MistakeSort)}
                >
                  <option value="most_wrong">Sai nhiều nhất</option>
                  <option value="most_recent">Mới sai gần đây</option>
                </select>
              </div>
            </div>

            {hasFilters && (
              <div>
                <button
                  type="button"
                  className="rv-link-btn"
                  onClick={() => {
                    setChapterFilter('ALL');
                    setSearchQuery('');
                  }}
                >
                  <RotateCcw size={13} aria-hidden="true" />
                  <span>Xóa bộ lọc</span>
                </button>
              </div>
            )}
          </div>
        </section>
      )}

      <section aria-label="Danh sách lỗi sai">
        <h2 className="rv-sr-only">Danh sách lỗi sai</h2>
        {packLoading || recordsLoading ? (
          <div className="ln-q-list" aria-busy="true" aria-label="Đang tải sổ tay lỗi sai">
            <LoadingSkeleton variant="question" />
            <LoadingSkeleton variant="question" />
          </div>
        ) : packError ? (
          <EmptyState
            icon={<AlertTriangle size={28} />}
            title="Không thể tải ngân hàng câu hỏi"
            description={packError}
            action={
              <button
                type="button"
                className="ln-btn ln-btn--primary"
                onClick={packResult.retry}
              >
                <RefreshCw size={15} aria-hidden="true" />
                <span>Thử lại</span>
              </button>
            }
          />
        ) : records.length === 0 ? (
          <EmptyState
            icon={<CheckCircle2 size={28} />}
            title="Chưa có lỗi sai nào"
            description="Khi bạn làm sai câu hỏi trong luyện tập hoặc thi thử, câu hỏi sẽ tự động hiện tại đây để bạn đối chiếu và ôn lại."
            action={
              <Link
                to={routes.subjectPractice(subjectId)}
                className="ln-btn ln-btn--primary"
              >
                Bắt đầu luyện tập
              </Link>
            }
          />
        ) : filteredRecords.length === 0 ? (
          <EmptyState
            icon={<Search size={26} />}
            title={
              activeTab === 'active' && !hasFilters
                ? 'Bạn đã khắc phục hết các câu sai hiện tại'
                : activeTab === 'resolved' && !hasFilters
                  ? 'Chưa có câu nào đã khắc phục'
                  : 'Không có câu nào khớp bộ lọc'
            }
            description={
              activeTab === 'active' && !hasFilters
                ? 'Chuyển sang tab Đã khắc phục nếu bạn muốn xem lại ghi chú cũ.'
                : 'Thử chọn tab khác, đổi chương hoặc xóa từ khóa tìm kiếm.'
            }
            action={
              hasFilters ? (
                <button
                  type="button"
                  className="ln-btn ln-btn--primary"
                  onClick={() => {
                    setChapterFilter('ALL');
                    setSearchQuery('');
                  }}
                >
                  <RotateCcw size={14} aria-hidden="true" />
                  <span>Xóa bộ lọc</span>
                </button>
              ) : activeTab !== 'all' ? (
                <button
                  type="button"
                  className="ln-btn"
                  onClick={() => setActiveTab('all')}
                >
                  Xem tất cả ({counts.all})
                </button>
              ) : undefined
            }
          />
        ) : (
          <SourceViewerSplitLayout
            subjectId={subjectId}
            controller={sourceViewer}
            showPreCheckAnswerNotice={false}
          >
          <div className="ln-q-list">
            {filteredRecords.map((rec) => {
              const question = lookups.questionsById.get(rec.questionId);
              const qSources = question
                ? resolveQuestionSources(question, lookups.materialsById, {
                    includeAnswerProvenance: true,
                  })
                : null;
              const chapter = lookups.chaptersById.get(
                question?.chapterId ?? rec.chapterId,
              );
              const topic = lookups.topicsById.get(
                question?.topicId ?? rec.topicId,
              );
              const isResolved = rec.reviewStatus === 'resolved';
              const isReviewing = rec.reviewStatus === 'reviewing';
              const savedNote = rec.personalNote.trim();
              const isEditingNote = Boolean(editingNoteIds[rec.id]);
              const draftNote = noteDrafts[rec.id] ?? rec.personalNote;
              const isDirty = draftNote !== rec.personalNote;
              const isSaving = Boolean(savingNoteIds[rec.id]);
              const showSaved = Boolean(savedNoticeIds[rec.id]);
              const isExplOpen = Boolean(expandedExplanations[rec.id]);
              const openQuestionHref = routes.subjectPractice(subjectId, {
                question: rec.questionId,
              });

              const chosenResolved = question
                ? resolveOptionsByIds(question, rec.lastSelectedOptionIds)
                : null;
              const correctResolved = question
                ? resolveOptionsByIds(question, question.correctOptionIds)
                : null;

              const cleanTopic = topic
                ? sanitizeStudentText(
                    stripSubjectPrefix(normalizeNfc(topic.title), subjectId),
                  )
                : '';

              return (
                <article
                  key={rec.id}
                  className={`ln-q-card rv-card${isResolved ? ' ln-q-card--resolved' : ''}`}
                >
                  <div className="rv-card__meta-row">
                    <div className="rv-card__meta-left">
                      <span
                        className={`rv-wrong-count${
                          isResolved ? ' rv-wrong-count--resolved' : ''
                        }`}
                      >
                        Sai {rec.wrongCount} lần
                      </span>
                      {activeTab === 'all' && (
                        <>
                          <span aria-hidden="true">·</span>
                          <span
                            className={`rv-status-text${
                              isResolved ? ' rv-status-text--resolved' : ''
                            }`}
                          >
                            {isResolved
                              ? 'Đã khắc phục'
                              : isReviewing
                                ? 'Cần ôn lại'
                                : 'Cần khắc phục'}
                          </span>
                        </>
                      )}
                      {question && (
                        <>
                          <span aria-hidden="true">·</span>
                          <span
                            className={
                              question.verificationStatus === 'PROVISIONAL'
                                ? 'rv-verify-note rv-verify-note--provisional'
                                : question.verificationStatus === 'CONFLICTING'
                                  ? 'rv-verify-note rv-verify-note--conflicting'
                                  : question.verificationStatus === 'UNVERIFIED'
                                    ? 'rv-verify-note rv-verify-note--unverified'
                                    : 'rv-verify-note'
                            }
                          >
                            {VERIFICATION_LABELS[question.verificationStatus]}
                          </span>
                        </>
                      )}
                    </div>

                    <div className="rv-card__meta-right">
                      {qSources && (
                        <SourceTriggerButton
                          label={qSources.triggerLabel}
                          active={sourceViewer.isQuestionOpen(qSources.questionId)}
                          title={qSources.targets[0]?.optionLabel}
                          onClick={() => sourceViewer.toggleForQuestion(qSources)}
                        />
                      )}
                      <Clock size={12} aria-hidden="true" />
                      <span>{formatTimestampVi(rec.lastWrongAt)}</span>
                    </div>
                  </div>

                  <div className="rv-card__chapter">
                    <strong>{buildChapterLabel(chapter, subjectId)}</strong>
                    {cleanTopic && <span> · {cleanTopic}</span>}
                  </div>

                  {question ? (
                    <>
                      <div className="rv-card__stem rv-math-wrap">
                        <MathText text={sanitizeStudentText(question.stem)} />
                      </div>

                      <div className="ln-compare-grid">
                        <div className="ln-option-box ln-option-box--wrong">
                          <span className="ln-option-box__title">
                            <XCircle size={14} aria-hidden="true" />
                            <span>Lựa chọn của bạn</span>
                          </span>
                          {chosenResolved &&
                          (chosenResolved.found.length > 0 ||
                            chosenResolved.missingCount > 0) ? (
                            <ul className="ln-option-list">
                              {chosenResolved.found.map((opt) => (
                                <li key={opt.id} className="ln-option-item">
                                  <span className="ln-option-letter">{opt.label}</span>
                                  <span className="rv-math-wrap">
                                    <MathText text={sanitizeStudentText(opt.text)} inline />
                                  </span>
                                </li>
                              ))}
                              {chosenResolved.missingCount > 0 && (
                                <li className="ln-option-item ln-muted">
                                  Phương án trước đó không còn trong phiên bản câu hỏi hiện tại.
                                </li>
                              )}
                            </ul>
                          ) : (
                            <span className="ln-muted">Chưa chọn phương án</span>
                          )}
                        </div>

                        {question.verificationStatus === 'VERIFIED' ? (
                          <div className="ln-option-box ln-option-box--correct">
                            <span className="ln-option-box__title">
                              <CheckCircle2 size={14} aria-hidden="true" />
                              <span>Đáp án đúng</span>
                            </span>
                            <ul className="ln-option-list">
                              {(correctResolved?.found ?? []).map((opt) => (
                                <li key={opt.id} className="ln-option-item">
                                  <span className="ln-option-letter">{opt.label}</span>
                                  <span className="rv-math-wrap">
                                    <MathText text={sanitizeStudentText(opt.text)} inline />
                                  </span>
                                </li>
                              ))}
                            </ul>
                          </div>
                        ) : question.verificationStatus === 'PROVISIONAL' ? (
                          <div className="ln-option-box ln-option-box--provisional">
                            <span className="ln-option-box__title">
                              <CircleAlert size={14} aria-hidden="true" />
                              <span>{VERIFICATION_LABELS.PROVISIONAL}</span>
                            </span>
                            <ul className="ln-option-list">
                              {(correctResolved?.found ?? []).map((opt) => (
                                <li key={opt.id} className="ln-option-item">
                                  <span className="ln-option-letter">{opt.label}</span>
                                  <span className="rv-math-wrap">
                                    <MathText text={sanitizeStudentText(opt.text)} inline />
                                  </span>
                                </li>
                              ))}
                            </ul>
                          </div>
                        ) : question.verificationStatus === 'CONFLICTING' ? (
                          <div className="ln-option-box ln-option-box--conflicting">
                            <span className="ln-option-box__title">
                              <GitCompareArrows size={14} aria-hidden="true" />
                              <span>{VERIFICATION_LABELS.CONFLICTING}</span>
                            </span>
                            <span className="ln-muted">
                              Các nguồn tài liệu hiện có đáp án khác nhau. Mở câu hỏi để đối chiếu chi tiết.
                            </span>
                          </div>
                        ) : (
                          <div className="ln-option-box ln-option-box--unverified">
                            <span className="ln-option-box__title">
                              <CircleHelp size={14} aria-hidden="true" />
                              <span>{VERIFICATION_LABELS.UNVERIFIED}</span>
                            </span>
                            <span className="ln-muted">
                              Chưa có đáp án xác nhận. Vui lòng đối chiếu trực tiếp với tài liệu gốc.
                            </span>
                          </div>
                        )}
                      </div>

                      {isExplOpen && (
                        <div className="ln-explanation-snippet rv-math-wrap">
                          <MathText text={sanitizeStudentText(question.explanation.summary)} />
                          {question.explanation.keyTakeaway && (
                            <p className="rv-explanation-takeaway">
                              <strong>Điểm cần nhớ: </strong>
                              <MathText
                                text={sanitizeStudentText(question.explanation.keyTakeaway)}
                                inline
                              />
                            </p>
                          )}
                        </div>
                      )}

                      {question.sourceRefs.length > 0 && (
                        <div className="ln-q-card__sources">
                          {question.sourceRefs.map((ref, idx) => {
                            const mat = lookups.materialsById.get(ref.materialId);
                            const access = mat ? resolveMaterialAccess(mat) : null;
                            const label = mat
                              ? sanitizeStudentText(
                                  stripSubjectPrefix(normalizeNfc(mat.displayTitle), subjectId),
                                )
                              : 'Tài liệu gốc';
                            const href = routes.subjectMaterial(
                              subjectId,
                              ref.materialId,
                              {
                                page: ref.pdfPage,
                                returnTo: currentReturnTo,
                                returnLabel: 'Sổ tay lỗi sai',
                              },
                            );
                            return (
                              <SourceLinkChip
                                key={`${ref.materialId}-${ref.pdfPage ?? idx}-${idx}`}
                                subjectId={subjectId}
                                materialId={ref.materialId}
                                title={label}
                                page={ref.pdfPage}
                                printedPage={ref.printedPage}
                                questionNumber={ref.originalQuestionNumber}
                                section={ref.section}
                                to={href}
                                returnTo={currentReturnTo}
                                returnLabel="Sổ tay lỗi sai"
                                onClick={
                                  qSources && qSources.targets.length > 0
                                    ? (e) => {
                                        e.preventDefault();
                                        sourceViewer.openForQuestion(qSources, ref);
                                      }
                                    : undefined
                                }
                                unavailable={access ? !access.viewable : false}
                                unavailableReason={access?.noteVi}
                              />
                            );
                          })}
                        </div>
                      )}
                    </>
                  ) : (
                    <div className="ln-banner ln-banner--warning">
                      <div className="ln-banner__body">
                        <AlertTriangle
                          size={16}
                          className="ln-banner__icon"
                          aria-hidden="true"
                        />
                        <span>
                          Câu hỏi này không còn trong gói dữ liệu hiện tại. Ghi chú cá nhân của bạn
                          vẫn được giữ lại bên dưới.
                        </span>
                      </div>
                    </div>
                  )}

                  {/* Collapsed personal note disclosure */}
                  <div className="rv-note">
                    {isEditingNote ? (
                      <div className="rv-note-editor-box">
                        <div className="ln-note-editor__head">
                          <label htmlFor={`mistake-note-${rec.id}`} className="ln-label">
                            Ghi chú cá nhân
                          </label>
                          {isSaving ? (
                            <span className="ln-save-status">Đang lưu…</span>
                          ) : isDirty ? (
                            <span className="ln-save-status ln-save-status--dirty">Chưa lưu</span>
                          ) : null}
                        </div>
                        <textarea
                          id={`mistake-note-${rec.id}`}
                          className="ln-textarea"
                          rows={2}
                          value={draftNote}
                          onChange={(e) => {
                            const value = e.target.value;
                            setNoteDrafts((prev) => ({ ...prev, [rec.id]: value }));
                          }}
                          onKeyDown={(e) => {
                            if (e.key === 'Escape') {
                              e.preventDefault();
                              handleCancelNoteEditor(rec);
                            } else if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
                              e.preventDefault();
                              void handleSaveNote(rec, true);
                            }
                          }}
                          placeholder="Ghi lại lỗi hay nhầm hoặc mẹo nhớ nhanh…"
                        />
                        <div className="rv-note-editor-box__actions">
                          <button
                            type="button"
                            className="ln-btn ln-btn--ghost ln-btn--sm"
                            disabled={isSaving}
                            onClick={() => handleCancelNoteEditor(rec)}
                          >
                            Hủy
                          </button>
                          <button
                            type="button"
                            className="ln-btn ln-btn--tint ln-btn--sm"
                            disabled={isSaving}
                            onClick={() => {
                              void handleSaveNote(rec, true);
                            }}
                          >
                            <Save size={13} aria-hidden="true" />
                            <span>Lưu ghi chú</span>
                          </button>
                        </div>
                      </div>
                    ) : savedNote.length > 0 ? (
                      <div className="rv-note-preview">
                        <div className="rv-note-preview__body">
                          <StickyNote
                            size={14}
                            className="rv-note-preview__icon"
                            aria-hidden="true"
                          />
                          <p className="rv-note-preview__text">{rec.personalNote}</p>
                        </div>
                        <button
                          type="button"
                          className="rv-note-toggle"
                          aria-expanded={false}
                          onClick={() => handleOpenNoteEditor(rec)}
                        >
                          Sửa ghi chú
                        </button>
                      </div>
                    ) : (
                      <div className="rv-note-editor-box__actions">
                        {showSaved && (
                          <span className="rv-note-saved">
                            <Check size={12} aria-hidden="true" />
                            <span>Đã lưu</span>
                          </span>
                        )}
                        <button
                          type="button"
                          className="rv-note-toggle"
                          aria-expanded={false}
                          style={{ marginRight: showSaved ? undefined : 'auto' }}
                          onClick={() => handleOpenNoteEditor(rec)}
                        >
                          <StickyNote size={13} aria-hidden="true" />
                          <span>Thêm ghi chú</span>
                        </button>
                      </div>
                    )}
                  </div>

                  <div className="ln-q-card__actions">
                    <div className="ln-q-card__actions-group">
                      {question && (
                        <>
                          <Link
                            to={openQuestionHref}
                            className="ln-btn ln-btn--primary ln-btn--sm"
                          >
                            <ExternalLink size={13} aria-hidden="true" />
                            <span>Luyện câu này</span>
                          </Link>
                          <button
                            type="button"
                            className="ln-btn ln-btn--sm"
                            aria-expanded={isExplOpen}
                            onClick={() =>
                              setExpandedExplanations((prev) => ({
                                ...prev,
                                [rec.id]: !prev[rec.id],
                              }))
                            }
                          >
                            {isExplOpen ? 'Ẩn giải thích' : 'Xem giải thích'}
                          </button>
                        </>
                      )}
                    </div>

                    <div className="ln-q-card__actions-group">
                      <button
                        type="button"
                        className={`ln-btn ln-btn--sm ${isResolved ? '' : 'ln-btn--success'}`}
                        onClick={() => {
                          void handleToggleResolved(rec);
                        }}
                      >
                        {isResolved ? (
                          <>
                            <RotateCcw size={13} aria-hidden="true" />
                            <span>Cần ôn lại</span>
                          </>
                        ) : (
                          <>
                            <CheckCircle2 size={13} aria-hidden="true" />
                            <span>Đánh dấu đã khắc phục</span>
                          </>
                        )}
                      </button>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
          </SourceViewerSplitLayout>
        )}
      </section>
    </div>
  );
}
