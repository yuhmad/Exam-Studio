import { Fragment, useMemo, type ReactNode } from 'react';
import katex from 'katex';
import 'katex/dist/katex.min.css';

type InlineNode =
  | { readonly type: 'text'; readonly value: string }
  | { readonly type: 'math'; readonly value: string; readonly trailingPunct?: string }
  | { readonly type: 'code'; readonly value: string }
  | { readonly type: 'strong'; readonly children: readonly InlineNode[] }
  | { readonly type: 'em'; readonly children: readonly InlineNode[] }
  | { readonly type: 'del'; readonly children: readonly InlineNode[] }
  | { readonly type: 'br' };

type TableAlign = 'left' | 'center' | 'right';

type BlockNode =
  | { readonly type: 'paragraph'; readonly children: readonly InlineNode[] }
  | { readonly type: 'displayMath'; readonly value: string }
  | { readonly type: 'codeBlock'; readonly lang: string; readonly code: string }
  | {
      readonly type: 'table';
      readonly headers: readonly (readonly InlineNode[])[];
      readonly alignments: readonly TableAlign[];
      readonly rows: readonly (readonly (readonly InlineNode[])[])[];
    }
  | {
      readonly type: 'list';
      readonly ordered: boolean;
      readonly start: number;
      readonly items: readonly (readonly InlineNode[])[];
    }
  | { readonly type: 'blockquote'; readonly children: readonly InlineNode[] }
  | { readonly type: 'heading'; readonly level: 1 | 2 | 3 | 4; readonly children: readonly InlineNode[] };

