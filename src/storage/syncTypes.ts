import type {
  HlcTimestamp,
  SubjectId,
  SyncEntityType,
  SyncedPracticeAttemptPayload,
} from '@shared/sync-contract';

export type StorageNamespace = 'guest' | `acct:${string}`;

export type SyncStatusCode =
  | 'guest'
  | 'synced'
  | 'syncing'
  | 'pending'
  | 'offline'
  | 'reauth_required'
  | 'error'
  | 'quota_limited';

export type PracticeAttemptRecord = SyncedPracticeAttemptPayload;

export interface SyncOutboxEntry {
  outboxId: string;
  entityType: SyncEntityType;
  entityKey: string;
  subjectId: SubjectId | null;
  op: 'upsert' | 'delete';
  baseServerRev: number;
  hlc: HlcTimestamp;
  idempotencyKey: string;
  payload: Record<string, unknown> | null;
  priority: number;
  createdAt: number;
  updatedAt: number;
  attempts: number;
  nextRetryAt: number;
  lastErrorCode?: string;
}

export interface SyncMetaEntry {
  key: string;
  value: unknown;
  updatedAt: number;
}

export interface SyncEntityMetaEntry {
  id: string;
  entityType: SyncEntityType;
  entityKey: string;
  serverRev: number;
  hlc: HlcTimestamp;
  updatedAt: number;
  fieldClocks?: {
    examDates: Partial<Record<SubjectId, HlcTimestamp>>;
    dailyMinutes: Partial<Record<SubjectId, HlcTimestamp>>;
  };
  completionStateHlc?: HlcTimestamp;
  scheduleHlc?: HlcTimestamp;
  taskClocks?: Record<string, HlcTimestamp>;
  removedTaskIds?: Record<string, HlcTimestamp>;
  pageBookmarkClocks?: Record<string, HlcTimestamp>;
  removedPageBookmarkKeys?: Record<string, HlcTimestamp>;
  legacyAttemptBaseline?: {
    attemptCount: number;
    correctCount: number;
    wrongCount: number;
  };
  recentAttemptIds?: string[];
  legacyWrongBaseline?: number;
  statusHlc?: HlcTimestamp;
  noteHlc?: HlcTimestamp;
  reviewLog?: Array<{
    reviewId: string;
    rating: 'again' | 'hard' | 'good' | 'easy';
    reviewedAt: number;
    hlc: HlcTimestamp;
  }>;
  legacyReviewBaseline?: {
    reviewCount: number;
    againCount: number;
  };
}

export interface SyncTombstoneEntry {
  id: string;
  entityType: SyncEntityType;
  entityKey: string;
  subjectId: SubjectId | null;
  hlc: HlcTimestamp;
  serverRev: number;
  deletedAt: number;
}

export interface SyncConflictEntry {
  conflictId: string;
  entityType: 'question_draft' | 'exam_attempt';
  entityKey: string;
  subjectId: SubjectId;
  status: 'open' | 'resolved';
  localPayload: Record<string, unknown>;
  remotePayload: Record<string, unknown>;
  remoteDeviceId: string;
  remoteHlc: HlcTimestamp;
  remoteServerRev?: number;
  conflictAttemptId?: string;
  createdAt: number;
  resolvedAt?: number;
  resolution?: 'keep_local' | 'use_remote' | 'combine_notes' | 'acknowledged';
}

export interface GuestDataCounts {
  questionProgress: number;
  questionDrafts: number;
  practiceSessions: number;
  examAttempts: number;
  mistakes: number;
  bookmarks: number;
  lessonProgress: number;
  flashcardProgress: number;
  roadmapPlans: number;
  readingProgressPublic: number;
  issueReports: number;
  appSettingsCustomized: number;
  customPdfsLocalOnly: number;
  customPdfsBytes: number;
}

export interface MigrationJournalEntry {
  id: string;
  userIdHash: string;
  guestDigest: string;
  decision: 'merge' | 'keep_separate';
  state: 'init' | 'backup_saved' | 'merging' | 'enqueued' | 'completed';
  clearGuestAfterMerge: boolean;
  backupJson?: string;
  countsByTable: GuestDataCounts;
  mergedRecords: number;
  preservedCloudRecords: number;
  enqueuedMutations: number;
  localOnlyPdfsSkipped: number;
  startedAt: number;
  updatedAt: number;
  completedAt?: number;
  lastError?: string;
}

export interface GuestDataSummary {
  hasData: boolean;
  totalSyncableRecords: number;
  counts: GuestDataCounts;
  digest: string;
  subjectsPresent: SubjectId[];
}

export type MigrationDecision =
  | { mode: 'merge'; clearGuestAfterMerge: boolean }
  | { mode: 'keep_separate' };

export interface MigrationResult {
  migrationId: string;
  mode: 'merge' | 'keep_separate';
  alreadyCompleted: boolean;
  mergedRecords: number;
  preservedCloudRecords: number;
  enqueuedMutations: number;
  localOnlyPdfsSkipped: number;
  guestCleared: boolean;
  backupSaved: boolean;
}

export interface SyncEngineSnapshot {
  status: SyncStatusCode;
  pendingCount: number;
  openConflictCount: number;
  lastSyncedAt: number | null;
  lastPullRev: number;
  isOnline: boolean;
  nextRetryAt: number | null;
  userMessage: string | null;
}

export type LogoutMode = 'sync_then_logout' | 'keep_local' | 'wipe_local';

export const SYNC_PRIORITY = {
  CLOSED_EXAM_ATTEMPT: 100,
  PRACTICE_ATTEMPT: 70,
  EXAM_ATTEMPT_IN_PROGRESS: 65,
  DEFAULT: 50,
  PRACTICE_SESSION: 20,
} as const;

export const DEXIE_TABLE_TO_ENTITY_TYPE: Readonly<Record<string, SyncEntityType>> = {
  appSettings: 'app_settings',
  questionProgress: 'question_progress',
  practiceAttempts: 'practice_attempt',
  questionDrafts: 'question_draft',
  practiceSessions: 'practice_session',
  examAttempts: 'exam_attempt',
  mistakes: 'mistake',
  bookmarks: 'bookmark',
  lessonProgress: 'lesson_progress',
  flashcardProgress: 'flashcard_progress',
  roadmapPlans: 'roadmap_plan',
  readingProgress: 'reading_progress',
  issueReports: 'issue_report',
};

export const SYNCED_DEXIE_TABLE_NAMES = Object.keys(DEXIE_TABLE_TO_ENTITY_TYPE) as readonly string[];

export const SYNC_META_KEYS = {
  LAST_HLC: 'lastHlc',
  LAST_PULL_REV: 'lastPullRev',
  MIN_VALID_REV: 'minValidRev',
  SERVER_CLOCK_OFFSET_MS: 'serverClockOffsetMs',
  BOOTSTRAP_COMPLETED: 'bootstrapCompleted',
  BOOTSTRAP_SNAPSHOT_REV: 'bootstrapSnapshotRev',
  BOOTSTRAP_CURSOR: 'bootstrapCursor',
  LAST_SYNCED_AT: 'lastSyncedAt',
  LAST_TOMBSTONE_PRUNE_AT: 'lastTombstonePruneAt',
  SYNCED_CAPABILITY_LEVEL: 'syncedCapabilityLevel',
} as const;

export function makeSyncEntityId(entityType: SyncEntityType, entityKey: string): string {
  return `${entityType}:${entityKey}`;
}
