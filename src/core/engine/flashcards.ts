import type {
  Chapter,
  Flashcard,
  FlashcardKind,
  FlashcardProgressRecord,
  FlashcardRating,
} from '../types';

export type FlashcardRatingUpper = 'AGAIN' | 'HARD' | 'GOOD' | 'EASY';
export type FlashcardRatingInput = FlashcardRating | FlashcardRatingUpper;
export type FlashcardMasteryLevel = 'NEW' | 'LEARNING' | 'REVIEW' | 'MASTERED';

export interface FlashcardRatingOutcome {
  record: FlashcardProgressRecord;
  /** Alias for `record.nextDueAt` for ergonomic UI consumption. */
  dueAt: number;
  masteryLevel: FlashcardMasteryLevel;
  intervalLabelVi: string;
}

export interface FlashcardQueueOptions {
  chapterIds?: readonly string[];
  topicIds?: readonly string[];
  kinds?: readonly FlashcardKind[];
  nowMs?: number;
  /** When true, appends scheduled cards not yet due at the end of the queue. */
  includeNotDue?: boolean;
  limit?: number;
}

export interface FlashcardQueueItem {
  card: Flashcard;
  progress: FlashcardProgressRecord | null;
  masteryLevel: FlashcardMasteryLevel;
  isDue: boolean;
  isWeak: boolean;
}

export interface FlashcardQueueResult {
  items: FlashcardQueueItem[];
  overdueWeakCount: number;
  overdueCount: number;
  newCount: number;
  scheduledCount: number;
}

export interface FlashcardChapterSummary {
  chapterId: string;
  chapterTitle: string;
  chapterOrder: number;
  total: number;
  newCount: number;
  learningCount: number;
  reviewCount: number;
  masteredCount: number;
  dueCount: number;
  masteryPercent: number;
}

export interface FlashcardDeckSummary {
  total: number;
  newCount: number;
  learningCount: number;
  reviewCount: number;
  masteredCount: number;
  dueCount: number;
  masteryPercent: number;
  byChapter: FlashcardChapterSummary[];
}

const MS_PER_MINUTE = 60_000;
const MS_PER_DAY = 86_400_000;
const DEFAULT_EASE = 2.5;
const MIN_EASE = 1.3;
const MAX_EASE = 3.5;
const AGAIN_REQUEUE_MINUTES = 10;

function clampEase(value: number): number {
  const clamped = Math.max(MIN_EASE, Math.min(MAX_EASE, value));
  return Math.round(clamped * 100) / 100;
}

function roundInterval(days: number): number {
  return Math.round(days * 10) / 10;
}

export function normalizeFlashcardRating(
  rating: FlashcardRatingInput,
): FlashcardRating {
  const lower = rating.toLowerCase();
  if (lower === 'again' || lower === 'hard' || lower === 'good' || lower === 'easy') {
    return lower;
  }
  return 'good';
}

export function getFlashcardMasteryLevel(
  progress: FlashcardProgressRecord | null | undefined,
): FlashcardMasteryLevel {
  if (!progress || progress.reviewCount === 0) {
    return 'NEW';
  }
  if (progress.intervalDays >= 14 && progress.streak >= 3) {
    return 'MASTERED';
  }
  if (progress.streak >= 1 && progress.intervalDays >= 1 && progress.lastRating !== 'again') {
    return 'REVIEW';
  }
  return 'LEARNING';
}

function formatIntervalVi(intervalDays: number, rating: FlashcardRating): string {
  if (rating === 'again' || intervalDays <= 0) {
    return `${AGAIN_REQUEUE_MINUTES} phút nữa`;
  }
  if (intervalDays < 1) {
    const hours = Math.max(1, Math.round(intervalDays * 24));
    return `${hours} giờ nữa`;
  }
  const rounded = Math.round(intervalDays);
  return `${rounded} ngày nữa`;
}

/**
 * Updates spaced-repetition progress for a flashcard using a lightweight SM-2 schedule.
 * Compatible with both uppercase (`AGAIN`/`HARD`/`GOOD`/`EASY`) and Dexie lowercase ratings.
 */
