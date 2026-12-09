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
  AlertTriangle,
  ArrowLeft,
  BarChart3,
  BookOpen,
  Check,
  CheckSquare,
  ChevronDown,
  FileText,
  FolderOpen,
  HelpCircle,
  Home,
  Keyboard,
  LayoutDashboard,
  Lock,
  Menu,
  Minimize2,
  RotateCcw,
  Route,
  Settings,
  X,
} from 'lucide-react';
import { ThemeToggle } from '@/components/ThemeToggle';
import { AccountMenu } from '@/features/account';
import { SUBJECT_REGISTRY, type SubjectId } from '@/core/types';
import { isEditableTarget } from '@/core/utils/shortcuts';
import { useApp } from './AppContext';
import {
  MOBILE_BOTTOM_NAV,
  PRIMARY_SIDEBAR_NAV,
  SUBJECT_IDS,
  extractSectionFromPath,
  extractSubjectIdFromPath,
  getActivePrimarySection,
  isSameMockAttemptPath,
  routes,
  type PrimaryNavSection,
} from './routes';
import { useSubjectDocumentAttribute } from './useSubjectPack';
import './layout.css';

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
    title: 'Chung',
    items: [
      { keys: ['?'], label: 'Mở hoặc đóng bảng phím tắt' },
      { keys: ['Esc'], label: 'Đóng hộp thoại, menu hoặc ảnh phóng to' },
    ],
  },
  {
    title: 'Luyện tập & Thi thử',
    items: [
      { keys: ['1–6', 'A–F'], label: 'Chọn hoặc bỏ chọn phương án trả lời' },
      { keys: ['Enter'], label: 'Kiểm tra đáp án hiện tại (Luyện tập)' },
      { keys: ['←', '→'], label: 'Chuyển câu trước / câu tiếp' },
      { keys: ['H'], label: 'Mở gợi ý tiếp theo (Luyện tập)' },
      { keys: ['B'], label: 'Đánh dấu câu hỏi (Luyện tập)' },
      { keys: ['F'], label: 'Đánh dấu phân vân (Thi thử)' },
      { keys: ['Z'], label: 'Bật hoặc tắt chế độ tập trung (Luyện tập)' },
    ],
  },
  {
    title: 'Flashcard',
    items: [
      { keys: ['Space'], label: 'Lật xem đáp án' },
      { keys: ['1–4'], label: 'Đánh giá mức nhớ (Lại / Khó / Tốt / Dễ)' },
      { keys: ['←', '→'], label: 'Thẻ trước / thẻ tiếp' },
    ],
  },
  {
    title: 'Trình xem PDF & Hình ảnh',
    items: [
      { keys: ['←', '→'], label: 'Trang trước / trang tiếp' },
      { keys: ['+', '−', '0'], label: 'Phóng to / thu nhỏ / đặt lại tỉ lệ' },
      { keys: ['Esc'], label: 'Thoát toàn màn hình hoặc đóng phóng to' },
    ],
  },
];

type IconComponent = ComponentType<{
  size?: number;
  strokeWidth?: number;
  className?: string;
  'aria-hidden'?: boolean;
}>;

const PRIMARY_ICONS: Readonly<Record<PrimaryNavSection, IconComponent>> = {
  overview: LayoutDashboard,
  knowledge: BookOpen,
  practice: CheckSquare,
  exams: FileText,
  flashcards: RotateCcw,
  library: FolderOpen,
};

