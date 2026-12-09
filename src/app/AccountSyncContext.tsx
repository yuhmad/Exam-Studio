import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import {
  ACCOUNT_DELETE_CONFIRMATION,
  API_ROUTES,
  TOMBSTONE_RETENTION_DAYS,
  type AppEnv,
  type AuthUserProfile,
} from '@shared/sync-contract';
import type { SubjectId } from '@/core/types';
import {
  CloudSyncEngine,
  SyncApiError,
  checkGuestMigrationNeeded,
  clearGuestMigrationDecision,
  deleteAccountDatabaseByUserId,
  deleteCloudAccount as deleteCloudAccountApi,
  exportGuestBackupForDownload,
  fetchAccountExport,
  fetchAuthSession,
  type getActiveDatabase,
  getActiveNamespace,
  getLatestPreMigrationBackup,
  getOrCreateDeviceId,
  hashUserIdPrefix,
  postLogout,
  resumeInterruptedMigrationIfAny,
  runGuestToAccountMigration,
  setOutboxMutationListener,
  switchToAccountDatabase,
  switchToGuestDatabase,
  type GuestDataSummary,
  type LogoutMode,
  type MigrationDecision,
  type MigrationResult,
  type StorageNamespace,
  type SyncConflictEntry,
  type SyncEngineSnapshot,
  type SyncStatusCode,
} from '@/storage';
import { useApp } from './AppContext';
import { LogoutGuardModal } from '@/features/account/LogoutGuardModal';
import { MigrationModal } from '@/features/account/MigrationModal';
import { SyncConflictModal } from '@/features/account/SyncConflictModal';
import '@/features/account/account.css';

type AccountDatabase = ReturnType<typeof getActiveDatabase>;
export type DraftConflictChoice = 'keep_local' | 'use_remote' | 'combine_notes';

export interface PreMigrationBackupInfo {
  readonly migrationId: string;
  readonly createdAt: number;
  readonly backupJson: string;
}

export interface MigrationModalState {
  readonly open: boolean;
  readonly summary: GuestDataSummary | null;
  readonly existingCloudRecords: number;
  readonly result: MigrationResult | null;
  readonly submitting: boolean;
  readonly errorMessage: string | null;
}

export interface AccountActionResult {
  readonly ok: boolean;
  readonly message?: string;
}

interface SyncBroadcastPayload {
  readonly type: 'namespace_changed' | 'session_expired' | 'session_ended' | 'sync_completed';
  readonly namespace?: StorageNamespace;
  readonly senderId?: string;
}

const SYNC_BROADCAST_CHANNEL = 'exam-studio-sync-v1';