export function rateFlashcard(
  card: Pick<Flashcard, 'id' | 'subjectId' | 'chapterId'>,
  ratingInput: FlashcardRatingInput,
  existing?: FlashcardProgressRecord | null,
  nowMs: number = Date.now(),
): FlashcardRatingOutcome {
  const rating = normalizeFlashcardRating(ratingInput);
  const prevEase = existing?.easeFactor ?? DEFAULT_EASE;
  const prevInterval = existing?.intervalDays ?? 0;
  const prevStreak = existing?.streak ?? 0;
  const prevReviews = existing?.reviewCount ?? 0;
  const prevAgain = existing?.againCount ?? 0;

  let easeFactor = prevEase;
  let intervalDays = prevInterval;
  let streak = prevStreak;
  let againCount = prevAgain;
  let nextDueAt = nowMs;

  switch (rating) {
    case 'again':
      streak = 0;
      againCount += 1;
      easeFactor = clampEase(prevEase - 0.2);
      intervalDays = 0;
      nextDueAt = nowMs + AGAIN_REQUEUE_MINUTES * MS_PER_MINUTE;
      break;

    case 'hard':
      streak = prevStreak === 0 ? 1 : prevStreak;
      easeFactor = clampEase(prevEase - 0.15);
      intervalDays =
        prevInterval <= 0 ? 0.5 : Math.max(1, roundInterval(prevInterval * 1.2));
      nextDueAt = nowMs + Math.round(intervalDays * MS_PER_DAY);
      break;

    case 'good':
      streak = prevStreak + 1;
      easeFactor = clampEase(prevEase);
      if (prevStreak === 0) {
        intervalDays = 1;
      } else if (prevStreak === 1) {
        intervalDays = 3;
      } else {
        intervalDays = Math.max(
          prevInterval + 1,
          roundInterval(prevInterval * easeFactor),
        );
      }
      nextDueAt = nowMs + Math.round(intervalDays * MS_PER_DAY);
      break;

    case 'easy':
      streak = prevStreak + 1;
      easeFactor = clampEase(prevEase + 0.15);
      if (prevStreak === 0) {
        intervalDays = 4;
      } else if (prevStreak === 1) {
        intervalDays = 7;
      } else {
        intervalDays = Math.max(
          prevInterval + 2,
          roundInterval(prevInterval * easeFactor * 1.3),
        );
      }
      nextDueAt = nowMs + Math.round(intervalDays * MS_PER_DAY);
      break;
  }

  const record: FlashcardProgressRecord = {
    id: `${card.subjectId}:${card.id}`,
    subjectId: card.subjectId,
    flashcardId: card.id,
    chapterId: card.chapterId,
    reviewCount: prevReviews + 1,
    againCount,
    streak,
    easeFactor,
    intervalDays,
    lastRating: rating,
    lastReviewedAt: nowMs,
    nextDueAt,
    updatedAt: nowMs,
  };

  return {
    record,
    dueAt: nextDueAt,
    masteryLevel: getFlashcardMasteryLevel(record),
    intervalLabelVi: formatIntervalVi(intervalDays, rating),
  };
}

/**
 * Builds an active-recall review queue prioritizing:
 * 1. Overdue cards rated `again` / `hard` (earliest due first)
 * 2. Other overdue due cards (earliest due first)
 * 3. `NEW` unseen cards (in deck order)
 * 4. Optional not-yet-due cards when `includeNotDue: true` (weak first, then earliest due)
 */
