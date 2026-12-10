import type { CodeBlock } from '@/core/types';

export type CodeTokenKind =
  | 'plain'
  | 'keyword'
  | 'type'
  | 'string'
  | 'comment'
  | 'number'
  | 'annotation'
  | 'operator';

export interface CodeToken {
  readonly kind: CodeTokenKind;
  readonly value: string;
}

const JAVA_KEYWORDS: ReadonlySet<string> = new Set([
  'abstract',
  'assert',
  'boolean',
  'break',
  'byte',
  'case',
  'catch',
  'char',
  'class',
  'const',
  'continue',
  'default',
  'do',
  'double',
  'else',
  'enum',
  'extends',
  'final',
  'finally',
  'float',
  'for',
  'goto',
  'if',
  'implements',
  'import',
  'instanceof',
  'int',
  'interface',
  'long',
  'native',
  'new',
  'package',
  'permits',
  'private',
  'protected',
  'public',
  'record',
  'return',
  'sealed',
  'short',
  'static',
  'strictfp',
  'super',
  'switch',
  'synchronized',
  'this',
  'throw',
  'throws',
  'transient',
  'try',
  'var',
  'void',
  'volatile',
  'while',
  'yield',
]);

const JAVA_LITERAL_KEYWORDS: ReadonlySet<string> = new Set(['true', 'false', 'null']);

const JAVA_BUILTIN_TYPES: ReadonlySet<string> = new Set([
  'ArrayList',
  'Arrays',
  'Boolean',
  'Byte',
  'Character',
  'Class',
  'Collection',
  'Collections',
  'Comparable',
  'Comparator',
  'Double',
  'Enum',
  'Error',
  'Exception',
  'Float',
  'HashMap',
  'HashSet',
  'Integer',
  'Iterable',
  'Iterator',
  'LinkedHashMap',
  'LinkedList',
  'List',
  'Long',
  'Map',
  'Math',
  'Number',
  'Object',
  'Objects',
  'Optional',
  'Override',
  'Queue',
  'Runnable',
  'RuntimeException',
  'Scanner',
  'Set',
  'Short',
  'Stack',
  'Stream',
  'String',
  'StringBuffer',
  'StringBuilder',
  'System',
  'Thread',
  'Throwable',
  'TreeMap',
  'TreeSet',
]);

const JAVA_LANG_ALIASES: ReadonlySet<string> = new Set([
  'java',
  'jav',
  'javafx',
  'oop',
  'java21',
  'java17',
  'java25',
]);

export function isJavaLanguage(language: string | undefined): boolean {
  if (!language) return false;
  return JAVA_LANG_ALIASES.has(language.trim().toLowerCase());
}

/**
 * Pure, zero-dependency Java lexer producing flat tokens across the full source
 * (including multi-line block comments and Java text blocks), then splitting
 * cleanly into per-line token arrays so line numbers and line highlighting stay exact.
 */
