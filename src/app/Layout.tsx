import {
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  type ComponentType,
  type MouseEvent,
  type ReactNode,
} from 'react';
import { createPortal } from 'react-dom';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  BarChart3,
  BookOpen,
  Bookmark,
  CheckSquare,
  ChevronRight,
  FileSpreadsheet,
  FileText,
  HelpCircle,
  Home,
  Keyboard,
  Layers,
  LayoutDashboard,
  Library,
  Lock,
  Maximize2,
  Menu,
  Minimize2,
  PanelLeftClose,
  PanelLeftOpen,
  Route,
  Settings,
  Timer,
  X,
} from 'lucide-react';
import { SubjectBadge } from '@/components/SubjectBadge';
import { ThemeToggle } from '@/components/ThemeToggle';
import { SUBJECT_REGISTRY, type SubjectId } from '@/core/types';
import { isEditableTarget } from '@/core/utils/shortcuts';
import { useApp } from './AppContext';
import {
  SUBJECT_IDS,
  SUBJECT_NAV_ITEMS,
  extractSectionFromPath,
  extractSubjectIdFromPath,
  isSameMockAttemptPath,
  routes,
  type SubjectSection,
} from './routes';
import { useSubjectDocumentAttribute } from './useSubjectPack';
import './layout.css';

const SIDEBAR_COLLAPSED_KEY = 'exam-studio-sidebar-collapsed';
const FOCUS_MODE_KEY = 'exam-studio-focus-mode';
const MOBILE_BREAKPOINT_PX = 960;

interface ShortcutGroup {
  readonly title: string;
  readonly items: ReadonlyArray<{
    readonly keys: readonly string[];
    readonly label: string;
  }>;
}

const SHORTCUT_GROUPS: readonly ShortcutGroup[] = [
  {
    title: 'Toàn cục',
    items: [
      { keys: ['?'], label: 'Mở / đóng bảng phím tắt này' },
      { keys: ['Esc'], label: 'Đóng hộp thoại, menu hoặc phóng to hình' },
    ],
  },
  {
    title: 'Luyện tập & Thi thử',
    items: [
      { keys: ['1–6', 'A–F'], label: 'Chọn / bỏ chọn phương án trả lời' },
      { keys: ['Enter'], label: 'Kiểm tra đáp án hiện tại' },
      { keys: ['←', '→'], label: 'Chuyển câu trước / câu tiếp' },
      { keys: ['H'], label: 'Mở gợi ý tiếp theo (Luyện tập)' },
      { keys: ['B'], label: 'Đánh dấu / bỏ đánh dấu câu hỏi' },
    ],
  },
  {
    title: 'Flashcard',
    items: [
      { keys: ['Space'], label: 'Lật mặt trước / mặt sau thẻ' },
      { keys: ['1–4'], label: 'Đánh giá mức nhớ (Lại / Khó / Tốt / Dễ)' },
      { keys: ['←', '→'], label: 'Thẻ trước / thẻ tiếp' },
    ],
  },
  {
    title: 'Trình xem PDF & Sơ đồ',
    items: [
      { keys: ['←', '→'], label: 'Trang trước / trang tiếp' },
      { keys: ['+', '−', '0'], label: 'Phóng to / thu nhỏ / đặt lại tỉ lệ' },
      { keys: ['Esc'], label: 'Thoát toàn màn hình hoặc đóng lightbox' },
    ],
  },
];

type IconComponent = ComponentType<{
  size?: number;
  strokeWidth?: number;
  className?: string;
  'aria-hidden'?: boolean;
}>;

const SECTION_ICONS: Readonly<Record<SubjectSection, IconComponent>> = {
  overview: LayoutDashboard,
  roadmap: Route,
  knowledge: BookOpen,
  practice: CheckSquare,
  exams: FileText,
  mock: Timer,
  mistakes: AlertCircle,
  bookmarks: Bookmark,
  cheatsheet: FileSpreadsheet,
  flashcards: Layers,
  library: Library,
  stats: BarChart3,
};

function readInitialSidebarCollapsed(): boolean {
  if (typeof window === 'undefined') return false;
  try {
    return window.localStorage.getItem(SIDEBAR_COLLAPSED_KEY) === '1';
  } catch {
    return false;
  }
}

function writeSidebarCollapsed(collapsed: boolean): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(SIDEBAR_COLLAPSED_KEY, collapsed ? '1' : '0');
  } catch {
    // Ignore restricted/private browser storage errors.
  }
}

