import type { SubjectId } from '@/core/types';

export const SUBJECT_IDS = ['it3190', 'it3180', 'it3120'] as const satisfies readonly SubjectId[];

const SUBJECT_ID_SET: ReadonlySet<string> = new Set(SUBJECT_IDS);

export type SubjectSection =
  | 'overview'
  | 'roadmap'
  | 'knowledge'
  | 'practice'
  | 'exams'
  | 'mock'
  | 'mistakes'
  | 'bookmarks'
  | 'cheatsheet'
  | 'flashcards'
  | 'library'
  | 'stats';

export interface SubjectNavItem {
  readonly section: SubjectSection;
  readonly label: string;
  readonly shortLabel: string;
  readonly description: string;
}

/**
 * Canonical 12-item subject workspace navigation in display order.
 */
export const SUBJECT_NAV_ITEMS: readonly SubjectNavItem[] = [
  {
    section: 'overview',
    label: 'Tổng quan',
    shortLabel: 'Tổng quan',
    description: 'Bảng điều khiển tiến độ và truy cập nhanh học phần',
  },
  {
    section: 'roadmap',
    label: 'Lộ trình ôn thi',
    shortLabel: 'Lộ trình',
    description: 'Kế hoạch ôn tập theo ngày và trọng số cuối kỳ',
  },
  {
    section: 'knowledge',
    label: 'Kiến thức',
    shortLabel: 'Kiến thức',
    description: 'Bài học tóm tắt, công thức, ví dụ và bảng so sánh',
  },
  {
    section: 'practice',
    label: 'Luyện trắc nghiệm',
    shortLabel: 'Luyện tập',
    description: 'Ngân hàng câu hỏi lọc theo chương, nguồn và xác minh',
  },
  {
    section: 'exams',
    label: 'Đề thi thật',
    shortLabel: 'Đề thật',
    description: 'Đối chiếu đề thi cuối kỳ gốc và câu hỏi số hóa',
  },
  {
    section: 'mock',
    label: 'Thi thử',
    shortLabel: 'Thi thử',
    description: 'Thi thử tính giờ theo đồng hồ thực và lịch sử điểm',
  },
  {
    section: 'mistakes',
    label: 'Sổ tay lỗi sai',
    shortLabel: 'Lỗi sai',
    description: 'Tự động tổng hợp câu làm sai để ôn lại có trọng tâm',
  },
  {
    section: 'bookmarks',
    label: 'Đánh dấu',
    shortLabel: 'Đánh dấu',
    description: 'Câu hỏi đã lưu kèm ghi chú cá nhân',
  },
  {
    section: 'cheatsheet',
    label: 'Cheat Sheet',
    shortLabel: 'Cheat Sheet',
    description: 'Tờ tóm tắt công thức và định nghĩa sẵn sàng in ấn',
  },
  {
    section: 'flashcards',
    label: 'Flashcard',
    shortLabel: 'Flashcard',
    description: 'Thẻ ghi nhớ chủ động với lặp lại ngắt quãng',
  },
  {
    section: 'library',
    label: 'Học liệu gốc',
    shortLabel: 'Học liệu',
    description: 'Tài liệu môn học và PDF cá nhân lưu cục bộ',
  },
  {
    section: 'stats',
    label: 'Thống kê',
    shortLabel: 'Thống kê',
    description: 'Phân tích độ chính xác theo chương và trạng thái xác minh',
  },
] as const;

export type PrimaryNavSection =
  | 'overview'
  | 'knowledge'
  | 'practice'
  | 'exams'
  | 'flashcards'
  | 'library';

export interface PrimaryNavItem {
  readonly section: PrimaryNavSection;
  readonly label: string;
  readonly mobileLabel: string;
  readonly description: string;
}

/**
 * Exam Studio v1.1 primary 6-item subject sidebar navigation.
 * All 12 legacy routes remain active and map into one of these 6 destinations.
 */
export const PRIMARY_SIDEBAR_NAV: readonly PrimaryNavItem[] = [
  {
    section: 'overview',
    label: 'Tổng quan',
    mobileLabel: 'Tổng quan',
    description: 'Tiếp tục học, tiến độ và liên kết lộ trình, thống kê',
  },
  {
    section: 'knowledge',
    label: 'Học kiến thức',
    mobileLabel: 'Học',
    description: 'Danh sách chương, bài học và bản tóm tắt in',
  },
  {
    section: 'practice',
    label: 'Luyện tập',
    mobileLabel: 'Luyện',
    description: 'Luyện trắc nghiệm kèm gợi ý và giải thích từng bước',
  },
  {
    section: 'exams',
    label: 'Đề & Thi thử',
    mobileLabel: 'Thi',
    description: 'Đề thi gốc các học kỳ, thiết lập thi thử và lịch sử',
  },
  {
    section: 'flashcards',
    label: 'Ôn lại',
    mobileLabel: 'Ôn lại',
    description: 'Flashcard, sổ tay lỗi sai và câu hỏi đã đánh dấu',
  },
  {
    section: 'library',
    label: 'Học liệu',
    mobileLabel: 'Học liệu',
    description: 'Slide, đề gốc và tài liệu PDF cá nhân',
  },
] as const;

