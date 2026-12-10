#!/usr/bin/env node
/**
 * Independent deep content quality verifier for Exam Studio v1.0 (Task W4-VERIFY-TOOLS).
 *
 * Audits `public/packs/{it3190,it3180,it3120}/*.json` (and optionally `--smoke-fixture`):
 *   a. KaTeX render check (`throwOnError: true`, `strict: false`) matching `src/core/utils/markdown.ts` currency guard
 *   b. Unicode / PUA glyph / control-char / pdfTeX kerning artifact scan
 *   c. Hint-1 spoiler check (`REG-015`) & anti-shuffle hardcoded option letter check (`REG-016`)
 *   d. Boilerplate / shallow explanation & missing `optionExplanations` check
 *   e. Duplicate option text, answer-key integrity & intra-subject stem duplicate check
 *   f. Broken figure links (magic-byte verified) & unused `public/figures/` disk report
 *   g. Source `materialId` + `1 <= pdfPage <= pageCount` bounds check
 *   h. Anti-contamination (`GENERATED_PRACTICE` forbidden in `exams.json`) & raw PII scan
 *
 * Usage:
 *   node scripts/audit_content_quality.mjs --allow-partial
 *   node scripts/audit_content_quality.mjs --subject it3180 --json
 *   node --experimental-strip-types scripts/audit_content_quality.mjs --smoke-fixture
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import katex from 'katex';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const WORKSPACE = path.resolve(__dirname, '..');
const PUBLIC_DIR = path.join(WORKSPACE, 'public');
const PACKS_DIR = path.join(PUBLIC_DIR, 'packs');
const FIGURES_DIR = path.join(PUBLIC_DIR, 'figures');

const ALL_SUBJECTS = ['it3190', 'it3180', 'it3120', 'it3100'];
const BASELINE_SUBJECTS = ['it3190', 'it3180', 'it3120'];
const REQUIRED_SHARDS = [
  'manifest',
  'chapters',
  'lessons',
  'questions',
  'exams',
  'cheatsheets',
  'flashcards',
  'materials',
  'contexts',
];

// ============================================================================
// Exact Pandoc/KaTeX boundary parser matching `src/core/utils/markdown.ts`
// ============================================================================

function isWhitespace(ch) {
  return ch === ' ' || ch === '\t' || ch === '\n' || ch === '\r';
}

function isAsciiDigit(ch) {
  const code = ch.charCodeAt(0);
  return code >= 48 && code <= 57;
}

function isEscaped(input, index) {
  let backslashes = 0;
  let pos = index - 1;
  while (pos >= 0 && input[pos] === '\\') {
    backslashes += 1;
    pos -= 1;
  }
  return backslashes % 2 === 1;
}

function countRun(input, start, ch) {
  let len = 0;
  while (start + len < input.length && input[start + len] === ch) {
    len += 1;
  }
  return len;
}

function findCodeSpanEnd(input, openIdx) {
  const tickLen = countRun(input, openIdx, '`');
  let cursor = openIdx + tickLen;
  while (cursor < input.length) {
    if (input[cursor] === '`') {
      const runLen = countRun(input, cursor, '`');
      if (runLen === tickLen) {
        return cursor + runLen;
      }
      cursor += runLen;
    } else {
      cursor += 1;
    }
  }
  return -1;
}

function findDoubleDollarEnd(input, openIdx) {
  let cursor = openIdx + 2;
  while (cursor < input.length - 1) {
    if (input[cursor] === '$' && input[cursor + 1] === '$' && !isEscaped(input, cursor)) {
      return cursor;
    }
    cursor += 1;
  }
  return -1;
}

function findInlineMathEnd(input, openIdx) {
  if (input[openIdx] !== '$' || isEscaped(input, openIdx)) return -1;
  const afterOpen = input[openIdx + 1];
  if (afterOpen === undefined || afterOpen === '$' || isWhitespace(afterOpen)) return -1;
  const beforeOpen = openIdx > 0 ? input[openIdx - 1] : undefined;
  if (beforeOpen !== undefined && isAsciiDigit(beforeOpen)) return -1;

  for (let j = openIdx + 1; j < input.length; j += 1) {
    if (input[j] === '\n' && input[j + 1] === '\n') return -1;
    if (input[j] === '$' && !isEscaped(input, j)) {
      const afterClose = input[j + 1];
      if (afterClose === '$') return -1;
      const beforeClose = input[j - 1];
      if (beforeClose === undefined || isWhitespace(beforeClose)) return -1;
      if (afterClose !== undefined && isAsciiDigit(afterClose)) return -1;
      if (j === openIdx + 1) return -1;
      return j;
    }
  }
  return -1;
}

/**
 * Strip fenced code blocks (` ``` ` / ` ~~~ `) line-by-line so code snippets aren't audited as prose math.
 */
function stripFencedCodeBlocks(input) {
  const lines = input.split('\n');
  const out = [];
  let inFence = false;
  let fenceChar = '';
  let fenceLen = 0;
  for (const line of lines) {
    const m = /^\s*(`{3,}|~{3,})/.exec(line);
    if (!inFence && m) {
      inFence = true;
      fenceChar = m[1][0];
      fenceLen = m[1].length;
      continue;
    }
    if (inFence && m && m[1][0] === fenceChar && m[1].length >= fenceLen && line.trim().length === m[1].length) {
      inFence = false;
      continue;
    }
    if (!inFence) out.push(line);
  }
  return out.join('\n');
}

/**
 * Extract all `$$...$$` and `$...$` segments respecting code spans & currency rules.
 */
function extractMathSegments(raw) {
  const input = stripFencedCodeBlocks(raw);
  const segs = [];
  let i = 0;
  while (i < input.length) {
    const ch = input[i];
    if (ch === '`') {
      const end = findCodeSpanEnd(input, i);
      if (end !== -1) {
        i = end;
        continue;
      }
    }
    if (ch === '$' && !isEscaped(input, i)) {
      if (input[i + 1] === '$') {
        const end = findDoubleDollarEnd(input, i);
        if (end !== -1) {
          segs.push({ displayMode: true, expr: input.slice(i + 2, end) });
          i = end + 2;
          continue;
        }
      } else {
        const end = findInlineMathEnd(input, i);
        if (end !== -1) {
          const expr = input.slice(i + 1, end);
          // Additional currency sanity guard: `$10 and $20` or `$5 - $10` won't slip past if plain prose words exist between pure numbers
          const looksCurrencySpan = /^\d+(?:[.,]\d+)?\s+(?:and|or|to|và|hoặc|đến|–|-)\s+$/i.test(expr);
          if (!looksCurrencySpan) {
            segs.push({ displayMode: false, expr });
          }
          i = end + 1;
          continue;
        }
      }
    }
    i += 1;
  }
  return segs;
}

