import { z } from 'zod';
import {
  CLOUD_SYNC_APP_VERSION,
  EntityKeySchema,
  isClosedExamAttemptStatus,
  isHlcWithinDrift,
  MAX_REQUEST_BODY_BYTES,
  MAX_SINGLE_RECORD_BYTES,
  measureUtf8Bytes,
  parseSyncClientCapabilities,
  preserveNonLegacyAppSettingsFields,
  projectAppSettingsForLegacyV12,
  SYNC_CAPABILITIES_HEADER,
  SYNC_ENTITY_TYPES,
  SYNC_PROTOCOL_VERSION,
  SyncBootstrapQuerySchema,
  SyncEntityTypeSchema,
  SyncPullQuerySchema,
  SyncPushRequestSchema,
  type HealthResponse,
  type SubjectId,
  type SyncBootstrapResponse,
  type SyncClientCapabilities,
  type SyncEntityType,
  type SyncMutationInput,
  type SyncMutationResult,
  type SyncPullResponse,
  type SyncPushResponse,
  type SyncServerRecord,
} from '../shared/sync-contract';
import {
  authenticateRequest,
  getSessionConfig,
  inspectGoogleAuthConfig,
} from './auth';
import {
  apiErrorResponse,
  buildApiHeaders,
  isD1QuotaOrTransientError,
  jsonResponse,
  logWorkerEvent,
  parseAppEnv,
  readJsonBodyWithLimit,
  verifyCsrfForMutation,
} from './http';
import { checkRateLimit, RATE_LIMITS } from './rateLimit';
import type { AuthenticatedSession, Env, WorkerDeps } from './types';

/**
 * Maximum keys per SQL IN / composite-OR lookup statement.
 * For composite `(entity_type, entity_key)` lookups: 1 + 20 * 2 = 41 <= 100
 * bound parameters (Cloudflare D1 per-statement parameter limit).
 */
export const D1_KEY_LOOKUP_CHUNK_SIZE = 20 as const;

const MAX_PUSH_OCC_ATTEMPTS = 3;
const MS_PER_HOUR = 60 * 60 * 1000;
const MS_PER_DAY = 24 * MS_PER_HOUR;
const DEVICE_LAST_SEEN_TOUCH_INTERVAL_MS = MS_PER_HOUR;
const MAINTENANCE_INTERVAL_MS = MS_PER_DAY;
const IDEMPOTENCY_RETENTION_MS = 7 * MS_PER_DAY;
const MAX_ZOD_DETAILS = 15;
const MAX_DETAIL_LENGTH = 300;
const SOFT_MAX_ACTIVE_RECORDS = 15_000;
const SOFT_MAX_APPROX_BYTES = 16 * 1024 * 1024; // 16 MiB
const NON_NEG_INT_PARAM_RE = /^\d+$/;
const BASE64URL_RE = /^[A-Za-z0-9_-]+$/;

const SYNC_ENTITY_TYPE_SET: ReadonlySet<string> = new Set(SYNC_ENTITY_TYPES);
const textEncoder = new TextEncoder();
const textDecoder = new TextDecoder('utf-8', { fatal: true, ignoreBOM: false });

export const SYNC_RECORD_SELECT_COLUMNS =
  'user_id, entity_type, entity_key, subject_id, deleted, is_immutable, payload_json, payload_bytes, server_rev, hlc, schema_version, updated_by_device_id, updated_at_ms, deleted_at_ms';

export interface SyncRecordRow {
  readonly user_id: string;
  readonly entity_type: string;
  readonly entity_key: string;
  readonly subject_id: string | null;
  readonly deleted: number;
  readonly is_immutable: number;
  readonly payload_json: string | null;
  readonly payload_bytes: number;
  readonly server_rev: number;
  readonly hlc: string;
  readonly schema_version: number;
  readonly updated_by_device_id: string;
  readonly updated_at_ms: number;
  readonly deleted_at_ms: number | null;
}

export interface UserSyncStateRow {
  readonly user_id: string;
  readonly current_rev: number;
  readonly min_valid_rev: number;
  readonly active_record_count: number;
  readonly approx_bytes: number;
  readonly last_compacted_at_ms: number | null;
  readonly updated_at_ms: number;
}

interface IdempotencyRow {
  readonly idempotency_key: string;
  readonly entity_type: string;
  readonly entity_key: string;
  readonly status: string;
  readonly server_rev: number | null;
}

const BootstrapCursorSchema = z
  .object({
    t: SyncEntityTypeSchema,
    k: EntityKeySchema,
  })
  .strict();

type BootstrapCursor = z.infer<typeof BootstrapCursorSchema>;

type PrecheckedMutation =
  | {
      readonly ok: true;
      readonly index: number;
      readonly mutation: SyncMutationInput;
      readonly payloadJson: string | null;
      readonly payloadBytes: number;
    }
  | {
      readonly ok: false;
      readonly index: number;
      readonly result: SyncMutationResult;
    };

interface PlannedWrite {
  readonly index: number;
  readonly mutation: SyncMutationInput;
  readonly entityCompositeKey: string;
  readonly assignedRev: number;
  readonly isImmutable: 0 | 1;
  readonly payloadJson: string | null;
  readonly payloadBytes: number;
  readonly deletedAtMs: number | null;
  readonly expectedServerRev: number | null;
  readonly activeDelta: number;
  readonly bytesDelta: number;
}

export type AuthGuardResult =
  | { readonly ok: true; readonly auth: AuthenticatedSession; readonly db: D1Database }
  | { readonly ok: false; readonly response: Response };

export function getNowMs(deps?: WorkerDeps): number {
  return Math.trunc(deps?.now ? deps.now() : Date.now());
}

export function withAuthCookie(auth: AuthenticatedSession | null, extra?: HeadersInit): Headers {
  const headers = new Headers(extra);
  if (auth?.setCookieHeader) {
    headers.append('Set-Cookie', auth.setCookieHeader);
  }
  return headers;
}

export async function requireAuthenticatedUser(
  request: Request,
  env: Env,
  deps?: WorkerDeps,
): Promise<AuthGuardResult> {
  const authResult = await authenticateRequest(request, env, deps);
  if (authResult.status === 'none') {
    return {
      ok: false,
      response: apiErrorResponse(env, 401, 'UNAUTHORIZED', 'Authentication is required.'),
    };
  }
  if (authResult.status === 'invalid') {
    return {
      ok: false,
      response: apiErrorResponse(env, 401, 'UNAUTHORIZED', 'Session is invalid or expired.', {
        headers: { 'Set-Cookie': authResult.clearCookieHeader },
      }),
    };
  }
  if (authResult.status === 'error') {
    return { ok: false, response: authResult.response };
  }
  if (!env.DB) {
    return {
      ok: false,
      response: apiErrorResponse(env, 503, 'INTERNAL_ERROR', 'Sync database is unavailable.', {
        headers: withAuthCookie(authResult.auth),
      }),
    };
  }
  return { ok: true, auth: authResult.auth, db: env.DB };
}

