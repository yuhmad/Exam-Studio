import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import {
  LEGACY_EXACT_DUPLICATE_PAIRS,
  buildCustomMockExam,
  buildReportFromSnapshot,
  computeScorecard,
  createExamAttemptRecord,
  dedupeCanonicalQuestions,
  evaluateExamAttempt,
  formatOriginalExamQuestionLabel,
  getCanonicalQuestionId,
  getEffectiveExamCompleteness,
  gradeQuestion,
} from '@/core/engine';
import {
  VERIFICATION_META,
  type Chapter,
  type CheatSheet,
  type OriginalExam,
  type Question,
  type SubjectId,
  type SubjectManifest,
} from '@/core/types';
import { UNCERTAIN_VERIFICATION_COPY, VERIFICATION_LABELS } from '@/core/utils/studentText';
import { VERIFICATION_BADGE_META } from '@/components/StatusBadge';

const ROOT = resolve(process.cwd());

function readJson<T>(relPath: string): T {
  return JSON.parse(readFileSync(resolve(ROOT, relPath), 'utf8')) as T;
}

describe('Wave F2 — Canonical Vietnamese Verification Labels', () => {
  const expectedFull = {
    VERIFIED: 'Đã xác minh',
    PROVISIONAL: 'Đáp án tham khảo',
    CONFLICTING: 'Đáp án còn mâu thuẫn',
    UNVERIFIED: 'Chưa đủ dữ kiện',
  } as const;

  const expectedShort = {
    VERIFIED: 'Xác minh',
    PROVISIONAL: 'Tham khảo',
    CONFLICTING: 'Mâu thuẫn',
    UNVERIFIED: 'Thiếu dữ kiện',
  } as const;

  it('matches exact required Vietnamese labels across all central registries', () => {
    expect(VERIFICATION_LABELS).toEqual(expectedFull);
    expect(UNCERTAIN_VERIFICATION_COPY.PROVISIONAL.label).toBe(expectedFull.PROVISIONAL);
    expect(UNCERTAIN_VERIFICATION_COPY.CONFLICTING.label).toBe(expectedFull.CONFLICTING);
    expect(UNCERTAIN_VERIFICATION_COPY.UNVERIFIED.label).toBe(expectedFull.UNVERIFIED);

    for (const status of Object.keys(expectedFull) as Array<keyof typeof expectedFull>) {
      expect(VERIFICATION_META[status].labelVi).toBe(expectedFull[status]);
      expect(VERIFICATION_META[status].shortLabelVi).toBe(expectedShort[status]);
      expect(VERIFICATION_BADGE_META[status].label).toBe(expectedFull[status]);
      expect(VERIFICATION_BADGE_META[status].shortLabel).toBe(expectedShort[status]);
    }
  });
});

