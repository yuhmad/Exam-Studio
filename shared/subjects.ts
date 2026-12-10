/**
 * Exam Studio v1.3.0 — Configuration-Driven Subject Registry (Single Source of Truth)
 *
 * Pure ESM module with ZERO browser, DOM, React, Dexie, Zod, or Node-only dependencies
 * so `shared/`, `worker/`, `src/`, and Node scripts can import it identically via
 * `@shared/subjects`.
 */

export const LEGACY_V12_SUBJECT_IDS = ['it3190', 'it3180', 'it3120'] as const;
export type LegacyV12SubjectId = (typeof LEGACY_V12_SUBJECT_IDS)[number];

export const SUBJECT_IDS = ['it3190', 'it3180', 'it3120', 'it3100'] as const;
export type SubjectId = (typeof SUBJECT_IDS)[number];

export const COURSE_CODES = ['IT3190', 'IT3180', 'IT3120', 'IT3100'] as const;
export type CourseCode = (typeof COURSE_CODES)[number];

export const QUESTION_TYPES = [
  'single_choice',
  'multiple_choice',
  'true_false',
  'short_answer',
  'written_code',
] as const;
export type QuestionType = (typeof QUESTION_TYPES)[number];

export interface SubjectCapabilities {
  readonly mathLatex: boolean;
  readonly umlDiagrams: boolean;
  readonly codeAnalysis: boolean;
  readonly codeLanguages: readonly string[];
  readonly hasShortAnswer: boolean;
  readonly hasWrittenSelfCheck: boolean;
}

export interface SubjectThemeTokens {
  readonly cssTokenPrefix: `--subject-${SubjectId}`;
  readonly light: {
    readonly accent: string;
    readonly dot: string;
    readonly text: string;
    readonly tint: string;
    readonly border: string;
    readonly accentHover: string;
  };
  readonly dark: {
    readonly accent: string;
    readonly dot: string;
    readonly text: string;
    readonly tint: string;
    readonly border: string;
    readonly accentHover: string;
  };
}

export interface SubjectMockExamProfile {
  /** Always true for simulated exam blueprints; UI must label clearly as simulated config. */
  readonly isSimulatedConfig: true;
  readonly labelVi: string;
  readonly disclaimerVi: string;
  readonly defaultMcqCount: number;
  readonly mcqRange: {
    readonly min: number;
    readonly max: number;
  };
  readonly defaultWrittenCount: number;
  readonly writtenRange: {
    readonly min: number;
    readonly max: number;
  };
  readonly defaultDurationMinutes: number;
  readonly durationRange: {
    readonly min: number;
    readonly max: number;
  };
}

export interface SubjectMeta {
  readonly subjectId: SubjectId;
  readonly courseCode: CourseCode;
  readonly nameVi: string;
  readonly nameEn: string;
  readonly shortName: string;
  readonly accentLabel: string;
  readonly defaultDailyMinutes: number;
  readonly supportedQuestionTypes: readonly QuestionType[];
  readonly capabilities: SubjectCapabilities;
  readonly theme: SubjectThemeTokens;
  readonly mockExamProfile?: SubjectMockExamProfile;
}

