import {
  SUBJECT_IDS,
  SUBJECT_REGISTRY,
  createSubjectRecord,
  type SubjectId,
} from '@shared/subjects';
import type { VerificationStatus } from '@/core/types';

/** Unified daily study time bounds shared across AppContext, Roadmap, and Settings. */
export const STUDY_MINUTES_MIN = 10;
export const STUDY_MINUTES_MAX = 720;
export const STUDY_MINUTES_PRESETS = [30, 60, 90, 120, 180] as const;

const SUBJECT_PREFIX_PATTERNS: Readonly<Record<SubjectId, RegExp>> = createSubjectRecord(
  (id) => new RegExp(`^\\s*${SUBJECT_REGISTRY[id].courseCode}\\s*(?:—|–|-|:|·)\\s*`, 'i'),
);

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

const SUBJECT_ID_ALT = SUBJECT_IDS.join('|');
const INTERNAL_MAT_ID_RE = new RegExp(`\`?\\b(?:${SUBJECT_ID_ALT})-mat-\\d{3}\\b\`?`, 'gi');
const INTERNAL_QUESTION_ID_RE = new RegExp(`\`?\\b(?:${SUBJECT_ID_ALT})-q-[a-z0-9-]+\\b\`?`, 'gi');
const MAT_PAREN_RE = new RegExp(`\\s*\\(\\s*\`?\\b(?:${SUBJECT_ID_ALT})-mat-\\d{3}\\b\`?\\s*\\)`, 'gi');
const MAT_COMMA_CLOSE_RE = new RegExp(`,\\s*\`?\\b(?:${SUBJECT_ID_ALT})-mat-\\d{3}\\b\`?\\s*(?=[,)])`, 'gi');
const MAT_PAREN_LEAD_RE = new RegExp(
  `\\(\\s*\`?\\b(?:${SUBJECT_ID_ALT})-mat-\\d{3}\\b\`?(?:\\s*,\\s*|\\s+)(?=(?:tr\\.|trang|p\\.|câu|slide|bài|mục))`,
  'gi',
);
const MAT_COMMA_LEAD_RE = new RegExp(
  `,\\s*\`?\\b(?:${SUBJECT_ID_ALT})-mat-\\d{3}\\b\`?\\s+(?=(?:tr\\.|trang|p\\.|câu))`,
  'gi',
);
const MAT_NOUN_RE = new RegExp(
  `\\b(PDF\\s+gốc|bản\\s+PDF\\s+gốc|slide|tài\\s+liệu(?:\\s+gốc)?)\\s+\`?\\b(?:${SUBJECT_ID_ALT})-mat-\\d{3}\\b\`?`,
  'gi',
);
const Q_PAREN_RE = new RegExp(`\\s*\\(\\s*\`?\\b(?:${SUBJECT_ID_ALT})-q-[a-z0-9-]+\\b\`?\\s*\\)`, 'gi');
const Q_PAREN_LEAD_RE = new RegExp(`\\(\\s*\`?\\b(?:${SUBJECT_ID_ALT})-q-[a-z0-9-]+\\b\`?\\s*,\\s*`, 'gi');
const Q_COMMA_CLOSE_RE = new RegExp(`,\\s*\`?\\b(?:${SUBJECT_ID_ALT})-q-[a-z0-9-]+\\b\`?\\s*(?=[,)])`, 'gi');
const Q_NOUN_RE = new RegExp(`\\b(câu(?:\\s+hỏi)?)\\s+\`?\\b(?:${SUBJECT_ID_ALT})-q-[a-z0-9-]+\\b\`?`, 'gi');

function isEscapedAt(src: string, index: number): boolean {
  let backslashes = 0;
  let i = index - 1;
  while (i >= 0 && src[i] === '\\') {
    backslashes += 1;
    i -= 1;
  }
  return backslashes % 2 === 1;
}

/**
 * Masks fenced code blocks, `$$...$$`, and Pandoc-valid `$...$` spans so text
 * sanitation never alters mathematical formulas or verbatim multi-line code.
 */
function maskProtectedMathAndFences(input: string): { masked: string; slots: string[] } {
  const slots: string[] = [];
  const hold = (segment: string): string => {
    const idx = slots.length;
    slots.push(segment);
    return `\uE000ESPROT${idx}\uE001`;
  };

  let out = '';
  let i = 0;
  const n = input.length;
  while (i < n) {
    // Fenced code block (``` or ~~~) at start of string or line
    if (
      (i === 0 || input[i - 1] === '\n') &&
      (input.startsWith('```', i) || input.startsWith('~~~', i))
    ) {
      const ch = input[i]!;
      let len = 0;
      while (input[i + len] === ch) len += 1;
      const closeRe = new RegExp(`\\n[ \\t]*${ch}{${len},}[ \\t]*(?=\\n|$)`, 'g');
      closeRe.lastIndex = i + len;
      const m = closeRe.exec(input);
      if (m) {
        const end = m.index + m[0].length;
        out += hold(input.slice(i, end));
        i = end;
        continue;
      }
    }

    if (input[i] === '$' && !isEscapedAt(input, i)) {
      if (input[i + 1] === '$') {
        let close = input.indexOf('$$', i + 2);
        while (close !== -1 && isEscapedAt(input, close)) {
          close = input.indexOf('$$', close + 2);
        }
        if (close !== -1) {
          out += hold(input.slice(i, close + 2));
          i = close + 2;
          continue;
        }
      } else {
        const after = input[i + 1];
        if (after !== undefined && after !== '$' && !/\s/.test(after)) {
          let found = -1;
          for (let j = i + 1; j < n; j += 1) {
            if (input[j] === '\n' && input[j + 1] === '\n') break;
            if (input[j] === '$' && !isEscapedAt(input, j)) {
              if (input[j + 1] === '$') break;
              if (!/\s/.test(input[j - 1]!) && !(input[j + 1] && /[0-9]/.test(input[j + 1]!))) {
                found = j;
              }
              break;
            }
          }
          if (found !== -1) {
            out += hold(input.slice(i, found + 1));
            i = found + 1;
            continue;
          }
        }
      }
    }

    out += input[i]!;
    i += 1;
  }

  return { masked: out, slots };
}

