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
import { ConfirmModal } from '@/components/ConfirmModal';
import {
  ToastViewport,
  type ToastOptions,
  type ToastRecord,
} from '@/components/Toast';
import type {
  AppSettingsRecord,
  FontSizePreference,
  SubjectId,
  ThemePreference,
} from '@/core/types';
import {
  applyTheme,
  readStoredTheme,
  resolveTheme,
  watchSystemTheme,
  type ResolvedTheme,
} from '@/core/utils/theme';
import {
  checkStorageHealth,
  createDefaultAppSettings,
  getAppSettings,
  updateAppSettings,
  type StorageHealthReport,
} from '@/storage/db';
import { isSameMockAttemptPath } from './routes';

const DEFAULT_TOAST_MS = 4200;
const ERROR_TOAST_MS = 6500;
const MAX_VISIBLE_TOASTS = 4;
const MIN_DAILY_MINUTES = 10;
const MAX_DAILY_MINUTES = 720;

let appToastSeq = 0;
function createToastId(): string {
  appToastSeq += 1;
  return `es-app-toast-${Date.now().toString(36)}-${appToastSeq}`;
}

function applyDocumentFontSize(fontSize: FontSizePreference): void {
  if (typeof document !== 'undefined' && document.documentElement) {
    document.documentElement.dataset.fontSize = fontSize;
  }
}

function applyDocumentCompactMode(compact: boolean): void {
  if (typeof document !== 'undefined' && document.documentElement) {
    if (compact) {
      document.documentElement.dataset.compact = 'true';
    } else {
      delete document.documentElement.dataset.compact;
    }
  }
}

export interface ExamNavigationLock {
  readonly active: boolean;
  readonly attemptId: string;
  readonly subjectId: SubjectId;
  readonly title: string;
  /** Optional custom warning description rendered inside the navigation guard modal. */
  readonly warningMessage?: string;
  /** Optional hook executed right before leaving an active timed exam. */
  readonly onConfirmLeave?: () => void | Promise<void>;
}

interface PendingGuardedNav {
  readonly targetPath: string;
  readonly onProceed: () => void;
}

export interface AppContextValue {
  readonly settings: AppSettingsRecord;
  readonly settingsLoaded: boolean;
  readonly theme: ThemePreference;
  readonly resolvedTheme: ResolvedTheme;
  readonly fontSize: FontSizePreference;
  readonly compactMode: boolean;
  readonly examDates: Readonly<Record<SubjectId, string | null>>;
  readonly dailyMinutes: Readonly<Record<SubjectId, number>>;
  readonly storageHealth: StorageHealthReport | null;
  readonly storageBannerDismissed: boolean;
  readonly toasts: readonly ToastRecord[];
  readonly examNavigationLock: ExamNavigationLock | null;
  /** Monotonic revision bumped after backup restore, subject reset, or PDF clearing. */
  readonly dataVersion: number;

  setTheme: (next: ThemePreference) => Promise<void>;
  setFontSize: (next: FontSizePreference) => Promise<void>;
  setCompactMode: (next: boolean) => Promise<void>;
  setExamDate: (subjectId: SubjectId, isoDate: string | null) => Promise<void>;
  setDailyMinutes: (subjectId: SubjectId, minutes: number) => Promise<void>;
  reloadSettings: () => Promise<AppSettingsRecord>;
  refreshStorageHealth: () => Promise<StorageHealthReport>;
  dismissStorageBanner: () => void;
  bumpDataVersion: () => void;

  pushToast: (options: ToastOptions) => string;
  dismissToast: (id: string) => void;
  clearToasts: () => void;

