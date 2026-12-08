export type InlineNode =
  | { type: 'text'; value: string }
  | { type: 'strong'; children: InlineNode[] }
  | { type: 'em'; children: InlineNode[] }
  | { type: 'code'; value: string }
  | { type: 'math-inline'; value: string }
  | { type: 'line-break' };

export type TableAlignment = 'left' | 'center' | 'right' | null;

export type BlockNode =
  | { type: 'paragraph'; children: InlineNode[] }
  | { type: 'heading'; level: 1 | 2 | 3 | 4 | 5 | 6; children: InlineNode[] }
  | { type: 'math-block'; value: string }
  | { type: 'code-block'; language: string; value: string }
  | {
      type: 'table';
      headers: InlineNode[][];
      alignments: TableAlignment[];
      rows: InlineNode[][][];
    }
  | {
      type: 'list';
      ordered: boolean;
      start: number;
      items: InlineNode[][];
    };

const CODE_FENCE_OPEN_REGEX = /^\s*(`{3,}|~{3,})(.*)$/;
const HEADING_REGEX = /^(#{1,6})\s+(.*)$/;
const BULLET_LIST_REGEX = /^(\s*)([-*+])\s+(.*)$/;
const ORDERED_LIST_REGEX = /^(\s*)(\d{1,9})([.)])\s+(.*)$/;
const TABLE_SEP_CELL_REGEX = /^:?-{1,}:?$/;
const ESCAPABLE_CHARS = new Set(['$', '\\', '`', '*', '_', '|', '[', ']', '~', '#']);

function isWhitespace(ch: string): boolean {
  return ch === ' ' || ch === '\t' || ch === '\n' || ch === '\r';
}

function isAsciiDigit(ch: string): boolean {
  const code = ch.charCodeAt(0);
  return code >= 48 && code <= 57;
}

function isEscaped(input: string, index: number): boolean {
  let backslashes = 0;
  let pos = index - 1;
  while (pos >= 0 && input[pos] === '\\') {
    backslashes += 1;
    pos -= 1;
  }
  return backslashes % 2 === 1;
}

function countRun(input: string, start: number, ch: string): number {
  let len = 0;
  while (start + len < input.length && input[start + len] === ch) {
    len += 1;
  }
  return len;
}

interface CodeSpanMatch {
  end: number;
  tickLen: number;
  value: string;
}

function findCodeSpanEnd(input: string, openIdx: number): CodeSpanMatch | null {
  const tickLen = countRun(input, openIdx, '`');
  let cursor = openIdx + tickLen;
  while (cursor < input.length) {
    if (input[cursor] === '`') {
      const runLen = countRun(input, cursor, '`');
      if (runLen === tickLen) {
        let value = input.slice(openIdx + tickLen, cursor);
        if (
          value.length >= 2 &&
          value.startsWith(' ') &&
          value.endsWith(' ') &&
          value.trim().length > 0
        ) {
          value = value.slice(1, -1);
        }
        return { end: cursor + runLen, tickLen, value };
      }
      cursor += runLen;
    } else {
      cursor += 1;
    }
  }
  return null;
}

function findDoubleDollarEnd(input: string, openIdx: number): number {
  let cursor = openIdx + 2;
  while (cursor < input.length - 1) {
    if (
      input[cursor] === '$' &&
      input[cursor + 1] === '$' &&
      !isEscaped(input, cursor)
    ) {
      return cursor;
    }
    cursor += 1;
  }
  return -1;
}

/**
 * Finds the closing `$` index for an inline LaTeX expression starting at `openIdx`.
 * Follows strict Pandoc/KaTeX boundary rules so currency strings (`$10`, `$5-$10`,
 * `$10 and $20`, `10$-20$`) and escaped `\$` are never falsely treated as math.
 * Stops at the first invalid unescaped `$` to remain O(n) and allow currency and
 * math to coexist safely in the same sentence.
 */
function findInlineMathEnd(input: string, openIdx: number): number {
  if (input[openIdx] !== '$' || isEscaped(input, openIdx)) {
    return -1;
  }
  const afterOpen = input[openIdx + 1];
  if (afterOpen === undefined || afterOpen === '$' || isWhitespace(afterOpen)) {
    return -1;
  }
  const beforeOpen = openIdx > 0 ? input[openIdx - 1] : undefined;
  if (beforeOpen !== undefined && isAsciiDigit(beforeOpen)) {
    return -1;
  }

  for (let j = openIdx + 1; j < input.length; j += 1) {
    if (input[j] === '\n' && input[j + 1] === '\n') {
      return -1;
    }
    if (input[j] === '$' && !isEscaped(input, j)) {
      const afterClose = input[j + 1];
      if (afterClose === '$') {
        return -1;
      }
      const beforeClose = input[j - 1];
      if (beforeClose === undefined || isWhitespace(beforeClose)) {
        return -1;
      }
      if (afterClose !== undefined && isAsciiDigit(afterClose)) {
        return -1;
      }
      if (j === openIdx + 1) {
        return -1;
      }
      return j;
    }
  }
  return -1;
}

function findClosingStars(
  input: string,
  openIdx: number,
  delimLen: 1 | 2 | 3,
): number {
  const afterOpen = input[openIdx + delimLen];
  if (afterOpen === undefined || isWhitespace(afterOpen)) {
    return -1;
  }

  let cursor = openIdx + delimLen;
  while (cursor < input.length) {
    const ch = input[cursor];
    if (ch === '\\' && cursor + 1 < input.length) {
      cursor += 2;
      continue;
    }
    if (ch === '`') {
      const codeMatch = findCodeSpanEnd(input, cursor);
      if (codeMatch !== null) {
        cursor = codeMatch.end;
        continue;
      }
      cursor += countRun(input, cursor, '`');
      continue;
    }
    if (ch === '$') {
      if (input[cursor + 1] === '$') {
        const ddEnd = findDoubleDollarEnd(input, cursor);
        if (ddEnd !== -1) {
          cursor = ddEnd + 2;
          continue;
        }
        cursor += 2;
        continue;
      }
      const mathEnd = findInlineMathEnd(input, cursor);
      if (mathEnd !== -1) {
        cursor = mathEnd + 1;
        continue;
      }
      cursor += 1;
      continue;
    }
    if (ch === '*') {
      const runLen = countRun(input, cursor, '*');
      const beforeClose = input[cursor - 1];
      const canClose = beforeClose !== undefined && !isWhitespace(beforeClose);
      if (canClose && cursor > openIdx + delimLen) {
        if (delimLen === 3 && runLen >= 3) {
          return cursor;
        }
        if (delimLen === 2 && (runLen === 2 || runLen === 3)) {
          return cursor + (runLen - 2);
        }
        if (delimLen === 1 && (runLen === 1 || runLen === 3)) {
          return cursor + (runLen - 1);
        }
      }
      cursor += runLen;
      continue;
    }
    cursor += 1;
  }

  return -1;
}

function pushText(nodes: InlineNode[], value: string): void {
  if (value.length === 0) {
    return;
  }
  const last = nodes[nodes.length - 1];
  if (last !== undefined && last.type === 'text') {
    last.value += value;
  } else {
    nodes.push({ type: 'text', value });
  }
}

/**
 * Pure inline tokenizer splitting markdown + LaTeX into safe AST nodes without
 * raw HTML parsing or injection. HTML-like strings such as `<script>` stay plain text.
 */
export function tokenizeInlineMarkdown(input: string): InlineNode[] {
  const normalized = input.replace(/\r\n?/g, '\n');
  const nodes: InlineNode[] = [];
  let cursor = 0;

  while (cursor < normalized.length) {
    const ch = normalized[cursor] as string;

    if (ch === '\n') {
      nodes.push({ type: 'line-break' });
      cursor += 1;
      continue;
    }

    if (ch === '\\' && cursor + 1 < normalized.length) {
      const next = normalized[cursor + 1] as string;
      if (ESCAPABLE_CHARS.has(next)) {
        pushText(nodes, next);
        cursor += 2;
        continue;
      }
      pushText(nodes, ch);
      cursor += 1;
      continue;
    }

    if (ch === '`') {
      const codeMatch = findCodeSpanEnd(normalized, cursor);
      if (codeMatch !== null) {
        nodes.push({ type: 'code', value: codeMatch.value });
        cursor = codeMatch.end;
      } else {
        const tickLen = countRun(normalized, cursor, '`');
        pushText(nodes, normalized.slice(cursor, cursor + tickLen));
        cursor += tickLen;
      }
      continue;
    }

    if (ch === '$') {
      if (normalized[cursor + 1] === '$') {
        const ddEnd = findDoubleDollarEnd(normalized, cursor);
        if (ddEnd !== -1) {
          const inner = normalized.slice(cursor + 2, ddEnd).trim();
          if (inner.length > 0) {
            nodes.push({ type: 'math-inline', value: inner });
            cursor = ddEnd + 2;
            continue;
          }
        }
        pushText(nodes, '$$');
        cursor += 2;
        continue;
      }
      const mathEnd = findInlineMathEnd(normalized, cursor);
      if (mathEnd !== -1) {
        const inner = normalized.slice(cursor + 1, mathEnd);
        nodes.push({ type: 'math-inline', value: inner });
        cursor = mathEnd + 1;
        continue;
      }
      pushText(nodes, '$');
      cursor += 1;
      continue;
    }

    if (ch === '*') {
      const runLen = countRun(normalized, cursor, '*');
      if (runLen >= 3) {
        const closeIdx = findClosingStars(normalized, cursor, 3);
        if (closeIdx !== -1) {
          const inner = normalized.slice(cursor + 3, closeIdx);
          nodes.push({
            type: 'strong',
            children: [{ type: 'em', children: tokenizeInlineMarkdown(inner) }],
          });
          cursor = closeIdx + 3;
          continue;
        }
      }
      if (runLen >= 2) {
        const closeIdx = findClosingStars(normalized, cursor, 2);
        if (closeIdx !== -1) {
          const inner = normalized.slice(cursor + 2, closeIdx);
          nodes.push({
            type: 'strong',
            children: tokenizeInlineMarkdown(inner),
          });
          cursor = closeIdx + 2;
          continue;
        }
        pushText(nodes, normalized.slice(cursor, cursor + runLen));
        cursor += runLen;
        continue;
      }
      const closeIdx = findClosingStars(normalized, cursor, 1);
      if (closeIdx !== -1) {
        const inner = normalized.slice(cursor + 1, closeIdx);
        nodes.push({
          type: 'em',
          children: tokenizeInlineMarkdown(inner),
        });
        cursor = closeIdx + 1;
        continue;
      }
      pushText(nodes, '*');
      cursor += 1;
      continue;
    }

    pushText(nodes, ch);
    cursor += 1;
  }

  return nodes;
}

interface CodeFenceOpen {
  char: '`' | '~';
  length: number;
  language: string;
}

function parseCodeFenceOpen(line: string): CodeFenceOpen | null {
  const match = CODE_FENCE_OPEN_REGEX.exec(line);
  if (match === null) {
    return null;
  }
  const fence = match[1] as string;
  const info = match[2] ?? '';
  const char = fence[0] as '`' | '~';
  if (char === '`' && info.includes('`')) {
    return null;
  }
  const language = info.trim().split(/\s+/)[0] ?? '';
  return { char, length: fence.length, language };
}

function isCodeFenceClose(line: string, open: CodeFenceOpen): boolean {
  const trimmed = line.trim();
  if (trimmed.length < open.length) {
    return false;
  }
  for (let i = 0; i < trimmed.length; i += 1) {
    if (trimmed[i] !== open.char) {
      return false;
    }
  }
  return true;
}

function hasUnescapedPipe(line: string): boolean {
  let cursor = 0;
  while (cursor < line.length) {
    const ch = line[cursor];
    if (ch === '\\') {
      cursor += 2;
      continue;
    }
    if (ch === '`') {
      const codeMatch = findCodeSpanEnd(line, cursor);
      cursor = codeMatch !== null ? codeMatch.end : cursor + countRun(line, cursor, '`');
      continue;
    }
    if (ch === '$') {
      if (line[cursor + 1] === '$') {
        const ddEnd = findDoubleDollarEnd(line, cursor);
        cursor = ddEnd !== -1 ? ddEnd + 2 : cursor + 2;
        continue;
      }
      const mathEnd = findInlineMathEnd(line, cursor);
      cursor = mathEnd !== -1 ? mathEnd + 1 : cursor + 1;
      continue;
    }
    if (ch === '|') {
      return true;
    }
    cursor += 1;
  }
  return false;
}

function splitTableRow(line: string): string[] {
  const trimmed = line.trim();
  let start = 0;
  let end = trimmed.length;

  if (trimmed.startsWith('|')) {
    start = 1;
  }
  if (end > start && trimmed[end - 1] === '|' && !isEscaped(trimmed, end - 1)) {
    end -= 1;
  }

  const cells: string[] = [];
  let buffer = '';
  let cursor = start;

  while (cursor < end) {
    const ch = trimmed[cursor] as string;
    if (ch === '\\' && cursor + 1 < end) {
      const next = trimmed[cursor + 1];
      if (next === '\\') {
        buffer += '\\\\';
        cursor += 2;
        continue;
      }
      if (next === '|') {
        buffer += '|';
        cursor += 2;
        continue;
      }
    }
    if (ch === '`') {
      const sliceEnd = findCodeSpanEnd(trimmed.slice(0, end), cursor);
      if (sliceEnd !== null) {
        buffer += trimmed.slice(cursor, sliceEnd.end);
        cursor = sliceEnd.end;
        continue;
      }
    }
    if (ch === '$') {
      const bounded = trimmed.slice(0, end);
      if (bounded[cursor + 1] === '$') {
        const ddEnd = findDoubleDollarEnd(bounded, cursor);
        if (ddEnd !== -1) {
          buffer += bounded.slice(cursor, ddEnd + 2);
          cursor = ddEnd + 2;
          continue;
        }
      } else {
        const mathEnd = findInlineMathEnd(bounded, cursor);
        if (mathEnd !== -1) {
          buffer += bounded.slice(cursor, mathEnd + 1);
          cursor = mathEnd + 1;
          continue;
        }
      }
    }
    if (ch === '|') {
      cells.push(buffer.trim());
      buffer = '';
      cursor += 1;
      continue;
    }
    buffer += ch;
    cursor += 1;
  }
  cells.push(buffer.trim());
  return cells;
}

function parseTableSeparator(line: string): TableAlignment[] | null {
  if (!line.includes('|') || !line.includes('-')) {
    return null;
  }
  const rawCells = splitTableRow(line);
  if (rawCells.length === 0) {
    return null;
  }
  let hasMultiDash = false;
  const alignments: TableAlignment[] = [];
  for (const cell of rawCells) {
    if (!TABLE_SEP_CELL_REGEX.test(cell)) {
      return null;
    }
    if (cell.includes('--')) {
      hasMultiDash = true;
    }
    const left = cell.startsWith(':');
    const right = cell.endsWith(':');
    if (left && right) {
      alignments.push('center');
    } else if (left) {
      alignments.push('left');
    } else if (right) {
      alignments.push('right');
    } else {
      alignments.push(null);
    }
  }
  return hasMultiDash ? alignments : null;
}

function parseTableStart(
  lines: readonly string[],
  index: number,
): { headerCells: string[]; alignments: TableAlignment[] } | null {
  const headerLine = lines[index];
  const sepLine = lines[index + 1];
  if (headerLine === undefined || sepLine === undefined) {
    return null;
  }
  if (!hasUnescapedPipe(headerLine)) {
    return null;
  }
  const alignments = parseTableSeparator(sepLine);
  if (alignments === null) {
    return null;
  }
  const headerCells = splitTableRow(headerLine);
  if (headerCells.length !== alignments.length || headerCells.length === 0) {
    return null;
  }
  return { headerCells, alignments };
}

function findUnescapedDoubleDollarInLine(line: string, fromIndex = 0): number {
  for (let i = fromIndex; i < line.length - 1; i += 1) {
    if (line[i] === '$' && line[i + 1] === '$' && !isEscaped(line, i)) {
      return i;
    }
  }
  return -1;
}

function parseStandaloneMathBlock(
  lines: string[],
  startIndex: number,
): { value: string; nextIndex: number } | null {
  const firstLine = lines[startIndex];
  if (firstLine === undefined) {
    return null;
  }
  const trimmed = firstLine.trim();
  if (!trimmed.startsWith('$$')) {
    return null;
  }

  const sameLineClose = findUnescapedDoubleDollarInLine(trimmed, 2);
  if (sameLineClose !== -1) {
    const trailing = trimmed.slice(sameLineClose + 2).trim();
    if (trailing.length > 0) {
      // Defer lines like `$$a$$ và $$b$$` to paragraph math-block splitting.
      return null;
    }
    const value = trimmed.slice(2, sameLineClose).trim();
    if (value.length === 0) {
      return null;
    }
    return { value, nextIndex: startIndex + 1 };
  }

  const bodyLines: string[] = [];
  const afterOpen = trimmed.slice(2);
  if (afterOpen.trim().length > 0) {
    bodyLines.push(afterOpen.trimStart());
  }

  for (let j = startIndex + 1; j < lines.length; j += 1) {
    const current = lines[j] as string;
    const closeIdx = findUnescapedDoubleDollarInLine(current, 0);
    if (closeIdx !== -1) {
      const beforeClose = current.slice(0, closeIdx);
      if (beforeClose.trim().length > 0) {
        bodyLines.push(beforeClose.trimEnd());
      }
      const trailing = current.slice(closeIdx + 2).trim();
      if (trailing.length > 0) {
        lines[j] = trailing;
        return { value: bodyLines.join('\n').trim(), nextIndex: j };
      }
      return { value: bodyLines.join('\n').trim(), nextIndex: j + 1 };
    }
    bodyLines.push(current);
  }

  return null;
}

function startsBlockConstruct(lines: readonly string[], index: number): boolean {
  const line = lines[index];
  if (line === undefined || line.trim().length === 0) {
    return true;
  }
  if (parseCodeFenceOpen(line) !== null) {
    return true;
  }
  if (HEADING_REGEX.test(line.trim())) {
    return true;
  }
  if (BULLET_LIST_REGEX.test(line) || ORDERED_LIST_REGEX.test(line)) {
    return true;
  }
  if (parseTableStart(lines, index) !== null) {
    return true;
  }
  if (line.trim().startsWith('$$')) {
    const trimmed = line.trim();
    if (findUnescapedDoubleDollarInLine(trimmed, 2) !== -1) {
      return true;
    }
    for (let j = index + 1; j < lines.length; j += 1) {
      const next = lines[j];
      if (next !== undefined && findUnescapedDoubleDollarInLine(next, 0) !== -1) {
        return true;
      }
    }
  }
  return false;
}

function splitParagraphMathBlocks(paragraphText: string): BlockNode[] {
  const blocks: BlockNode[] = [];
  let segmentStart = 0;
  let cursor = 0;

  while (cursor < paragraphText.length) {
    const ch = paragraphText[cursor];
    if (ch === '\\' && cursor + 1 < paragraphText.length) {
      cursor += 2;
      continue;
    }
    if (ch === '`') {
      const codeMatch = findCodeSpanEnd(paragraphText, cursor);
      cursor =
        codeMatch !== null
          ? codeMatch.end
          : cursor + countRun(paragraphText, cursor, '`');
      continue;
    }
    if (ch === '$' && paragraphText[cursor + 1] === '$') {
      const closeIdx = findDoubleDollarEnd(paragraphText, cursor);
      if (closeIdx !== -1) {
        const inner = paragraphText.slice(cursor + 2, closeIdx).trim();
        if (inner.length > 0) {
          const before = paragraphText.slice(segmentStart, cursor).trim();
          if (before.length > 0) {
            blocks.push({
              type: 'paragraph',
              children: tokenizeInlineMarkdown(before),
            });
          }
          blocks.push({ type: 'math-block', value: inner });
          cursor = closeIdx + 2;
          segmentStart = cursor;
          continue;
        }
      }
      cursor += 2;
      continue;
    }
    cursor += 1;
  }

  const tail = paragraphText.slice(segmentStart).trim();
  if (tail.length > 0) {
    blocks.push({
      type: 'paragraph',
      children: tokenizeInlineMarkdown(tail),
    });
  }
  return blocks;
}

/**
 * Pure block-level tokenizer splitting mixed markdown + LaTeX strings into safe
 * structured AST nodes WITHOUT raw HTML injection.
 */
export function tokenizeMarkdown(input: string): BlockNode[] {
  const normalized = input.replace(/\r\n?/g, '\n');
  if (normalized.trim().length === 0) {
    return [];
  }

  const lines = normalized.split('\n');
  const blocks: BlockNode[] = [];
  let index = 0;

  while (index < lines.length) {
    const line = lines[index] as string;
    const trimmed = line.trim();

    if (trimmed.length === 0) {
      index += 1;
      continue;
    }

    const fenceOpen = parseCodeFenceOpen(line);
    if (fenceOpen !== null) {
      const codeLines: string[] = [];
      index += 1;
      while (index < lines.length) {
        const candidate = lines[index] as string;
        if (isCodeFenceClose(candidate, fenceOpen)) {
          index += 1;
          break;
        }
        codeLines.push(candidate);
        index += 1;
      }
      blocks.push({
        type: 'code-block',
        language: fenceOpen.language,
        value: codeLines.join('\n'),
      });
      continue;
    }

    const mathBlock = parseStandaloneMathBlock(lines, index);
    if (mathBlock !== null) {
      if (mathBlock.value.length > 0) {
        blocks.push({ type: 'math-block', value: mathBlock.value });
      }
      index = mathBlock.nextIndex;
      continue;
    }

    const headingMatch = HEADING_REGEX.exec(trimmed);
    if (headingMatch !== null) {
      const hashes = headingMatch[1] as string;
      const rawText = (headingMatch[2] ?? '').replace(/\s+#+\s*$/, '').trim();
      blocks.push({
        type: 'heading',
        level: hashes.length as 1 | 2 | 3 | 4 | 5 | 6,
        children: tokenizeInlineMarkdown(rawText),
      });
      index += 1;
      continue;
    }

    const tableStart = parseTableStart(lines, index);
    if (tableStart !== null) {
      const headers = tableStart.headerCells.map((cell) =>
        tokenizeInlineMarkdown(cell),
      );
      const colCount = tableStart.alignments.length;
      const rows: InlineNode[][][] = [];
      index += 2;
      while (index < lines.length) {
        const rowLine = lines[index] as string;
        if (
          rowLine.trim().length === 0 ||
          !hasUnescapedPipe(rowLine) ||
          parseCodeFenceOpen(rowLine) !== null ||
          HEADING_REGEX.test(rowLine.trim()) ||
          rowLine.trim().startsWith('$$')
        ) {
          break;
        }
        const rawCells = splitTableRow(rowLine);
        const normalizedRow: InlineNode[][] = [];
        for (let col = 0; col < colCount; col += 1) {
          const cellText = rawCells[col] ?? '';
          normalizedRow.push(tokenizeInlineMarkdown(cellText));
        }
        rows.push(normalizedRow);
        index += 1;
      }
      blocks.push({
        type: 'table',
        headers,
        alignments: tableStart.alignments,
        rows,
      });
      continue;
    }

    const bulletMatch = BULLET_LIST_REGEX.exec(line);
    const orderedMatch =
      bulletMatch === null ? ORDERED_LIST_REGEX.exec(line) : null;
    if (bulletMatch !== null || orderedMatch !== null) {
      const ordered = orderedMatch !== null;
      const start = ordered ? Number(orderedMatch[2]) : 1;
      const items: InlineNode[][] = [];

      while (index < lines.length) {
        const current = lines[index] as string;
        const match = ordered
          ? ORDERED_LIST_REGEX.exec(current)
          : BULLET_LIST_REGEX.exec(current);
        if (match === null) {
          break;
        }
        const itemLines: string[] = [ordered ? (match[4] ?? '') : (match[3] ?? '')];
        index += 1;
        while (index < lines.length) {
          const cont = lines[index] as string;
          if (cont.trim().length === 0) {
            break;
          }
          if (!/^\s{2,}/.test(cont) || startsBlockConstruct(lines, index)) {
            break;
          }
          itemLines.push(cont.trim());
          index += 1;
        }
        items.push(tokenizeInlineMarkdown(itemLines.join('\n')));
      }

      blocks.push({ type: 'list', ordered, start, items });
      continue;
    }

    const paragraphLines: string[] = [line];
    index += 1;
    while (index < lines.length && !startsBlockConstruct(lines, index)) {
      paragraphLines.push(lines[index] as string);
      index += 1;
    }
    const paragraphText = paragraphLines.join('\n');
    blocks.push(...splitParagraphMathBlocks(paragraphText));
  }

  return blocks;
}

/**
 * Alias for `tokenizeMarkdown` when callers prefer explicit block-level naming.
 */
export const tokenizeMarkdownBlocks = tokenizeMarkdown;
