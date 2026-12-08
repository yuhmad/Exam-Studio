// @vitest-environment node
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import katex from 'katex';
import { describe, expect, it } from 'vitest';
import {
  SubjectPackSchema,
  validateSubjectPackIntegrity,
} from '@/core/schemas/content.schema';
import type { FigureRef, SubjectId, SubjectPack } from '@/core/types';
import {
  tokenizeMarkdown,
  type BlockNode,
  type InlineNode,
} from '@/core/utils/markdown';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../..');
const PUBLIC_DIR = path.join(REPO_ROOT, 'public');
const PACKS_DIR = path.join(PUBLIC_DIR, 'packs');

const SUBJECT_IDS = ['it3190', 'it3180', 'it3120'] as const satisfies readonly SubjectId[];

const SHARD_KEYS = [
  'manifest',
  'chapters',
  'lessons',
  'questions',
  'exams',
  'cheatsheets',
  'flashcards',
  'materials',
  'contexts',
] as const;

type ShardKey = (typeof SHARD_KEYS)[number];

const ALLOW_PARTIAL = process.env.EXAM_ALLOW_PARTIAL === '1';

/**
 * Explicit answer-revealing spoiler patterns forbidden in Level-1 hints (`REG-015`).
 */
const HINT_L1_SPOILER_PATTERNS: ReadonlyArray<{ readonly name: string; readonly re: RegExp }> = [
  {
    name: 'vi-direct-answer',
    re: /(?:đáp án\s+(?:đúng\s+)?(?:là|chính là)|phương án\s+đúng\s+(?:là|chính là)|kết quả\s+đúng\s+là)\s*[:\-–]?\s*\S/iu,
  },
  {
    name: 'vi-pick-letter',
    re: /(?:^|[\s(,;:.–—-])(?:hãy\s+)?chọn\s+(?:đáp án|phương án|câu)?\s*[A-F](?:$|[\s).,;:!?])/iu,
  },
  {
    name: 'en-direct-answer',
    re: /\b(?:the\s+correct\s+answer\s+is|the\s+answer\s+is|choose\s+(?:option\s+)?[A-F])\b/i,
  },
  {
    name: 'raw-option-id',
    re: /\bopt-[a-f0-9]+\b/i,
  },
];

function getMissingShards(subjectId: SubjectId): ShardKey[] {
  const dir = path.join(PACKS_DIR, subjectId);
  return SHARD_KEYS.filter((key) => !fs.existsSync(path.join(dir, `${key}.json`)));
}

function readJsonShard(subjectId: SubjectId, shard: ShardKey): unknown {
  const filePath = path.join(PACKS_DIR, subjectId, `${shard}.json`);
  const raw = fs.readFileSync(filePath, 'utf8');
  return JSON.parse(raw) as unknown;
}

function loadRawSubjectPack(subjectId: SubjectId): Record<ShardKey, unknown> {
  return {
    manifest: readJsonShard(subjectId, 'manifest'),
    chapters: readJsonShard(subjectId, 'chapters'),
    lessons: readJsonShard(subjectId, 'lessons'),
    questions: readJsonShard(subjectId, 'questions'),
    exams: readJsonShard(subjectId, 'exams'),
    cheatsheets: readJsonShard(subjectId, 'cheatsheets'),
    flashcards: readJsonShard(subjectId, 'flashcards'),
    materials: readJsonShard(subjectId, 'materials'),
    contexts: readJsonShard(subjectId, 'contexts'),
  };
}

function findAsciiControlChar(text: string): { index: number; codeHex: string } | null {
  for (let i = 0; i < text.length; i += 1) {
    const code = text.charCodeAt(i);
    // Allow \t (0x09), \n (0x0A), \r (0x0D); forbid 0x00-0x08, 0x0B, 0x0C, 0x0E-0x1F
    if (
      (code >= 0x00 && code <= 0x08) ||
      code === 0x0b ||
      code === 0x0c ||
      (code >= 0x0e && code <= 0x1f)
    ) {
      return { index: i, codeHex: `0x${code.toString(16).padStart(2, '0')}` };
    }
  }
  return null;
}