// ============================================================================
// Normalization, PII, Unicode & Artifact Regexes
// ============================================================================

// eslint-disable-next-line no-misleading-character-class
const ZERO_WIDTH_RE = /[\u200B\u200C\u200D\uFEFF]/;
const PUA_GLYPH_RE = /[\uE000-\uF8FF]/;
const REPLACEMENT_CHAR_RE = /\uFFFD/;
// Exclude \t (0x09), \n (0x0A), \r (0x0D) — separately inspect REG-017 JSON-escaped control chars \x08 (\b), \x0C (\f), \x09 (\t)
// eslint-disable-next-line no-control-regex
const BROKEN_CTRL_RE = /[\u0000-\u0008\u000B\u000C\u000E-\u001F]/;
// eslint-disable-next-line no-control-regex
const LATEX_CTRL_LEAK_RE = /(?:\u000C(?:rac|orall)|\u0008(?:eta|egin|inom|oldsymbol|f)|\u0009(?:ext|heta|imes|au|o|op|riangle|an))/;

// Heuristic pdfTeX missing-space Vietnamese kerning detector (e.g. `nghệphần`, `sửdụng`, `hệthống`, `đểbiểu`)
// Vietnamese diacritic vowels can NEVER be directly followed by a consonant cluster starting a new word without space
// (valid Vietnamese codas are only: c, ch, m, n, ng, nh, p, t).
const PDFTEX_KERNING_RE =
  /[àáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ](?:[bdfghjklqrsvwxzđ]|(?:c(?![h\s.,;:!?)"'\]}/-])|t(?![\s.,;:!?)"'\]}/-])|p(?![\s.,;:!?)"'\]}/-])|m(?![\s.,;:!?)"'\]}/-])|n(?![gh\s.,;:!?)"'\]}/-])))[a-zàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]/i;

const HINT1_DIRECT_SPOILER_RE =
  /(?:đáp án(?:\s+đúng)?\s*(?:là|:)\s*[A-F]\b|chọn(?:\s+ngay)?\s+(?:đáp án|phương án|câu)\s+[A-F]\b|câu trả lời(?:\s+đúng)?\s*(?:là|:)\s*[A-F]\b|the correct answer is\b|choose option\s+[A-F]\b)/i;

const HARDCODED_LETTER_REF_RE =
  /(?:[Cc]họn\s+(?:[Đđ]áp án|[Pp]hương án)\s+[A-F](?![\p{L}\p{N}])|[Đđ]áp án\s+[A-F](?![\p{L}\p{N}])\s+(?:là\s+)?đúng|[Pp]hương án\s+[A-F](?![\p{L}\p{N}])\s+(?:là\s+)?đúng)/u;

const LAZY_BOILERPLATE_RE =
  /^(?:đáp án(?:\s+đúng)?\s*(?:theo|từ|dựa vào)\s*(?:khóa|key|lms|moodle|đề gốc|bảng đáp án|hệ thống|barem|amc)[\s.!]*|xem đáp án(?:\s+gốc)?[\s.!]*|correct per (?:official )?key[\s.!]*|tbd|todo|\.{2,}|—|-)$/i;

const EMAIL_RE = /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g;
const PHONE_RE = /(?<!\d)(?:\+?84|0)(?:[ .-]?)([35789]\d(?:[ .-]?\d{3,4}){2})(?!\d)/g;
const MSSV_RE = /(?<!\d)(20(?:1[4-9]|2[0-6])\d{4})(?!\d)/g;
const LMS_TOKEN_RE = /(?:attempt=\d+|fbclid=[A-Za-z0-9_-]{6,}|responsepage\.aspx\?id=[A-Za-z0-9_-]{8,}|Downloaded by\s+(?!<name>|\[REDACTED)\S+)/i;

function isHexChar(ch) {
  return ch !== undefined && /[0-9a-fA-F]/.test(ch);
}

function isLikelyDate8(v) {
  const mm = Number(v.slice(4, 6));
  const dd = Number(v.slice(6, 8));
  return mm >= 1 && mm <= 12 && dd >= 1 && dd <= 31;
}

function normText(s) {
  return String(s || '')
    .normalize('NFC')
    .toLowerCase()
    .replace(/đ/g, 'd')
    .normalize('NFD')
    .replace(/\p{Mn}/gu, '')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

/**
 * Normalize option text for duplicate detection while preserving case,
 * operators, and punctuation that carry semantic meaning in code/math options
 * (e.g. `C` vs `C++` vs `C#`, `-1` vs `1`, `if` vs `IF`, `int...` vs `int`).
 */
function normOptionText(s) {
  return String(s || '')
    .normalize('NFC')
    .replace(/\s+/g, ' ')
    .trim();
}

function jaccard(setA, setB) {
  if (setA.size === 0 && setB.size === 0) return 0;
  let inter = 0;
  for (const x of setA) if (setB.has(x)) inter += 1;
  return inter / (setA.size + setB.size - inter);
}

function checkImageMagic(filePath) {
  const stat = fs.statSync(filePath);
  if (stat.size === 0) return { ok: false, reason: 'empty_0_bytes' };
  const fd = fs.openSync(filePath, 'r');
  try {
    const buf = Buffer.alloc(Math.min(64, stat.size));
    fs.readSync(fd, buf, 0, buf.length, 0);
    if (buf.length >= 8 && buf[0] === 0x89 && buf[1] === 0x50 && buf[2] === 0x4e && buf[3] === 0x47) {
      return { ok: true, kind: 'png', size: stat.size };
    }
    if (buf.length >= 3 && buf[0] === 0xff && buf[1] === 0xd8 && buf[2] === 0xff) {
      return { ok: true, kind: 'jpeg', size: stat.size };
    }
    if (buf.length >= 12 && buf.subarray(0, 4).toString('ascii') === 'RIFF' && buf.subarray(8, 12).toString('ascii') === 'WEBP') {
      return { ok: true, kind: 'webp', size: stat.size };
    }
    if (buf.length >= 6 && (buf.subarray(0, 6).toString('ascii') === 'GIF87a' || buf.subarray(0, 6).toString('ascii') === 'GIF89a')) {
      return { ok: true, kind: 'gif', size: stat.size };
    }
    const headTxt = buf.toString('utf8').trimStart();
    if (headTxt.startsWith('<svg') || headTxt.startsWith('<?xml')) {
      return { ok: true, kind: 'svg', size: stat.size };
    }
    return { ok: false, reason: 'invalid_image_magic_bytes' };
  } finally {
    fs.closeSync(fd);
  }
}

function listFilesRecursive(dir) {
  if (!fs.existsSync(dir)) return [];
  const results = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.name === '.DS_Store') continue;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      results.push(...listFilesRecursive(full));
    } else if (entry.isFile()) {
      results.push(full);
    }
  }
  return results;
}

