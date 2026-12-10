import {
  CURRENT_SYNC_CAPABILITY_LEVEL,
  ENTITY_TYPE_TO_DEXIE_TABLE,
  MAX_CLOCK_DRIFT_FUTURE_MS,
  MAX_PULL_PAGE_LIMIT,
  MAX_PUSH_BATCH_SIZE,
  MAX_REQUEST_BODY_BYTES,
  SYNC_ENTITY_TYPES,
  SYNC_PROTOCOL_VERSION,
  TOMBSTONE_RETENTION_DAYS,
  extractPayloadEntityKey,
  formatHlc,
  isClosedExamAttemptStatus,
  measureUtf8Bytes,
  normalizeDeviceShort,
  receiveHlc,
  tryParseHlc,
  type SyncEntityType,
  type SyncMutationInput,
  type SyncPushRequest,
  type SyncServerRecord,
  type SyncedQuestionDraftPayload,
} from '@shared/sync-contract';
import type { Table } from 'dexie';
import { runWithoutSyncOutbox, setOutboxMutationListener, type ExamStudioDatabase } from './db';
import { mintDatabaseHlc, resetLastHlcCache, seedLastHlcCache } from './outboxMiddleware';
import { SyncApiError, fetchSyncBootstrap, fetchSyncPull, postSyncPush } from './syncApi';
import { getAccountNamespace, getOrCreateDeviceId, randomUuidLower } from './syncDevice';
import {
  combineDistinctNotes,
  fromWirePayloadToLocal,
  mergeEntityRecord,
  toWirePayloadWithMeta,
} from './syncMerge';
import {
  SYNC_META_KEYS,
  SYNC_PRIORITY,
  makeSyncEntityId,
  type PracticeAttemptRecord,
  type StorageNamespace,
  type SyncConflictEntry,
  type SyncEngineSnapshot,
  type SyncOutboxEntry,
  type SyncStatusCode,
} from './syncTypes';

export const SYNC_BROADCAST_CHANNEL = 'exam-studio-sync-v1' as const;

const DEFAULT_DEBOUNCE_MS = 5_000;
const DEFAULT_MOCK_SUBMIT_DEBOUNCE_MS = 1_000;
const DEFAULT_VISIBILITY_PULL_MIN_GAP_MS = 30_000;
const DEFAULT_MAX_CONFLICT_ROUNDS = 3;
const BASE_RETRY_DELAY_MS = 2_000;
const MAX_RETRY_DELAY_MS = 300_000; // 5 minutes
const QUOTA_EXCEEDED_MIN_DELAY_MS = 60_000; // 1 minute floor for D1 / Workers daily quota exhaustion
const QUOTA_EXCEEDED_MAX_DELAY_MS = 900_000; // 15 minutes cap for quota exhaustion backoff
const MAX_RETRY_AFTER_MS = 3_600_000; // 1 hour safety ceiling on Retry-After header
const KEEPALIVE_MAX_BYTES = 60 * 1024;
const TOMBSTONE_PRUNE_INTERVAL_MS = 24 * 60 * 60 * 1000;
const TOMBSTONE_RETENTION_MS = TOMBSTONE_RETENTION_DAYS * 24 * 60 * 60 * 1000;

const USER_MESSAGES = {
  offline:
    'Đang ngoại tuyến — mọi thay đổi được lưu an toàn trên máy và sẽ tự đồng bộ khi có mạng.',
  reauth_required:
    'Phiên đăng nhập đã hết hạn — tiến độ mới vẫn được lưu an toàn trên máy này. Hãy đăng nhập lại với Google để tiếp tục đồng bộ.',
  quota_limited:
    'Máy chủ đồng bộ đang tạm giới hạn lượt truy cập. Ứng dụng sẽ tự thử lại sau ít phút.',
  error:
    'Tạm thời chưa thể đồng bộ dữ liệu. Mọi tiến độ vẫn an toàn trên máy này và sẽ được thử lại tự động.',
} as const;

export type CrossTabSyncMessage =
  | { type: 'namespace_changed'; namespace: StorageNamespace; senderId: string; at: number }
  | { type: 'session_ended'; senderId: string; at: number }
  | { type: 'session_expired'; senderId: string; at: number }
  | {
      type: 'sync_completed';
      namespace: StorageNamespace;
      lastPullRev: number;
      senderId: string;
      at: number;
    };

const MODULE_SENDER_ID = `tab-${randomUuidLower().slice(0, 12)}`;

function postCrossTabMessage(message: CrossTabSyncMessage): void {
  if (typeof BroadcastChannel === 'undefined') return;
  try {
    const channel = new BroadcastChannel(SYNC_BROADCAST_CHANNEL);
    channel.postMessage(message);
    channel.close();
  } catch {
    // Ignore restricted/unsupported BroadcastChannel environments
  }
}

export function notifyNamespaceChanged(namespace: StorageNamespace): void {
  postCrossTabMessage({
    type: 'namespace_changed',
    namespace,
    senderId: MODULE_SENDER_ID,
    at: Date.now(),
  });
}

export function notifySessionEnded(): void {
  postCrossTabMessage({
    type: 'session_ended',
    senderId: MODULE_SENDER_ID,
    at: Date.now(),
  });
}

function isBrowserOnline(): boolean {
  if (typeof navigator === 'undefined') return true;
  if (typeof navigator.onLine !== 'boolean') return true;
  return navigator.onLine;
}

function computeBackoffWithJitter(
  failures: number,
  retryAfterSeconds: number | null,
  isQuotaExceeded: boolean = false,
): number {
  const base = isQuotaExceeded ? QUOTA_EXCEEDED_MIN_DELAY_MS : BASE_RETRY_DELAY_MS;
  const cap = isQuotaExceeded ? QUOTA_EXCEEDED_MAX_DELAY_MS : MAX_RETRY_DELAY_MS;
  const exp = Math.min(cap, base * 2 ** Math.max(0, failures - 1));
  // Equal jitter between 50% and 100% of exponential delay to avoid synchronized retry bursts
  const jittered = Math.round(exp * (0.5 + Math.random() * 0.5));
  const retryAfterMs =
    retryAfterSeconds && retryAfterSeconds > 0
      ? Math.min(MAX_RETRY_AFTER_MS, retryAfterSeconds * 1000)
      : 0;
  const floor = isQuotaExceeded ? QUOTA_EXCEEDED_MIN_DELAY_MS : 0;
  return Math.max(floor, jittered, retryAfterMs);
}

function getEntityTable(
  database: ExamStudioDatabase,
  entityType: SyncEntityType,
): Table<Record<string, unknown>, string> {
  const tableName = ENTITY_TYPE_TO_DEXIE_TABLE[entityType];
  return database.table(tableName) as Table<Record<string, unknown>, string>;
}

function toMutationInput(entry: SyncOutboxEntry): SyncMutationInput {
  return {
    idempotencyKey: entry.idempotencyKey,
    entityType: entry.entityType,
    entityKey: entry.entityKey,
    subjectId: entry.subjectId,
    op: entry.op,
    baseServerRev: entry.baseServerRev,
    hlc: entry.hlc,
    schemaVersion: SYNC_PROTOCOL_VERSION,
    payload: entry.op === 'delete' ? null : entry.payload,
  };
}

function packPushBatch(
  candidates: readonly SyncOutboxEntry[],
  deviceId: string,
  clientTimeMs: number,
  maxBodyBytes: number = MAX_REQUEST_BODY_BYTES,
): { selected: SyncOutboxEntry[]; oversized: SyncOutboxEntry[]; byteLength: number } {
  const shell: SyncPushRequest = {
    protocolVersion: SYNC_PROTOCOL_VERSION,
    deviceId,
    clientTimeMs,
    mutations: [],
  };
  const shellBytes = measureUtf8Bytes(JSON.stringify(shell));
  const selected: SyncOutboxEntry[] = [];
  const oversized: SyncOutboxEntry[] = [];
  let runningBytes = shellBytes;

  for (const entry of candidates) {
    if (selected.length >= MAX_PUSH_BATCH_SIZE) break;
    const itemJson = JSON.stringify(toMutationInput(entry));
    const itemBytes = measureUtf8Bytes(itemJson) + (selected.length > 0 ? 1 : 0);
    if (shellBytes + measureUtf8Bytes(itemJson) > maxBodyBytes) {
      oversized.push(entry);
      continue;
    }
    if (runningBytes + itemBytes > maxBodyBytes) {
      break;
    }
    selected.push(entry);
    runningBytes += itemBytes;
  }

  return { selected, oversized, byteLength: runningBytes };
}