/**
 * Removes internal QA/audit markers (verification scripts, short hex hashes, MD5
 * deduplication notes, raw schema field backticks, internal `it31xx-mat-###` /
 * `it31xx-q-*` identifiers, and literal PDF icon escapes) from default student-facing
 * text without modifying source pack records or mutating KaTeX math spans.
 */
export function sanitizeStudentText(raw: string): string {
  if (!raw) return '';
  const { masked, slots } = maskProtectedMathAndFences(raw);
  let text = masked;

  // Remove parenthetical references to internal verification scripts.
  text = text.replace(
    /\s*\([^)]*(?:math-verification\.py|verify_math[a-z0-9_-]*\.py|scriptVerified\s*=\s*(?:true|false)|verify[_-]?script)[^)]*\)/gi,
    '',
  );
  // Remove standalone inline verification-script annotations / lines.
  text = text.replace(
    /(?:^|\s|\[)(?:Nguồn kiểm chứng:\s*)?`?(?:math-verification|verify_math[a-z0-9_-]*)\.py`?[^\n.;]*(?:scriptVerified\s*=\s*(?:true|false))?\]?\.?/gi,
    '',
  );
  text = text.replace(/\bscriptVerified\s*=\s*(?:true|false)\b/gi, '');

  // Strip stray literal Unicode private-use glyph escapes (e.g. `(\uf116)`).
  text = text.replace(/\(\s*\\u[0-9a-f]{4}\s*,\s*/gi, '(');
  text = text.replace(/\s*\(\s*\\u[0-9a-f]{4}\s*\)/gi, '');
  text = text.replace(/\s*\\u[ef][0-9a-f]{3}\b/gi, '');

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

  // Remove internal material / question identifiers while preserving surrounding titles and page numbers.
  text = text.replace(MAT_PAREN_RE, '');
  text = text.replace(MAT_COMMA_CLOSE_RE, '');
  text = text.replace(MAT_PAREN_LEAD_RE, '(');
  text = text.replace(MAT_COMMA_LEAD_RE, ', ');
  text = text.replace(MAT_NOUN_RE, '$1');
  text = text.replace(INTERNAL_MAT_ID_RE, 'tài liệu gốc');

  text = text.replace(Q_PAREN_RE, '');
  text = text.replace(Q_PAREN_LEAD_RE, '(');
  text = text.replace(Q_COMMA_CLOSE_RE, '');
  text = text.replace(Q_NOUN_RE, '$1 liên quan');
  text = text.replace(INTERNAL_QUESTION_ID_RE, 'câu liên quan');

  // Remove stray spacing/punctuation artifacts left behind while keeping newlines intact.
  text = text
    .replace(/[ \t]{2,}/g, ' ')
    .replace(/\(\s*[,;:]\s*/g, '(')
    .replace(/\s*[,;:]\s*\)/g, ')')
    .replace(/,\s*,+/g, ',')
    .replace(/ +([,.;:!?])/g, '$1')
    .replace(/\(\s*\)/g, '')
    .replace(/\[\s*\]/g, '')
    .replace(/\n{3,}/g, '\n\n')
    .trim();

  if (slots.length > 0) {
    text = text.replace(/\uE000ESPROT(\d+)\uE001/g, (_, idx) => slots[Number(idx)] ?? '');
  }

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
    label: 'Đáp án tham khảo',
    summary: 'Đáp án tham khảo từ tài liệu học tập hoặc lời giải độc lập, chưa có đáp án chính thức.',
  },
  CONFLICTING: {
    label: 'Đáp án còn mâu thuẫn',
    summary: 'Các nguồn tài liệu đưa ra đáp án khác nhau. Câu này không bị trừ điểm tự động.',
  },
  UNVERIFIED: {
    label: 'Chưa đủ dữ kiện',
    summary: 'Câu này chưa đủ dữ kiện hoặc chưa có đáp án xác nhận nên không bị chấm trừ điểm tự động.',
  },
};

/**
 * Canonical Vietnamese labels matching StatusBadge / VerificationBadge across all pages.
 */
export const VERIFICATION_LABELS: Readonly<Record<VerificationStatus, string>> = {
  VERIFIED: 'Đã xác minh',
  PROVISIONAL: 'Đáp án tham khảo',
  CONFLICTING: 'Đáp án còn mâu thuẫn',
  UNVERIFIED: 'Chưa đủ dữ kiện',
};
