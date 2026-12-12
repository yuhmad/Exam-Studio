// @vitest-environment node
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../..');
const PACKS_DIR = path.join(REPO_ROOT, 'public', 'packs');
const BASELINE_PATH = path.join(REPO_ROOT, 'docs', 'swarm-b', 'CONTENT-BASELINE.json');
const PUB_MANIFEST_PATH = path.join(REPO_ROOT, 'docs', 'content', 'PUBLICATION-MANIFEST.json');

const SUBJECT_IDS = ['it3190', 'it3180', 'it3120'] as const;
type SubjectId = (typeof SUBJECT_IDS)[number];

interface PackQuestion {
  id: string;
  subjectId: SubjectId;
  stem: string;
  options: Array<{ id: string; label: string; text: string }>;
  correctOptionIds: string[];
  verificationStatus: 'VERIFIED' | 'PROVISIONAL' | 'CONFLICTING' | 'UNVERIFIED';
  sourceType: string;
  answerProvenance?: {
    competingAnswers?: unknown[];
  };
}

interface PackLesson {
  id: string;
  selfCheckQuestionIds: string[];
}

interface PackExam {
  id: string;
  questionOrder: string[];
  actualQuestionCount: number;
}

function readJson<T>(filePath: string): T {
  return JSON.parse(fs.readFileSync(filePath, 'utf8')) as T;
}

function walkStrings(node: unknown, loc: string, visit: (val: string, loc: string) => void): void {
  if (typeof node === 'string') {
    visit(node, loc);
  } else if (Array.isArray(node)) {
    for (let i = 0; i < node.length; i += 1) {
      walkStrings(node[i], `${loc}[${i}]`, visit);
    }
  } else if (node !== null && typeof node === 'object') {
    for (const [k, v] of Object.entries(node as Record<string, unknown>)) {
      walkStrings(v, `${loc}.${k}`, visit);
    }
  }
}

const SAFE_EMAIL_DOMAIN_RE =
  /@(?:example\.(?:com|org|net|edu)|domain\.com|test\.(?:com|org)|abc\.com|company\.com|localhost)$/i;
const EMAIL_RE = /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g;
const MSSV_RE = /\b(20[12]\d{5})\b/g;
const FBCLID_RE = /\bfbclid=/i;

function isHexChar(ch: string | undefined): boolean {
  return ch !== undefined && /[0-9a-fA-F]/.test(ch);
}

function isLikelyDate8(v: string): boolean {
  const mm = Number(v.slice(4, 6));
  const dd = Number(v.slice(6, 8));
  return mm >= 1 && mm <= 12 && dd >= 1 && dd <= 31;
}

function isLikelyMssv(v: string): boolean {
  const cohort = Number(v.slice(0, 4));
  return cohort >= 2014 && cohort <= 2026 && !isLikelyDate8(v);
}