describe('Wave F2 — Grading Policy & Frozen Historical Snapshots', () => {
  const it3190Questions = readJson<Question[]>('public/packs/it3190/questions.json');
  const it3190Chapters = readJson<Chapter[]>('public/packs/it3190/chapters.json');
  const baseVerified: Question = {
    ...it3190Questions[0]!,
    id: 'test-q-v1',
    subjectId: 'it3190',
    chapterId: it3190Chapters[0]!.id,
    verificationStatus: 'VERIFIED',
    questionType: 'single_choice',
    options: [
      { id: 'opt-a', text: 'A' },
      { id: 'opt-b', text: 'B' },
    ],
    correctOptionIds: ['opt-a'],
    answerContractVersion: 1,
  };

  const baseProvisional: Question = {
    ...baseVerified,
    id: 'test-q-p1',
    verificationStatus: 'PROVISIONAL',
    correctOptionIds: ['opt-b'],
  };

  const baseConflicting: Question = {
    ...baseVerified,
    id: 'test-q-c1',
    verificationStatus: 'CONFLICTING',
    correctOptionIds: [],
  };

  const baseUnverified: Question = {
    ...baseVerified,
    id: 'test-q-u1',
    verificationStatus: 'UNVERIFIED',
    correctOptionIds: [],
  };

  it('excludes PROVISIONAL, CONFLICTING, and UNVERIFIED from official score and mistake notebook', () => {
    const provMatch = gradeQuestion(baseProvisional, ['opt-b']);
    expect(provMatch.outcome).toBe('PROVISIONAL_MATCH');
    expect(provMatch.countsTowardOfficialScore).toBe(false);
    expect(provMatch.shouldRecordMistake).toBe(false);
    expect(provMatch.messageVi).toContain('đáp án tham khảo');

    const provMismatch = gradeQuestion(baseProvisional, ['opt-a']);
    expect(provMismatch.outcome).toBe('PROVISIONAL_MISMATCH');
    expect(provMismatch.countsTowardOfficialScore).toBe(false);
    expect(provMismatch.shouldRecordMistake).toBe(false);

    const conf = gradeQuestion(baseConflicting, ['opt-a']);
    expect(conf.outcome).toBe('UNGRADED_CONFLICTING');
    expect(conf.correctOptionIds).toEqual([]);
    expect(conf.countsTowardOfficialScore).toBe(false);
    expect(conf.shouldRecordMistake).toBe(false);

    const unver = gradeQuestion(baseUnverified, ['opt-a']);
    expect(unver.outcome).toBe('UNGRADED_UNVERIFIED');
    expect(unver.correctOptionIds).toEqual([]);
    expect(unver.countsTowardOfficialScore).toBe(false);
    expect(unver.shouldRecordMistake).toBe(false);
    expect(unver.messageVi).toContain('chưa đủ dữ kiện');

    const card = computeScorecard(
      [baseVerified, baseProvisional, baseConflicting, baseUnverified],
      {
        'test-q-v1': ['opt-a'],
        'test-q-p1': ['opt-a'],
        'test-q-c1': ['opt-a'],
        'test-q-u1': ['opt-a'],
      },
    );
    expect(card.verifiedTotal).toBe(1);
    expect(card.verifiedCorrect).toBe(1);
    expect(card.verifiedPercent).toBe(100);
    expect(card.provisionalTotal).toBe(1);
    expect(card.provisionalMismatched).toBe(1);
    expect(card.ungradedTotal).toBe(2);
  });

  it('preserves frozen historical snapshot scores when answerContractVersion bumps or downgrades', () => {
    const v1Questions: Question[] = [
      baseVerified,
      { ...baseVerified, id: 'test-q-v2', correctOptionIds: ['opt-b'] },
    ];
    const chapters: Chapter[] = it3190Chapters;
    const built = buildCustomMockExam(v1Questions, {
      subjectId: 'it3190',
      count: 2,
      durationMinutes: 15,
      seed: 42,
    });
    const draftAttempt = createExamAttemptRecord(built, {
      attemptId: 'att-history-1',
      nowMs: 1_700_000_000_000,
    });
    draftAttempt.answers = {
      'test-q-v1': ['opt-a'], // correct in v1
      'test-q-v2': ['opt-b'], // correct in v1
    };

    const submittedAt = 1_700_000_120_000;
    const initialEval = evaluateExamAttempt(draftAttempt, v1Questions, chapters, submittedAt);
    expect(initialEval.snapshot.verifiedCorrect).toBe(2);
    expect(initialEval.snapshot.verifiedTotal).toBe(2);
    expect(initialEval.snapshot.officialAccuracyPercent).toBe(100);

    const closedAttempt = {
      ...draftAttempt,
      status: 'submitted' as const,
      submittedAt,
      snapshot: initialEval.snapshot,
    };

    // Pack v1.1 flips test-q-v1 key and downgrades test-q-v2 to CONFLICTING [], bumping contract 1 -> 2.
    const v2Questions: Question[] = [
      { ...v1Questions[0]!, correctOptionIds: ['opt-b'], answerContractVersion: 2 },
      {
        ...v1Questions[1]!,
        verificationStatus: 'CONFLICTING',
        correctOptionIds: [],
        answerContractVersion: 2,
      },
    ];

    const frozenReport = buildReportFromSnapshot(closedAttempt, v2Questions, chapters);
    expect(frozenReport.scorecard.verifiedCorrect).toBe(2);
    expect(frozenReport.scorecard.verifiedTotal).toBe(2);
    expect(frozenReport.scorecard.verifiedPercent).toBe(100);
    expect(frozenReport.scorecard.simulatedScaleOfficial.score).toBe(10);
    expect(frozenReport.staleContractQuestionIds.sort()).toEqual(['test-q-v1', 'test-q-v2']);

    // Read-only live comparison reflects v2 keys without mutating the saved snapshot.
    const liveCompare = evaluateExamAttempt(closedAttempt, v2Questions, chapters, submittedAt);
    expect(liveCompare.scorecard.verifiedTotal).toBe(1);
    expect(liveCompare.scorecard.verifiedCorrect).toBe(0);
    expect(liveCompare.scorecard.conflictingCount).toBe(1);
    expect(closedAttempt.snapshot.verifiedCorrect).toBe(2);
    expect(closedAttempt.snapshot.verifiedTotal).toBe(2);
  });
});

