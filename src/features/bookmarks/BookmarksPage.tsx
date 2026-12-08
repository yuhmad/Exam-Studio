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
  type BookmarkRecord,
  type Chapter,
  type MaterialRecord,
  type Question,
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

type BookmarkSort = 'newest' | 'oldest' | 'chapter';

function buildChapterLabel(ch: Chapter | undefined, fallbackId: string): string {
  if (!ch) return `Chương (${fallbackId})`;
  const prefix = ch.code ? `${ch.code} — ` : `Chương ${ch.order}: `;
  return `${prefix}${ch.title}`;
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
  const noteDraftsRef = useRef<Record<string, string>>({});

  const [records, setRecords] = useState<BookmarkRecord[]>([]);
  const [recordsLoading, setRecordsLoading] = useState(true);
  const [chapterFilter, setChapterFilter] = useState<string>('ALL');
  const [sortBy, setSortBy] = useState<BookmarkSort>('newest');
  const [searchQuery, setSearchQuery] = useState('');

  const [noteDrafts, setNoteDrafts] = useState<Record<string, string>>({});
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
    setNoteDrafts({});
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

  const withNotesCount = useMemo(
    () => records.filter((r) => r.note.trim().length > 0).length,
    [records],
  );

  const handleSaveNote = useCallback(
    async (rec: BookmarkRecord, showToastOnSave: boolean) => {
      const draft = noteDraftsRef.current[rec.id] ?? rec.note;
      if (draft === rec.note) return;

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
            title: 'Đã lưu ghi chú đánh dấu',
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
          title: 'Đã bỏ đánh dấu câu hỏi',
          description: rec.questionId,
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
          title: 'Không thể bỏ đánh dấu',
          description: err instanceof Error ? err.message : 'Vui lòng thử lại.',
        });
      }
    },
    [bumpDataVersion, pushToast],
  );

  const hasFilters = chapterFilter !== 'ALL' || searchQuery.trim().length > 0;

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
  const practiceBookmarksHref = `${routes.subjectPractice(subjectId)}?mode=bookmarks`;
  const mistakesHref = routes.subjectMistakes(subjectId);

  return (
    <div className="ln-page">
      {/* Header */}
      <header className="ln-header">
        <div className="ln-header__main">
          <div className="ln-header__eyebrow">
            <SubjectBadge subjectId={subjectId} variant="code" size="sm" />
            <span>Danh sách lưu ôn riêng</span>
          </div>
          <h1 className="ln-header__title">
            Câu đã đánh dấu {subjectMeta.courseCode}
          </h1>
          <p className="ln-header__desc">
            Các câu hỏi hay, dạng bài trọng tâm hoặc cần xem lại do bạn chủ động đánh dấu trong môn{' '}
            <strong>{subjectMeta.nameVi}</strong>. Đáp án được ẩn mặc định để tránh lộ đáp án khi ôn
            lại.
          </p>
        </div>
        <div className="ln-header__actions">
          {records.length > 0 && (
            <Link to={practiceBookmarksHref} className="ln-btn ln-btn--primary">
              <Play size={15} aria-hidden="true" />
              <span>Luyện tất cả câu đã đánh dấu ({records.length})</span>
            </Link>
          )}
        </div>
      </header>

      {/* Separation Link Banner to Mistakes */}
      <div className="ln-banner ln-banner--info" role="note">
        <div className="ln-banner__body">
          <XCircle size={16} className="ln-banner__icon" aria-hidden="true" />
          <span>
            Đánh dấu độc lập hoàn toàn với lỗi sai — các câu bạn trả lời sai tự động được quản lý
            riêng tại <strong>Sổ tay lỗi sai</strong>.
          </span>
        </div>
        <div className="ln-banner__actions">
          <Link to={mistakesHref} className="ln-btn ln-btn--sm">
            <span>Mở Sổ tay lỗi sai</span>
            <ArrowRight size={14} aria-hidden="true" />
          </Link>
        </div>
      </div>

      {/* Summary KPIs */}
      <section className="ln-kpi-grid" aria-label="Tóm tắt đánh dấu">
        <div className="ln-kpi ln-kpi--accent">
          <span className="ln-kpi__label">
            <Bookmark size={14} aria-hidden="true" />
            Tổng câu đã đánh dấu
          </span>
          <span className="ln-kpi__value">{records.length}</span>
          <span className="ln-kpi__sub">Lưu cục bộ riêng cho {subjectMeta.courseCode}</span>
        </div>
        <div className="ln-kpi">
          <span className="ln-kpi__label">
            <StickyNote size={14} aria-hidden="true" />
            Có ghi chú cá nhân
          </span>
          <span className="ln-kpi__value">{withNotesCount}</span>
          <span className="ln-kpi__sub">Tự động lưu vào IndexedDB</span>
        </div>
      </section>

      {/* Filter Toolbar */}
      <section className="ln-toolbar" aria-label="Bộ lọc câu đã đánh dấu">
        <div className="ln-toolbar__row">
          <div className="ln-search-wrap">
            <Search size={16} className="ln-search-icon" aria-hidden="true" />
            <label htmlFor={searchInputId} className="sr-only">
              Tìm kiếm câu đã đánh dấu
            </label>
            <input
              id={searchInputId}
              type="search"
              className="ln-search-input"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Tìm theo đề bài, ghi chú cá nhân, từ khóa, chương hoặc mã câu…"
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
              onChange={(e) => setSortBy(e.target.value as BookmarkSort)}
            >
              <option value="newest">Mới đánh dấu gần đây</option>
              <option value="oldest">Đánh dấu sớm nhất</option>
              <option value="chapter">Theo thứ tự chương</option>
            </select>
          </div>
        </div>
      </section>

      {/* Content */}
      {packLoading || recordsLoading ? (
        <div className="ln-q-list" aria-label="Đang tải danh sách đánh dấu">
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
          title="Chưa có câu hỏi nào được đánh dấu"
          description={`Nhấn nút "Đánh dấu ôn lại" (phím B) khi luyện tập môn ${subjectMeta.courseCode} để lưu các câu trọng tâm vào danh sách này.`}
          action={
            <Link
              to={routes.subjectPractice(subjectId)}
              className="ln-btn ln-btn--primary"
            >
              Mở Luyện trắc nghiệm
            </Link>
          }
          secondaryAction={
            <Link to={mistakesHref} className="ln-btn">
              Mở Sổ tay lỗi sai
            </Link>
          }
        />
      ) : filteredRecords.length === 0 ? (
        <EmptyState
          icon={<Search size={26} />}
          title="Không có câu đánh dấu nào khớp bộ lọc"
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
        <>
          <div className="ln-results-bar" role="status" aria-live="polite">
            <span>
              Hiển thị <strong>{filteredRecords.length}</strong> /{' '}
              <strong>{records.length}</strong> câu đã đánh dấu
            </span>
          </div>

          <div className="ln-q-list">
            {filteredRecords.map((rec) => {
              const question = lookups.questionsById.get(rec.questionId);
              const chapter = lookups.chaptersById.get(
                question?.chapterId ?? rec.chapterId,
              );
              const topic = question
                ? lookups.topicsById.get(question.topicId)
                : undefined;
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

              return (
                <article key={rec.id} className="ln-q-card ln-q-card--bookmark">
                  {/* Top Badges */}
                  <div className="ln-q-card__head">
                    <div className="ln-q-card__badges">
                      <span className="ln-chip ln-chip--accent">
                        <Bookmark size={12} aria-hidden="true" />
                        <span>Đã đánh dấu</span>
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
                      <span>
                        <Clock
                          size={12}
                          style={{ verticalAlign: '-2px', marginRight: '3px' }}
                          aria-hidden="true"
                        />
                        Lưu ngày {formatDateVi(new Date(rec.createdAt))}
                      </span>
                      <span aria-hidden="true">·</span>
                      <span className="ln-mono">{rec.questionId}</span>
                    </div>
                  </div>

                  {/* Chapter / Topic */}
                  <div className="ln-q-card__context">
                    <strong>{buildChapterLabel(chapter, rec.chapterId)}</strong>
                    {topic && (
                      <>
                        <span aria-hidden="true">/</span>
                        <span>{topic.title}</span>
                      </>
                    )}
                  </div>

                  {question ? (
                    <>
                      <div className="ln-q-card__stem">
                        <MathText text={question.stem} />
                      </div>

                      {/* Optional Reveal Answer Panel (hidden by default to respect REG-015) */}
                      {isRevealed && (
                        question.verificationStatus === 'VERIFIED' ? (
                          <div className="ln-option-box ln-option-box--correct">
                            <span className="ln-option-box__title">
                              <CheckCircle2 size={14} aria-hidden="true" />
                              <span>Đáp án đúng (Đã xác minh)</span>
                            </span>
                            <ul className="ln-option-list">
                              {correctOptions.map((opt) => (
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
                              <span>Đáp án tạm tính (Tham khảo)</span>
                            </span>
                            <ul className="ln-option-list">
                              {correctOptions.map((opt) => (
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
                              <span>Nguồn mâu thuẫn</span>
                            </span>
                            <span className="ln-muted">
                              Mở câu hỏi để đối chiếu đầy đủ các nguồn đáp án bất đồng.
                            </span>
                          </div>
                        ) : (
                          <div className="ln-option-box ln-option-box--unverified">
                            <span className="ln-option-box__title">
                              <CircleHelp size={14} aria-hidden="true" />
                              <span>Chưa có đáp án xác minh</span>
                            </span>
                            <span className="ln-muted">
                              Câu hỏi này chưa có key xác nhận đáng tin cậy.
                            </span>
                          </div>
                        )
                      )}

                      {/* Source Links */}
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
                                returnLabel: 'Đánh dấu',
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
                                returnLabel="Đánh dấu"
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
                          hiện tại. Ghi chú của bạn vẫn được giữ nguyên bên dưới.
                        </span>
                      </div>
                    </div>
                  )}

                  {/* Optional Personal Note Editor */}
                  <div className="ln-note-editor">
                    <div className="ln-note-editor__head">
                      <label
                        htmlFor={`bookmark-note-${rec.id}`}
                        className="ln-label"
                        style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}
                      >
                        <StickyNote size={13} aria-hidden="true" />
                        <span>Ghi chú cá nhân</span>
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
                        ) : rec.note.trim().length > 0 ? (
                          'Đã lưu trong IndexedDB'
                        ) : (
                          'Tùy chọn'
                        )}
                      </span>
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
                      onBlur={() => {
                        void handleSaveNote(rec, false);
                      }}
                      placeholder="Thêm ghi chú gợi nhớ, lý do đánh dấu hoặc công thức cần xem lại…"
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
                            <span>Mở câu hỏi</span>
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
                                <span>Xem nhanh đáp án</span>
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
                        <span>Bỏ đánh dấu</span>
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