describe('Swarm B content completion regressions (v1.1)', () => {
  const baseline = readJson<{
    baselineQuestionIdsBySubject: Record<SubjectId, string[]>;
  }>(BASELINE_PATH);

  const questionsBySubject = Object.fromEntries(
    SUBJECT_IDS.map((sid) => [
      sid,
      readJson<PackQuestion[]>(path.join(PACKS_DIR, sid, 'questions.json')),
    ]),
  ) as Record<SubjectId, PackQuestion[]>;

  const lessonsBySubject = Object.fromEntries(
    SUBJECT_IDS.map((sid) => [
      sid,
      readJson<PackLesson[]>(path.join(PACKS_DIR, sid, 'lessons.json')),
    ]),
  ) as Record<SubjectId, PackLesson[]>;

  const examsBySubject = Object.fromEntries(
    SUBJECT_IDS.map((sid) => [
      sid,
      readJson<PackExam[]>(path.join(PACKS_DIR, sid, 'exams.json')),
    ]),
  ) as Record<SubjectId, PackExam[]>;

  it('(a) preserves all 1,185 published v1.0.0 baseline question IDs', () => {
    const missing: string[] = [];
    let baselineTotal = 0;
    for (const sid of SUBJECT_IDS) {
      const expectedIds = baseline.baselineQuestionIdsBySubject[sid];
      baselineTotal += expectedIds.length;
      const present = new Set(questionsBySubject[sid].map((q) => q.id));
      for (const id of expectedIds) {
        if (!present.has(id)) missing.push(id);
      }
    }
    expect(baselineTotal).toBe(1185);
    expect(missing).toEqual([]);
  });

  it('(b) keeps correctOptionIds empty for all CONFLICTING and UNVERIFIED questions', () => {
    const violations: string[] = [];
    for (const sid of SUBJECT_IDS) {
      for (const q of questionsBySubject[sid]) {
        if (
          (q.verificationStatus === 'CONFLICTING' || q.verificationStatus === 'UNVERIFIED') &&
          q.correctOptionIds.length > 0
        ) {
          violations.push(`${q.id} (${q.verificationStatus}: ${q.correctOptionIds.join(',')})`);
        }
      }
    }
    expect(violations).toEqual([]);
  });

  it('(c) requires competingAnswers.length >= 2 on every CONFLICTING question', () => {
    const violations: string[] = [];
    for (const sid of SUBJECT_IDS) {
      for (const q of questionsBySubject[sid]) {
        if (q.verificationStatus === 'CONFLICTING') {
          const count = q.answerProvenance?.competingAnswers?.length ?? 0;
          if (count < 2) violations.push(`${q.id} (competingAnswers=${count})`);
        }
      }
    }
    expect(violations).toEqual([]);
  });

  it('(d) links only existing VERIFIED questions in lesson selfCheckQuestionIds', () => {
    const violations: string[] = [];
    for (const sid of SUBJECT_IDS) {
      const qMap = new Map(questionsBySubject[sid].map((q) => [q.id, q]));
      for (const lesson of lessonsBySubject[sid]) {
        for (const qid of lesson.selfCheckQuestionIds) {
          const q = qMap.get(qid);
          if (!q) {
            violations.push(`${lesson.id}: missing ${qid}`);
          } else if (q.verificationStatus !== 'VERIFIED') {
            violations.push(`${lesson.id}: ${qid} is ${q.verificationStatus}`);
          }
        }
      }
    }
    expect(violations).toEqual([]);
  });

  it('(e) forbids GENERATED_PRACTICE questions inside OriginalExam.questionOrder', () => {
    const violations: string[] = [];
    for (const sid of SUBJECT_IDS) {
      const qMap = new Map(questionsBySubject[sid].map((q) => [q.id, q]));
      for (const exam of examsBySubject[sid]) {
        expect(exam.actualQuestionCount).toBe(exam.questionOrder.length);
        for (const qid of exam.questionOrder) {
          const q = qMap.get(qid);
          if (!q) {
            violations.push(`${exam.id}: missing ${qid}`);
          } else if (q.sourceType === 'GENERATED_PRACTICE') {
            violations.push(`${exam.id}: GENERATED_PRACTICE ${qid}`);
          }
        }
      }
    }
    expect(violations).toEqual([]);
  });

  it('(f) contains zero leaked Moodle UI suffixes or OMR bubble grids in stems/options', () => {
    const leakChecks: ReadonlyArray<{ name: string; re: RegExp }> = [
      { name: 'moodle-correct-mark', re: /\bCorrect\s+Mark\s+1\.00\b/i },
      { name: 'moodle-trailing-correct', re: /[?.!:"')\]…]\s+Correct\s*$/ },
      { name: 'moodle-newline-score', re: /\n1\.00(?:\s|$)/ },
      { name: 'omr-bubble-grid', re: /⚪/u },
    ];
    const hits: string[] = [];
    for (const sid of SUBJECT_IDS) {
      for (const q of questionsBySubject[sid]) {
        const targets: Array<[string, string]> = [[`${q.id}.stem`, q.stem]];
        for (const opt of q.options) {
          targets.push([`${q.id}.options.${opt.id}`, opt.text]);
        }
        for (const [loc, text] of targets) {
          for (const chk of leakChecks) {
            if (chk.re.test(text)) hits.push(`${loc}:${chk.name}`);
          }
        }
      }
    }
    expect(hits).toEqual([]);
  });

  it('(g) contains zero raw 8-digit MSSV candidates, non-example emails, or fbclid links in public/packs/', () => {
    const hits: string[] = [];
    for (const sid of SUBJECT_IDS) {
      const dir = path.join(PACKS_DIR, sid);
      for (const fname of fs.readdirSync(dir).filter((f) => f.endsWith('.json')).sort()) {
        const parsed = readJson<unknown>(path.join(dir, fname));
        walkStrings(parsed, `${sid}/${fname}`, (val, loc) => {
          EMAIL_RE.lastIndex = 0;
          const emails = (val.match(EMAIL_RE) ?? []).filter((e) => !SAFE_EMAIL_DOMAIN_RE.test(e));
          if (emails.length > 0) hits.push(`${loc}:EMAIL(${emails.length})`);

          MSSV_RE.lastIndex = 0;
          let m: RegExpExecArray | null;
          while ((m = MSSV_RE.exec(val)) !== null) {
            if (isHexChar(val[m.index - 1]) || isHexChar(val[m.index + m[0].length])) continue;
            if (isLikelyMssv(m[1])) hits.push(`${loc}:MSSV`);
          }

          if (FBCLID_RE.test(val)) hits.push(`${loc}:FBCLID`);
        });
      }
    }
    expect(hits).toEqual([]);
  });

  it('(h) enforces post-authorization fail-closed invariants in PUBLICATION-MANIFEST.json', () => {
    const manifest = readJson<{
      ownerAuthorization?: { decidedAt?: string; decision?: string };
      materials: Array<{
        materialId: string;
        subjectId: string;
        publicationStatus: string;
        piiStatus: string;
        sha256: string;
        sanitizedSha256?: string | null;
        r2ObjectKey: string | null;
        cloudflareWorkersStaticEligible?: boolean;
        duplicateOf?: string | null;
        ownerAuthorization?: { decision?: string } | null;
        visualVerification?: { status?: string } | null;
      }>;
    }>(PUB_MANIFEST_PATH);

    const SAFE_BASELINE_OBJECT_KEY_RE =
      /^materials\/it31(90|80|20)\/it31(90|80|20)-mat-\d{3}-[0-9a-f]{8}\.pdf$/;
    const SAFE_OOP_OBJECT_KEY_RE =
      /^materials\/it3100\/it3100-mat-\d{3}-[0-9a-f]{8}\.pdf$/;

    expect(manifest.ownerAuthorization?.decidedAt).toBe('2026-12-09T20:00:00+07:00');
    expect(manifest.materials.length).toBe(198);

    // 1. Strict non-regression assertions for the 3 baseline subjects (141 total, 139 APPROVED_PUBLIC)
    const baselineMaterials = manifest.materials.filter((m) => m.subjectId !== 'it3100');
    expect(baselineMaterials.length).toBe(142);

    const approvedBaseline = baselineMaterials.filter(
      (m) => m.publicationStatus === 'APPROVED_PUBLIC',
    );
    expect(approvedBaseline.length).toBe(140);

    const invalidBaselineApproved: string[] = [];
    for (const m of approvedBaseline) {
      if (m.piiStatus !== 'CLEAN' && m.piiStatus !== 'REDACTED_VERIFIED') {
        invalidBaselineApproved.push(`${m.materialId}:piiStatus=${m.piiStatus}`);
      }
      if (typeof m.r2ObjectKey !== 'string' || !SAFE_BASELINE_OBJECT_KEY_RE.test(m.r2ObjectKey)) {
        invalidBaselineApproved.push(`${m.materialId}:r2ObjectKey=${String(m.r2ObjectKey)}`);
      }
      if (m.ownerAuthorization?.decision !== 'APPROVED_PUBLIC') {
        invalidBaselineApproved.push(
          `${m.materialId}:ownerAuth=${String(m.ownerAuthorization?.decision)}`,
        );
      }
    }
    expect(invalidBaselineApproved).toEqual([]);

    const redactedBaseline = approvedBaseline.filter((m) => m.piiStatus === 'REDACTED_VERIFIED');
    expect(redactedBaseline.length).toBe(26);
    const invalidRedactedBaseline = redactedBaseline
      .filter(
        (m) =>
          !m.sanitizedSha256 ||
          m.sanitizedSha256 === m.sha256 ||
          m.visualVerification?.status !== 'VISUAL_PASS',
      )
      .map((m) => m.materialId);
    expect(invalidRedactedBaseline).toEqual([]);

    const localOnlyBaseline = baselineMaterials.filter((m) => m.publicationStatus === 'LOCAL_ONLY');
    expect(
      localOnlyBaseline.map((m) => ({
        materialId: m.materialId,
        piiStatus: m.piiStatus,
        r2ObjectKey: m.r2ObjectKey,
      })),
    ).toEqual([
      {
        materialId: 'it3120-mat-019',
        piiStatus: 'REDACTION_REQUIRED',
        r2ObjectKey: null,
      },
    ]);

    const duplicateAliasesBaseline = baselineMaterials.filter(
      (m) => m.publicationStatus === 'DUPLICATE_ALIAS',
    );
    expect(
      duplicateAliasesBaseline.map((m) => ({
        materialId: m.materialId,
        duplicateOf: m.duplicateOf,
        r2ObjectKey: m.r2ObjectKey,
      })),
    ).toEqual([
      {
        materialId: 'it3180-mat-069',
        duplicateOf: 'it3180-mat-060',
        r2ObjectKey: null,
      },
    ]);

    const disallowedBaseline = baselineMaterials
      .filter(
        (m) =>
          m.publicationStatus === 'PENDING_OWNER_REVIEW' ||
          m.publicationStatus === 'APPROVED_OPEN_LICENSE' ||
          m.publicationStatus === 'HOLD_PRIVACY' ||
          (m.publicationStatus === 'APPROVED_PUBLIC' && m.piiStatus === 'HOLD_PRIVACY'),
      )
      .map((m) => `${m.materialId}:${m.publicationStatus}:${m.piiStatus}`);
    expect(disallowedBaseline).toEqual([]);

    // 2. Additive strict assertions for IT3100 OOP expansion (56 total, 37 APPROVED_PUBLIC, 19 unapproved)
    const oopMaterials = manifest.materials.filter((m) => m.subjectId === 'it3100');
    expect(oopMaterials.length).toBe(56);

    const approvedOop = oopMaterials.filter((m) => m.publicationStatus === 'APPROVED_PUBLIC');
    expect(approvedOop.length).toBe(37);

    const invalidOopApproved: string[] = [];
    for (const m of approvedOop) {
      if (m.piiStatus !== 'CLEAN' && m.piiStatus !== 'REDACTED_VERIFIED') {
        invalidOopApproved.push(`${m.materialId}:piiStatus=${m.piiStatus}`);
      }
      if (typeof m.r2ObjectKey !== 'string' || !SAFE_OOP_OBJECT_KEY_RE.test(m.r2ObjectKey)) {
        invalidOopApproved.push(`${m.materialId}:r2ObjectKey=${String(m.r2ObjectKey)}`);
      }
      if (m.ownerAuthorization?.decision !== 'APPROVED_PUBLIC') {
        invalidOopApproved.push(
          `${m.materialId}:ownerAuth=${String(m.ownerAuthorization?.decision)}`,
        );
      }
    }
    expect(invalidOopApproved).toEqual([]);

    const redactedOop = approvedOop.filter((m) => m.piiStatus === 'REDACTED_VERIFIED');
    const invalidRedactedOop = redactedOop
      .filter(
        (m) =>
          !m.sanitizedSha256 ||
          m.sanitizedSha256 === m.sha256 ||
          m.visualVerification?.status !== 'VISUAL_PASS',
      )
      .map((m) => m.materialId);
    expect(invalidRedactedOop).toEqual([]);

    const unapprovedOop = oopMaterials.filter((m) => m.publicationStatus !== 'APPROVED_PUBLIC');
    expect(unapprovedOop.length).toBe(19);
    const leakedUnapprovedKeys = unapprovedOop
      .filter((m) => m.r2ObjectKey !== null || m.ownerAuthorization?.decision === 'APPROVED_PUBLIC')
      .map((m) => `${m.materialId}:${m.publicationStatus}:key=${String(m.r2ObjectKey)}`);
    expect(leakedUnapprovedKeys).toEqual([]);

    const oopDuplicateAliases = oopMaterials.filter(
      (m) => m.publicationStatus === 'DUPLICATE_ALIAS',
    );
    expect(
      oopDuplicateAliases.map((m) => ({
        materialId: m.materialId,
        duplicateOf: m.duplicateOf,
        r2ObjectKey: m.r2ObjectKey,
      })),
    ).toEqual([
      {
        materialId: 'it3100-mat-028',
        duplicateOf: 'it3100-mat-029',
        r2ObjectKey: null,
      },
    ]);
  });
});
