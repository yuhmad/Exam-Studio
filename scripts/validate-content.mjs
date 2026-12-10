#!/usr/bin/env node
/**
 * Exam Studio v1.0.0 — Subject Pack Content Integrity Validator
 *
 * Pure Node ESM (zero external dependencies). Validates subject pack shards
 * under `public/packs/<subjectId>/` against `src/core/schemas/content.schema.ts`
 * invariants, cross-shard references, anti-contamination rules, disk figures,
 * manifest counts, and lightweight PII / secret hygiene.
 *
 * Usage:
 *   node scripts/validate-content.mjs
 *   node scripts/validate-content.mjs --subject it3190
 *   node scripts/validate-content.mjs --subject it3190,it3180 --json
 *   node scripts/validate-content.mjs --allow-partial
 *   node scripts/validate-content.mjs --packs-dir public/packs --public-dir public
 */

import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const ALL_REGISTERED_SUBJECTS = ['it3190', 'it3180', 'it3120', 'it3100'];
const BASELINE_REQUIRED_SUBJECTS = ['it3190', 'it3180', 'it3120'];
const DEFAULT_SUBJECTS = ALL_REGISTERED_SUBJECTS;
const VALID_SCHEMA_VERSIONS = new Set(['1.0.0', '1.1.0']);
const REQUIRED_SHARDS = [
  'manifest.json',
  'chapters.json',
  'lessons.json',
  'questions.json',
  'exams.json',
  'cheatsheets.json',
  'flashcards.json',
  'materials.json',
  'contexts.json',
];

const STABLE_ID_REGEX = /^[a-z0-9][a-z0-9-]*$/;
const OPTION_LABEL_REGEX = /^[A-Z]$/;
const SHA256_HEX_REGEX = /^[a-f0-9]{64}$/;

const VALID_SUBJECT_IDS = new Set(ALL_REGISTERED_SUBJECTS);
const VALID_QUESTION_TYPES = new Set([
  'single_choice',
  'multiple_choice',
  'true_false',
  'short_answer',
  'written_code',
]);
const VALID_SHORT_ANSWER_POLICIES = new Set([
  'EXACT',
  'TRIM_ONLY',
  'JAVA_OUTPUT',
  'JAVA_IDENTIFIER',
  'WHITESPACE_COLLAPSE',
  'CASE_INSENSITIVE',
  'NUMERIC',
  'NUMERIC_TOLERANCE',
]);
const VALID_SOURCE_TYPES = new Set([
  'ORIGINAL_FINAL_EXAM',
  'ORIGINAL_QUIZ',
  'ORIGINAL_OTHER_SOURCE',
  'ADAPTED_SOURCE',
  'GENERATED_PRACTICE',
]);
const VALID_VERIFICATION_STATUSES = new Set([
  'VERIFIED',
  'PROVISIONAL',
  'CONFLICTING',
  'UNVERIFIED',
]);
const VALID_ANSWER_BASES = new Set([
  'OFFICIAL_KEY',
  'LECTURER_SLIDE_PROOF',
  'TEXTBOOK_OR_MATH_PROOF',
  'EMBEDDED_LMS_KEY',
  'COMMUNITY_OR_STUDENT_KEY',
  'INDEPENDENT_SOLVE',
  'CONFLICTING_SOURCES',
  'NO_KEY_AVAILABLE',
]);
const FORBIDDEN_VERIFIED_BASES = new Set(['NO_KEY_AVAILABLE', 'CONFLICTING_SOURCES']);
const VALID_DIFFICULTIES = new Set(['FOUNDATION', 'STANDARD', 'ADVANCED', 'UNCLASSIFIED']);
const VALID_EVIDENCE_TYPES = new Set([
  'EXAM_PAPER',
  'ANSWER_KEY',
  'SLIDE',
  'QUIZ',
  'SUMMARY',
  'DIAGRAM',
  'COMPUTATION',
]);
const VALID_FIGURE_KINDS = new Set([
  'ORIGINAL_CROP',
  'UML_DIAGRAM',
  'CHART',
  'TABLE_IMAGE',
  'ILLUSTRATION',
]);
const VALID_EXAM_COMPLETENESS = new Set(['COMPLETE', 'PARTIAL', 'EXCERPT']);
const VALID_EXAM_KEY_STATUSES = new Set([
  'COMPLETE_OFFICIAL',
  'PARTIAL_KEY',
  'COMMUNITY_KEY',
  'NO_KEY',
  'MIXED',
]);
const VALID_EXAM_SOURCE_TYPES = new Set([
  'ORIGINAL_FINAL_EXAM',
  'SAMPLE_EXAM',
  'ORIGINAL_QUIZ',
]);
const VALID_PUBLICATION_STATUSES = new Set([
  'APPROVED_PUBLIC',
  'APPROVED_OPEN_LICENSE',
  'PENDING_OWNER_REVIEW',
  'HOLD_PRIVACY',
  'REDACTION_REQUIRED',
  'DUPLICATE_ALIAS',
  'LOCAL_ONLY',
]);
const VALID_PII_STATUSES = new Set([
  'CLEAN',
  'REDACTED_VERIFIED',
  'NEEDS_MANUAL_REVIEW',
  'REDACTION_REQUIRED',
]);
const VALID_FLASHCARD_KINDS = new Set([
  'FORMULA',
  'CONCEPT',
  'TERM',
  'CONFUSABLE',
  'DIAGRAM',
]);

// Allowlisted placeholder / textbook email domains for lightweight PII scanning
const SAFE_EMAIL_DOMAINS = new Set([
  'example.com',
  'example.org',
  'example.net',
  'example.edu',
  'test.com',
  'test.org',
  'localhost',
  'domain.com',
  'sample.com',
  'company.com',
  'acme.com',
  'foo.com',
  'bar.com',
  'abc.com',
  'xyz.com',
  'university.edu',
  'placeholder.com',
  'invalid',
]);
const SAFE_EMAIL_LOCALS = new Set([
  'user',
  'alice',
  'bob',
  'charlie',
  'john',
  'jane',
  'john.doe',
  'jane.doe',
  'student',
  'admin',
  'demo',
  'test',
  'noreply',
  'no-reply',
  'someone',
  'name',
  'email',
]);

const EMAIL_REGEX = /\b[A-Za-z0-9._%+-]{1,64}@([A-Za-z0-9-]+\.)+[A-Za-z]{2,24}\b/g;
// 3+ consecutive 8-digit HUST-style student IDs (20xxxxxx) separated by common delimiters
const STUDENT_ID_RUN_REGEX =
  /(?<!\d)(20[0-2]\d{5})(?:[\s,;|/\-\n\r\t]+(20[0-2]\d{5})){2,}(?!\d)/g;
// Single non-YYYYMMDD 8-digit HUST-style student ID (2000xxxx–2026xxxx)
const SINGLE_MSSV_REGEX = /(?<!\d)(20(?:0\d|1\d|2[0-6])\d{4})(?!\d)/g;
// Vietnamese mobile/subscriber phone numbers (03x/05x/07x/08x/09x or +84 prefix)
const VN_PHONE_REGEX =
  /(?<!\d)(?:\+?84|0)(?:3[2-9]|5[25689]|7[06-9]|8[1-9]|9\d)(?:[\s.-]?\d){7}(?!\d)/g;
// StuDocu downloader watermark token or Moodle attempt/sesskey URL parameters
const LMS_WATERMARK_TOKEN_REGEX =
  /\blOMoARcPSD\b|[?&]attempt=\d{4,}&cmid=\d+|[?&]sesskey=[A-Za-z0-9]{6,}/gi;
// Local filesystem paths or raw source directory leaks (exempt `materials.json*.relativePath`)
const LOCAL_PATH_LEAK_REGEX =
  /(?:\/Users\/|\/home\/[a-z0-9_-]+\/|[A-Za-z]:\\Users\\|(?:CNPM IT3180|ML&DM IT3190|PTTKHT IT3120|OOP IT3100)\/)/g;

// Known LaTeX math commands checked outside `$...$`, `$$...$$`, and fenced/inline code spans
const RAW_LATEX_CMD_REGEX =
  /\\(?:operatorname|mathcal|mathbb|mathrm|mathbf|mathit|mathsf|mathtt|boldsymbol|bm|text|textbf|textit|texttt|frac|dfrac|tfrac|sqrt|sum|prod|int|iint|oint|lim|argmin|argmax|log|ln|exp|sin|cos|tan|sinh|cosh|tanh|ge|geq|le|leq|ne|neq|approx|equiv|sim|simeq|cong|propto|in|notin|subset|subseteq|supset|supseteq|cup|cap|setminus|emptyset|varnothing|forall|exists|neg|lnot|land|lor|wedge|vee|implies|iff|rightarrow|leftarrow|leftrightarrow|Rightarrow|Leftarrow|Leftrightarrow|longrightarrow|alpha|beta|gamma|delta|epsilon|varepsilon|zeta|eta|theta|vartheta|iota|kappa|lambda|mu|nu|xi|pi|rho|sigma|tau|upsilon|phi|varphi|chi|psi|omega|Gamma|Delta|Theta|Lambda|Xi|Pi|Sigma|Upsilon|Phi|Psi|Omega|hat|widehat|bar|overline|tilde|widetilde|vec|left|right|mid|langle|rangle|cdot|cdots|ldots|times|div|pm|mp|oplus|otimes|nabla|partial|infty|quad|qquad|binom|underbrace|overbrace)(?![A-Za-z])|\\\|/;
const INLINE_CODE_PURE_LATEX_REGEX =
  /`\\(?:ge|geq|le|leq|ne|neq|approx|equiv|in|notin|subset|subseteq|frac|sqrt|sum|prod|operatorname|mathcal|mathbb|alpha|beta|gamma|lambda|theta|sigma|Omega|Delta|times|cdot|pm|infty|to|rightarrow|Rightarrow)\b[^`\n]*`/g;
const LITERAL_PUA_ESCAPE_REGEX = /\\u[ef][0-9a-f]{3}\b/i;
function hasDisallowedControlChar(str) {
  for (let i = 0; i < str.length; i += 1) {
    const code = str.charCodeAt(i);
    if (code <= 0x08 || code === 0x0b || code === 0x0c || (code >= 0x0e && code <= 0x1f)) {
      return true;
    }
  }
  return false;
}
const UML_NON_MATH_DEF_SYMBOL_REGEX =
  /<<|>>|«|»|[─━│┃┌┐└┘├┤┬┴┼═║▷◁▶◀◇◆▬●○→←↔⇒⇐]|-\s+-|^[+\-#~]\s+\S|^:[\p{L}]|`|\bevent\b.*\[.*\].*\//u;