// ============================================================================
// Core Pack Auditor
// ============================================================================

function createIssueCollector(maxExamples) {
  const counts = { ERROR: 0, WARN: 0, INFO: 0 };
  const byCheck = {};
  const samples = {};

  function add(severity, check, location, detail) {
    counts[severity] += 1;
    const key = `${severity}:${check}`;
    byCheck[key] = (byCheck[key] || 0) + 1;
    if (!samples[key]) samples[key] = [];
    if (samples[key].length < maxExamples) {
      samples[key].push({ location, detail });
    }
  }

  return { counts, byCheck, samples, add };
}

function auditPack(subjectId, pack, collector, options) {
  const metrics = {
    subjectId,
    presentShards: Object.keys(pack).filter((k) => pack[k] !== null),
    missingShards: REQUIRED_SHARDS.filter((k) => pack[k] === null),
    katexExpressionsTested: 0,
    katexErrors: 0,
    questionsCount: Array.isArray(pack.questions) ? pack.questions.length : 0,
    lessonsCount: Array.isArray(pack.lessons) ? pack.lessons.length : 0,
    examsCount: Array.isArray(pack.exams) ? pack.exams.length : 0,
    cheatsheetsCount: Array.isArray(pack.cheatsheets) ? pack.cheatsheets.length : 0,
    flashcardsCount: Array.isArray(pack.flashcards) ? pack.flashcards.length : 0,
    materialsCount: Array.isArray(pack.materials) ? pack.materials.length : 0,
    contextsCount: Array.isArray(pack.contexts) ? pack.contexts.length : 0,
    figuresReferenced: 0,
    figuresOnDisk: 0,
    figuresOnDiskBytes: 0,
    figuresUnreferenced: 0,
    trueStemDuplicatePairs: 0,
    genericStemCollisionGroups: 0,
  };

  if (metrics.missingShards.length > 0 && !options.allowPartial && !options.isSmoke) {
    for (const sh of metrics.missingShards) {
      collector.add('ERROR', 'MISSING_SHARD', `${subjectId}/${sh}.json`, 'Required subject pack shard is missing.');
    }
  }

  // Helper: scan any prose string for (a) KaTeX, (b) Unicode/control/kerning, (h) PII
  function auditString(text, loc, opts = {}) {
    if (typeof text !== 'string' || text.length === 0) return;
    const { isRawLatex = false, skipKerning = false } = opts;

    // (b) Unicode / control / glyph artifacts
    if (ZERO_WIDTH_RE.test(text)) {
      collector.add('WARN', 'UNICODE_ZERO_WIDTH', loc, 'Contains zero-width / BOM char (U+200B/200C/200D/FEFF).');
    }
    if (PUA_GLYPH_RE.test(text)) {
      collector.add('WARN', 'UNICODE_PUA_GLYPH', loc, 'Contains Private Use Area icon glyph (U+E000–U+F8FF).');
    }
    if (REPLACEMENT_CHAR_RE.test(text)) {
      collector.add('ERROR', 'UNICODE_REPLACEMENT_CHAR', loc, 'Contains U+FFFD replacement character (broken encoding).');
    }
    if (LATEX_CTRL_LEAK_RE.test(text)) {
      collector.add('ERROR', 'LATEX_JSON_ESCAPE_BUG', loc, 'Likely unescaped JSON backslash in LaTeX (\\f/\\b/\\t turned into control char, REG-017).');
    } else if (BROKEN_CTRL_RE.test(text)) {
      collector.add('ERROR', 'CONTROL_CHAR', loc, 'Contains invalid ASCII control character (0x00–0x1F).');
    }

    if (!skipKerning && !isRawLatex) {
      const proseOnly = stripFencedCodeBlocks(text).replace(/`[^`]*`/g, ' ').replace(/\$\$[\s\S]*?\$\$/g, ' ').replace(/\$[^$\n]+\$/g, ' ');
      const km = PDFTEX_KERNING_RE.exec(proseOnly);
      if (km) {
        const s = Math.max(0, km.index - 8);
        const e = Math.min(proseOnly.length, km.index + 16);
        const snippet = proseOnly.slice(s, e).replace(/\s+/g, ' ');
        // Filter out URLs/emails/markdown tokens/foreign accents
        if (!/https?:\/\/|@|\\/.test(snippet)) {
          collector.add('INFO', 'PDFTEX_KERNING_CANDIDATE', loc, `Check missing space around "${snippet}"`);
        }
      }
    }

    // (a) KaTeX render check
    if (isRawLatex) {
      metrics.katexExpressionsTested += 1;
      try {
        katex.renderToString(text, { throwOnError: true, strict: false, displayMode: true });
      } catch (err) {
        metrics.katexErrors += 1;
        collector.add('ERROR', 'KATEX_RENDER_ERROR', loc, `${String(err.message || err).slice(0, 140)} | expr="${text.slice(0, 80)}"`);
      }
    } else if (text.includes('$')) {
      const segs = extractMathSegments(text);
      for (const seg of segs) {
        metrics.katexExpressionsTested += 1;
        try {
          katex.renderToString(seg.expr, { throwOnError: true, strict: false, displayMode: seg.displayMode });
        } catch (err) {
          metrics.katexErrors += 1;
          collector.add('ERROR', 'KATEX_RENDER_ERROR', loc, `${String(err.message || err).slice(0, 140)} | expr="${seg.expr.slice(0, 80)}"`);
        }
      }
    }

    // (h) Raw PII scan (never echo raw matched PII!)
    if (EMAIL_RE.test(text)) {
      EMAIL_RE.lastIndex = 0;
      const matches = text.match(EMAIL_RE) || [];
      const realEmails = matches.filter((m) => !/@(?:example\.com|domain\.com|test\.com|abc\.com|company\.com)$/i.test(m));
      if (realEmails.length > 0) {
        collector.add('ERROR', 'PII_RAW_EMAIL', loc, `Detected ${realEmails.length} non-example email address(es) [redacted].`);
      }
    }
    EMAIL_RE.lastIndex = 0;

    let pm;
    PHONE_RE.lastIndex = 0;
    while ((pm = PHONE_RE.exec(text)) !== null) {
      if (isHexChar(text[pm.index - 1]) || isHexChar(text[pm.index + pm[0].length])) continue;
      let d = pm[0].replace(/\D/g, '');
      if (d.startsWith('84')) d = '0' + d.slice(2);
      if (d.length === 10 && !['0123456789', '0987654321', '0912345678', '0901234567', '0900000000'].includes(d)) {
        collector.add('ERROR', 'PII_VN_PHONE', loc, 'Detected 10-digit Vietnamese mobile phone number [redacted].');
      }
    }

    let mm;
    MSSV_RE.lastIndex = 0;
    while ((mm = MSSV_RE.exec(text)) !== null) {
      if (isHexChar(text[mm.index - 1]) || isHexChar(text[mm.index + mm[0].length])) continue;
      if (!isLikelyDate8(mm[1])) {
        collector.add('ERROR', 'PII_MSSV_8DIGIT', loc, 'Detected 8-digit HUST student ID (MSSV) candidate [redacted].');
      }
    }

    if (LMS_TOKEN_RE.test(text)) {
      collector.add('ERROR', 'PII_LMS_TOKEN_OR_WATERMARK', loc, 'Detected LMS attempt/token URL parameter or Studocu downloader footer.');
    }
  }

  function auditTableData(td, loc) {
    if (!td || typeof td !== 'object') return;
    if (Array.isArray(td.headers)) {
      td.headers.forEach((h, i) => auditString(h, `${loc}.headers[${i}]`));
    }
    if (Array.isArray(td.rows)) {
      td.rows.forEach((row, ri) => {
        if (Array.isArray(row)) row.forEach((cell, ci) => auditString(cell, `${loc}.rows[${ri}][${ci}]`));
      });
    }
    if (td.caption) auditString(td.caption, `${loc}.caption`);
    if (td.note) auditString(td.note, `${loc}.note`);
  }

  // Material lookup for (g) source page bounds
  const materialMap = new Map();
  if (Array.isArray(pack.materials)) {
    for (const m of pack.materials) {
      if (m.subjectId !== subjectId) {
        collector.add('ERROR', 'SUBJECT_ISOLATION', `${subjectId}/materials/${m.materialId}`, `Mismatched subjectId="${m.subjectId}".`);
      }
      materialMap.set(m.materialId, m);
      auditString(m.displayTitle, `${subjectId}/materials/${m.materialId}.displayTitle`, { skipKerning: true });
      if (m.contentNotes) auditString(m.contentNotes, `${subjectId}/materials/${m.materialId}.contentNotes`, { skipKerning: true });
      if (m.publicationNote) auditString(m.publicationNote, `${subjectId}/materials/${m.materialId}.publicationNote`, { skipKerning: true });
      if (m.piiNote) auditString(m.piiNote, `${subjectId}/materials/${m.materialId}.piiNote`, { skipKerning: true });
    }
  }

  function auditSourceRef(sr, loc) {
    if (!sr || typeof sr !== 'object') return;
    const mat = materialMap.get(sr.materialId);
    if (!mat) {
      if (materialMap.size > 0) {
        collector.add('ERROR', 'INVALID_MATERIAL_ID', loc, `materialId "${sr.materialId}" not found in ${subjectId}/materials.json.`);
      }
      return;
    }
    if (sr.pdfPage !== undefined && sr.pdfPage !== null) {
      if (!Number.isInteger(sr.pdfPage) || sr.pdfPage < 1) {
        collector.add('ERROR', 'INVALID_PDF_PAGE', loc, `pdfPage=${sr.pdfPage} must be integer >= 1.`);
      } else if (mat.pageCount !== null && sr.pdfPage > mat.pageCount) {
        collector.add('ERROR', 'PDF_PAGE_OUT_OF_BOUNDS', loc, `pdfPage=${sr.pdfPage} exceeds pageCount=${mat.pageCount} for ${sr.materialId}.`);
      }
    }
    if (sr.quote) auditString(sr.quote, `${loc}.quote`);
  }

  // Track referenced figure paths for (f)
  const referencedFigureRelPaths = new Set();
  function auditFigureRef(fig, loc) {
    if (!fig || typeof fig !== 'object') return;
    if (fig.alt) auditString(fig.alt, `${loc}.alt`, { skipKerning: true });
    if (fig.caption) auditString(fig.caption, `${loc}.caption`);
    if (fig.sourceRef) auditSourceRef(fig.sourceRef, `${loc}.sourceRef`);
    const src = String(fig.src || '').trim();
    if (!src) {
      collector.add('ERROR', 'EMPTY_FIGURE_SRC', loc, 'figureRef.src is empty.');
      return;
    }
    if (src.startsWith('data:') || /^https?:\/\//i.test(src)) {
      if (/^https?:\/\//i.test(src)) {
        collector.add('WARN', 'EXTERNAL_FIGURE_URL', loc, `External image URL may fail offline: ${src.slice(0, 80)}`);
      }
      return;
    }
    const cleanRel = src.replace(/^\/+/, '');
    const resolved = path.resolve(PUBLIC_DIR, cleanRel);
    if (!resolved.startsWith(PUBLIC_DIR + path.sep)) {
      collector.add('ERROR', 'FIGURE_PATH_TRAVERSAL', loc, `Figure path escapes public/: "${src}"`);
      return;
    }
    referencedFigureRelPaths.add(cleanRel);
    if (options.isSmoke) return; // Smoke fixture uses placeholder paths
    if (!fs.existsSync(resolved)) {
      collector.add('ERROR', 'MISSING_FIGURE_FILE', loc, `Missing file public/${cleanRel}`);
      return;
    }
    const magic = checkImageMagic(resolved);
    if (!magic.ok) {
      collector.add('ERROR', 'CORRUPT_FIGURE_FILE', loc, `Invalid image public/${cleanRel}: ${magic.reason}`);
    }
  }

  // Audit Contexts
  if (Array.isArray(pack.contexts)) {
    for (const ctx of pack.contexts) {
      const loc = `${subjectId}/contexts/${ctx.id}`;
      auditString(ctx.title, `${loc}.title`);
      auditString(ctx.passage, `${loc}.passage`);
      auditTableData(ctx.tableData, `${loc}.tableData`);
      if (ctx.sourceRef) auditSourceRef(ctx.sourceRef, `${loc}.sourceRef`);
      if (Array.isArray(ctx.figureRefs)) ctx.figureRefs.forEach((f, i) => auditFigureRef(f, `${loc}.figureRefs[${i}]`));
    }
  }

  // Audit Questions (a–h)
  const questionById = new Map();
  const reasoningFreq = new Map();
  const stemClusters = new Map();

  if (Array.isArray(pack.questions)) {
    for (const q of pack.questions) {
      const loc = `${subjectId}/questions/${q.id}`;
      questionById.set(q.id, q);
      if (q.subjectId !== subjectId) {
        collector.add('ERROR', 'SUBJECT_ISOLATION', loc, `Mismatched subjectId="${q.subjectId}".`);
      }

      auditString(q.stem, `${loc}.stem`);
      auditTableData(q.tableData, `${loc}.tableData`);
      if (Array.isArray(q.sourceRefs)) {
        if (q.sourceType !== 'GENERATED_PRACTICE' && q.sourceRefs.length === 0) {
          collector.add('ERROR', 'MISSING_SOURCE_REF', loc, `Non-generated question (${q.sourceType}) has empty sourceRefs.`);
        }
        q.sourceRefs.forEach((sr, i) => auditSourceRef(sr, `${loc}.sourceRefs[${i}]`));
      }
      if (Array.isArray(q.figureRefs)) {
        q.figureRefs.forEach((f, i) => auditFigureRef(f, `${loc}.figureRefs[${i}]`));
      }

      // (e) Options & duplicates
      const opts = Array.isArray(q.options) ? q.options : [];
      const optIds = new Set();
      const seenOptNorm = new Map();
      const optTextById = new Map();
      for (let i = 0; i < opts.length; i += 1) {
        const o = opts[i];
        optIds.add(o.id);
        optTextById.set(o.id, String(o.text || ''));
        auditString(o.text, `${loc}.options[${i}].text`);
        const nt = normOptionText(o.text);
        if (nt.length > 0 && !o.figureId) {
          if (seenOptNorm.has(nt)) {
            collector.add('ERROR', 'DUPLICATE_OPTION_TEXT', loc, `Options ${seenOptNorm.get(nt)} and ${o.id} have identical text "${o.text.slice(0, 60)}".`);
          } else {
            seenOptNorm.set(nt, o.id);
          }
        }
      }

      // (e) Answer-key integrity
      const isChoiceType =
        q.questionType === 'single_choice' ||
        q.questionType === 'multiple_choice' ||
        q.questionType === 'true_false';
      const cids = Array.isArray(q.correctOptionIds) ? q.correctOptionIds : [];
      for (const cid of cids) {
        if (!optIds.has(cid)) {
          collector.add('ERROR', 'INVALID_CORRECT_OPTION_ID', loc, `correctOptionId "${cid}" does not exist in options.`);
        }
      }
      const vs = q.verificationStatus;
      if (q.questionType === 'written_code') {
        if (!q.writtenConfig || !String(q.writtenConfig.modelSolution || '').trim()) {
          collector.add('ERROR', 'WRITTEN_MISSING_MODEL_SOLUTION', loc, 'written_code question is missing writtenConfig.modelSolution.');
        }
        if (!Array.isArray(q.writtenConfig?.rubric) || q.writtenConfig.rubric.length < 1) {
          collector.add('ERROR', 'WRITTEN_MISSING_RUBRIC', loc, 'written_code question must have >= 1 rubric item.');
        }
      } else if (q.questionType === 'short_answer') {
        const accepted = Array.isArray(q.shortAnswerConfig?.acceptedAnswers)
          ? q.shortAnswerConfig.acceptedAnswers
          : [];
        if (vs === 'VERIFIED' && accepted.length === 0) {
          collector.add('ERROR', 'VERIFIED_EMPTY_KEY', loc, 'VERIFIED short_answer question has empty acceptedAnswers.');
        }
      }
      if (vs === 'VERIFIED') {
        if (isChoiceType) {
          if (cids.length === 0) {
            collector.add('ERROR', 'VERIFIED_EMPTY_KEY', loc, 'VERIFIED question has empty correctOptionIds.');
          } else if ((q.questionType === 'single_choice' || q.questionType === 'true_false') && cids.length !== 1) {
            collector.add('ERROR', 'SINGLE_CHOICE_MULTI_KEY', loc, `VERIFIED ${q.questionType} has ${cids.length} correctOptionIds.`);
          } else if (q.questionType === 'multiple_choice' && cids.length < 2) {
            collector.add('WARN', 'MULTI_CHOICE_SINGLE_KEY', loc, 'VERIFIED multiple_choice has only 1 correctOptionId; verify whether it should be single_choice.');
          }
        }
        const basis = q.answerProvenance?.basis;
        if (basis === 'NO_KEY_AVAILABLE' || basis === 'CONFLICTING_SOURCES') {
          collector.add('ERROR', 'VERIFIED_BAD_BASIS', loc, `VERIFIED question cannot use basis="${basis}".`);
        }
      } else if (vs === 'CONFLICTING') {
        const comp = q.answerProvenance?.competingAnswers || [];
        if (comp.length < 2) {
          collector.add('ERROR', 'CONFLICTING_MISSING_SOURCES', loc, `CONFLICTING question must have >= 2 competingAnswers (found ${comp.length}).`);
        }
        for (let ci = 0; ci < comp.length; ci += 1) {
          auditString(comp[ci].rationale, `${loc}.competingAnswers[${ci}].rationale`);
          if (comp[ci].materialId) auditSourceRef({ materialId: comp[ci].materialId, pdfPage: comp[ci].pdfPage }, `${loc}.competingAnswers[${ci}]`);
        }
      } else if (vs === 'UNVERIFIED' && cids.length > 0) {
        collector.add('WARN', 'UNVERIFIED_WITH_KEY', loc, 'UNVERIFIED question has non-empty correctOptionIds; ensure grading ignores it.');
      }
      if (q.answerProvenance?.primarySource) auditSourceRef(q.answerProvenance.primarySource, `${loc}.answerProvenance.primarySource`);
      if (q.answerProvenance?.verificationNotes) auditString(q.answerProvenance.verificationNotes, `${loc}.answerProvenance.verificationNotes`, { skipKerning: true });

      // (c) Hint-1 spoiler check & level order
      const hints = Array.isArray(q.hints) ? q.hints : [];
      const levels = hints.map((h) => h.level);
      for (let hi = 0; hi < hints.length; hi += 1) {
        auditString(hints[hi].content, `${loc}.hints[${hi}].content`);
        if (hi > 0 && levels[hi] <= levels[hi - 1]) {
          collector.add('ERROR', 'HINT_LEVEL_ORDER', loc, `Hints not strictly ascending: [${levels.join(', ')}].`);
        }
      }
      const h1 = hints.find((h) => h.level === 1) || hints[0];
      if (h1 && typeof h1.content === 'string') {
        if (HINT1_DIRECT_SPOILER_RE.test(h1.content)) {
          collector.add('WARN', 'HINT1_DIRECT_SPOILER', loc, `Hint 1 may reveal direct option letter: "${h1.content.slice(0, 90)}"`);
        } else if (cids.length > 0) {
          const nh1 = normText(h1.content);
          const nstem = normText(q.stem);
          for (const cid of cids) {
            const ncOpt = normText(optTextById.get(cid) || '');
            if (ncOpt.length >= 28 && nh1.includes(ncOpt) && !nstem.includes(ncOpt)) {
              collector.add('WARN', 'HINT1_VERBATIM_ANSWER_LEAK', loc, `Hint 1 embeds verbatim correct option (${cid}, len=${ncOpt.length}).`);
            }
          }
        }
      }

      // (d) Boilerplate / shallow explanation + (c) anti-shuffle letter check
      const exp = q.explanation || {};
      const summary = String(exp.summary || '').trim();
      const reasoning = String(exp.correctReasoning || '').trim();
      auditString(summary, `${loc}.explanation.summary`);
      auditString(reasoning, `${loc}.explanation.correctReasoning`);
      if (Array.isArray(exp.calculationSteps)) exp.calculationSteps.forEach((s, i) => auditString(s, `${loc}.explanation.calculationSteps[${i}]`));
      if (Array.isArray(exp.commonPitfalls)) exp.commonPitfalls.forEach((s, i) => auditString(s, `${loc}.explanation.commonPitfalls[${i}]`));
      if (exp.keyTakeaway) auditString(exp.keyTakeaway, `${loc}.explanation.keyTakeaway`);

      if (vs === 'VERIFIED' || vs === 'PROVISIONAL') {
        if (reasoning.length < 15) {
          collector.add('WARN', 'SHALLOW_EXPLANATION', loc, `correctReasoning too short (${reasoning.length} chars).`);
        } else if (LAZY_BOILERPLATE_RE.test(reasoning)) {
          collector.add('WARN', 'BOILERPLATE_EXPLANATION', loc, `Lazy boilerplate correctReasoning: "${reasoning.slice(0, 80)}"`);
        } else {
          const nr = normText(reasoning);
          reasoningFreq.set(nr, (reasoningFreq.get(nr) || 0) + 1);
        }
        if (summary.length < 10) {
          collector.add('WARN', 'SHALLOW_SUMMARY', loc, `explanation.summary too short (${summary.length} chars).`);
        }
      }

      if (!q.disableOptionShuffle && (HARDCODED_LETTER_REF_RE.test(summary) || HARDCODED_LETTER_REF_RE.test(reasoning))) {
        collector.add('WARN', 'ANTISHUFFLE_HARDCODED_LETTER', loc, 'Explanation references hardcoded option letter A–F while disableOptionShuffle is false (REG-016).');
      }

      const oex = q.optionExplanations;
      if (oex && typeof oex === 'object' && !Array.isArray(oex)) {
        for (const o of opts) {
          const val = oex[o.id];
          if (typeof val !== 'string' || val.trim().length === 0) {
            collector.add(vs === 'UNVERIFIED' ? 'INFO' : 'WARN', 'MISSING_OPTION_EXPLANATION', loc, `Missing optionExplanation for ${o.id}.`);
          } else {
            auditString(val, `${loc}.optionExplanations.${o.id}`);
          }
        }
      }

      // Collect intra-subject stem cluster
      const nstem = normText(q.stem);
      if (nstem.length >= 20) {
        const arr = stemClusters.get(nstem) || [];
        arr.push(q);
        stemClusters.set(nstem, arr);
      }
    }

    // Flag repetitive identical copy-paste explanations (>= 5 questions sharing exact same reasoning)
    for (const [nr, cnt] of reasoningFreq.entries()) {
      if (cnt >= 5) {
        collector.add('WARN', 'REPETITIVE_EXPLANATION', `${subjectId}/questions`, `${cnt} questions share identical correctReasoning: "${nr.slice(0, 75)}..."`);
      }
    }

    // Check intra-subject duplicate stems (separate identical-option true duplicates vs different-figure/option collisions)
    for (const [nstem, members] of stemClusters.entries()) {
      if (members.length < 2) continue;
      let hadTrueDup = false;
      for (let i = 0; i < members.length; i += 1) {
        const sA = new Set((members[i].options || []).map((o) => normText(o.text)).filter(Boolean));
        const fA = (members[i].figureRefs || []).map((f) => f.src).sort().join('|');
        for (let j = i + 1; j < members.length; j += 1) {
          const sB = new Set((members[j].options || []).map((o) => normText(o.text)).filter(Boolean));
          const fB = (members[j].figureRefs || []).map((f) => f.src).sort().join('|');
          if (fA !== fB && (fA.length > 0 || fB.length > 0)) continue;
          if (jaccard(sA, sB) >= 0.70) {
            hadTrueDup = true;
            metrics.trueStemDuplicatePairs += 1;
            collector.add('WARN', 'UNMERGED_DUPLICATE_QUESTION', `${subjectId}/questions`, `${members[i].id} ↔ ${members[j].id} share identical stem & options ("${nstem.slice(0, 65)}...").`);
          }
        }
      }
      if (!hadTrueDup) {
        metrics.genericStemCollisionGroups += 1;
      }
    }
  }

  // Audit Exams (h: anti-contamination)
  if (Array.isArray(pack.exams)) {
    for (const ex of pack.exams) {
      const loc = `${subjectId}/exams/${ex.id}`;
      auditString(ex.title, `${loc}.title`, { skipKerning: true });
      if (ex.gradingNote) auditString(ex.gradingNote, `${loc}.gradingNote`, { skipKerning: true });
      if (ex.missingQuestionNotes) auditString(ex.missingQuestionNotes, `${loc}.missingQuestionNotes`, { skipKerning: true });
      if (ex.sourceMaterialId) {
        auditSourceRef({ materialId: ex.sourceMaterialId, pdfPage: ex.pdfPageStart }, `${loc}.sourceMaterialId`);
        if (ex.pdfPageEnd) auditSourceRef({ materialId: ex.sourceMaterialId, pdfPage: ex.pdfPageEnd }, `${loc}.pdfPageEnd`);
      }
      const order = Array.isArray(ex.questionOrder) ? ex.questionOrder : [];
      if (ex.actualQuestionCount !== order.length) {
        collector.add('ERROR', 'EXAM_COUNT_MISMATCH', loc, `actualQuestionCount=${ex.actualQuestionCount} !== questionOrder.length=${order.length}.`);
      }
      const seenQ = new Set();
      for (const qid of order) {
        if (seenQ.has(qid)) {
          collector.add('ERROR', 'EXAM_DUPLICATE_QID', loc, `Duplicate questionId "${qid}" in questionOrder.`);
        }
        seenQ.add(qid);
        const q = questionById.get(qid);
        if (!q) {
          if (questionById.size > 0) {
            collector.add('ERROR', 'EXAM_MISSING_QID', loc, `questionOrder references unknown question "${qid}".`);
          }
        } else if (q.sourceType === 'GENERATED_PRACTICE') {
          collector.add('ERROR', 'GENERATED_IN_ORIGINAL_EXAM', loc, `Forbidden GENERATED_PRACTICE question "${qid}" inside OriginalExam.questionOrder!`);
        }
      }
    }
  }

  // Audit Lessons
  if (Array.isArray(pack.lessons)) {
    for (const les of pack.lessons) {
      const loc = `${subjectId}/lessons/${les.id}`;
      auditString(les.title, `${loc}.title`);
      auditString(les.summary, `${loc}.summary`);
      (les.objectives || []).forEach((s, i) => auditString(s, `${loc}.objectives[${i}]`));
      (les.foundations || []).forEach((s, i) => auditString(s, `${loc}.foundations[${i}]`));
      (les.keyPoints || []).forEach((s, i) => auditString(s, `${loc}.keyPoints[${i}]`));
      (les.commonMistakes || []).forEach((s, i) => auditString(s, `${loc}.commonMistakes[${i}]`));
      (les.mcqTraps || []).forEach((s, i) => auditString(s, `${loc}.mcqTraps[${i}]`));
      (les.definitions || []).forEach((d, i) => {
        auditString(d.term, `${loc}.definitions[${i}].term`);
        auditString(d.definition, `${loc}.definitions[${i}].definition`);
        if (d.note) auditString(d.note, `${loc}.definitions[${i}].note`);
      });
      (les.formulas || []).forEach((fm, i) => {
        auditString(fm.name, `${loc}.formulas[${i}].name`);
        if (fm.latex) auditString(fm.latex, `${loc}.formulas[${i}].latex`, { isRawLatex: true });
        if (fm.conditions) auditString(fm.conditions, `${loc}.formulas[${i}].conditions`);
        if (fm.note) auditString(fm.note, `${loc}.formulas[${i}].note`);
        (fm.variables || []).forEach((v, vi) => {
          auditString(v.meaning, `${loc}.formulas[${i}].variables[${vi}].meaning`);
        });
      });
      (les.examples || []).forEach((ex, i) => {
        auditString(ex.title, `${loc}.examples[${i}].title`);
        auditString(ex.context, `${loc}.examples[${i}].context`);
        auditString(ex.analysis, `${loc}.examples[${i}].analysis`);
        if (ex.takeaway) auditString(ex.takeaway, `${loc}.examples[${i}].takeaway`);
      });
      (les.workedCalculations || []).forEach((wc, i) => {
        auditString(wc.title, `${loc}.workedCalculations[${i}].title`);
        auditString(wc.problem, `${loc}.workedCalculations[${i}].problem`);
        (wc.steps || []).forEach((st, si) => auditString(st, `${loc}.workedCalculations[${i}].steps[${si}]`));
        auditString(wc.result, `${loc}.workedCalculations[${i}].result`);
        if (wc.note) auditString(wc.note, `${loc}.workedCalculations[${i}].note`);
      });
      (les.comparisonTables || []).forEach((ct, i) => auditTableData(ct, `${loc}.comparisonTables[${i}]`));
      (les.diagrams || []).forEach((dg, i) => auditFigureRef(dg, `${loc}.diagrams[${i}]`));
      (les.sourceRefs || []).forEach((sr, i) => auditSourceRef(sr, `${loc}.sourceRefs[${i}]`));
    }
  }

  // Audit CheatSheets
  if (Array.isArray(pack.cheatsheets)) {
    for (const cs of pack.cheatsheets) {
      const loc = `${subjectId}/cheatsheets/${cs.id}`;
      auditString(cs.title, `${loc}.title`);
      (cs.groups || []).forEach((g, gi) => {
        auditString(g.title, `${loc}.groups[${gi}].title`);
        (g.entries || []).forEach((e, ei) => {
          const eloc = `${loc}.groups[${gi}].entries[${ei}]`;
          auditString(e.title, `${eloc}.title`);
          auditString(e.body, `${eloc}.body`);
          if (e.latex) auditString(e.latex, `${eloc}.latex`, { isRawLatex: true });
          auditTableData(e.tableData, `${eloc}.tableData`);
          if (e.figureRef) auditFigureRef(e.figureRef, `${eloc}.figureRef`);
          if (e.sourceRef) auditSourceRef(e.sourceRef, `${eloc}.sourceRef`);
        });
      });
    }
  }

  // Audit Flashcards
  if (Array.isArray(pack.flashcards)) {
    for (const fc of pack.flashcards) {
      const loc = `${subjectId}/flashcards/${fc.id}`;
      auditString(fc.front, `${loc}.front`);
      auditString(fc.back, `${loc}.back`);
      if (fc.hint) auditString(fc.hint, `${loc}.hint`);
      if (fc.figureRef) auditFigureRef(fc.figureRef, `${loc}.figureRef`);
      if (fc.sourceRef) auditSourceRef(fc.sourceRef, `${loc}.sourceRef`);
    }
  }

  // Audit Chapters
  if (Array.isArray(pack.chapters)) {
    for (const ch of pack.chapters) {
      const loc = `${subjectId}/chapters/${ch.id}`;
      auditString(ch.title, `${loc}.title`);
      if (ch.summary) auditString(ch.summary, `${loc}.summary`);
      (ch.topics || []).forEach((tp, ti) => {
        auditString(tp.title, `${loc}.topics[${ti}].title`);
        if (tp.summary) auditString(tp.summary, `${loc}.topics[${ti}].summary`);
      });
    }
  }

  // (f) Unused figures check on disk
  metrics.figuresReferenced = referencedFigureRelPaths.size;
  if (!options.isSmoke) {
    const subjFigDir = path.join(FIGURES_DIR, subjectId);
    const diskFigs = listFilesRecursive(subjFigDir);
    metrics.figuresOnDisk = diskFigs.length;
    let totalBytes = 0;
    let unref = 0;
    for (const fp of diskFigs) {
      totalBytes += fs.statSync(fp).size;
      const rel = path.relative(PUBLIC_DIR, fp).split(path.sep).join('/');
      if (!referencedFigureRelPaths.has(rel)) {
        unref += 1;
      }
    }
    metrics.figuresOnDiskBytes = totalBytes;
    metrics.figuresUnreferenced = unref;
    if (unref > 0 && metrics.questionsCount > 0 && metrics.lessonsCount > 0) {
      collector.add('INFO', 'UNUSED_FIGURES', `${subjectId}/figures`, `${unref}/${diskFigs.length} files in public/figures/${subjectId}/ are unreferenced.`);
    }
  }

  return metrics;
}

// ============================================================================
// CLI Entry
// ============================================================================

function parseArgs(argv) {
  const opts = {
    subjects: ALL_SUBJECTS.filter(
      (sid) => BASELINE_SUBJECTS.includes(sid) || fs.existsSync(path.join(PACKS_DIR, sid)),
    ),
    allowPartial: false,
    json: false,
    smokeFixture: false,
    failOnWarn: false,
    maxExamples: 15,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === '--subject' && argv[i + 1]) {
      const sid = argv[i + 1];
      if (!ALL_SUBJECTS.includes(sid)) {
        throw new Error(`Invalid --subject "${sid}". Expected one of: ${ALL_SUBJECTS.join(', ')}`);
      }
      opts.subjects = [sid];
      i += 1;
    } else if (a === '--allow-partial') {
      opts.allowPartial = true;
    } else if (a === '--json') {
      opts.json = true;
    } else if (a === '--smoke-fixture') {
      opts.smokeFixture = true;
    } else if (a === '--fail-on-warn') {
      opts.failOnWarn = true;
    } else if (a === '--max-examples' && argv[i + 1]) {
      opts.maxExamples = Math.max(1, Number(argv[i + 1]) || 15);
      i += 1;
    } else if (a === '--help' || a === '-h') {
      console.log('Usage: node scripts/audit_content_quality.mjs [--subject it3190|it3180|it3120|it3100] [--allow-partial] [--json] [--smoke-fixture] [--fail-on-warn] [--max-examples N]');
      process.exit(0);
    } else {
      throw new Error(`Unknown argument: ${a}`);
    }
  }
  return opts;
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const collector = createIssueCollector(opts.maxExamples);
  const perSubject = [];

  if (opts.smokeFixture) {
    const mod = await import('../src/data/fixtures/smoke-pack.ts');
    const smoke = mod.SMOKE_PACK_IT3190 || mod.default;
    if (!smoke) throw new Error('Could not load SMOKE_PACK_IT3190 from src/data/fixtures/smoke-pack.ts');
    const m = auditPack(smoke.manifest.subjectId, smoke, collector, { allowPartial: true, isSmoke: true });
    perSubject.push(m);
  } else {
    for (const sid of opts.subjects) {
      const sdir = path.join(PACKS_DIR, sid);
      const pack = {};
      for (const sh of REQUIRED_SHARDS) {
        const sp = path.join(sdir, `${sh}.json`);
        if (fs.existsSync(sp)) {
          try {
            pack[sh] = JSON.parse(fs.readFileSync(sp, 'utf8'));
          } catch (err) {
            pack[sh] = null;
            collector.add('ERROR', 'JSON_PARSE_ERROR', `${sid}/${sh}.json`, String(err.message || err));
          }
        } else {
          pack[sh] = null;
        }
      }
      const m = auditPack(sid, pack, collector, { allowPartial: opts.allowPartial, isSmoke: false });
      perSubject.push(m);
    }
  }

  const totalFigDisk = perSubject.reduce((a, m) => a + m.figuresOnDisk, 0);
  const totalFigBytes = perSubject.reduce((a, m) => a + m.figuresOnDiskBytes, 0);
  const totalFigUnref = perSubject.reduce((a, m) => a + m.figuresUnreferenced, 0);
  const totalKatex = perSubject.reduce((a, m) => a + m.katexExpressionsTested, 0);

  const report = {
    schemaVersion: '1.0.0',
    generatedAt: new Date().toISOString(),
    mode: opts.smokeFixture ? 'smoke-fixture' : (opts.allowPartial ? 'packs-partial' : 'packs-strict'),
    totals: {
      errors: collector.counts.ERROR,
      warnings: collector.counts.WARN,
      info: collector.counts.INFO,
      katexExpressionsTested: totalKatex,
      figuresOnDisk: totalFigDisk,
      figuresOnDiskMiB: Number((totalFigBytes / (1024 * 1024)).toFixed(2)),
      figuresUnreferenced: totalFigUnref,
    },
    countsByCheck: collector.byCheck,
    perSubject,
    samples: collector.samples,
  };

  if (opts.json) {
    console.log(JSON.stringify(report, null, 2));
  } else {
    console.log(`=== Content Quality Audit [${report.mode}] ===`);
    for (const m of perSubject) {
      const figMiB = (m.figuresOnDiskBytes / (1024 * 1024)).toFixed(2);
      console.log(
        `  ${m.subjectId}: shards=${m.presentShards.length}/${REQUIRED_SHARDS.length} | ` +
          `Q=${m.questionsCount} L=${m.lessonsCount} E=${m.examsCount} CS=${m.cheatsheetsCount} FC=${m.flashcardsCount} M=${m.materialsCount} | ` +
          `katex=${m.katexExpressionsTested} (err=${m.katexErrors}) | ` +
          `figs=${m.figuresReferenced} ref / ${m.figuresOnDisk} disk (${figMiB} MiB, ${m.figuresUnreferenced} unused)`,
      );
    }
    console.log(
      `  TOTALS: ERROR=${collector.counts.ERROR} | WARN=${collector.counts.WARN} | INFO=${collector.counts.INFO} | ` +
        `KaTeX=${totalKatex} | Figures=${totalFigDisk} (${report.totals.figuresOnDiskMiB} MiB)`,
    );
    const keys = Object.keys(collector.byCheck).sort();
    if (keys.length > 0) {
      console.log('  Checks triggered:');
      for (const k of keys) {
        console.log(`    - ${k}: ${collector.byCheck[k]}`);
        for (const s of (collector.samples[k] || []).slice(0, 3)) {
          console.log(`        * ${s.location}: ${s.detail}`);
        }
      }
    }
  }

  if (collector.counts.ERROR > 0) process.exit(1);
  if (opts.failOnWarn && collector.counts.WARN > 0) process.exit(1);
  process.exit(0);
}

main().catch((err) => {
  console.error('AUDIT_FATAL:', err);
  process.exit(2);
});