export function rateLimitedResponse(
  env: Env,
  retryAfterSeconds: number,
  auth: AuthenticatedSession | null,
): Response {
  const safeRetryAfter = Math.max(1, Math.ceil(retryAfterSeconds));
  const headers = withAuthCookie(auth, { 'Retry-After': String(safeRetryAfter) });
  return apiErrorResponse(
    env,
    429,
    'RATE_LIMITED',
    'Too many requests. Please wait before retrying.',
    {
      retryAfterSeconds: safeRetryAfter,
      headers,
    },
  );
}

export function handleD1Error(
  env: Env,
  err: unknown,
  operation: string,
  auth: AuthenticatedSession | null,
): Response {
  const headers = withAuthCookie(auth);
  if (isD1QuotaOrTransientError(err)) {
    logWorkerEvent('warn', `${operation}_d1_quota_or_transient`, { transient: true });
    headers.set('Retry-After', '60');
    return apiErrorResponse(
      env,
      503,
      'QUOTA_EXCEEDED',
      'Cloud sync is temporarily unavailable or approaching daily quota. Local changes remain safe.',
      { retryAfterSeconds: 60, headers },
    );
  }
  logWorkerEvent('error', `${operation}_unexpected_error`, {
    errorName: err instanceof Error ? err.name : 'UnknownError',
  });
  return apiErrorResponse(
    env,
    500,
    'INTERNAL_ERROR',
    'An unexpected server error occurred while processing the request.',
    { headers },
  );
}

export function formatZodIssues(error: z.ZodError, maxItems: number = MAX_ZOD_DETAILS): string[] {
  return error.issues.slice(0, maxItems).map((issue) => {
    const path = issue.path.length > 0 ? issue.path.map(String).join('.') : 'body';
    const raw = `${path}: ${issue.message}`.replace(/[\r\n\t]+/g, ' ').trim();
    return raw.length > MAX_DETAIL_LENGTH ? `${raw.slice(0, MAX_DETAIL_LENGTH - 1)}…` : raw;
  });
}

function makeEntityCompositeKey(entityType: string, entityKey: string): string {
  return `${entityType}\0${entityKey}`;
}

export function chunkArray<T>(items: readonly T[], chunkSize: number): T[][] {
  const chunks: T[][] = [];
  for (let i = 0; i < items.length; i += chunkSize) {
    chunks.push(items.slice(i, i + chunkSize));
  }
  return chunks;
}

export function rowToSyncServerRecord(row: SyncRecordRow): SyncServerRecord {
  let payload: Record<string, unknown> | null = null;
  if (row.deleted !== 1) {
    if (typeof row.payload_json !== 'string') {
      throw new Error('Stored active sync record is missing payload_json');
    }
    const parsed: unknown = JSON.parse(row.payload_json);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      throw new Error('Stored active sync record has non-object payload_json');
    }
    payload = parsed as Record<string, unknown>;
  }

  return {
    entityType: row.entity_type as SyncEntityType,
    entityKey: row.entity_key,
    subjectId: (row.subject_id ?? null) as SubjectId | null,
    deleted: row.deleted === 1,
    payload,
    serverRev: Number(row.server_rev),
    hlc: row.hlc,
    schemaVersion: Number(row.schema_version),
    updatedByDeviceId: row.updated_by_device_id,
    updatedAtMs: Number(row.updated_at_ms),
  };
}

/**
 * Projects a single server record for legacy v1.2 clients (stripping `it3100`
 * keys/clocks from `app_settings` so v1.2 `.strict()` schemas never fail).
 */
export function projectServerRecordForCapabilities(
  record: SyncServerRecord,
  caps: SyncClientCapabilities,
): SyncServerRecord {
  if (!caps.isLegacyV12) {
    return record;
  }
  if (record.entityType === 'app_settings' && record.payload !== null) {
    return {
      ...record,
      payload: projectAppSettingsForLegacyV12(record.payload),
    };
  }
  return record;
}

/**
 * Filters out non-legacy subjects (e.g. `it3100`) and projects `app_settings`
 * for un-reloaded v1.2 clients while allowing cursor advancement over scanned rows.
 */
export function filterAndProjectRecordsForCapabilities(
  rows: readonly SyncRecordRow[],
  caps: SyncClientCapabilities,
): SyncServerRecord[] {
  const out: SyncServerRecord[] = [];
  for (const row of rows) {
    if (caps.isLegacyV12 && row.subject_id !== null && !caps.supportedSubjects.has(row.subject_id)) {
      continue;
    }
    const record = rowToSyncServerRecord(row);
    out.push(projectServerRecordForCapabilities(record, caps));
  }
  return out;
}

function encodeBootstrapCursor(cursor: BootstrapCursor): string {
  const bytes = textEncoder.encode(JSON.stringify(cursor));
  let binary = '';
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i] as number);
  }
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/u, '');
}

function decodeBootstrapCursor(raw: string): BootstrapCursor | null {
  if (!BASE64URL_RE.test(raw) || raw.length % 4 === 1) {
    return null;
  }
  try {
    const padLen = (4 - (raw.length % 4)) % 4;
    const base64 = `${raw.replace(/-/g, '+').replace(/_/g, '/')}${'='.repeat(padLen)}`;
    const binary = atob(base64);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i += 1) {
      bytes[i] = binary.charCodeAt(i);
    }
    const json = textDecoder.decode(bytes);
    const parsed: unknown = JSON.parse(json);
    const validated = BootstrapCursorSchema.safeParse(parsed);
    return validated.success ? validated.data : null;
  } catch {
    return null;
  }
}

export async function ensureUserSyncState(
  db: D1Database,
  userId: string,
  nowMs: number,
): Promise<UserSyncStateRow> {
  const selectSql = `SELECT user_id, current_rev, min_valid_rev, active_record_count, approx_bytes, last_compacted_at_ms, updated_at_ms
       FROM user_sync_state
       WHERE user_id = ?`;

  let row = await db.prepare(selectSql).bind(userId).first<UserSyncStateRow>();

  if (!row) {
    await db
      .prepare(
        `INSERT OR IGNORE INTO user_sync_state (
          user_id, current_rev, min_valid_rev, active_record_count, approx_bytes, last_compacted_at_ms, updated_at_ms
        ) VALUES (?, 0, 0, 0, 0, NULL, ?)`,
      )
      .bind(userId, nowMs)
      .run();

    row = await db.prepare(selectSql).bind(userId).first<UserSyncStateRow>();
  }

  if (!row) {
    throw new Error('Failed to load user_sync_state row');
  }

  return {
    user_id: row.user_id,
    current_rev: Number(row.current_rev),
    min_valid_rev: Number(row.min_valid_rev),
    active_record_count: Number(row.active_record_count),
    approx_bytes: Number(row.approx_bytes),
    last_compacted_at_ms: row.last_compacted_at_ms === null ? null : Number(row.last_compacted_at_ms),
    updated_at_ms: Number(row.updated_at_ms),
  };
}

