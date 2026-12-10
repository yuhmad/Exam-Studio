import { Suspense, lazy } from 'react';
import {
  BrowserRouter,
  Outlet,
  Route,
  Routes,
  useLocation,
  useParams,
} from 'react-router-dom';
import { SUBJECT_IDS, formatSubjectCodeList } from '@shared/subjects';
import { ErrorBoundary } from '@/components/ErrorBoundary';
import { LoadingSkeleton } from '@/components/LoadingSkeleton';
import { ToastProvider } from '@/components/Toast';
import { AccountSyncProvider, useAccountSync } from './AccountSyncContext';
import { AppProvider } from './AppContext';
import { Layout } from './Layout';
import { parseSubjectId } from './routes';

// Global pages (code-split)
const HomePage = lazy(() =>
  import('@/pages/HomePage').then((m) => ({ default: m.HomePage })),
);
const SettingsPage = lazy(() =>
  import('@/pages/SettingsPage').then((m) => ({ default: m.SettingsPage })),
);
const GuidePage = lazy(() =>
  import('@/pages/GuidePage').then((m) => ({ default: m.GuidePage })),
);
const PrivacyPage = lazy(() =>
  import('@/pages/PrivacyPage').then((m) => ({ default: m.PrivacyPage })),
);
const TermsPage = lazy(() =>
  import('@/pages/TermsPage').then((m) => ({ default: m.TermsPage })),
);
const NotFoundPage = lazy(() =>
  import('@/pages/NotFoundPage').then((m) => ({ default: m.NotFoundPage })),
);

// Study & knowledge routes (individual chunks for fast `/` load)
const SubjectOverviewPage = lazy(() =>
  import('@/features/overview/SubjectOverviewPage').then((m) => ({
    default: m.SubjectOverviewPage,
  })),
);
const RoadmapPage = lazy(() =>
  import('@/features/roadmap/RoadmapPage').then((m) => ({ default: m.RoadmapPage })),
);
const KnowledgePage = lazy(() =>
  import('@/features/knowledge/KnowledgePage').then((m) => ({
    default: m.KnowledgePage,
  })),
);
const LessonDetailPage = lazy(() =>
  import('@/features/knowledge/LessonDetailPage').then((m) => ({
    default: m.LessonDetailPage,
  })),
);
const CheatSheetPage = lazy(() =>
  import('@/features/cheatsheet/CheatSheetPage').then((m) => ({
    default: m.CheatSheetPage,
  })),
);
const FlashcardsPage = lazy(() =>
  import('@/features/flashcards/FlashcardsPage').then((m) => ({
    default: m.FlashcardsPage,
  })),
);

// Practice & exam routes
const PracticePage = lazy(() =>
  import('@/features/practice/PracticePage').then((m) => ({
    default: m.PracticePage,
  })),
);
const OriginalExamsPage = lazy(() =>
  import('@/features/exams/OriginalExamsPage').then((m) => ({
    default: m.OriginalExamsPage,
  })),
);
const OriginalExamDetailPage = lazy(() =>
  import('@/features/exams/OriginalExamDetailPage').then((m) => ({
    default: m.OriginalExamDetailPage,
  })),
);
const MockExamPage = lazy(() =>
  import('@/features/exams/MockExamPage').then((m) => ({ default: m.MockExamPage })),
);
const MockExamRunnerPage = lazy(() =>
  import('@/features/exams/MockExamRunnerPage').then((m) => ({
    default: m.MockExamRunnerPage,
  })),
);

// Library & notebook routes (`MaterialViewerPage` isolates `pdfjs-dist` chunk)
const MistakesPage = lazy(() =>
  import('@/features/mistakes/MistakesPage').then((m) => ({
    default: m.MistakesPage,
  })),
);
const BookmarksPage = lazy(() =>
  import('@/features/bookmarks/BookmarksPage').then((m) => ({
    default: m.BookmarksPage,
  })),
);
const LibraryPage = lazy(() =>
  import('@/features/library/LibraryPage').then((m) => ({ default: m.LibraryPage })),
);
const MaterialViewerPage = lazy(() =>
  import('@/features/library/MaterialViewerPage').then((m) => ({
    default: m.MaterialViewerPage,
  })),
);
const StatsPage = lazy(() =>
  import('@/features/stats/StatsPage').then((m) => ({ default: m.StatsPage })),
);

function RouteLoadingFallback() {
  return (
    <div className="page-container">
      <LoadingSkeleton variant="card" lines={4} label="Đang tải trang…" />
    </div>
  );
}