/**
 * Mobile bottom navigation (5 primary destinations; Học liệu is reachable inside Học).
 */
export const MOBILE_BOTTOM_NAV: readonly PrimaryNavItem[] = PRIMARY_SIDEBAR_NAV.filter(
  (item) => item.section !== 'library',
);

/**
 * Maps any of the 12 subject route sections to its parent primary navigation tab.
 */
export function getActivePrimarySection(section: SubjectSection | null): PrimaryNavSection | null {
  switch (section) {
    case 'overview':
    case 'roadmap':
    case 'stats':
      return 'overview';
    case 'knowledge':
    case 'cheatsheet':
      return 'knowledge';
    case 'practice':
      return 'practice';
    case 'exams':
    case 'mock':
      return 'exams';
    case 'flashcards':
    case 'mistakes':
    case 'bookmarks':
      return 'flashcards';
    case 'library':
      return 'library';
    default:
      return null;
  }
}

const SUBJECT_SECTION_SET: ReadonlySet<string> = new Set(
  SUBJECT_NAV_ITEMS.map((item) => item.section),
);

export function isSubjectId(value: string | undefined | null): value is SubjectId {
  return typeof value === 'string' && SUBJECT_ID_SET.has(value);
}

export function parseSubjectId(value: string | undefined | null): SubjectId | null {
  if (!value) return null;
  const normalized = value.trim().toLowerCase();
  return isSubjectId(normalized) ? normalized : null;
}

export function isSubjectSection(value: string | undefined | null): value is SubjectSection {
  return typeof value === 'string' && SUBJECT_SECTION_SET.has(value);
}

/**
 * Restricts `returnTo` query parameters strictly to safe in-app relative paths.
 * Blocks protocol-relative `//`, absolute URLs, backslashes, and control characters.
 */
export function sanitizeInternalReturnPath(
  returnTo: string | null | undefined,
  fallback = '/',
): string {
  if (!returnTo) return fallback;
  const trimmed = returnTo.trim();
  if (trimmed.length === 0 || trimmed.length > 400) return fallback;
  if (!trimmed.startsWith('/') || trimmed.startsWith('//')) return fallback;
  if (trimmed.includes('\\')) return fallback;
  for (let i = 0; i < trimmed.length; i += 1) {
    const code = trimmed.charCodeAt(i);
    if (code < 0x20 || code === 0x7f) {
      return fallback;
    }
  }
  return trimmed;
}

function appendQuery(basePath: string, params: Record<string, string | number | boolean | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue;
    search.set(key, String(value));
  }
  const serialized = search.toString();
  return serialized.length > 0 ? `${basePath}?${serialized}` : basePath;
}

export interface PracticeQueryParams {
  chapter?: string;
  topic?: string;
  status?: string;
  source?: string;
  difficulty?: string;
  filter?: 'all' | 'unanswered' | 'unseen' | 'correct' | 'wrong' | 'bookmarked' | 'mistakes';
  exam?: string;
  q?: string;
  question?: string;
  roadmapDay?: string | number;
}

export interface ExamDetailQueryParams {
  q?: string;
  page?: number;
}

export interface MockAttemptQueryParams {
  mode?: 'take' | 'review';
}

export interface MaterialViewerQueryParams {
  page?: number;
  search?: string;
  returnTo?: string;
  returnLabel?: string;
  custom?: boolean;
}

export interface ParsedMaterialViewerQuery {
  page: number;
  search: string;
  returnTo: string | null;
  returnLabel: string | null;
  isCustom: boolean;
}

export function parseMaterialViewerQuery(searchString: string): ParsedMaterialViewerQuery {
  const params = new URLSearchParams(searchString);
  const rawPage = params.get('page');
  const parsedPage = rawPage ? Number.parseInt(rawPage, 10) : 1;
  const page = Number.isFinite(parsedPage) && parsedPage >= 1 ? parsedPage : 1;
  const search = params.get('search')?.trim() ?? '';
  const rawReturnTo = params.get('returnTo');
  const returnTo = rawReturnTo ? sanitizeInternalReturnPath(rawReturnTo, '') || null : null;
  const rawLabel = params.get('returnLabel')?.trim() ?? '';
  const returnLabel = rawLabel.length > 0 ? rawLabel.slice(0, 120) : null;
  const isCustom = params.get('custom') === '1' || params.get('custom') === 'true';

  return { page, search, returnTo, returnLabel, isCustom };
}

/**
 * Canonical typed URL builders for Exam Studio SPA routes.
 */