  setExamNavigationLock: (lock: ExamNavigationLock | null) => void;
  clearExamNavigationLock: () => void;
  requestGuardedNavigation: (targetPath: string, onProceed: () => void) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export interface AppProviderProps {
  children: ReactNode;
}

export function AppProvider({ children }: AppProviderProps) {
  const initialTheme = useMemo<ThemePreference>(() => readStoredTheme(), []);

  const [settings, setSettings] = useState<AppSettingsRecord>(() => ({
    ...createDefaultAppSettings(),
    theme: initialTheme,
  }));
  const [settingsLoaded, setSettingsLoaded] = useState(false);
  const [resolvedTheme, setResolvedTheme] = useState<ResolvedTheme>(() =>
    resolveTheme(initialTheme),
  );
  const [storageHealth, setStorageHealth] = useState<StorageHealthReport | null>(null);
  const [storageBannerDismissed, setStorageBannerDismissed] = useState(false);
  const [toasts, setToasts] = useState<ToastRecord[]>([]);
  const [examNavigationLock, setExamNavigationLockState] =
    useState<ExamNavigationLock | null>(null);
  const [pendingNav, setPendingNav] = useState<PendingGuardedNav | null>(null);
  const [leavingExam, setLeavingExam] = useState(false);
  const [dataVersion, setDataVersion] = useState(0);

  const lockRef = useRef<ExamNavigationLock | null>(null);
  lockRef.current = examNavigationLock;

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const clearToasts = useCallback(() => {
    setToasts([]);
  }, []);

  const pushToast = useCallback((options: ToastOptions): string => {
    const id = options.id ?? createToastId();
    const tone = options.tone ?? 'info';
    const record: ToastRecord = {
      id,
      title: options.title,
      description: options.description,
      tone,
      durationMs:
        options.durationMs ?? (tone === 'error' ? ERROR_TOAST_MS : DEFAULT_TOAST_MS),
      action: options.action,
    };
    setToasts((prev) => {
      const deduped = prev.filter((item) => item.id !== id);
      return [...deduped, record].slice(-MAX_VISIBLE_TOASTS);
    });
    return id;
  }, []);

  const refreshStorageHealth = useCallback(async (): Promise<StorageHealthReport> => {
    const report = await checkStorageHealth();
    setStorageHealth(report);
    if (report.available && !report.lowQuotaWarning) {
      setStorageBannerDismissed(false);
    }
    return report;
  }, []);

  const reloadSettings = useCallback(async (): Promise<AppSettingsRecord> => {
    try {
      const stored = await getAppSettings();
      setSettings(stored);
      setResolvedTheme(applyTheme(stored.theme));
      applyDocumentFontSize(stored.fontSize);
      applyDocumentCompactMode(stored.compactMode);
      setSettingsLoaded(true);
      return stored;
    } catch {
      const fallback: AppSettingsRecord = {
        ...createDefaultAppSettings(),
        theme: readStoredTheme(),
      };
      setSettings(fallback);
      setResolvedTheme(applyTheme(fallback.theme));
      applyDocumentFontSize(fallback.fontSize);
      applyDocumentCompactMode(fallback.compactMode);
      setSettingsLoaded(true);
      return fallback;
    }
  }, []);

  // Hydrate Dexie appSettings and inspect browser storage quota once on startup.
  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const [stored, health] = await Promise.all([
          getAppSettings().catch(() => ({
            ...createDefaultAppSettings(),
            theme: readStoredTheme(),
          })),
          checkStorageHealth(),
        ]);
        if (!active) return;
        setSettings(stored);
        setResolvedTheme(applyTheme(stored.theme));
        applyDocumentFontSize(stored.fontSize);
        applyDocumentCompactMode(stored.compactMode);
        setStorageHealth(health);
        setSettingsLoaded(true);
      } catch {
        if (!active) return;
        setSettingsLoaded(true);
      }
    })();

    return () => {
      active = false;
    };
  }, []);

  // Keep DOM attributes synchronized whenever theme/font/compact state updates.
  useEffect(() => {
    setResolvedTheme(applyTheme(settings.theme));
    if (settings.theme !== 'system') {
      return undefined;
    }
    return watchSystemTheme((nextResolved) => {
      setResolvedTheme(nextResolved);
      if (typeof document !== 'undefined' && document.documentElement) {
        document.documentElement.dataset.theme = nextResolved;
        document.documentElement.style.colorScheme = nextResolved;
      }
    });
  }, [settings.theme]);

  useEffect(() => {
    applyDocumentFontSize(settings.fontSize);
  }, [settings.fontSize]);

  useEffect(() => {
    applyDocumentCompactMode(settings.compactMode);
  }, [settings.compactMode]);

  // Warn before accidental browser tab close/reload during an active timed exam.
  useEffect(() => {
    if (!examNavigationLock?.active || typeof window === 'undefined') {
      return undefined;
    }
    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => {
      window.removeEventListener('beforeunload', handleBeforeUnload);
    };
  }, [examNavigationLock]);

  const setTheme = useCallback(
    async (next: ThemePreference): Promise<void> => {
      setResolvedTheme(applyTheme(next));
      setSettings((prev) => ({ ...prev, theme: next, updatedAt: Date.now() }));
      try {
        const persisted = await updateAppSettings({ theme: next });
        setSettings(persisted);
      } catch {
        pushToast({
          tone: 'warning',
          title: 'Đã đổi giao diện tạm thời',
          description: 'Không thể ghi vào IndexedDB trên trình duyệt hiện tại.',
        });
      }
    },
    [pushToast],
  );

  const setFontSize = useCallback(
    async (next: FontSizePreference): Promise<void> => {
      applyDocumentFontSize(next);
      setSettings((prev) => ({ ...prev, fontSize: next, updatedAt: Date.now() }));
      try {
        const persisted = await updateAppSettings({ fontSize: next });
        setSettings(persisted);
      } catch {
        pushToast({
          tone: 'warning',
          title: 'Không thể lưu cỡ chữ',
          description: 'Cỡ chữ chỉ áp dụng trong phiên làm việc hiện tại.',
        });
      }
    },
    [pushToast],
  );

  const setCompactMode = useCallback(
    async (next: boolean): Promise<void> => {
      applyDocumentCompactMode(next);
      setSettings((prev) => ({ ...prev, compactMode: next, updatedAt: Date.now() }));
      try {
        const persisted = await updateAppSettings({ compactMode: next });
        setSettings(persisted);
      } catch {
        pushToast({
          tone: 'warning',
          title: 'Không thể lưu mật độ hiển thị',
          description: 'Thay đổi chỉ áp dụng tạm thời trong phiên hiện tại.',
        });
      }
    },
    [pushToast],
  );

  const setExamDate = useCallback(
    async (subjectId: SubjectId, isoDate: string | null): Promise<void> => {
      const normalized = isoDate && /^\d{4}-\d{2}-\d{2}$/.test(isoDate.trim())
        ? isoDate.trim()
        : null;
      setSettings((prev) => ({
        ...prev,
        examDates: { ...prev.examDates, [subjectId]: normalized },
        updatedAt: Date.now(),
      }));
      try {
        const current = await getAppSettings();
        const persisted = await updateAppSettings({
          examDates: { ...current.examDates, [subjectId]: normalized },
        });
        setSettings(persisted);
      } catch {
        pushToast({
          tone: 'error',
          title: 'Không thể lưu ngày thi',
          description: 'Vui lòng kiểm tra quyền lưu trữ IndexedDB của trình duyệt.',
        });
      }
    },
    [pushToast],
  );

  const setDailyMinutes = useCallback(
    async (subjectId: SubjectId, minutes: number): Promise<void> => {
      const clamped = Number.isFinite(minutes)
        ? Math.max(MIN_DAILY_MINUTES, Math.min(MAX_DAILY_MINUTES, Math.round(minutes)))
        : 60;
      setSettings((prev) => ({
        ...prev,
        dailyMinutes: { ...prev.dailyMinutes, [subjectId]: clamped },
        updatedAt: Date.now(),
      }));
      try {
        const current = await getAppSettings();
        const persisted = await updateAppSettings({
          dailyMinutes: { ...current.dailyMinutes, [subjectId]: clamped },
        });
        setSettings(persisted);
      } catch {
        pushToast({
          tone: 'error',
          title: 'Không thể lưu mục tiêu học mỗi ngày',
          description: 'Vui lòng kiểm tra quyền lưu trữ IndexedDB của trình duyệt.',
        });
      }
    },
    [pushToast],
  );

  const dismissStorageBanner = useCallback(() => {
    setStorageBannerDismissed(true);
  }, []);

  const bumpDataVersion = useCallback(() => {
    setDataVersion((prev) => prev + 1);
  }, []);

  const setExamNavigationLock = useCallback((lock: ExamNavigationLock | null) => {
    setExamNavigationLockState(lock && lock.active ? lock : null);
    if (!lock || !lock.active) {
      setPendingNav(null);
    }
  }, []);

  const clearExamNavigationLock = useCallback(() => {
    setExamNavigationLockState(null);
    setPendingNav(null);
  }, []);

  const requestGuardedNavigation = useCallback(
    (targetPath: string, onProceed: () => void) => {
      const activeLock = lockRef.current;
      if (
        !activeLock ||
        !activeLock.active ||
        isSameMockAttemptPath(targetPath, activeLock.subjectId, activeLock.attemptId)
      ) {
        onProceed();
        return;
      }
      setPendingNav({ targetPath, onProceed });
    },
    [],
  );

  const handleConfirmLeaveExam = useCallback(async () => {
    const nav = pendingNav;
    const activeLock = lockRef.current;
    if (!nav) return;

    setLeavingExam(true);
    try {
      if (activeLock?.onConfirmLeave) {
        await activeLock.onConfirmLeave();
      }
    } finally {
      setLeavingExam(false);
      setPendingNav(null);
      setExamNavigationLockState(null);
      nav.onProceed();
    }
  }, [pendingNav]);

  const handleCancelLeaveExam = useCallback(() => {
    if (leavingExam) return;
    setPendingNav(null);
  }, [leavingExam]);

  const value = useMemo<AppContextValue>(
    () => ({
      settings,
      settingsLoaded,
      theme: settings.theme,
      resolvedTheme,
      fontSize: settings.fontSize,
      compactMode: settings.compactMode,
      examDates: settings.examDates,
      dailyMinutes: settings.dailyMinutes,
      storageHealth,
      storageBannerDismissed,
      toasts,
      examNavigationLock,
      dataVersion,
      setTheme,
      setFontSize,
      setCompactMode,
      setExamDate,
      setDailyMinutes,
      reloadSettings,
      refreshStorageHealth,
      dismissStorageBanner,
      bumpDataVersion,
      pushToast,
      dismissToast,
      clearToasts,
      setExamNavigationLock,
      clearExamNavigationLock,
      requestGuardedNavigation,
    }),
    [
      settings,
      settingsLoaded,
      resolvedTheme,
      storageHealth,
      storageBannerDismissed,
      toasts,
      examNavigationLock,
      dataVersion,
      setTheme,
      setFontSize,
      setCompactMode,
      setExamDate,
      setDailyMinutes,
      reloadSettings,
      refreshStorageHealth,
      dismissStorageBanner,
      bumpDataVersion,
      pushToast,
      dismissToast,
      clearToasts,
      setExamNavigationLock,
      clearExamNavigationLock,
      requestGuardedNavigation,
    ],
  );

  return (
    <AppContext.Provider value={value}>
      {children}
      <ToastViewport toasts={toasts} onDismiss={dismissToast} />
      <ConfirmModal
        open={pendingNav !== null}
        title="Rời khỏi phiên thi thử đang tính giờ?"
        tone="warning"
        initialFocus="cancel"
        confirmLabel="Vẫn rời khỏi bài thi"
        cancelLabel="Tiếp tục làm bài"
        loading={leavingExam}
        description={
          examNavigationLock?.warningMessage ??
          `Bạn đang làm bài "${examNavigationLock?.title ?? 'Thi thử'}". Các đáp án đã chọn vẫn được lưu nháp cục bộ, nhưng đồng hồ đếm ngược sẽ tiếp tục chạy theo thời gian thực khi bạn rời khỏi màn hình này.`
        }
        onConfirm={() => {
          void handleConfirmLeaveExam();
        }}
        onCancel={handleCancelLeaveExam}
      />
    </AppContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error('useApp phải được sử dụng bên trong <AppProvider>.');
  }
  return ctx;
}