const TECHNICAL_ERROR_PATTERN =
  /\b(SQLITE|D1_ERROR|HTTP\s*[45]\d{2}|TypeError|ReferenceError|SyntaxError|RangeError|AbortError|NetworkError|ECONN|ERR_[A-Z0-9_]+|INTERNAL_ERROR|INVALID_REQUEST|UNAUTHORIZED|CURSOR_EXPIRED|QUOTA_EXCEEDED)\b|Error:\s|\bat\s+\S+\s+\(/i;

const INITIAL_MIGRATION_STATE: MigrationModalState = {
  open: false,
  summary: null,
  existingCloudRecords: 0,
  result: null,
  submitting: false,
  errorMessage: null,
};

function createGuestSnapshot(): SyncEngineSnapshot {
  return {
    status: 'guest',
    pendingCount: 0,
    openConflictCount: 0,
    lastSyncedAt: null,
    lastPullRev: 0,
    isOnline: typeof navigator === 'undefined' ? true : navigator.onLine,
    nextRetryAt: null,
    userMessage: null,
  };
}

function createTabId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `tab-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

/**
 * Canonical Vietnamese sync status labels shared across account UI surfaces.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function getSyncStatusLabel(status: SyncStatusCode): string {
  switch (status) {
    case 'synced':
      return 'Đã đồng bộ';
    case 'syncing':
      return 'Đang đồng bộ';
    case 'pending':
      return 'Chờ đồng bộ';
    case 'offline':
      return 'Đang ngoại tuyến';
    case 'reauth_required':
      return 'Cần đăng nhập lại';
    case 'error':
    case 'quota_limited':
      return 'Đồng bộ gặp lỗi';
    case 'guest':
      return 'Chế độ Khách';
  }
}

// eslint-disable-next-line react-refresh/only-export-components
export function formatSyncTimeVi(timestampMs: number | null): string {
  if (timestampMs === null || !Number.isFinite(timestampMs)) {
    return 'Chưa đồng bộ';
  }
  try {
    return new Intl.DateTimeFormat('vi-VN', {
      hour: '2-digit',
      minute: '2-digit',
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
    }).format(new Date(timestampMs));
  } catch {
    return 'Vừa xong';
  }
}

// eslint-disable-next-line react-refresh/only-export-components
export function formatByteSizeVi(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 MB';
  const mb = bytes / (1024 * 1024);
  if (mb < 0.1) return '< 0,1 MB';
  const rounded = mb >= 100 ? String(Math.round(mb)) : mb.toFixed(1).replace(/\.0$/, '');
  return `${rounded.replace('.', ',')} MB`;
}

// eslint-disable-next-line react-refresh/only-export-components
export function formatLocalIsoDate(date = new Date()): string {
  const yyyy = date.getFullYear();
  const mm = String(date.getMonth() + 1).padStart(2, '0');
  const dd = String(date.getDate()).padStart(2, '0');
  return `${yyyy}-${mm}-${dd}`;
}

// eslint-disable-next-line react-refresh/only-export-components
export function getSubjectCodeLabel(subjectId: SubjectId): string {
  switch (subjectId) {
    case 'it3190':
      return 'IT3190';
    case 'it3180':
      return 'IT3180';
    case 'it3120':
      return 'IT3120';
  }
}

// eslint-disable-next-line react-refresh/only-export-components
export function getUserInitial(user: AuthUserProfile): string {
  const source = (user.displayName ?? '').trim() || user.email.trim();
  const firstChar = Array.from(source)[0];
  return firstChar ? firstChar.toLocaleUpperCase('vi-VN') : 'U';
}

// eslint-disable-next-line react-refresh/only-export-components
export function sanitizeSyncUserMessage(
  raw: string | null | undefined,
  status: SyncStatusCode,
): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!trimmed) return null;
  if (trimmed.length > 260 || TECHNICAL_ERROR_PATTERN.test(trimmed)) {
    if (status === 'offline') {
      return 'Thiết bị đang ngoại tuyến. Các thay đổi được lưu an toàn trên máy và sẽ tự đồng bộ khi có mạng.';
    }
    if (status === 'reauth_required') {
      return 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại với Google để tiếp tục đồng bộ.';
    }
    if (status === 'quota_limited') {
      return 'Hệ thống đồng bộ đang tạm bận. Dữ liệu vẫn an toàn trên máy và sẽ tự thử lại sau ít phút.';
    }
    return 'Đồng bộ tạm thời gián đoạn. Dữ liệu vẫn an toàn trên máy và sẽ tự thử lại sau.';
  }
  return trimmed;
}

// eslint-disable-next-line react-refresh/only-export-components
export function triggerJsonDownload(jsonContent: string, filename: string): void {
  if (typeof document === 'undefined' || typeof URL === 'undefined') return;
  const blob = new Blob([jsonContent], { type: 'application/json;charset=utf-8' });
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = objectUrl;
  anchor.download = filename;
  anchor.rel = 'noopener';
  anchor.style.display = 'none';
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => {
    URL.revokeObjectURL(objectUrl);
  }, 1000);
}

/**
 * Shared ref-counted body scroll lock matching `ConfirmModal.tsx` (`esScrollLocks`).
 */
// eslint-disable-next-line react-refresh/only-export-components
export function acquireBodyScrollLock(): () => void {
  if (typeof document === 'undefined') return () => undefined;
  const body = document.body;
  const count = Number.parseInt(body.dataset.esScrollLocks ?? '0', 10) || 0;
  if (count === 0) {
    body.dataset.esPrevOverflow = body.style.overflow;
    body.style.overflow = 'hidden';
  }
  body.dataset.esScrollLocks = String(count + 1);

  let released = false;
  return () => {
    if (released) return;
    released = true;
    const current = Number.parseInt(body.dataset.esScrollLocks ?? '1', 10) || 1;
    const next = Math.max(0, current - 1);
    if (next === 0) {
      body.style.overflow = body.dataset.esPrevOverflow ?? '';
      delete body.dataset.esScrollLocks;
      delete body.dataset.esPrevOverflow;
    } else {
      body.dataset.esScrollLocks = String(next);
    }
  };
}

function buildSafeReturnPath(candidate?: string): string {
  const raw =
    candidate ??
    (typeof window !== 'undefined'
      ? `${window.location.pathname}${window.location.search}${window.location.hash}`
      : '/');

  if (!raw || !raw.startsWith('/') || raw.startsWith('//') || raw.includes('\\')) {
    return '/';
  }
  try {
    const origin =
      typeof window !== 'undefined' && window.location.origin
        ? window.location.origin
        : 'https://exam-studio.local';
    const parsed = new URL(raw, origin);
    if (parsed.origin !== origin) return '/';
    if (parsed.pathname === '/api' || parsed.pathname.startsWith('/api/')) return '/';
    parsed.searchParams.delete('auth');
    parsed.searchParams.delete('auth_error');
    const search = parsed.searchParams.toString();
    return `${parsed.pathname}${search ? `?${search}` : ''}${parsed.hash}`;
  } catch {
    return '/';
  }
}

function consumeAuthCallbackParams(): {
  authStatus: string | null;
  authError: string | null;
} {
  if (typeof window === 'undefined') {
    return { authStatus: null, authError: null };
  }
  try {
    const url = new URL(window.location.href);
    const authStatus = url.searchParams.get('auth');
    const authError = url.searchParams.get('auth_error');
    if (authStatus !== null || authError !== null) {
      url.searchParams.delete('auth');
      url.searchParams.delete('auth_error');
      const search = url.searchParams.toString();
      const cleaned = `${url.pathname}${search ? `?${search}` : ''}${url.hash}`;
      window.history.replaceState(window.history.state, '', cleaned);
    }
    return { authStatus, authError };
  } catch {
    return { authStatus: null, authError: null };
  }
}

function mapAuthErrorToToast(code: string): {
  title: string;
  description: string;
  tone: 'info' | 'warning' | 'error';
} {
  switch (code) {
    case 'cancelled':
      return {
        tone: 'info',
        title: 'Đã hủy đăng nhập Google',
        description: 'Bạn vẫn có thể tiếp tục ôn tập bình thường ở chế độ Khách.',
      };
    case 'not_configured':
      return {
        tone: 'info',
        title: 'Đồng bộ đám mây chưa được bật',
        description:
          'Môi trường hiện tại chưa cấu hình đăng nhập Google. Tiến độ của bạn vẫn được lưu trên trình duyệt này.',
      };
    case 'preview_not_allowed':
      return {
        tone: 'warning',
        title: 'Không thể đăng nhập từ bản xem trước này',
        description:
          'Vui lòng mở địa chỉ chính thức để đăng nhập Google, hoặc tiếp tục học ở chế độ Khách.',
      };
    case 'invalid_state':
      return {
        tone: 'warning',
        title: 'Phiên xác thực đã hết hạn',
        description: 'Vui lòng thử đăng nhập lại với Google để hoàn tất kết nối an toàn.',
      };
    case 'provider_error':
      return {
        tone: 'error',
        title: 'Không thể kết nối tới Google',
        description:
          'Dịch vụ xác thực đang tạm gián đoạn. Tiến độ cục bộ vẫn được giữ nguyên, bạn hãy thử lại sau ít phút.',
      };
    case 'email_unverified':
      return {
        tone: 'warning',
        title: 'Email Google chưa được xác minh',
        description:
          'Vui lòng chọn tài khoản Google đã xác minh email để sử dụng tính năng đồng bộ đám mây.',
      };
    default:
      return {
        tone: 'error',
        title: 'Đăng nhập chưa hoàn tất',
        description:
          'Không thể xác thực tài khoản lúc này. Bạn vẫn có thể tiếp tục học ngoại tuyến và thử lại sau.',
      };
  }
}

export interface AccountSyncContextValue {
  readonly sessionLoading: boolean;
  readonly authenticated: boolean;
  readonly authConfigured: boolean;
  readonly appEnv: AppEnv | null;
  readonly user: AuthUserProfile | null;
  readonly storageNamespace: StorageNamespace;
  readonly syncSnapshot: SyncEngineSnapshot;
  readonly displayStatusMessage: string | null;
  readonly openConflicts: readonly SyncConflictEntry[];
  readonly preMigrationBackup: PreMigrationBackupInfo | null;
  readonly tombstoneRetentionDays: number;
  readonly sessionExpiresAtMs: number | null;
  readonly sessionIdleExpiresAtMs: number | null;
  readonly migrationState: MigrationModalState;
  readonly logoutModalOpen: boolean;
  readonly conflictModalOpen: boolean;
  readonly syncingNow: boolean;
  readonly exportingCloud: boolean;
  readonly deletingCloud: boolean;
  readonly examLockActive: boolean;

  startGoogleSignIn: (returnTo?: string) => void;
  refreshSession: () => Promise<void>;
  syncNow: (reason?: string) => Promise<AccountActionResult>;
  openMigrationModal: () => Promise<void>;
  closeMigrationModal: () => void;
  submitMigration: (decision: MigrationDecision) => Promise<void>;
  downloadGuestBackup: () => Promise<void>;
  downloadPreMigrationBackup: () => Promise<void>;
  openLogoutModal: () => void;
  closeLogoutModal: () => void;
  logout: (mode: LogoutMode) => Promise<AccountActionResult>;
  openConflictModal: () => void;
  closeConflictModal: () => void;
  resolveDraftConflict: (conflictId: string, choice: DraftConflictChoice) => Promise<void>;
  dismissConflict: (conflictId: string) => Promise<void>;
  exportCloudData: () => Promise<AccountActionResult>;
  deleteCloudAccount: (confirmation: string) => Promise<AccountActionResult>;
}

const AccountSyncContext = createContext<AccountSyncContextValue | null>(null);

export interface AccountSyncProviderProps {
  children: ReactNode;
}

export function AccountSyncProvider({ children }: AccountSyncProviderProps) {
  const { reloadSettings, bumpDataVersion, pushToast, examNavigationLock } = useApp();

  const [sessionLoading, setSessionLoading] = useState(true);
  const [authenticated, setAuthenticated] = useState(false);
  const [authConfigured, setAuthConfigured] = useState(false);
  const [appEnv, setAppEnv] = useState<AppEnv | null>(null);
  const [user, setUser] = useState<AuthUserProfile | null>(null);
  const [storageNamespace, setStorageNamespace] = useState<StorageNamespace>(() =>
    getActiveNamespace(),
  );
  const [syncSnapshot, setSyncSnapshot] = useState<SyncEngineSnapshot>(() =>
    createGuestSnapshot(),
  );
  const [openConflicts, setOpenConflicts] = useState<readonly SyncConflictEntry[]>([]);
  const [preMigrationBackup, setPreMigrationBackup] = useState<PreMigrationBackupInfo | null>(
    null,
  );
  const [tombstoneRetentionDays, setTombstoneRetentionDays] = useState<number>(
    TOMBSTONE_RETENTION_DAYS,
  );
  const [sessionExpiresAtMs, setSessionExpiresAtMs] = useState<number | null>(null);
  const [sessionIdleExpiresAtMs, setSessionIdleExpiresAtMs] = useState<number | null>(null);
  const [migrationState, setMigrationState] = useState<MigrationModalState>(
    INITIAL_MIGRATION_STATE,
  );
  const [logoutModalOpen, setLogoutModalOpen] = useState(false);
  const [conflictModalOpen, setConflictModalOpen] = useState(false);
  const [syncingNow, setSyncingNow] = useState(false);
  const [exportingCloud, setExportingCloud] = useState(false);
  const [deletingCloud, setDeletingCloud] = useState(false);

  const engineRef = useRef<CloudSyncEngine | null>(null);
  const unsubscribeRef = useRef<(() => void) | null>(null);
  const accountDbRef = useRef<AccountDatabase | null>(null);
  const userIdRef = useRef<string | null>(null);
  const activeControllerRef = useRef<AbortController | null>(null);
  const requestSeqRef = useRef(0);
  const reauthToastShownRef = useRef(false);
  const promptedDigestRef = useRef<string | null>(null);
  const lastConflictCountRef = useRef(0);
  const callbackHandledRef = useRef(false);
  const signedInCallbackRef = useRef(false);
  const channelRef = useRef<BroadcastChannel | null>(null);
  const tabIdRef = useRef<string>(createTabId());

  const reloadSettingsRef = useRef(reloadSettings);
  reloadSettingsRef.current = reloadSettings;
  const bumpDataVersionRef = useRef(bumpDataVersion);
  bumpDataVersionRef.current = bumpDataVersion;
  const pushToastRef = useRef(pushToast);
  pushToastRef.current = pushToast;
  const examLockRef = useRef(examNavigationLock);
  examLockRef.current = examNavigationLock;

  const postBroadcast = useCallback((payload: Omit<SyncBroadcastPayload, 'senderId'>) => {
    try {
      channelRef.current?.postMessage({
        ...payload,
        senderId: tabIdRef.current,
      } satisfies SyncBroadcastPayload);
    } catch {
      // Ignore closed channel or restricted cross-tab environments.
    }
  }, []);

  const teardownEngine = useCallback(() => {
    unsubscribeRef.current?.();
    unsubscribeRef.current = null;
    if (accountDbRef.current) {
      try {
        setOutboxMutationListener(accountDbRef.current, null);
      } catch {
        // Ignore teardown issues on already-closed/deleted IndexedDB handles.
      }
    }
    engineRef.current?.stop();
    engineRef.current = null;
    lastConflictCountRef.current = 0;
  }, []);

  const refreshConflictsFromEngine = useCallback(async (engine: CloudSyncEngine | null) => {
    if (!engine) {
      setOpenConflicts([]);
      return;
    }
    try {
      const entries = await engine.listOpenConflicts();
      if (engineRef.current === engine) {
        setOpenConflicts(entries);
        lastConflictCountRef.current = entries.length;
      }
    } catch {
      // Keep previous conflict list if IndexedDB read is momentarily unavailable.
    }
  }, []);

  const resetToGuestState = useCallback(
    async (options?: { authConfigured?: boolean; appEnv?: AppEnv | null; notifyUi?: boolean }) => {
      teardownEngine();
      accountDbRef.current = null;
      userIdRef.current = null;
      promptedDigestRef.current = null;
      reauthToastShownRef.current = false;

      const wasNonGuest = getActiveNamespace() !== 'guest';
      if (wasNonGuest) {
        await switchToGuestDatabase();
      }

      setAuthenticated(false);
      setUser(null);
      if (options?.authConfigured !== undefined) {
        setAuthConfigured(options.authConfigured);
      }
      if (options?.appEnv !== undefined) {
        setAppEnv(options.appEnv);
      }
      setStorageNamespace('guest');
      setSyncSnapshot(createGuestSnapshot());
      setOpenConflicts([]);
      setPreMigrationBackup(null);
      setTombstoneRetentionDays(TOMBSTONE_RETENTION_DAYS);
      setSessionExpiresAtMs(null);
      setSessionIdleExpiresAtMs(null);
      setMigrationState(INITIAL_MIGRATION_STATE);
      setLogoutModalOpen(false);
      setConflictModalOpen(false);

      if (wasNonGuest || options?.notifyUi) {
        await reloadSettingsRef.current();
        bumpDataVersionRef.current();
      }
    },
    [teardownEngine],
  );

  const loadSession = useCallback(
    async (externalSignal?: AbortSignal) => {
      activeControllerRef.current?.abort();
      const controller = new AbortController();
      activeControllerRef.current = controller;
      const seq = requestSeqRef.current + 1;
      requestSeqRef.current = seq;

      const handleExternalAbort = () => controller.abort();
      if (externalSignal) {
        if (externalSignal.aborted) {
          controller.abort();
          return;
        }
        externalSignal.addEventListener('abort', handleExternalAbort, { once: true });
      }

      const isStale = () => controller.signal.aborted || requestSeqRef.current !== seq;

      try {
        const session = await fetchAuthSession(controller.signal);
        if (isStale()) return;

        if (!session.authenticated) {
          signedInCallbackRef.current = false;
          await resetToGuestState({
            authConfigured: session.authConfigured,
            appEnv: session.appEnv,
          });
          if (!isStale()) {
            setSessionLoading(false);
          }
          return;
        }

        const nextUser = session.user;
        const previousUserId = userIdRef.current;

        if (previousUserId === nextUser.userId && engineRef.current && accountDbRef.current) {
          setAuthenticated(true);
          setAuthConfigured(true);
          setAppEnv(session.appEnv);
          setUser(nextUser);
          setTombstoneRetentionDays(session.sync.tombstoneRetentionDays);
          setSessionExpiresAtMs(session.session.expiresAtMs);
          setSessionIdleExpiresAtMs(session.session.idleExpiresAtMs);
          setSessionLoading(false);
          return;
        }

        teardownEngine();
        const switched = await switchToAccountDatabase(nextUser.userId);
        if (isStale()) return;

        const accountDb = switched.database;
        accountDbRef.current = accountDb;
        userIdRef.current = nextUser.userId;
        reauthToastShownRef.current = false;

        const engine = new CloudSyncEngine({
          userId: nextUser.userId,
          database: accountDb,
          deviceId: getOrCreateDeviceId(),
          onRemoteDataApplied: () => {
            if (engineRef.current !== engine) return;
            void reloadSettingsRef.current();
            bumpDataVersionRef.current();
            void refreshConflictsFromEngine(engine);
          },
          onSessionExpired: () => {
            if (engineRef.current !== engine) return;
            if (!reauthToastShownRef.current) {
              reauthToastShownRef.current = true;
              pushToastRef.current({
                id: 'es-sync-reauth',
                tone: 'warning',
                title: 'Cần đăng nhập lại',
                description:
                  'Phiên đăng nhập đã hết hạn. Các thay đổi trên máy vẫn được giữ an toàn.',
                durationMs: 6500,
              });
            }
          },
        });

        engineRef.current = engine;
        setOutboxMutationListener(accountDb, (info) => {
          engine.notifyLocalMutation(info.priority);
        });
        unsubscribeRef.current = engine.subscribe((snap) => {
          if (engineRef.current !== engine) return;
          setSyncSnapshot(snap);
          if (snap.openConflictCount !== lastConflictCountRef.current) {
            lastConflictCountRef.current = snap.openConflictCount;
            void refreshConflictsFromEngine(engine);
          }
        });

        engine.start();

        setAuthenticated(true);
        setAuthConfigured(true);
        setAppEnv(session.appEnv);
        setUser(nextUser);
        setStorageNamespace(switched.namespace);
        setSyncSnapshot(engine.getSnapshot());
        setTombstoneRetentionDays(session.sync.tombstoneRetentionDays);
        setSessionExpiresAtMs(session.session.expiresAtMs);
        setSessionIdleExpiresAtMs(session.session.idleExpiresAtMs);
        setSessionLoading(false);

        if (signedInCallbackRef.current) {
          signedInCallbackRef.current = false;
          postBroadcast({ type: 'namespace_changed', namespace: switched.namespace });
          pushToastRef.current({
            id: 'es-auth-signed-in',
            tone: 'success',
            title: 'Đã đăng nhập Google',
            description: 'Tiến độ ôn tập của bạn đang được đồng bộ an toàn.',
          });
        }

        await reloadSettingsRef.current();
        if (isStale()) return;
        bumpDataVersionRef.current();

        void refreshConflictsFromEngine(engine);
        try {
          const backup = await getLatestPreMigrationBackup(accountDb);
          if (!isStale()) {
            setPreMigrationBackup(backup);
          }
        } catch {
          // Ignore optional pre-migration backup lookup failure.
        }

        // Resume any previously interrupted Guest -> Account migration before checking again.
        try {
          const resumed = await resumeInterruptedMigrationIfAny(nextUser.userId, accountDb);
          if (!isStale() && resumed && resumed.mergedRecords > 0) {
            pushToastRef.current({
              id: 'es-migration-resumed',
              tone: 'success',
              title: 'Đã hoàn tất tiếp tục gộp tiến độ trước đó',
              description: `Đã hợp nhất ${resumed.mergedRecords} mục học tập vào tài khoản.`,
            });
            const refreshedBackup = await getLatestPreMigrationBackup(accountDb).catch(() => null);
            if (!isStale()) {
              setPreMigrationBackup(refreshedBackup);
            }
            await reloadSettingsRef.current();
            bumpDataVersionRef.current();
            if (resumed.enqueuedMutations > 0) {
              engine.notifyLocalMutation();
            }
          }
        } catch {
          // Allow initial bootstrap and normal migration prompt flow to recover safely.
        }

        if (isStale()) return;

        // Let initial cloud bootstrap settle first so existingCloudRecords reflects reality.
        let initialSyncOk = false;
        try {
          const syncResult = await engine.syncNow({ reason: 'login' });
          initialSyncOk = syncResult.ok;
        } catch {
          initialSyncOk = false;
        }

        if (isStale()) return;
        await refreshConflictsFromEngine(engine);

        try {
          const check = await checkGuestMigrationNeeded(nextUser.userId, accountDb);
          if (isStale()) return;
          const digestKey = `${nextUser.userId}:${check.summary.digest}`;
          if (
            check.needed &&
            check.summary.hasData &&
            promptedDigestRef.current !== digestKey &&
            !examLockRef.current?.active
          ) {
            promptedDigestRef.current = digestKey;
            const effectiveCloudRecords =
              initialSyncOk || check.existingCloudRecords > 0
                ? check.existingCloudRecords
                : session.sync.currentRev > 0
                  ? 1
                  : 0;
            setMigrationState({
              open: true,
              summary: check.summary,
              existingCloudRecords: effectiveCloudRecords,
              result: null,
              submitting: false,
              errorMessage: null,
            });
          }
        } catch {
          // Keep account usable offline even if guest inspection encounters a storage read error.
        }
      } catch {
        if (isStale()) return;
        // Network/offline failure during session check must never block guest learning.
        signedInCallbackRef.current = false;
        await resetToGuestState();
        if (!isStale()) {
          setSessionLoading(false);
        }
      } finally {
        externalSignal?.removeEventListener('abort', handleExternalAbort);
      }
    },
    [postBroadcast, refreshConflictsFromEngine, resetToGuestState, teardownEngine],
  );

  // Clean callback params once and bootstrap auth session on mount.
  useEffect(() => {
    if (!callbackHandledRef.current) {
      callbackHandledRef.current = true;
      const { authStatus, authError } = consumeAuthCallbackParams();
      if (authError) {
        const mapped = mapAuthErrorToToast(authError);
        pushToastRef.current({
          id: 'es-auth-callback-error',
          tone: mapped.tone,
          title: mapped.title,
          description: mapped.description,
          durationMs: mapped.tone === 'info' ? 4200 : 6200,
        });
      } else if (authStatus === 'signed_in') {
        signedInCallbackRef.current = true;
      }
    }

    const controller = new AbortController();
    void loadSession(controller.signal);

    return () => {
      controller.abort();
      activeControllerRef.current?.abort();
      teardownEngine();
    };
  }, [loadSession, teardownEngine]);

  // Listen to online/offline events while in guest mode so snapshot reflects connectivity cleanly.
  useEffect(() => {
    if (authenticated || typeof window === 'undefined') return;
    const handleConnectivity = () => {
      setSyncSnapshot((prev) => ({
        ...prev,
        isOnline: navigator.onLine,
      }));
    };
    window.addEventListener('online', handleConnectivity);
    window.addEventListener('offline', handleConnectivity);
    return () => {
      window.removeEventListener('online', handleConnectivity);
      window.removeEventListener('offline', handleConnectivity);
    };
  }, [authenticated]);

  // Cross-tab coordination for namespace switch, session expiry, and completed remote syncs.
  useEffect(() => {
    if (typeof BroadcastChannel === 'undefined') return;
    let channel: BroadcastChannel | null = null;
    try {
      channel = new BroadcastChannel(SYNC_BROADCAST_CHANNEL);
      channelRef.current = channel;
    } catch {
      return;
    }

    const handleMessage = (event: MessageEvent<unknown>) => {
      const data = event.data as Partial<SyncBroadcastPayload> | null;
      if (!data || typeof data !== 'object' || typeof data.type !== 'string') return;
      if (data.senderId && data.senderId === tabIdRef.current) return;

      if (data.type === 'namespace_changed') {
        if (examLockRef.current?.active) {
          pushToastRef.current({
            id: 'es-sync-tab-changed',
            tone: 'warning',
            title: 'Trạng thái tài khoản đã thay đổi ở tab khác',
            description:
              'Sau khi nộp hoặc rời bài thi thử hiện tại, hãy tải lại trang để cập nhật tài khoản.',
            durationMs: 6500,
          });
          return;
        }
        void loadSession();
        return;
      }

      if (data.type === 'session_expired' || data.type === 'session_ended') {
        if (userIdRef.current) {
          setSyncSnapshot((prev) => ({
            ...prev,
            status: 'reauth_required',
            userMessage:
              'Phiên đăng nhập đã hết hạn ở tab khác. Vui lòng đăng nhập lại với Google.',
          }));
          if (!reauthToastShownRef.current) {
            reauthToastShownRef.current = true;
            pushToastRef.current({
              id: 'es-sync-reauth',
              tone: 'warning',
              title: 'Cần đăng nhập lại',
              description:
                'Phiên đăng nhập đã kết thúc ở một tab khác. Dữ liệu trên máy vẫn được giữ nguyên.',
              durationMs: 6500,
            });
          }
        }
        return;
      }

      if (data.type === 'sync_completed' && userIdRef.current) {
        void reloadSettingsRef.current();
        bumpDataVersionRef.current();
        void refreshConflictsFromEngine(engineRef.current);
      }
    };

    channel.addEventListener('message', handleMessage);
    return () => {
      channel?.removeEventListener('message', handleMessage);
      channel?.close();
      if (channelRef.current === channel) {
        channelRef.current = null;
      }
    };
  }, [loadSession, refreshConflictsFromEngine]);

  const startGoogleSignIn = useCallback((returnTo?: string) => {
    if (typeof window === 'undefined') return;
    if (examLockRef.current?.active) {
      pushToastRef.current({
        id: 'es-auth-exam-locked',
        tone: 'warning',
        title: 'Đang trong bài thi thử tính giờ',
        description:
          'Vui lòng nộp bài hoặc rời khỏi phòng thi trước khi đăng nhập để tránh làm gián đoạn bài làm.',
        durationMs: 5500,
      });
      return;
    }
    const safePath = buildSafeReturnPath(returnTo);
    const deviceId = getOrCreateDeviceId();
    const targetUrl = `${API_ROUTES.AUTH_GOOGLE_START}?returnTo=${encodeURIComponent(safePath)}&deviceId=${encodeURIComponent(deviceId)}`;
    window.location.assign(targetUrl);
  }, []);

  const refreshSession = useCallback(async () => {
    await loadSession();
  }, [loadSession]);

  const syncNow = useCallback(
    async (reason = 'manual'): Promise<AccountActionResult> => {
      const engine = engineRef.current;
      if (!engine) {
        return { ok: false, message: 'Bạn đang ở chế độ Khách nên chưa bật đồng bộ đám mây.' };
      }
      setSyncingNow(true);
      try {
        const result = await engine.syncNow({ reason });
        await refreshConflictsFromEngine(engine);
        if (result.ok) {
          postBroadcast({ type: 'sync_completed' });
          return { ok: true };
        }
        const snap = engine.getSnapshot();
        return {
          ok: false,
          message:
            sanitizeSyncUserMessage(snap.userMessage, snap.status) ??
            'Chưa thể hoàn tất đồng bộ lúc này. Thay đổi của bạn vẫn được giữ an toàn trên máy.',
        };
      } catch {
        return {
          ok: false,
          message: 'Không thể đồng bộ lúc này. Vui lòng kiểm tra kết nối mạng và thử lại.',
        };
      } finally {
        setSyncingNow(false);
      }
    },
    [postBroadcast, refreshConflictsFromEngine],
  );

  const openMigrationModal = useCallback(async () => {
    const userId = userIdRef.current;
    const accountDb = accountDbRef.current;
    if (!userId || !accountDb) return;
    try {
      const check = await checkGuestMigrationNeeded(userId, accountDb);
      if (!check.summary.hasData) {
        pushToastRef.current({
          tone: 'info',
          title: 'Không có dữ liệu Khách cần gộp',
          description: 'Trình duyệt này hiện không còn tiến độ riêng ở chế độ Khách.',
        });
        return;
      }
      setMigrationState({
        open: true,
        summary: check.summary,
        existingCloudRecords: check.existingCloudRecords,
        result: null,
        submitting: false,
        errorMessage: null,
      });
    } catch {
      pushToastRef.current({
        tone: 'error',
        title: 'Không thể kiểm tra dữ liệu Khách',
        description: 'Vui lòng thử lại sau ít giây.',
      });
    }
  }, []);

  const closeMigrationModal = useCallback(() => {
    setMigrationState((prev) => (prev.submitting ? prev : INITIAL_MIGRATION_STATE));
  }, []);

  const submitMigration = useCallback(
    async (decision: MigrationDecision) => {
      const userId = userIdRef.current;
      const accountDb = accountDbRef.current;
      if (!userId || !accountDb) return;

      setMigrationState((prev) => ({
        ...prev,
        submitting: true,
        errorMessage: null,
      }));

      try {
        const result = await runGuestToAccountMigration({
          userId,
          accountDb,
          decision,
        });
        const latestBackup = await getLatestPreMigrationBackup(accountDb).catch(() => null);
        setPreMigrationBackup(latestBackup);
        setMigrationState((prev) => ({
          ...prev,
          submitting: false,
          result,
          errorMessage: null,
        }));
        await reloadSettingsRef.current();
        bumpDataVersionRef.current();
        if (decision.mode === 'merge' && result.enqueuedMutations > 0 && engineRef.current) {
          void engineRef.current.syncNow({ reason: 'migration' }).then((res) => {
            if (res.ok) {
              postBroadcast({ type: 'sync_completed' });
            }
            void refreshConflictsFromEngine(engineRef.current);
          });
        }
      } catch {
        setMigrationState((prev) => ({
          ...prev,
          submitting: false,
          errorMessage:
            'Chưa thể hoàn tất xử lý dữ liệu Khách. Dữ liệu gốc trên máy vẫn còn nguyên vẹn, bạn hãy thử tải sao lưu trước rồi thử lại.',
        }));
      }
    },
    [postBroadcast, refreshConflictsFromEngine],
  );

  const downloadGuestBackup = useCallback(async () => {
    try {
      const json = await exportGuestBackupForDownload();
      triggerJsonDownload(json, `exam-studio-guest-backup-${formatLocalIsoDate()}.json`);
      pushToastRef.current({
        tone: 'success',
        title: 'Đã tải bản sao lưu dữ liệu Khách',
        description: 'Tệp JSON đã được lưu về máy của bạn.',
      });
    } catch {
      pushToastRef.current({
        tone: 'error',
        title: 'Không thể tạo tệp sao lưu',
        description: 'Vui lòng thử lại hoặc kiểm tra dung lượng bộ nhớ trình duyệt.',
      });
    }
  }, []);

  const downloadPreMigrationBackup = useCallback(async () => {
    try {
      const latest =
        preMigrationBackup ??
        (accountDbRef.current ? await getLatestPreMigrationBackup(accountDbRef.current) : null);
      if (!latest) {
        pushToastRef.current({
          tone: 'info',
          title: 'Chưa có bản sao lưu trước khi gộp',
          description: 'Bản sao lưu chỉ được tạo khi bạn thực hiện gộp dữ liệu từ chế độ Khách.',
        });
        return;
      }
      setPreMigrationBackup(latest);
      triggerJsonDownload(
        latest.backupJson,
        `exam-studio-pre-migration-backup-${formatLocalIsoDate(new Date(latest.createdAt))}.json`,
      );
      pushToastRef.current({
        tone: 'success',
        title: 'Đã tải bản sao lưu trước khi gộp',
      });
    } catch {
      pushToastRef.current({
        tone: 'error',
        title: 'Không thể tải bản sao lưu',
        description: 'Vui lòng thử lại sau ít giây.',
      });
    }
  }, [preMigrationBackup]);

  const openLogoutModal = useCallback(() => {
    if (examLockRef.current?.active) {
      pushToastRef.current({
        id: 'es-logout-exam-locked',
        tone: 'warning',
        title: 'Đang trong bài thi thử tính giờ',
        description:
          'Vui lòng nộp bài hoặc rời khỏi phòng thi trước khi đăng xuất để tránh mất mạch làm bài.',
        durationMs: 5500,
      });
      return;
    }
    setLogoutModalOpen(true);
  }, []);

  const closeLogoutModal = useCallback(() => {
    setLogoutModalOpen(false);
  }, []);

  const logout = useCallback(
    async (mode: LogoutMode): Promise<AccountActionResult> => {
      if (examLockRef.current?.active) {
        return {
          ok: false,
          message: 'Vui lòng nộp bài hoặc rời khỏi bài thi thử hiện tại trước khi đăng xuất.',
        };
      }

      const engine = engineRef.current;
      const currentUserId = userIdRef.current;

      if (mode === 'sync_then_logout' && engine) {
        try {
          await engine.syncNow({ reason: 'pre_logout' });
        } catch {
          // Handled cleanly below by inspecting remaining pendingCount.
        }
        const remaining = engine.getSnapshot().pendingCount;
        if (remaining > 0) {
          return {
            ok: false,
            message:
              'Vẫn còn thay đổi chưa thể gửi lên máy chủ. Bạn có thể chọn giữ lại trên máy này để đăng nhập đồng bộ sau.',
          };
        }
      }

      let serverRevokeUnreachable = false;
      try {
        await postLogout();
      } catch (err) {
        const alreadyExpired = err instanceof SyncApiError && err.status === 401;
        if (!alreadyExpired) {
          serverRevokeUnreachable = true;
        }
      }

      teardownEngine();

      if (mode === 'wipe_local' && currentUserId) {
        try {
          await deleteAccountDatabaseByUserId(currentUserId);
        } catch {
          // Still switch active pointer back to guest to preserve namespace isolation.
        }
        try {
          clearGuestMigrationDecision(await hashUserIdPrefix(currentUserId));
        } catch {
          // Ignore storage removal failures in restricted private browsing modes.
        }
      }

      await resetToGuestState({ notifyUi: true });
      postBroadcast({ type: 'namespace_changed', namespace: 'guest' });

      if (serverRevokeUnreachable) {
        pushToastRef.current({
          tone: 'warning',
          title: 'Đã chuyển về chế độ Khách trên máy này',
          description:
            mode === 'wipe_local'
              ? 'Bản sao cục bộ đã được xóa, nhưng không thể liên hệ máy chủ để thu hồi phiên do thiếu kết nối mạng.'
              : 'Không thể liên hệ máy chủ để thu hồi phiên do thiếu kết nối mạng. Dữ liệu cục bộ của tài khoản vẫn được tách riêng an toàn.',
          durationMs: 6500,
        });
      } else {
        pushToastRef.current({
          tone: 'success',
          title: 'Đã đăng xuất',
          description:
            mode === 'wipe_local'
              ? 'Đã xóa bản sao dữ liệu của tài khoản khỏi trình duyệt này và quay về chế độ Khách.'
              : 'Ứng dụng đã chuyển về chế độ Khách. Dữ liệu tài khoản được tách riêng an toàn.',
        });
      }

      return { ok: true };
    },
    [postBroadcast, resetToGuestState, teardownEngine],
  );

  const openConflictModal = useCallback(() => {
    void refreshConflictsFromEngine(engineRef.current);
    setConflictModalOpen(true);
  }, [refreshConflictsFromEngine]);

  const closeConflictModal = useCallback(() => {
    setConflictModalOpen(false);
  }, []);

  const resolveDraftConflict = useCallback(
    async (conflictId: string, choice: DraftConflictChoice) => {
      const engine = engineRef.current;
      if (!engine) return;
      try {
        await engine.resolveDraftConflict(conflictId, choice);
        await refreshConflictsFromEngine(engine);
        bumpDataVersionRef.current();
        pushToastRef.current({
          tone: 'success',
          title: 'Đã xử lý xung đột bài làm nháp',
        });
      } catch {
        pushToastRef.current({
          tone: 'error',
          title: 'Không thể cập nhật xung đột nháp',
          description: 'Vui lòng thử lại sau ít giây.',
        });
      }
    },
    [refreshConflictsFromEngine],
  );

  const dismissConflict = useCallback(
    async (conflictId: string) => {
      const engine = engineRef.current;
      if (!engine) return;
      try {
        await engine.dismissConflict(conflictId);
        await refreshConflictsFromEngine(engine);
      } catch {
        pushToastRef.current({
          tone: 'error',
          title: 'Không thể ẩn thông báo xung đột',
          description: 'Vui lòng thử lại sau ít giây.',
        });
      }
    },
    [refreshConflictsFromEngine],
  );

  const exportCloudData = useCallback(async (): Promise<AccountActionResult> => {
    setExportingCloud(true);
    try {
      const payload = await fetchAccountExport();
      const json = JSON.stringify(payload, null, 2);
      triggerJsonDownload(json, `exam-studio-cloud-export-${formatLocalIsoDate()}.json`);
      pushToastRef.current({
        tone: 'success',
        title: 'Đã xuất dữ liệu đám mây',
        description: 'Tệp JSON chứa toàn bộ tiến độ đang đồng bộ đã được tải xuống.',
      });
      return { ok: true };
    } catch (err) {
      if (err instanceof SyncApiError && err.status === 401) {
        const message = 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại trước khi xuất dữ liệu.';
        pushToastRef.current({
          tone: 'warning',
          title: 'Cần đăng nhập lại',
          description: message,
        });
        return { ok: false, message };
      }
      const message =
        'Không thể tải dữ liệu đám mây lúc này. Vui lòng kiểm tra kết nối mạng và thử lại.';
      pushToastRef.current({
        tone: 'error',
        title: 'Xuất dữ liệu chưa thành công',
        description: message,
      });
      return { ok: false, message };
    } finally {
      setExportingCloud(false);
    }
  }, []);

  const deleteCloudAccount = useCallback(
    async (confirmation: string): Promise<AccountActionResult> => {
      if (examLockRef.current?.active) {
        return {
          ok: false,
          message: 'Vui lòng nộp bài hoặc rời khỏi bài thi thử hiện tại trước khi xóa tài khoản.',
        };
      }
      if (confirmation.trim() !== ACCOUNT_DELETE_CONFIRMATION) {
        return {
          ok: false,
          message: `Vui lòng nhập chính xác chuỗi ${ACCOUNT_DELETE_CONFIRMATION} để xác nhận.`,
        };
      }

      const currentUserId = userIdRef.current;
      setDeletingCloud(true);
      try {
        await deleteCloudAccountApi(ACCOUNT_DELETE_CONFIRMATION);
        teardownEngine();
        if (currentUserId) {
          try {
            await deleteAccountDatabaseByUserId(currentUserId);
          } catch {
            // Continue resetting active pointer to guest namespace.
          }
          try {
            clearGuestMigrationDecision(await hashUserIdPrefix(currentUserId));
          } catch {
            // Ignore storage removal failures in restricted private browsing modes.
          }
        }
        await resetToGuestState({ notifyUi: true });
        postBroadcast({ type: 'namespace_changed', namespace: 'guest' });
        pushToastRef.current({
          tone: 'success',
          title: 'Đã xóa tài khoản và dữ liệu đám mây',
          description:
            'Toàn bộ bản sao tài khoản trên trình duyệt này cũng đã được xóa. Bạn đang ở chế độ Khách.',
          durationMs: 6000,
        });
        return { ok: true };
      } catch (err) {
        if (err instanceof SyncApiError && err.status === 401) {
          return {
            ok: false,
            message: 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại để xác nhận xóa dữ liệu.',
          };
        }
        return {
          ok: false,
          message:
            'Chưa thể xóa dữ liệu đám mây lúc này. Vui lòng kiểm tra kết nối mạng và thử lại sau.',
        };
      } finally {
        setDeletingCloud(false);
      }
    },
    [postBroadcast, resetToGuestState, teardownEngine],
  );

  const displayStatusMessage = useMemo(
    () => sanitizeSyncUserMessage(syncSnapshot.userMessage, syncSnapshot.status),
    [syncSnapshot.status, syncSnapshot.userMessage],
  );

  const value = useMemo<AccountSyncContextValue>(
    () => ({
      sessionLoading,
      authenticated,
      authConfigured,
      appEnv,
      user,
      storageNamespace,
      syncSnapshot,
      displayStatusMessage,
      openConflicts,
      preMigrationBackup,
      tombstoneRetentionDays,
      sessionExpiresAtMs,
      sessionIdleExpiresAtMs,
      migrationState,
      logoutModalOpen,
      conflictModalOpen,
      syncingNow,
      exportingCloud,
      deletingCloud,
      examLockActive: Boolean(examNavigationLock?.active),
      startGoogleSignIn,
      refreshSession,
      syncNow,
      openMigrationModal,
      closeMigrationModal,
      submitMigration,
      downloadGuestBackup,
      downloadPreMigrationBackup,
      openLogoutModal,
      closeLogoutModal,
      logout,
      openConflictModal,
      closeConflictModal,
      resolveDraftConflict,
      dismissConflict,
      exportCloudData,
      deleteCloudAccount,
    }),
    [
      sessionLoading,
      authenticated,
      authConfigured,
      appEnv,
      user,
      storageNamespace,
      syncSnapshot,
      displayStatusMessage,
      openConflicts,
      preMigrationBackup,
      tombstoneRetentionDays,
      sessionExpiresAtMs,
      sessionIdleExpiresAtMs,
      migrationState,
      logoutModalOpen,
      conflictModalOpen,
      syncingNow,
      exportingCloud,
      deletingCloud,
      examNavigationLock?.active,
      startGoogleSignIn,
      refreshSession,
      syncNow,
      openMigrationModal,
      closeMigrationModal,
      submitMigration,
      downloadGuestBackup,
      downloadPreMigrationBackup,
      openLogoutModal,
      closeLogoutModal,
      logout,
      openConflictModal,
      closeConflictModal,
      resolveDraftConflict,
      dismissConflict,
      exportCloudData,
      deleteCloudAccount,
    ],
  );

  return (
    <AccountSyncContext.Provider value={value}>
      {children}
      <MigrationModal />
      <LogoutGuardModal />
      <SyncConflictModal />
    </AccountSyncContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAccountSync(): AccountSyncContextValue {
  const ctx = useContext(AccountSyncContext);
  if (!ctx) {
    throw new Error('useAccountSync must be used within AccountSyncProvider.');
  }
  return ctx;
}