export const routes = {
  home: (): string => '/',
  settings: (): string => '/settings',
  guide: (): string => '/guide',
  privacy: (): string => '/privacy',
  terms: (): string => '/terms',

  subject: (subjectId: SubjectId): string => `/subject/${subjectId}`,

  subjectOverview: (subjectId: SubjectId): string => `/subject/${subjectId}`,

  subjectSection: (subjectId: SubjectId, section: SubjectSection): string =>
    section === 'overview' ? `/subject/${subjectId}` : `/subject/${subjectId}/${section}`,

  subjectRoadmap: (subjectId: SubjectId): string => `/subject/${subjectId}/roadmap`,

  subjectKnowledge: (subjectId: SubjectId): string => `/subject/${subjectId}/knowledge`,

  subjectLesson: (subjectId: SubjectId, lessonId: string): string =>
    `/subject/${subjectId}/knowledge/${encodeURIComponent(lessonId)}`,

  subjectPractice: (subjectId: SubjectId, query?: PracticeQueryParams): string =>
    appendQuery(`/subject/${subjectId}/practice`, {
      chapter: query?.chapter,
      topic: query?.topic,
      status: query?.status,
      source: query?.source,
      difficulty: query?.difficulty,
      filter: query?.filter,
      exam: query?.exam,
      q: query?.q,
      question: query?.question,
      roadmapDay: query?.roadmapDay,
    }),

  subjectExams: (subjectId: SubjectId): string => `/subject/${subjectId}/exams`,

  subjectExam: (
    subjectId: SubjectId,
    examId: string,
    query?: ExamDetailQueryParams,
  ): string =>
    appendQuery(`/subject/${subjectId}/exams/${encodeURIComponent(examId)}`, {
      q: query?.q,
      page: query?.page && query.page >= 1 ? Math.floor(query.page) : undefined,
    }),

  subjectMock: (subjectId: SubjectId): string => `/subject/${subjectId}/mock`,

  subjectMockAttempt: (
    subjectId: SubjectId,
    attemptId: string,
    query?: MockAttemptQueryParams,
  ): string =>
    appendQuery(`/subject/${subjectId}/mock/${encodeURIComponent(attemptId)}`, {
      mode: query?.mode,
    }),

  subjectMistakes: (subjectId: SubjectId): string => `/subject/${subjectId}/mistakes`,

  subjectBookmarks: (subjectId: SubjectId): string => `/subject/${subjectId}/bookmarks`,

  subjectCheatsheet: (subjectId: SubjectId): string => `/subject/${subjectId}/cheatsheet`,

  subjectFlashcards: (subjectId: SubjectId): string => `/subject/${subjectId}/flashcards`,

  subjectLibrary: (subjectId: SubjectId): string => `/subject/${subjectId}/library`,

  subjectMaterial: (
    subjectId: SubjectId,
    materialId: string,
    query?: MaterialViewerQueryParams,
  ): string => {
    const safeReturnTo = query?.returnTo
      ? sanitizeInternalReturnPath(query.returnTo, '') || undefined
      : undefined;
    return appendQuery(
      `/subject/${subjectId}/library/${encodeURIComponent(materialId)}`,
      {
        page: query?.page && query.page >= 1 ? Math.floor(query.page) : undefined,
        search: query?.search?.trim() || undefined,
        returnTo: safeReturnTo,
        returnLabel: query?.returnLabel?.trim() || undefined,
        custom: query?.custom ? '1' : undefined,
      },
    );
  },

  subjectStats: (subjectId: SubjectId): string => `/subject/${subjectId}/stats`,
} as const;

/**
 * Extracts and validates `:subjectId` from a pathname such as `/subject/it3190/practice`.
 */
export function extractSubjectIdFromPath(pathname: string): SubjectId | null {
  const match = /^\/subject\/([^/]+)/.exec(pathname);
  return match ? parseSubjectId(match[1]) : null;
}

/**
 * Extracts the active workspace section from a subject pathname.
 * Maps both `/subject/:id` and `/subject/:id/overview` to `'overview'`.
 */
export function extractSectionFromPath(pathname: string): SubjectSection | null {
  const match = /^\/subject\/([^/]+)(?:\/([^/]+))?/.exec(pathname);
  if (!match || !parseSubjectId(match[1])) {
    return null;
  }
  const rawSection = match[2];
  if (!rawSection || rawSection === 'overview') {
    return 'overview';
  }
  return isSubjectSection(rawSection) ? rawSection : null;
}

/**
 * Checks whether a path targets a specific active mock exam attempt route.
 */
export function isSameMockAttemptPath(
  targetPath: string,
  subjectId: SubjectId,
  attemptId: string,
): boolean {
  const basePath = targetPath.split('?')[0]?.split('#')[0] ?? targetPath;
  const attemptBase = routes.subjectMockAttempt(subjectId, attemptId);
  return basePath === attemptBase;
}