const TRAILING_PUNCT_RE = /^[.,;:!?)\]}»”’]+/;
const WORD_CHAR_RE = /[\p{L}\p{N}]/u;
const TABLE_SEP_RE = /^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/;
const UL_ITEM_RE = /^\s*[-*+]\s+(.*)$/;
const OL_ITEM_RE = /^\s*(\d+)\.\s+(.*)$/;
const HEADING_RE = /^(#{1,4})\s+(.+)$/;
const FENCE_OPEN_RE = /^(`{3,}|~{3,})([a-zA-Z0-9_+#.-]*)\s*$/;

function isWordChar(ch: string | undefined): boolean {
  return ch !== undefined && WORD_CHAR_RE.test(ch);
}

function isEscaped(src: string, index: number): boolean {
  let backslashes = 0;
  let i = index - 1;
  while (i >= 0 && src[i] === '\\') {
    backslashes += 1;
    i -= 1;
  }
  return backslashes % 2 === 1;
}

/**
 * Finds the matching closing `$` for an inline math opening `$` at `openIdx`.
 * Avoids false positives on currency like `$10`, `$10 - $20`, `$10-$20`, and escaped `\$`.
 */
function findInlineMathClose(src: string, openIdx: number): number {
  const afterOpen = src[openIdx + 1];
  if (afterOpen === undefined || afterOpen === '$' || /\s/.test(afterOpen)) {
    return -1;
  }

  for (let i = openIdx + 1; i < src.length; i += 1) {
    const ch = src[i];
    if (ch === '\n' && src[i + 1] === '\n') {
      return -1;
    }
    if (ch === '$' && !isEscaped(src, i)) {
      // Do not consume a `$$` display delimiter as inline close
      if (src[i + 1] === '$') return -1;
      const beforeClose = src[i - 1];
      if (beforeClose === undefined || /\s/.test(beforeClose)) {
        return -1;
      }
      const afterClose = src[i + 1];
      // Reject currency ranges like `$10-$20` where closing `$` is immediately followed by a digit
      if (afterClose !== undefined && /[0-9]/.test(afterClose)) {
        return -1;
      }
      return i;
    }
  }
  return -1;
}

function findInlineDelimiter(src: string, start: number, delim: string): number {
  const len = delim.length;
  for (let i = start; i <= src.length - len; i += 1) {
    if (src.slice(i, i + len) === delim && !isEscaped(src, i)) {
      if (src[i - 1] !== undefined && /\s/.test(src[i - 1]!)) continue;
      if (delim === '_' && (src[i + len] === '_' || isWordChar(src[i + len]))) continue;
      return i;
    }
  }
  return -1;
}

function parseInline(input: string, depth = 0): InlineNode[] {
  const nodes: InlineNode[] = [];
  let textBuf = '';
  let i = 0;

  const flushText = () => {
    if (textBuf.length > 0) {
      nodes.push({ type: 'text', value: textBuf });
      textBuf = '';
    }
  };

  while (i < input.length) {
    const ch = input[i]!;

    // Single newline -> soft line break
    if (ch === '\n') {
      flushText();
      nodes.push({ type: 'br' });
      i += 1;
      continue;
    }

    // Escaped markdown/LaTeX punctuation
    if (ch === '\\' && i + 1 < input.length) {
      const next = input[i + 1]!;
      if (next === '$' || next === '`' || next === '*' || next === '_' || next === '~' || next === '|') {
        textBuf += next;
        i += 2;
        continue;
      }
    }

    // Inline code (`...` or ``...``)
    if (ch === '`') {
      let ticks = 1;
      while (input[i + ticks] === '`') ticks += 1;
      const fence = '`'.repeat(ticks);
      const closeIdx = input.indexOf(fence, i + ticks);
      if (closeIdx !== -1) {
        flushText();
        const rawCode = input.slice(i + ticks, closeIdx);
        const trimmed =
          rawCode.length >= 2 && rawCode.startsWith(' ') && rawCode.endsWith(' ') && rawCode.trim().length > 0
            ? rawCode.slice(1, -1)
            : rawCode;
        nodes.push({ type: 'code', value: trimmed });
        i = closeIdx + ticks;
        continue;
      }
    }

    // Inline math $...$ (also supports embedded $$...$$ when rendered inline)
    if (ch === '$' && input[i + 1] !== '$') {
      const closeIdx = findInlineMathClose(input, i);
      if (closeIdx !== -1) {
        const expr = input.slice(i + 1, closeIdx);
        flushText();
        let nextIdx = closeIdx + 1;
        const rest = input.slice(nextIdx);
        const punctMatch = TRAILING_PUNCT_RE.exec(rest);
        let trailingPunct: string | undefined;
        if (punctMatch && punctMatch[0].length > 0) {
          trailingPunct = punctMatch[0];
          nextIdx += trailingPunct.length;
        }
        nodes.push(
          trailingPunct !== undefined
            ? { type: 'math', value: expr, trailingPunct }
            : { type: 'math', value: expr },
        );
        i = nextIdx;
        continue;
      }
    }

    // Inline $$...$$ fallback when inside `inline` mode or table cell
    if (ch === '$' && input[i + 1] === '$') {
      const closeIdx = input.indexOf('$$', i + 2);
      if (closeIdx !== -1 && !isEscaped(input, closeIdx)) {
        const expr = input.slice(i + 2, closeIdx).trim();
        if (expr.length > 0) {
          flushText();
          nodes.push({ type: 'math', value: expr });
          i = closeIdx + 2;
          continue;
        }
      }
    }

    if (depth < 4) {
      // Bold **...** only (matches src/core/utils/markdown.ts so Python/pseudocode
      // dunder & snake identifiers like `__init__`, `foo__bar__baz` stay verbatim).
      if (ch === '*' && input[i + 1] === '*') {
        const afterDelim = input[i + 2];
        if (afterDelim !== undefined && !/\s/.test(afterDelim)) {
          const closeIdx = findInlineDelimiter(input, i + 2, '**');
          if (closeIdx !== -1 && closeIdx > i + 2) {
            flushText();
            nodes.push({
              type: 'strong',
              children: parseInline(input.slice(i + 2, closeIdx), depth + 1),
            });
            i = closeIdx + 2;
            continue;
          }
        }
      }

      // Strikethrough ~~...~~
      if (ch === '~' && input[i + 1] === '~') {
        const afterDelim = input[i + 2];
        if (afterDelim !== undefined && !/\s/.test(afterDelim)) {
          const closeIdx = findInlineDelimiter(input, i + 2, '~~');
          if (closeIdx !== -1 && closeIdx > i + 2) {
            flushText();
            nodes.push({
              type: 'del',
              children: parseInline(input.slice(i + 2, closeIdx), depth + 1),
            });
            i = closeIdx + 2;
            continue;
          }
        }
      }

      // Italic *...* or _..._ (reject adjacent `_` so `__init__` never becomes `_<em>init</em>_`)
      if (ch === '*' || ch === '_') {
        const afterDelim = input[i + 1];
        const beforeDelim = input[i - 1];
        const boundaryOk = ch === '*' || (beforeDelim !== '_' && !isWordChar(beforeDelim));
        if (
          boundaryOk &&
          afterDelim !== undefined &&
          afterDelim !== ch &&
          !/\s/.test(afterDelim)
        ) {
          const closeIdx = findInlineDelimiter(input, i + 1, ch);
          if (closeIdx !== -1 && closeIdx > i + 1) {
            flushText();
            nodes.push({
              type: 'em',
              children: parseInline(input.slice(i + 1, closeIdx), depth + 1),
            });
            i = closeIdx + 1;
            continue;
          }
        }
      }
    }

    textBuf += ch;
    i += 1;
  }

  flushText();
  return nodes;
}