/**
 * Runs at most once every 24 hours per user:
 * 1. Advances `min_valid_rev` atomically BEFORE purging expired tombstones.
 * 2. Deletes tombstones strictly up to `maxPurgedRev` so newer concurrent rows survive.
 * 3. Prunes `sync_idempotency` rows older than 7 days.
 */
async function maybeRunLazyMaintenance(
  db: D1Database,
  userId: string,
  state: UserSyncStateRow,
  tombstoneRetentionDays: number,
  nowMs: number,
): Promise<UserSyncStateRow> {
  if (
    state.last_compacted_at_ms !== null &&
    nowMs - state.last_compacted_at_ms < MAINTENANCE_INTERVAL_MS
  ) {
    return state;
  }

  try {
    const tombstoneCutoffMs = nowMs - tombstoneRetentionDays * MS_PER_DAY;
    const idempotencyCutoffMs = nowMs - IDEMPOTENCY_RETENTION_MS;

    const maxRow = await db
      .prepare(
        `SELECT MAX(server_rev) AS max_rev
         FROM sync_records
         WHERE user_id = ? AND deleted = 1 AND deleted_at_ms IS NOT NULL AND deleted_at_ms < ?`,
      )
      .bind(userId, tombstoneCutoffMs)
      .first<{ max_rev: number | null }>();

    const maxPurgedRev =
      maxRow && maxRow.max_rev !== null && Number.isFinite(Number(maxRow.max_rev))
        ? Number(maxRow.max_rev)
        : 0;

    const statements: D1PreparedStatement[] = [];
    if (maxPurgedRev > 0) {
      statements.push(
        db
          .prepare(
            `UPDATE user_sync_state
             SET min_valid_rev = MAX(min_valid_rev, ?),
                 last_compacted_at_ms = ?,
                 updated_at_ms = MAX(updated_at_ms, ?)
             WHERE user_id = ?`,
          )
          .bind(maxPurgedRev, nowMs, nowMs, userId),
        db
          .prepare(
            `DELETE FROM sync_records
             WHERE user_id = ?
               AND deleted = 1
               AND deleted_at_ms IS NOT NULL
               AND deleted_at_ms < ?
               AND server_rev <= ?`,
          )
          .bind(userId, tombstoneCutoffMs, maxPurgedRev),
      );
    } else {
      statements.push(
        db
          .prepare(
            `UPDATE user_sync_state
             SET last_compacted_at_ms = ?
             WHERE user_id = ?`,
          )
          .bind(nowMs, userId),
      );
    }

    statements.push(
      db
        .prepare(
          `DELETE FROM sync_idempotency
           WHERE user_id = ? AND created_at_ms < ?`,
        )
        .bind(userId, idempotencyCutoffMs),
    );

    await db.batch(statements);

    return {
      ...state,
      min_valid_rev: maxPurgedRev > 0 ? Math.max(state.min_valid_rev, maxPurgedRev) : state.min_valid_rev,
      last_compacted_at_ms: nowMs,
      updated_at_ms: maxPurgedRev > 0 ? Math.max(state.updated_at_ms, nowMs) : state.updated_at_ms,
    };
  } catch (err) {
    logWorkerEvent('warn', 'sync_lazy_maintenance_failed', {
      transient: isD1QuotaOrTransientError(err),
    });
    return state;
  }
}

async function fetchExistingIdempotencyKeys(
  db: D1Database,
  userId: string,
  keys: readonly string[],
): Promise<Map<string, IdempotencyRow>> {
  const result = new Map<string, IdempotencyRow>();
  if (keys.length === 0) return result;

  const chunks = chunkArray(keys, D1_KEY_LOOKUP_CHUNK_SIZE);
  for (const chunk of chunks) {
    const placeholders = chunk.map(() => '?').join(', ');
    const queryResult = await db
      .prepare(
        `SELECT idempotency_key, entity_type, entity_key, status, server_rev
         FROM sync_idempotency
         WHERE user_id = ? AND idempotency_key IN (${placeholders})`,
      )
      .bind(userId, ...chunk)
      .all<IdempotencyRow>();

    for (const row of queryResult.results ?? []) {
      result.set(row.idempotency_key, row);
    }
  }
  return result;
}

async function fetchExistingSyncRecords(
  db: D1Database,
  userId: string,
  entities: ReadonlyArray<{ readonly entityType: SyncEntityType; readonly entityKey: string }>,
): Promise<Map<string, SyncRecordRow>> {
  const result = new Map<string, SyncRecordRow>();
  if (entities.length === 0) return result;

  // Batched primary-key point lookups (3 bound params per statement, 1 D1 subrequest per batch)
  // force SQLite onto the `(user_id, entity_type, entity_key)` PK index instead of scanning
  // all rows for `user_id` via `idx_sync_records_pull` as happened with `(... OR ...)`.
  const pointSql = `SELECT ${SYNC_RECORD_SELECT_COLUMNS}
       FROM sync_records
       WHERE user_id = ? AND entity_type = ? AND entity_key = ?`;
  const statements = entities.map((item) =>
    db.prepare(pointSql).bind(userId, item.entityType, item.entityKey),
  );
  const batchResults = await db.batch<SyncRecordRow>(statements);

  for (const queryResult of batchResults) {
    for (const row of queryResult.results ?? []) {
      result.set(makeEntityCompositeKey(row.entity_type, row.entity_key), {
        ...row,
        deleted: Number(row.deleted),
        is_immutable: Number(row.is_immutable),
        payload_bytes: Number(row.payload_bytes),
        server_rev: Number(row.server_rev),
        schema_version: Number(row.schema_version),
        updated_at_ms: Number(row.updated_at_ms),
        deleted_at_ms: row.deleted_at_ms === null ? null : Number(row.deleted_at_ms),
      });
    }
  }
  return result;
}

