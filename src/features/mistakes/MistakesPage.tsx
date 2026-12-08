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
  ArrowRight,
  Bookmark,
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
import { SourceLinkChip } from '@/components/SourceLinkChip';
import {
  DifficultyBadge,
  SourceTypeBadge,
  VerificationBadge,
} from '@/components/StatusBadge';
import { SubjectBadge } from '@/components/SubjectBadge';
import { resolveMaterialAccess } from '@/core/engine/packLoader';
import {
  SUBJECT_REGISTRY,
  type Chapter,
  type MaterialRecord,
  type MistakeRecord,
  type Question,
  type QuestionOption,
  type SubjectId,
  type SubjectPack,
  type Topic,
} from '@/core/types';
import {
  formatDateVi,
  matchesVietnameseSearch,
  normalizeNfc,
} from '@/core/utils';
import { db } from '@/storage/db';
import '../library-notes.css';

type MistakeTab = 'active' | 'resolved' | 'all';
type MistakeSort = 'most_wrong' | 'most_recent';

function formatTimestampVi(ms: number): string {
  const date = new Date(ms);
  if (Number.isNaN(date.getTime())) return '';
  const hh = String(date.getHours()).padStart(2, '0');
  const mm = String(date.getMinutes()).padStart(2, '0');
  return `${hh}:${mm} · ${formatDateVi(date)}`;
}

function buildChapterLabel(ch: Chapter | undefined, fallbackId: string): string {
  if (!ch) return `Chương (${fallbackId})`;
  const prefix = ch.code ? `${ch.code} — ` : `Chương ${ch.order}: `;
  return `${prefix}${ch.title}`;
}