const UNESCAPED_MATH_SET_BRACE_REGEX = /(?<![\\_^A-Za-z])\{/;

function isPlausibleYyyymmdd(digits) {
  const mm = Number.parseInt(digits.slice(4, 6), 10);
  const dd = Number.parseInt(digits.slice(6, 8), 10);
  return mm >= 1 && mm <= 12 && dd >= 1 && dd <= 31;
}

function isEscapedChar(src, idx) {
  let bs = 0;
  for (let i = idx - 1; i >= 0 && src[i] === '\\'; i -= 1) bs += 1;
  return bs % 2 === 1;
}

/**
 * Strips fenced code blocks, inline backtick spans, `$$...$$`, and Pandoc-valid
 * `$...$` inline math spans while counting unbalanced non-currency / non-shell `$`.
 */
function stripCodeAndMathForLint(raw) {
  const lines = raw.replace(/\r\n?/g, '\n').split('\n');
  const kept = [];
  let inFence = false;
  let fenceChar = '';
  let fenceLen = 0;
  for (const line of lines) {
    const trimmed = line.trim();
    if (!inFence) {
      const m = /^(`{3,}|~{3,})/.exec(trimmed);
      if (m) {
        inFence = true;
        fenceChar = m[1][0];
        fenceLen = m[1].length;
        kept.push('');
        continue;
      }
      kept.push(line);
    } else {
      if (trimmed.length >= fenceLen && [...trimmed].every((c) => c === fenceChar)) {
        inFence = false;
      }
      kept.push('');
    }
  }
  const s = kept.join('\n');
  let out = '';
  let unbalancedDollar = 0;
  let unbalancedDoubleDollar = 0;
  let i = 0;
  while (i < s.length) {
    const ch = s[i];
    if (ch === '`') {
      let ticks = 1;
      while (s[i + ticks] === '`') ticks += 1;
      const fence = '`'.repeat(ticks);
      const close = s.indexOf(fence, i + ticks);
      if (close !== -1) {
        out += ' ';
        i = close + ticks;
        continue;
      }
    }
    if (ch === '\\' && i + 1 < s.length && s[i + 1] === '$') {
      out += ' ';
      i += 2;
      continue;
    }
    if (ch === '$') {
      if (s[i + 1] === '$') {
        let close = s.indexOf('$$', i + 2);
        while (close !== -1 && isEscapedChar(s, close)) {
          close = s.indexOf('$$', close + 2);
        }
        if (close !== -1) {
          out += ' ';
          i = close + 2;
          continue;
        }
        unbalancedDoubleDollar += 1;
        out += '$';
        i += 2;
        continue;
      }
      const after = s[i + 1];
      if (after !== undefined && after !== '$' && !/\s/.test(after)) {
        let found = -1;
        for (let j = i + 1; j < s.length; j += 1) {
          if (s[j] === '\n' && s[j + 1] === '\n') break;
          if (s[j] === '$' && !isEscapedChar(s, j)) {
            if (s[j + 1] === '$') break;
            if (!/\s/.test(s[j - 1]) && !(s[j + 1] && /[0-9]/.test(s[j + 1]))) {
              found = j;
            }
            break;
          }
        }
        if (found !== -1) {
          out += ' ';
          i = found + 1;
          continue;
        }
        // Ignore currency values like `$10`, `$50k`
        if (!/[0-9]/.test(after)) {
          unbalancedDollar += 1;
        }
      }
      // Note: `$ ` followed by whitespace (e.g. shell prompts `$ git status`) is intentionally exempt.
    }
    out += ch;
    i += 1;
  }
  return { outside: out, unbalancedDollar, unbalancedDoubleDollar };
}

function scanStringForMathHygiene(value, loc, subjectId, addError) {
  if (typeof value !== 'string' || value.length === 0) return;
  if (loc.startsWith('materials.json') || loc.startsWith('manifest.json')) return;

  if (hasDisallowedControlChar(value)) {
    addError(
      subjectId,
      'MATH_CONTROL_CHAR',
      loc,
      'Control character detected (possible unescaped single-backslash LaTeX command such as \\frac or \\beta).',
    );
    return;
  }

  if (LITERAL_PUA_ESCAPE_REGEX.test(value)) {
    addError(
      subjectId,
      'LITERAL_GLYPH_ESCAPE',
      loc,
      'Literal private-use Unicode escape (e.g. \\uf116) detected in pack text; replace with readable Vietnamese.',
    );
  }

  // Structured display equation field (wrapped via wrapDisplayLatex)
  if (loc.endsWith('.latex')) {
    return;
  }

  // Structured formula variable symbol (wrapped via wrapMathSymbol(..., 'formula-variable'))
  if (/\.formulas\[\d+\]\.variables\[\d+\]\.symbol$/.test(loc)) {
    if (UML_NON_MATH_DEF_SYMBOL_REGEX.test(value)) {
      addError(
        subjectId,
        'NON_MATH_FORMULA_SYMBOL',
        loc,
        `Formula variable symbol "${value.slice(0, 60)}" contains non-math UML/code markers.`,
      );
    }
    if (UNESCAPED_MATH_SET_BRACE_REGEX.test(value)) {
      addError(
        subjectId,
        'UNESCAPED_SYMBOL_BRACE',
        loc,
        `Formula variable symbol "${value.slice(0, 60)}" contains unescaped "{" (use "\\{" for literal set braces).`,
      );
    }
    return;
  }

  // Structured definition symbol (IT3120 UML notations are preserved verbatim by design)
  if (/\.definitions\[\d+\]\.symbol$/.test(loc)) {
    if (!UML_NON_MATH_DEF_SYMBOL_REGEX.test(value)) {
      const withoutText = value.replace(/\\(?:text|textbf|textit|mathrm|operatorname|mathbf)\{[^{}]*\}/g, '');
      if (!/[À-ỹĐđ]/u.test(withoutText) && UNESCAPED_MATH_SET_BRACE_REGEX.test(value)) {
        addError(
          subjectId,
          'UNESCAPED_SYMBOL_BRACE',
          loc,
          `Math definition symbol "${value.slice(0, 60)}" contains unescaped "{" (use "\\{" for literal set braces).`,
        );
      }
    }
    return;
  }

  const { outside, unbalancedDollar, unbalancedDoubleDollar } = stripCodeAndMathForLint(value);
  if (unbalancedDollar > 0 || unbalancedDoubleDollar > 0) {
    addError(
      subjectId,
      'UNBALANCED_MATH_DELIMITER',
      loc,
      `Unbalanced math delimiter detected ($=${unbalancedDollar}, $$=${unbalancedDoubleDollar}).`,
    );
  }

  const rawCmdMatch = RAW_LATEX_CMD_REGEX.exec(outside);
  if (rawCmdMatch) {
    addError(
      subjectId,
      'RAW_LATEX_OUTSIDE_MATH',
      loc,
      `Raw LaTeX command "${rawCmdMatch[0]}" appears outside $...$ / $$...$$ delimiters.`,
    );
  }

  if (!loc.endsWith('.verificationNotes') && !loc.endsWith('.quote')) {
    INLINE_CODE_PURE_LATEX_REGEX.lastIndex = 0;
    const codeLatexMatch = INLINE_CODE_PURE_LATEX_REGEX.exec(value);
    if (codeLatexMatch) {
      addError(
        subjectId,
        'LATEX_WRAPPED_IN_BACKTICKS',
        loc,
        `LaTeX snippet ${codeLatexMatch[0]} is wrapped in inline code backticks instead of $...$.`,
      );
    }
  }
}

const SECRET_PATTERNS = [
  { name: 'github-classic-token', regex: /\bgh[pousr]_[A-Za-z0-9]{30,}\b/g },
  { name: 'github-pat', regex: /\bgithub_pat_[A-Za-z0-9_]{30,}\b/g },
  { name: 'aws-access-key', regex: /\bAKIA[0-9A-Z]{16}\b/g },
  { name: 'google-api-key', regex: /\bAIza[0-9A-Za-z\-_]{35}\b/g },
  { name: 'slack-token', regex: /\bxox[baprs]-[0-9A-Za-z-]{10,}\b/g },
  { name: 'openai-sk-key', regex: /\bsk-(?:proj-)?[A-Za-z0-9]{20,}\b/g },
  { name: 'cloudflare-token-prefix', regex: /\bcfut_[A-Za-z0-9_-]{20,}\b/g },
  {
    name: 'private-key-block',
    regex: /-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----/g,
  },
  {
    name: 'bearer-jwt',
    regex: /\bBearer\s+eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/g,
  },
];

function printHelp() {
  console.log(`Exam Studio — Content Pack Validator (zero-dependency Node ESM)

Usage:
  node scripts/validate-content.mjs [options]

Options:
  --subject <id[,id...]>   Validate only specified subject(s) (it3190, it3180, it3120).
                           Can be passed multiple times.
  --allow-partial          Gracefully skip missing subject pack directories instead of failing.
  --packs-dir <path>       Root directory for subject packs (default: public/packs).
  --public-dir <path>      Root directory for public static assets (default: public).
  --json                   Print machine-readable JSON report to stdout.
  --max-errors <n>         Max error/warning lines printed in text mode (default: 200).
  -h, --help               Show this help message.
`);
}

function parseArgs(argv) {
  const opts = {
    subjects: [],
    allowPartial: false,
    packsDir: 'public/packs',
    publicDir: 'public',
    json: false,
    maxErrors: 200,
    help: false,
  };

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '-h' || arg === '--help') {
      opts.help = true;
    } else if (arg === '--allow-partial') {
      opts.allowPartial = true;
    } else if (arg === '--json') {
      opts.json = true;
    } else if (arg === '--subject') {
      const val = argv[++i];
      if (!val) throw new Error('Missing value for --subject');
      for (const s of val.split(',')) {
        const trimmed = s.trim().toLowerCase();
        if (trimmed) opts.subjects.push(trimmed);
      }
    } else if (arg.startsWith('--subject=')) {
      const val = arg.slice('--subject='.length);
      for (const s of val.split(',')) {
        const trimmed = s.trim().toLowerCase();
        if (trimmed) opts.subjects.push(trimmed);
      }
    } else if (arg === '--packs-dir') {
      const val = argv[++i];
      if (!val) throw new Error('Missing value for --packs-dir');
      opts.packsDir = val;
    } else if (arg.startsWith('--packs-dir=')) {
      opts.packsDir = arg.slice('--packs-dir='.length);
    } else if (arg === '--public-dir') {
      const val = argv[++i];
      if (!val) throw new Error('Missing value for --public-dir');
      opts.publicDir = val;
    } else if (arg.startsWith('--public-dir=')) {
      opts.publicDir = arg.slice('--public-dir='.length);
    } else if (arg === '--max-errors') {
      const val = Number.parseInt(argv[++i] ?? '', 10);
      if (!Number.isInteger(val) || val < 1) throw new Error('Invalid integer for --max-errors');
      opts.maxErrors = val;
    } else if (arg.startsWith('--max-errors=')) {
      const val = Number.parseInt(arg.slice('--max-errors='.length), 10);
      if (!Number.isInteger(val) || val < 1) throw new Error('Invalid integer for --max-errors');
      opts.maxErrors = val;
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }

  if (opts.subjects.length === 0) {
    opts.subjects = ALL_REGISTERED_SUBJECTS.filter(
      (sid) =>
        BASELINE_REQUIRED_SUBJECTS.includes(sid) ||
        fs.existsSync(path.join(opts.packsDir, sid)),
    );
  } else {
    opts.subjects = [...new Set(opts.subjects)];
  }
  return opts;
}

function isPlainObject(v) {
  return v !== null && typeof v === 'object' && !Array.isArray(v);
}

function isNonEmptyString(v) {
  return typeof v === 'string' && v.trim().length > 0;
}

function isStableId(v) {
  return typeof v === 'string' && v.length >= 1 && v.length <= 120 && STABLE_ID_REGEX.test(v);
}

function isPosInt(v) {
  return typeof v === 'number' && Number.isInteger(v) && v >= 1;
}

function isNonNegInt(v) {
  return typeof v === 'number' && Number.isInteger(v) && v >= 0;
}

function redactPreview(str) {
  if (str.length <= 8) return '[REDACTED]';
  return `${str.slice(0, 3)}***${str.slice(-2)} (len=${str.length})`;
}

function scanStringForPiiAndSecrets(value, loc, subjectId, addError, addWarning) {
  if (typeof value !== 'string' || value.length < 6) return;

  // Emails
  EMAIL_REGEX.lastIndex = 0;
  let match;
  while ((match = EMAIL_REGEX.exec(value)) !== null) {
    const email = match[0];
    const atIdx = email.indexOf('@');
    const local = email.slice(0, atIdx).toLowerCase();
    const domain = email.slice(atIdx + 1).toLowerCase();
    if (SAFE_EMAIL_DOMAINS.has(domain)) continue;
    if (SAFE_EMAIL_LOCALS.has(local) && (domain.endsWith('.edu') || domain.endsWith('.example'))) {
      continue;
    }
    addError(
      subjectId,
      'PII_EMAIL',
      loc,
      `Possible raw email address detected (${redactPreview(email)}); redact or replace with @example.com.`,
    );
  }

  // Consecutive 8-digit 20xxxxxx student IDs (>= 3)
  STUDENT_ID_RUN_REGEX.lastIndex = 0;
  if (STUDENT_ID_RUN_REGEX.test(value)) {
    addError(
      subjectId,
      'PII_STUDENT_ID_LIST',
      loc,
      'Sequence of >=3 consecutive 8-digit 20xxxxxx numbers (possible student ID list) detected.',
    );
  }

  // Standalone non-date 8-digit HUST student ID (2000xxxx–2026xxxx)
  SINGLE_MSSV_REGEX.lastIndex = 0;
  while ((match = SINGLE_MSSV_REGEX.exec(value)) !== null) {
    if (isPlausibleYyyymmdd(match[1])) continue;
    addError(
      subjectId,
      'PII_STUDENT_ID',
      loc,
      `Possible 8-digit student ID detected (${redactPreview(match[1])}); verify and redact if personal data.`,
    );
  }

  // Vietnamese phone numbers
  VN_PHONE_REGEX.lastIndex = 0;
  if ((match = VN_PHONE_REGEX.exec(value)) !== null) {
    addError(
      subjectId,
      'PII_PHONE_VN',
      loc,
      `Possible Vietnamese phone number detected (${redactPreview(match[0])}); redact or use fictional range.`,
    );
  }

  // StuDocu downloader watermark token or Moodle attempt/sesskey parameter
  LMS_WATERMARK_TOKEN_REGEX.lastIndex = 0;
  if ((match = LMS_WATERMARK_TOKEN_REGEX.exec(value)) !== null) {
    addError(
      subjectId,
      'PII_LMS_TOKEN',
      loc,
      `Possible LMS attempt/watermark token detected (${redactPreview(match[0])}); remove before publishing.`,
    );
  }

  // Local filesystem paths or raw source directory names (exempt materials.json relativePath inventory field)
  if (!(loc.startsWith('materials.json') && loc.endsWith('.relativePath'))) {
    LOCAL_PATH_LEAK_REGEX.lastIndex = 0;
    if ((match = LOCAL_PATH_LEAK_REGEX.exec(value)) !== null) {
      addError(
        subjectId,
        'LOCAL_PATH_LEAK',
        loc,
        `Local filesystem or raw source folder path reference ("${match[0]}") detected in published pack content.`,
      );
    }
  }

  // API keys / tokens / private keys
  for (const pat of SECRET_PATTERNS) {
    pat.regex.lastIndex = 0;
    const secretMatch = pat.regex.exec(value);
    if (secretMatch) {
      addError(
        subjectId,
        'SECRET_TOKEN',
        loc,
        `Possible secret/credential pattern (${pat.name}: ${redactPreview(secretMatch[0])}) detected.`,
      );
    }
  }

  // Subtle warning if someone accidentally embeds suspicious LMS sesskey/token query params
  if (/[?&](?:token|sesskey|access_token|api_key)=[A-Za-z0-9._-]{12,}/i.test(value)) {
    addWarning(
      subjectId,
      'SENSITIVE_URL_PARAM',
      loc,
      'URL appears to carry a token/sesskey query parameter; verify it is redacted.',
    );
  }
}

function walkStrings(node, pathPrefix, subjectId, addError, addWarning) {
  if (typeof node === 'string') {
    scanStringForPiiAndSecrets(node, pathPrefix, subjectId, addError, addWarning);
    scanStringForMathHygiene(node, pathPrefix, subjectId, addError);
    return;
  }
  if (Array.isArray(node)) {
    for (let i = 0; i < node.length; i += 1) {
      walkStrings(node[i], `${pathPrefix}[${i}]`, subjectId, addError, addWarning);
    }
    return;
  }
  if (isPlainObject(node)) {
    for (const [key, val] of Object.entries(node)) {
      if (key === 'sha256') continue;
      walkStrings(val, `${pathPrefix}.${key}`, subjectId, addError, addWarning);
    }
  }
}

function padRight(str, width) {
  const s = String(str);
  return s.length >= width ? s : s + ' '.repeat(width - s.length);
}

function padLeft(str, width) {
  const s = String(str);
  return s.length >= width ? s : ' '.repeat(width - s.length) + s;
}

function formatTable(headers, rows, alignments) {
  const widths = headers.map((h, idx) =>
    Math.max(h.length, ...rows.map((r) => String(r[idx] ?? '').length)),
  );
  const renderRow = (cells) =>
    '| ' +
    cells
      .map((cell, idx) =>
        alignments[idx] === 'right' ? padLeft(cell, widths[idx]) : padRight(cell, widths[idx]),
      )
      .join(' | ') +
    ' |';
  const sep =
    '|-' +
    widths.map((w, idx) => (alignments[idx] === 'right' ? '-'.repeat(w - 1) + ':' : '-'.repeat(w))).join('-|-') +
    '-|';
  return [renderRow(headers), sep, ...rows.map(renderRow)].join('\n');
}

function main() {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (err) {
    console.error(`Error: ${err.message}`);
    process.exit(2);
  }

  if (opts.help) {
    printHelp();
    process.exit(0);
  }

  const cwd = process.cwd();
  const packsRoot = path.resolve(cwd, opts.packsDir);
  const publicRoot = path.resolve(cwd, opts.publicDir);

  const errors = [];
  const warnings = [];
  const skippedSubjects = [];
  const subjectSummaries = [];

  const addError = (subjectId, code, location, message) => {
    errors.push({ subjectId, code, location, message });
  };
  const addWarning = (subjectId, code, location, message) => {
    warnings.push({ subjectId, code, location, message });
  };

  // Validate requested subject IDs
  for (const subjectId of opts.subjects) {
    if (!VALID_SUBJECT_IDS.has(subjectId)) {
      addError(
        subjectId,
        'INVALID_SUBJECT_ID',
        'cli:--subject',
        `Unknown subject "${subjectId}". Expected one of: ${DEFAULT_SUBJECTS.join(', ')}.`,
      );
    }
  }

  // Global ID registries per entity kind across all subjects
  const globalIds = {
    questions: new Map(),
    lessons: new Map(),
    exams: new Map(),
    chapters: new Map(),
    topics: new Map(),
    flashcards: new Map(),
    cheatsheets: new Map(),
    materials: new Map(),
    contexts: new Map(),
  };

  function registerGlobalId(kind, id, subjectId, loc) {
    if (!isStableId(id)) {
      addError(
        subjectId,
        'INVALID_ID',
        loc,
        `Invalid ${kind} ID "${String(id)}": must match ${STABLE_ID_REGEX}.`,
      );
      return false;
    }
    const registry = globalIds[kind];
    if (registry.has(id)) {
      const prev = registry.get(id);
      addError(
        subjectId,
        'DUPLICATE_GLOBAL_ID',
        loc,
        `Duplicate ${kind} ID "${id}" (already defined at ${prev}).`,
      );
      return false;
    }
    registry.set(id, `${subjectId}:${loc}`);
    return true;
  }

  function checkPublicFigurePath(src, subjectId, loc) {
    if (!isNonEmptyString(src)) {
      addError(subjectId, 'INVALID_FIGURE_SRC', loc, 'figureRef.src must be a non-empty string.');
      return false;
    }
    if (!src.startsWith('/')) {
      return true;
    }
    const cleanPath = src.split(/[?#]/)[0];
    const rel = cleanPath.replace(/^\/+/, '');
    const resolved = path.resolve(publicRoot, rel);
    if (resolved !== publicRoot && !resolved.startsWith(publicRoot + path.sep)) {
      addError(
        subjectId,
        'FIGURE_PATH_TRAVERSAL',
        loc,
        `figureRef.src "${src}" escapes public directory.`,
      );
      return false;
    }
    if (!fs.existsSync(resolved) || !fs.statSync(resolved).isFile()) {
      addError(
        subjectId,
        'MISSING_FIGURE_ASSET',
        loc,
        `figureRef.src "${src}" does not exist on disk at "${path.relative(cwd, resolved)}".`,
      );
      return false;
    }
    return true;
  }

  for (const subjectId of opts.subjects) {
    if (!VALID_SUBJECT_IDS.has(subjectId)) continue;

    const subjectDir = path.join(packsRoot, subjectId);
    if (!fs.existsSync(subjectDir) || !fs.statSync(subjectDir).isDirectory()) {
      if (opts.allowPartial) {
        skippedSubjects.push(subjectId);
        addWarning(
          subjectId,
          'SUBJECT_SKIPPED',
          path.relative(cwd, subjectDir),
          'Subject pack directory missing; skipped because --allow-partial was passed.',
        );
        continue;
      }
      addError(
        subjectId,
        'MISSING_SUBJECT_DIR',
        path.relative(cwd, subjectDir),
        `Missing required subject pack directory "${path.relative(cwd, subjectDir)}". Pass --allow-partial to skip missing subjects.`,
      );
      continue;
    }

    // Detect pre-staged directory (e.g. only materials.json exists before authoring emits manifest.json)
    const presentShards = REQUIRED_SHARDS.filter((f) => fs.existsSync(path.join(subjectDir, f)));
    const stagedMaterialsOnly =
      opts.allowPartial &&
      !presentShards.includes('manifest.json') &&
      presentShards.every((f) => f === 'materials.json');

    if (stagedMaterialsOnly) {
      if (presentShards.length === 1) {
        const matPath = path.join(subjectDir, 'materials.json');
        const relPath = path.relative(cwd, matPath);
        try {
          const parsedMats = JSON.parse(fs.readFileSync(matPath, 'utf8'));
          if (!Array.isArray(parsedMats)) {
            addError(subjectId, 'INVALID_SHARD_TYPE', relPath, 'materials.json must be a JSON array.');
          } else {
            walkStrings(parsedMats, 'materials.json', subjectId, addError, addWarning);
            const matMap = new Map();
            parsedMats.forEach((mat, idx) => {
              const loc = `materials.json[${idx}]`;
              if (!isPlainObject(mat)) {
                addError(subjectId, 'INVALID_RECORD', loc, 'Material record must be an object.');
                return;
              }
              if (registerGlobalId('materials', mat.materialId, subjectId, `${loc}.materialId`)) {
                matMap.set(mat.materialId, mat);
              }
              if (mat.subjectId !== subjectId) {
                addError(subjectId, 'SUBJECT_MISMATCH', `${loc}.subjectId`, `Expected "${subjectId}", got "${String(mat.subjectId)}".`);
              }
              for (const reqField of ['displayTitle', 'originalFilename', 'extension', 'mimeType']) {
                if (!isNonEmptyString(mat[reqField])) {
                  addError(subjectId, 'MISSING_FIELD', `${loc}.${reqField}`, `Required non-empty string "${reqField}".`);
                }
              }
              if (!isNonNegInt(mat.sizeBytes)) {
                addError(subjectId, 'INVALID_FIELD', `${loc}.sizeBytes`, 'sizeBytes must be a non-negative integer.');
              }
              if (typeof mat.sha256 !== 'string' || !SHA256_HEX_REGEX.test(mat.sha256)) {
                addError(subjectId, 'INVALID_FIELD', `${loc}.sha256`, 'sha256 must be a 64-char lowercase hex string.');
              }
              if (!VALID_PUBLICATION_STATUSES.has(mat.publicationStatus)) {
                addError(subjectId, 'INVALID_ENUM', `${loc}.publicationStatus`, `Invalid publicationStatus "${String(mat.publicationStatus)}".`);
              }
              if (!VALID_PII_STATUSES.has(mat.piiStatus)) {
                addError(subjectId, 'INVALID_ENUM', `${loc}.piiStatus`, `Invalid piiStatus "${String(mat.piiStatus)}".`);
              }
            });
            parsedMats.forEach((mat, idx) => {
              if (isPlainObject(mat) && mat.duplicateOf && !matMap.has(mat.duplicateOf)) {
                addError(subjectId, 'BROKEN_MATERIAL_ALIAS', `materials.json[${idx}].duplicateOf`, `duplicateOf "${mat.duplicateOf}" not found in materials.json.`);
              }
            });
            subjectSummaries.push({
              subjectId,
              status: 'MATERIALS_ONLY',
              uniqueQuestions: 0,
              sourceQuestions: 0,
              generatedQuestions: 0,
              verification: { VERIFIED: 0, PROVISIONAL: 0, CONFLICTING: 0, UNVERIFIED: 0 },
              sourceTypes: {
                ORIGINAL_FINAL_EXAM: 0,
                ORIGINAL_QUIZ: 0,
                ORIGINAL_OTHER_SOURCE: 0,
                ADAPTED_SOURCE: 0,
                GENERATED_PRACTICE: 0,
              },
              multiExamQuestions: 0,
              multiExamDuplicateAppearances: 0,
              exams: { total: 0, COMPLETE: 0, PARTIAL: 0, EXCERPT: 0 },
              chapters: 0,
              topics: 0,
              lessons: 0,
              flashcards: 0,
              cheatsheets: 0,
              materials: parsedMats.length,
              contexts: 0,
              brokenSourceLinks: 0,
              missingFigures: 0,
              examContaminations: 0,
            });
          }
        } catch (err) {
          addError(subjectId, 'INVALID_JSON', relPath, `Invalid JSON: ${err.message}`);
        }
      }
      skippedSubjects.push(subjectId);
      addWarning(
        subjectId,
        'SUBJECT_STAGED_ONLY',
        path.relative(cwd, subjectDir),
        presentShards.length === 1
          ? 'Validated staged materials.json; remaining 8 shards not yet authored (allowed via --allow-partial).'
          : 'Empty subject pack directory skipped because --allow-partial was passed.',
      );
      continue;
    }

    // Load all 9 shards
    const shards = {};
    let shardLoadFailed = false;
    for (const filename of REQUIRED_SHARDS) {
      const filePath = path.join(subjectDir, filename);
      const relPath = path.relative(cwd, filePath);
      if (!fs.existsSync(filePath)) {
        addError(subjectId, 'MISSING_SHARD', relPath, `Missing required shard file "${filename}".`);
        shardLoadFailed = true;
        continue;
      }
      let raw;
      try {
        raw = fs.readFileSync(filePath, 'utf8');
      } catch (err) {
        addError(subjectId, 'READ_ERROR', relPath, `Unable to read file: ${err.message}`);
        shardLoadFailed = true;
        continue;
      }
      let parsed;
      try {
        parsed = JSON.parse(raw);
      } catch (err) {
        addError(subjectId, 'INVALID_JSON', relPath, `Invalid JSON: ${err.message}`);
        shardLoadFailed = true;
        continue;
      }

      if (filename === 'manifest.json') {
        if (!isPlainObject(parsed)) {
          addError(subjectId, 'INVALID_SHARD_TYPE', relPath, 'manifest.json must be a JSON object.');
          shardLoadFailed = true;
          continue;
        }
      } else if (!Array.isArray(parsed)) {
        addError(subjectId, 'INVALID_SHARD_TYPE', relPath, `${filename} must be a JSON array.`);
        shardLoadFailed = true;
        continue;
      }

      shards[filename.replace(/\.json$/, '')] = parsed;
      walkStrings(parsed, filename, subjectId, addError, addWarning);
    }

    if (shardLoadFailed) {
      subjectSummaries.push({
        subjectId,
        status: 'LOAD_FAILED',
        uniqueQuestions: 0,
        sourceQuestions: 0,
        generatedQuestions: 0,
        verification: { VERIFIED: 0, PROVISIONAL: 0, CONFLICTING: 0, UNVERIFIED: 0 },
        sourceTypes: {
          ORIGINAL_FINAL_EXAM: 0,
          ORIGINAL_QUIZ: 0,
          ORIGINAL_OTHER_SOURCE: 0,
          ADAPTED_SOURCE: 0,
          GENERATED_PRACTICE: 0,
        },
        multiExamQuestions: 0,
        multiExamDuplicateAppearances: 0,
        exams: { total: 0, COMPLETE: 0, PARTIAL: 0, EXCERPT: 0 },
        chapters: 0,
        topics: 0,
        lessons: 0,
        flashcards: 0,
        cheatsheets: 0,
        materials: 0,
        contexts: 0,
        brokenSourceLinks: 0,
        missingFigures: 0,
        examContaminations: 0,
      });
      continue;
    }

    const {
      manifest,
      chapters,
      lessons,
      questions,
      exams,
      cheatsheets,
      flashcards,
      materials,
      contexts,
    } = shards;

    let brokenSourceLinks = 0;
    let missingFigures = 0;
    let examContaminations = 0;

    // 1. Index & validate materials
    const materialMap = new Map();
    materials.forEach((mat, idx) => {
      const loc = `materials.json[${idx}]`;
      if (!isPlainObject(mat)) {
        addError(subjectId, 'INVALID_RECORD', loc, 'Material record must be an object.');
        return;
      }
      const mid = mat.materialId;
      if (registerGlobalId('materials', mid, subjectId, `${loc}.materialId`)) {
        materialMap.set(mid, mat);
      }
      if (mat.subjectId !== subjectId) {
        addError(
          subjectId,
          'SUBJECT_MISMATCH',
          `${loc}.subjectId`,
          `Expected subjectId "${subjectId}", got "${String(mat.subjectId)}".`,
        );
      }
      for (const reqField of ['displayTitle', 'originalFilename', 'extension', 'mimeType']) {
        if (!isNonEmptyString(mat[reqField])) {
          addError(subjectId, 'MISSING_FIELD', `${loc}.${reqField}`, `Required non-empty string "${reqField}".`);
        }
      }
      if (!isNonNegInt(mat.sizeBytes)) {
        addError(subjectId, 'INVALID_FIELD', `${loc}.sizeBytes`, 'sizeBytes must be a non-negative integer.');
      }
      if (typeof mat.sha256 !== 'string' || !SHA256_HEX_REGEX.test(mat.sha256)) {
        addError(subjectId, 'INVALID_FIELD', `${loc}.sha256`, 'sha256 must be a 64-char lowercase hex string.');
      }
      if (!VALID_PUBLICATION_STATUSES.has(mat.publicationStatus)) {
        addError(
          subjectId,
          'INVALID_ENUM',
          `${loc}.publicationStatus`,
          `Invalid publicationStatus "${String(mat.publicationStatus)}".`,
        );
      }
      if (!VALID_PII_STATUSES.has(mat.piiStatus)) {
        addError(
          subjectId,
          'INVALID_ENUM',
          `${loc}.piiStatus`,
          `Invalid piiStatus "${String(mat.piiStatus)}".`,
        );
      }
      if (mat.pageCount !== null && mat.pageCount !== undefined && !isNonNegInt(mat.pageCount)) {
        addError(subjectId, 'INVALID_FIELD', `${loc}.pageCount`, 'pageCount must be null or a non-negative integer.');
      }
    });

    materials.forEach((mat, idx) => {
      if (!isPlainObject(mat)) return;
      if (mat.duplicateOf !== null && mat.duplicateOf !== undefined) {
        if (!materialMap.has(mat.duplicateOf)) {
          addError(
            subjectId,
            'BROKEN_MATERIAL_ALIAS',
            `materials.json[${idx}].duplicateOf`,
            `duplicateOf "${mat.duplicateOf}" not found in materials.json.`,
          );
          brokenSourceLinks += 1;
        }
      }
    });

    function validateSourceRef(ref, loc) {
      if (!isPlainObject(ref)) {
        addError(subjectId, 'INVALID_SOURCE_REF', loc, 'sourceRef must be an object.');
        brokenSourceLinks += 1;
        return;
      }
      if (!isStableId(ref.materialId)) {
        addError(subjectId, 'INVALID_ID', `${loc}.materialId`, `Invalid materialId "${String(ref.materialId)}".`);
        brokenSourceLinks += 1;
        return;
      }
      const mat = materialMap.get(ref.materialId);
      if (!mat) {
        addError(
          subjectId,
          'BROKEN_SOURCE_REF',
          `${loc}.materialId`,
          `materialId "${ref.materialId}" does not exist in ${subjectId}/materials.json.`,
        );
        brokenSourceLinks += 1;
      } else if (ref.pdfPage !== undefined && ref.pdfPage !== null) {
        if (!isPosInt(ref.pdfPage)) {
          addError(
            subjectId,
            'INVALID_PDF_PAGE',
            `${loc}.pdfPage`,
            `pdfPage must be a 1-based positive integer, got "${String(ref.pdfPage)}".`,
          );
          brokenSourceLinks += 1;
        } else if (typeof mat.pageCount === 'number' && mat.pageCount > 0 && ref.pdfPage > mat.pageCount) {
          addError(
            subjectId,
            'PDF_PAGE_OUT_OF_RANGE',
            `${loc}.pdfPage`,
            `pdfPage ${ref.pdfPage} exceeds pageCount ${mat.pageCount} for material "${ref.materialId}".`,
          );
          brokenSourceLinks += 1;
        }
      }
      if (ref.evidenceType !== undefined && !VALID_EVIDENCE_TYPES.has(ref.evidenceType)) {
        addError(
          subjectId,
          'INVALID_ENUM',
          `${loc}.evidenceType`,
          `Invalid evidenceType "${String(ref.evidenceType)}".`,
        );
      } else if (ref.evidenceType === undefined) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.evidenceType`, 'sourceRef.evidenceType is required.');
      }
    }

    function validateFigureRef(fig, loc) {
      if (!isPlainObject(fig)) {
        addError(subjectId, 'INVALID_FIGURE_REF', loc, 'figureRef must be an object.');
        return;
      }
      if (!isStableId(fig.id)) {
        addError(subjectId, 'INVALID_ID', `${loc}.id`, `Invalid figure id "${String(fig.id)}".`);
      }
      if (!checkPublicFigurePath(fig.src, subjectId, `${loc}.src`)) {
        missingFigures += 1;
      }
      if (fig.originalSrc !== undefined && !checkPublicFigurePath(fig.originalSrc, subjectId, `${loc}.originalSrc`)) {
        missingFigures += 1;
      }
      if (!isNonEmptyString(fig.alt)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.alt`, 'figureRef.alt is required for accessibility.');
      }
      if (!VALID_FIGURE_KINDS.has(fig.kind)) {
        addError(subjectId, 'INVALID_ENUM', `${loc}.kind`, `Invalid figure kind "${String(fig.kind)}".`);
      }
      if (typeof fig.isDerivative !== 'boolean') {
        addError(subjectId, 'INVALID_FIELD', `${loc}.isDerivative`, 'figureRef.isDerivative must be boolean.');
      }
      if (fig.sourceRef !== undefined) {
        validateSourceRef(fig.sourceRef, `${loc}.sourceRef`);
      }
    }

    // 2. Index chapters & topics
    const chapterMap = new Map();
    const topicMap = new Map();
    chapters.forEach((ch, cIdx) => {
      const loc = `chapters.json[${cIdx}]`;
      if (!isPlainObject(ch)) {
        addError(subjectId, 'INVALID_RECORD', loc, 'Chapter must be an object.');
        return;
      }
      if (registerGlobalId('chapters', ch.id, subjectId, `${loc}.id`)) {
        chapterMap.set(ch.id, ch);
      }
      if (ch.subjectId !== subjectId) {
        addError(subjectId, 'SUBJECT_MISMATCH', `${loc}.subjectId`, `Expected "${subjectId}", got "${String(ch.subjectId)}".`);
      }
      if (!isPosInt(ch.order)) {
        addError(subjectId, 'INVALID_FIELD', `${loc}.order`, 'Chapter order must be a positive integer.');
      }
      if (!isNonEmptyString(ch.title)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.title`, 'Chapter title is required.');
      }
      if (!isNonEmptyString(ch.summary)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.summary`, 'Chapter summary is required.');
      }
      if (Array.isArray(ch.sourceRefs)) {
        ch.sourceRefs.forEach((sr, sIdx) => validateSourceRef(sr, `${loc}.sourceRefs[${sIdx}]`));
      } else {
        addError(subjectId, 'MISSING_FIELD', `${loc}.sourceRefs`, 'Chapter sourceRefs must be an array.');
      }
      if (!Array.isArray(ch.topics) || ch.topics.length < 1) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.topics`, 'Chapter must contain at least 1 topic.');
        return;
      }
      ch.topics.forEach((tp, tIdx) => {
        const tLoc = `${loc}.topics[${tIdx}]`;
        if (!isPlainObject(tp)) {
          addError(subjectId, 'INVALID_RECORD', tLoc, 'Topic must be an object.');
          return;
        }
        if (registerGlobalId('topics', tp.id, subjectId, `${tLoc}.id`)) {
          topicMap.set(tp.id, tp);
        }
        if (tp.subjectId !== subjectId) {
          addError(subjectId, 'SUBJECT_MISMATCH', `${tLoc}.subjectId`, `Expected "${subjectId}", got "${String(tp.subjectId)}".`);
        }
        if (tp.chapterId !== ch.id) {
          addError(subjectId, 'TOPIC_CHAPTER_MISMATCH', `${tLoc}.chapterId`, `Topic chapterId "${String(tp.chapterId)}" !== parent chapter "${ch.id}".`);
        }
        if (!isNonEmptyString(tp.title)) {
          addError(subjectId, 'MISSING_FIELD', `${tLoc}.title`, 'Topic title is required.');
        }
        if (Array.isArray(tp.sourceRefs)) {
          tp.sourceRefs.forEach((sr, sIdx) => validateSourceRef(sr, `${tLoc}.sourceRefs[${sIdx}]`));
        }
      });
    });

    // 3. Index shared contexts
    const contextMap = new Map();
    contexts.forEach((ctxRec, idx) => {
      const loc = `contexts.json[${idx}]`;
      if (!isPlainObject(ctxRec)) {
        addError(subjectId, 'INVALID_RECORD', loc, 'SharedContext must be an object.');
        return;
      }
      if (registerGlobalId('contexts', ctxRec.id, subjectId, `${loc}.id`)) {
        contextMap.set(ctxRec.id, ctxRec);
      }
      if (ctxRec.subjectId !== subjectId) {
        addError(subjectId, 'SUBJECT_MISMATCH', `${loc}.subjectId`, `Expected "${subjectId}", got "${String(ctxRec.subjectId)}".`);
      }
      if (!isNonEmptyString(ctxRec.title)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.title`, 'SharedContext title is required.');
      }
      if (!isNonEmptyString(ctxRec.body)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.body`, 'SharedContext body is required.');
      }
      if (Array.isArray(ctxRec.figureRefs)) {
        ctxRec.figureRefs.forEach((fg, fIdx) => validateFigureRef(fg, `${loc}.figureRefs[${fIdx}]`));
      } else {
        addError(subjectId, 'MISSING_FIELD', `${loc}.figureRefs`, 'SharedContext figureRefs must be an array.');
      }
      if (!Array.isArray(ctxRec.sourceRefs) || ctxRec.sourceRefs.length < 1) {
        addError(subjectId, 'MISSING_SOURCE_REF', `${loc}.sourceRefs`, 'SharedContext must have >= 1 sourceRef.');
      } else {
        ctxRec.sourceRefs.forEach((sr, sIdx) => validateSourceRef(sr, `${loc}.sourceRefs[${sIdx}]`));
      }
    });

    // 4. Index lessons
    const lessonMap = new Map();
    lessons.forEach((les, idx) => {
      const loc = `lessons.json[${idx}]`;
      if (!isPlainObject(les)) {
        addError(subjectId, 'INVALID_RECORD', loc, 'Lesson must be an object.');
        return;
      }
      if (registerGlobalId('lessons', les.id, subjectId, `${loc}.id`)) {
        lessonMap.set(les.id, les);
      }
      if (les.subjectId !== subjectId) {
        addError(subjectId, 'SUBJECT_MISMATCH', `${loc}.subjectId`, `Expected "${subjectId}", got "${String(les.subjectId)}".`);
      }
      if (!chapterMap.has(les.chapterId)) {
        addError(subjectId, 'BROKEN_CHAPTER_REF', `${loc}.chapterId`, `chapterId "${String(les.chapterId)}" not found in chapters.json.`);
      }
      if (!topicMap.has(les.topicId)) {
        addError(subjectId, 'BROKEN_TOPIC_REF', `${loc}.topicId`, `topicId "${String(les.topicId)}" not found in chapters.json topics.`);
      } else if (topicMap.get(les.topicId).chapterId !== les.chapterId) {
        addError(subjectId, 'TOPIC_CHAPTER_MISMATCH', `${loc}.topicId`, `topicId "${les.topicId}" belongs to chapter "${topicMap.get(les.topicId).chapterId}", not "${les.chapterId}".`);
      }
      if (!isNonEmptyString(les.title)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.title`, 'Lesson title is required.');
      }
      if (!isNonEmptyString(les.summary)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.summary`, 'Lesson summary is required.');
      }
      if (!Array.isArray(les.objectives) || les.objectives.length < 1) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.objectives`, 'Lesson must have >= 1 objective.');
      }
      if (!Array.isArray(les.keyPoints) || les.keyPoints.length < 1) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.keyPoints`, 'Lesson must have >= 1 keyPoint.');
      }
      if (!Array.isArray(les.sourceRefs) || les.sourceRefs.length < 1) {
        addError(subjectId, 'MISSING_SOURCE_REF', `${loc}.sourceRefs`, 'Lesson must have >= 1 sourceRef.');
      } else {
        les.sourceRefs.forEach((sr, sIdx) => validateSourceRef(sr, `${loc}.sourceRefs[${sIdx}]`));
      }
      if (Array.isArray(les.diagrams)) {
        les.diagrams.forEach((fg, fIdx) => validateFigureRef(fg, `${loc}.diagrams[${fIdx}]`));
      }
    });

    // Cross-check topic.lessonIds now that lessonMap is populated
    chapters.forEach((ch, cIdx) => {
      if (!isPlainObject(ch) || !Array.isArray(ch.topics)) return;
      ch.topics.forEach((tp, tIdx) => {
        if (!isPlainObject(tp) || !Array.isArray(tp.lessonIds)) return;
        tp.lessonIds.forEach((lid, lIdx) => {
          if (!lessonMap.has(lid)) {
            addError(
              subjectId,
              'BROKEN_LESSON_REF',
              `chapters.json[${cIdx}].topics[${tIdx}].lessonIds[${lIdx}]`,
              `lessonId "${String(lid)}" not found in lessons.json.`,
            );
          }
        });
      });
    });

    // Pre-index exams IDs for question.originalExamRefs check
    const examMap = new Map();
    exams.forEach((ex, idx) => {
      const loc = `exams.json[${idx}]`;
      if (!isPlainObject(ex)) {
        addError(subjectId, 'INVALID_RECORD', loc, 'OriginalExam must be an object.');
        return;
      }
      if (registerGlobalId('exams', ex.id, subjectId, `${loc}.id`)) {
        examMap.set(ex.id, ex);
      }
    });

    // 5. Validate questions
    const questionMap = new Map();
    const verificationCounts = { VERIFIED: 0, PROVISIONAL: 0, CONFLICTING: 0, UNVERIFIED: 0 };
    const sourceTypeCounts = {
      ORIGINAL_FINAL_EXAM: 0,
      ORIGINAL_QUIZ: 0,
      ORIGINAL_OTHER_SOURCE: 0,
      ADAPTED_SOURCE: 0,
      GENERATED_PRACTICE: 0,
    };
    const questionExamSets = new Map();

    questions.forEach((q, idx) => {
      const loc = `questions.json[${idx}]`;
      if (!isPlainObject(q)) {
        addError(subjectId, 'INVALID_RECORD', loc, 'Question must be an object.');
        return;
      }
      if (registerGlobalId('questions', q.id, subjectId, `${loc}.id`)) {
        questionMap.set(q.id, q);
        questionExamSets.set(q.id, new Set());
      }
      if (q.subjectId !== subjectId) {
        addError(subjectId, 'SUBJECT_MISMATCH', `${loc}.subjectId`, `Expected "${subjectId}", got "${String(q.subjectId)}".`);
      }
      if (!chapterMap.has(q.chapterId)) {
        addError(subjectId, 'BROKEN_CHAPTER_REF', `${loc}.chapterId`, `chapterId "${String(q.chapterId)}" not found in chapters.json.`);
      }
      if (!topicMap.has(q.topicId)) {
        addError(subjectId, 'BROKEN_TOPIC_REF', `${loc}.topicId`, `topicId "${String(q.topicId)}" not found in chapters.json topics.`);
      } else if (topicMap.get(q.topicId).chapterId !== q.chapterId) {
        addError(subjectId, 'TOPIC_CHAPTER_MISMATCH', `${loc}.topicId`, `topicId "${q.topicId}" belongs to chapter "${topicMap.get(q.topicId).chapterId}", not "${q.chapterId}".`);
      }
      if (!VALID_QUESTION_TYPES.has(q.questionType)) {
        addError(subjectId, 'INVALID_ENUM', `${loc}.questionType`, `Invalid questionType "${String(q.questionType)}".`);
      }
      if (!isNonEmptyString(q.stem)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.stem`, 'Question stem must be non-empty.');
      }
      if (q.sharedContextId !== undefined && q.sharedContextId !== null) {
        if (!contextMap.has(q.sharedContextId)) {
          addError(subjectId, 'BROKEN_CONTEXT_REF', `${loc}.sharedContextId`, `sharedContextId "${String(q.sharedContextId)}" not found in contexts.json.`);
        }
      }

      const isChoiceType =
        q.questionType === 'single_choice' ||
        q.questionType === 'multiple_choice' ||
        q.questionType === 'true_false';

      // Options
      const optionIds = new Set();
      const optionLabels = new Set();
      if (!Array.isArray(q.options)) {
        addError(subjectId, 'INVALID_OPTIONS', `${loc}.options`, 'options must be an array.');
      } else if (isChoiceType && q.options.length < 2) {
        addError(subjectId, 'INVALID_OPTIONS', `${loc}.options`, 'Choice question must have at least 2 options.');
      } else {
        if (q.questionType === 'true_false' && q.options.length !== 2) {
          addError(subjectId, 'INVALID_OPTIONS', `${loc}.options`, `true_false question must have exactly 2 options (got ${q.options.length}).`);
        }
        q.options.forEach((opt, oIdx) => {
          const oLoc = `${loc}.options[${oIdx}]`;
          if (!isPlainObject(opt)) {
            addError(subjectId, 'INVALID_OPTIONS', oLoc, 'Option must be an object.');
            return;
          }
          if (!isStableId(opt.id)) {
            addError(subjectId, 'INVALID_ID', `${oLoc}.id`, `Invalid option id "${String(opt.id)}".`);
          } else if (optionIds.has(opt.id)) {
            addError(subjectId, 'DUPLICATE_OPTION_ID', `${oLoc}.id`, `Duplicate option id "${opt.id}".`);
          } else {
            optionIds.add(opt.id);
          }
          if (typeof opt.label !== 'string' || !OPTION_LABEL_REGEX.test(opt.label)) {
            addError(subjectId, 'INVALID_OPTION_LABEL', `${oLoc}.label`, `Option label "${String(opt.label)}" must be single uppercase letter A-Z.`);
          } else if (optionLabels.has(opt.label)) {
            addError(subjectId, 'DUPLICATE_OPTION_LABEL', `${oLoc}.label`, `Duplicate option label "${opt.label}".`);
          } else {
            optionLabels.add(opt.label);
          }
          if (!isNonEmptyString(opt.text)) {
            addError(subjectId, 'MISSING_FIELD', `${oLoc}.text`, 'Option text must be non-empty.');
          }
        });
      }

      // short_answer & written_code configs
      if (q.questionType === 'short_answer') {
        if (!isPlainObject(q.shortAnswerConfig)) {
          addError(subjectId, 'MISSING_FIELD', `${loc}.shortAnswerConfig`, 'short_answer question requires shortAnswerConfig.');
        } else {
          if (
            q.shortAnswerConfig.normalizationPolicy !== undefined &&
            !VALID_SHORT_ANSWER_POLICIES.has(q.shortAnswerConfig.normalizationPolicy)
          ) {
            addError(
              subjectId,
              'INVALID_ENUM',
              `${loc}.shortAnswerConfig.normalizationPolicy`,
              `Invalid normalizationPolicy "${String(q.shortAnswerConfig.normalizationPolicy)}".`,
            );
          }
          if (!Array.isArray(q.shortAnswerConfig.acceptedAnswers)) {
            addError(subjectId, 'INVALID_FIELD', `${loc}.shortAnswerConfig.acceptedAnswers`, 'acceptedAnswers must be an array.');
          }
        }
      }
      if (q.questionType === 'written_code') {
        if (!isPlainObject(q.writtenConfig)) {
          addError(subjectId, 'MISSING_FIELD', `${loc}.writtenConfig`, 'written_code question requires writtenConfig.');
        } else {
          if (!isNonEmptyString(q.writtenConfig.modelSolution)) {
            addError(subjectId, 'MISSING_FIELD', `${loc}.writtenConfig.modelSolution`, 'writtenConfig.modelSolution must be non-empty.');
          }
          if (!Array.isArray(q.writtenConfig.rubric) || q.writtenConfig.rubric.length < 1) {
            addError(subjectId, 'MISSING_FIELD', `${loc}.writtenConfig.rubric`, 'writtenConfig.rubric must have at least 1 criterion.');
          }
        }
      }

      // correctOptionIds
      const seenCorrect = new Set();
      if (!Array.isArray(q.correctOptionIds)) {
        addError(subjectId, 'INVALID_FIELD', `${loc}.correctOptionIds`, 'correctOptionIds must be an array.');
      } else if (!isChoiceType && q.correctOptionIds.length > 0) {
        addError(
          subjectId,
          'INVALID_FIELD',
          `${loc}.correctOptionIds`,
          `${q.questionType} question must leave correctOptionIds empty.`,
        );
      } else {
        q.correctOptionIds.forEach((cid, cIdx) => {
          if (!optionIds.has(cid)) {
            addError(
              subjectId,
              'INVALID_CORRECT_OPTION',
              `${loc}.correctOptionIds[${cIdx}]`,
              `correctOptionId "${String(cid)}" does not exist in options.`,
            );
          }
          if (seenCorrect.has(cid)) {
            addError(
              subjectId,
              'DUPLICATE_CORRECT_OPTION',
              `${loc}.correctOptionIds[${cIdx}]`,
              `Duplicate correctOptionId "${String(cid)}".`,
            );
          }
          seenCorrect.add(cid);
        });
      }

      // verificationStatus & answerProvenance
      if (!VALID_VERIFICATION_STATUSES.has(q.verificationStatus)) {
        addError(subjectId, 'INVALID_ENUM', `${loc}.verificationStatus`, `Invalid verificationStatus "${String(q.verificationStatus)}".`);
      } else {
        verificationCounts[q.verificationStatus] += 1;
      }

      const prov = q.answerProvenance;
      if (!isPlainObject(prov)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.answerProvenance`, 'answerProvenance object is required.');
      } else {
        if (!isNonEmptyString(prov.basis) || !VALID_ANSWER_BASES.has(prov.basis)) {
          addError(subjectId, 'INVALID_ENUM', `${loc}.answerProvenance.basis`, `Invalid answerProvenance.basis "${String(prov.basis)}".`);
        }
        if (!isNonEmptyString(prov.verificationNotes)) {
          addError(subjectId, 'MISSING_FIELD', `${loc}.answerProvenance.verificationNotes`, 'answerProvenance.verificationNotes must be non-empty.');
        }
        if (prov.primarySource !== undefined) {
          validateSourceRef(prov.primarySource, `${loc}.answerProvenance.primarySource`);
        }
      }

      if (q.verificationStatus === 'VERIFIED') {
        if (isChoiceType) {
          const correctLen = Array.isArray(q.correctOptionIds) ? q.correctOptionIds.length : 0;
          if (correctLen < 1) {
            addError(subjectId, 'VERIFIED_NO_ANSWER', `${loc}.correctOptionIds`, 'VERIFIED question must have >= 1 correctOptionId.');
          }
          if ((q.questionType === 'single_choice' || q.questionType === 'true_false') && correctLen !== 1) {
            addError(
              subjectId,
              'VERIFIED_ANSWER_ARITY',
              `${loc}.correctOptionIds`,
              `VERIFIED ${q.questionType} question must have exactly 1 correctOptionId (got ${correctLen}).`,
            );
          }
        } else if (q.questionType === 'short_answer') {
          const acceptedLen = Array.isArray(q.shortAnswerConfig?.acceptedAnswers)
            ? q.shortAnswerConfig.acceptedAnswers.length
            : 0;
          if (acceptedLen < 1) {
            addError(
              subjectId,
              'VERIFIED_NO_ANSWER',
              `${loc}.shortAnswerConfig.acceptedAnswers`,
              'VERIFIED short_answer question must have >= 1 acceptedAnswer.',
            );
          }
        }
        if (isPlainObject(prov) && (!isNonEmptyString(prov.basis) || FORBIDDEN_VERIFIED_BASES.has(prov.basis))) {
          addError(
            subjectId,
            'VERIFIED_INVALID_BASIS',
            `${loc}.answerProvenance.basis`,
            `VERIFIED question cannot have basis "${String(prov.basis)}".`,
          );
        }
      } else if (q.verificationStatus === 'PROVISIONAL') {
        if (isChoiceType) {
          const correctLen = Array.isArray(q.correctOptionIds) ? q.correctOptionIds.length : 0;
          if (correctLen < 1) {
            addError(subjectId, 'PROVISIONAL_NO_ANSWER', `${loc}.correctOptionIds`, 'PROVISIONAL question must have >= 1 indicative correctOptionId.');
          }
          if ((q.questionType === 'single_choice' || q.questionType === 'true_false') && correctLen !== 1) {
            addError(
              subjectId,
              'PROVISIONAL_ANSWER_ARITY',
              `${loc}.correctOptionIds`,
              `PROVISIONAL ${q.questionType} question must have exactly 1 correctOptionId (got ${correctLen}).`,
            );
          }
        } else if (q.questionType === 'short_answer') {
          const acceptedLen = Array.isArray(q.shortAnswerConfig?.acceptedAnswers)
            ? q.shortAnswerConfig.acceptedAnswers.length
            : 0;
          if (acceptedLen < 1) {
            addError(
              subjectId,
              'PROVISIONAL_NO_ANSWER',
              `${loc}.shortAnswerConfig.acceptedAnswers`,
              'PROVISIONAL short_answer question must have >= 1 indicative acceptedAnswer.',
            );
          }
        }
      } else if (q.verificationStatus === 'CONFLICTING') {
        const competing = isPlainObject(prov) ? prov.competingAnswers : undefined;
        if (!Array.isArray(competing) || competing.length < 2) {
          addError(
            subjectId,
            'CONFLICTING_NEEDS_COMPETING',
            `${loc}.answerProvenance.competingAnswers`,
            'CONFLICTING question must have answerProvenance.competingAnswers.length >= 2.',
          );
        } else {
          competing.forEach((ca, cIdx) => {
            const cLoc = `${loc}.answerProvenance.competingAnswers[${cIdx}]`;
            if (!isPlainObject(ca)) {
              addError(subjectId, 'INVALID_RECORD', cLoc, 'CompetingAnswer must be an object.');
              return;
            }
            if (!Array.isArray(ca.optionIds) || ca.optionIds.length < 1) {
              addError(subjectId, 'MISSING_FIELD', `${cLoc}.optionIds`, 'CompetingAnswer must have >= 1 optionId.');
            } else if (isChoiceType) {
              ca.optionIds.forEach((oid, oIdx) => {
                if (!optionIds.has(oid)) {
                  addError(subjectId, 'INVALID_COMPETING_OPTION', `${cLoc}.optionIds[${oIdx}]`, `optionId "${String(oid)}" does not exist in options.`);
                }
              });
            }
            if (!isNonEmptyString(ca.sourceLabel)) {
              addError(subjectId, 'MISSING_FIELD', `${cLoc}.sourceLabel`, 'CompetingAnswer.sourceLabel is required.');
            }
            if (!isNonEmptyString(ca.rationale)) {
              addError(subjectId, 'MISSING_FIELD', `${cLoc}.rationale`, 'CompetingAnswer.rationale is required.');
            }
            if (ca.materialId !== undefined) {
              const mat = materialMap.get(ca.materialId);
              if (!mat) {
                addError(subjectId, 'BROKEN_SOURCE_REF', `${cLoc}.materialId`, `materialId "${String(ca.materialId)}" not found in materials.json.`);
                brokenSourceLinks += 1;
              } else if (ca.pdfPage !== undefined && ca.pdfPage !== null) {
                if (!isPosInt(ca.pdfPage) || (typeof mat.pageCount === 'number' && mat.pageCount > 0 && ca.pdfPage > mat.pageCount)) {
                  addError(subjectId, 'PDF_PAGE_OUT_OF_RANGE', `${cLoc}.pdfPage`, `pdfPage ${String(ca.pdfPage)} invalid for material "${ca.materialId}" (pageCount=${String(mat.pageCount)}).`);
                  brokenSourceLinks += 1;
                }
              }
            }
          });
        }
      }

      // sourceType & sourceRefs
      if (!VALID_SOURCE_TYPES.has(q.sourceType)) {
        addError(subjectId, 'INVALID_ENUM', `${loc}.sourceType`, `Invalid sourceType "${String(q.sourceType)}".`);
      } else {
        sourceTypeCounts[q.sourceType] += 1;
      }

      if (!Array.isArray(q.sourceRefs)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.sourceRefs`, 'sourceRefs must be an array.');
      } else {
        if (q.sourceType !== 'GENERATED_PRACTICE' && q.sourceRefs.length < 1) {
          addError(
            subjectId,
            'MISSING_SOURCE_REF',
            `${loc}.sourceRefs`,
            `Non-GENERATED_PRACTICE question (${String(q.sourceType)}) MUST have sourceRefs.length >= 1.`,
          );
          brokenSourceLinks += 1;
        }
        q.sourceRefs.forEach((sr, sIdx) => validateSourceRef(sr, `${loc}.sourceRefs[${sIdx}]`));
      }

      // difficulty
      if (!VALID_DIFFICULTIES.has(q.difficulty)) {
        addError(subjectId, 'INVALID_ENUM', `${loc}.difficulty`, `Invalid difficulty "${String(q.difficulty)}".`);
      }

      // explanation
      if (!isPlainObject(q.explanation)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.explanation`, 'explanation object is required.');
      } else {
        if (!isNonEmptyString(q.explanation.summary)) {
          addError(subjectId, 'MISSING_FIELD', `${loc}.explanation.summary`, 'explanation.summary is required.');
        }
        if (!isNonEmptyString(q.explanation.correctReasoning)) {
          addError(subjectId, 'MISSING_FIELD', `${loc}.explanation.correctReasoning`, 'explanation.correctReasoning is required.');
        }
      }

      // optionExplanations
      if (!isPlainObject(q.optionExplanations)) {
        addError(subjectId, 'INVALID_FIELD', `${loc}.optionExplanations`, 'optionExplanations must be a record object keyed by optionId.');
      } else {
        for (const key of Object.keys(q.optionExplanations)) {
          if (!optionIds.has(key)) {
            addError(subjectId, 'INVALID_OPTION_EXPLANATION_KEY', `${loc}.optionExplanations.${key}`, `Key "${key}" does not exist in options.`);
          }
        }
      }

      // hints
      if (!Array.isArray(q.hints)) {
        addError(subjectId, 'INVALID_FIELD', `${loc}.hints`, 'hints must be an array.');
      } else {
        if (q.hints.length > 3) {
          addError(subjectId, 'INVALID_HINTS', `${loc}.hints`, `At most 3 hints allowed (got ${q.hints.length}).`);
        }
        let prevLevel = 0;
        q.hints.forEach((h, hIdx) => {
          const hLoc = `${loc}.hints[${hIdx}]`;
          if (!isPlainObject(h)) {
            addError(subjectId, 'INVALID_HINTS', hLoc, 'Hint must be an object.');
            return;
          }
          if (h.level !== 1 && h.level !== 2 && h.level !== 3) {
            addError(subjectId, 'INVALID_HINTS', `${hLoc}.level`, `Hint level must be 1, 2, or 3 (got ${String(h.level)}).`);
          } else if (h.level <= prevLevel) {
            addError(subjectId, 'INVALID_HINTS', `${hLoc}.level`, 'Hints must be strictly ascending by level (1 -> 2 -> 3) without duplicates.');
          } else {
            prevLevel = h.level;
          }
          if (!isNonEmptyString(h.title) || !isNonEmptyString(h.content)) {
            addError(subjectId, 'MISSING_FIELD', hLoc, 'Hint requires non-empty title and content.');
          }
        });
      }

      // relatedLessonIds
      if (!Array.isArray(q.relatedLessonIds)) {
        addError(subjectId, 'INVALID_FIELD', `${loc}.relatedLessonIds`, 'relatedLessonIds must be an array.');
      } else {
        q.relatedLessonIds.forEach((lid, lIdx) => {
          if (!lessonMap.has(lid)) {
            addError(
              subjectId,
              'BROKEN_LESSON_REF',
              `${loc}.relatedLessonIds[${lIdx}]`,
              `relatedLessonId "${String(lid)}" not found in lessons.json.`,
            );
          }
        });
      }

      // figureRefs & option.figureId check
      const availableFigIds = new Set();
      if (!Array.isArray(q.figureRefs)) {
        addError(subjectId, 'INVALID_FIELD', `${loc}.figureRefs`, 'figureRefs must be an array.');
      } else {
        q.figureRefs.forEach((fg, fIdx) => {
          validateFigureRef(fg, `${loc}.figureRefs[${fIdx}]`);
          if (isPlainObject(fg) && isStableId(fg.id)) availableFigIds.add(fg.id);
        });
      }
      if (q.sharedContextId && contextMap.has(q.sharedContextId)) {
        const ctxFigs = contextMap.get(q.sharedContextId).figureRefs;
        if (Array.isArray(ctxFigs)) {
          ctxFigs.forEach((fg) => {
            if (isPlainObject(fg) && isStableId(fg.id)) availableFigIds.add(fg.id);
          });
        }
      }
      if (Array.isArray(q.options)) {
        q.options.forEach((opt, oIdx) => {
          if (isPlainObject(opt) && opt.figureId !== undefined && !availableFigIds.has(opt.figureId)) {
            addError(
              subjectId,
              'BROKEN_FIGURE_ID',
              `${loc}.options[${oIdx}].figureId`,
              `Option figureId "${String(opt.figureId)}" not found in question/context figureRefs.`,
            );
          }
        });
      }

      // originalExamRefs
      if (!Array.isArray(q.originalExamRefs)) {
        addError(subjectId, 'INVALID_FIELD', `${loc}.originalExamRefs`, 'originalExamRefs must be an array.');
      } else {
        q.originalExamRefs.forEach((er, eIdx) => {
          const eLoc = `${loc}.originalExamRefs[${eIdx}]`;
          if (!isPlainObject(er)) {
            addError(subjectId, 'INVALID_RECORD', eLoc, 'originalExamRef must be an object.');
            return;
          }
          if (!examMap.has(er.examId)) {
            addError(subjectId, 'BROKEN_EXAM_REF', `${eLoc}.examId`, `examId "${String(er.examId)}" not found in exams.json.`);
          } else if (questionExamSets.has(q.id)) {
            questionExamSets.get(q.id).add(er.examId);
          }
          if (!isNonEmptyString(er.questionNumber)) {
            addError(subjectId, 'MISSING_FIELD', `${eLoc}.questionNumber`, 'originalExamRef.questionNumber is required.');
          }
        });
      }

      if (!Array.isArray(q.tags)) {
        addError(subjectId, 'INVALID_FIELD', `${loc}.tags`, 'tags must be an array.');
      }
      if (!isNonEmptyString(q.contentVersion)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.contentVersion`, 'contentVersion is required.');
      }
      if (!isPosInt(q.answerContractVersion)) {
        addError(subjectId, 'INVALID_FIELD', `${loc}.answerContractVersion`, 'answerContractVersion must be a positive integer >= 1.');
      }
    });

    // Cross-check lesson.selfCheckQuestionIds
    lessons.forEach((les, idx) => {
      if (!isPlainObject(les) || !Array.isArray(les.selfCheckQuestionIds)) return;
      les.selfCheckQuestionIds.forEach((qid, qIdx) => {
        if (!questionMap.has(qid)) {
          addError(
            subjectId,
            'BROKEN_QUESTION_REF',
            `lessons.json[${idx}].selfCheckQuestionIds[${qIdx}]`,
            `selfCheckQuestionId "${String(qid)}" not found in questions.json.`,
          );
        }
      });
    });

    // 6. Validate OriginalExams (including strict anti-contamination check!)
    const examCompletenessCounts = { COMPLETE: 0, PARTIAL: 0, EXCERPT: 0 };
    exams.forEach((ex, idx) => {
      const loc = `exams.json[${idx}]`;
      if (!isPlainObject(ex)) return;
      if (ex.subjectId !== subjectId) {
        addError(subjectId, 'SUBJECT_MISMATCH', `${loc}.subjectId`, `Expected "${subjectId}", got "${String(ex.subjectId)}".`);
      }
      for (const f of ['title', 'semester', 'gradingNote']) {
        if (!isNonEmptyString(ex[f])) {
          addError(subjectId, 'MISSING_FIELD', `${loc}.${f}`, `OriginalExam.${f} is required.`);
        }
      }
      if (!VALID_EXAM_COMPLETENESS.has(ex.completeness)) {
        addError(subjectId, 'INVALID_ENUM', `${loc}.completeness`, `Invalid completeness "${String(ex.completeness)}".`);
      } else {
        examCompletenessCounts[ex.completeness] += 1;
      }
      if (!VALID_EXAM_KEY_STATUSES.has(ex.answerKeyStatus)) {
        addError(subjectId, 'INVALID_ENUM', `${loc}.answerKeyStatus`, `Invalid answerKeyStatus "${String(ex.answerKeyStatus)}".`);
      }
      if (!VALID_EXAM_SOURCE_TYPES.has(ex.sourceType)) {
        addError(subjectId, 'INVALID_ENUM', `${loc}.sourceType`, `Invalid OriginalExam.sourceType "${String(ex.sourceType)}".`);
      }

      const srcMat = materialMap.get(ex.sourceMaterialId);
      if (!srcMat) {
        addError(subjectId, 'BROKEN_SOURCE_REF', `${loc}.sourceMaterialId`, `sourceMaterialId "${String(ex.sourceMaterialId)}" not found in materials.json.`);
        brokenSourceLinks += 1;
      } else {
        const checkPage = (field) => {
          const p = ex[field];
          if (p === undefined || p === null) return;
          if (!isPosInt(p) || (typeof srcMat.pageCount === 'number' && srcMat.pageCount > 0 && p > srcMat.pageCount)) {
            addError(subjectId, 'PDF_PAGE_OUT_OF_RANGE', `${loc}.${field}`, `${field} ${String(p)} out of range for material "${ex.sourceMaterialId}" (pageCount=${String(srcMat.pageCount)}).`);
            brokenSourceLinks += 1;
          }
        };
        checkPage('pdfPageStart');
        checkPage('pdfPageEnd');
        if (isPosInt(ex.pdfPageStart) && isPosInt(ex.pdfPageEnd) && ex.pdfPageEnd < ex.pdfPageStart) {
          addError(subjectId, 'INVALID_PAGE_RANGE', `${loc}.pdfPageEnd`, `pdfPageEnd (${ex.pdfPageEnd}) < pdfPageStart (${ex.pdfPageStart}).`);
        }
      }

      if (!Array.isArray(ex.questionOrder)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.questionOrder`, 'OriginalExam.questionOrder must be an array.');
      } else {
        if (ex.actualQuestionCount !== ex.questionOrder.length) {
          addError(
            subjectId,
            'EXAM_COUNT_MISMATCH',
            `${loc}.actualQuestionCount`,
            `actualQuestionCount (${String(ex.actualQuestionCount)}) !== questionOrder.length (${ex.questionOrder.length}).`,
          );
        }
        const seenInExam = new Set();
        ex.questionOrder.forEach((qid, qIdx) => {
          const qLoc = `${loc}.questionOrder[${qIdx}]`;
          if (seenInExam.has(qid)) {
            addError(subjectId, 'DUPLICATE_EXAM_QUESTION', qLoc, `Duplicate question id "${String(qid)}" inside exam "${ex.id}".`);
            return;
          }
          seenInExam.add(qid);

          const q = questionMap.get(qid);
          if (!q) {
            addError(subjectId, 'BROKEN_QUESTION_REF', qLoc, `questionId "${String(qid)}" in exam "${ex.id}" does not exist in questions.json.`);
            return;
          }
          // STRICT ANTI-CONTAMINATION CHECK
          if (q.sourceType === 'GENERATED_PRACTICE') {
            addError(
              subjectId,
              'EXAM_CONTAMINATION',
              qLoc,
              `Anti-contamination violation: OriginalExam "${ex.id}" contains GENERATED_PRACTICE question "${qid}".`,
            );
            examContaminations += 1;
          }
          if (questionExamSets.has(qid)) {
            questionExamSets.get(qid).add(ex.id);
          }
          if (Array.isArray(q.originalExamRefs) && !q.originalExamRefs.some((r) => isPlainObject(r) && r.examId === ex.id)) {
            addWarning(
              subjectId,
              'MISSING_EXAM_BACKLINK',
              qLoc,
              `Question "${qid}" is in exam "${ex.id}" questionOrder but missing matching originalExamRefs entry.`,
            );
          }
        });
      }
    });

    // 7. Validate cheatsheets
    const csGroupIds = new Set();
    const csEntryIds = new Set();
    cheatsheets.forEach((cs, idx) => {
      const loc = `cheatsheets.json[${idx}]`;
      if (!isPlainObject(cs)) {
        addError(subjectId, 'INVALID_RECORD', loc, 'CheatSheet must be an object.');
        return;
      }
      registerGlobalId('cheatsheets', cs.id, subjectId, `${loc}.id`);
      if (cs.subjectId !== subjectId) {
        addError(subjectId, 'SUBJECT_MISMATCH', `${loc}.subjectId`, `Expected "${subjectId}", got "${String(cs.subjectId)}".`);
      }
      if (cs.chapterId !== undefined && !chapterMap.has(cs.chapterId)) {
        addError(subjectId, 'BROKEN_CHAPTER_REF', `${loc}.chapterId`, `chapterId "${String(cs.chapterId)}" not found in chapters.json.`);
      }
      if (!isNonEmptyString(cs.title)) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.title`, 'CheatSheet.title is required.');
      }
      if (!Array.isArray(cs.groups) || cs.groups.length < 1) {
        addError(subjectId, 'MISSING_FIELD', `${loc}.groups`, 'CheatSheet must have >= 1 group.');
        return;
      }
      cs.groups.forEach((grp, gIdx) => {
        const gLoc = `${loc}.groups[${gIdx}]`;
        if (!isPlainObject(grp)) {
          addError(subjectId, 'INVALID_RECORD', gLoc, 'CheatSheetGroup must be an object.');
          return;
        }
        if (!isStableId(grp.id)) {
          addError(subjectId, 'INVALID_ID', `${gLoc}.id`, `Invalid group id "${String(grp.id)}".`);
        } else if (csGroupIds.has(grp.id)) {
          addError(subjectId, 'DUPLICATE_ID', `${gLoc}.id`, `Duplicate cheatsheet group id "${grp.id}".`);
        } else {
          csGroupIds.add(grp.id);
        }
        if (grp.topicId !== undefined && !topicMap.has(grp.topicId)) {
          addError(subjectId, 'BROKEN_TOPIC_REF', `${gLoc}.topicId`, `topicId "${String(grp.topicId)}" not found in topics.`);
        }
        if (!Array.isArray(grp.entries) || grp.entries.length < 1) {
          addError(subjectId, 'MISSING_FIELD', `${gLoc}.entries`, 'CheatSheetGroup must have >= 1 entry.');
          return;
        }
        grp.entries.forEach((ent, eIdx) => {
          const eLoc = `${gLoc}.entries[${eIdx}]`;
          if (!isPlainObject(ent)) {
            addError(subjectId, 'INVALID_RECORD', eLoc, 'CheatSheetEntry must be an object.');
            return;
          }
          if (!isStableId(ent.id)) {
            addError(subjectId, 'INVALID_ID', `${eLoc}.id`, `Invalid entry id "${String(ent.id)}".`);
          } else if (csEntryIds.has(ent.id)) {
            addError(subjectId, 'DUPLICATE_ID', `${eLoc}.id`, `Duplicate cheatsheet entry id "${ent.id}".`);
          } else {
            csEntryIds.add(ent.id);
          }
          if (!isNonEmptyString(ent.title) || !isNonEmptyString(ent.body)) {
            addError(subjectId, 'MISSING_FIELD', eLoc, 'CheatSheetEntry requires non-empty title and body.');
          }
          if (ent.figureRef !== undefined) validateFigureRef(ent.figureRef, `${eLoc}.figureRef`);
          if (ent.sourceRef !== undefined) validateSourceRef(ent.sourceRef, `${eLoc}.sourceRef`);
        });
      });
    });

    // 8. Validate flashcards
    flashcards.forEach((fc, idx) => {
      const loc = `flashcards.json[${idx}]`;
      if (!isPlainObject(fc)) {
        addError(subjectId, 'INVALID_RECORD', loc, 'Flashcard must be an object.');
        return;
      }
      registerGlobalId('flashcards', fc.id, subjectId, `${loc}.id`);
      if (fc.subjectId !== subjectId) {
        addError(subjectId, 'SUBJECT_MISMATCH', `${loc}.subjectId`, `Expected "${subjectId}", got "${String(fc.subjectId)}".`);
      }
      if (!chapterMap.has(fc.chapterId)) {
        addError(subjectId, 'BROKEN_CHAPTER_REF', `${loc}.chapterId`, `chapterId "${String(fc.chapterId)}" not found in chapters.json.`);
      }
      if (!topicMap.has(fc.topicId)) {
        addError(subjectId, 'BROKEN_TOPIC_REF', `${loc}.topicId`, `topicId "${String(fc.topicId)}" not found in chapters.json topics.`);
      }
      if (!VALID_FLASHCARD_KINDS.has(fc.kind)) {
        addError(subjectId, 'INVALID_ENUM', `${loc}.kind`, `Invalid flashcard kind "${String(fc.kind)}".`);
      }
      if (!isNonEmptyString(fc.front) || !isNonEmptyString(fc.back)) {
        addError(subjectId, 'MISSING_FIELD', loc, 'Flashcard requires non-empty front and back.');
      }
      if (fc.figureRef !== undefined) validateFigureRef(fc.figureRef, `${loc}.figureRef`);
      if (fc.sourceRef !== undefined) validateSourceRef(fc.sourceRef, `${loc}.sourceRef`);
    });

    // 9. Validate manifest & declared counts
    if (manifest.subjectId !== subjectId) {
      addError(subjectId, 'SUBJECT_MISMATCH', 'manifest.json.subjectId', `Expected "${subjectId}", got "${String(manifest.subjectId)}".`);
    }
    for (const f of ['schemaVersion', 'courseCode', 'nameVi', 'nameEn', 'shortName', 'description', 'packVersion', 'updatedAt']) {
      if (!isNonEmptyString(manifest[f])) {
        addError(subjectId, 'MISSING_FIELD', `manifest.json.${f}`, `manifest.${f} is required.`);
      }
    }
    if (isNonEmptyString(manifest.schemaVersion) && !VALID_SCHEMA_VERSIONS.has(manifest.schemaVersion)) {
      addError(
        subjectId,
        'INVALID_SCHEMA_VERSION',
        'manifest.json.schemaVersion',
        `Unsupported manifest.schemaVersion "${manifest.schemaVersion}". Expected one of: ${Array.from(VALID_SCHEMA_VERSIONS).join(', ')}.`,
      );
    }
    if (!isPlainObject(manifest.shards)) {
      addError(subjectId, 'MISSING_FIELD', 'manifest.json.shards', 'manifest.shards object is required.');
    } else {
      for (const shardFile of REQUIRED_SHARDS) {
        const key = shardFile.replace(/\.json$/, '');
        if (!isNonEmptyString(manifest.shards[key])) {
          addError(subjectId, 'MISSING_FIELD', `manifest.json.shards.${key}`, `manifest.shards.${key} is required.`);
        }
      }
    }
    if (isPlainObject(manifest.defaultMockBlueprint) && isPlainObject(manifest.defaultMockBlueprint.chapterQuotas)) {
      for (const [cid, quota] of Object.entries(manifest.defaultMockBlueprint.chapterQuotas)) {
        if (!chapterMap.has(cid)) {
          addError(subjectId, 'BROKEN_CHAPTER_REF', `manifest.json.defaultMockBlueprint.chapterQuotas.${cid}`, `chapterId "${cid}" not found in chapters.json.`);
        }
        if (!isNonNegInt(quota)) {
          addError(subjectId, 'INVALID_FIELD', `manifest.json.defaultMockBlueprint.chapterQuotas.${cid}`, 'Chapter quota must be a non-negative integer.');
        }
      }
    }

    const expectedCounts = {
      chapters: chapters.length,
      topics: topicMap.size,
      lessons: lessons.length,
      questions: questions.length,
      exams: exams.length,
      cheatsheets: cheatsheets.length,
      flashcards: flashcards.length,
      materials: materials.length,
      contexts: contexts.length,
    };

    if (!isPlainObject(manifest.counts)) {
      addError(subjectId, 'MISSING_FIELD', 'manifest.json.counts', 'manifest.counts object is required.');
    } else {
      for (const [key, actual] of Object.entries(expectedCounts)) {
        if (manifest.counts[key] !== actual) {
          addError(
            subjectId,
            'MANIFEST_COUNT_MISMATCH',
            `manifest.json.counts.${key}`,
            `Declared ${key}=${String(manifest.counts[key])}, actual=${actual}.`,
          );
        }
      }
      const mv = manifest.counts.questionsByVerification;
      if (!isPlainObject(mv)) {
        addError(subjectId, 'MISSING_FIELD', 'manifest.json.counts.questionsByVerification', 'Missing questionsByVerification breakdown.');
      } else {
        for (const [status, actual] of Object.entries(verificationCounts)) {
          if (mv[status] !== actual) {
            addError(
              subjectId,
              'MANIFEST_COUNT_MISMATCH',
              `manifest.json.counts.questionsByVerification.${status}`,
              `Declared ${status}=${String(mv[status])}, actual=${actual}.`,
            );
          }
        }
      }
      const ms = manifest.counts.questionsBySourceType;
      if (!isPlainObject(ms)) {
        addError(subjectId, 'MISSING_FIELD', 'manifest.json.counts.questionsBySourceType', 'Missing questionsBySourceType breakdown.');
      } else {
        for (const [st, actual] of Object.entries(sourceTypeCounts)) {
          if (ms[st] !== actual) {
            addError(
              subjectId,
              'MANIFEST_COUNT_MISMATCH',
              `manifest.json.counts.questionsBySourceType.${st}`,
              `Declared ${st}=${String(ms[st])}, actual=${actual}.`,
            );
          }
        }
      }
    }

    // Multi-exam duplicate appearance stats
    let multiExamQuestions = 0;
    let multiExamDuplicateAppearances = 0;
    for (const examSet of questionExamSets.values()) {
      if (examSet.size >= 2) {
        multiExamQuestions += 1;
        multiExamDuplicateAppearances += examSet.size - 1;
      }
    }

    const generatedQuestions = sourceTypeCounts.GENERATED_PRACTICE;
    const sourceQuestions = questions.length - generatedQuestions;

    subjectSummaries.push({
      subjectId,
      status: 'VALIDATED',
      uniqueQuestions: questions.length,
      sourceQuestions,
      generatedQuestions,
      verification: verificationCounts,
      sourceTypes: sourceTypeCounts,
      multiExamQuestions,
      multiExamDuplicateAppearances,
      exams: {
        total: exams.length,
        COMPLETE: examCompletenessCounts.COMPLETE,
        PARTIAL: examCompletenessCounts.PARTIAL,
        EXCERPT: examCompletenessCounts.EXCERPT,
      },
      chapters: chapters.length,
      topics: topicMap.size,
      lessons: lessons.length,
      flashcards: flashcards.length,
      cheatsheets: cheatsheets.length,
      materials: materials.length,
      contexts: contexts.length,
      brokenSourceLinks,
      missingFigures,
      examContaminations,
    });
  }

  const ok = errors.length === 0;
  const payload = {
    ok,
    checkedAt: new Date().toISOString(),
    packsDir: path.relative(cwd, packsRoot) || '.',
    allowPartial: opts.allowPartial,
    requestedSubjects: opts.subjects,
    skippedSubjects,
    summaries: subjectSummaries,
    totals: {
      subjectsValidated: subjectSummaries.filter((s) => s.status === 'VALIDATED').length,
      uniqueQuestions: subjectSummaries.reduce((a, s) => a + s.uniqueQuestions, 0),
      sourceQuestions: subjectSummaries.reduce((a, s) => a + s.sourceQuestions, 0),
      generatedQuestions: subjectSummaries.reduce((a, s) => a + s.generatedQuestions, 0),
      verified: subjectSummaries.reduce((a, s) => a + s.verification.VERIFIED, 0),
      provisional: subjectSummaries.reduce((a, s) => a + s.verification.PROVISIONAL, 0),
      conflicting: subjectSummaries.reduce((a, s) => a + s.verification.CONFLICTING, 0),
      unverified: subjectSummaries.reduce((a, s) => a + s.verification.UNVERIFIED, 0),
      multiExamQuestions: subjectSummaries.reduce((a, s) => a + s.multiExamQuestions, 0),
      multiExamDuplicateAppearances: subjectSummaries.reduce(
        (a, s) => a + s.multiExamDuplicateAppearances,
        0,
      ),
      exams: subjectSummaries.reduce((a, s) => a + s.exams.total, 0),
      lessons: subjectSummaries.reduce((a, s) => a + s.lessons, 0),
      flashcards: subjectSummaries.reduce((a, s) => a + s.flashcards, 0),
      cheatsheets: subjectSummaries.reduce((a, s) => a + s.cheatsheets, 0),
      materials: subjectSummaries.reduce((a, s) => a + s.materials, 0),
      brokenSourceLinks: subjectSummaries.reduce((a, s) => a + s.brokenSourceLinks, 0),
      missingFigures: subjectSummaries.reduce((a, s) => a + s.missingFigures, 0),
      examContaminations: subjectSummaries.reduce((a, s) => a + s.examContaminations, 0),
      errorCount: errors.length,
      warningCount: warnings.length,
    },
    errors,
    warnings,
  };

  if (opts.json) {
    console.log(JSON.stringify(payload, null, 2));
    process.exit(ok ? 0 : 1);
  }

  console.log('=== Exam Studio Content Pack Validation ===\n');

  if (subjectSummaries.length > 0) {
    const headers = [
      'Subject',
      'Unique Q',
      'Source Q',
      'VER',
      'PROV',
      'CONF',
      'UNVER',
      'Gen Q',
      'DupRefs',
      'Exams(C/P/E)',
      'Lessons',
      'Cards',
      'Sheets',
      'Mats',
      'BrokenSrc',
    ];
    const alignments = [
      'left',
      'right',
      'right',
      'right',
      'right',
      'right',
      'right',
      'right',
      'right',
      'right',
      'right',
      'right',
      'right',
      'right',
      'right',
    ];
    const rows = subjectSummaries.map((s) => [
      s.subjectId.toUpperCase() + (s.status === 'LOAD_FAILED' ? ' (!)' : ''),
      s.uniqueQuestions,
      s.sourceQuestions,
      s.verification.VERIFIED,
      s.verification.PROVISIONAL,
      s.verification.CONFLICTING,
      s.verification.UNVERIFIED,
      s.generatedQuestions,
      `${s.multiExamQuestions} (+${s.multiExamDuplicateAppearances})`,
      `${s.exams.COMPLETE}/${s.exams.PARTIAL}/${s.exams.EXCERPT}`,
      s.lessons,
      s.flashcards,
      s.cheatsheets,
      s.materials,
      s.brokenSourceLinks,
    ]);
    const t = payload.totals;
    const totalC = subjectSummaries.reduce((a, s) => a + s.exams.COMPLETE, 0);
    const totalP = subjectSummaries.reduce((a, s) => a + s.exams.PARTIAL, 0);
    const totalE = subjectSummaries.reduce((a, s) => a + s.exams.EXCERPT, 0);
    rows.push([
      'TOTAL',
      t.uniqueQuestions,
      t.sourceQuestions,
      t.verified,
      t.provisional,
      t.conflicting,
      t.unverified,
      t.generatedQuestions,
      `${t.multiExamQuestions} (+${t.multiExamDuplicateAppearances})`,
      `${totalC}/${totalP}/${totalE}`,
      t.lessons,
      t.flashcards,
      t.cheatsheets,
      t.materials,
      t.brokenSourceLinks,
    ]);
    console.log(formatTable(headers, rows, alignments));
    console.log('');
  } else {
    console.log('No subject pack directories were validated.');
    if (skippedSubjects.length > 0) {
      console.log(`Skipped (--allow-partial): ${skippedSubjects.join(', ')}`);
    }
    console.log('');
  }

  if (warnings.length > 0) {
    console.log(`Warnings (${warnings.length}):`);
    for (const w of warnings.slice(0, opts.maxErrors)) {
      console.log(`  [WARN]  [${w.subjectId}] ${w.code} @ ${w.location}: ${w.message}`);
    }
    if (warnings.length > opts.maxErrors) {
      console.log(`  ... and ${warnings.length - opts.maxErrors} more warnings (use --json for full list).`);
    }
    console.log('');
  }

  if (errors.length > 0) {
    console.log(`Errors (${errors.length}):`);
    for (const e of errors.slice(0, opts.maxErrors)) {
      console.log(`  [ERROR] [${e.subjectId}] ${e.code} @ ${e.location}: ${e.message}`);
    }
    if (errors.length > opts.maxErrors) {
      console.log(`  ... and ${errors.length - opts.maxErrors} more errors (use --json for full list).`);
    }
    console.log('');
  }

  console.log(
    `Result: ${ok ? 'PASS' : 'FAIL'} — ${errors.length} error(s), ${warnings.length} warning(s), ${payload.totals.brokenSourceLinks} broken source link(s), ${payload.totals.examContaminations} exam contamination(s).`,
  );

  process.exit(ok ? 0 : 1);
}

main();
