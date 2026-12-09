/**
 * Exam Studio v1.1 — Wave F3.2 & F3.3 Math Rendering & Text Hygiene Regression Suite
 */
import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { render } from '@testing-library/react';
import {
  MathText,
  isMathDefinitionSymbol,
  wrapDisplayLatex,
  wrapMathSymbol,
} from '@/components/MathText';
import { sanitizeStudentText } from '@/core/utils/studentText';
import type { Lesson, Question } from '@/core/types';

const PACKS_ROOT = path.resolve(process.cwd(), 'public', 'packs');

function readJson<T>(subject: string, shard: string): T {
  const fullPath = path.join(PACKS_ROOT, subject, shard);
  return JSON.parse(fs.readFileSync(fullPath, 'utf8')) as T;
}

describe('wrapDisplayLatex & delimiter parity', () => {
  it('normalizes bare, $...$, $$...$$, and \\[...\\] equations into display math', () => {
    expect(wrapDisplayLatex('x^2 + 1')).toBe('$$x^2 + 1$$');
    expect(wrapDisplayLatex('$x^2 + 1$')).toBe('$$x^2 + 1$$');
    expect(wrapDisplayLatex('$$x^2 + 1$$')).toBe('$$x^2 + 1$$');
    expect(wrapDisplayLatex('\\[x^2 + 1\\]')).toBe('$$x^2 + 1$$');
    expect(wrapDisplayLatex('   ')).toBe('');
  });

  it('renders \\[...\\], $$...$$, and $...$ via KaTeX without .katex-error', () => {
    const bracket = render(<MathText text={'\\[w^* = \\arg\\min_w \\Omega(w)\\]'} />);
    expect(bracket.container.querySelector('.katex-display')).not.toBeNull();
    expect(bracket.container.querySelector('.katex-error')).toBeNull();

    const dollars = render(<MathText text={'$$w^* = \\arg\\min_w \\Omega(w)$$'} />);
    expect(dollars.container.querySelector('.katex-display')).not.toBeNull();
    expect(dollars.container.querySelector('.katex-error')).toBeNull();

    const inline = render(<MathText text={'Tham số $\\lambda \\ge 0$.'} inline />);
    expect(inline.container.querySelector('.katex')).not.toBeNull();
    expect(inline.container.querySelector('.katex-error')).toBeNull();
    expect(inline.container.querySelector('.katex-html')?.textContent ?? '').not.toContain(
      '\\lambda',
    );
  });
});

describe('IT3190 Product Owner repro formula symbol tables', () => {
  it('renders every variable symbol of overfitting & regularized objective formulas with KaTeX', () => {
    const lessons = readJson<Lesson[]>('it3190', 'lessons.json');
    const les01 = lessons.find((l) => l.id === 'it3190-les-01-ml-intro-overfitting');
    expect(les01).toBeDefined();

    const targetNames = [
      'Điều kiện quá khớp của giả thuyết h so với g',
      'Nguyên lý điều chuẩn tổng quát (Regularized Objective)',
    ];
    const targetRawCommands = [
      '\\operatorname',
      '\\mathcal',
      '\\text',
      '\\Omega',
      '\\lambda',
      '\\ge',
    ];

    for (const name of targetNames) {
      const formula = les01!.formulas.find((f) => f.name === name);
      expect(formula, `Missing formula: ${name}`).toBeDefined();

      const eqView = render(<MathText text={wrapDisplayLatex(formula!.latex)} />);
      expect(eqView.container.querySelector('.katex-display')).not.toBeNull();
      expect(eqView.container.querySelector('.katex-error')).toBeNull();

      for (const v of formula!.variables) {
        const view = render(<MathText text={wrapMathSymbol(v.symbol, 'formula-variable')} inline />);
        expect(view.container.querySelector('.katex'), `Expected KaTeX for ${v.symbol}`).not.toBeNull();
        expect(view.container.querySelector('.katex-error'), `KaTeX error for ${v.symbol}`).toBeNull();
        const renderedHtmlText = view.container.querySelector('.katex-html')?.textContent ?? '';
        for (const cmd of targetRawCommands) {
          expect(renderedHtmlText).not.toContain(cmd);
        }
      }
    }
  });

  it('preserves literal curly braces in D = \\{x_i\\} definition symbol', () => {
    const lessons = readJson<Lesson[]>('it3190', 'lessons.json');
    const les01 = lessons.find((l) => l.id === 'it3190-les-01-ml-intro-overfitting');
    const unsup = les01?.definitions.find((d) => d.symbol?.includes('x_i'));
    expect(unsup?.symbol).toBe('D = \\{x_i\\}');

    const wrapped = wrapMathSymbol(unsup!.symbol!, 'definition-symbol');
    expect(wrapped).toBe('$D = \\{x_i\\}$');
    const { container } = render(<MathText text={wrapped} inline />);
    expect(container.querySelector('.katex')).not.toBeNull();
    expect(container.querySelector('.katex-error')).toBeNull();
    const visible = container.querySelector('.katex-html')?.textContent ?? '';
    expect(visible).toContain('{');
    expect(visible).toContain('}');
  });
});