/**
 * Splits a Markdown pipe table row while keeping pipes inside `$...$`, `` `...` ``,
 * and escaped `\|` intact (crucial for conditional probability `$P(A|B)$`).
 */
function splitTableRow(line: string): string[] {
  const trimmed = line.trim();
  const cells: string[] = [];
  let current = '';
  let inCode = false;
  let inMath = false;

  for (let i = 0; i < trimmed.length; i += 1) {
    const ch = trimmed[i]!;
    if (ch === '\\' && i + 1 < trimmed.length) {
      const next = trimmed[i + 1]!;
      if (next === '|' && !inCode && !inMath) {
        current += '|';
        i += 1;
        continue;
      }
      current += ch + next;
      i += 1;
      continue;
    }
    if (ch === '`' && !inMath) {
      inCode = !inCode;
      current += ch;
      continue;
    }
    if (ch === '$' && !inCode) {
      if (trimmed[i + 1] === '$') {
        current += '$$';
        i += 1;
        continue;
      }
      inMath = !inMath;
      current += ch;
      continue;
    }
    if (ch === '|' && !inCode && !inMath) {
      cells.push(current.trim());
      current = '';
      continue;
    }
    current += ch;
  }
  cells.push(current.trim());

  if (trimmed.startsWith('|') && cells[0] === '') {
    cells.shift();
  }
  if (trimmed.endsWith('|') && cells[cells.length - 1] === '') {
    cells.pop();
  }
  return cells;
}

function parseTableAlignments(sepLine: string, colCount: number): TableAlign[] {
  const rawCells = splitTableRow(sepLine);
  const out: TableAlign[] = [];
  for (let i = 0; i < colCount; i += 1) {
    const cell = (rawCells[i] ?? '').trim();
    const startsColon = cell.startsWith(':');
    const endsColon = cell.endsWith(':');
    if (startsColon && endsColon) {
      out.push('center');
    } else if (endsColon) {
      out.push('right');
    } else {
      out.push('left');
    }
  }
  return out;
}

/**
 * Splits paragraph text if it contains embedded `$$...$$` display math blocks.
 */
function pushParagraphWithDisplayMath(text: string, out: BlockNode[]): void {
  let cursor = 0;
  while (cursor < text.length) {
    const openIdx = text.indexOf('$$', cursor);
    if (openIdx === -1 || isEscaped(text, openIdx)) {
      const rem = text.slice(cursor).trim();
      if (rem.length > 0) {
        out.push({ type: 'paragraph', children: parseInline(rem) });
      }
      break;
    }
    const closeIdx = text.indexOf('$$', openIdx + 2);
    if (closeIdx === -1 || isEscaped(text, closeIdx)) {
      const rem = text.slice(cursor).trim();
      if (rem.length > 0) {
        out.push({ type: 'paragraph', children: parseInline(rem) });
      }
      break;
    }
    const before = text.slice(cursor, openIdx).trim();
    if (before.length > 0) {
      out.push({ type: 'paragraph', children: parseInline(before) });
    }
    const expr = text.slice(openIdx + 2, closeIdx).trim();
    if (expr.length > 0) {
      out.push({ type: 'displayMath', value: expr });
    }
    cursor = closeIdx + 2;
  }
}