export function buildFlashcardQueue(
  cards: readonly Flashcard[],
  progressRecords: readonly FlashcardProgressRecord[],
  options: FlashcardQueueOptions = {},
): FlashcardQueueResult {
  const nowMs = options.nowMs ?? Date.now();
  const chapterFilter =
    options.chapterIds && options.chapterIds.length > 0
      ? new Set(options.chapterIds)
      : null;
  const topicFilter =
    options.topicIds && options.topicIds.length > 0 ? new Set(options.topicIds) : null;
  const kindFilter =
    options.kinds && options.kinds.length > 0 ? new Set(options.kinds) : null;

  const progressByKey = new Map<string, FlashcardProgressRecord>();
  for (const rec of progressRecords) {
    progressByKey.set(`${rec.subjectId}:${rec.flashcardId}`, rec);
  }

  const overdueWeak: FlashcardQueueItem[] = [];
  const overdueRegular: FlashcardQueueItem[] = [];
  const newItems: FlashcardQueueItem[] = [];
  const scheduledWeak: FlashcardQueueItem[] = [];
  const scheduledRegular: FlashcardQueueItem[] = [];

  for (const card of cards) {
    if (chapterFilter && !chapterFilter.has(card.chapterId)) continue;
    if (topicFilter && !topicFilter.has(card.topicId)) continue;
    if (kindFilter && !kindFilter.has(card.kind)) continue;

    const progress = progressByKey.get(`${card.subjectId}:${card.id}`) ?? null;
    const masteryLevel = getFlashcardMasteryLevel(progress);
    const isWeak =
      progress !== null &&
      (progress.lastRating === 'again' || progress.lastRating === 'hard');

    if (masteryLevel === 'NEW' || progress === null) {
      newItems.push({
        card,
        progress: null,
        masteryLevel: 'NEW',
        isDue: true,
        isWeak: false,
      });
      continue;
    }

    const isDue = progress.nextDueAt <= nowMs;
    const item: FlashcardQueueItem = {
      card,
      progress,
      masteryLevel,
      isDue,
      isWeak,
    };

    if (isDue) {
      if (isWeak) overdueWeak.push(item);
      else overdueRegular.push(item);
    } else if (isWeak) {
      scheduledWeak.push(item);
    } else {
      scheduledRegular.push(item);
    }
  }

  const byDueAsc = (a: FlashcardQueueItem, b: FlashcardQueueItem) =>
    (a.progress?.nextDueAt ?? 0) - (b.progress?.nextDueAt ?? 0);

  overdueWeak.sort(byDueAsc);
  overdueRegular.sort(byDueAsc);
  scheduledWeak.sort(byDueAsc);
  scheduledRegular.sort(byDueAsc);

  let items = [...overdueWeak, ...overdueRegular, ...newItems];
  if (options.includeNotDue) {
    items = [...items, ...scheduledWeak, ...scheduledRegular];
  }
  if (options.limit !== undefined && options.limit >= 0) {
    items = items.slice(0, Math.floor(options.limit));
  }

  return {
    items,
    overdueWeakCount: overdueWeak.length,
    overdueCount: overdueWeak.length + overdueRegular.length,
    newCount: newItems.length,
    scheduledCount: scheduledWeak.length + scheduledRegular.length,
  };
}

/**
 * Computes per-chapter and overall flashcard mastery summaries.
 */
export function summarizeFlashcardsByChapter(
  cards: readonly Flashcard[],
  chapters: readonly Chapter[],
  progressRecords: readonly FlashcardProgressRecord[],
  nowMs: number = Date.now(),
): FlashcardDeckSummary {
  const progressByKey = new Map<string, FlashcardProgressRecord>();
  for (const rec of progressRecords) {
    progressByKey.set(`${rec.subjectId}:${rec.flashcardId}`, rec);
  }
  const chapterMeta = new Map(chapters.map((ch) => [ch.id, ch]));
  const map = new Map<string, FlashcardChapterSummary>();

  let newCount = 0;
  let learningCount = 0;
  let reviewCount = 0;
  let masteredCount = 0;
  let dueCount = 0;

  for (const card of cards) {
    let row = map.get(card.chapterId);
    if (!row) {
      const meta = chapterMeta.get(card.chapterId);
      row = {
        chapterId: card.chapterId,
        chapterTitle: meta?.title ?? card.chapterId,
        chapterOrder: meta?.order ?? Number.MAX_SAFE_INTEGER,
        total: 0,
        newCount: 0,
        learningCount: 0,
        reviewCount: 0,
        masteredCount: 0,
        dueCount: 0,
        masteryPercent: 0,
      };
      map.set(card.chapterId, row);
    }

    const progress = progressByKey.get(`${card.subjectId}:${card.id}`) ?? null;
    const level = getFlashcardMasteryLevel(progress);
    row.total += 1;

    switch (level) {
      case 'NEW':
        row.newCount += 1;
        newCount += 1;
        break;
      case 'LEARNING':
        row.learningCount += 1;
        learningCount += 1;
        break;
      case 'REVIEW':
        row.reviewCount += 1;
        reviewCount += 1;
        break;
      case 'MASTERED':
        row.masteredCount += 1;
        masteredCount += 1;
        break;
    }

    if (progress !== null && progress.nextDueAt <= nowMs) {
      row.dueCount += 1;
      dueCount += 1;
    }
  }

  const byChapter = Array.from(map.values())
    .map((row) => ({
      ...row,
      masteryPercent:
        row.total > 0 ? Math.round((row.masteredCount / row.total) * 100) : 0,
    }))
    .sort((a, b) => a.chapterOrder - b.chapterOrder || a.chapterId.localeCompare(b.chapterId));

  const total = cards.length;
  return {
    total,
    newCount,
    learningCount,
    reviewCount,
    masteredCount,
    dueCount,
    masteryPercent: total > 0 ? Math.round((masteredCount / total) * 100) : 0,
    byChapter,
  };
}
