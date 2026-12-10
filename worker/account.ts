import {
  ACCOUNT_EXPORT_FORMAT_ID,
  AccountDeleteRequestSchema,
  CLOUD_SYNC_APP_VERSION,
  parseSyncClientCapabilities,
  SYNC_CAPABILITIES_HEADER,
  SYNC_PROTOCOL_VERSION,
  type AccountDeleteResponse,
  type AccountExportResponse,
  type AuthUserProfile,
  type SyncedDeviceSummary,
} from '../shared/sync-contract';
import {
  apiErrorResponse,
  clearCookie,
  getSessionCookieName,
  isSecureRequest,
  jsonResponse,
  logWorkerEvent,
  readJsonBodyWithLimit,
  verifyCsrfForMutation,
} from './http';
import { checkRateLimit, RATE_LIMITS } from './rateLimit';
import {
  filterAndProjectRecordsForCapabilities,
  formatZodIssues,
  getNowMs,
  handleD1Error,
  rateLimitedResponse,
  requireAuthenticatedUser,
  rowToSyncServerRecord,
  SYNC_RECORD_SELECT_COLUMNS,
  withAuthCookie,
  type SyncRecordRow,
} from './sync';
import type { AuthenticatedSession, Env, WorkerDeps } from './types';

const MAX_ACCOUNT_DELETE_BODY_BYTES = 4096;

interface UserDeviceRow {
  readonly device_id: string;
  readonly label: string | null;
  readonly first_seen_at_ms: number;
  readonly last_seen_at_ms: number;
}

interface CountRow {
  readonly cnt: number;
}

function pickPublicUserProfile(user: AuthUserProfile): AuthUserProfile {
  return {
    userId: user.userId,
    email: user.email,
    emailVerified: user.emailVerified,
    displayName: user.displayName,
    avatarUrl: user.avatarUrl,
    createdAtMs: user.createdAtMs,
  };
}

/**
 * `GET` `/api/account/export`
 * Exports the authenticated user's profile (excluding `provider_sub` and `token_hash`),
 * registered devices, active synced records, and tombstone count as a downloadable JSON file.
 */
export async function handleAccountExport(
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
      `u:${userId}:export`,
      RATE_LIMITS.ACCOUNT_EXPORT.limit,
      RATE_LIMITS.ACCOUNT_EXPORT.windowMs,
      nowMs,
    );
    if (!rate.ok) {
      return rateLimitedResponse(env, rate.retryAfterSeconds, auth);
    }

    const [syncStateRow, devicesResult, recordsResult, tombstoneRow] = await Promise.all([
      db
        .prepare('SELECT current_rev FROM user_sync_state WHERE user_id = ?')
        .bind(userId)
        .first<{ current_rev: number }>(),
      db
        .prepare(
          `SELECT device_id, label, first_seen_at_ms, last_seen_at_ms
           FROM user_devices
           WHERE user_id = ?
           ORDER BY last_seen_at_ms DESC, device_id ASC`,
        )
        .bind(userId)
        .all<UserDeviceRow>(),
      db
        .prepare(
          `SELECT ${SYNC_RECORD_SELECT_COLUMNS}
           FROM sync_records
           WHERE user_id = ? AND deleted = 0
           ORDER BY entity_type ASC, entity_key ASC`,
        )
        .bind(userId)
        .all<SyncRecordRow>(),
      db
        .prepare('SELECT COUNT(*) AS cnt FROM sync_records WHERE user_id = ? AND deleted = 1')
        .bind(userId)
        .first<CountRow>(),
    ]);

    const devices: SyncedDeviceSummary[] = (devicesResult.results ?? []).map((row) => ({
      deviceId: row.device_id,
      label: row.label,
      firstSeenAtMs: Number(row.first_seen_at_ms),
      lastSeenAtMs: Number(row.last_seen_at_ms),
    }));

    const clientCaps = parseSyncClientCapabilities(request.headers.get(SYNC_CAPABILITIES_HEADER));
    const acceptHeader = (request.headers.get('Accept') ?? '').trim().toLowerCase();
    const isLegacySpaJsonFetch = clientCaps.isLegacyV12 && acceptHeader === 'application/json';
    const rawRows = recordsResult.results ?? [];
    const records = isLegacySpaJsonFetch
      ? filterAndProjectRecordsForCapabilities(rawRows, clientCaps)
      : rawRows.map(rowToSyncServerRecord);
    const exportedAt = new Date(nowMs).toISOString();
    const dateStamp = exportedAt.slice(0, 10);

    const payload: AccountExportResponse = {
      format: ACCOUNT_EXPORT_FORMAT_ID,
      protocolVersion: SYNC_PROTOCOL_VERSION,
      appVersion: CLOUD_SYNC_APP_VERSION,
      exportedAt,
      currentRev: syncStateRow ? Number(syncStateRow.current_rev) : 0,
      user: pickPublicUserProfile(auth.user),
      devices,
      records,
      tombstoneCount: tombstoneRow ? Number(tombstoneRow.cnt) : 0,
    };

    const headers = withAuthCookie(auth, {
      'Content-Disposition': `attachment; filename="exam-studio-cloud-export-${dateStamp}.json"`,
    });
    return jsonResponse(env, payload, 200, headers);
  } catch (err) {
    return handleD1Error(env, err, 'account_export', authSession);
  }
}