/**
 * Shared ref-counted body scroll lock matching `ConfirmModal.tsx` (`esScrollLocks`).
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

export function ExamStudioMonogram({ size = 28 }: { size?: number }) {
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

interface SubjectSwitcherProps {
  activeSubjectId: SubjectId;
  activeSection: ReturnType<typeof extractSectionFromPath>;
  align?: 'left' | 'right';
  compact?: boolean;
  onSwitchSubject: (subjectId: SubjectId) => void;
  onGoHome: () => void;
}

function SubjectSwitcher({
  activeSubjectId,
  activeSection,
  align = 'left',
  compact = false,
  onSwitchSubject,
  onGoHome,
}: SubjectSwitcherProps) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const menuId = useId();
  const currentMeta = SUBJECT_REGISTRY[activeSubjectId];

  useEffect(() => {
    if (!open) return undefined;
    const handlePointerDown = (event: PointerEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        setOpen(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener('pointerdown', handlePointerDown);
    window.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('pointerdown', handlePointerDown);
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [open]);

  return (
    <div
      ref={rootRef}
      className={`es-switcher${compact ? ' es-switcher--compact' : ''}`}
      role="group"
      aria-label="Chuyển học phần"
    >
      <button
        ref={triggerRef}
        type="button"
        className="es-switcher__trigger"
        aria-expanded={open}
        aria-haspopup="menu"
        aria-controls={menuId}
        onClick={() => setOpen((prev) => !prev)}
      >
        <span
          className={`es-switcher__dot es-switcher__dot--${activeSubjectId}`}
          aria-hidden="true"
        />
        <span className="es-switcher__current">
          <span className="es-switcher__code">{currentMeta.courseCode}</span>
          {!compact && <span className="es-switcher__short">{currentMeta.shortName}</span>}
        </span>
        <ChevronDown
          size={15}
          strokeWidth={1.9}
          className={`es-switcher__caret${open ? ' is-open' : ''}`}
          aria-hidden="true"
        />
      </button>

      {open && (
        <div
          id={menuId}
          className={`es-switcher__menu${align === 'right' ? ' es-switcher__menu--right' : ''}`}
          role="menu"
          aria-label="Chọn môn học"
        >
          {SUBJECT_IDS.map((id) => {
            const meta = SUBJECT_REGISTRY[id];
            const isCurrent = id === activeSubjectId;
            const targetPath =
              activeSection && activeSection !== 'mock'
                ? routes.subjectSection(id, activeSection)
                : routes.subjectOverview(id);
            return (
              <a
                key={id}
                href={targetPath}
                role="menuitem"
                aria-current={isCurrent ? 'true' : undefined}
                className={`es-switcher__option${isCurrent ? ' is-active' : ''}`}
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
                  setOpen(false);
                  onSwitchSubject(id);
                }}
              >
                <span className={`es-switcher__dot es-switcher__dot--${id}`} aria-hidden="true" />
                <span className="es-switcher__opt-text">
                  <span className="es-switcher__opt-code">{meta.courseCode}</span>
                  <span className="es-switcher__opt-name">{meta.nameVi}</span>
                </span>
                {isCurrent && (
                  <Check size={14} strokeWidth={2.2} className="es-switcher__check" aria-hidden="true" />
                )}
              </a>
            );
          })}
          <div className="es-switcher__divider" role="separator" />
          <a
            href={routes.home()}
            role="menuitem"
            className="es-switcher__home"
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
              setOpen(false);
              onGoHome();
            }}
          >
            <Home size={14} strokeWidth={1.9} aria-hidden="true" />
            <span>Tất cả môn học</span>
          </a>
        </div>
      )}
    </div>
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
    focusMode,
    setFocusMode,
    shortcutsOpen,
    openShortcutsModal,
    closeShortcutsModal,
    storageHealth,
    storageBannerDismissed,
    dismissStorageBanner,
    examNavigationLock,
    requestGuardedNavigation,
  } = useApp();

  const [drawerOpen, setDrawerOpen] = useState(false);
  const shortcutsTitleId = useId();
  const menuBtnRef = useRef<HTMLButtonElement | null>(null);
  const drawerCloseBtnRef = useRef<HTMLButtonElement | null>(null);
  const shortcutsCloseBtnRef = useRef<HTMLButtonElement | null>(null);
  const prevFocusBeforeShortcutsRef = useRef<HTMLElement | null>(null);

  const activeSubjectId = extractSubjectIdFromPath(location.pathname);
  const activeSection = extractSectionFromPath(location.pathname);
  const activePrimary = getActivePrimarySection(activeSection);
  const isHome = location.pathname === '/' || location.pathname === '';
  const isSettings = location.pathname.startsWith('/settings');
  const isGuide = location.pathname.startsWith('/guide');
  const isSubjectWorkspace = activeSubjectId !== null;
  const isPracticeRoute = activeSection === 'practice';

  // Remove `data-subject` on global routes (`/`, `/settings`, `/guide`) so Oxford Slate stays active.
  useSubjectDocumentAttribute(activeSubjectId);

  const onActiveExamRoute = Boolean(
    examNavigationLock?.active &&
      isSameMockAttemptPath(
        location.pathname,
        examNavigationLock.subjectId,
        examNavigationLock.attemptId,
      ),
  );

  const effectiveFocusMode = focusMode && isSubjectWorkspace && !onActiveExamRoute;
  const showMobileBottomNav = isSubjectWorkspace && !onActiveExamRoute && !effectiveFocusMode;

  const exitFocusMode = useCallback(() => {
    setFocusMode(false);
  }, [setFocusMode]);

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

  // Turn off focus mode automatically when leaving a subject route.
  useEffect(() => {
    if (!isSubjectWorkspace && focusMode) {
      setFocusMode(false);
    }
  }, [isSubjectWorkspace, focusMode, setFocusMode]);

  // Global `?` shortcut to open/close keyboard shortcut help modal.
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
        closeShortcutsModal();
      } else {
        prevFocusBeforeShortcutsRef.current =
          document.activeElement instanceof HTMLElement ? document.activeElement : null;
        setDrawerOpen(false);
        openShortcutsModal();
      }
    };

    window.addEventListener('keydown', handleGlobalKeyDown);
    return () => {
      window.removeEventListener('keydown', handleGlobalKeyDown);
    };
  }, [shortcutsOpen, openShortcutsModal, closeShortcutsModal]);

  // Ref-counted body scroll lock, Escape dismiss & focus restore for shortcut modal (REG-006).
  useEffect(() => {
    if (!shortcutsOpen) return undefined;

    const releaseLock = acquireBodyScrollLock();
    const rafId = window.requestAnimationFrame(() => {
      shortcutsCloseBtnRef.current?.focus();
    });

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        closeShortcutsModal();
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
  }, [shortcutsOpen, closeShortcutsModal]);

  // Body scroll lock, Escape dismiss, and viewport resize cleanup for mobile drawer (REG-006).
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

  const activeSubjectMeta = activeSubjectId ? SUBJECT_REGISTRY[activeSubjectId] : null;

  return (
    <div
      className={[
        'es-shell',
        isHome ? 'es-shell--home' : '',
        !isHome && !isSubjectWorkspace ? 'es-shell--global' : '',
        effectiveFocusMode ? 'es-shell--focus' : '',
        onActiveExamRoute ? 'es-shell--exam-active' : '',
        showMobileBottomNav ? 'es-shell--has-bottom-nav' : '',
        isPracticeRoute ? 'es-shell--practice' : '',
      ]
        .filter(Boolean)
        .join(' ')}
      data-subject={activeSubjectId ?? undefined}
      data-focus-mode={effectiveFocusMode ? 'true' : undefined}
    >
      <a href="#main-content" className="skip-link">
        Chuyển tới nội dung chính
      </a>

      {/* Desktop Left Sidebar — shown only inside a subject workspace, hidden on `/` and during active timed exams */}
      {isSubjectWorkspace && activeSubjectId && !onActiveExamRoute && (
        <aside
          className="es-sidebar no-print"
          aria-label="Thanh điều hướng chính"
          aria-hidden={effectiveFocusMode || undefined}
        >
          <div className="es-sidebar__inner">
            <div className="es-sidebar__top">
              <GuardedLink
                to={routes.home()}
                className="es-brand"
                title="Về trang chọn môn"
                ariaLabel="Exam Studio — về trang chủ"
                onNavigate={handleGuardedNavigate}
              >
                <ExamStudioMonogram size={26} />
                <span className="es-brand__title">Exam Studio</span>
              </GuardedLink>

              <SubjectSwitcher
                activeSubjectId={activeSubjectId}
                activeSection={activeSection}
                onSwitchSubject={handleSwitchSubject}
                onGoHome={() => handleGuardedNavigate(routes.home())}
              />
            </div>

            <nav
              className="es-sidebar__nav scroll-region"
              aria-label={`Điều hướng môn ${activeSubjectMeta?.courseCode ?? ''}`}
            >
              <ul className="es-nav-list">
                {PRIMARY_SIDEBAR_NAV.map((item) => {
                  const Icon = PRIMARY_ICONS[item.section];
                  const to = routes.subjectSection(activeSubjectId, item.section);
                  const isActive = activePrimary === item.section;
                  return (
                    <li key={item.section} className="es-nav-list__item">
                      <GuardedLink
                        to={to}
                        className={`es-nav-link${isActive ? ' is-active' : ''}`}
                        active={isActive}
                        title={item.description}
                        onNavigate={handleGuardedNavigate}
                      >
                        <Icon
                          size={17}
                          strokeWidth={isActive ? 2.1 : 1.75}
                          className="es-nav-link__icon"
                          aria-hidden={true}
                        />
                        <span className="es-nav-link__label">{item.label}</span>
                      </GuardedLink>
                    </li>
                  );
                })}
              </ul>
            </nav>

            <div className="es-sidebar__footer">
              <AccountMenu
                variant="sidebar"
                align="left"
                placement="top"
                onNavigate={handleGuardedNavigate}
              />
              <ThemeToggle
                value={theme}
                onChange={(next) => {
                  void setTheme(next);
                }}
                mode="cycle"
                includeSystem={false}
                showLabel
                size="sm"
                className="es-sidebar__theme-btn"
              />
              <div className="es-sidebar__util-row">
                <GuardedLink
                  to={routes.settings()}
                  className={`es-sidebar__util-link${isSettings ? ' is-active' : ''}`}
                  active={isSettings}
                  onNavigate={handleGuardedNavigate}
                >
                  <Settings size={14} strokeWidth={1.85} aria-hidden="true" />
                  <span>Cài đặt</span>
                </GuardedLink>
                <GuardedLink
                  to={routes.guide()}
                  className={`es-sidebar__util-link${isGuide ? ' is-active' : ''}`}
                  active={isGuide}
                  onNavigate={handleGuardedNavigate}
                >
                  <HelpCircle size={14} strokeWidth={1.85} aria-hidden="true" />
                  <span>Hướng dẫn</span>
                </GuardedLink>
              </div>
            </div>
          </div>
        </aside>
      )}

      {/* Main Column */}
      <div className="es-shell__body">
        {/* Global Slim Header for /settings and /guide (no redundant 3-subject sidebar) */}
        {!isHome && !isSubjectWorkspace && (
          <header className="es-global-bar no-print">
            <div className="es-global-bar__inner">
              <div className="es-global-bar__left">
                <GuardedLink
                  to={routes.home()}
                  className="es-global-bar__back"
                  onNavigate={handleGuardedNavigate}
                >
                  <ArrowLeft size={16} strokeWidth={1.9} aria-hidden="true" />
                  <span>Trang chủ</span>
                </GuardedLink>
              </div>

              <nav className="es-global-bar__right" aria-label="Tiện ích chung">
                <GuardedLink
                  to={routes.settings()}
                  className={`es-global-bar__link${isSettings ? ' is-active' : ''}`}
                  active={isSettings}
                  onNavigate={handleGuardedNavigate}
                >
                  Cài đặt
                </GuardedLink>
                <GuardedLink
                  to={routes.guide()}
                  className={`es-global-bar__link${isGuide ? ' is-active' : ''}`}
                  active={isGuide}
                  onNavigate={handleGuardedNavigate}
                >
                  Hướng dẫn
                </GuardedLink>
                <ThemeToggle
                  value={theme}
                  onChange={(next) => {
                    void setTheme(next);
                  }}
                  mode="cycle"
                  includeSystem={false}
                  size="sm"
                />
                <AccountMenu
                  variant="icon"
                  align="right"
                  placement="bottom"
                  onNavigate={handleGuardedNavigate}
                />
              </nav>
            </div>
          </header>
        )}

        {/* Quiet Guarded Strip during active timed mock exam (replaces distracting sidebar) */}
        {onActiveExamRoute && activeSubjectId && examNavigationLock && (
          <header className="es-exam-bar no-print">
            <div className="es-exam-bar__left">
              <Lock size={14} strokeWidth={2} className="es-exam-bar__icon" aria-hidden="true" />
              <span className="es-exam-bar__label">Đang trong giờ thi thử</span>
            </div>
            <div className="es-exam-bar__right">
              <SubjectSwitcher
                activeSubjectId={activeSubjectId}
                activeSection={activeSection}
                align="right"
                compact
                onSwitchSubject={handleSwitchSubject}
                onGoHome={() => handleGuardedNavigate(routes.home())}
              />
              <button
                type="button"
                className="es-btn es-btn--ghost es-btn--sm es-exam-bar__leave"
                onClick={() => handleGuardedNavigate(routes.subjectMock(activeSubjectId))}
              >
                Rời phòng thi
              </button>
            </div>
          </header>
        )}

        {/* Mobile Topbar (< 960px, inside a subject workspace when not in an active timed exam) */}
        {isSubjectWorkspace && activeSubjectId && activeSubjectMeta && !onActiveExamRoute && (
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
              <Menu size={20} strokeWidth={1.9} aria-hidden="true" />
            </button>

            <GuardedLink
              to={routes.subjectOverview(activeSubjectId)}
              className="es-topbar__subject"
              onNavigate={handleGuardedNavigate}
            >
              <span
                className={`es-switcher__dot es-switcher__dot--${activeSubjectId}`}
                aria-hidden="true"
              />
              <span className="es-topbar__code">{activeSubjectMeta.courseCode}</span>
              <span className="es-topbar__short">{activeSubjectMeta.shortName}</span>
            </GuardedLink>

            <div className="es-topbar__actions">
              {effectiveFocusMode ? (
                <button
                  type="button"
                  className="es-btn es-btn--ghost es-btn--sm"
                  onClick={exitFocusMode}
                  aria-label="Thoát chế độ tập trung"
                >
                  <Minimize2 size={16} strokeWidth={1.9} aria-hidden="true" />
                  <span>Thoát</span>
                </button>
              ) : (
                <>
                  <AccountMenu
                    variant="icon"
                    align="right"
                    placement="bottom"
                    onNavigate={handleGuardedNavigate}
                  />
                  <ThemeToggle
                    value={theme}
                    onChange={(next) => {
                      void setTheme(next);
                    }}
                    mode="cycle"
                    includeSystem={false}
                    size="sm"
                    className="es-topbar__theme-btn"
                  />
                </>
              )}
            </div>
          </header>
        )}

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
                  'Dung lượng lưu trữ trên trình duyệt sắp đầy. Bạn nên tải tệp sao lưu trong Cài đặt.'}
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

      {/* Mobile Bottom Navigation (5 primary items; hidden on Home, active timed exam, and Focus Mode) */}
      {showMobileBottomNav && activeSubjectId && (
        <nav className="es-bottom-nav no-print" aria-label="Điều hướng nhanh">
          {MOBILE_BOTTOM_NAV.map((item) => {
            const Icon = PRIMARY_ICONS[item.section];
            const to = routes.subjectSection(activeSubjectId, item.section);
            const isActive = activePrimary === item.section;
            return (
              <GuardedLink
                key={item.section}
                to={to}
                className={`es-bottom-nav__item${isActive ? ' is-active' : ''}`}
                active={isActive}
                onNavigate={handleGuardedNavigate}
              >
                <Icon
                  size={19}
                  strokeWidth={isActive ? 2.15 : 1.75}
                  className="es-bottom-nav__icon"
                  aria-hidden={true}
                />
                <span className="es-bottom-nav__label">{item.mobileLabel}</span>
              </GuardedLink>
            );
          })}
        </nav>
      )}

      {/* Unobtrusive Desktop Focus Mode Exit Button */}
      {effectiveFocusMode && (
        <button
          type="button"
          className="es-focus-exit no-print"
          onClick={exitFocusMode}
          aria-label="Thoát chế độ tập trung và hiện lại thanh điều hướng"
        >
          <Minimize2 size={14} strokeWidth={2} aria-hidden="true" />
          <span>Thoát tập trung</span>
        </button>
      )}

      {/* Global Keyboard Shortcut Help Modal (?) */}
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
                  Phím tắt tự động tạm tắt khi bạn đang nhập liệu trong ô tìm kiếm hoặc ghi chú.
                </p>
              </div>
            </div>
          </div>,
          document.body,
        )}

      {/* Mobile Slide-Over Drawer (subject switch, 6 primary items, extra links & settings — no keyboard shortcuts icon) */}
      {drawerOpen && isSubjectWorkspace && activeSubjectId && (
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
            <div className="es-drawer__head">
              <GuardedLink
                to={routes.home()}
                className="es-brand"
                onNavigate={handleGuardedNavigate}
              >
                <ExamStudioMonogram size={24} />
                <span className="es-brand__title">Exam Studio</span>
              </GuardedLink>
              <button
                ref={drawerCloseBtnRef}
                type="button"
                className="es-sidebar__icon-btn touch-target"
                onClick={() => closeDrawer(true)}
                aria-label="Đóng menu điều hướng"
              >
                <X size={18} strokeWidth={2} aria-hidden="true" />
              </button>
            </div>

            <div className="es-drawer__body overlay-scroll">
              <div className="es-drawer__section" role="group" aria-label="Chuyển học phần">
                <p className="es-drawer__label">Môn học</p>
                <ul className="es-nav-list">
                  {SUBJECT_IDS.map((id) => {
                    const meta = SUBJECT_REGISTRY[id];
                    const isCurrent = id === activeSubjectId;
                    const targetPath =
                      activeSection && activeSection !== 'mock'
                        ? routes.subjectSection(id, activeSection)
                        : routes.subjectOverview(id);
                    return (
                      <li key={id}>
                        <GuardedLink
                          to={targetPath}
                          className={`es-drawer__subject${isCurrent ? ' is-active' : ''}`}
                          active={isCurrent}
                          onNavigate={handleGuardedNavigate}
                        >
                          <span className={`es-switcher__dot es-switcher__dot--${id}`} aria-hidden="true" />
                          <span className="es-drawer__subject-text">
                            <strong>{meta.courseCode}</strong> {meta.shortName}
                          </span>
                          {isCurrent && <Check size={15} strokeWidth={2.2} aria-hidden="true" />}
                        </GuardedLink>
                      </li>
                    );
                  })}
                </ul>
              </div>

              <div className="es-drawer__divider" />

              <nav className="es-drawer__section" aria-label="Khu vực học tập">
                <ul className="es-nav-list">
                  {PRIMARY_SIDEBAR_NAV.map((item) => {
                    const Icon = PRIMARY_ICONS[item.section];
                    const to = routes.subjectSection(activeSubjectId, item.section);
                    const isActive = activePrimary === item.section;
                    return (
                      <li key={item.section}>
                        <GuardedLink
                          to={to}
                          className={`es-nav-link${isActive ? ' is-active' : ''}`}
                          active={isActive}
                          onNavigate={handleGuardedNavigate}
                        >
                          <Icon size={17} strokeWidth={isActive ? 2.1 : 1.75} aria-hidden={true} />
                          <span>{item.label}</span>
                        </GuardedLink>
                      </li>
                    );
                  })}
                </ul>
              </nav>

              <div className="es-drawer__divider" />

              <div className="es-drawer__section">
                <ul className="es-nav-list">
                  <li>
                    <GuardedLink
                      to={routes.subjectRoadmap(activeSubjectId)}
                      className={`es-nav-link es-nav-link--sub${activeSection === 'roadmap' ? ' is-active' : ''}`}
                      active={activeSection === 'roadmap'}
                      onNavigate={handleGuardedNavigate}
                    >
                      <Route size={16} strokeWidth={1.75} aria-hidden={true} />
                      <span>Lộ trình ôn thi</span>
                    </GuardedLink>
                  </li>
                  <li>
                    <GuardedLink
                      to={routes.subjectStats(activeSubjectId)}
                      className={`es-nav-link es-nav-link--sub${activeSection === 'stats' ? ' is-active' : ''}`}
                      active={activeSection === 'stats'}
                      onNavigate={handleGuardedNavigate}
                    >
                      <BarChart3 size={16} strokeWidth={1.75} aria-hidden={true} />
                      <span>Thống kê chi tiết</span>
                    </GuardedLink>
                  </li>
                </ul>
              </div>
            </div>

            <div className="es-drawer__footer">
              <GuardedLink
                to={routes.settings()}
                className={`es-nav-link es-nav-link--sub${isSettings ? ' is-active' : ''}`}
                active={isSettings}
                onNavigate={handleGuardedNavigate}
              >
                <Settings size={16} strokeWidth={1.75} aria-hidden={true} />
                <span>Cài đặt</span>
              </GuardedLink>
              <GuardedLink
                to={routes.guide()}
                className={`es-nav-link es-nav-link--sub${isGuide ? ' is-active' : ''}`}
                active={isGuide}
                onNavigate={handleGuardedNavigate}
              >
                <HelpCircle size={16} strokeWidth={1.75} aria-hidden={true} />
                <span>Hướng dẫn</span>
              </GuardedLink>
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