function resolveOptionsByIds(
  question: Question,
  ids: readonly string[],
): { found: QuestionOption[]; missingIds: string[] } {
  const byId = new Map(question.options.map((opt) => [opt.id, opt]));
  const found: QuestionOption[] = [];
  const missingIds: string[] = [];
  for (const id of ids) {
    const opt = byId.get(id);
    if (opt) {
      found.push(opt);
    } else {
      missingIds.push(id);
    }
  }
  return { found, missingIds };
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
  const noteDraftsRef = useRef<Record<string, string>>({});

  const [records, setRecords] = useState<MistakeRecord[]>([]);
  const [recordsLoading, setRecordsLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<MistakeTab>('active');
  const [chapterFilter, setChapterFilter] = useState<string>('ALL');
  const [sortBy, setSortBy] = useState<MistakeSort>('most_wrong');
  const [searchQuery, setSearchQuery] = useState('');

  const [noteDrafts, setNoteDrafts] = useState<Record<string, string>>({});
  const [savingNoteIds, setSavingNoteIds] = useState<Record<string, boolean>>({});
  const [savedNoticeIds, setSavedNoticeIds] = useState<Record<string, boolean>>({});
  const [expandedExplanations, setExpandedExplanations] = useState<
    Record<string, boolean>
  >({});

  // Keep ref in sync for async safety (REG-003)
  noteDraftsRef.current = noteDrafts;

  // Strict subject isolation on switch
  useEffect(() => {
    setRecords([]);
    setActiveTab('active');
    setChapterFilter('ALL');
    setSortBy('most_wrong');
    setSearchQuery('');
    setNoteDrafts({});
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
    let totalWrongAttempts = 0;
    for (const r of records) {
      totalWrongAttempts += r.wrongCount;
      if (r.reviewStatus === 'resolved') {
        resolved += 1;
      } else {
        active += 1;
      }
    }
    return {
      active,
      resolved,
      all: records.length,
      totalWrongAttempts,
    };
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
          rec.questionId,
          q?.stem ?? '',
          ...(q?.options.map((o) => o.text) ?? []),
          ...(q?.tags ?? []),
          ch?.title ?? '',
          ch?.code ?? '',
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

  const handleSaveNote = useCallback(
    async (rec: MistakeRecord, showToastOnSave: boolean) => {
      const draft = noteDraftsRef.current[rec.id] ?? rec.personalNote;
      if (draft === rec.personalNote) {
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
            : 'Đã mở lại để tiếp tục ôn',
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

  const hasFilters =
    chapterFilter !== 'ALL' || searchQuery.trim().length > 0;

  if (!subjectId) {
    return (
      <div className="ln-page">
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

  const subjectMeta = SUBJECT_REGISTRY[subjectId];
  const currentReturnTo = `${location.pathname}${location.search}`;
  const retryMistakesHref = `${routes.subjectPractice(subjectId)}?mode=mistakes`;
  const bookmarksHref = routes.subjectBookmarks(subjectId);

  return (
    <div className="ln-page">
      {/* Header */}
      <header className="ln-header">
        <div className="ln-header__main">
          <div className="ln-header__eyebrow">
            <SubjectBadge subjectId={subjectId} variant="code" size="sm" />
            <span>Ôn tập lỗi sai có trọng tâm</span>
          </div>
          <h1 className="ln-header__title">
            Sổ tay lỗi sai {subjectMeta.courseCode}
          </h1>
          <p className="ln-header__desc">
            Tự động lưu các câu bạn trả lời sai trong Luyện trắc nghiệm và Thi thử của môn{' '}
            <strong>{subjectMeta.nameVi}</strong>. Các câu chưa xác minh hoặc mâu thuẫn nguồn không
            bị tính là sai tự động.
          </p>
        </div>
        <div className="ln-header__actions">
          {counts.active > 0 && (
            <Link to={retryMistakesHref} className="ln-btn ln-btn--primary">
              <Play size={15} aria-hidden="true" />
              <span>Luyện lại {counts.active} câu chưa khắc phục</span>
            </Link>
          )}
        </div>
      </header>

      {/* Separation Link Banner to Bookmarks */}
      <div className="ln-banner ln-banner--accent" role="note">
        <div className="ln-banner__body">
          <Bookmark size={16} className="ln-banner__icon" aria-hidden="true" />
          <span>
            Câu đánh dấu được quản lý riêng tại <strong>Đánh dấu</strong> để không trộn lẫn với các
            câu làm sai tự động.
          </span>
        </div>
        <div className="ln-banner__actions">
          <Link to={bookmarksHref} className="ln-btn ln-btn--sm">
            <span>Mở Đánh dấu</span>
            <ArrowRight size={14} aria-hidden="true" />
          </Link>
        </div>
      </div>

      {/* KPI Row */}
      <section className="ln-kpi-grid" aria-label="Tóm tắt sổ tay lỗi sai">
        <div className="ln-kpi ln-kpi--error">
          <span className="ln-kpi__label">
            <XCircle size={14} aria-hidden="true" />
            Cần khắc phục
          </span>
          <span className="ln-kpi__value">{counts.active}</span>
          <span className="ln-kpi__sub">Ưu tiên luyện lại trước ngày thi</span>
        </div>
        <div className="ln-kpi ln-kpi--success">
          <span className="ln-kpi__label">
            <CheckCircle2 size={14} aria-hidden="true" />
            Đã khắc phục
          </span>
          <span className="ln-kpi__value">{counts.resolved}</span>
          <span className="ln-kpi__sub">Đã tự đánh dấu nắm vững</span>
        </div>
        <div className="ln-kpi ln-kpi--accent">
          <span className="ln-kpi__label">
            <Clock size={14} aria-hidden="true" />
            Tổng câu từng sai
          </span>
          <span className="ln-kpi__value">{counts.all}</span>
          <span className="ln-kpi__sub">
            {counts.totalWrongAttempts} lượt sai đã ghi nhận
          </span>
        </div>
      </section>

      {/* Tabs */}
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

      {/* Filters & Sort */}
      <section className="ln-toolbar" aria-label="Bộ lọc sổ tay lỗi sai">
        <div className="ln-toolbar__row">
          <div className="ln-search-wrap">
            <Search size={16} className="ln-search-icon" aria-hidden="true" />
            <label htmlFor={searchInputId} className="sr-only">
              Tìm kiếm câu lỗi sai
            </label>
            <input
              id={searchInputId}
              type="search"
              className="ln-search-input"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Tìm theo đề bài, đáp án, ghi chú cá nhân, chương hoặc mã câu…"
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
          {hasFilters && (
            <button
              type="button"
              className="ln-btn ln-btn--ghost ln-btn--sm"
              onClick={() => {
                setChapterFilter('ALL');
                setSearchQuery('');
              }}
            >
              <RotateCcw size={14} aria-hidden="true" />
              <span>Xóa bộ lọc</span>
            </button>
          )}
        </div>

        <div className="ln-filter-grid">
          <div className="ln-field">
            <label htmlFor={chapterSelectId} className="ln-label">
              Chương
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
                  {buildChapterLabel(ch, ch.id)}
                </option>
              ))}
            </select>
          </div>
          <div className="ln-field">
            <label htmlFor={sortSelectId} className="ln-label">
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
      </section>

      {/* Content */}
      {packLoading || recordsLoading ? (
        <div className="ln-q-list" aria-label="Đang tải sổ tay lỗi sai">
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
          title="Chưa có lỗi sai nào được ghi nhận"
          description={`Khi bạn làm sai câu hỏi trong Luyện trắc nghiệm hoặc Thi thử môn ${subjectMeta.courseCode}, hệ thống sẽ tự động lưu lại tại đây để bạn ghi chú và ôn tập lại.`}
          action={
            <Link
              to={routes.subjectPractice(subjectId)}
              className="ln-btn ln-btn--primary"
            >
              Bắt đầu luyện trắc nghiệm
            </Link>
          }
          secondaryAction={
            <Link to={bookmarksHref} className="ln-btn">
              Xem câu đã đánh dấu
            </Link>
          }
        />
      ) : filteredRecords.length === 0 ? (
        <EmptyState
          icon={<Search size={26} />}
          title={
            activeTab === 'active' && !hasFilters
              ? 'Bạn đã khắc phục hết các lỗi sai hiện tại'
              : activeTab === 'resolved' && !hasFilters
                ? 'Chưa có câu nào được đánh dấu đã khắc phục'
                : 'Không có lỗi sai nào khớp bộ lọc'
          }
          description={
            activeTab === 'active' && !hasFilters
              ? 'Chuyển sang tab "Đã khắc phục" nếu bạn muốn xem lại ghi chú cũ.'
              : 'Thử đổi tab trạng thái, chọn chương khác hoặc xóa từ khóa tìm kiếm.'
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
        <>
          <div className="ln-results-bar" role="status" aria-live="polite">
            <span>
              Hiển thị <strong>{filteredRecords.length}</strong> câu lỗi sai
            </span>
          </div>

          <div className="ln-q-list">
            {filteredRecords.map((rec) => {
              const question = lookups.questionsById.get(rec.questionId);
              const chapter = lookups.chaptersById.get(
                question?.chapterId ?? rec.chapterId,
              );
              const topic = lookups.topicsById.get(
                question?.topicId ?? rec.topicId,
              );
              const isResolved = rec.reviewStatus === 'resolved';
              const isReviewing = rec.reviewStatus === 'reviewing';
              const draftNote = noteDrafts[rec.id] ?? rec.personalNote;
              const isDirty = draftNote !== rec.personalNote;
              const isSaving = Boolean(savingNoteIds[rec.id]);
              const showSaved = Boolean(savedNoticeIds[rec.id]);
              const isExplOpen = Boolean(expandedExplanations[rec.id]);
              const openQuestionHref = routes.subjectPractice(subjectId, {
                question: rec.questionId,
              });

              const cardClass = [
                'ln-q-card',
                isResolved
                  ? 'ln-q-card--resolved'
                  : isReviewing
                    ? 'ln-q-card--reviewing'
                    : 'ln-q-card--unresolved',
              ].join(' ');

              const chosenResolved = question
                ? resolveOptionsByIds(question, rec.lastSelectedOptionIds)
                : null;
              const correctResolved = question
                ? resolveOptionsByIds(question, question.correctOptionIds)
                : null;

              return (
                <article key={rec.id} className={cardClass}>
                  {/* Top Badges & Wrong Count */}
                  <div className="ln-q-card__head">
                    <div className="ln-q-card__badges">
                      <span
                        className={`ln-chip ${isResolved ? 'ln-chip--success' : 'ln-chip--error'}`}
                      >
                        <XCircle size={12} aria-hidden="true" />
                        <span>Sai {rec.wrongCount} lần</span>
                      </span>
                      <span
                        className={`ln-chip ${
                          isResolved
                            ? 'ln-chip--success'
                            : isReviewing
                              ? 'ln-chip--warning'
                              : 'ln-chip--flagged'
                        }`}
                      >
                        {isResolved
                          ? 'Đã khắc phục'
                          : isReviewing
                            ? 'Đang ôn lại'
                            : 'Cần khắc phục'}
                      </span>
                      {question && (
                        <>
                          <VerificationBadge
                            value={question.verificationStatus}
                            size="sm"
                          />
                          <SourceTypeBadge value={question.sourceType} size="sm" />
                          <DifficultyBadge
                            value={question.difficulty}
                            size="sm"
                            compact
                          />
                        </>
                      )}
                    </div>
                    <div className="ln-q-card__meta">
                      <span title="Lần làm sai gần nhất">
                        <Clock
                          size={12}
                          style={{ verticalAlign: '-2px', marginRight: '3px' }}
                          aria-hidden="true"
                        />
                        {formatTimestampVi(rec.lastWrongAt)}
                      </span>
                      <span aria-hidden="true">·</span>
                      <span className="ln-mono">{rec.questionId}</span>
                    </div>
                  </div>

                  {/* Chapter / Topic Breadcrumb (Human-readable labels, REG-018) */}
                  <div className="ln-q-card__context">
                    <strong>{buildChapterLabel(chapter, rec.chapterId)}</strong>
                    {topic && (
                      <>
                        <span aria-hidden="true">/</span>
                        <span>{topic.title}</span>
                      </>
                    )}
                  </div>

                  {/* Stem & Answer Comparison */}
                  {question ? (
                    <>
                      <div className="ln-q-card__stem">
                        <MathText text={question.stem} />
                      </div>

                      <div className="ln-compare-grid">
                        {/* User's Last Wrong Choice */}
                        <div className="ln-option-box ln-option-box--wrong">
                          <span className="ln-option-box__title">
                            <XCircle size={14} aria-hidden="true" />
                            <span>Lựa chọn gần nhất của bạn</span>
                          </span>
                          {chosenResolved &&
                          (chosenResolved.found.length > 0 ||
                            chosenResolved.missingIds.length > 0) ? (
                            <ul className="ln-option-list">
                              {chosenResolved.found.map((opt) => (
                                <li key={opt.id} className="ln-option-item">
                                  <span className="ln-option-letter">
                                    {opt.label}
                                  </span>
                                  <span>
                                    <MathText text={opt.text} inline />
                                  </span>
                                </li>
                              ))}
                              {chosenResolved.missingIds.map((mid) => (
                                <li
                                  key={mid}
                                  className="ln-option-item ln-muted ln-mono"
                                >
                                  Phương án cũ ({mid}) không còn trong phiên bản đề hiện tại.
                                </li>
                              ))}
                            </ul>
                          ) : (
                            <span className="ln-muted">Chưa chọn phương án (bỏ trống)</span>
                          )}
                        </div>

                        {/* Verified / Provisional Correct Answer (Honest Status Labeling) */}
                        {question.verificationStatus === 'VERIFIED' ? (
                          <div className="ln-option-box ln-option-box--correct">
                            <span className="ln-option-box__title">
                              <CheckCircle2 size={14} aria-hidden="true" />
                              <span>Đáp án đúng (Đã xác minh)</span>
                            </span>
                            <ul className="ln-option-list">
                              {(correctResolved?.found ?? []).map((opt) => (
                                <li key={opt.id} className="ln-option-item">
                                  <span className="ln-option-letter">
                                    {opt.label}
                                  </span>
                                  <span>
                                    <MathText text={opt.text} inline />
                                  </span>
                                </li>
                              ))}
                            </ul>
                          </div>
                        ) : question.verificationStatus === 'PROVISIONAL' ? (
                          <div className="ln-option-box ln-option-box--provisional">
                            <span className="ln-option-box__title">
                              <CircleAlert size={14} aria-hidden="true" />
                              <span>Đáp án tạm tính (Tham khảo — thiếu key chính thức)</span>
                            </span>
                            <ul className="ln-option-list">
                              {(correctResolved?.found ?? []).map((opt) => (
                                <li key={opt.id} className="ln-option-item">
                                  <span className="ln-option-letter">
                                    {opt.label}
                                  </span>
                                  <span>
                                    <MathText text={opt.text} inline />
                                  </span>
                                </li>
                              ))}
                            </ul>
                          </div>
                        ) : question.verificationStatus === 'CONFLICTING' ? (
                          <div className="ln-option-box ln-option-box--conflicting">
                            <span className="ln-option-box__title">
                              <GitCompareArrows size={14} aria-hidden="true" />
                              <span>Nguồn mâu thuẫn — đối chiếu khi mở câu hỏi</span>
                            </span>
                            <span className="ln-muted">
                              Câu hỏi này hiện có các nguồn đáp án bất đồng nên không chốt một đáp
                              án duy nhất.
                            </span>
                          </div>
                        ) : (
                          <div className="ln-option-box ln-option-box--unverified">
                            <span className="ln-option-box__title">
                              <CircleHelp size={14} aria-hidden="true" />
                              <span>Chưa có đáp án xác minh</span>
                            </span>
                            <span className="ln-muted">
                              Vui lòng đối chiếu trực tiếp với tài liệu / đề gốc.
                            </span>
                          </div>
                        )}
                      </div>

                      {/* Optional Brief Explanation Toggle */}
                      {isExplOpen && (
                        <div className="ln-explanation-snippet">
                          <MathText text={question.explanation.summary} />
                          {question.explanation.keyTakeaway && (
                            <p style={{ marginTop: '0.4rem' }}>
                              <strong>Điểm cần nhớ: </strong>
                              <MathText
                                text={question.explanation.keyTakeaway}
                                inline
                              />
                            </p>
                          )}
                        </div>
                      )}

                      {/* Source Chips */}
                      {question.sourceRefs.length > 0 && (
                        <div className="ln-q-card__sources">
                          {question.sourceRefs.map((ref, idx) => {
                            const mat = lookups.materialsById.get(ref.materialId);
                            const access = mat ? resolveMaterialAccess(mat) : null;
                            const label = mat
                              ? normalizeNfc(mat.displayTitle)
                              : ref.materialId;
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
                          Câu hỏi <code>{rec.questionId}</code> không tồn tại trong gói dữ liệu
                          hiện tại (có thể đến từ bản sao lưu cũ). Ghi chú cá nhân của bạn vẫn được
                          bảo toàn bên dưới.
                        </span>
                      </div>
                    </div>
                  )}

                  {/* Personal Note Editor */}
                  <div className="ln-note-editor">
                    <div className="ln-note-editor__head">
                      <label
                        htmlFor={`mistake-note-${rec.id}`}
                        className="ln-label"
                        style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}
                      >
                        <StickyNote size={13} aria-hidden="true" />
                        <span>Ghi chú cá nhân (vì sao sai / mẹo tránh nhầm)</span>
                      </label>
                      <span
                        className={`ln-save-status ${
                          isDirty
                            ? 'ln-save-status--dirty'
                            : showSaved
                              ? 'ln-save-status--saved'
                              : ''
                        }`}
                      >
                        {isSaving ? (
                          'Đang lưu…'
                        ) : isDirty ? (
                          'Chưa lưu (tự lưu khi rời ô)'
                        ) : showSaved ? (
                          <>
                            <Check size={12} aria-hidden="true" />
                            <span>Đã lưu</span>
                          </>
                        ) : rec.personalNote.trim().length > 0 ? (
                          'Đã lưu trong IndexedDB'
                        ) : (
                          'Tùy chọn'
                        )}
                      </span>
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
                      onBlur={() => {
                        void handleSaveNote(rec, false);
                      }}
                      placeholder="Ghi lại bẫy đề, công thức hay nhầm hoặc lưu ý để ôn nhanh trước ngày thi…"
                    />
                    {isDirty && (
                      <div className="ln-note-editor__foot">
                        <span className="ln-muted">
                          Nhấn ra ngoài ô nhập hoặc bấm Lưu ghi chú.
                        </span>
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
                    )}
                  </div>

                  {/* Quick Actions */}
                  <div className="ln-q-card__actions">
                    <div className="ln-q-card__actions-group">
                      {question && (
                        <>
                          <Link
                            to={openQuestionHref}
                            className="ln-btn ln-btn--primary ln-btn--sm"
                          >
                            <ExternalLink size={13} aria-hidden="true" />
                            <span>Mở lại câu hỏi</span>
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
                            {isExplOpen ? 'Ẩn tóm tắt giải thích' : 'Xem tóm tắt giải thích'}
                          </button>
                        </>
                      )}
                    </div>

                    <div className="ln-q-card__actions-group">
                      <button
                        type="button"
                        className={`ln-btn ln-btn--sm ${
                          isResolved ? '' : 'ln-btn--success'
                        }`}
                        onClick={() => {
                          void handleToggleResolved(rec);
                        }}
                      >
                        {isResolved ? (
                          <>
                            <RotateCcw size={13} aria-hidden="true" />
                            <span>Mở lại ôn</span>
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
        </>
      )}
    </div>
  );
}