/**
 * `DELETE` `/api/account`
 * Permanently deletes all cloud-synced records, idempotency rows, sync watermark,
 * devices, sessions, and the user row in a single atomic D1 batch, then clears the cookie.
 */
export async function handleAccountDelete(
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
      `u:${userId}:delete`,
      RATE_LIMITS.ACCOUNT_DELETE.limit,
      RATE_LIMITS.ACCOUNT_DELETE.windowMs,
      nowMs,
    );
    if (!rate.ok) {
      return rateLimitedResponse(env, rate.retryAfterSeconds, auth);
    }

    const bodyResult = await readJsonBodyWithLimit(request, MAX_ACCOUNT_DELETE_BODY_BYTES);
    if (!bodyResult.ok) {
      return apiErrorResponse(env, bodyResult.status, bodyResult.code, bodyResult.message, {
        headers: withAuthCookie(auth),
      });
    }

    const parsedBody = AccountDeleteRequestSchema.safeParse(bodyResult.data);
    if (!parsedBody.success) {
      return apiErrorResponse(
        env,
        400,
        'INVALID_REQUEST',
        'Account deletion requires exact confirmation "DELETE_MY_CLOUD_DATA".',
        {
          details: formatZodIssues(parsedBody.error),
          headers: withAuthCookie(auth),
        },
      );
    }

    const [activeRecordsRow, activeSessionsRow] = await Promise.all([
      db
        .prepare('SELECT COUNT(*) AS cnt FROM sync_records WHERE user_id = ? AND deleted = 0')
        .bind(userId)
        .first<CountRow>(),
      db
        .prepare('SELECT COUNT(*) AS cnt FROM sessions WHERE user_id = ?')
        .bind(userId)
        .first<CountRow>(),
    ]);

    const deletedRecords = activeRecordsRow ? Number(activeRecordsRow.cnt) : 0;
    const revokedSessions = activeSessionsRow ? Number(activeSessionsRow.cnt) : 0;

    // Delete strictly child-before-parent scoped to authenticated userId.
    await db.batch([
      db.prepare('DELETE FROM sync_idempotency WHERE user_id = ?').bind(userId),
      db.prepare('DELETE FROM sync_records WHERE user_id = ?').bind(userId),
      db.prepare('DELETE FROM user_sync_state WHERE user_id = ?').bind(userId),
      db.prepare('DELETE FROM user_devices WHERE user_id = ?').bind(userId),
      db.prepare('DELETE FROM sessions WHERE user_id = ?').bind(userId),
      db.prepare('DELETE FROM users WHERE id = ?').bind(userId),
    ]);

    logWorkerEvent('info', 'account_deleted', {
      deletedRecords,
      revokedSessions,
    });

    const clearedCookie = clearCookie(getSessionCookieName(request), isSecureRequest(request));
    const responseBody: AccountDeleteResponse = {
      deleted: true,
      deletedAtMs: nowMs,
      deletedRecords,
      revokedSessions,
    };

    return jsonResponse(env, responseBody, 200, {
      'Set-Cookie': clearedCookie,
    });
  } catch (err) {
    return handleD1Error(env, err, 'account_delete', authSession);
  }
}