function precheckMutation(
  mutation: SyncMutationInput,
  index: number,
  serverTimeMs: number,
): PrecheckedMutation {
  if (!SYNC_ENTITY_TYPE_SET.has(String(mutation.entityType))) {
    return {
      ok: false,
      index,
      result: {
        idempotencyKey: mutation.idempotencyKey,
        entityType: mutation.entityType,
        entityKey: mutation.entityKey,
        status: 'rejected',
        errorCode: 'INVALID_REQUEST',
        message: 'Unsupported sync entity type.',
      },
    };
  }

  if (mutation.entityType === 'reading_progress' && mutation.payload?.isCustomPdf === true) {
    return {
      ok: false,
      index,
      result: {
        idempotencyKey: mutation.idempotencyKey,
        entityType: mutation.entityType,
        entityKey: mutation.entityKey,
        status: 'rejected',
        errorCode: 'INVALID_REQUEST',
        message: 'Custom local PDF reading progress cannot be synced to the cloud.',
      },
    };
  }

  if (!isHlcWithinDrift(mutation.hlc, serverTimeMs)) {
    return {
      ok: false,
      index,
      result: {
        idempotencyKey: mutation.idempotencyKey,
        entityType: mutation.entityType,
        entityKey: mutation.entityKey,
        status: 'rejected',
        errorCode: 'INVALID_REQUEST',
        message: 'Mutation HLC physical timestamp exceeds allowed future clock drift.',
      },
    };
  }

  if (mutation.op === 'delete') {
    return {
      ok: true,
      index,
      mutation,
      payloadJson: null,
      payloadBytes: 0,
    };
  }

  let payloadJson: string;
  try {
    payloadJson = JSON.stringify(mutation.payload);
  } catch {
    return {
      ok: false,
      index,
      result: {
        idempotencyKey: mutation.idempotencyKey,
        entityType: mutation.entityType,
        entityKey: mutation.entityKey,
        status: 'rejected',
        errorCode: 'INVALID_REQUEST',
        message: 'Mutation payload is not JSON-serializable.',
      },
    };
  }

  const payloadBytes = measureUtf8Bytes(payloadJson, MAX_SINGLE_RECORD_BYTES);
  if (payloadBytes > MAX_SINGLE_RECORD_BYTES) {
    return {
      ok: false,
      index,
      result: {
        idempotencyKey: mutation.idempotencyKey,
        entityType: mutation.entityType,
        entityKey: mutation.entityKey,
        status: 'rejected',
        errorCode: 'PAYLOAD_TOO_LARGE',
        message: `Serialized payload exceeds ${MAX_SINGLE_RECORD_BYTES} UTF-8 bytes.`,
      },
    };
  }

  return {
    ok: true,
    index,
    mutation,
    payloadJson,
    payloadBytes,
  };
}

function buildDeviceUpsertStatement(
  db: D1Database,
  userId: string,
  deviceId: string,
  nowMs: number,
): D1PreparedStatement {
  // Touch existing device rows at most once per hour to avoid burning D1 row writes on burst pushes.
  return db
    .prepare(
      `INSERT INTO user_devices (user_id, device_id, label, first_seen_at_ms, last_seen_at_ms)
       VALUES (?, ?, NULL, ?, ?)
       ON CONFLICT (user_id, device_id) DO UPDATE SET
         last_seen_at_ms = excluded.last_seen_at_ms
       WHERE excluded.last_seen_at_ms - user_devices.last_seen_at_ms >= ?`,
    )
    .bind(userId, deviceId, nowMs, nowMs, DEVICE_LAST_SEEN_TOUCH_INTERVAL_MS);
}

function buildGuardedRecordWriteStatement(
  db: D1Database,
  userId: string,
  deviceId: string,
  nowMs: number,
  plan: PlannedWrite,
): D1PreparedStatement {
  const { mutation } = plan;
  const deleted = mutation.op === 'delete' ? 1 : 0;

  if (plan.expectedServerRev === null) {
    return db
      .prepare(
        `INSERT INTO sync_records (
          user_id, entity_type, entity_key, subject_id, deleted, is_immutable,
          payload_json, payload_bytes, server_rev, hlc, schema_version,
          updated_by_device_id, updated_at_ms, deleted_at_ms
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (user_id, entity_type, entity_key) DO NOTHING`,
      )
      .bind(
        userId,
        mutation.entityType,
        mutation.entityKey,
        mutation.subjectId,
        deleted,
        plan.isImmutable,
        plan.payloadJson,
        plan.payloadBytes,
        plan.assignedRev,
        mutation.hlc,
        mutation.schemaVersion,
        deviceId,
        nowMs,
        plan.deletedAtMs,
      );
  }

  return db
    .prepare(
      `INSERT INTO sync_records (
        user_id, entity_type, entity_key, subject_id, deleted, is_immutable,
        payload_json, payload_bytes, server_rev, hlc, schema_version,
        updated_by_device_id, updated_at_ms, deleted_at_ms
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT (user_id, entity_type, entity_key) DO UPDATE SET
        subject_id = excluded.subject_id,
        deleted = excluded.deleted,
        is_immutable = excluded.is_immutable,
        payload_json = excluded.payload_json,
        payload_bytes = excluded.payload_bytes,
        server_rev = excluded.server_rev,
        hlc = excluded.hlc,
        schema_version = excluded.schema_version,
        updated_by_device_id = excluded.updated_by_device_id,
        updated_at_ms = excluded.updated_at_ms,
        deleted_at_ms = excluded.deleted_at_ms
      WHERE sync_records.server_rev = ? AND sync_records.is_immutable = 0`,
    )
    .bind(
      userId,
      mutation.entityType,
      mutation.entityKey,
      mutation.subjectId,
      deleted,
      plan.isImmutable,
      plan.payloadJson,
      plan.payloadBytes,
      plan.assignedRev,
      mutation.hlc,
      mutation.schemaVersion,
      deviceId,
      nowMs,
      plan.deletedAtMs,
      plan.expectedServerRev,
    );
}

/**
 * `GET` / `HEAD` `/api/health`
 */
export async function handleHealth(
  request: Request,
  env: Env,
  deps?: WorkerDeps,
): Promise<Response> {
  const serverTimeMs = getNowMs(deps);
  const appEnv = parseAppEnv(env);
  const authDiag = inspectGoogleAuthConfig(env);
  const authConfigured = authDiag.configured;
  if (
    appEnv === 'preview' &&
    !authConfigured &&
    (authDiag.clientIdShape !== 'missing' || authDiag.clientCredentialShape !== 'missing')
  ) {
    // Non-sensitive enum classification only (never emits secret values, substrings, or lengths).
    logWorkerEvent('warn', 'preview_oauth_config_shape_rejected', {
      clientIdShape: authDiag.clientIdShape,
      oauthSecondShape: authDiag.clientCredentialShape,
    });
  }
  let dbConnected = false;

  if (env.DB) {
    try {
      const row = await env.DB.prepare('SELECT 1 AS ok').first<{ ok: number }>();
      dbConnected = Number(row?.ok) === 1;
    } catch (err) {
      logWorkerEvent('warn', 'health_db_check_failed', {
        transient: isD1QuotaOrTransientError(err),
      });
      dbConnected = false;
    }
  }

  const body: HealthResponse = {
    status: dbConnected ? 'ok' : 'degraded',
    appVersion: CLOUD_SYNC_APP_VERSION,
    protocolVersion: SYNC_PROTOCOL_VERSION,
    appEnv,
    serverTimeMs,
    dbConnected,
    authConfigured,
  };
  const status = dbConnected ? 200 : 503;

  if (request.method.toUpperCase() === 'HEAD') {
    return new Response(null, { status, headers: buildApiHeaders(env) });
  }
  return jsonResponse(env, body, status);
}

