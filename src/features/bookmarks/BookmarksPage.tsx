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
  Bookmark,
  BookmarkX,
  Check,
  CheckCircle2,
  CircleAlert,
  CircleHelp,
  Clock,
  ExternalLink,
  Eye,
  EyeOff,
  GitCompareArrows,
  Play,
  RefreshCw,
  RotateCcw,
  Save,
  Search,
  SlidersHorizontal,
  StickyNote,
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
import type {
  BookmarkRecord,
  Chapter,
  MaterialRecord,
  Question,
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

type BookmarkSort = 'newest' | 'oldest' | 'chapter';

interface MistakeCountState {
  readonly subjectId: SubjectId;
  readonly count?: number;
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

export interface BookmarksPageProps {
  subjectId?: SubjectId;
  pack?: SubjectPack | null;
}

export function BookmarksPage({
  subjectId: injectedSubjectId,
  pack: injectedPack,
}: BookmarksPageProps = {}) {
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
  const mistakeCountTokenRef = useRef(0);
  const noteDraftsRef = useRef<Record<string, string>>({});

  const [records, setRecords] = useState<BookmarkRecord[]>([]);
  const [recordsLoading, setRecordsLoading] = useState(true);
  const [activeMistakeCount, setActiveMistakeCount] =
    useState<MistakeCountState | null>(null);
  const [chapterFilter, setChapterFilter] = useState<string>('ALL');
  const [sortBy, setSortBy] = useState<BookmarkSort>('newest');
  const [searchQuery, setSearchQuery] = useState('');
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);

  const [noteDrafts, setNoteDrafts] = useState<Record<string, string>>({});
  const [editingNoteIds, setEditingNoteIds] = useState<Record<string, boolean>>({});
  const [savingNoteIds, setSavingNoteIds] = useState<Record<string, boolean>>({});
  const [savedNoticeIds, setSavedNoticeIds] = useState<Record<string, boolean>>({});
  const [revealedIds, setRevealedIds] = useState<Record<string, boolean>>({});

  noteDraftsRef.current = noteDrafts;

  // Strict subject isolation on switch
  useEffect(() => {
    setRecords([]);
    setChapterFilter('ALL');
    setSortBy('newest');
    setSearchQuery('');
    setMobileFiltersOpen(false);
    setNoteDrafts({});
    setEditingNoteIds({});
    setSavingNoteIds({});
    setSavedNoticeIds({});
    setRevealedIds({});
  }, [subjectId]);

  const loadBookmarks = useCallback(async () => {
    loadTokenRef.current += 1;
    const token = loadTokenRef.current;

    if (!subjectId) {
      setRecords([]);
      setRecordsLoading(false);
      return;
    }

    setRecordsLoading(true);
    try {
      const rows = await db.bookmarks
        .where('subjectId')
        .equals(subjectId)
        .toArray();
      if (loadTokenRef.current !== token) return;
      const scoped = rows.filter((r) => r.subjectId === subjectId);
      setRecords(scoped);
      setNoteDrafts((prev) => {
        const next: Record<string, string> = {};
        for (const r of scoped) {
          next[r.id] = prev[r.id] !== undefined ? prev[r.id]! : r.note;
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
    void loadBookmarks();
  }, [loadBookmarks, dataVersion]);

  // Independent numeric count only for the shared SectionTabs switcher
  useEffect(() => {
    mistakeCountTokenRef.current += 1;
    const token = mistakeCountTokenRef.current;
    if (!subjectId) {
      setActiveMistakeCount(null);
      return;
    }
    void db.mistakes
      .where('subjectId')
      .equals(subjectId)
      .filter((r) => r.reviewStatus !== 'resolved')
      .count()
      .then((count) => {
        if (mistakeCountTokenRef.current !== token) return;
        setActiveMistakeCount({ subjectId, count });
      })
      .catch(() => {
        if (mistakeCountTokenRef.current !== token) return;
        setActiveMistakeCount({ subjectId });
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

  const filteredRecords = useMemo(() => {
    const matched = records.filter((rec) => {
      const q = lookups.questionsById.get(rec.questionId);
      const effectiveChapterId = q?.chapterId ?? rec.chapterId;
      if (chapterFilter !== 'ALL' && effectiveChapterId !== chapterFilter) {
        return false;
      }
      if (searchQuery.trim().length > 0) {
        const ch = lookups.chaptersById.get(effectiveChapterId);
        const tp = q ? lookups.topicsById.get(q.topicId) : undefined;
        const currentNote = noteDrafts[rec.id] ?? rec.note;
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
      if (sortBy === 'oldest') {
        return a.createdAt - b.createdAt;
      }
      if (sortBy === 'chapter') {
        const qa = lookups.questionsById.get(a.questionId);
        const qb = lookups.questionsById.get(b.questionId);
        const ca = lookups.chaptersById.get(qa?.chapterId ?? a.chapterId);
        const cb = lookups.chaptersById.get(qb?.chapterId ?? b.chapterId);
        const oa = ca?.order ?? Number.MAX_SAFE_INTEGER;
        const ob = cb?.order ?? Number.MAX_SAFE_INTEGER;
        if (oa !== ob) return oa - ob;
        return b.createdAt - a.createdAt;
      }
      return b.createdAt - a.createdAt;
    });
  }, [records, chapterFilter, searchQuery, sortBy, lookups, noteDrafts]);

  const handleOpenNoteEditor = useCallback((rec: BookmarkRecord) => {
    setNoteDrafts((prev) => ({
      ...prev,
      [rec.id]: prev[rec.id] !== undefined ? prev[rec.id]! : rec.note,
    }));
    setEditingNoteIds((prev) => ({ ...prev, [rec.id]: true }));
  }, []);

  const handleCancelNoteEditor = useCallback((rec: BookmarkRecord) => {
    setNoteDrafts((prev) => ({ ...prev, [rec.id]: rec.note }));
    setEditingNoteIds((prev) => {
      const copy = { ...prev };
      delete copy[rec.id];
      return copy;
    });
  }, []);

  const handleSaveNote = useCallback(
    async (rec: BookmarkRecord, showToastOnSave: boolean) => {
      const draft = noteDraftsRef.current[rec.id] ?? rec.note;
      if (draft === rec.note) {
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
        const latest = await db.bookmarks.get(rec.id);
        if (!latest || latest.subjectId !== rec.subjectId) return;
        const updated: BookmarkRecord = {
          ...latest,
          note: draft,
          updatedAt: now,
        };
        await db.bookmarks.put(updated);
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
            title: 'Đã lưu ghi chú',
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

  const handleRemoveBookmark = useCallback(
    async (rec: BookmarkRecord) => {
      const snapshot: BookmarkRecord = {
        ...rec,
        note: noteDraftsRef.current[rec.id] ?? rec.note,
      };
      try {
        await db.bookmarks.delete(rec.id);
        setRecords((prev) => prev.filter((item) => item.id !== rec.id));
        bumpDataVersion();
        pushToast({
          tone: 'info',
          title: 'Đã bỏ lưu câu hỏi',
          durationMs: 5000,
          action: {
            label: 'Hoàn tác',
            onClick: () => {
              void db.bookmarks.put(snapshot).then(() => {
                setRecords((prev) => {
                  if (prev.some((item) => item.id === snapshot.id)) return prev;
                  return [snapshot, ...prev];
                });
                setNoteDrafts((prev) => ({ ...prev, [snapshot.id]: snapshot.note }));
                bumpDataVersion();
              });
            },
          },
        });
      } catch (err) {
        pushToast({
          tone: 'error',
          title: 'Không thể bỏ lưu câu hỏi',
          description: err instanceof Error ? err.message : 'Vui lòng thử lại.',
        });
      }
    },
    [bumpDataVersion, pushToast],
  );

  const sectionTabItems = useMemo<readonly SectionTabItem[]>(() => {
    if (!subjectId) return [];
    const mistakeCount =
      activeMistakeCount?.subjectId === subjectId
        ? activeMistakeCount.count
        : undefined;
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
        active: false,
        count: mistakeCount,
      },
      {
        id: 'bookmarks',
        label: 'Đã lưu',
        to: routes.subjectBookmarks(subjectId),
        active: true,
        count: records.length,
      },
    ];
  }, [activeMistakeCount, records.length, subjectId]);

  const hasFilters = chapterFilter !== 'ALL' || searchQuery.trim().length > 0;
  const hasSecondaryFilter = chapterFilter !== 'ALL' || sortBy !== 'newest';

  if (!subjectId) {
    return (
      <div className="ln-page rv-page">
        <h1 className="rv-sr-only">Câu hỏi đã lưu</h1>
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
  const practiceBookmarksHref = `${routes.subjectPractice(subjectId)}?mode=bookmarks`;

  return (
    <div className="ln-page rv-page">
      <SectionTabs items={sectionTabItems} ariaLabel="Khu vực ôn lại" />

      <header className="rv-header">
        <div className="rv-header__text">
          <h1 className="rv-title">Câu hỏi đã lưu</h1>
          <p className="rv-subtitle">
            Các câu trọng tâm bạn chủ động lưu lại. Đáp án được ẩn mặc định để tự nhớ trước.
          </p>
        </div>
        {records.length > 0 && (
          <div className="rv-header__action">
            <Link to={practiceBookmarksHref} className="ln-btn ln-btn--primary">
              <Play size={15} aria-hidden="true" />
              <span>Luyện câu đã lưu</span>
            </Link>
          </div>
        )}
      </header>

      {records.length > 0 && (
        <section className="rv-filter-bar" aria-label="Bộ lọc câu hỏi đã lưu">
          <h2 className="rv-sr-only">Bộ lọc câu hỏi đã lưu</h2>
          <div className="rv-filter-bar__main">
            <div className="ln-search-wrap">
              <Search size={16} className="ln-search-icon" aria-hidden="true" />
              <label htmlFor={searchInputId} className="rv-sr-only">
                Tìm kiếm câu hỏi đã lưu
              </label>
              <input
                id={searchInputId}
                type="search"
                className="ln-search-input"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Tìm theo đề bài, ghi chú, từ khóa hoặc chương…"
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
              aria-controls="rv-bookmarks-selects"
              onClick={() => setMobileFiltersOpen((prev) => !prev)}
            >
              <SlidersHorizontal size={14} aria-hidden="true" />
              <span>Lọc</span>
              {hasSecondaryFilter && <span className="rv-tool-btn__dot" aria-hidden="true" />}
            </button>

            <div
              id="rv-bookmarks-selects"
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
                onChange={(e) => setSortBy(e.target.value as BookmarkSort)}
              >
                <option value="newest">Mới lưu gần đây</option>
                <option value="oldest">Lưu sớm nhất</option>
                <option value="chapter">Theo thứ tự chương</option>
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
        </section>
      )}

      <section aria-label="Danh sách câu hỏi đã lưu">
        <h2 className="rv-sr-only">Danh sách câu hỏi đã lưu</h2>
        {packLoading || recordsLoading ? (
          <div className="ln-q-list" aria-busy="true" aria-label="Đang tải câu hỏi đã lưu">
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
            icon={<Bookmark size={28} />}
            title="Chưa có câu hỏi nào được lưu"
            description="Khi luyện tập, nhấn nút Đánh dấu (hoặc phím B) để lưu các câu hay hoặc cần xem lại tại đây."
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
            title="Không có câu đã lưu nào khớp bộ lọc"
            description="Thử chọn chương khác hoặc xóa từ khóa tìm kiếm."
            action={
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
            }
          />
        ) : (
          <div className="ln-q-list">
            {filteredRecords.map((rec) => {
              const question = lookups.questionsById.get(rec.questionId);
              const chapter = lookups.chaptersById.get(
                question?.chapterId ?? rec.chapterId,
              );
              const topic = question
                ? lookups.topicsById.get(question.topicId)
                : undefined;
              const savedNote = rec.note.trim();
              const isEditingNote = Boolean(editingNoteIds[rec.id]);
              const draftNote = noteDrafts[rec.id] ?? rec.note;
              const isDirty = draftNote !== rec.note;
              const isSaving = Boolean(savingNoteIds[rec.id]);
              const showSaved = Boolean(savedNoticeIds[rec.id]);
              const isRevealed = Boolean(revealedIds[rec.id]);
              const openQuestionHref = routes.subjectPractice(subjectId, {
                question: rec.questionId,
              });

              const correctOptions = question
                ? question.options.filter((opt) =>
                    question.correctOptionIds.includes(opt.id),
                  )
                : [];

              const cleanTopic = topic
                ? sanitizeStudentText(
                    stripSubjectPrefix(normalizeNfc(topic.title), subjectId),
                  )
                : '';

              return (
                <article key={rec.id} className="ln-q-card rv-card">
                  <div className="rv-card__meta-row">
                    <div className="rv-card__meta-left">
                      <strong>{buildChapterLabel(chapter, subjectId)}</strong>
                      {cleanTopic && <span>· {cleanTopic}</span>}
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
                      <Clock size={12} aria-hidden="true" />
                      <span>Lưu ngày {formatDateVi(new Date(rec.createdAt))}</span>
                    </div>
                  </div>

                  {question ? (
                    <>
                      <div className="rv-card__stem rv-math-wrap">
                        <MathText text={sanitizeStudentText(question.stem)} />
                      </div>

                      {isRevealed &&
                        (question.verificationStatus === 'VERIFIED' ? (
                          <div className="ln-option-box ln-option-box--correct">
                            <span className="ln-option-box__title">
                              <CheckCircle2 size={14} aria-hidden="true" />
                              <span>Đáp án đúng</span>
                            </span>
                            <ul className="ln-option-list">
                              {correctOptions.map((opt) => (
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
                              {correctOptions.map((opt) => (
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
                              Mở câu hỏi để đối chiếu đầy đủ các nguồn đáp án khác nhau.
                            </span>
                          </div>
                        ) : (
                          <div className="ln-option-box ln-option-box--unverified">
                            <span className="ln-option-box__title">
                              <CircleHelp size={14} aria-hidden="true" />
                              <span>{VERIFICATION_LABELS.UNVERIFIED}</span>
                            </span>
                            <span className="ln-muted">
                              Chưa có đáp án xác nhận từ tài liệu chính thức.
                            </span>
                          </div>
                        ))}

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
                                returnLabel: 'Đã lưu',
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
                                returnLabel="Đã lưu"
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
                          <label htmlFor={`bookmark-note-${rec.id}`} className="ln-label">
                            Ghi chú cá nhân
                          </label>
                          {isSaving ? (
                            <span className="ln-save-status">Đang lưu…</span>
                          ) : isDirty ? (
                            <span className="ln-save-status ln-save-status--dirty">Chưa lưu</span>
                          ) : null}
                        </div>
                        <textarea
                          id={`bookmark-note-${rec.id}`}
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
                          placeholder="Thêm ghi chú gợi nhớ hoặc công thức cần xem lại…"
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
                          <p className="rv-note-preview__text">{rec.note}</p>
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
                            aria-expanded={isRevealed}
                            onClick={() =>
                              setRevealedIds((prev) => ({
                                ...prev,
                                [rec.id]: !prev[rec.id],
                              }))
                            }
                          >
                            {isRevealed ? (
                              <>
                                <EyeOff size={13} aria-hidden="true" />
                                <span>Ẩn đáp án</span>
                              </>
                            ) : (
                              <>
                                <Eye size={13} aria-hidden="true" />
                                <span>Xem đáp án</span>
                              </>
                            )}
                          </button>
                        </>
                      )}
                    </div>
                    <div className="ln-q-card__actions-group">
                      <button
                        type="button"
                        className="ln-btn ln-btn--ghost ln-btn--sm"
                        onClick={() => {
                          void handleRemoveBookmark(rec);
                        }}
                      >
                        <BookmarkX size={14} aria-hidden="true" />
                        <span>Bỏ lưu</span>
                      </button>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