describe('Wave F2 — 16 Legacy Exact Duplicate Pairs & Auto Mock Deduplication', () => {
  it('matches the exact 16 triggersAuditWarn pairs in docs/swarm-b/DUPLICATE-ALIAS-MAP.json', () => {
    const aliasDoc = readJson<{
      auditWarnPairs: number;
      pairs: Array<{
        subjectId: SubjectId;
        legacyId: string;
        canonicalId: string;
        triggersAuditWarn: boolean;
        optionJaccard: number;
        keyParity: boolean;
      }>;
    }>('docs/swarm-b/DUPLICATE-ALIAS-MAP.json');

    const warnPairs = aliasDoc.pairs
      .filter((p) => p.triggersAuditWarn)
      .map((p) => `${p.subjectId}:${p.legacyId}->${p.canonicalId}`)
      .sort();

    const codePairs = LEGACY_EXACT_DUPLICATE_PAIRS.map(
      (p) => `${p.subjectId}:${p.legacyId}->${p.canonicalId}`,
    ).sort();

    expect(aliasDoc.auditWarnPairs).toBe(16);
    expect(codePairs).toHaveLength(16);
    expect(codePairs).toEqual(warnPairs);

    // Distinct non-warn pairs must NOT collapse.
    expect(getCanonicalQuestionId('it3120-q-to242b-004')).toBe('it3120-q-to242b-004');
    expect(getCanonicalQuestionId('it3120-q-to242b-001')).toBe('it3120-q-to242b-001');
  });

  it('prefers canonical ID when both exist, preserves legacy ID alone, and dedupes buildCustomMockExam', () => {
    const pair = LEGACY_EXACT_DUPLICATE_PAIRS[0]!;
    const legacyOnly = dedupeCanonicalQuestions([{ id: pair.legacyId }]);
    expect(legacyOnly.canonical.map((q) => q.id)).toEqual([pair.legacyId]);
    expect(legacyOnly.collapsedCount).toBe(0);

    const both = dedupeCanonicalQuestions([{ id: pair.legacyId }, { id: pair.canonicalId }]);
    expect(both.canonical.map((q) => q.id)).toEqual([pair.canonicalId]);
    expect(both.collapsedCount).toBe(1);
  });

  it('never co-samples exact duplicate pairs or non-VERIFIED questions and meets all 31 mock blueprints', () => {
    const expectedPools: Record<SubjectId, { total: number; rawVerified: number; canonicalVerified: number }> = {
      it3190: { total: 286, rawVerified: 231, canonicalVerified: 231 },
      it3180: { total: 1003, rawVerified: 943, canonicalVerified: 937 },
      it3120: { total: 463, rawVerified: 429, canonicalVerified: 419 },
    };

    for (const subjectId of ['it3190', 'it3180', 'it3120'] as const) {
      const questions = readJson<Question[]>(`public/packs/${subjectId}/questions.json`);
      const manifest = readJson<SubjectManifest>(`public/packs/${subjectId}/manifest.json`);
      const exp = expectedPools[subjectId];

      expect(questions).toHaveLength(exp.total);
      const ungradedWithKeys = questions.filter(
        (q) =>
          (q.verificationStatus === 'CONFLICTING' || q.verificationStatus === 'UNVERIFIED') &&
          q.correctOptionIds.length > 0,
      );
      expect(ungradedWithKeys).toEqual([]);

      const rawVerified = questions.filter((q) => q.verificationStatus === 'VERIFIED');
      expect(rawVerified).toHaveLength(exp.rawVerified);

      const builtAll = buildCustomMockExam(questions, {
        subjectId,
        count: exp.rawVerified,
        durationMinutes: 90,
        seed: 123,
      });
      expect(builtAll.actualCount).toBe(exp.canonicalVerified);
      expect(builtAll.shortfallCount).toBe(exp.rawVerified - exp.canonicalVerified);
      expect(builtAll.provisionalIds).toHaveLength(0);
      expect(builtAll.ungradedReviewOnlyIds).toHaveLength(0);

      const canonicalSeen = new Set(builtAll.questionOrder.map(getCanonicalQuestionId));
      expect(canonicalSeen.size).toBe(builtAll.questionOrder.length);

      // Default blueprint meets requested count with strict VERIFIED canonical pool.
      const blueprint = manifest.defaultMockBlueprint;
      const builtBp = buildCustomMockExam(questions, {
        subjectId,
        count: blueprint.questionCount,
        durationMinutes: blueprint.durationMinutes,
        chapterQuotas: blueprint.chapterQuotas,
        seed: 7,
      });
      expect(builtBp.actualCount).toBe(blueprint.questionCount);
      expect(builtBp.shortfallCount).toBe(0);
    }
  });
});