/**
 * `GET` `/api/sync/bootstrap`
 */
export async function handleSyncBootstrap(
  request: Request,
  env: Env,
  deps?: WorkerDeps,
): Promise<Response> {
  let authSession: AuthenticatedSession | null = null;
  try {
    const guard = await requireAuthenticatedUser(request, env, deps);
    if (!guard.ok) return guard.response;
    const { auth, db } = guard;
    authSession = auth;
    const userId = auth.user.userId;
    const nowMs = getNowMs(deps);

    const rate = await checkRateLimit(
      db,
      `u:${userId}:bootstrap`,
      RATE_LIMITS.SYNC_BOOTSTRAP.limit,
      RATE_LIMITS.SYNC_BOOTSTRAP.windowMs,
      nowMs,
    );
    if (!rate.ok) {
      return rateLimitedResponse(env, rate.retryAfterSeconds, auth);
    }

    const { searchParams } = new URL(request.url);
    const rawCursor = searchParams.get('cursor');
    const rawSnapshotRev = searchParams.get('snapshotRev');
    const rawLimit = searchParams.get('limit');
    const rawIncludeTombstones = searchParams.get('includeTombstones');

    if (rawSnapshotRev !== null && !NON_NEG_INT_PARAM_RE.test(rawSnapshotRev)) {
      return apiErrorResponse(env, 400, 'INVALID_REQUEST', 'Invalid query parameters.', {
        details: ['snapshotRev: Expected a non-negative integer'],
        headers: withAuthCookie(auth),
      });
    }
    if (rawLimit !== null && !NON_NEG_INT_PARAM_RE.test(rawLimit)) {
      return apiErrorResponse(env, 400, 'INVALID_REQUEST', 'Invalid query parameters.', {
        details: ['limit: Expected a positive integer'],
        headers: withAuthCookie(auth),
      });
    }

    const parsedQuery = SyncBootstrapQuerySchema.safeParse({
      ...(rawCursor !== null ? { cursor: rawCursor } : {}),
      ...(rawSnapshotRev !== null ? { snapshotRev: rawSnapshotRev } : {}),
      ...(rawLimit !== null ? { limit: rawLimit } : {}),
      ...(rawIncludeTombstones !== null ? { includeTombstones: rawIncludeTombstones } : {}),
    });
    if (!parsedQuery.success) {
      return apiErrorResponse(env, 400, 'INVALID_REQUEST', 'Invalid bootstrap query parameters.', {
        details: formatZodIssues(parsedQuery.error),
        headers: withAuthCookie(auth),
      });
    }

    const query = parsedQuery.data;
    let decodedCursor: BootstrapCursor | null = null;
    if (query.cursor !== undefined) {
      decodedCursor = decodeBootstrapCursor(query.cursor);
      if (!decodedCursor) {
        return apiErrorResponse(env, 400, 'INVALID_REQUEST', 'Invalid bootstrap cursor.', {
          headers: withAuthCookie(auth),
        });
      }
    }

    const { tombstoneRetentionDays } = getSessionConfig(env);
    const initialState = await ensureUserSyncState(db, userId, nowMs);
    const state = await maybeRunLazyMaintenance(db, userId, initialState, tombstoneRetentionDays, nowMs);

    if (
      query.includeTombstones &&
      query.snapshotRev !== undefined &&
      query.snapshotRev > 0 &&
      query.snapshotRev < state.min_valid_rev
    ) {
      return apiErrorResponse(
        env,
        410,
        'CURSOR_EXPIRED',
        'Bootstrap snapshot revision expired due to tombstone compaction; restart bootstrap.',
        {
          minValidRev: state.min_valid_rev,
          headers: withAuthCookie(auth),
        },
      );
    }

    const snapshotRev =
      query.snapshotRev !== undefined ? Math.min(query.snapshotRev, state.current_rev) : state.current_rev;

    // Unary `+` on `server_rev` disqualifies `idx_sync_records_pull` so SQLite scans the
    // `(user_id, entity_type, entity_key)` primary key directly in keyset order (O(N), no temp B-tree).
    const whereClauses = ['user_id = ?', '+server_rev <= ?'];
    const binds: unknown[] = [userId, snapshotRev];

    if (!query.includeTombstones) {
      whereClauses.push('deleted = 0');
    }
    if (decodedCursor) {
      whereClauses.push('(entity_type, entity_key) > (?, ?)');
      binds.push(decodedCursor.t, decodedCursor.k);
    }
    binds.push(query.limit + 1);

    const queryResult = await db
      .prepare(
        `SELECT ${SYNC_RECORD_SELECT_COLUMNS}
         FROM sync_records
         WHERE ${whereClauses.join(' AND ')}
         ORDER BY entity_type ASC, entity_key ASC
         LIMIT ?`,
      )
      .bind(...binds)
      .all<SyncRecordRow>();

    const clientCaps = parseSyncClientCapabilities(request.headers.get(SYNC_CAPABILITIES_HEADER));
    const allRows = queryResult.results ?? [];
    const hasMore = allRows.length > query.limit;
    const pageRows = hasMore ? allRows.slice(0, query.limit) : allRows;
    const records = filterAndProjectRecordsForCapabilities(pageRows, clientCaps);
    // Always advance cursor using the last scanned D1 row (before legacy filtering) so
    // legacy v1.2 clients never stall on skipped `it3100` rows.
    const lastScannedRow = pageRows.at(-1);
    const nextCursor =
      hasMore && lastScannedRow
        ? encodeBootstrapCursor({
            t: lastScannedRow.entity_type as SyncEntityType,
            k: lastScannedRow.entity_key,
          })
        : null;

    const responseBody: SyncBootstrapResponse = {
      protocolVersion: SYNC_PROTOCOL_VERSION,
      serverTimeMs: nowMs,
      snapshotRev,
      currentRev: state.current_rev,
      minValidRev: state.min_valid_rev,
      nextCursor,
      hasMore,
      ...(query.cursor === undefined ? { totalActiveRecords: state.active_record_count } : {}),
      records,
    };

    return jsonResponse(env, responseBody, 200, withAuthCookie(auth));
  } catch (err) {
    return handleD1Error(env, err, 'sync_bootstrap', authSession);
  }
}