function collectControlCharViolations(
  value: unknown,
  currentPath: string,
  out: string[],
  limit = 20,
): void {
  if (out.length >= limit || value === null || value === undefined) return;
  if (typeof value === 'string') {
    const hit = findAsciiControlChar(value);
    if (hit) {
      const snippet = value
        .slice(Math.max(0, hit.index - 12), hit.index + 16)
        .replace(/\n/g, '\\n');
      out.push(`${currentPath}: control char ${hit.codeHex} near "${snippet}"`);
    }
    return;
  }
  if (Array.isArray(value)) {
    for (let i = 0; i < value.length; i += 1) {
      if (out.length >= limit) break;
      collectControlCharViolations(value[i], `${currentPath}[${i}]`, out, limit);
    }
    return;
  }
  if (typeof value === 'object') {
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
      if (out.length >= limit) break;
      collectControlCharViolations(v, `${currentPath}.${k}`, out, limit);
    }
  }
}

interface ExtractedMathExpr {
  readonly expr: string;
  readonly displayMode: boolean;
}

function collectMathFromInline(nodes: readonly InlineNode[], out: ExtractedMathExpr[]): void {
  for (const node of nodes) {
    if (node.type === 'math-inline') {
      out.push({ expr: node.value, displayMode: false });
    } else if (node.type === 'strong' || node.type === 'em') {
      collectMathFromInline(node.children, out);
    }
  }
}

function collectMathFromBlocks(blocks: readonly BlockNode[], out: ExtractedMathExpr[]): void {
  for (const block of blocks) {
    switch (block.type) {
      case 'math-block':
        out.push({ expr: block.value, displayMode: true });
        break;
      case 'paragraph':
      case 'heading':
        collectMathFromInline(block.children, out);
        break;
      case 'list':
        for (const item of block.items) {
          collectMathFromInline(item, out);
        }
        break;
      case 'table':
        for (const cell of block.headers) {
          collectMathFromInline(cell, out);
        }
        for (const row of block.rows) {
          for (const cell of row) {
            collectMathFromInline(cell, out);
          }
        }
        break;
      case 'code-block':
        // Fenced code blocks are verbatim and never parsed as LaTeX.
        break;
    }
  }
}