function readInitialFocusMode(): boolean {
  if (typeof window === 'undefined') return false;
  try {
    return window.localStorage.getItem(FOCUS_MODE_KEY) === '1';
  } catch {
    return false;
  }
}

function writeFocusMode(enabled: boolean): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(FOCUS_MODE_KEY, enabled ? '1' : '0');
  } catch {
    // Ignore restricted/private browser storage errors.
  }
}

/**
 * Shared ref-counted body scroll lock matching `ConfirmModal.tsx` (`esScrollLocks`),
 * so layering a modal above the mobile drawer always restores scroll reliably (`REG-006`).
 */
function acquireBodyScrollLock(): () => void {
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

function ExamStudioMonogram({ size = 30 }: { size?: number }) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 64 64"
      width={size}
      height={size}
      className="es-brand__mark"
      aria-hidden="true"
    >
      <rect x="2" y="2" width="60" height="60" rx="14" fill="#264653" />
      <rect
        x="4.5"
        y="4.5"
        width="55"
        height="55"
        rx="11.5"
        fill="none"
        stroke="#89BFD2"
        strokeOpacity="0.38"
        strokeWidth="1.5"
      />
      <path
        d="M17 17.5C17 16.12 18.12 15 19.5 15H31V49H19.5C18.12 49 17 47.88 17 46.5V17.5Z"
        fill="#F5F4EF"
        fillOpacity="0.14"
      />
      <path
        d="M21 19H44V24.5H27V29.25H40.5V34.75H27V39.5H44V45H21V19Z"
        fill="#F5F4EF"
      />
      <path d="M44 15H49V25L46.5 22.8L44 25V15Z" fill="#89BFD2" />
    </svg>
  );
}

interface GuardedLinkProps {
  to: string;
  className: string;
  active?: boolean;
  title?: string;
  ariaLabel?: string;
  onNavigate: (to: string) => void;
  children: ReactNode;
}

function GuardedLink({
  to,
  className,
  active = false,
  title,
  ariaLabel,
  onNavigate,
  children,
}: GuardedLinkProps) {
  const handleClick = (event: MouseEvent<HTMLAnchorElement>) => {
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) {
      return;
    }
    event.preventDefault();
    onNavigate(to);
  };

  return (
    <a
      href={to}
      className={className}
      aria-current={active ? 'page' : undefined}
      aria-label={ariaLabel}
      title={title}
      onClick={handleClick}
    >
      {children}
    </a>
  );
}

export interface LayoutProps {
  /** Optional explicit content; defaults to React Router `<Outlet />`. */
  children?: ReactNode;
}