function parseBlocks(raw: string): BlockNode[] {
  const normalized = raw.replace(/\r\n?/g, '\n');
  const lines = normalized.split('\n');
  const blocks: BlockNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i]!;
    const trimmed = line.trim();

    if (trimmed.length === 0) {
      i += 1;
      continue;
    }

    // Fenced code block (``` or ~~~)
    const fenceMatch = FENCE_OPEN_RE.exec(trimmed);
    if (fenceMatch) {
      const fenceChars = fenceMatch[1]!;
      const fenceChar = fenceChars[0]!;
      const lang = fenceMatch[2] ?? '';
      const codeLines: string[] = [];
      i += 1;
      while (i < lines.length) {
        const closeLine = lines[i]!.trim();
        if (
          closeLine.length >= fenceChars.length &&
          closeLine.split('').every((c) => c === fenceChar)
        ) {
          i += 1;
          break;
        }
        codeLines.push(lines[i]!);
        i += 1;
      }
      blocks.push({ type: 'codeBlock', lang, code: codeLines.join('\n') });
      continue;
    }

    // Standalone single-line `\[...\]` display math block
    if (trimmed.startsWith('\\[') && trimmed.length >= 4 && trimmed.endsWith('\\]')) {
      const expr = trimmed.slice(2, -2).trim();
      if (expr.length > 0) {
        blocks.push({ type: 'displayMath', value: expr });
      }
      i += 1;
      continue;
    }

    // Multi-line or standalone display math block $$...$$
    if (trimmed.startsWith('$$')) {
      if (trimmed.length >= 4 && trimmed.endsWith('$$')) {
        const expr = trimmed.slice(2, -2).trim();
        if (expr.length > 0) {
          blocks.push({ type: 'displayMath', value: expr });
        }
        i += 1;
        continue;
      }
      const mathLines: string[] = [];
      const firstRest = trimmed.slice(2);
      if (firstRest.length > 0) mathLines.push(firstRest);
      i += 1;
      let closed = false;
      while (i < lines.length) {
        const cur = lines[i]!;
        const endIdx = cur.indexOf('$$');
        if (endIdx !== -1 && !isEscaped(cur, endIdx)) {
          const beforeEnd = cur.slice(0, endIdx);
          if (beforeEnd.trim().length > 0) mathLines.push(beforeEnd);
          const trailing = cur.slice(endIdx + 2).trim();
          blocks.push({ type: 'displayMath', value: mathLines.join('\n').trim() });
          if (trailing.length > 0) {
            pushParagraphWithDisplayMath(trailing, blocks);
          }
          i += 1;
          closed = true;
          break;
        }
        mathLines.push(cur);
        i += 1;
      }
      if (!closed) {
        pushParagraphWithDisplayMath(`$$${mathLines.join('\n')}`, blocks);
      }
      continue;
    }

    // Markdown pipe table
    const nextLine = lines[i + 1];
    if (
      line.includes('|') &&
      nextLine !== undefined &&
      nextLine.includes('|') &&
      TABLE_SEP_RE.test(nextLine.trim())
    ) {
      const headerCells = splitTableRow(line);
      if (headerCells.length >= 1) {
        const alignments = parseTableAlignments(nextLine, headerCells.length);
        const rows: (readonly (readonly InlineNode[])[])[] = [];
        i += 2;
        while (i < lines.length) {
          const rowLine = lines[i]!;
          if (rowLine.trim().length === 0 || !rowLine.includes('|')) break;
          const rawCells = splitTableRow(rowLine);
          const padded: (readonly InlineNode[])[] = [];
          for (let c = 0; c < headerCells.length; c += 1) {
            padded.push(parseInline(rawCells[c] ?? ''));
          }
          rows.push(padded);
          i += 1;
        }
        blocks.push({
          type: 'table',
          headers: headerCells.map((h) => parseInline(h)),
          alignments,
          rows,
        });
        continue;
      }
    }

    // Heading (# .. ####)
    const headingMatch = HEADING_RE.exec(trimmed);
    if (headingMatch) {
      const level = Math.min(4, Math.max(1, headingMatch[1]!.length)) as 1 | 2 | 3 | 4;
      blocks.push({ type: 'heading', level, children: parseInline(headingMatch[2]!.trim()) });
      i += 1;
      continue;
    }

    // Blockquote (> ...)
    if (trimmed.startsWith('>')) {
      const quoteLines: string[] = [];
      while (i < lines.length && lines[i]!.trim().startsWith('>')) {
        quoteLines.push(lines[i]!.trim().replace(/^>\s?/, ''));
        i += 1;
      }
      blocks.push({ type: 'blockquote', children: parseInline(quoteLines.join('\n')) });
      continue;
    }

    // Unordered list
    if (UL_ITEM_RE.test(line)) {
      const items: (readonly InlineNode[])[] = [];
      while (i < lines.length) {
        const m = UL_ITEM_RE.exec(lines[i]!);
        if (!m) break;
        items.push(parseInline(m[1] ?? ''));
        i += 1;
      }
      blocks.push({ type: 'list', ordered: false, start: 1, items });
      continue;
    }

    // Ordered list
    const olFirst = OL_ITEM_RE.exec(line);
    if (olFirst) {
      const start = Number.parseInt(olFirst[1] ?? '1', 10) || 1;
      const items: (readonly InlineNode[])[] = [];
      while (i < lines.length) {
        const m = OL_ITEM_RE.exec(lines[i]!);
        if (!m) break;
        items.push(parseInline(m[1] !== undefined ? (m[2] ?? '') : ''));
        i += 1;
      }
      blocks.push({ type: 'list', ordered: true, start, items });
      continue;
    }

    // Paragraph (accumulates until blank line or next block opener)
    const paraLines: string[] = [line];
    i += 1;
    while (i < lines.length) {
      const peek = lines[i]!;
      const peekTrim = peek.trim();
      if (peekTrim.length === 0) break;
      if (
        FENCE_OPEN_RE.test(peekTrim) ||
        peekTrim.startsWith('$$') ||
        HEADING_RE.test(peekTrim) ||
        peekTrim.startsWith('>') ||
        UL_ITEM_RE.test(peek) ||
        OL_ITEM_RE.test(peek)
      ) {
        break;
      }
      const peekNext = lines[i + 1];
      if (
        peek.includes('|') &&
        peekNext !== undefined &&
        peekNext.includes('|') &&
        TABLE_SEP_RE.test(peekNext.trim())
      ) {
        break;
      }
      paraLines.push(peek);
      i += 1;
    }
    pushParagraphWithDisplayMath(paraLines.join('\n'), blocks);
  }

  return blocks;
}