function checkMarkdownKatex(
  text: string | undefined,
  loc: string,
  errors: string[],
  counter: { checked: number },
  limit = 20,
): void {
  if (!text || !text.includes('$') || errors.length >= limit) return;
  const blocks = tokenizeMarkdown(text);
  const exprs: ExtractedMathExpr[] = [];
  collectMathFromBlocks(blocks, exprs);
  for (const item of exprs) {
    if (errors.length >= limit) break;
    counter.checked += 1;
    try {
      katex.renderToString(item.expr, {
        displayMode: item.displayMode,
        throwOnError: true,
        strict: false,
        trust: false,
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      errors.push(`${loc} [${item.displayMode ? 'block' : 'inline'}]: ${msg} :: "${item.expr.slice(0, 80)}"`);
    }
  }
}

function checkRawLatex(
  rawLatex: string | undefined,
  loc: string,
  errors: string[],
  counter: { checked: number },
  limit = 20,
): void {
  if (!rawLatex || errors.length >= limit) return;
  let expr = rawLatex.trim();
  if (expr.startsWith('$$') && expr.endsWith('$$') && expr.length > 4) {
    expr = expr.slice(2, -2).trim();
  } else if (expr.startsWith('$') && expr.endsWith('$') && expr.length > 2) {
    expr = expr.slice(1, -1).trim();
  }
  if (!expr) return;
  counter.checked += 1;
  try {
    katex.renderToString(expr, {
      displayMode: true,
      throwOnError: true,
      strict: false,
      trust: false,
    });
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    errors.push(`${loc} [latex]: ${msg} :: "${expr.slice(0, 80)}"`);
  }
}

function collectPackFigureRefs(pack: SubjectPack): Array<{ loc: string; fig: FigureRef }> {
  const out: Array<{ loc: string; fig: FigureRef }> = [];

  for (const q of pack.questions) {
    q.figureRefs.forEach((fig, idx) => {
      out.push({ loc: `questions.${q.id}.figureRefs[${idx}]`, fig });
    });
  }
  for (const ctx of pack.contexts) {
    ctx.figureRefs.forEach((fig, idx) => {
      out.push({ loc: `contexts.${ctx.id}.figureRefs[${idx}]`, fig });
    });
  }
  for (const les of pack.lessons) {
    les.diagrams.forEach((fig, idx) => {
      out.push({ loc: `lessons.${les.id}.diagrams[${idx}]`, fig });
    });
  }
  for (const cs of pack.cheatsheets) {
    cs.groups.forEach((group, gIdx) => {
      group.entries.forEach((entry, eIdx) => {
        if (entry.figureRef) {
          out.push({
            loc: `cheatsheets.${cs.id}.groups[${gIdx}].entries[${eIdx}].figureRef`,
            fig: entry.figureRef,
          });
        }
      });
    });
  }
  for (const fc of pack.flashcards) {
    if (fc.figureRef) {
      out.push({ loc: `flashcards.${fc.id}.figureRef`, fig: fc.figureRef });
    }
  }

  return out;
}

function verifyPublicAssetExists(src: string, loc: string, issues: string[]): void {
  const trimmed = src.trim();
  if (!trimmed.startsWith('/')) {
    issues.push(`${loc}: figure src "${src}" must start with "/" under public/`);
    return;
  }
  const rel = trimmed.replace(/^\/+/, '');
  const resolved = path.resolve(PUBLIC_DIR, rel);
  const publicPrefix = PUBLIC_DIR.endsWith(path.sep) ? PUBLIC_DIR : `${PUBLIC_DIR}${path.sep}`;
  if (!resolved.startsWith(publicPrefix)) {
    issues.push(`${loc}: figure src "${src}" escapes public/ directory`);
    return;
  }
  if (!fs.existsSync(resolved) || !fs.statSync(resolved).isFile()) {
    issues.push(`${loc}: missing figure asset "${src}" (expected at public/${rel})`);
  }
}

describe('subject pack presence gate', () => {
  it(
    ALLOW_PARTIAL
      ? 'has at least one complete 9/9 subject pack on disk (EXAM_ALLOW_PARTIAL=1)'
      : 'has all 3 complete 9/9 subject packs (it3190, it3180, it3120)',
    () => {
      const missingBySubject = SUBJECT_IDS.map((id) => ({
        subjectId: id,
        missing: getMissingShards(id),
      }));

      if (ALLOW_PARTIAL) {
        const complete = missingBySubject.filter((s) => s.missing.length === 0);
        expect(
          complete.length,
          'Expected at least one complete 9/9 subject pack in public/packs/',
        ).toBeGreaterThanOrEqual(1);
      } else {
        const incomplete = missingBySubject.filter((s) => s.missing.length > 0);
        expect(
          incomplete,
          `Incomplete subject packs (set EXAM_ALLOW_PARTIAL=1 during Wave 3 authoring): ${JSON.stringify(incomplete)}`,
        ).toEqual([]);
      }
    },
  );
});

for (const subjectId of SUBJECT_IDS) {
  const missingShards = getMissingShards(subjectId);
  const shouldSkip = ALLOW_PARTIAL && missingShards.length > 0;
  const suite = shouldSkip ? describe.skip : describe;

  suite(`content integrity: ${subjectId.toUpperCase()}`, () => {
    // Load once per complete suite (avoid loading if shards missing under strict mode)
    const rawPack = missingShards.length === 0 ? loadRawSubjectPack(subjectId) : null;
    const parsedResult = rawPack ? SubjectPackSchema.safeParse(rawPack) : null;
    const validPack: SubjectPack | null =
      parsedResult && parsedResult.success ? parsedResult.data : null;

    it('contains all 9 shards and passes Zod SubjectPackSchema + cross-shard integrity', () => {
      expect(missingShards, `Missing shards for ${subjectId}`).toEqual([]);
      expect(parsedResult).not.toBeNull();
      if (parsedResult && !parsedResult.success) {
        const preview = parsedResult.error.issues
          .slice(0, 15)
          .map((iss) => `${iss.path.join('.') || 'root'}: ${iss.message}`);
        expect.fail(
          `SubjectPackSchema failed for ${subjectId} (${parsedResult.error.issues.length} issues):\n${preview.join('\n')}`,
        );
      }
      expect(validPack).not.toBeNull();
      if (!validPack) return;

      const integrityIssues = validateSubjectPackIntegrity(validPack);
      expect(
        integrityIssues.slice(0, 15),
        `Cross-shard integrity issues for ${subjectId} (total ${integrityIssues.length})`,
      ).toEqual([]);
    });

    it('strictly excludes GENERATED_PRACTICE and duplicate IDs from exams.json', () => {
      expect(validPack, `Pack ${subjectId} must parse cleanly first`).not.toBeNull();
      if (!validPack) return;

      const questionById = new Map(validPack.questions.map((q) => [q.id, q]));
      const violations: string[] = [];

      for (const exam of validPack.exams) {
        const seen = new Set<string>();
        for (const qid of exam.questionOrder) {
          if (seen.has(qid)) {
            violations.push(`exams.${exam.id}: duplicate questionId "${qid}"`);
          }
          seen.add(qid);

          const question = questionById.get(qid);
          if (!question) {
            violations.push(`exams.${exam.id}: dangling questionId "${qid}"`);
          } else if (question.sourceType === 'GENERATED_PRACTICE') {
            violations.push(
              `exams.${exam.id}: forbidden GENERATED_PRACTICE question "${qid}"`,
            );
          }
        }
      }

      expect(violations).toEqual([]);
    });

    it('enforces VERIFIED, PROVISIONAL, and CONFLICTING answer-key invariants', () => {
      expect(validPack, `Pack ${subjectId} must parse cleanly first`).not.toBeNull();
      if (!validPack) return;

      const violations: string[] = [];

      for (const q of validPack.questions) {
        const optionIds = new Set(q.options.map((o) => o.id));

        for (const cid of q.correctOptionIds) {
          if (!optionIds.has(cid)) {
            violations.push(`${q.id}: correctOptionId "${cid}" missing from options`);
          }
        }

        if (q.verificationStatus === 'VERIFIED') {
          if (q.correctOptionIds.length < 1) {
            violations.push(`${q.id}: VERIFIED must have non-empty correctOptionIds`);
          }
          if (
            (q.questionType === 'single_choice' || q.questionType === 'true_false') &&
            q.correctOptionIds.length !== 1
          ) {
            violations.push(
              `${q.id}: VERIFIED ${q.questionType} must have exactly 1 correctOptionId (got ${q.correctOptionIds.length})`,
            );
          }
          if (
            q.answerProvenance.basis === 'NO_KEY_AVAILABLE' ||
            q.answerProvenance.basis === 'CONFLICTING_SOURCES'
          ) {
            violations.push(
              `${q.id}: VERIFIED cannot use basis "${q.answerProvenance.basis}"`,
            );
          }
        }

        if (q.verificationStatus === 'PROVISIONAL') {
          if (q.correctOptionIds.length < 1) {
            violations.push(`${q.id}: PROVISIONAL must have non-empty correctOptionIds`);
          }
          if (
            (q.questionType === 'single_choice' || q.questionType === 'true_false') &&
            q.correctOptionIds.length !== 1
          ) {
            violations.push(
              `${q.id}: PROVISIONAL ${q.questionType} must have exactly 1 correctOptionId`,
            );
          }
        }

        if (q.verificationStatus === 'CONFLICTING') {
          const competing = q.answerProvenance.competingAnswers ?? [];
          if (competing.length < 2) {
            violations.push(
              `${q.id}: CONFLICTING must provide >= 2 competingAnswers (got ${competing.length})`,
            );
          }
          for (const ca of competing) {
            for (const oid of ca.optionIds) {
              if (!optionIds.has(oid)) {
                violations.push(
                  `${q.id}: competingAnswer references unknown optionId "${oid}"`,
                );
              }
            }
          }
        }
      }

      expect(violations.slice(0, 20)).toEqual([]);
    });

    it('passes Level-1 hint (hints[0]) anti-spoiler check (REG-015)', () => {
      expect(validPack, `Pack ${subjectId} must parse cleanly first`).not.toBeNull();
      if (!validPack) return;

      const spoilers: string[] = [];

      for (const q of validPack.questions) {
        const firstHint = q.hints[0];
        if (!firstHint) continue;
        if (firstHint.level !== 1) {
          spoilers.push(`${q.id}: hints[0].level is ${firstHint.level}, expected 1`);
        }
        const combined = `${firstHint.title}\n${firstHint.content}`;
        for (const rule of HINT_L1_SPOILER_PATTERNS) {
          const match = rule.re.exec(combined);
          if (match) {
            spoilers.push(
              `${q.id}: hints[0] matched [${rule.name}] -> "${match[0].trim()}"`,
            );
          }
        }
      }

      expect(spoilers.slice(0, 20)).toEqual([]);
    });

    it('contains zero broken ASCII control characters (REG-017)', () => {
      expect(validPack, `Pack ${subjectId} must parse cleanly first`).not.toBeNull();
      if (!validPack) return;

      const violations: string[] = [];
      collectControlCharViolations(validPack.questions, 'questions', violations);
      collectControlCharViolations(validPack.lessons, 'lessons', violations);
      collectControlCharViolations(validPack.cheatsheets, 'cheatsheets', violations);
      collectControlCharViolations(validPack.flashcards, 'flashcards', violations);
      collectControlCharViolations(validPack.exams, 'exams', violations);
      collectControlCharViolations(validPack.contexts, 'contexts', violations);

      expect(violations).toEqual([]);
    });

    it('compiles all KaTeX expressions across formulas, questions, lessons, cheatsheets, and flashcards', () => {
      expect(validPack, `Pack ${subjectId} must parse cleanly first`).not.toBeNull();
      if (!validPack) return;

      const errors: string[] = [];
      const counter = { checked: 0 };

      for (const q of validPack.questions) {
        checkMarkdownKatex(q.stem, `questions.${q.id}.stem`, errors, counter);
        for (const opt of q.options) {
          checkMarkdownKatex(opt.text, `questions.${q.id}.options.${opt.id}`, errors, counter);
        }
        checkMarkdownKatex(
          q.explanation.summary,
          `questions.${q.id}.explanation.summary`,
          errors,
          counter,
        );
        checkMarkdownKatex(
          q.explanation.correctReasoning,
          `questions.${q.id}.explanation.correctReasoning`,
          errors,
          counter,
        );
        for (const [idx, step] of (q.explanation.calculationSteps ?? []).entries()) {
          checkMarkdownKatex(
            step,
            `questions.${q.id}.explanation.calculationSteps[${idx}]`,
            errors,
            counter,
          );
        }
        for (const [idx, pitfall] of (q.explanation.commonPitfalls ?? []).entries()) {
          checkMarkdownKatex(
            pitfall,
            `questions.${q.id}.explanation.commonPitfalls[${idx}]`,
            errors,
            counter,
          );
        }
        checkMarkdownKatex(
          q.explanation.keyTakeaway,
          `questions.${q.id}.explanation.keyTakeaway`,
          errors,
          counter,
        );
        for (const [oid, exp] of Object.entries(q.optionExplanations)) {
          checkMarkdownKatex(
            exp,
            `questions.${q.id}.optionExplanations.${oid}`,
            errors,
            counter,
          );
        }
        for (const hint of q.hints) {
          checkMarkdownKatex(
            hint.content,
            `questions.${q.id}.hints.L${hint.level}`,
            errors,
            counter,
          );
        }
      }

      for (const ctx of validPack.contexts) {
        checkMarkdownKatex(ctx.body, `contexts.${ctx.id}.body`, errors, counter);
      }

      for (const les of validPack.lessons) {
        checkMarkdownKatex(les.summary, `lessons.${les.id}.summary`, errors, counter);
        les.objectives.forEach((o, idx) =>
          checkMarkdownKatex(o, `lessons.${les.id}.objectives[${idx}]`, errors, counter),
        );
        les.foundations.forEach((f, idx) =>
          checkMarkdownKatex(f, `lessons.${les.id}.foundations[${idx}]`, errors, counter),
        );
        les.keyPoints.forEach((kp, idx) =>
          checkMarkdownKatex(kp, `lessons.${les.id}.keyPoints[${idx}]`, errors, counter),
        );
        les.definitions.forEach((d, idx) => {
          checkMarkdownKatex(
            d.definition,
            `lessons.${les.id}.definitions[${idx}].definition`,
            errors,
            counter,
          );
          checkMarkdownKatex(
            d.note,
            `lessons.${les.id}.definitions[${idx}].note`,
            errors,
            counter,
          );
        });
        les.formulas.forEach((f, idx) => {
          checkRawLatex(f.latex, `lessons.${les.id}.formulas[${idx}].latex`, errors, counter);
          f.variables.forEach((v, vIdx) => {
            checkMarkdownKatex(
              v.meaning,
              `lessons.${les.id}.formulas[${idx}].variables[${vIdx}].meaning`,
              errors,
              counter,
            );
          });
          checkMarkdownKatex(
            f.conditions,
            `lessons.${les.id}.formulas[${idx}].conditions`,
            errors,
            counter,
          );
          checkMarkdownKatex(
            f.note,
            `lessons.${les.id}.formulas[${idx}].note`,
            errors,
            counter,
          );
        });
        les.examples.forEach((ex, idx) => {
          checkMarkdownKatex(
            ex.context,
            `lessons.${les.id}.examples[${idx}].context`,
            errors,
            counter,
          );
          checkMarkdownKatex(
            ex.analysis,
            `lessons.${les.id}.examples[${idx}].analysis`,
            errors,
            counter,
          );
          checkMarkdownKatex(
            ex.takeaway,
            `lessons.${les.id}.examples[${idx}].takeaway`,
            errors,
            counter,
          );
        });
        les.workedCalculations.forEach((wc, idx) => {
          checkMarkdownKatex(
            wc.problem,
            `lessons.${les.id}.workedCalculations[${idx}].problem`,
            errors,
            counter,
          );
          wc.steps.forEach((st, sIdx) =>
            checkMarkdownKatex(
              st,
              `lessons.${les.id}.workedCalculations[${idx}].steps[${sIdx}]`,
              errors,
              counter,
            ),
          );
          checkMarkdownKatex(
            wc.result,
            `lessons.${les.id}.workedCalculations[${idx}].result`,
            errors,
            counter,
          );
          checkMarkdownKatex(
            wc.note,
            `lessons.${les.id}.workedCalculations[${idx}].note`,
            errors,
            counter,
          );
        });
        les.comparisonTables.forEach((tbl, tIdx) => {
          tbl.headers.forEach((h, hIdx) =>
            checkMarkdownKatex(
              h,
              `lessons.${les.id}.comparisonTables[${tIdx}].headers[${hIdx}]`,
              errors,
              counter,
            ),
          );
          tbl.rows.forEach((row, rIdx) =>
            row.forEach((cell, cIdx) =>
              checkMarkdownKatex(
                cell,
                `lessons.${les.id}.comparisonTables[${tIdx}].rows[${rIdx}][${cIdx}]`,
                errors,
                counter,
              ),
            ),
          );
        });
        les.commonMistakes.forEach((cm, idx) =>
          checkMarkdownKatex(cm, `lessons.${les.id}.commonMistakes[${idx}]`, errors, counter),
        );
        les.mcqTraps.forEach((mt, idx) =>
          checkMarkdownKatex(mt, `lessons.${les.id}.mcqTraps[${idx}]`, errors, counter),
        );
      }

      for (const cs of validPack.cheatsheets) {
        cs.groups.forEach((g, gIdx) => {
          g.entries.forEach((entry, eIdx) => {
            checkMarkdownKatex(
              entry.body,
              `cheatsheets.${cs.id}.groups[${gIdx}].entries[${eIdx}].body`,
              errors,
              counter,
            );
            checkRawLatex(
              entry.latex,
              `cheatsheets.${cs.id}.groups[${gIdx}].entries[${eIdx}].latex`,
              errors,
              counter,
            );
          });
        });
      }

      for (const fc of validPack.flashcards) {
        checkMarkdownKatex(fc.front, `flashcards.${fc.id}.front`, errors, counter);
        checkMarkdownKatex(fc.back, `flashcards.${fc.id}.back`, errors, counter);
      }

      expect(errors, `KaTeX compile errors (${counter.checked} expressions checked)`).toEqual(
        [],
      );
    });

    it('verifies every figureRef.src (and optional originalSrc) exists under public/', () => {
      expect(validPack, `Pack ${subjectId} must parse cleanly first`).not.toBeNull();
      if (!validPack) return;

      const refs = collectPackFigureRefs(validPack);
      const issues: string[] = [];

      for (const { loc, fig } of refs) {
        verifyPublicAssetExists(fig.src, `${loc}.src`, issues);
        if (fig.originalSrc) {
          verifyPublicAssetExists(fig.originalSrc, `${loc}.originalSrc`, issues);
        }
      }

      expect(issues.slice(0, 20)).toEqual([]);
    });
  });
}