/**
 * `GET` `/api/sync/pull`
 */
export async function handleSyncPull(
  request: Request,
  env: Env,
  deps?: WorkerDeps,
): Promise<Response> {
  let authSession: AuthenticatedSession | null = null;
  try {
    const guard = await requireAuthenticatedUser(request, env, deps);
    if (!guard.ok) return guard.response;
    const { auth, db } = guard;
    authSession = auth;
    const userId = auth.user.userId;
    const nowMs = getNowMs(deps);

    const rate = await checkRateLimit(
      db,
      `u:${userId}:pull`,
      RATE_LIMITS.SYNC_PULL.limit,
      RATE_LIMITS.SYNC_PULL.windowMs,
      nowMs,
    );
    if (!rate.ok) {
      return rateLimitedResponse(env, rate.retryAfterSeconds, auth);
    }

    const { searchParams } = new URL(request.url);
    const rawCursor = searchParams.get('cursor');
    const rawLimit = searchParams.get('limit');

    if (rawCursor === null || !NON_NEG_INT_PARAM_RE.test(rawCursor)) {
      return apiErrorResponse(env, 400, 'INVALID_REQUEST', 'Invalid pull query parameters.', {
        details: ['cursor: Expected a non-negative integer'],
        headers: withAuthCookie(auth),
      });
    }
    if (rawLimit !== null && !NON_NEG_INT_PARAM_RE.test(rawLimit)) {
      return apiErrorResponse(env, 400, 'INVALID_REQUEST', 'Invalid pull query parameters.', {
        details: ['limit: Expected a positive integer'],
        headers: withAuthCookie(auth),
      });
    }

    const parsedQuery = SyncPullQuerySchema.safeParse({
      cursor: rawCursor,
      ...(rawLimit !== null ? { limit: rawLimit } : {}),
    });
    if (!parsedQuery.success) {
      return apiErrorResponse(env, 400, 'INVALID_REQUEST', 'Invalid pull query parameters.', {
        details: formatZodIssues(parsedQuery.error),
        headers: withAuthCookie(auth),
      });
    }

    const query = parsedQuery.data;
    const state = await ensureUserSyncState(db, userId, nowMs);

    if (query.cursor > 0 && query.cursor < state.min_valid_rev) {
      return apiErrorResponse(
        env,
        410,
        'CURSOR_EXPIRED',
        'Sync cursor expired due to tombstone compaction; run forced merge-bootstrap.',
        {
          minValidRev: state.min_valid_rev,
          headers: withAuthCookie(auth),
        },
      );
    }

    const queryResult = await db
      .prepare(
        `SELECT ${SYNC_RECORD_SELECT_COLUMNS}
         FROM sync_records
         WHERE user_id = ? AND server_rev > ?
         ORDER BY server_rev ASC
         LIMIT ?`,
      )
      .bind(userId, query.cursor, query.limit + 1)
      .all<SyncRecordRow>();

    const clientCaps = parseSyncClientCapabilities(request.headers.get(SYNC_CAPABILITIES_HEADER));
    const allRows = queryResult.results ?? [];
    const hasMore = allRows.length > query.limit;
    const pageRows = hasMore ? allRows.slice(0, query.limit) : allRows;
    const records = filterAndProjectRecordsForCapabilities(pageRows, clientCaps);
    // Advance pull cursor using the last scanned D1 row so legacy v1.2 clients advance
    // cleanly past skipped `it3100` revisions without stalling.
    const lastScannedRow = pageRows.at(-1);
    const nextCursor = lastScannedRow ? Number(lastScannedRow.server_rev) : query.cursor;

    const responseBody: SyncPullResponse = {
      protocolVersion: SYNC_PROTOCOL_VERSION,
      serverTimeMs: nowMs,
      currentRev: state.current_rev,
      minValidRev: state.min_valid_rev,
      nextCursor,
      hasMore,
      records,
    };

    return jsonResponse(env, responseBody, 200, withAuthCookie(auth));
  } catch (err) {
    return handleD1Error(env, err, 'sync_pull', authSession);
  }
}

/**
 * `POST` `/api/sync/push`
 */