export function Layout({ children }: LayoutProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const {
    theme,
    setTheme,
    storageHealth,
    storageBannerDismissed,
    dismissStorageBanner,
    examNavigationLock,
    requestGuardedNavigation,
  } = useApp();

  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(() =>
    readInitialSidebarCollapsed(),
  );
  const [focusMode, setFocusMode] = useState<boolean>(() => readInitialFocusMode());
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const shortcutsTitleId = useId();
  const menuBtnRef = useRef<HTMLButtonElement | null>(null);
  const drawerCloseBtnRef = useRef<HTMLButtonElement | null>(null);
  const shortcutsCloseBtnRef = useRef<HTMLButtonElement | null>(null);
  const prevFocusBeforeShortcutsRef = useRef<HTMLElement | null>(null);

  const activeSubjectId = extractSubjectIdFromPath(location.pathname);
  const activeSection = extractSectionFromPath(location.pathname);
  const isHome = location.pathname === '/' || location.pathname === '';
  const isSettings = location.pathname.startsWith('/settings');
  const isGuide = location.pathname.startsWith('/guide');

  // Remove `data-subject` on global routes (`/`, `/settings`, `/guide`) so Oxford Slate shows.
  useSubjectDocumentAttribute(activeSubjectId);

  const toggleSidebarCollapsed = useCallback(() => {
    setSidebarCollapsed((prev) => {
      const next = !prev;
      writeSidebarCollapsed(next);
      return next;
    });
  }, []);

  const toggleFocusMode = useCallback(() => {
    setFocusMode((prev) => {
      const next = !prev;
      writeFocusMode(next);
      return next;
    });
    setDrawerOpen(false);
  }, []);

  const exitFocusMode = useCallback(() => {
    setFocusMode(false);
    writeFocusMode(false);
  }, []);

  const openShortcutsModal = useCallback(() => {
    prevFocusBeforeShortcutsRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setDrawerOpen(false);
    setShortcutsOpen(true);
  }, []);

  const closeShortcutsModal = useCallback(() => {
    setShortcutsOpen(false);
  }, []);

  const closeDrawer = useCallback((restoreFocus = false) => {
    setDrawerOpen(false);
    if (restoreFocus) {
      window.requestAnimationFrame(() => {
        menuBtnRef.current?.focus();
      });
    }
  }, []);

  // Close mobile drawer automatically whenever route changes.
  useEffect(() => {
    setDrawerOpen(false);
  }, [location.pathname, location.search]);

  // Global `?` shortcut to open/close keyboard shortcut help modal (NEW-013)
  useEffect(() => {
    const handleGlobalKeyDown = (event: KeyboardEvent) => {
      if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) {
        return;
      }
      if (event.key !== '?') {
        return;
      }
      if (isEditableTarget(event.target)) {
        return;
      }
      if (!shortcutsOpen && document.querySelector('[role="dialog"][aria-modal="true"]')) {
        return;
      }
      event.preventDefault();
      if (shortcutsOpen) {
        setShortcutsOpen(false);
      } else {
        openShortcutsModal();
      }
    };

    window.addEventListener('keydown', handleGlobalKeyDown);
    return () => {
      window.removeEventListener('keydown', handleGlobalKeyDown);
    };
  }, [shortcutsOpen, openShortcutsModal]);

  // Ref-counted body scroll lock, Escape dismiss & focus restore for shortcut modal (REG-006)
  useEffect(() => {
    if (!shortcutsOpen) return undefined;

    const releaseLock = acquireBodyScrollLock();
    const rafId = window.requestAnimationFrame(() => {
      shortcutsCloseBtnRef.current?.focus();
    });

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        setShortcutsOpen(false);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener('keydown', handleKeyDown);
      releaseLock();
      const target = prevFocusBeforeShortcutsRef.current;
      if (target && target.isConnected) {
        target.focus();
      }
    };
  }, [shortcutsOpen]);

  // Body scroll lock, Escape dismiss, and viewport resize cleanup for mobile drawer (`REG-006`).
  useEffect(() => {
    if (!drawerOpen) return undefined;

    const releaseLock = acquireBodyScrollLock();
    const rafId = window.requestAnimationFrame(() => {
      drawerCloseBtnRef.current?.focus();
    });

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        closeDrawer(true);
      }
    };

    const handleResize = () => {
      if (window.innerWidth >= MOBILE_BREAKPOINT_PX) {
        setDrawerOpen(false);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    window.addEventListener('resize', handleResize);
    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('resize', handleResize);
      releaseLock();
    };
  }, [drawerOpen, closeDrawer]);

  const handleGuardedNavigate = useCallback(
    (targetPath: string) => {
      setDrawerOpen(false);
      if (`${location.pathname}${location.search}` === targetPath) {
        return;
      }
      requestGuardedNavigation(targetPath, () => {
        navigate(targetPath);
      });
    },
    [location.pathname, location.search, navigate, requestGuardedNavigation],
  );

  const handleSwitchSubject = useCallback(
    (subjectId: SubjectId) => {
      // Preserve current section when switching between subjects for quick comparison,
      // except detail views or active mock attempts which land cleanly on section root.
      const target =
        activeSubjectId && activeSection && activeSection !== 'mock'
          ? routes.subjectSection(subjectId, activeSection)
          : routes.subjectOverview(subjectId);
      handleGuardedNavigate(target);
    },
    [activeSubjectId, activeSection, handleGuardedNavigate],
  );

  const showStorageWarning = Boolean(
    storageHealth &&
      (!storageHealth.available || storageHealth.lowQuotaWarning) &&
      !storageBannerDismissed,
  );

  const activeExamPath = examNavigationLock?.active
    ? routes.subjectMockAttempt(examNavigationLock.subjectId, examNavigationLock.attemptId, {
        mode: 'take',
      })
    : null;
  const onActiveExamRoute = Boolean(
    examNavigationLock?.active &&
      isSameMockAttemptPath(
        location.pathname,
        examNavigationLock.subjectId,
        examNavigationLock.attemptId,
      ),
  );

  const renderSidebarInner = (isCompactDesktop: boolean, inDrawer: boolean) => (
    <div className="es-sidebar__inner">
      <div className="es-sidebar__header">
        <GuardedLink
          to={routes.home()}
          className="es-brand"
          active={isHome}
          title="Exam Studio — Tổng quan 3 học phần"
          ariaLabel="Exam Studio — về trang chủ"
          onNavigate={handleGuardedNavigate}
        >
          <ExamStudioMonogram size={30} />
          {!isCompactDesktop && (
            <span className="es-brand__text">
              <span className="es-brand__title">Exam Studio</span>
              <span className="es-brand__subtitle">Ôn thi cuối kỳ</span>
            </span>
          )}
        </GuardedLink>

        {inDrawer ? (
          <button
            ref={drawerCloseBtnRef}
            type="button"
            className="es-sidebar__icon-btn touch-target"
            onClick={() => closeDrawer(true)}
            aria-label="Đóng menu điều hướng"
            title="Đóng menu (Esc)"
          >
            <X size={18} strokeWidth={2} aria-hidden="true" />
          </button>
        ) : (
          <button
            type="button"
            className="es-sidebar__icon-btn"
            onClick={toggleSidebarCollapsed}
            aria-label={isCompactDesktop ? 'Mở rộng thanh bên' : 'Thu gọn thanh bên'}
            title={isCompactDesktop ? 'Mở rộng thanh bên' : 'Thu gọn thanh bên'}
          >
            {isCompactDesktop ? (
              <PanelLeftOpen size={16} strokeWidth={1.9} aria-hidden="true" />
            ) : (
              <PanelLeftClose size={16} strokeWidth={1.9} aria-hidden="true" />
            )}
          </button>
        )}
      </div>

      {/* Active timed exam lock indicator (REG-009 / REG-010) */}
      {examNavigationLock?.active && activeExamPath && (
        <div
          className="es-sidebar__lock"
          role="status"
          aria-live="polite"
          title={`Đang thi thử: ${examNavigationLock.title}`}
        >
          <Lock size={14} strokeWidth={2} className="es-sidebar__lock-icon" aria-hidden="true" />
          {!isCompactDesktop && (
            <div className="es-sidebar__lock-body">
              <span className="es-sidebar__lock-label">Đang khóa điều hướng</span>
              <GuardedLink
                to={activeExamPath}
                className="es-sidebar__lock-link"
                onNavigate={handleGuardedNavigate}
              >
                {onActiveExamRoute ? examNavigationLock.title : 'Quay lại bài thi'}
              </GuardedLink>
            </div>
          )}
        </div>
      )}

      {/* Subject Switcher: Hub + 3 Scoped Subjects */}
      <div
        className="es-switcher"
        role="group"
        aria-label="Chuyển học phần"
      >
        <GuardedLink
          to={routes.home()}
          className={`es-switcher__hub${isHome ? ' is-active' : ''}`}
          active={isHome}
          title="Tổng quan 3 học phần (Hub)"
          onNavigate={handleGuardedNavigate}
        >
          <Home size={15} strokeWidth={1.9} aria-hidden="true" />
          {!isCompactDesktop && <span>Hub 3 môn</span>}
        </GuardedLink>

        <div className="es-switcher__pills">
          {SUBJECT_IDS.map((id) => {
            const meta = SUBJECT_REGISTRY[id];
            const isCurrent = activeSubjectId === id;
            const targetPath =
              activeSubjectId && activeSection && activeSection !== 'mock'
                ? routes.subjectSection(id, activeSection)
                : routes.subjectOverview(id);
            return (
              <a
                key={id}
                href={targetPath}
                className={`es-switcher__pill es-switcher__pill--${id}${isCurrent ? ' is-active' : ''}`}
                aria-current={isCurrent ? 'true' : undefined}
                title={`${meta.courseCode} — ${meta.nameVi}`}
                onClick={(event) => {
                  if (
                    event.defaultPrevented ||
                    event.button !== 0 ||
                    event.metaKey ||
                    event.ctrlKey ||
                    event.shiftKey ||
                    event.altKey
                  ) {
                    return;
                  }
                  event.preventDefault();
                  handleSwitchSubject(id);
                }}
              >
                <span className="es-switcher__dot" aria-hidden="true" />
                <span className="es-switcher__code">
                  {isCompactDesktop ? meta.courseCode.replace('IT', '') : meta.courseCode}
                </span>
              </a>
            );
          })}
        </div>
      </div>

      {/* Scrollable Navigation Region (REG-001: .scroll-region > * { flex-shrink: 0 }) */}
      <nav
        className={`es-sidebar__nav ${inDrawer ? 'overlay-scroll' : 'scroll-region'}`}
        aria-label={
          activeSubjectId
            ? `Công cụ học phần ${SUBJECT_REGISTRY[activeSubjectId].courseCode}`
            : 'Danh sách học phần'
        }
      >
        {activeSubjectId ? (
          <>
            {!isCompactDesktop && (
              <div className="es-sidebar__section-head">
                <span className="es-sidebar__section-eyebrow">
                  {SUBJECT_REGISTRY[activeSubjectId].courseCode} ·{' '}
                  {SUBJECT_REGISTRY[activeSubjectId].shortName}
                </span>
                <span className="es-sidebar__section-name">
                  {SUBJECT_REGISTRY[activeSubjectId].nameVi}
                </span>
              </div>
            )}
            <ul className="es-nav-list">
              {SUBJECT_NAV_ITEMS.map((item) => {
                const Icon = SECTION_ICONS[item.section];
                const to = routes.subjectSection(activeSubjectId, item.section);
                const isActive = activeSection === item.section;
                return (
                  <li key={item.section} className="es-nav-list__item">
                    <GuardedLink
                      to={to}
                      className={`es-nav-link${isActive ? ' is-active' : ''}`}
                      active={isActive}
                      title={
                        isCompactDesktop
                          ? `${item.label} — ${item.description}`
                          : item.description
                      }
                      ariaLabel={isCompactDesktop ? item.label : undefined}
                      onNavigate={handleGuardedNavigate}
                    >
                      <Icon
                        size={17}
                        strokeWidth={isActive ? 2.1 : 1.85}
                        className="es-nav-link__icon"
                        aria-hidden={true}
                      />
                      {!isCompactDesktop && (
                        <span className="es-nav-link__label">{item.label}</span>
                      )}
                    </GuardedLink>
                  </li>
                );
              })}
            </ul>
          </>
        ) : (
          <div className="es-sidebar__global-group">
            {!isCompactDesktop && (
              <div className="es-sidebar__section-head">
                <span className="es-sidebar__section-eyebrow">3 học phần cuối kỳ</span>
                <span className="es-sidebar__section-hint">
                  Chọn một môn để mở 12 công cụ ôn thi độc lập.
                </span>
              </div>
            )}
            <ul className="es-nav-list">
              {SUBJECT_IDS.map((id) => {
                const meta = SUBJECT_REGISTRY[id];
                const to = routes.subjectOverview(id);
                return (
                  <li key={id} className="es-nav-list__item">
                    <GuardedLink
                      to={to}
                      className={`es-nav-link es-nav-link--subject es-nav-link--${id}`}
                      title={`${meta.courseCode} — ${meta.nameVi}`}
                      ariaLabel={isCompactDesktop ? `${meta.courseCode} ${meta.shortName}` : undefined}
                      onNavigate={handleGuardedNavigate}
                    >
                      <span className="es-nav-link__dot" aria-hidden="true" />
                      {!isCompactDesktop ? (
                        <>
                          <span className="es-nav-link__subject-meta">
                            <span className="es-nav-link__subject-code">
                              {meta.courseCode} · {meta.shortName}
                            </span>
                            <span className="es-nav-link__subject-vi">{meta.nameVi}</span>
                          </span>
                          <ChevronRight
                            size={15}
                            strokeWidth={1.8}
                            className="es-nav-link__chevron"
                            aria-hidden="true"
                          />
                        </>
                      ) : (
                        <span className="es-nav-link__mini-code">
                          {meta.courseCode.replace('IT', '')}
                        </span>
                      )}
                    </GuardedLink>
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </nav>

      {/* Bottom Utilities */}
      <div className="es-sidebar__footer">
        <GuardedLink
          to={routes.settings()}
          className={`es-nav-link es-nav-link--util${isSettings ? ' is-active' : ''}`}
          active={isSettings}
          title="Cài đặt, ngày thi và sao lưu JSON cục bộ"
          ariaLabel={isCompactDesktop ? 'Cài đặt và sao lưu' : undefined}
          onNavigate={handleGuardedNavigate}
        >
          <Settings size={16} strokeWidth={1.85} className="es-nav-link__icon" aria-hidden="true" />
          {!isCompactDesktop && <span className="es-nav-link__label">Cài đặt &amp; Sao lưu</span>}
        </GuardedLink>

        <GuardedLink
          to={routes.guide()}
          className={`es-nav-link es-nav-link--util${isGuide ? ' is-active' : ''}`}
          active={isGuide}
          title="Hướng dẫn sử dụng, phím tắt và 4 mức xác minh đáp án"
          ariaLabel={isCompactDesktop ? 'Hướng dẫn sử dụng' : undefined}
          onNavigate={handleGuardedNavigate}
        >
          <HelpCircle
            size={16}
            strokeWidth={1.85}
            className="es-nav-link__icon"
            aria-hidden="true"
          />
          {!isCompactDesktop && <span className="es-nav-link__label">Hướng dẫn</span>}
        </GuardedLink>

        <div className="es-sidebar__theme">
          <ThemeToggle
            value={theme}
            onChange={(next) => {
              void setTheme(next);
            }}
            mode="cycle"
            showLabel={!isCompactDesktop}
            size="sm"
            className="es-sidebar__theme-btn"
          />
          <button
            type="button"
            className="es-sidebar__icon-btn es-sidebar__util-icon"
            onClick={openShortcutsModal}
            aria-label="Xem phím tắt bàn phím (?)"
            title="Phím tắt bàn phím (?)"
          >
            <Keyboard size={15} strokeWidth={1.9} aria-hidden="true" />
          </button>
          {!inDrawer && (
            <button
              type="button"
              className="es-sidebar__icon-btn es-sidebar__util-icon"
              onClick={toggleFocusMode}
              aria-label={focusMode ? 'Thoát chế độ tập trung' : 'Bật chế độ tập trung'}
              aria-pressed={focusMode}
              title={focusMode ? 'Thoát chế độ tập trung' : 'Chế độ tập trung (ẩn thanh bên)'}
            >
              <Maximize2 size={14} strokeWidth={1.9} aria-hidden="true" />
            </button>
          )}
        </div>
      </div>
    </div>
  );

  return (
    <div
      className={[
        'es-shell',
        sidebarCollapsed ? 'es-shell--collapsed' : '',
        focusMode ? 'es-shell--focus' : '',
      ]
        .filter(Boolean)
        .join(' ')}
      data-subject={activeSubjectId ?? undefined}
      data-focus-mode={focusMode ? 'true' : undefined}
    >
      <a href="#main-content" className="skip-link">
        Chuyển tới nội dung chính
      </a>

      {/* Desktop Left Sidebar */}
      <aside
        className="es-sidebar no-print"
        aria-label="Thanh điều hướng chính"
        aria-hidden={focusMode || undefined}
      >
        {renderSidebarInner(sidebarCollapsed, false)}
      </aside>

      {/* Main Column */}
      <div className="es-shell__body">
        {/* Mobile Topbar (< 960px, unsticks at max-height: 620px per REG-007) */}
        <header className="es-topbar no-print">
          <button
            ref={menuBtnRef}
            type="button"
            className="es-topbar__menu-btn"
            aria-label="Mở menu điều hướng"
            aria-expanded={drawerOpen}
            aria-controls="mobile-nav-drawer"
            onClick={() => setDrawerOpen(true)}
          >
            <Menu size={20} strokeWidth={2} aria-hidden="true" />
          </button>

          <GuardedLink
            to={activeSubjectId ? routes.subjectOverview(activeSubjectId) : routes.home()}
            className="es-topbar__center"
            onNavigate={handleGuardedNavigate}
          >
            {activeSubjectId ? (
              <SubjectBadge subjectId={activeSubjectId} variant="short" size="sm" />
            ) : (
              <span className="es-topbar__brand">
                <ExamStudioMonogram size={24} />
                <span className="es-topbar__title">Exam Studio</span>
              </span>
            )}
          </GuardedLink>

          <div className="es-topbar__actions">
            <ThemeToggle
              value={theme}
              onChange={(next) => {
                void setTheme(next);
              }}
              mode="cycle"
              size="sm"
              className="es-topbar__theme-btn"
            />
          </div>
        </header>

        {/* Browser Storage Health Warning Banner */}
        {showStorageWarning && storageHealth && (
          <div className="es-health-banner no-print" role="alert">
            <div className="es-health-banner__content">
              <AlertTriangle
                size={16}
                strokeWidth={2}
                className="es-health-banner__icon"
                aria-hidden="true"
              />
              <span className="es-health-banner__text">
                {storageHealth.warningMessage ??
                  'Lưu trữ trình duyệt đang bị hạn chế. Hãy sao lưu tiến độ JSON trong Cài đặt.'}
              </span>
              <GuardedLink
                to={routes.settings()}
                className="es-health-banner__link"
                onNavigate={handleGuardedNavigate}
              >
                Mở Cài đặt
              </GuardedLink>
            </div>
            <button
              type="button"
              className="es-health-banner__close"
              aria-label="Ẩn cảnh báo lưu trữ"
              title="Ẩn cảnh báo"
              onClick={dismissStorageBanner}
            >
              <X size={15} strokeWidth={2} aria-hidden="true" />
            </button>
          </div>
        )}

        {/* Primary Workspace Content */}
        <main id="main-content" className="es-shell__main" tabIndex={-1}>
          {children ?? <Outlet />}
        </main>
      </div>

      {/* Unobtrusive Desktop Focus Mode Exit Pill (FP-007) */}
      {focusMode && (
        <button
          type="button"
          className="es-focus-exit no-print"
          onClick={exitFocusMode}
          aria-label="Thoát chế độ tập trung và hiện lại thanh bên"
          title="Hiện lại thanh bên"
        >
          <Minimize2 size={14} strokeWidth={2} aria-hidden="true" />
          <span>Thoát tập trung</span>
        </button>
      )}

      {/* Global Keyboard Shortcut Help Modal (NEW-013) */}
      {shortcutsOpen &&
        typeof document !== 'undefined' &&
        createPortal(
          <div
            className="es-shortcut-backdrop no-print"
            onClick={(event) => {
              if (event.target === event.currentTarget) {
                closeShortcutsModal();
              }
            }}
          >
            <div
              role="dialog"
              aria-modal="true"
              aria-labelledby={shortcutsTitleId}
              className="es-shortcut-modal"
            >
              <header className="es-shortcut-modal__head">
                <div className="es-shortcut-modal__title-wrap">
                  <Keyboard
                    size={18}
                    strokeWidth={1.9}
                    className="es-shortcut-modal__icon"
                    aria-hidden="true"
                  />
                  <h2 id={shortcutsTitleId} className="es-shortcut-modal__title">
                    Phím tắt bàn phím
                  </h2>
                </div>
                <button
                  ref={shortcutsCloseBtnRef}
                  type="button"
                  className="es-sidebar__icon-btn"
                  aria-label="Đóng bảng phím tắt"
                  title="Đóng (Esc)"
                  onClick={closeShortcutsModal}
                >
                  <X size={17} strokeWidth={2} aria-hidden="true" />
                </button>
              </header>

              <div className="es-shortcut-modal__body overlay-scroll">
                <div className="es-shortcut-grid">
                  {SHORTCUT_GROUPS.map((group) => (
                    <section key={group.title} className="es-shortcut-group">
                      <h3 className="es-shortcut-group__title">{group.title}</h3>
                      <ul className="es-shortcut-list">
                        {group.items.map((item) => (
                          <li key={item.label} className="es-shortcut-row">
                            <span className="es-shortcut-row__label">{item.label}</span>
                            <span className="es-shortcut-row__keys">
                              {item.keys.map((k) => (
                                <kbd key={k} className="es-shortcut-kbd">
                                  {k}
                                </kbd>
                              ))}
                            </span>
                          </li>
                        ))}
                      </ul>
                    </section>
                  ))}
                </div>
                <p className="es-shortcut-modal__note">
                  Mọi phím tắt tự động vô hiệu hóa khi bạn đang gõ trong ô tìm kiếm, ô ghi chú
                  hoặc thẻ nhập liệu.
                </p>
              </div>
            </div>
          </div>,
          document.body,
        )}

      {/* Mobile Slide-Over Drawer */}
      {drawerOpen && (
        <div className="es-drawer-root no-print">
          <div
            className="es-drawer-backdrop"
            aria-hidden="true"
            onClick={() => closeDrawer(true)}
          />
          <aside
            id="mobile-nav-drawer"
            className="es-drawer"
            role="dialog"
            aria-modal="true"
            aria-label="Menu điều hướng Exam Studio"
          >
            {renderSidebarInner(false, true)}
          </aside>
        </div>
      )}
    </div>
  );
}