describe('Full 3-subject structured symbol coverage & non-math preservation', () => {
  it('renders all 125 formula variable symbols across IT3190, IT3180, IT3120 with 0 .katex-error', () => {
    let total = 0;
    for (const subj of ['it3190', 'it3180', 'it3120']) {
      const lessons = readJson<Lesson[]>(subj, 'lessons.json');
      for (const lesson of lessons) {
        for (const formula of lesson.formulas) {
          for (const variable of formula.variables) {
            total += 1;
            const wrapped = wrapMathSymbol(variable.symbol, 'formula-variable');
            const { container, unmount } = render(<MathText text={wrapped} inline />);
            expect(
              container.querySelector('.katex'),
              `[${subj}/${lesson.id}] variable symbol did not render KaTeX: ${variable.symbol}`,
            ).not.toBeNull();
            expect(
              container.querySelector('.katex-error'),
              `[${subj}/${lesson.id}] KaTeX error on variable symbol: ${variable.symbol}`,
            ).toBeNull();
            unmount();
          }
        }
      }
    }
    expect(total).toBe(125);
  });

  it('renders all 26 IT3190 definition symbols via KaTeX with 0 .katex-error', () => {
    const lessons = readJson<Lesson[]>('it3190', 'lessons.json');
    let count = 0;
    for (const lesson of lessons) {
      for (const def of lesson.definitions) {
        if (!def.symbol) continue;
        count += 1;
        expect(isMathDefinitionSymbol(def.symbol), `Should classify as math: ${def.symbol}`).toBe(true);
        const { container, unmount } = render(
          <MathText text={wrapMathSymbol(def.symbol, 'definition-symbol')} inline />,
        );
        expect(container.querySelector('.katex')).not.toBeNull();
        expect(container.querySelector('.katex-error')).toBeNull();
        unmount();
      }
    }
    expect(count).toBe(26);
  });

  it('preserves all 32 IT3120 UML definition symbols verbatim without KaTeX wrapping', () => {
    const lessons = readJson<Lesson[]>('it3120', 'lessons.json');
    let count = 0;
    for (const lesson of lessons) {
      for (const def of lesson.definitions) {
        if (!def.symbol) continue;
        count += 1;
        expect(
          isMathDefinitionSymbol(def.symbol),
          `UML symbol must NOT be classified as math: ${def.symbol}`,
        ).toBe(false);
        expect(wrapMathSymbol(def.symbol, 'definition-symbol')).toBe(def.symbol.trim());
        const { container, unmount } = render(
          <MathText text={wrapMathSymbol(def.symbol, 'definition-symbol')} inline />,
        );
        expect(container.querySelector('.katex')).toBeNull();
        unmount();
      }
    }
    expect(count).toBe(32);
  });

  it('preserves shell prompts, backticked code, currency, file paths, and \\newline verbatim', () => {
    const samples = [
      'Dùng lệnh: $ git push origin main và $ git status.',
      'Chi phí khoảng $10-$20 mỗi tháng.',
      'Đoạn mã `const p = "\\frac{1}{2}";` phải giữ nguyên.',
      'Đường dẫn mẫu `C:\\project\\src\\app.ts` không phải LaTeX.',
      "Đã bỏ chuỗi lỗi '\\newline' của đề Moodle gốc.",
    ];
    for (const sample of samples) {
      const { container, unmount } = render(<MathText text={sample} />);
      expect(container.querySelector('.katex'), `Unexpected KaTeX in: ${sample}`).toBeNull();
      unmount();
    }
    const pipeTable = render(
      <MathText
        text={['| Biểu thức | Ý nghĩa |', '| --- | --- |', '| $P(A|B)$ | Xác suất có điều kiện |'].join('\n')}
      />,
    );
    expect(pipeTable.container.querySelectorAll('tbody td')).toHaveLength(2);
    expect(pipeTable.container.querySelector('.katex')).not.toBeNull();
    expect(pipeTable.container.querySelector('.katex-error')).toBeNull();
  });

  it('keeps targeted IT3190 calculationSteps and IT3120 gen-003 reasoning free of stray raw LaTeX', () => {
    const it3190Qs = readJson<Question[]>('it3190', 'questions.json');
    for (const qid of [
      'it3190-q-ck211-018',
      'it3190-q-gk261-002',
      'it3190-q-gk261-024',
      'it3190-q-gk261-034',
      'it3190-q-gen-009',
    ]) {
      const q = it3190Qs.find((item) => item.id === qid);
      expect(q).toBeDefined();
      for (const step of q!.explanation.calculationSteps ?? []) {
        expect(step).not.toContain('\\quad');
        const { container, unmount } = render(<MathText text={step} />);
        expect(container.querySelector('.katex-error')).toBeNull();
        unmount();
      }
    }

    const it3120Qs = readJson<Question[]>('it3120', 'questions.json');
    const gen003 = it3120Qs.find((item) => item.id === 'it3120-q-gen-003');
    expect(gen003).toBeDefined();
    expect(gen003!.explanation.correctReasoning).not.toContain('\\tex...');
    const view = render(<MathText text={gen003!.explanation.correctReasoning} />);
    expect(view.container.querySelector('.katex')).not.toBeNull();
    expect(view.container.querySelector('.katex-error')).toBeNull();
  });
});