function isImmediateSyncReason(reason?: string): boolean {
  return (
    reason === 'manual' ||
    reason === 'pre_logout' ||
    reason === 'online' ||
    reason === 'login' ||
    reason === 'post_migration'
  );
}

function isContiguousAppliedAdvance(
  prevPullRev: number,
  appliedRevs: readonly number[],
  currentRev: number,
): boolean {
  if (currentRev <= prevPullRev) return true;
  if (appliedRevs.length === 0) return false;
  const uniqueSorted = Array.from(new Set(appliedRevs)).sort((a, b) => a - b);
  if (uniqueSorted.length !== currentRev - prevPullRev) return false;
  for (let i = 0; i < uniqueSorted.length; i += 1) {
    if (uniqueSorted[i] !== prevPullRev + 1 + i) return false;
  }
  return true;
}

export interface CloudSyncEngineOptions {
  userId: string;
  database: ExamStudioDatabase;
  deviceId?: string;
  fetchImpl?: typeof fetch;
  onRemoteDataApplied?: (info: { changedSettings: boolean; appliedCount: number }) => void;
  onSessionExpired?: () => void;
  debounceMs?: number;
  mockSubmitDebounceMs?: number;
  visibilityPullMinGapMs?: number;
  maxConflictRounds?: number;
}

interface ApplyTracker {
  changedSettings: boolean;
  appliedCount: number;
  hadRequeue: boolean;
}

export class CloudSyncEngine {
  private readonly userId: string;
  private readonly database: ExamStudioDatabase;
  private readonly deviceId: string;
  private readonly deviceShort8: string;
  private readonly fetchImpl?: typeof fetch;
  private readonly onRemoteDataApplied?: (info: {
    changedSettings: boolean;
    appliedCount: number;
  }) => void;
  private readonly onSessionExpired?: () => void;
  private readonly debounceMs: number;
  private readonly mockSubmitDebounceMs: number;
  private readonly visibilityPullMinGapMs: number;
  private readonly maxConflictRounds: number;
  private readonly senderId = `eng-${randomUuidLower().slice(0, 12)}`;

  private namespace: StorageNamespace | null = null;
  private started = false;
  private stopped = false;
  private stopController: AbortController | null = null;
  private debounceTimer: ReturnType<typeof setTimeout> | null = null;
  private retryTimer: ReturnType<typeof setTimeout> | null = null;
  private inFlightSync: Promise<{ ok: boolean; status: SyncStatusCode }> | null = null;
  private rerunRequested = false;
  private consecutiveFailures = 0;
  private backoffUntilMs: number | null = null;
  private backoffStatus: 'quota_limited' | 'error' | null = null;
  private sessionExpiredNotified = false;
  private hiddenAtMs: number | null = null;
  private broadcastChannel: BroadcastChannel | null = null;
  private readonly listeners = new Set<(snapshot: SyncEngineSnapshot) => void>();

  private snapshot: SyncEngineSnapshot = {
    status: isBrowserOnline() ? 'synced' : 'offline',
    pendingCount: 0,
    openConflictCount: 0,
    lastSyncedAt: null,
    lastPullRev: 0,
    isOnline: isBrowserOnline(),
    nextRetryAt: null,
    userMessage: isBrowserOnline() ? null : USER_MESSAGES.offline,
  };

  constructor(options: CloudSyncEngineOptions) {
    this.userId = options.userId;
    this.database = options.database;
    this.deviceId = options.deviceId ?? getOrCreateDeviceId();
    this.deviceShort8 = normalizeDeviceShort(this.deviceId);
    this.fetchImpl = options.fetchImpl;
    this.onRemoteDataApplied = options.onRemoteDataApplied;
    this.onSessionExpired = options.onSessionExpired;
    this.debounceMs = options.debounceMs ?? DEFAULT_DEBOUNCE_MS;
    this.mockSubmitDebounceMs = options.mockSubmitDebounceMs ?? DEFAULT_MOCK_SUBMIT_DEBOUNCE_MS;
    this.visibilityPullMinGapMs =
      options.visibilityPullMinGapMs ?? DEFAULT_VISIBILITY_PULL_MIN_GAP_MS;
    this.maxConflictRounds = options.maxConflictRounds ?? DEFAULT_MAX_CONFLICT_ROUNDS;
  }

  getSnapshot(): SyncEngineSnapshot {
    return { ...this.snapshot };
  }

  subscribe(listener: (snap: SyncEngineSnapshot) => void): () => void {
    this.listeners.add(listener);
    listener(this.getSnapshot());
    return () => {
      this.listeners.delete(listener);
    };
  }

  private updateSnapshot(patch: Partial<SyncEngineSnapshot>): void {
    const next: SyncEngineSnapshot = { ...this.snapshot, ...patch };
    if (
      next.status === this.snapshot.status &&
      next.pendingCount === this.snapshot.pendingCount &&
      next.openConflictCount === this.snapshot.openConflictCount &&
      next.lastSyncedAt === this.snapshot.lastSyncedAt &&
      next.lastPullRev === this.snapshot.lastPullRev &&
      next.isOnline === this.snapshot.isOnline &&
      next.nextRetryAt === this.snapshot.nextRetryAt &&
      next.userMessage === this.snapshot.userMessage
    ) {
      return;
    }
    this.snapshot = next;
    const copy = this.getSnapshot();
    for (const listener of this.listeners) {
      listener(copy);
    }
  }

  start(): void {
    if (this.started && !this.stopped) return;
    this.started = true;
    this.stopped = false;
    this.stopController = new AbortController();

    void getAccountNamespace(this.userId).then((ns) => {
      if (!this.stopped) {
        this.namespace = ns;
      }
    });

    setOutboxMutationListener(this.database, ({ priority }) => {
      this.notifyLocalMutation(priority);
    });

    if (typeof window !== 'undefined') {
      window.addEventListener('online', this.handleOnline);
      window.addEventListener('offline', this.handleOffline);
    }
    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', this.handleVisibilityChange);
    }
    if (typeof BroadcastChannel !== 'undefined') {
      try {
        this.broadcastChannel = new BroadcastChannel(SYNC_BROADCAST_CHANNEL);
        this.broadcastChannel.addEventListener('message', this.handleBroadcastMessage);
      } catch {
        this.broadcastChannel = null;
      }
    }