/**
 * Validates `:subjectId` against `SUBJECT_IDS` (`it3190 | it3180 | it3120 | it3100`)
 * and keys the nested ErrorBoundary by `subjectId` to guarantee clean state isolation
 * when switching between subjects.
 */
function SubjectRouteGuard() {
  const { subjectId: rawSubjectId } = useParams<{ subjectId: string }>();
  const location = useLocation();
  const subjectId = parseSubjectId(rawSubjectId);

  if (!subjectId) {
    return (
      <NotFoundPage
        title="Học phần không thuộc phạm vi hỗ trợ"
        description={`Mã học phần "${rawSubjectId ?? ''}" không hợp lệ. Exam Studio hiện hỗ trợ ${SUBJECT_IDS.length} học phần cuối kỳ: ${formatSubjectCodeList()}.`}
      />
    );
  }

  return (
    <ErrorBoundary key={subjectId} resetKeys={[location.pathname, subjectId]}>
      <Suspense fallback={<RouteLoadingFallback />}>
        <Outlet />
      </Suspense>
    </ErrorBoundary>
  );
}

function AppRoutes() {
  const location = useLocation();
  const { storageNamespace } = useAccountSync();

  return (
    <Routes key={storageNamespace}>
      <Route element={<Layout />}>
        <Route
          index
          element={
            <ErrorBoundary resetKeys={[location.pathname]}>
              <Suspense fallback={<RouteLoadingFallback />}>
                <HomePage />
              </Suspense>
            </ErrorBoundary>
          }
        />
        <Route
          path="settings"
          element={
            <ErrorBoundary resetKeys={[location.pathname]}>
              <Suspense fallback={<RouteLoadingFallback />}>
                <SettingsPage />
              </Suspense>
            </ErrorBoundary>
          }
        />
        <Route
          path="guide"
          element={
            <ErrorBoundary resetKeys={[location.pathname]}>
              <Suspense fallback={<RouteLoadingFallback />}>
                <GuidePage />
              </Suspense>
            </ErrorBoundary>
          }
        />
        <Route
          path="privacy"
          element={
            <ErrorBoundary resetKeys={[location.pathname]}>
              <Suspense fallback={<RouteLoadingFallback />}>
                <PrivacyPage />
              </Suspense>
            </ErrorBoundary>
          }
        />
        <Route
          path="terms"
          element={
            <ErrorBoundary resetKeys={[location.pathname]}>
              <Suspense fallback={<RouteLoadingFallback />}>
                <TermsPage />
              </Suspense>
            </ErrorBoundary>
          }
        />

        <Route path="subject/:subjectId" element={<SubjectRouteGuard />}>
          <Route index element={<SubjectOverviewPage />} />
          <Route path="overview" element={<SubjectOverviewPage />} />
          <Route path="roadmap" element={<RoadmapPage />} />
          <Route path="knowledge" element={<KnowledgePage />} />
          <Route path="knowledge/:lessonId" element={<LessonDetailPage />} />
          <Route path="practice" element={<PracticePage />} />
          <Route path="exams" element={<OriginalExamsPage />} />
          <Route path="exams/:examId" element={<OriginalExamDetailPage />} />
          <Route path="mock" element={<MockExamPage />} />
          <Route path="mock/:attemptId" element={<MockExamRunnerPage />} />
          <Route path="mistakes" element={<MistakesPage />} />
          <Route path="bookmarks" element={<BookmarksPage />} />
          <Route path="cheatsheet" element={<CheatSheetPage />} />
          <Route path="flashcards" element={<FlashcardsPage />} />
          <Route path="library" element={<LibraryPage />} />
          <Route path="library/:materialId" element={<MaterialViewerPage />} />
          <Route path="stats" element={<StatsPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>

        <Route
          path="*"
          element={
            <Suspense fallback={<RouteLoadingFallback />}>
              <NotFoundPage />
            </Suspense>
          }
        />
      </Route>
    </Routes>
  );
}

export function App() {
  return (
    <ErrorBoundary
      title="Exam Studio gặp lỗi không mong muốn"
      description="Dữ liệu ôn tập lưu cục bộ trên trình duyệt của bạn vẫn an toàn. Hãy nhấn Thử lại hoặc tải lại trang."
    >
      <BrowserRouter>
        <ToastProvider>
          <AppProvider>
            <AccountSyncProvider>
              <AppRoutes />
            </AccountSyncProvider>
          </AppProvider>
        </ToastProvider>
      </BrowserRouter>
    </ErrorBoundary>
  );
}

export default App;