function renderKatexSafe(expr: string, displayMode: boolean): string {
  try {
    return katex.renderToString(expr, {
      displayMode,
      throwOnError: false,
      trust: false,
      strict: false,
    });
  } catch {
    return '';
  }
}

function renderInlineNodes(nodes: readonly InlineNode[], keyPrefix: string): ReactNode[] {
  return nodes.map((node, idx) => {
    const key = `${keyPrefix}-${idx}`;
    switch (node.type) {
      case 'text':
        return <Fragment key={key}>{node.value}</Fragment>;
      case 'br':
        return <br key={key} />;
      case 'code':
        return (
          <code key={key} className="es-inline-code">
            {node.value}
          </code>
        );
      case 'math': {
        const html = renderKatexSafe(node.value, false);
        if (!html) {
          return (
            <code key={key} className="es-inline-code es-math-fallback">
              ${node.value}${node.trailingPunct ?? ''}
            </code>
          );
        }
        const mathSpan = (
          <span
            className="es-math-inline"
            dangerouslySetInnerHTML={{ __html: html }}
          />
        );
        if (node.trailingPunct) {
          return (
            <span key={key} className="es-math-inline-nowrap">
              {mathSpan}
              {node.trailingPunct}
            </span>
          );
        }
        return <Fragment key={key}>{mathSpan}</Fragment>;
      }
      case 'strong':
        return <strong key={key}>{renderInlineNodes(node.children, key)}</strong>;
      case 'em':
        return <em key={key}>{renderInlineNodes(node.children, key)}</em>;
      case 'del':
        return <del key={key}>{renderInlineNodes(node.children, key)}</del>;
    }
  });
}

