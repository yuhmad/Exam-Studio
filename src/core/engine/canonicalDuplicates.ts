import type { ExamCompleteness, OriginalExam, Question, SubjectId } from '../types';

export interface LegacyExactDuplicatePair {
  readonly subjectId: SubjectId;
  readonly legacyId: string;
  readonly canonicalId: string;
}

/**
 * The 16 verified exact legacy duplicate pairs indexed in `docs/swarm-b/DUPLICATE-ALIAS-MAP.json`
 * (`matchType === 'EXACT_STEM_OPTIONS_FIGURE'`, `optionJaccard === 1.0`, `triggersAuditWarn === true`,
 * 16/16 `VERIFIED <-> VERIFIED`, 16/16 `keyParity === true`, zero metadata drift).
 *
 * All baseline v1.0.0 IDs remain intact in `public/packs/` so bookmarks, mistakes, drafts,
 * deep-links, and original exams never break. Only Auto Mock sampling collapses each pair
 * to a single representative so two identical questions cannot appear in the same mock exam.
 *
 * The other 9 variant pairs (`triggersAuditWarn === false`) are intentionally excluded here
 * because they differ in prompt polarity, option set, or shuffled diagram images.
 */
export const LEGACY_EXACT_DUPLICATE_PAIRS: readonly LegacyExactDuplicatePair[] = [
  // IT3120 (10 exact pairs)
  { subjectId: 'it3120', legacyId: 'it3120-q-ck222b-013', canonicalId: 'it3120-q-ck222a-002' },
  { subjectId: 'it3120', legacyId: 'it3120-q-ck211-002', canonicalId: 'it3120-q-ck222a-003' },
  { subjectId: 'it3120', legacyId: 'it3120-q-ck222b-017', canonicalId: 'it3120-q-ck222a-004' },
  { subjectId: 'it3120', legacyId: 'it3120-q-ck222b-009', canonicalId: 'it3120-q-ck222a-006' },
  { subjectId: 'it3120', legacyId: 'it3120-q-ck222b-018', canonicalId: 'it3120-q-ck222a-007' },
  { subjectId: 'it3120', legacyId: 'it3120-q-ck222b-010', canonicalId: 'it3120-q-ck222a-008' },
  { subjectId: 'it3120', legacyId: 'it3120-q-ck222b-016', canonicalId: 'it3120-q-ck222a-010' },
  { subjectId: 'it3120', legacyId: 'it3120-q-ck222b-014', canonicalId: 'it3120-q-ck222a-012' },
  { subjectId: 'it3120', legacyId: 'it3120-q-ck222b-012', canonicalId: 'it3120-q-ck222a-014' },
  { subjectId: 'it3120', legacyId: 'it3120-q-ck211-001', canonicalId: 'it3120-q-ck222b-007' },
  // IT3180 (6 exact pairs)
  { subjectId: 'it3180', legacyId: 'it3180-q-lms-202', canonicalId: 'it3180-q-lms-197' },
  { subjectId: 'it3180', legacyId: 'it3180-q-lms-206', canonicalId: 'it3180-q-lms-198' },
  { subjectId: 'it3180', legacyId: 'it3180-q-lms-200', canonicalId: 'it3180-q-lms-199' },
  { subjectId: 'it3180', legacyId: 'it3180-q-lms-205', canonicalId: 'it3180-q-lms-201' },
  { subjectId: 'it3180', legacyId: 'it3180-q-lms-204', canonicalId: 'it3180-q-lms-203' },
  { subjectId: 'it3180', legacyId: 'it3180-q-f71-023', canonicalId: 'it3180-q-lms-249' },
] as const;

export const LEGACY_EXACT_DUPLICATE_TO_CANONICAL: Readonly<Record<string, string>> = Object.freeze(
  Object.fromEntries(
    LEGACY_EXACT_DUPLICATE_PAIRS.map((pair) => [pair.legacyId, pair.canonicalId]),
  ),
);

/** Returns the canonical representative ID for verified legacy exact duplicates, else `questionId`. */
export function getCanonicalQuestionId(questionId: string): string {
  return LEGACY_EXACT_DUPLICATE_TO_CANONICAL[questionId] ?? questionId;
}

/**
 * Collapses the 16 verified exact duplicate pairs so each concept appears at most once
 * while preferring the canonical ID when both members exist in `questions`.
 */
export function dedupeCanonicalQuestions<T extends Pick<Question, 'id'>>(
  questions: readonly T[],
): { canonical: T[]; collapsedCount: number } {
  const presentIds = new Set<string>();
  for (const q of questions) {
    presentIds.add(q.id);
  }

  const seenCanonical = new Set<string>();
  const canonical: T[] = [];
  let collapsedCount = 0;

  for (const q of questions) {
    const canonicalId = getCanonicalQuestionId(q.id);
    if (canonicalId !== q.id && presentIds.has(canonicalId)) {
      collapsedCount += 1;
      continue;
    }
    if (seenCanonical.has(canonicalId)) {
      collapsedCount += 1;
      continue;
    }
    seenCanonical.add(canonicalId);
    canonical.push(q);
  }

  return { canonical, collapsedCount };
}

/**
 * Computes conservative learner-facing completeness so an exam with fewer digitized
 * questions than its declared expected count is never labeled as full (`COMPLETE` / "Đủ đề").
 */
export function getEffectiveExamCompleteness(
  exam: Pick<OriginalExam, 'completeness' | 'actualQuestionCount' | 'expectedQuestionCount'>,
): ExamCompleteness {
  if (exam.completeness === 'EXCERPT') return 'EXCERPT';
  if (
    exam.completeness === 'PARTIAL' ||
    (exam.expectedQuestionCount !== undefined &&
      exam.actualQuestionCount < exam.expectedQuestionCount)
  ) {
    return 'PARTIAL';
  }
  return 'COMPLETE';
}

/**
 * Formats an exam question's original numbering (when present in `originalExamRefs`),
 * preserving exact exam paper indices alongside its 1-based position.
 */
export function formatOriginalExamQuestionLabel(
  question: Pick<Question, 'originalExamRefs' | 'sourceRefs'>,
  examId: string | null | undefined,
  positionIndex: number,
  totalQuestions: number,
): string {
  if (!examId) {
    return `Câu ${positionIndex + 1}/${totalQuestions}`;
  }
  const ref = question.originalExamRefs.find((r) => r.examId === examId);
  const raw = ref?.questionNumber?.trim();
  if (!raw) {
    return `Câu ${positionIndex + 1}/${totalQuestions}`;
  }
  const label = /^(?:(?:câu|bài)\b|q\s*\d+)/i.test(raw) ? raw : `Câu ${raw}`;
  return `${label} (${positionIndex + 1}/${totalQuestions})`;
}