describe('sanitizeStudentText internal identifier hygiene', () => {
  it('strips raw it31xx-mat-### and it31xx-q-* IDs while preserving page refs and math spans verbatim', () => {
    expect(
      sanitizeStudentText(
        'Theo Slide l05-AD Overview.pdf (it3120-mat-006, tr. 8) với $\\mathcal{L}_{\\text{train}}(w) + \\lambda \\Omega(w)$ và $\\operatorname{error}_{\\text{train}}(h)$.',
      ),
    ).toBe(
      'Theo Slide l05-AD Overview.pdf (tr. 8) với $\\mathcal{L}_{\\text{train}}(w) + \\lambda \\Omega(w)$ và $\\operatorname{error}_{\\text{train}}(h)$.',
    );

    expect(
      sanitizeStudentText(
        'So với câu cùng bảng nhưng $k = 7$ (`it3190-q-ck211-018`, kết quả $c_2$), kết quả đổi nhãn.',
      ),
    ).toBe('So với câu cùng bảng nhưng $k = 7$ (kết quả $c_2$), kết quả đổi nhãn.');

    expect(
      sanitizeStudentText('Mở `it3190-mat-018` trang 14 để đối chiếu bảng $T_1$–$T_6$.'),
    ).toBe('Mở tài liệu gốc trang 14 để đối chiếu bảng $T_1$–$T_6$.');

    expect(sanitizeStudentText('Đúng theo key quiz (\\uf116): rõ ràng.')).toBe(
      'Đúng theo key quiz: rõ ràng.',
    );

    // Ensure math span with braces/underscores and currency are untouched
    expect(sanitizeStudentText('Tính $P(x_j \\mid y = c)$ (C5.1, it3180-mat-019, tr. 17–20).')).toBe(
      'Tính $P(x_j \\mid y = c)$ (C5.1, tr. 17–20).',
    );
  });
});