    void this.refreshStateFromDb(true);
  }

  stop(): void {
    this.stopped = true;
    this.started = false;
    this.rerunRequested = false;
    this.clearTimers();
    if (this.stopController) {
      this.stopController.abort();
      this.stopController = null;
    }
    setOutboxMutationListener(this.database, null);
    if (typeof window !== 'undefined') {
      window.removeEventListener('online', this.handleOnline);
      window.removeEventListener('offline', this.handleOffline);
    }
    if (typeof document !== 'undefined') {
      document.removeEventListener('visibilitychange', this.handleVisibilityChange);
    }
    if (this.broadcastChannel) {
      this.broadcastChannel.removeEventListener('message', this.handleBroadcastMessage);
      this.broadcastChannel.close();
      this.broadcastChannel = null;
    }
  }

  private isInBackoffWindow(nowMs: number = Date.now()): boolean {
    return this.backoffUntilMs !== null && nowMs < this.backoffUntilMs;
  }

  private ensureBackoffRetryArmed(nowMs: number = Date.now()): void {
    if (this.backoffUntilMs === null || this.stopped) return;
    const remaining = Math.max(0, this.backoffUntilMs - nowMs);
    if (this.retryTimer === null) {
      this.retryTimer = setTimeout(() => {
        this.retryTimer = null;
        if (!this.stopped) {
          void this.syncNow({ reason: 'retry' });
        }
      }, remaining);
    }
  }

  notifyLocalMutation(priority: number = SYNC_PRIORITY.DEFAULT): void {
    if (this.stopped) return;
    if (this.isInBackoffWindow()) {
      this.ensureBackoffRetryArmed();
    }
    void this.refreshCountsOnly().then((pendingCount) => {
      if (this.stopped) return;
      if (this.snapshot.status === 'reauth_required') {
        return;
      }
      if (!isBrowserOnline()) {
        this.updateSnapshot({
          isOnline: false,
          status: 'offline',
          pendingCount,
          userMessage: USER_MESSAGES.offline,
        });
        return;
      }
      // Never override an active quota/error backoff window with a 5s debounce burst
      if (this.isInBackoffWindow()) {
        this.ensureBackoffRetryArmed();
        if (this.debounceTimer !== null) {
          clearTimeout(this.debounceTimer);
          this.debounceTimer = null;
        }
        return;
      }
      if (this.snapshot.status !== 'syncing' && pendingCount > 0) {
        this.updateSnapshot({ status: 'pending', userMessage: null });
      }
      const delay =
        priority >= SYNC_PRIORITY.CLOSED_EXAM_ATTEMPT
          ? this.mockSubmitDebounceMs
          : this.debounceMs;
      this.scheduleDebounce(delay);
    });
  }

  async syncNow(options?: { reason?: string }): Promise<{ ok: boolean; status: SyncStatusCode }> {
    if (this.stopped) {
      return { ok: false, status: this.snapshot.status };
    }
    const reason = options?.reason;
    const allowDuringBackoff =
      reason === 'manual' || reason === 'pre_logout' || reason === 'login';
    if (!allowDuringBackoff && this.isInBackoffWindow()) {
      this.ensureBackoffRetryArmed();
      return { ok: false, status: this.snapshot.status };
    }
    if (this.inFlightSync) {
      this.rerunRequested = true;
      await this.inFlightSync;
      if (!this.stopped && this.rerunRequested) {
        this.rerunRequested = false;
        return this.syncNow(options);
      }
      return {
        ok: this.snapshot.status === 'synced',
        status: this.snapshot.status,
      };
    }

    const cycle = this.withLeaderLock(() => this.executeSyncCycle(options?.reason));
    this.inFlightSync = cycle;
    try {
      const result = await cycle;
      if (!this.stopped && this.rerunRequested) {
        this.rerunRequested = false;
        this.inFlightSync = null;
        return this.syncNow({ reason: 'coalesced' });
      }
      return result;
    } finally {
      if (this.inFlightSync === cycle) {
        this.inFlightSync = null;
      }
    }
  }

  async listOpenConflicts(): Promise<SyncConflictEntry[]> {
    return this.database._syncConflicts.where('status').equals('open').sortBy('createdAt');
  }

  async resolveDraftConflict(
    conflictId: string,
    choice: 'keep_local' | 'use_remote' | 'combine_notes',
  ): Promise<void> {
    let shouldPush = false;
    let resolved = false;

    await runWithoutSyncOutbox(this.database, async () => {
      const conflict = await this.database._syncConflicts.get(conflictId);
      if (!conflict || conflict.status !== 'open' || conflict.entityType !== 'question_draft') {
        return;
      }
      resolved = true;
      const entityId = makeSyncEntityId('question_draft', conflict.entityKey);
      const [meta, lastHlcRow, offsetRow] = await Promise.all([
        this.database._syncEntityMeta.get(entityId),
        this.database._syncMeta.get(SYNC_META_KEYS.LAST_HLC),
        this.database._syncMeta.get(SYNC_META_KEYS.SERVER_CLOCK_OFFSET_MS),
      ]);
      const baseServerRev = Math.max(conflict.remoteServerRev ?? 0, meta?.serverRev ?? 0);
      const storedLastHlc =
        typeof lastHlcRow?.value === 'string' && tryParseHlc(lastHlcRow.value)
          ? lastHlcRow.value
          : null;
      const offsetMs =
        typeof offsetRow?.value === 'number' && Number.isFinite(offsetRow.value)
          ? offsetRow.value
          : 0;
      const wallNow = Date.now();
      const adjustedNow = Math.max(0, wallNow + offsetMs);
      const nextHlc = receiveHlc(storedLastHlc, conflict.remoteHlc, adjustedNow, this.deviceShort8);
      seedLastHlcCache(this.database, nextHlc);

      const localDraft = conflict.localPayload as unknown as SyncedQuestionDraftPayload;
      const remoteWasDeleted = conflict.remotePayload._deleted === true;
      const remoteDraft = conflict.remotePayload as unknown as SyncedQuestionDraftPayload;

      if (choice === 'use_remote') {
        if (remoteWasDeleted) {
          await this.database.questionDrafts.delete(conflict.entityKey);
          await this.database._syncTombstones.put({
            id: entityId,
            entityType: 'question_draft',
            entityKey: conflict.entityKey,
            subjectId: conflict.subjectId,
            hlc: conflict.remoteHlc,
            serverRev: baseServerRev,
            deletedAt: wallNow,
          });
          await this.database._syncEntityMeta.put({
            id: entityId,
            entityType: 'question_draft',
            entityKey: conflict.entityKey,
            serverRev: baseServerRev,
            hlc: conflict.remoteHlc,
            updatedAt: wallNow,
          });
        } else {
          const { localRecord, entityMeta } = fromWirePayloadToLocal(
            'question_draft',
            conflict.entityKey,
            remoteDraft as unknown as Record<string, unknown>,
            null,
            baseServerRev,
            conflict.remoteHlc,
            wallNow,
          );
          await getEntityTable(this.database, 'question_draft').put(localRecord);
          await this.database._syncEntityMeta.put(entityMeta);
          await this.database._syncTombstones.delete(entityId);
        }
        await this.database._syncOutbox.delete(entityId);
      } else {
        const chosenDraft: SyncedQuestionDraftPayload =
          choice === 'combine_notes' && !remoteWasDeleted
            ? {
                ...localDraft,
                scratchpad: combineDistinctNotes(
                  localDraft.scratchpad,
                  remoteDraft.scratchpad,
                  32_000,
                ),
                revealedHintLevel: Math.max(
                  localDraft.revealedHintLevel,
                  remoteDraft.revealedHintLevel,
                ) as 0 | 1 | 2 | 3,
                updatedAt: Math.max(localDraft.updatedAt, remoteDraft.updatedAt, wallNow),
              }
            : {
                ...localDraft,
                updatedAt: Math.max(localDraft.updatedAt, wallNow),
              };
        const { localRecord, entityMeta } = fromWirePayloadToLocal(
          'question_draft',
          conflict.entityKey,
          chosenDraft as unknown as Record<string, unknown>,
          null,
          baseServerRev,
          nextHlc,
          wallNow,
        );
        await getEntityTable(this.database, 'question_draft').put(localRecord);
        await this.database._syncEntityMeta.put(entityMeta);
        await this.database._syncTombstones.delete(entityId);
        await this.database._syncOutbox.put({
          outboxId: entityId,
          entityType: 'question_draft',
          entityKey: conflict.entityKey,
          subjectId: conflict.subjectId,
          op: 'upsert',
          baseServerRev,
          hlc: nextHlc,
          idempotencyKey: `mut-${randomUuidLower()}`,
          payload: chosenDraft as unknown as Record<string, unknown>,
          priority: SYNC_PRIORITY.DEFAULT,
          createdAt: wallNow,
          updatedAt: wallNow,
          attempts: 0,
          nextRetryAt: 0,
        });
        await this.database._syncMeta.put({
          key: SYNC_META_KEYS.LAST_HLC,
          value: nextHlc,
          updatedAt: wallNow,
        });
        shouldPush = true;
      }

      await this.database._syncConflicts.put({
        ...conflict,
        status: 'resolved',
        resolvedAt: wallNow,
        resolution: choice,
      });
    });

    if (!resolved) return;
    await this.refreshStateFromDb(false);
    this.onRemoteDataApplied?.({ changedSettings: false, appliedCount: 1 });
    if (shouldPush) {
      this.notifyLocalMutation(SYNC_PRIORITY.DEFAULT);
    }
  }

  async dismissConflict(conflictId: string): Promise<void> {
    await runWithoutSyncOutbox(this.database, async () => {
      const conflict = await this.database._syncConflicts.get(conflictId);
      if (!conflict || conflict.status !== 'open') return;
      await this.database._syncConflicts.put({
        ...conflict,
        status: 'resolved',
        resolvedAt: Date.now(),
        resolution: 'acknowledged',
      });
    });
    await this.refreshStateFromDb(false);
  }

  // -------------------------------------------------------------------------
  // Event Handlers & Timers (Zero Idle Polling)
  // -------------------------------------------------------------------------

  private readonly handleOnline = (): void => {
    if (this.stopped) return;
    if (this.isInBackoffWindow() && this.backoffStatus) {
      this.ensureBackoffRetryArmed();
      this.updateSnapshot({
        isOnline: true,
        status: this.backoffStatus,
        nextRetryAt: this.backoffUntilMs,
        userMessage: USER_MESSAGES[this.backoffStatus],
      });
      return;
    }
    this.updateSnapshot({ isOnline: true, userMessage: null });
    void this.syncNow({ reason: 'online' });
  };

  private readonly handleOffline = (): void => {
    if (this.stopped) return;
    this.clearTimers();
    this.updateSnapshot({
      isOnline: false,
      status: 'offline',
      nextRetryAt: null,
      userMessage: USER_MESSAGES.offline,
    });
  };

  private readonly handleVisibilityChange = (): void => {
    if (this.stopped || typeof document === 'undefined') return;
    if (document.visibilityState === 'hidden') {
      this.hiddenAtMs = Date.now();
      if (
        this.snapshot.pendingCount > 0 &&
        isBrowserOnline() &&
        !this.inFlightSync &&
        !this.isInBackoffWindow() &&
        this.snapshot.status !== 'reauth_required'
      ) {
        void this.flushKeepaliveBestEffort();
      }
      return;
    }
    if (document.visibilityState === 'visible') {
      const hiddenAt = this.hiddenAtMs;
      this.hiddenAtMs = null;
      if (
        hiddenAt !== null &&
        Date.now() - hiddenAt >= this.visibilityPullMinGapMs &&
        !this.isInBackoffWindow() &&
        this.snapshot.status !== 'reauth_required'
      ) {
        void this.syncNow({ reason: 'visibility' });
      }
    }
  };

  private readonly handleBroadcastMessage = (event: MessageEvent<unknown>): void => {
    if (this.stopped || !event.data || typeof event.data !== 'object') return;
    const msg = event.data as Partial<CrossTabSyncMessage>;
    if (msg.senderId === this.senderId) return;
    if (msg.type === 'sync_completed' && this.namespace && msg.namespace === this.namespace) {
      const prevRev = this.snapshot.lastPullRev;
      void this.refreshStateFromDb(false).then(() => {
        if (!this.stopped && typeof msg.lastPullRev === 'number' && msg.lastPullRev > prevRev) {
          this.onRemoteDataApplied?.({ changedSettings: true, appliedCount: 1 });
        }
      });
    } else if (msg.type === 'session_expired') {
      this.clearTimers();
      this.updateSnapshot({
        status: 'reauth_required',
        nextRetryAt: null,
        userMessage: USER_MESSAGES.reauth_required,
      });
    }
  };

  private clearTimers(): void {
    if (this.debounceTimer !== null) {
      clearTimeout(this.debounceTimer);
      this.debounceTimer = null;
    }
    if (this.retryTimer !== null) {
      clearTimeout(this.retryTimer);
      this.retryTimer = null;
    }
  }

  private scheduleDebounce(delayMs: number): void {
    if (this.stopped || this.isInBackoffWindow()) return;
    if (this.debounceTimer !== null) {
      clearTimeout(this.debounceTimer);
    }
    this.debounceTimer = setTimeout(() => {
      this.debounceTimer = null;
      if (!this.stopped) {
        void this.syncNow({ reason: 'debounced_mutation' });
      }
    }, Math.max(0, delayMs));
  }

  private scheduleRetry(delayMs: number): number {
    this.clearTimers();
    const nextRetryAt = Date.now() + delayMs;
    if (!this.stopped) {
      this.retryTimer = setTimeout(() => {
        this.retryTimer = null;
        if (!this.stopped) {
          void this.syncNow({ reason: 'retry' });
        }
      }, delayMs);
    }
    return nextRetryAt;
  }

  private async withLeaderLock<T>(task: () => Promise<T>): Promise<T> {
    const locks = typeof navigator !== 'undefined' ? navigator.locks : undefined;
    if (!locks || typeof locks.request !== 'function') {
      return task();
    }
    try {
      return await locks.request(
        `exam-studio-sync-leader:${this.database.name}`,
        { mode: 'exclusive' },
        () => task(),
      );
    } catch {
      return task();
    }
  }

  private async refreshCountsOnly(): Promise<number> {
    const [pendingCount, openConflictCount] = await Promise.all([
      this.database._syncOutbox.count(),
      this.database._syncConflicts.where('status').equals('open').count(),
    ]);
    this.updateSnapshot({ pendingCount, openConflictCount });
    return pendingCount;
  }

  private async refreshStateFromDb(updateStatus: boolean): Promise<void> {
    const [pendingCount, openConflictCount, lastPullRow, lastSyncedRow, lastHlcRow] =
      await Promise.all([
        this.database._syncOutbox.count(),
        this.database._syncConflicts.where('status').equals('open').count(),
        this.database._syncMeta.get(SYNC_META_KEYS.LAST_PULL_REV),
        this.database._syncMeta.get(SYNC_META_KEYS.LAST_SYNCED_AT),
        this.database._syncMeta.get(SYNC_META_KEYS.LAST_HLC),
      ]);
    const lastPullRev =
      typeof lastPullRow?.value === 'number' && Number.isFinite(lastPullRow.value)
        ? lastPullRow.value
        : 0;
    const lastSyncedAt =
      typeof lastSyncedRow?.value === 'number' && Number.isFinite(lastSyncedRow.value)
        ? lastSyncedRow.value
        : null;
    if (typeof lastHlcRow?.value === 'string' && tryParseHlc(lastHlcRow.value)) {
      seedLastHlcCache(this.database, lastHlcRow.value);
    }

    const patch: Partial<SyncEngineSnapshot> = {
      pendingCount,
      openConflictCount,
      lastPullRev,
      lastSyncedAt,
      isOnline: isBrowserOnline(),
    };
    if (updateStatus && this.snapshot.status !== 'reauth_required') {
      if (!isBrowserOnline()) {
        patch.status = 'offline';
        patch.userMessage = USER_MESSAGES.offline;
      } else if (pendingCount > 0) {
        patch.status = 'pending';
        patch.userMessage = null;
      } else {
        patch.status = 'synced';
        patch.userMessage = null;
      }
    }
    this.updateSnapshot(patch);
  }

  private async flushKeepaliveBestEffort(): Promise<void> {
    if (this.stopped || !isBrowserOnline()) return;
    try {
      const now = Date.now();
      const rows = (await this.database._syncOutbox.toArray())
        .filter((entry) => entry.nextRetryAt <= now)
        .sort(
          (a, b) =>
            b.priority - a.priority ||
            (a.hlc < b.hlc ? -1 : a.hlc > b.hlc ? 1 : 0) ||
            a.createdAt - b.createdAt,
        );
      if (rows.length === 0) return;
      const packed = packPushBatch(rows, this.deviceId, now, KEEPALIVE_MAX_BYTES);
      if (packed.selected.length === 0 || packed.byteLength > KEEPALIVE_MAX_BYTES) return;
      await postSyncPush(
        {
          protocolVersion: SYNC_PROTOCOL_VERSION,
          deviceId: this.deviceId,
          clientTimeMs: now,
          mutations: packed.selected.map(toMutationInput),
        },
        undefined,
        this.fetchImpl,
        { keepalive: true },
      );
    } catch {
      // Idempotent outbox remains persisted and will flush cleanly on next visit
    }
  }

  // -------------------------------------------------------------------------
  // Main Sync Pipeline: Bootstrap -> Push (with OCC merge) -> Pull
  // -------------------------------------------------------------------------

  private async executeSyncCycle(
    reason?: string,
  ): Promise<{ ok: boolean; status: SyncStatusCode }> {
    this.clearTimers();
    await this.refreshStateFromDb(false);
    if (this.stopped) {
      return { ok: false, status: this.snapshot.status };
    }
    if (!isBrowserOnline()) {
      this.updateSnapshot({
        isOnline: false,
        status: 'offline',
        nextRetryAt: null,
        userMessage: USER_MESSAGES.offline,
      });
      return { ok: false, status: 'offline' };
    }

    this.updateSnapshot({
      isOnline: true,
      status: 'syncing',
      nextRetryAt: null,
      userMessage: null,
    });

    if (!this.stopController) {
      this.stopController = new AbortController();
    }
    const signal = this.stopController.signal;
    const tracker: ApplyTracker = { changedSettings: false, appliedCount: 0, hadRequeue: false };
    const ignoreBackoff = isImmediateSyncReason(reason);

    try {
      const [bootstrapDoneRow, capLevelRow] = await Promise.all([
        this.database._syncMeta.get(SYNC_META_KEYS.BOOTSTRAP_COMPLETED),
        this.database._syncMeta.get(SYNC_META_KEYS.SYNCED_CAPABILITY_LEVEL),
      ]);
      const syncedCapLevel =
        typeof capLevelRow?.value === 'number' && Number.isFinite(capLevelRow.value)
          ? capLevelRow.value
          : 1;
      const needsCapabilityCatchUp =
        bootstrapDoneRow?.value === true && syncedCapLevel < CURRENT_SYNC_CAPABILITY_LEVEL;
      if (bootstrapDoneRow?.value !== true || needsCapabilityCatchUp) {
        await this.runBootstrap({
          includeTombstones: false,
          forcedReconcile: false,
          isCapabilityCatchUp: needsCapabilityCatchUp,
          signal,
          tracker,
        });
      }
      if (this.stopped) {
        return { ok: false, status: this.snapshot.status };
      }

      const pushSummary = await this.runPushPhase({ ignoreBackoff, signal, tracker });
      if (this.stopped) {
        return { ok: false, status: this.snapshot.status };
      }

      const lastPullRow = await this.database._syncMeta.get(SYNC_META_KEYS.LAST_PULL_REV);
      const currentCursor =
        typeof lastPullRow?.value === 'number' && Number.isFinite(lastPullRow.value)
          ? lastPullRow.value
          : 0;

      const skipPull =
        pushSummary.lastServerCurrentRev !== null &&
        !pushSummary.sawConflict &&
        isContiguousAppliedAdvance(
          currentCursor,
          pushSummary.appliedRevs,
          pushSummary.lastServerCurrentRev,
        );

      if (skipPull && pushSummary.lastServerCurrentRev !== null && pushSummary.lastServerCurrentRev > currentCursor) {
        await runWithoutSyncOutbox(this.database, async () => {
          await this.database._syncMeta.put({
            key: SYNC_META_KEYS.LAST_PULL_REV,
            value: pushSummary.lastServerCurrentRev,
            updatedAt: Date.now(),
          });
        });
      } else if (!skipPull) {
        try {
          await this.runPullPhase({ signal, tracker });
        } catch (err) {
          if (err instanceof SyncApiError && (err.status === 410 || err.code === 'CURSOR_EXPIRED')) {
            await this.runBootstrap({
              includeTombstones: true,
              forcedReconcile: true,
              signal,
              tracker,
            });
            // Push any local pending records preserved during forced reconcile
            await this.runPushPhase({ ignoreBackoff: true, signal, tracker });
          } else {
            throw err;
          }
        }
      }

      await this.pruneExpiredTombstonesLazily();

      const syncedAt = Date.now();
      await runWithoutSyncOutbox(this.database, async () => {
        await this.database._syncMeta.put({
          key: SYNC_META_KEYS.LAST_SYNCED_AT,
          value: syncedAt,
          updatedAt: syncedAt,
        });
      });

      this.consecutiveFailures = 0;
      this.backoffUntilMs = null;
      this.backoffStatus = null;
      this.sessionExpiredNotified = false;
      await this.refreshStateFromDb(false);

      const finalStatus: SyncStatusCode = this.snapshot.pendingCount > 0 ? 'pending' : 'synced';
      this.updateSnapshot({
        status: finalStatus,
        lastSyncedAt: syncedAt,
        nextRetryAt: null,
        userMessage: null,
      });

      if (tracker.appliedCount > 0) {
        this.onRemoteDataApplied?.({
          changedSettings: tracker.changedSettings,
          appliedCount: tracker.appliedCount,
        });
      }

      const ns = this.namespace ?? (await getAccountNamespace(this.userId));
      this.namespace = ns;
      postCrossTabMessage({
        type: 'sync_completed',
        namespace: ns,
        lastPullRev: this.snapshot.lastPullRev,
        senderId: this.senderId,
        at: syncedAt,
      });

      return { ok: true, status: finalStatus };
    } catch (err) {
      if (this.stopped) {
        return { ok: false, status: this.snapshot.status };
      }
      if (err instanceof SyncApiError && err.code === 'ABORTED') {
        await this.refreshStateFromDb(true);
        return { ok: false, status: this.snapshot.status };
      }

      if (err instanceof SyncApiError && (err.status === 401 || err.code === 'UNAUTHORIZED')) {
        this.clearTimers();
        this.backoffUntilMs = null;
        this.backoffStatus = null;
        this.updateSnapshot({
          status: 'reauth_required',
          nextRetryAt: null,
          userMessage: USER_MESSAGES.reauth_required,
        });
        postCrossTabMessage({
          type: 'session_expired',
          senderId: this.senderId,
          at: Date.now(),
        });
        if (!this.sessionExpiredNotified) {
          this.sessionExpiredNotified = true;
          this.onSessionExpired?.();
        }
        return { ok: false, status: 'reauth_required' };
      }

      if (!isBrowserOnline()) {
        this.clearTimers();
        this.updateSnapshot({
          isOnline: false,
          status: 'offline',
          nextRetryAt: null,
          userMessage: USER_MESSAGES.offline,
        });
        return { ok: false, status: 'offline' };
      }

      this.consecutiveFailures += 1;

      if (
        err instanceof SyncApiError &&
        (err.status === 429 ||
          err.status === 503 ||
          err.code === 'RATE_LIMITED' ||
          err.code === 'QUOTA_EXCEEDED')
      ) {
        const isQuotaExceeded = err.code === 'QUOTA_EXCEEDED' || err.status === 503;
        const delayMs = computeBackoffWithJitter(
          this.consecutiveFailures,
          err.retryAfterSeconds,
          isQuotaExceeded,
        );
        const nextRetryAt = this.scheduleRetry(delayMs);
        this.backoffUntilMs = nextRetryAt;
        this.backoffStatus = 'quota_limited';
        this.updateSnapshot({
          status: 'quota_limited',
          nextRetryAt,
          userMessage: USER_MESSAGES.quota_limited,
        });
        return { ok: false, status: 'quota_limited' };
      }

      const retryAfter = err instanceof SyncApiError ? err.retryAfterSeconds : null;
      const delayMs = computeBackoffWithJitter(this.consecutiveFailures, retryAfter, false);
      const nextRetryAt = this.scheduleRetry(delayMs);
      this.backoffUntilMs = nextRetryAt;
      this.backoffStatus = 'error';
      this.updateSnapshot({
        status: 'error',
        nextRetryAt,
        userMessage: USER_MESSAGES.error,
      });
      return { ok: false, status: 'error' };
    }
  }

  private async updateServerClockOffset(serverTimeMs: number): Promise<number> {
    const offset = Math.trunc(serverTimeMs - Date.now());
    await this.database._syncMeta.put({
      key: SYNC_META_KEYS.SERVER_CLOCK_OFFSET_MS,
      value: offset,
      updatedAt: Date.now(),
    });
    return offset;
  }

  private async runBootstrap(params: {
    includeTombstones: boolean;
    forcedReconcile: boolean;
    isCapabilityCatchUp?: boolean;
    signal?: AbortSignal;
    tracker: ApplyTracker;
  }): Promise<void> {
    const { includeTombstones, forcedReconcile, isCapabilityCatchUp = false, signal, tracker } = params;
    let cursor: string | undefined;
    let snapshotRev: number | undefined;

    if (!forcedReconcile) {
      const [savedCursor, savedSnapRev] = await Promise.all([
        this.database._syncMeta.get(SYNC_META_KEYS.BOOTSTRAP_CURSOR),
        this.database._syncMeta.get(SYNC_META_KEYS.BOOTSTRAP_SNAPSHOT_REV),
      ]);
      if (typeof savedCursor?.value === 'string' && savedCursor.value.length > 0) {
        cursor = savedCursor.value;
      }
      if (typeof savedSnapRev?.value === 'number' && Number.isFinite(savedSnapRev.value)) {
        snapshotRev = savedSnapRev.value;
      }
    } else {
      await runWithoutSyncOutbox(this.database, async () => {
        await this.database._syncMeta.bulkDelete([
          SYNC_META_KEYS.BOOTSTRAP_CURSOR,
          SYNC_META_KEYS.BOOTSTRAP_SNAPSHOT_REV,
        ]);
      });
    }

    const seenServerKeys = new Set<string>();
    let finalSnapshotRev = snapshotRev ?? 0;
    let finalMinValidRev = 0;
    let restartedAfterExpiry = false;

    for (;;) {
      if (this.stopped) return;
      let page;
      try {
        page = await fetchSyncBootstrap(
          {
            ...(cursor !== undefined ? { cursor } : {}),
            ...(snapshotRev !== undefined ? { snapshotRev } : {}),
            limit: MAX_PULL_PAGE_LIMIT,
            includeTombstones,
          },
          signal,
          this.fetchImpl,
        );
      } catch (err) {
        if (
          !restartedAfterExpiry &&
          err instanceof SyncApiError &&
          (err.status === 410 || err.code === 'CURSOR_EXPIRED')
        ) {
          restartedAfterExpiry = true;
          cursor = undefined;
          snapshotRev = undefined;
          seenServerKeys.clear();
          continue;
        }
        throw err;
      }

      finalSnapshotRev = page.snapshotRev;
      finalMinValidRev = page.minValidRev;
      snapshotRev = page.snapshotRev;
      cursor = page.nextCursor ?? undefined;

      // Apply practice_attempt events before question_progress in the same page
      const orderedRecords = [...page.records].sort((a, b) => {
        const ra = a.entityType === 'practice_attempt' ? 0 : 1;
        const rb = b.entityType === 'practice_attempt' ? 0 : 1;
        return ra - rb;
      });

      await runWithoutSyncOutbox(this.database, async () => {
        const offsetMs = await this.updateServerClockOffset(page.serverTimeMs);
        for (const rec of orderedRecords) {
          seenServerKeys.add(makeSyncEntityId(rec.entityType, rec.entityKey));
          await this.applyRemoteRecordInsideTx(rec, offsetMs, {
            fromPushConflict: false,
            isCapabilityCatchUp,
            tracker,
          });
        }
        const now = Date.now();
        await this.database._syncMeta.bulkPut([
          {
            key: SYNC_META_KEYS.BOOTSTRAP_SNAPSHOT_REV,
            value: page.snapshotRev,
            updatedAt: now,
          },
          {
            key: SYNC_META_KEYS.BOOTSTRAP_CURSOR,
            value: page.nextCursor,
            updatedAt: now,
          },
        ]);
      });

      if (!page.hasMore || !page.nextCursor) {
        break;
      }
    }

    await runWithoutSyncOutbox(this.database, async () => {
      if (forcedReconcile) {
        const [outboxRows, openConflicts] = await Promise.all([
          this.database._syncOutbox.toArray(),
          this.database._syncConflicts.where('status').equals('open').toArray(),
        ]);
        const protectedKeys = new Set<string>();
        for (const row of outboxRows) {
          protectedKeys.add(makeSyncEntityId(row.entityType, row.entityKey));
        }
        for (const conflict of openConflicts) {
          protectedKeys.add(makeSyncEntityId(conflict.entityType, conflict.entityKey));
        }

        for (const entityType of SYNC_ENTITY_TYPES) {
          if (entityType === 'app_settings') continue;
          const table = getEntityTable(this.database, entityType);
          const rows = await table.toArray();
          for (const row of rows) {
            if (entityType === 'reading_progress' && row.isCustomPdf === true) {
              continue;
            }
            const key = extractPayloadEntityKey(entityType, row);
            if (!key) continue;
            const entityId = makeSyncEntityId(entityType, key);
            if (seenServerKeys.has(entityId) || protectedKeys.has(entityId)) {
              continue;
            }
            if (
              entityType === 'question_draft' &&
              typeof row.scratchpad === 'string' &&
              row.scratchpad.trim().length > 0
            ) {
              const meta = await this.database._syncEntityMeta.get(entityId);
              if ((meta?.serverRev ?? 0) === 0) {
                continue;
              }
            }
            await table.delete(key);
            await this.database._syncEntityMeta.delete(entityId);
            tracker.appliedCount += 1;
          }
        }
      }

      const prevPullRow = await this.database._syncMeta.get(SYNC_META_KEYS.LAST_PULL_REV);
      const prevPullRev =
        typeof prevPullRow?.value === 'number' && Number.isFinite(prevPullRow.value)
          ? prevPullRow.value
          : 0;
      const nextPullRev = forcedReconcile
        ? finalSnapshotRev
        : Math.max(prevPullRev, finalSnapshotRev);
      const now = Date.now();
      await this.database._syncMeta.bulkPut([
        { key: SYNC_META_KEYS.BOOTSTRAP_COMPLETED, value: true, updatedAt: now },
        {
          key: SYNC_META_KEYS.SYNCED_CAPABILITY_LEVEL,
          value: CURRENT_SYNC_CAPABILITY_LEVEL,
          updatedAt: now,
        },
        { key: SYNC_META_KEYS.LAST_PULL_REV, value: nextPullRev, updatedAt: now },
        { key: SYNC_META_KEYS.MIN_VALID_REV, value: finalMinValidRev, updatedAt: now },
      ]);
      await this.database._syncMeta.bulkDelete([
        SYNC_META_KEYS.BOOTSTRAP_CURSOR,
        SYNC_META_KEYS.BOOTSTRAP_SNAPSHOT_REV,
      ]);
    });
  }

  private async runPushPhase(params: {
    ignoreBackoff: boolean;
    signal?: AbortSignal;
    tracker: ApplyTracker;
  }): Promise<{ lastServerCurrentRev: number | null; appliedRevs: number[]; sawConflict: boolean }> {
    const { ignoreBackoff, signal, tracker } = params;
    let lastServerCurrentRev: number | null = null;
    const appliedRevs: number[] = [];
    let sawConflict = false;
    let conflictRound = 0;
    const deferredInCycle = new Set<string>();

    for (;;) {
      if (this.stopped) break;
      const now = Date.now();
      const allOutbox = await this.database._syncOutbox.toArray();
      const eligible = allOutbox
        .filter((entry) => {
          if (deferredInCycle.has(entry.idempotencyKey)) return false;
          return ignoreBackoff ? true : entry.nextRetryAt <= now;
        })
        .sort(
          (a, b) =>
            b.priority - a.priority ||
            (a.hlc < b.hlc ? -1 : a.hlc > b.hlc ? 1 : 0) ||
            a.createdAt - b.createdAt,
        );

      if (eligible.length === 0) break;

      const { selected, oversized } = packPushBatch(eligible, this.deviceId, now);
      if (oversized.length > 0) {
        await runWithoutSyncOutbox(this.database, async () => {
          for (const entry of oversized) {
            deferredInCycle.add(entry.idempotencyKey);
            const attempts = entry.attempts + 1;
            await this.database._syncOutbox.put({
              ...entry,
              attempts,
              nextRetryAt: now + computeBackoffWithJitter(attempts, null),
              lastErrorCode: 'PAYLOAD_TOO_LARGE',
              updatedAt: now,
            });
          }
        });
      }

      if (selected.length === 0) break;

      const sentByIdempotency = new Map<string, SyncOutboxEntry>();
      for (const entry of selected) {
        sentByIdempotency.set(entry.idempotencyKey, entry);
      }

      const requestBody: SyncPushRequest = {
        protocolVersion: SYNC_PROTOCOL_VERSION,
        deviceId: this.deviceId,
        clientTimeMs: now,
        mutations: selected.map(toMutationInput),
      };

      const response = await postSyncPush(requestBody, signal, this.fetchImpl);
      if (this.stopped) break;
      lastServerCurrentRev = response.currentRev;

      let roundHadConflictRequeue = false;
      let madeProgress = false;

      await runWithoutSyncOutbox(this.database, async () => {
        const offsetMs = await this.updateServerClockOffset(response.serverTimeMs);
        await this.database._syncMeta.put({
          key: SYNC_META_KEYS.MIN_VALID_REV,
          value: response.minValidRev,
          updatedAt: Date.now(),
        });

        // Sort conflicts so practice_attempt resolves before question_progress
        const orderedResults = [...response.results].sort((a, b) => {
          const ra = a.entityType === 'practice_attempt' ? 0 : 1;
          const rb = b.entityType === 'practice_attempt' ? 0 : 1;
          return ra - rb;
        });

        for (const result of orderedResults) {
          const sent = sentByIdempotency.get(result.idempotencyKey);
          const entityId = makeSyncEntityId(result.entityType, result.entityKey);
          const currentOutbox = await this.database._syncOutbox.get(entityId);
          const wallNow = Date.now();

          if (result.status === 'applied' || result.status === 'duplicate') {
            madeProgress = true;
            const confirmedRev = result.serverRev ?? sent?.baseServerRev ?? 0;
            if (result.status === 'applied' && result.serverRev !== undefined) {
              appliedRevs.push(result.serverRev);
            }
            const existingMeta = await this.database._syncEntityMeta.get(entityId);
            if (existingMeta) {
              await this.database._syncEntityMeta.put({
                ...existingMeta,
                serverRev: Math.max(existingMeta.serverRev, confirmedRev),
                updatedAt: wallNow,
              });
            }
            if (sent?.op === 'delete') {
              const existingTomb = await this.database._syncTombstones.get(entityId);
              if (existingTomb) {
                await this.database._syncTombstones.put({
                  ...existingTomb,
                  serverRev: Math.max(existingTomb.serverRev, confirmedRev),
                });
              }
            }

            if (currentOutbox) {
              if (currentOutbox.idempotencyKey === result.idempotencyKey) {
                await this.database._syncOutbox.delete(entityId);
              } else {
                // Local record was mutated again while push was in-flight: preserve & advance baseServerRev
                await this.database._syncOutbox.put({
                  ...currentOutbox,
                  baseServerRev: Math.max(currentOutbox.baseServerRev, confirmedRev),
                  updatedAt: wallNow,
                });
              }
            }
            continue;
          }

          if (result.status === 'conflict') {
            sawConflict = true;
            if (result.serverRecord) {
              const beforeRequeue = tracker.hadRequeue;
              tracker.hadRequeue = false;
              await this.applyRemoteRecordInsideTx(result.serverRecord, offsetMs, {
                fromPushConflict: true,
                sentOutbox: sent,
                tracker,
              });
              if (tracker.hadRequeue) {
                roundHadConflictRequeue = true;
              }
              tracker.hadRequeue = beforeRequeue || tracker.hadRequeue;
              madeProgress = true;
            } else if (currentOutbox && currentOutbox.idempotencyKey === result.idempotencyKey) {
              deferredInCycle.add(currentOutbox.idempotencyKey);
            }
            continue;
          }

          if (result.status === 'rejected') {
            const parsedSentHlc = sent ? tryParseHlc(sent.hlc) : null;
            const isFutureDrift =
              result.errorCode === 'INVALID_REQUEST' &&
              parsedSentHlc !== null &&
              parsedSentHlc.ms > response.serverTimeMs + MAX_CLOCK_DRIFT_FUTURE_MS;

            if (
              isFutureDrift &&
              currentOutbox &&
              currentOutbox.idempotencyKey === result.idempotencyKey
            ) {
              // Rebase physical clock to serverTimeMs and re-enqueue with a fresh idempotencyKey
              const rebasedHlc = formatHlc({
                ms: Math.max(0, Math.trunc(response.serverTimeMs)),
                counter: 0,
                node: this.deviceShort8,
              });
              resetLastHlcCache(this.database, rebasedHlc);
              const nextHlc = mintDatabaseHlc(
                this.database,
                rebasedHlc,
                response.serverTimeMs,
                this.deviceShort8,
              );
              const rebasedKey = `mut-${randomUuidLower()}`;
              await this.database._syncOutbox.put({
                ...currentOutbox,
                hlc: nextHlc,
                idempotencyKey: rebasedKey,
                updatedAt: wallNow,
              });
              await this.database._syncMeta.put({
                key: SYNC_META_KEYS.LAST_HLC,
                value: nextHlc,
                updatedAt: wallNow,
              });
              sawConflict = true;
              roundHadConflictRequeue = true;
              madeProgress = true;
            } else if (currentOutbox && currentOutbox.idempotencyKey === result.idempotencyKey) {
              deferredInCycle.add(currentOutbox.idempotencyKey);
              const attempts = currentOutbox.attempts + 1;
              await this.database._syncOutbox.put({
                ...currentOutbox,
                attempts,
                nextRetryAt: wallNow + computeBackoffWithJitter(attempts, null),
                lastErrorCode: result.errorCode ?? 'INVALID_REQUEST',
                updatedAt: wallNow,
              });
            }
          }
        }
      });

      if (roundHadConflictRequeue) {
        conflictRound += 1;
        if (conflictRound >= this.maxConflictRounds) {
          break;
        }
      } else if (!madeProgress) {
        break;
      }
    }

    return { lastServerCurrentRev, appliedRevs, sawConflict };
  }

  private async runPullPhase(params: {
    signal?: AbortSignal;
    tracker: ApplyTracker;
  }): Promise<void> {
    const { signal, tracker } = params;
    for (;;) {
      if (this.stopped) return;
      const cursorRow = await this.database._syncMeta.get(SYNC_META_KEYS.LAST_PULL_REV);
      const cursor =
        typeof cursorRow?.value === 'number' && Number.isFinite(cursorRow.value)
          ? cursorRow.value
          : 0;

      const page = await fetchSyncPull(
        { cursor, limit: MAX_PULL_PAGE_LIMIT },
        signal,
        this.fetchImpl,
      );

      const orderedRecords = [...page.records].sort((a, b) => {
        const ra = a.entityType === 'practice_attempt' ? 0 : 1;
        const rb = b.entityType === 'practice_attempt' ? 0 : 1;
        return ra - rb;
      });

      await runWithoutSyncOutbox(this.database, async () => {
        const offsetMs = await this.updateServerClockOffset(page.serverTimeMs);
        for (const rec of orderedRecords) {
          await this.applyRemoteRecordInsideTx(rec, offsetMs, {
            fromPushConflict: false,
            tracker,
          });
        }
        const now = Date.now();
        await this.database._syncMeta.bulkPut([
          {
            key: SYNC_META_KEYS.LAST_PULL_REV,
            value: Math.max(cursor, page.nextCursor),
            updatedAt: now,
          },
          {
            key: SYNC_META_KEYS.MIN_VALID_REV,
            value: page.minValidRev,
            updatedAt: now,
          },
        ]);
      });

      if (!page.hasMore || page.nextCursor <= cursor) {
        break;
      }
    }
  }

  private async applyRemoteRecordInsideTx(
    serverRecord: SyncServerRecord,
    serverClockOffsetMs: number,
    opts: {
      fromPushConflict: boolean;
      isCapabilityCatchUp?: boolean;
      sentOutbox?: SyncOutboxEntry;
      tracker: ApplyTracker;
    },
  ): Promise<void> {
    const { entityType, entityKey, serverRev, hlc: remoteHlc, deleted: remoteDeleted } =
      serverRecord;

    // Never accept custom local PDF reading progress from cloud wire
    if (
      entityType === 'reading_progress' &&
      serverRecord.payload &&
      serverRecord.payload.isCustomPdf === true
    ) {
      return;
    }

    const entityId = makeSyncEntityId(entityType, entityKey);
    const table = getEntityTable(this.database, entityType);
    const [localRow, localMeta, localOutbox, localTomb, lastHlcRow] = await Promise.all([
      table.get(entityKey),
      this.database._syncEntityMeta.get(entityId),
      this.database._syncOutbox.get(entityId),
      this.database._syncTombstones.get(entityId),
      this.database._syncMeta.get(SYNC_META_KEYS.LAST_HLC),
    ]);

    const wallNow = Date.now();
    const adjustedNow = Math.max(0, wallNow + serverClockOffsetMs);
    const storedLastHlc =
      typeof lastHlcRow?.value === 'string' && tryParseHlc(lastHlcRow.value)
        ? lastHlcRow.value
        : null;
    const receivedHlc = receiveHlc(storedLastHlc, remoteHlc, adjustedNow, this.deviceShort8);
    seedLastHlcCache(this.database, receivedHlc);
    await this.database._syncMeta.put({
      key: SYNC_META_KEYS.LAST_HLC,
      value: receivedHlc,
      updatedAt: wallNow,
    });

    if (
      !opts.fromPushConflict &&
      !opts.isCapabilityCatchUp &&
      !localOutbox &&
      localMeta &&
      serverRev <= localMeta.serverRev
    ) {
      return;
    }

    // Never touch an existing local custom PDF row if keys ever collide
    if (entityType === 'reading_progress' && localRow && localRow.isCustomPdf === true) {
      return;
    }

    // If the server explicitly returned conflict against an immutable record on delete with matching baseServerRev,
    // accept the authoritative server row to prevent an infinite retry loop.
    if (
      opts.fromPushConflict &&
      opts.sentOutbox?.op === 'delete' &&
      opts.sentOutbox.baseServerRev === serverRev &&
      !remoteDeleted &&
      serverRecord.payload
    ) {
      const { localRecord, entityMeta } = fromWirePayloadToLocal(
        entityType,
        entityKey,
        serverRecord.payload,
        localRow,
        serverRev,
        remoteHlc,
        wallNow,
      );
      await table.put(localRecord);
      await this.database._syncEntityMeta.put(entityMeta);
      await this.database._syncTombstones.delete(entityId);
      if (localOutbox && localOutbox.idempotencyKey === opts.sentOutbox.idempotencyKey) {
        await this.database._syncOutbox.delete(entityId);
      }
      opts.tracker.appliedCount += 1;
      return;
    }

    let knownAttempts: PracticeAttemptRecord[] | undefined;
    if (entityType === 'question_progress') {
      const subjectId = serverRecord.subjectId ?? (localRow?.subjectId as string | undefined);
      const questionId =
        (serverRecord.payload?.questionId as string | undefined) ??
        (localRow?.questionId as string | undefined);
      if (subjectId && questionId) {
        knownAttempts = await this.database.practiceAttempts
          .where('[subjectId+questionId]')
          .equals([subjectId, questionId])
          .toArray();
      }
    }

    const localWirePayload = localRow ? toWirePayloadWithMeta(entityType, localRow, localMeta) : null;
    const localDeleted = localOutbox?.op === 'delete' || (!localRow && Boolean(localTomb));
    const localHlc = localOutbox?.hlc ?? localMeta?.hlc ?? localTomb?.hlc ?? null;

    const outcome = mergeEntityRecord({
      entityType,
      entityKey,
      localPayload: localWirePayload,
      localDeleted,
      localHlc,
      remotePayload: serverRecord.payload,
      remoteDeleted,
      remoteHlc,
      remoteDeviceId: serverRecord.updatedByDeviceId,
      remoteServerRev: serverRev,
      hasLocalPending: Boolean(localOutbox),
      localDeviceShort: this.deviceShort8,
      knownAttempts,
      afterTombstoneHlc: localTomb?.hlc ?? null,
      nowMs: wallNow,
    });

    if (outcome.conflict) {
      await this.database._syncConflicts.put(outcome.conflict);
    }

    if (outcome.cloneAttempt) {
      const clone = outcome.cloneAttempt;
      const cloneEntityId = makeSyncEntityId('exam_attempt', clone.attemptId);
      const cloneHlc = mintDatabaseHlc(this.database, receivedHlc, adjustedNow, this.deviceShort8);
      await getEntityTable(this.database, 'exam_attempt').put(
        clone as unknown as Record<string, unknown>,
      );
      await this.database._syncEntityMeta.put({
        id: cloneEntityId,
        entityType: 'exam_attempt',
        entityKey: clone.attemptId,
        serverRev: 0,
        hlc: cloneHlc,
        updatedAt: wallNow,
      });
      await this.database._syncOutbox.put({
        outboxId: cloneEntityId,
        entityType: 'exam_attempt',
        entityKey: clone.attemptId,
        subjectId: clone.subjectId,
        op: 'upsert',
        baseServerRev: 0,
        hlc: cloneHlc,
        idempotencyKey: `mut-${randomUuidLower()}`,
        payload: clone as unknown as Record<string, unknown>,
        priority: SYNC_PRIORITY.CLOSED_EXAM_ATTEMPT,
        createdAt: wallNow,
        updatedAt: wallNow,
        attempts: 0,
        nextRetryAt: 0,
      });
      await this.database._syncMeta.put({
        key: SYNC_META_KEYS.LAST_HLC,
        value: cloneHlc,
        updatedAt: wallNow,
      });
      opts.tracker.hadRequeue = true;
    }

    const canClearOutbox =
      localOutbox !== undefined &&
      (!opts.sentOutbox || localOutbox.idempotencyKey === opts.sentOutbox.idempotencyKey);

    if (outcome.status === 'deleted') {
      if (localRow) {
        await table.delete(entityKey);
        opts.tracker.appliedCount += 1;
      }
      await this.database._syncTombstones.put({
        id: entityId,
        entityType,
        entityKey,
        subjectId: serverRecord.subjectId,
        hlc: outcome.hlc,
        serverRev,
        deletedAt: wallNow,
      });
      await this.database._syncEntityMeta.put({
        id: entityId,
        entityType,
        entityKey,
        serverRev,
        hlc: outcome.hlc,
        updatedAt: wallNow,
      });

      if (outcome.needsPush) {
        const pushHlc = mintDatabaseHlc(this.database, receivedHlc, adjustedNow, this.deviceShort8);
        await this.database._syncOutbox.put({
          outboxId: entityId,
          entityType,
          entityKey,
          subjectId: serverRecord.subjectId,
          op: 'delete',
          baseServerRev: serverRev,
          hlc: pushHlc,
          idempotencyKey: `mut-${randomUuidLower()}`,
          payload: null,
          priority: localOutbox?.priority ?? SYNC_PRIORITY.DEFAULT,
          createdAt: localOutbox?.createdAt ?? wallNow,
          updatedAt: wallNow,
          attempts: 0,
          nextRetryAt: 0,
        });
        await this.database._syncMeta.put({
          key: SYNC_META_KEYS.LAST_HLC,
          value: pushHlc,
          updatedAt: wallNow,
        });
        opts.tracker.hadRequeue = true;
      } else if (canClearOutbox) {
        await this.database._syncOutbox.delete(entityId);
      } else if (localOutbox) {
        await this.database._syncOutbox.put({
          ...localOutbox,
          baseServerRev: Math.max(localOutbox.baseServerRev, serverRev),
          updatedAt: wallNow,
        });
      }
      return;
    }

    const nextStoredHlc = outcome.needsPush
      ? mintDatabaseHlc(this.database, receivedHlc, adjustedNow, this.deviceShort8)
      : outcome.hlc;

    const { localRecord, entityMeta } = fromWirePayloadToLocal(
      entityType,
      entityKey,
      outcome.wirePayload,
      localRow,
      serverRev,
      nextStoredHlc,
      wallNow,
    );
    await table.put(localRecord);
    await this.database._syncEntityMeta.put(entityMeta);
    await this.database._syncTombstones.delete(entityId);
    opts.tracker.appliedCount += 1;
    if (entityType === 'app_settings') {
      opts.tracker.changedSettings = true;
    }

    if (outcome.needsPush) {
      const priority =
        entityType === 'exam_attempt' &&
        typeof outcome.wirePayload.status === 'string' &&
        isClosedExamAttemptStatus(outcome.wirePayload.status)
          ? SYNC_PRIORITY.CLOSED_EXAM_ATTEMPT
          : localOutbox?.priority ?? SYNC_PRIORITY.DEFAULT;
      await this.database._syncOutbox.put({
        outboxId: entityId,
        entityType,
        entityKey,
        subjectId: serverRecord.subjectId,
        op: 'upsert',
        baseServerRev: serverRev,
        hlc: nextStoredHlc,
        idempotencyKey: `mut-${randomUuidLower()}`,
        payload: outcome.wirePayload,
        priority,
        createdAt: localOutbox?.createdAt ?? wallNow,
        updatedAt: wallNow,
        attempts: 0,
        nextRetryAt: 0,
      });
      await this.database._syncMeta.put({
        key: SYNC_META_KEYS.LAST_HLC,
        value: nextStoredHlc,
        updatedAt: wallNow,
      });
      opts.tracker.hadRequeue = true;
    } else if (canClearOutbox) {
      await this.database._syncOutbox.delete(entityId);
    } else if (localOutbox) {
      await this.database._syncOutbox.put({
        ...localOutbox,
        baseServerRev: Math.max(localOutbox.baseServerRev, serverRev),
        updatedAt: wallNow,
      });
    }
  }

  private async pruneExpiredTombstonesLazily(): Promise<void> {
    const now = Date.now();
    const lastPruneRow = await this.database._syncMeta.get(SYNC_META_KEYS.LAST_TOMBSTONE_PRUNE_AT);
    const lastPruneAt = typeof lastPruneRow?.value === 'number' ? lastPruneRow.value : 0;
    if (now - lastPruneAt < TOMBSTONE_PRUNE_INTERVAL_MS) return;

    const cutoff = now - TOMBSTONE_RETENTION_MS;
    await runWithoutSyncOutbox(this.database, async () => {
      await this.database._syncTombstones.where('deletedAt').below(cutoff).delete();
      await this.database._syncMeta.put({
        key: SYNC_META_KEYS.LAST_TOMBSTONE_PRUNE_AT,
        value: now,
        updatedAt: now,
      });
    });
  }
}