describe('Wave F2 — Original Exam Completeness, Title & Numbering', () => {
  it('never classifies exams with actualQuestionCount < expectedQuestionCount as COMPLETE', () => {
    expect(
      getEffectiveExamCompleteness({
        completeness: 'COMPLETE',
        actualQuestionCount: 42,
        expectedQuestionCount: 50,
      }),
    ).toBe('PARTIAL');
    expect(
      getEffectiveExamCompleteness({
        completeness: 'EXCERPT',
        actualQuestionCount: 5,
        expectedQuestionCount: 5,
      }),
    ).toBe('EXCERPT');
    expect(
      getEffectiveExamCompleteness({
        completeness: 'COMPLETE',
        actualQuestionCount: 40,
        expectedQuestionCount: 40,
      }),
    ).toBe('COMPLETE');

    const it3180Exams = readJson<OriginalExam[]>('public/packs/it3180/exams.json');
    for (const id of [
      'it3180-exam-lms-final',
      'it3180-exam-20221-kip31-final',
      'it3180-exam-20242-lms-ch06',
    ]) {
      const ex = it3180Exams.find((item) => item.id === id);
      expect(ex).toBeDefined();
      expect(getEffectiveExamCompleteness(ex!)).toBe('PARTIAL');
    }

    const it3120Exams = readJson<OriginalExam[]>('public/packs/it3120/exams.json');
    const exam20211 = it3120Exams.find((item) => item.id === 'it3120-exam-20211-final');
    expect(exam20211).toBeDefined();
    expect(exam20211!.actualQuestionCount).toBe(40);
    expect(exam20211!.expectedQuestionCount).toBe(40);
    expect(getEffectiveExamCompleteness(exam20211!)).toBe('COMPLETE');
    expect(exam20211!.title).not.toContain('Một phần');
  });

  it('formats original paper question number when examId matches originalExamRefs', () => {
    const label = formatOriginalExamQuestionLabel(
      {
        originalExamRefs: [{ examId: 'it3190-exam-20211-final', questionNumber: 'Q2' }],
        sourceRefs: [],
      },
      'it3190-exam-20211-final',
      0,
      44,
    );
    expect(label).toBe('Q2 (1/44)');
    expect(
      formatOriginalExamQuestionLabel(
        {
          originalExamRefs: [{ examId: 'it3120-exam-20242-kip3', questionNumber: '2' }],
          sourceRefs: [],
        },
        'it3120-exam-20242-kip3',
        1,
        20,
      ),
    ).toBe('Câu 2 (2/20)');
    expect(
      formatOriginalExamQuestionLabel(
        {
          originalExamRefs: [{ examId: 'it3120-exam-20242-kip3', questionNumber: 'Câu 5' }],
          sourceRefs: [],
        },
        'it3120-exam-20242-kip3',
        4,
        20,
      ),
    ).toBe('Câu 5 (5/20)');
    expect(
      formatOriginalExamQuestionLabel({ originalExamRefs: [], sourceRefs: [] }, null, 2, 20),
    ).toBe('Câu 3/20');
  });
});

describe('Wave F2 — Cheat Sheet Chapter Attribution (IT3190/IT3180/IT3120)', () => {
  it('attributes multi-chapter sheet entries via group.topicId -> chapterId with all 12 IT3190 chapters > 0', () => {
    const expectedTotals: Record<SubjectId, number> = {
      it3190: 63,
      it3180: 39,
      it3120: 29,
    };

    for (const subjectId of ['it3190', 'it3180', 'it3120'] as const) {
      const chapters = readJson<Chapter[]>(`public/packs/${subjectId}/chapters.json`);
      const sheets = readJson<CheatSheet[]>(`public/packs/${subjectId}/cheatsheets.json`);
      const topicToChapter = new Map<string, string>();
      for (const ch of chapters) {
        for (const tp of ch.topics) {
          topicToChapter.set(tp.id, ch.id);
        }
      }

      const byChapter = new Map<string, number>();
      for (const cs of sheets) {
        for (const g of cs.groups) {
          const cid = cs.chapterId ?? (g.topicId ? topicToChapter.get(g.topicId) : undefined);
          expect(cid).toBeDefined();
          byChapter.set(cid!, (byChapter.get(cid!) ?? 0) + g.entries.length);
        }
      }

      const sum = Array.from(byChapter.values()).reduce((a, b) => a + b, 0);
      expect(sum).toBe(expectedTotals[subjectId]);

      if (subjectId === 'it3190') {
        expect(chapters).toHaveLength(12);
        for (const ch of chapters) {
          expect(byChapter.get(ch.id) ?? 0).toBeGreaterThan(0);
        }
      }
    }
  });
});
