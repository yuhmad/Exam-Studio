import type { SubjectId, VerificationStatus } from '@/core/types';

/** Unified daily study time bounds shared across AppContext, Roadmap, and Settings. */
export const STUDY_MINUTES_MIN = 10;
export const STUDY_MINUTES_MAX = 720;
export const STUDY_MINUTES_PRESETS = [30, 60, 90, 120, 180] as const;

const SUBJECT_PREFIX_PATTERNS: Readonly<Record<SubjectId, RegExp>> = {
  it3190: /^\s*IT3190\s*(?:—|–|-|:|·)\s*/i,
  it3180: /^\s*IT3180\s*(?:—|–|-|:|·)\s*/i,
  it3120: /^\s*IT3120\s*(?:—|–|-|:|·)\s*/i,
};

/**
 * Strips redundant subject-code prefixes such as "IT3190 — " when already rendered
 * inside that subject's scoped workspace.
 */
export function stripSubjectPrefix(title: string, subjectId?: SubjectId | null): string {
  if (!title || !subjectId) return title;
  const pattern = SUBJECT_PREFIX_PATTERNS[subjectId];
  const stripped = title.replace(pattern, '').trim();
  return stripped.length > 0 ? stripped : title;
}

/**
 * Removes internal QA/audit markers (verification scripts, short hex hashes, MD5
 * deduplication notes, raw schema field backticks) from default student-facing text
 * without modifying source pack records.
 */
export function sanitizeStudentText(raw: string): string {
  if (!raw) return '';
  let text = raw;

  // Remove parenthetical references to internal verification scripts.
  text = text.replace(
    /\s*\([^)]*(?:math-verification\.py|scriptVerified\s*=\s*(?:true|false)|verify[_-]?script)[^)]*\)/gi,
    '',
  );
  // Remove standalone inline verification-script annotations / lines.
  text = text.replace(
    /(?:^|\s|\[)(?:Nguồn kiểm chứng:\s*)?`?math-verification\.py`?[^\n.;]*(?:scriptVerified\s*=\s*(?:true|false))?\]?\.?/gi,
    '',
  );
  text = text.replace(/\bscriptVerified\s*=\s*(?:true|false)\b/gi, '');

  // Remove internal hex IDs like (#8d15ad), (#f03cfa), or standalone Q4 #4d49c0 hash tokens.
  text = text.replace(/\s*\(\s*#[0-9a-f]{5,8}\s*\)/gi, '');
  text = text.replace(/\s+#[0-9a-f]{6,8}\b/gi, '');

  // Remove MD5/SHA duplicate audit notes inside parentheses or trailing clauses.
  text = text.replace(
    /\s*\([^)]*(?:trùng byte\s*MD5|MD5|SHA-256|originalExamRefs)[^)]*\)/gi,
    '',
  );
  text = text.replace(/`originalExamRefs`/g, 'thứ tự đề gốc');
  text = text.replace(/\boriginalExamRefs\b/g, 'thứ tự đề gốc');

  // Remove stray spacing left behind before punctuation while keeping newlines intact.
  text = text
    .replace(/[ \t]{2,}/g, ' ')
    .replace(/ +([,.;:!?])/g, '$1')
    .replace(/\(\s*\)/g, '')
    .replace(/\[\s*\]/g, '')
    .replace(/\n{3,}/g, '\n\n')
    .trim();

  return text;
}

/**
 * Plain-Vietnamese notices displayed before a student relies on an answer whose
 * verification status is not officially confirmed.
 */
export const UNCERTAIN_VERIFICATION_COPY: Readonly<
  Record<Exclude<VerificationStatus, 'VERIFIED'>, { readonly label: string; readonly summary: string }>
> = {
  PROVISIONAL: {
    label: 'Đáp án tạm thời',
    summary: 'Đáp án tham khảo từ tài liệu học tập hoặc lời giải độc lập, chưa có đáp án chính thức.',
  },
  CONFLICTING: {
    label: 'Nguồn mâu thuẫn',
    summary: 'Các nguồn tài liệu đưa ra đáp án khác nhau. Câu này không bị trừ điểm tự động.',
  },
  UNVERIFIED: {
    label: 'Chưa xác minh',
    summary: 'Câu này chưa có đáp án xác nhận nên không bị chấm trừ điểm tự động.',
  },
};

/**
 * Canonical Vietnamese labels matching StatusBadge / VerificationBadge across all pages.
 */
export const VERIFICATION_LABELS: Readonly<Record<VerificationStatus, string>> = {
  VERIFIED: 'Đã xác minh',
  PROVISIONAL: 'Tạm thời',
  CONFLICTING: 'Nguồn mâu thuẫn',
  UNVERIFIED: 'Chưa xác minh',
};