export async function handleSyncPush(
  request: Request,
  env: Env,
  deps?: WorkerDeps,
): Promise<Response> {
  const csrf = verifyCsrfForMutation(request);
  if (!csrf.ok) {
    return apiErrorResponse(env, 403, 'CSRF_INVALID', csrf.message);
  }

  let authSession: AuthenticatedSession | null = null;
  try {
    const guard = await requireAuthenticatedUser(request, env, deps);
    if (!guard.ok) return guard.response;
    const { auth, db } = guard;
    authSession = auth;
    const userId = auth.user.userId;
    const nowMs = getNowMs(deps);

    const rate = await checkRateLimit(
      db,
      `u:${userId}:push`,
      RATE_LIMITS.SYNC_PUSH.limit,
      RATE_LIMITS.SYNC_PUSH.windowMs,
      nowMs,
    );
    if (!rate.ok) {
      return rateLimitedResponse(env, rate.retryAfterSeconds, auth);
    }

    const bodyResult = await readJsonBodyWithLimit(request, MAX_REQUEST_BODY_BYTES);
    if (!bodyResult.ok) {
      return apiErrorResponse(env, bodyResult.status, bodyResult.code, bodyResult.message, {
        headers: withAuthCookie(auth),
      });
    }

    const parsedBody = SyncPushRequestSchema.safeParse(bodyResult.data);
    if (!parsedBody.success) {
      return apiErrorResponse(env, 400, 'INVALID_REQUEST', 'Invalid sync push payload.', {
        details: formatZodIssues(parsedBody.error),
        headers: withAuthCookie(auth),
      });
    }

    const clientCaps = parseSyncClientCapabilities(request.headers.get(SYNC_CAPABILITIES_HEADER));
    const { deviceId, mutations } = parsedBody.data;
    const prechecked: PrecheckedMutation[] = mutations.map((mutation, index) =>
      precheckMutation(mutation, index, nowMs),
    );

    const uniqueIdempotencyKeys: string[] = [];
    const idempotencyKeySet = new Set<string>();
    const uniqueEntities: Array<{ readonly entityType: SyncEntityType; readonly entityKey: string }> = [];
    const entityCompositeSet = new Set<string>();

    for (const item of prechecked) {
      if (!item.ok) continue;
      const { idempotencyKey, entityType, entityKey } = item.mutation;
      if (!idempotencyKeySet.has(idempotencyKey)) {
        idempotencyKeySet.add(idempotencyKey);
        uniqueIdempotencyKeys.push(idempotencyKey);
      }
      const composite = makeEntityCompositeKey(entityType, entityKey);
      if (!entityCompositeSet.has(composite)) {
        entityCompositeSet.add(composite);
        uniqueEntities.push({ entityType, entityKey });
      }
    }

    const { tombstoneRetentionDays } = getSessionConfig(env);

    for (let attempt = 0; attempt < MAX_PUSH_OCC_ATTEMPTS; attempt += 1) {
      const state = await ensureUserSyncState(db, userId, nowMs);
      const existingIdempotency = await fetchExistingIdempotencyKeys(db, userId, uniqueIdempotencyKeys);
      const existingRecords = await fetchExistingSyncRecords(db, userId, uniqueEntities);

      const seenIdempotency = new Map<string, number | undefined>();
      for (const [key, row] of existingIdempotency) {
        seenIdempotency.set(key, row.server_rev === null ? undefined : Number(row.server_rev));
      }

      const simulatedRecords = new Map<string, SyncRecordRow>(existingRecords);
      const results = new Array<SyncMutationResult>(mutations.length);
      const plannedWrites: PlannedWrite[] = [];
      let appliedCount = 0;
      let duplicateCount = 0;
      let activeDelta = 0;
      let bytesDelta = 0;

      for (const item of prechecked) {
        if (!item.ok) {
          results[item.index] = item.result;
          continue;
        }

        const { mutation, payloadJson, payloadBytes } = item;
        const composite = makeEntityCompositeKey(mutation.entityType, mutation.entityKey);

        if (seenIdempotency.has(mutation.idempotencyKey)) {
          duplicateCount += 1;
          const priorRev = seenIdempotency.get(mutation.idempotencyKey);
          results[item.index] = {
            idempotencyKey: mutation.idempotencyKey,
            entityType: mutation.entityType,
            entityKey: mutation.entityKey,
            status: 'duplicate',
            ...(priorRev !== undefined ? { serverRev: priorRev } : {}),
          };
          continue;
        }

        const existingRow = simulatedRecords.get(composite);

        if (existingRow && existingRow.is_immutable === 1) {
          if (
            mutation.entityType === 'practice_attempt' &&
            mutation.op === 'upsert' &&
            existingRow.deleted === 0
          ) {
            duplicateCount += 1;
            results[item.index] = {
              idempotencyKey: mutation.idempotencyKey,
              entityType: mutation.entityType,
              entityKey: mutation.entityKey,
              status: 'duplicate',
              serverRev: existingRow.server_rev,
            };
          } else {
            results[item.index] = {
              idempotencyKey: mutation.idempotencyKey,
              entityType: mutation.entityType,
              entityKey: mutation.entityKey,
              status: 'conflict',
              serverRev: existingRow.server_rev,
              serverRecord: projectServerRecordForCapabilities(
                rowToSyncServerRecord(existingRow),
                clientCaps,
              ),
              errorCode: 'CONFLICT',
              message: 'Immutable record cannot be modified or deleted via incremental push.',
            };
          }
          continue;
        }

        if (existingRow && existingRow.server_rev > mutation.baseServerRev) {
          results[item.index] = {
            idempotencyKey: mutation.idempotencyKey,
            entityType: mutation.entityType,
            entityKey: mutation.entityKey,
            status: 'conflict',
            serverRev: existingRow.server_rev,
            serverRecord: projectServerRecordForCapabilities(
              rowToSyncServerRecord(existingRow),
              clientCaps,
            ),
            errorCode: 'CONFLICT',
            message: 'Record has been updated at a newer server revision.',
          };
          continue;
        }

        // Preserve existing D1 non-legacy subject keys/clocks (e.g. `it3100`) when a
        // legacy 3-subject v1.2 client pushes an `app_settings` upsert omitting them.
        let effectivePayloadJson = payloadJson;
        let effectivePayloadBytes = payloadBytes;
        if (
          mutation.entityType === 'app_settings' &&
          mutation.op === 'upsert' &&
          mutation.payload !== null &&
          existingRow &&
          existingRow.deleted === 0 &&
          typeof existingRow.payload_json === 'string'
        ) {
          try {
            const parsedExisting: unknown = JSON.parse(existingRow.payload_json);
            if (parsedExisting && typeof parsedExisting === 'object' && !Array.isArray(parsedExisting)) {
              const mergedSettings = preserveNonLegacyAppSettingsFields(
                mutation.payload,
                parsedExisting as Record<string, unknown>,
              );
              const mergedJson = JSON.stringify(mergedSettings);
              const mergedBytes = measureUtf8Bytes(mergedJson, MAX_SINGLE_RECORD_BYTES);
              if (mergedBytes <= MAX_SINGLE_RECORD_BYTES) {
                effectivePayloadJson = mergedJson;
                effectivePayloadBytes = mergedBytes;
              }
            }
          } catch {
            // Fall back to validated incoming payloadJson if existing JSON could not be parsed
          }
        }

        const wasActive = existingRow !== undefined && existingRow.deleted === 0;
        const prevBytes = wasActive ? existingRow.payload_bytes : 0;
        const willBeActive = mutation.op === 'upsert';
        const nextBytes = willBeActive ? effectivePayloadBytes : 0;
        const itemActiveDelta = (willBeActive ? 1 : 0) - (wasActive ? 1 : 0);
        const itemBytesDelta = nextBytes - prevBytes;
        const projectedActive = Math.max(0, state.active_record_count + activeDelta + itemActiveDelta);
        const projectedBytes = Math.max(0, state.approx_bytes + bytesDelta + itemBytesDelta);

        if (
          (itemActiveDelta > 0 && projectedActive > SOFT_MAX_ACTIVE_RECORDS) ||
          (itemBytesDelta > 0 && projectedBytes > SOFT_MAX_APPROX_BYTES)
        ) {
          results[item.index] = {
            idempotencyKey: mutation.idempotencyKey,
            entityType: mutation.entityType,
            entityKey: mutation.entityKey,
            status: 'rejected',
            errorCode: 'QUOTA_EXCEEDED',
            message: 'Account cloud sync storage soft limit exceeded.',
          };
          continue;
        }

        appliedCount += 1;
        const assignedRev = state.current_rev + appliedCount;
        const isImmutable: 0 | 1 =
          (mutation.entityType === 'practice_attempt' && mutation.op === 'upsert') ||
          (mutation.entityType === 'exam_attempt' &&
            mutation.op === 'upsert' &&
            mutation.payload !== null &&
            isClosedExamAttemptStatus(String(mutation.payload.status ?? '')))
            ? 1
            : 0;
        const deletedAtMs = mutation.op === 'delete' ? nowMs : null;

        activeDelta += itemActiveDelta;
        bytesDelta += itemBytesDelta;
        seenIdempotency.set(mutation.idempotencyKey, assignedRev);

        plannedWrites.push({
          index: item.index,
          mutation,
          entityCompositeKey: composite,
          assignedRev,
          isImmutable,
          payloadJson: effectivePayloadJson,
          payloadBytes: effectivePayloadBytes,
          deletedAtMs,
          expectedServerRev: existingRow ? existingRow.server_rev : null,
          activeDelta: itemActiveDelta,
          bytesDelta: itemBytesDelta,
        });

        simulatedRecords.set(composite, {
          user_id: userId,
          entity_type: mutation.entityType,
          entity_key: mutation.entityKey,
          subject_id: mutation.subjectId,
          deleted: willBeActive ? 0 : 1,
          is_immutable: isImmutable,
          payload_json: effectivePayloadJson,
          payload_bytes: effectivePayloadBytes,
          server_rev: assignedRev,
          hlc: mutation.hlc,
          schema_version: mutation.schemaVersion,
          updated_by_device_id: deviceId,
          updated_at_ms: nowMs,
          deleted_at_ms: deletedAtMs,
        });

        results[item.index] = {
          idempotencyKey: mutation.idempotencyKey,
          entityType: mutation.entityType,
          entityKey: mutation.entityKey,
          status: 'applied',
          serverRev: assignedRev,
        };
      }

      if (appliedCount === 0) {
        if (duplicateCount > 0) {
          await buildDeviceUpsertStatement(db, userId, deviceId, nowMs).run();
        }
        const maintained = await maybeRunLazyMaintenance(
          db,
          userId,
          state,
          tombstoneRetentionDays,
          nowMs,
        );
        const responseBody: SyncPushResponse = {
          protocolVersion: SYNC_PROTOCOL_VERSION,
          serverTimeMs: nowMs,
          currentRev: maintained.current_rev,
          minValidRev: maintained.min_valid_rev,
          results,
        };
        return jsonResponse(env, responseBody, 200, withAuthCookie(auth));
      }

      const nextRev = state.current_rev + appliedCount;
      const reserveResult = await db
        .prepare(
          `UPDATE user_sync_state
           SET current_rev = ?,
               active_record_count = MAX(0, active_record_count + ?),
               approx_bytes = MAX(0, approx_bytes + ?),
               updated_at_ms = ?
           WHERE user_id = ? AND current_rev = ?`,
        )
        .bind(nextRev, activeDelta, bytesDelta, nowMs, userId, state.current_rev)
        .run();

      if (Number(reserveResult.meta?.changes ?? 0) !== 1) {
        continue;
      }

      const writeStatements: D1PreparedStatement[] = [];
      for (const plan of plannedWrites) {
        writeStatements.push(buildGuardedRecordWriteStatement(db, userId, deviceId, nowMs, plan));
      }
      for (const plan of plannedWrites) {
        writeStatements.push(
          db
            .prepare(
              `INSERT OR IGNORE INTO sync_idempotency (
                user_id, idempotency_key, entity_type, entity_key, status, server_rev, created_at_ms
              ) VALUES (?, ?, ?, ?, 'applied', ?, ?)`,
            )
            .bind(
              userId,
              plan.mutation.idempotencyKey,
              plan.mutation.entityType,
              plan.mutation.entityKey,
              plan.assignedRev,
              nowMs,
            ),
        );
      }
      writeStatements.push(buildDeviceUpsertStatement(db, userId, deviceId, nowMs));

      const batchResults = await db.batch(writeStatements);

      const racedPlans: PlannedWrite[] = [];
      for (let i = 0; i < plannedWrites.length; i += 1) {
        const plan = plannedWrites[i] as PlannedWrite;
        const stmtResult = batchResults[i];
        if (Number(stmtResult?.meta?.changes ?? 0) === 0) {
          racedPlans.push(plan);
        }
      }

      let racedActiveDelta = 0;
      let racedBytesDelta = 0;
      if (racedPlans.length > 0) {
        const cleanupStatements: D1PreparedStatement[] = [];
        for (const plan of racedPlans) {
          racedActiveDelta += plan.activeDelta;
          racedBytesDelta += plan.bytesDelta;
          cleanupStatements.push(
            db
              .prepare('DELETE FROM sync_idempotency WHERE user_id = ? AND idempotency_key = ?')
              .bind(userId, plan.mutation.idempotencyKey),
          );
        }
        cleanupStatements.push(
          db
            .prepare(
              `UPDATE user_sync_state
               SET active_record_count = MAX(0, active_record_count - ?),
                   approx_bytes = MAX(0, approx_bytes - ?),
                   updated_at_ms = ?
               WHERE user_id = ?`,
            )
            .bind(racedActiveDelta, racedBytesDelta, nowMs, userId),
        );
        await db.batch(cleanupStatements);

        const refreshed = await fetchExistingSyncRecords(
          db,
          userId,
          racedPlans.map((plan) => ({
            entityType: plan.mutation.entityType,
            entityKey: plan.mutation.entityKey,
          })),
        );
        for (const plan of racedPlans) {
          const latestRow = refreshed.get(plan.entityCompositeKey);
          results[plan.index] = {
            idempotencyKey: plan.mutation.idempotencyKey,
            entityType: plan.mutation.entityType,
            entityKey: plan.mutation.entityKey,
            status: 'conflict',
            ...(latestRow
              ? {
                  serverRev: latestRow.server_rev,
                  serverRecord: rowToSyncServerRecord(latestRow),
                }
              : {}),
            errorCode: 'CONFLICT',
            message: 'Record changed concurrently during commit.',
          };
        }
      }

      const updatedState: UserSyncStateRow = {
        ...state,
        current_rev: nextRev,
        active_record_count: Math.max(0, state.active_record_count + activeDelta - racedActiveDelta),
        approx_bytes: Math.max(0, state.approx_bytes + bytesDelta - racedBytesDelta),
        updated_at_ms: nowMs,
      };
      const maintained = await maybeRunLazyMaintenance(
        db,
        userId,
        updatedState,
        tombstoneRetentionDays,
        nowMs,
      );

      const responseBody: SyncPushResponse = {
        protocolVersion: SYNC_PROTOCOL_VERSION,
        serverTimeMs: nowMs,
        currentRev: maintained.current_rev,
        minValidRev: maintained.min_valid_rev,
        results,
      };
      return jsonResponse(env, responseBody, 200, withAuthCookie(auth));
    }

    return apiErrorResponse(
      env,
      409,
      'CONFLICT',
      'Concurrent sync write contention; please retry the push request.',
      {
        retryAfterSeconds: 1,
        headers: withAuthCookie(auth, { 'Retry-After': '1' }),
      },
    );
  } catch (err) {
    return handleD1Error(env, err, 'sync_push', authSession);
  }
}