export const SUBJECT_REGISTRY: Readonly<Record<SubjectId, SubjectMeta>> = {
  it3190: {
    subjectId: 'it3190',
    courseCode: 'IT3190',
    nameVi: 'Nhập môn Học máy & Khai phá dữ liệu',
    nameEn: 'Machine Learning & Data Mining',
    shortName: 'ML & DM',
    accentLabel: 'Analytical Indigo',
    defaultDailyMinutes: 60,
    supportedQuestionTypes: ['single_choice', 'multiple_choice', 'true_false'],
    capabilities: {
      mathLatex: true,
      umlDiagrams: false,
      codeAnalysis: false,
      codeLanguages: [],
      hasShortAnswer: false,
      hasWrittenSelfCheck: false,
    },
    theme: {
      cssTokenPrefix: '--subject-it3190',
      light: {
        accent: '#2E4A7D',
        dot: '#2E4A7D',
        text: '#263F6B',
        tint: '#E8EEF7',
        border: '#B4C4E0',
        accentHover: '#243B64',
      },
      dark: {
        accent: '#355896',
        dot: '#6D96DE',
        text: '#9DBDFF',
        tint: '#1B273B',
        border: '#3E619B',
        accentHover: '#3B61A4',
      },
    },
  },
  it3180: {
    subjectId: 'it3180',
    courseCode: 'IT3180',
    nameVi: 'Nhập môn Công nghệ phần mềm',
    nameEn: 'Software Engineering',
    shortName: 'CNPM',
    accentLabel: 'Editorial Deep Teal',
    defaultDailyMinutes: 60,
    supportedQuestionTypes: ['single_choice', 'multiple_choice', 'true_false'],
    capabilities: {
      mathLatex: false,
      umlDiagrams: true,
      codeAnalysis: false,
      codeLanguages: [],
      hasShortAnswer: false,
      hasWrittenSelfCheck: false,
    },
    theme: {
      cssTokenPrefix: '--subject-it3180',
      light: {
        accent: '#1F5E5B',
        dot: '#1F5E5B',
        text: '#184C4A',
        tint: '#E5F1F0',
        border: '#ABD0CE',
        accentHover: '#174947',
      },
      dark: {
        accent: '#246864',
        dot: '#56BDB7',
        text: '#86D1CC',
        tint: '#182E2D',
        border: '#357773',
        accentHover: '#2B7874',
      },
    },
  },
  it3120: {
    subjectId: 'it3120',
    courseCode: 'IT3120',
    nameVi: 'Phân tích & Thiết kế Hệ thống',
    nameEn: 'Systems Analysis & Design',
    shortName: 'PTTKHT',
    accentLabel: 'Muted Plum-Slate',
    defaultDailyMinutes: 60,
    supportedQuestionTypes: ['single_choice', 'multiple_choice', 'true_false'],
    capabilities: {
      mathLatex: false,
      umlDiagrams: true,
      codeAnalysis: false,
      codeLanguages: [],
      hasShortAnswer: false,
      hasWrittenSelfCheck: false,
    },
    theme: {
      cssTokenPrefix: '--subject-it3120',
      light: {
        accent: '#643B69',
        dot: '#643B69',
        text: '#542F59',
        tint: '#F2EAF3',
        border: '#CFBAD2',
        accentHover: '#4F2E53',
      },
      dark: {
        accent: '#704376',
        dot: '#C08AC8',
        text: '#D7ACE0',
        tint: '#2C1F2F',
        border: '#7B5281',
        accentHover: '#7C4B82',
      },
    },
  },
  it3100: {
    subjectId: 'it3100',
    courseCode: 'IT3100',
    nameVi: 'Lập trình hướng đối tượng',
    nameEn: 'Object-Oriented Programming',
    shortName: 'OOP',
    accentLabel: 'Warm Terracotta',
    defaultDailyMinutes: 60,
    supportedQuestionTypes: [
      'single_choice',
      'multiple_choice',
      'true_false',
      'short_answer',
      'written_code',
    ],
    capabilities: {
      mathLatex: false,
      umlDiagrams: true,
      codeAnalysis: true,
      codeLanguages: ['java'],
      hasShortAnswer: true,
      hasWrittenSelfCheck: true,
    },
    theme: {
      cssTokenPrefix: '--subject-it3100',
      light: {
        accent: '#8A4322',
        dot: '#8A4322',
        text: '#6E3419',
        tint: '#F7ECE6',
        border: '#DFB9A6',
        accentHover: '#71351A',
      },
      dark: {
        accent: '#A8552E',
        dot: '#E09168',
        text: '#F2B494',
        tint: '#2F1F18',
        border: '#8C4E30',
        accentHover: '#BA6138',
      },
    },
    mockExamProfile: {
      isSimulatedConfig: true,
      labelVi: 'Đề thi thử mô phỏng IT3100 (45 TN + 2 Tự luận · 70 phút)',
      disclaimerVi:
        'Cấu hình mô phỏng tham khảo cấu trúc phổ biến của học phần IT3100 (40–45 câu trắc nghiệm + 1–2 câu tự luận/viết mã trong 60–70 phút). Cấu trúc đề chính thức có thể thay đổi theo học kỳ và giảng viên.',
      defaultMcqCount: 45,
      mcqRange: { min: 40, max: 45 },
      defaultWrittenCount: 2,
      writtenRange: { min: 1, max: 2 },
      defaultDurationMinutes: 70,
      durationRange: { min: 60, max: 70 },
    },
  },
};

const SUBJECT_ID_SET: ReadonlySet<string> = new Set(SUBJECT_IDS);
const LEGACY_V12_SUBJECT_SET: ReadonlySet<string> = new Set(LEGACY_V12_SUBJECT_IDS);

export function isSubjectId(value: unknown): value is SubjectId {
  return typeof value === 'string' && SUBJECT_ID_SET.has(value);
}

export function isLegacyV12SubjectId(value: unknown): value is LegacyV12SubjectId {
  return typeof value === 'string' && LEGACY_V12_SUBJECT_SET.has(value);
}

export function createSubjectRecord<T>(factory: (id: SubjectId) => T): Record<SubjectId, T> {
  const result = {} as Record<SubjectId, T>;
  for (const id of SUBJECT_IDS) {
    result[id] = factory(id);
  }
  return result;
}

export function createDefaultExamDates(): Record<SubjectId, string | null> {
  return createSubjectRecord(() => null);
}

export function createDefaultDailyMinutes(): Record<SubjectId, number> {
  return createSubjectRecord((id) => SUBJECT_REGISTRY[id].defaultDailyMinutes);
}

export function normalizeExamDates(
  raw?: Partial<Record<string, string | null>> | null,
): Record<SubjectId, string | null> {
  return createSubjectRecord((id) => {
    const val = raw?.[id];
    return typeof val === 'string' ? val : null;
  });
}

export function normalizeDailyMinutes(
  raw?: Partial<Record<string, number>> | null,
): Record<SubjectId, number> {
  return createSubjectRecord((id) => {
    const val = raw?.[id];
    return typeof val === 'number' && Number.isInteger(val) && val >= 10 && val <= 720
      ? val
      : SUBJECT_REGISTRY[id].defaultDailyMinutes;
  });
}

export function formatSubjectCodeList(separator = ', '): string {
  return SUBJECT_IDS.map((id) => SUBJECT_REGISTRY[id].courseCode).join(separator);
}