function renderBlockNodes(blocks: readonly BlockNode[]): ReactNode[] {
  return blocks.map((block, idx) => {
    const key = `b-${idx}`;
    switch (block.type) {
      case 'paragraph':
        return (
          <p key={key} className="es-math-p">
            {renderInlineNodes(block.children, key)}
          </p>
        );
      case 'displayMath': {
        const html = renderKatexSafe(block.value, true);
        if (!html) {
          return (
            <div key={key} className="math-scroll es-math-block" tabIndex={0}>
              <pre className="es-code-block">{block.value}</pre>
            </div>
          );
        }
        return (
          <div
            key={key}
            className="math-scroll es-math-block"
            tabIndex={0}
            role="region"
            aria-label="Công thức toán học"
            dangerouslySetInnerHTML={{ __html: html }}
          />
        );
      }
      case 'codeBlock':
        return (
          <div key={key} className="es-code-block-wrap">
            {block.lang && (
              <div className="es-code-block__lang" aria-hidden="true">
                {block.lang}
              </div>
            )}
            <pre className="es-code-block">
              <code data-lang={block.lang || undefined}>{block.code}</code>
            </pre>
          </div>
        );
      case 'table':
        return (
          <div
            key={key}
            className="table-scroll es-table-wrap"
            tabIndex={0}
            role="region"
            aria-label="Bảng dữ liệu"
          >
            <table className="es-table">
              <thead>
                <tr>
                  {block.headers.map((cell, cIdx) => (
                    <th
                      key={`${key}-h-${cIdx}`}
                      style={{ textAlign: block.alignments[cIdx] ?? 'left' }}
                    >
                      {renderInlineNodes(cell, `${key}-h-${cIdx}`)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {block.rows.map((row, rIdx) => (
                  <tr key={`${key}-r-${rIdx}`}>
                    {row.map((cell, cIdx) => (
                      <td
                        key={`${key}-r-${rIdx}-c-${cIdx}`}
                        style={{ textAlign: block.alignments[cIdx] ?? 'left' }}
                      >
                        {renderInlineNodes(cell, `${key}-r-${rIdx}-c-${cIdx}`)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
      case 'list': {
        const ListTag = block.ordered ? 'ol' : 'ul';
        return (
          <ListTag
            key={key}
            className={block.ordered ? 'es-math-ol' : 'es-math-ul'}
            start={block.ordered && block.start !== 1 ? block.start : undefined}
          >
            {block.items.map((item, itemIdx) => (
              <li key={`${key}-li-${itemIdx}`}>
                {renderInlineNodes(item, `${key}-li-${itemIdx}`)}
              </li>
            ))}
          </ListTag>
        );
      }
      case 'blockquote':
        return (
          <blockquote key={key} className="es-math-quote">
            {renderInlineNodes(block.children, key)}
          </blockquote>
        );
      case 'heading':
        return (
          <p key={key} className={`es-md-heading es-md-heading--${block.level}`}>
            {renderInlineNodes(block.children, key)}
          </p>
        );
    }
  });
}

const KNOWN_SYMBOL_LATEX_CMD_RE =
  /\\(?:operatorname|mathcal|mathbb|mathrm|mathbf|mathit|mathsf|mathtt|boldsymbol|bm|text|textbf|textit|texttt|frac|dfrac|tfrac|sqrt|sum|prod|int|lim|arg|argmin|argmax|min|max|sup|inf|log|ln|exp|sin|cos|tan|sinh|cosh|tanh|det|tr|rank|dim|diag|sign|ge|geq|le|leq|ne|neq|approx|equiv|sim|simeq|cong|propto|in|notin|ni|subset|subseteq|supset|supseteq|cup|cap|setminus|emptyset|varnothing|forall|exists|neg|lnot|land|lor|wedge|vee|implies|iff|to|gets|mapsto|rightarrow|leftarrow|leftrightarrow|Rightarrow|Leftarrow|Leftrightarrow|alpha|beta|gamma|delta|epsilon|varepsilon|zeta|eta|theta|vartheta|iota|kappa|lambda|mu|nu|xi|pi|rho|sigma|tau|upsilon|phi|varphi|chi|psi|omega|Gamma|Delta|Theta|Lambda|Xi|Pi|Sigma|Upsilon|Phi|Psi|Omega|hat|widehat|bar|overline|underline|tilde|widetilde|vec|dot|ddot|left|right|big|Big|mid|langle|rangle|lfloor|rfloor|lceil|rceil|cdot|cdots|ldots|times|div|pm|mp|circ|oplus|otimes|nabla|partial|infty|ell|top|bot|perp|binom|not)(?![A-Za-z])|\\\|/;

const NON_MATH_SYMBOL_UML_RE =
  /<<|>>|«|»|[─━│┃┌┐└┘├┤┬┴┼═║▷◁▶◀◇◆▬●○→←↔⇒⇐]|-\s+-|^[+\-#~]\s+\S|^:[\p{L}]|`|\bevent\b.*\[.*\].*\//u;

const PLAIN_GUARD_RE = /^\[[\p{L}\p{N}_ ]+\]$/u;
const PLAIN_ACRONYM_RE = /^[A-Z]{2,8}$/;
const LATEX_TEXT_GROUP_RE = /\\(?:text|textbf|textit|mathrm|operatorname|mathbf)\{[^{}]*\}/g;
const VIETNAMESE_DIACRITIC_RE = /[À-ỹĐđ]/u;
const SUB_OR_SUP_RE = /[A-Za-z0-9)\]}][_^](?:[A-Za-z0-9]|\{[^}]+\})/;
const ASCII_MATH_CHARS_RE = /^[A-Za-z0-9\\{}()[\]|.,;:=<>+\-*/^_!' ]+$/;
const ASCII_FUNC_CALL_RE = /^[A-Za-z][A-Za-z0-9_]*\([^()]+\)$/;
const UNESCAPED_LATEX_TEXT_CMD_RE = /\\(?:n|r|t)(?![A-Za-z])/;
const WINDOWS_OR_UNIX_PATH_RE = /(?:^|[\s(])(?:[A-Za-z]:\\|\/(?:Users|home|etc|var|opt|tmp)\/)/;

/**
 * Normalizes a structured display-equation field (e.g. `formula.latex`, `entry.latex`)
 * into canonical `$$...$$` syntax consumed by `MathText`, including converting `\[...\]`.
 */
export function wrapDisplayLatex(latex: string): string {
  const trimmed = latex.trim();
  if (!trimmed) return '';
  if (trimmed.startsWith('$$') && trimmed.endsWith('$$') && trimmed.length >= 4) {
    return trimmed;
  }
  if (trimmed.startsWith('\\[') && trimmed.endsWith('\\]') && trimmed.length >= 4) {
    const inner = trimmed.slice(2, -2).trim();
    return inner ? `$$${inner}$$` : '';
  }
  if (
    trimmed.startsWith('$') &&
    !trimmed.startsWith('$$') &&
    trimmed.endsWith('$') &&
    !trimmed.endsWith('$$') &&
    trimmed.length >= 2 &&
    !trimmed.slice(1, -1).includes('$')
  ) {
    const inner = trimmed.slice(1, -1).trim();
    return inner ? `$$${inner}$$` : '';
  }
  return `$$${trimmed}$$`;
}

export type MathSymbolMode = 'formula-variable' | 'definition-symbol';

/**
 * Returns `true` when an undelimited `definition.symbol` badge represents genuine
 * mathematical notation rather than UML notation, code syntax, file paths, or plain text.
 */
export function isMathDefinitionSymbol(symbol: string): boolean {
  const trimmed = symbol.trim();
  if (!trimmed) return false;
  if (
    NON_MATH_SYMBOL_UML_RE.test(trimmed) ||
    PLAIN_GUARD_RE.test(trimmed) ||
    PLAIN_ACRONYM_RE.test(trimmed) ||
    WINDOWS_OR_UNIX_PATH_RE.test(trimmed) ||
    UNESCAPED_LATEX_TEXT_CMD_RE.test(trimmed)
  ) {
    return false;
  }
  const withoutTextCmds = trimmed.replace(LATEX_TEXT_GROUP_RE, '');
  if (VIETNAMESE_DIACRITIC_RE.test(withoutTextCmds)) {
    return false;
  }
  if (KNOWN_SYMBOL_LATEX_CMD_RE.test(trimmed) || SUB_OR_SUP_RE.test(trimmed)) {
    return true;
  }
  return (
    ASCII_MATH_CHARS_RE.test(trimmed) &&
    (/[=<>]/.test(trimmed) || ASCII_FUNC_CALL_RE.test(trimmed))
  );
}

/**
 * Wraps structured undelimited math symbols (`formulas[].variables[].symbol` or
 * `definitions[].symbol`) in `$...$` for unified KaTeX rendering via `MathText`
 * while preserving UML notation (e.g. IT3120 `<<stereotype>>`, `[guard]`), code,
 * file paths, and already-delimited content verbatim.
 */
export function wrapMathSymbol(
  symbol: string,
  mode: MathSymbolMode = 'formula-variable',
): string {
  const trimmed = symbol.trim();
  if (!trimmed) return '';
  if (trimmed.startsWith('$$') && trimmed.endsWith('$$') && trimmed.length >= 4) {
    return trimmed;
  }
  if (trimmed.startsWith('$') && trimmed.endsWith('$') && trimmed.length >= 2) {
    return trimmed;
  }
  if (trimmed.startsWith('\\(') && trimmed.endsWith('\\)') && trimmed.length >= 4) {
    const inner = trimmed.slice(2, -2).trim();
    return inner ? `$${inner}$` : '';
  }
  if (trimmed.startsWith('\\[') && trimmed.endsWith('\\]') && trimmed.length >= 4) {
    const inner = trimmed.slice(2, -2).trim();
    return inner ? `$${inner}$` : '';
  }
  if (mode === 'formula-variable') {
    if (
      NON_MATH_SYMBOL_UML_RE.test(trimmed) ||
      WINDOWS_OR_UNIX_PATH_RE.test(trimmed) ||
      UNESCAPED_LATEX_TEXT_CMD_RE.test(trimmed)
    ) {
      return trimmed;
    }
    return `$${trimmed}$`;
  }
  return isMathDefinitionSymbol(trimmed) ? `$${trimmed}$` : trimmed;
}

export interface MathTextProps {
  /** Raw Markdown + KaTeX (`$...$`, `$$...$$`) content. Raw HTML is never executed. */
  text: string;
  /** Render inline inside a `<span>` without block paragraphs. */
  inline?: boolean;
  /** Optional wrapper tag when not inline (default `'div'`). */
  as?: 'div' | 'span' | 'p';
  className?: string;
}

export function MathText({ text, inline = false, as, className }: MathTextProps) {
  const inlineAst = useMemo(() => (inline ? parseInline(text) : null), [inline, text]);
  const blockAst = useMemo(() => (inline ? null : parseBlocks(text)), [inline, text]);

  if (!text) {
    return null;
  }

  if (inline || as === 'span') {
    const nodes = inlineAst ?? parseInline(text);
    return (
      <span
        className={['es-math-text', 'es-math-text--inline', className ?? '']
          .filter(Boolean)
          .join(' ')}
      >
        {renderInlineNodes(nodes, 'inl')}
      </span>
    );
  }

  if (as === 'p') {
    const nodes = parseInline(text);
    return (
      <p
        className={['es-math-text', 'es-math-p', className ?? '']
          .filter(Boolean)
          .join(' ')}
      >
        {renderInlineNodes(nodes, 'p')}
      </p>
    );
  }

  return (
    <div
      className={['es-math-text', 'es-math-text--block', className ?? '']
        .filter(Boolean)
        .join(' ')}
    >
      {renderBlockNodes(blockAst ?? [])}
    </div>
  );
}