export function tokenizeJavaByLine(source: string): CodeToken[][] {
  const normalized = source.replace(/\r\n?/g, '\n');
  const flat: CodeToken[] = [];
  const len = normalized.length;
  let i = 0;

  const pushToken = (kind: CodeTokenKind, value: string) => {
    if (!value) return;
    const prev = flat[flat.length - 1];
    if (prev && prev.kind === kind && !value.includes('\n') && !prev.value.includes('\n')) {
      flat[flat.length - 1] = { kind, value: prev.value + value };
    } else {
      flat.push({ kind, value });
    }
  };

  while (i < len) {
    const ch = normalized[i]!;
    const next = normalized[i + 1];

    // Line comment // ...
    if (ch === '/' && next === '/') {
      let end = i + 2;
      while (end < len && normalized[end] !== '\n') end += 1;
      pushToken('comment', normalized.slice(i, end));
      i = end;
      continue;
    }

    // Block comment /* ... */
    if (ch === '/' && next === '*') {
      let end = i + 2;
      while (end < len && !(normalized[end] === '*' && normalized[end + 1] === '/')) {
        end += 1;
      }
      end = end < len ? end + 2 : len;
      pushToken('comment', normalized.slice(i, end));
      i = end;
      continue;
    }

    // Text block """ ... """
    if (ch === '"' && next === '"' && normalized[i + 2] === '"') {
      let end = i + 3;
      while (end < len) {
        if (normalized[end] === '\\' && end + 1 < len) {
          end += 2;
          continue;
        }
        if (
          normalized[end] === '"' &&
          normalized[end + 1] === '"' &&
          normalized[end + 2] === '"'
        ) {
          end += 3;
          break;
        }
        end += 1;
      }
      pushToken('string', normalized.slice(i, end));
      i = end;
      continue;
    }

    // String literal "..."
    if (ch === '"') {
      let end = i + 1;
      while (end < len && normalized[end] !== '\n') {
        if (normalized[end] === '\\' && end + 1 < len) {
          end += 2;
          continue;
        }
        if (normalized[end] === '"') {
          end += 1;
          break;
        }
        end += 1;
      }
      pushToken('string', normalized.slice(i, end));
      i = end;
      continue;
    }

    // Char literal '...'
    if (ch === "'") {
      let end = i + 1;
      while (end < len && normalized[end] !== '\n') {
        if (normalized[end] === '\\' && end + 1 < len) {
          end += 2;
          continue;
        }
        if (normalized[end] === "'") {
          end += 1;
          break;
        }
        end += 1;
      }
      pushToken('string', normalized.slice(i, end));
      i = end;
      continue;
    }

    // Annotation @Identifier
    if (ch === '@' && next && /[A-Za-z_$]/.test(next)) {
      let end = i + 2;
      while (end < len && /[A-Za-z0-9_$.]/.test(normalized[end]!)) end += 1;
      pushToken('annotation', normalized.slice(i, end));
      i = end;
      continue;
    }

    // Numeric literal (hex, binary, decimal, float, scientific, suffix L/F/D)
    if (
      /[0-9]/.test(ch) ||
      (ch === '.' && next !== undefined && /[0-9]/.test(next))
    ) {
      let end = i;
      if (ch === '0' && (next === 'x' || next === 'X')) {
        end += 2;
        while (end < len && /[0-9a-fA-F_]/.test(normalized[end]!)) end += 1;
      } else if (ch === '0' && (next === 'b' || next === 'B')) {
        end += 2;
        while (end < len && /[01_]/.test(normalized[end]!)) end += 1;
      } else {
        while (end < len && /[0-9_]/.test(normalized[end]!)) end += 1;
        if (normalized[end] === '.' && normalized[end + 1] !== '.') {
          end += 1;
          while (end < len && /[0-9_]/.test(normalized[end]!)) end += 1;
        }
        if (normalized[end] === 'e' || normalized[end] === 'E') {
          let expEnd = end + 1;
          if (normalized[expEnd] === '+' || normalized[expEnd] === '-') expEnd += 1;
          if (expEnd < len && /[0-9]/.test(normalized[expEnd]!)) {
            end = expEnd;
            while (end < len && /[0-9_]/.test(normalized[end]!)) end += 1;
          }
        }
      }
      if (end < len && /[lLfFdD]/.test(normalized[end]!)) end += 1;
      pushToken('number', normalized.slice(i, end));
      i = end;
      continue;
    }

    // Identifier / Keyword / Type
    if (/[A-Za-z_$]/.test(ch)) {
      let end = i + 1;
      while (end < len && /[A-Za-z0-9_$]/.test(normalized[end]!)) end += 1;
      const word = normalized.slice(i, end);

      if (JAVA_KEYWORDS.has(word)) {
        pushToken('keyword', word);
      } else if (JAVA_LITERAL_KEYWORDS.has(word)) {
        pushToken('number', word);
      } else if (
        JAVA_BUILTIN_TYPES.has(word) ||
        (/^[A-Z][A-Za-z0-9_$]*$/.test(word) && !/^[A-Z0-9_]{2,}$/.test(word))
      ) {
        pushToken('type', word);
      } else {
        pushToken('plain', word);
      }
      i = end;
      continue;
    }

    // Operators & generic angle brackets / lambda / method ref
    if (/[+\-*/%=<>!&|^~?:]/.test(ch)) {
      let end = i + 1;
      const two = normalized.slice(i, i + 2);
      const three = normalized.slice(i, i + 3);
      if (three === '>>>' || three === '<<=' || three === '>>=') {
        end = i + 3;
      } else if (
        two === '==' ||
        two === '!=' ||
        two === '<=' ||
        two === '>=' ||
        two === '&&' ||
        two === '||' ||
        two === '->' ||
        two === '::' ||
        two === '++' ||
        two === '--' ||
        two === '+=' ||
        two === '-=' ||
        two === '*=' ||
        two === '/=' ||
        two === '%=' ||
        two === '<<' ||
        two === '>>'
      ) {
        end = i + 2;
      }
      pushToken('operator', normalized.slice(i, end));
      i = end;
      continue;
    }

    // Whitespace, punctuation, Unicode characters
    pushToken('plain', ch);
    i += 1;
  }

  // Split flat tokens into per-line arrays (preserving newlines inside block comments/text blocks)
  const lines: CodeToken[][] = [[]];
  for (const token of flat) {
    if (!token.value.includes('\n')) {
      lines[lines.length - 1]!.push(token);
      continue;
    }
    const parts = token.value.split('\n');
    parts.forEach((part, idx) => {
      if (idx > 0) {
        lines.push([]);
      }
      if (part.length > 0) {
        lines[lines.length - 1]!.push({ kind: token.kind, value: part });
      }
    });
  }

  return lines;
}

export function tokenizePlainByLine(source: string): CodeToken[][] {
  return source
    .replace(/\r\n?/g, '\n')
    .split('\n')
    .map((line) => (line.length > 0 ? [{ kind: 'plain', value: line }] : []));
}

/**
 * Convenience helper to normalize optional `codeBlock` + `codeBlocks[]` into a single array.
 */
export function collectCodeBlocks(
  single?: CodeBlock | null,
  multiple?: readonly CodeBlock[] | null,
): readonly CodeBlock[] {
  const out: CodeBlock[] = [];
  if (single) out.push(single);
  if (multiple && multiple.length > 0) {
    for (const item of multiple) {
      if (
        !single ||
        item.code !== single.code ||
        item.filename !== single.filename ||
        item.language !== single.language
      ) {
        out.push(item);
      }
    }
  }
  return out;
}
