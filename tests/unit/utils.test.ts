import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  STABLE_ID_REGEX,
  THEME_STORAGE_KEY,
  applyTheme,
  computeRemainingSeconds,
  createRuntimeId,
  formatBytes,
  formatDateVi,
  formatDurationSeconds,
  formatPercent,
  formatRelativeDaysUntil,
  hashStringToSeed,
  isEditableTarget,
  isValidStableId,
  matchesVietnameseSearch,
  mulberry32,
  normalizeNfc,
  normalizeSearchQuery,
  normalizeShortcut,
  readStoredTheme,
  resolveTheme,
  sampleDeterministic,
  seededShuffle,
  slugifyAscii,
  stripVietnameseDiacritics,
  tokenizeInlineMarkdown,
  tokenizeMarkdown,
  tokenizeMarkdownBlocks,
  tokenizeSearchQuery,
  watchSystemTheme,
} from '@/core/utils';

describe('vietnamese utilities', () => {
  it('normalizes NFD macOS APFS strings to NFC', () => {
    const nfd = 'O\u0302n thi cuo\u0302\u0301i ky\u0300';
    const nfc = 'Ôn thi cuối kỳ';
    expect(nfd).not.toBe(nfc);
    expect(normalizeNfc(nfd)).toBe(nfc);
  });

  it('strips Vietnamese diacritics for both NFC and NFD including đ/Đ', () => {
    expect(stripVietnameseDiacritics('Đà Nẵng — đường Nguyễn Trãi')).toBe(
      'Da Nang — duong Nguyen Trai',
    );
    const nfdPhrase = 'Ho\u0323c ma\u0301y & Đie\u0302\u0309m đo\u0302\u0301i xu\u031b\u0301ng';
    expect(stripVietnameseDiacritics(nfdPhrase)).toBe(
      'Hoc may & Diem doi xung',
    );
    expect(stripVietnameseDiacritics('ĐẮK LẮK đắk lắk')).toBe('DAK LAK dak lak');
  });

  it('normalizes and tokenizes search queries', () => {
    expect(normalizeSearchQuery('  Đồ   Thị\tPhân\nLớp  ')).toBe('do thi phan lop');
    expect(tokenizeSearchQuery('   \t\n  ')).toEqual([]);
    expect(tokenizeSearchQuery('Cây quyết định ID3')).toEqual([
      'cay',
      'quyet',
      'dinh',
      'id3',
    ]);
  });

  it('performs order-independent token AND Vietnamese search', () => {
    const haystack = 'Phân tích biểu đồ Use Case (Đề cuối kỳ IT3120)';
    const nfdHaystack = haystack.normalize('NFD');

    expect(matchesVietnameseSearch(haystack, '')).toBe(true);
    expect(matchesVietnameseSearch(haystack, '   ')).toBe(true);
    expect(matchesVietnameseSearch(haystack, 'use case bieu do')).toBe(true);
    expect(matchesVietnameseSearch(haystack, 'de cuoi ky it3120')).toBe(true);
    expect(matchesVietnameseSearch(nfdHaystack, 'ĐỀ BIỂU ĐỒ')).toBe(true);
    expect(matchesVietnameseSearch(haystack, 'BIỂU\u00a0ĐỒ'.normalize('NFD'))).toBe(
      true,
    );
    expect(matchesVietnameseSearch(haystack, 'use case svm')).toBe(false);
  });
});

describe('random utilities', () => {
  it('produces deterministic sequences in [0, 1) with mulberry32', () => {
    const rngA = mulberry32(42);
    const rngB = mulberry32(42);
    const seqA = Array.from({ length: 10 }, () => rngA());
    const seqB = Array.from({ length: 10 }, () => rngB());

    expect(seqA).toEqual(seqB);
    for (const value of seqA) {
      expect(value).toBeGreaterThanOrEqual(0);
      expect(value).toBeLessThan(1);
    }

    // Negative / NaN seeds should still yield valid numbers in [0, 1)
    const nanRng = mulberry32(Number.NaN);
    expect(nanRng()).toBe(mulberry32(0)());
  });

  it('hashes strings to deterministic uint32 seeds', () => {
    const seed1 = hashStringToSeed('it3190-exam-20241-final');
    const seed2 = hashStringToSeed('it3190-exam-20241-final');
    const seed3 = hashStringToSeed('it3190-exam-20242-final');

    expect(seed1).toBe(seed2);
    expect(seed1).not.toBe(seed3);
    expect(Number.isInteger(seed1)).toBe(true);
    expect(seed1).toBeGreaterThanOrEqual(0);
    expect(seed1).toBeLessThan(2 ** 32);
  });

  it('shuffles deterministically without mutating the source array', () => {
    const source = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10] as const;
    const snapshot = [...source];
    const first = seededShuffle(source, 12345);
    const second = seededShuffle(source, 12345);
    const other = seededShuffle(source, 99999);

    expect(source).toEqual(snapshot);
    expect(first).toEqual(second);
    expect(first).not.toEqual(other);
    expect([...first].sort((a, b) => a - b)).toEqual([...source]);
    expect(seededShuffle([], 1)).toEqual([]);
    expect(seededShuffle(['only'], 1)).toEqual(['only']);
  });

  it('samples deterministically without duplicates and handles boundary counts', () => {
    const items = ['a', 'b', 'c', 'd', 'e'];
    const sample1 = sampleDeterministic(items, 3, 777);
    const sample2 = sampleDeterministic(items, 3, 777);

    expect(sample1).toEqual(sample2);
    expect(sample1).toHaveLength(3);
    expect(new Set(sample1).size).toBe(3);
    expect(sample1).toEqual(seededShuffle(items, 777).slice(0, 3));

    expect(sampleDeterministic(items, 0, 777)).toEqual([]);
    expect(sampleDeterministic(items, -5, 777)).toEqual([]);
    expect(sampleDeterministic(items, Number.NaN, 777)).toEqual([]);
    expect(sampleDeterministic(items, 0.9, 777)).toEqual([]);
    expect(sampleDeterministic(items, 100, 777)).toHaveLength(5);
    expect(sampleDeterministic([], 3, 777)).toEqual([]);
  });
});

describe('format utilities', () => {
  it('formats durations as MM:SS or HH:MM:SS clamped >= 0', () => {
    expect(formatDurationSeconds(-12)).toBe('00:00');
    expect(formatDurationSeconds(Number.NaN)).toBe('00:00');
    expect(formatDurationSeconds(Number.POSITIVE_INFINITY)).toBe('00:00');
    expect(formatDurationSeconds(0)).toBe('00:00');
    expect(formatDurationSeconds(5)).toBe('00:05');
    expect(formatDurationSeconds(65.9)).toBe('01:05');
    expect(formatDurationSeconds(3599)).toBe('59:59');
    expect(formatDurationSeconds(3600)).toBe('01:00:00');
    expect(formatDurationSeconds(3723)).toBe('01:02:03');
    expect(formatDurationSeconds(360000)).toBe('100:00:00');
  });

  it('formats byte sizes cleanly', () => {
    expect(formatBytes(-10)).toBe('0 B');
    expect(formatBytes(0)).toBe('0 B');
    expect(formatBytes(512)).toBe('512 B');
    expect(formatBytes(1024)).toBe('1 KB');
    expect(formatBytes(1536)).toBe('1.5 KB');
    expect(formatBytes(250 * 1024)).toBe('250 KB');
    expect(formatBytes(1024 * 1024)).toBe('1 MB');
    expect(formatBytes(2.5 * 1024 * 1024)).toBe('2.5 MB');
    expect(formatBytes(1024 ** 3)).toBe('1 GB');
    expect(formatBytes(1.5 * 1024 ** 3)).toBe('1.5 GB');
  });

  it('formats percentages and handles 0/0 cleanly', () => {
    expect(formatPercent(0, 0)).toBe('0%');
    expect(formatPercent(0, 0, 2)).toBe('0%');
    expect(formatPercent(5, 0)).toBe('0%');
    expect(formatPercent(5, -2)).toBe('0%');
    expect(formatPercent(Number.NaN, 10)).toBe('0%');
    expect(formatPercent(0, 10)).toBe('0%');
    expect(formatPercent(0, 10, 1)).toBe('0.0%');
    expect(formatPercent(3, 4)).toBe('75%');
    expect(formatPercent(2, 3, 1)).toBe('66.7%');
    expect(formatPercent(2, 3, 2)).toBe('66.67%');
    expect(formatPercent(10, 10)).toBe('100%');
  });

  it('formats dates in dd/MM/yyyy Vietnamese format', () => {
    expect(formatDateVi('2026-06-05')).toBe('05/06/2026');
    expect(formatDateVi(new Date(2026, 11, 9))).toBe('09/12/2026');
    expect(formatDateVi('2026-02-30')).toBe('');
    expect(formatDateVi('not-a-date')).toBe('');
    expect(formatDateVi('')).toBe('');
  });

  it('computes relative days until exam safely across calendar boundaries', () => {
    const now = new Date(2026, 5, 10, 22, 45, 0); // 10/06/2026 22:45 local

    expect(formatRelativeDaysUntil(null, now)).toBeNull();
    expect(formatRelativeDaysUntil('', now)).toBeNull();
    expect(formatRelativeDaysUntil('invalid', now)).toBeNull();

    expect(formatRelativeDaysUntil('2026-06-10', now)).toEqual({
      daysLeft: 0,
      label: 'Hôm nay',
      isPast: false,
      isToday: true,
    });
    expect(formatRelativeDaysUntil('2026-06-11', now)).toEqual({
      daysLeft: 1,
      label: 'Ngày mai',
      isPast: false,
      isToday: false,
    });
    expect(formatRelativeDaysUntil('2026-06-17', now)).toEqual({
      daysLeft: 7,
      label: 'Còn 7 ngày',
      isPast: false,
      isToday: false,
    });
    expect(formatRelativeDaysUntil('2026-06-09', now)).toEqual({
      daysLeft: -1,
      label: 'Hôm qua',
      isPast: true,
      isToday: false,
    });
    expect(formatRelativeDaysUntil('2026-06-05', now)).toEqual({
      daysLeft: -5,
      label: 'Đã qua 5 ngày',
      isPast: true,
      isToday: false,
    });
  });

  it('computes wall-clock safe remaining seconds for mock exam recovery', () => {
    const endsAt = 1_700_000_060_000;
    expect(computeRemainingSeconds(endsAt, 1_700_000_000_000)).toBe(60);
    expect(computeRemainingSeconds(endsAt, 1_700_000_059_001)).toBe(1);
    expect(computeRemainingSeconds(endsAt, 1_700_000_059_999)).toBe(1);
    expect(computeRemainingSeconds(endsAt, endsAt)).toBe(0);
    expect(computeRemainingSeconds(endsAt, endsAt + 15_000)).toBe(0);
    expect(computeRemainingSeconds(Number.NaN, endsAt)).toBe(0);
  });
});

describe('theme utilities', () => {
  const originalMatchMedia = window.matchMedia;

  function mockMatchMedia(initialDark: boolean) {
    let matches = initialDark;
    const listeners = new Set<(event: MediaQueryListEvent) => void>();
    const mql = {
      get matches() {
        return matches;
      },
      media: '(prefers-color-scheme: dark)',
      onchange: null,
      addEventListener: vi.fn((_type: string, cb: (e: MediaQueryListEvent) => void) => {
        listeners.add(cb);
      }),
      removeEventListener: vi.fn((_type: string, cb: (e: MediaQueryListEvent) => void) => {
        listeners.delete(cb);
      }),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    } as unknown as MediaQueryList;

    window.matchMedia = vi.fn(() => mql);
    return {
      mql,
      emit(dark: boolean) {
        matches = dark;
        for (const cb of listeners) {
          cb({ matches: dark, media: mql.media } as MediaQueryListEvent);
        }
      },
    };
  }

  beforeEach(() => {
    window.localStorage.clear();
    delete document.documentElement.dataset.theme;
    document.documentElement.style.colorScheme = '';
  });

  afterEach(() => {
    window.matchMedia = originalMatchMedia;
    vi.restoreAllMocks();
  });

  it('uses exam-studio-theme storage key matching index.html bootstrap', () => {
    expect(THEME_STORAGE_KEY).toBe('exam-studio-theme');
  });

  it('resolves light, dark, and system preferences', () => {
    mockMatchMedia(true);
    expect(resolveTheme('light')).toBe('light');
    expect(resolveTheme('dark')).toBe('dark');
    expect(resolveTheme('system')).toBe('dark');

    mockMatchMedia(false);
    expect(resolveTheme('system')).toBe('light');
  });

  it('applies theme to documentElement and persists safely', () => {
    mockMatchMedia(true);
    const resolved = applyTheme('system');
    expect(resolved).toBe('dark');
    expect(document.documentElement.dataset.theme).toBe('dark');
    expect(document.documentElement.style.colorScheme).toBe('dark');
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('system');
    expect(readStoredTheme()).toBe('system');

    applyTheme('light');
    expect(document.documentElement.dataset.theme).toBe('light');
    expect(document.documentElement.style.colorScheme).toBe('light');
    expect(readStoredTheme()).toBe('light');
  });

  it('defaults to system on invalid stored values or throwing localStorage', () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, 'sepia');
    expect(readStoredTheme()).toBe('system');

    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('SecurityError');
    });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('QuotaExceededError');
    });

    expect(readStoredTheme()).toBe('system');
    expect(applyTheme('dark')).toBe('dark');
    expect(document.documentElement.dataset.theme).toBe('dark');
  });

  it('watches OS theme changes and unsubscribes cleanly', () => {
    const controller = mockMatchMedia(false);
    const onChange = vi.fn();
    const unsubscribe = watchSystemTheme(onChange);

    controller.emit(true);
    controller.emit(false);
    expect(onChange).toHaveBeenNthCalledWith(1, 'dark');
    expect(onChange).toHaveBeenNthCalledWith(2, 'light');

    unsubscribe();
    unsubscribe(); // idempotent
    controller.emit(true);
    expect(onChange).toHaveBeenCalledTimes(2);
  });
});

describe('shortcuts utilities', () => {
  it('detects editable targets and respects nested contenteditable=false', () => {
    expect(isEditableTarget(null)).toBe(false);
    expect(isEditableTarget(window)).toBe(false);

    const input = document.createElement('input');
    const textarea = document.createElement('textarea');
    const select = document.createElement('select');
    const button = document.createElement('button');
    const div = document.createElement('div');

    expect(isEditableTarget(input)).toBe(true);
    expect(isEditableTarget(textarea)).toBe(true);
    expect(isEditableTarget(select)).toBe(true);
    expect(isEditableTarget(button)).toBe(false);
    expect(isEditableTarget(div)).toBe(false);

    const editable = document.createElement('div');
    editable.setAttribute('contenteditable', 'true');
    const nestedSpan = document.createElement('span');
    const textNode = document.createTextNode('typing');
    nestedSpan.appendChild(textNode);
    editable.appendChild(nestedSpan);

    const readOnlyChild = document.createElement('span');
    readOnlyChild.setAttribute('contenteditable', 'false');
    editable.appendChild(readOnlyChild);

    expect(isEditableTarget(editable)).toBe(true);
    expect(isEditableTarget(nestedSpan)).toBe(true);
    expect(isEditableTarget(textNode)).toBe(true);
    expect(isEditableTarget(readOnlyChild)).toBe(false);

    const bareEditable = document.createElement('div');
    bareEditable.setAttribute('contenteditable', '');
    expect(isEditableTarget(bareEditable)).toBe(true);
  });

  it('normalizes keyboard shortcuts with deterministic modifier order', () => {
    expect(
      normalizeShortcut(
        new KeyboardEvent('keydown', { key: 'K', shiftKey: true, ctrlKey: true }),
      ),
    ).toBe('ctrl+shift+k');
    expect(
      normalizeShortcut(
        new KeyboardEvent('keydown', {
          key: 'p',
          altKey: true,
          metaKey: true,
          ctrlKey: true,
        }),
      ),
    ).toBe('ctrl+meta+alt+p');
    expect(normalizeShortcut(new KeyboardEvent('keydown', { key: ' ' }))).toBe(
      'space',
    );
    expect(
      normalizeShortcut(new KeyboardEvent('keydown', { key: 'Escape' })),
    ).toBe('escape');
    expect(
      normalizeShortcut(new KeyboardEvent('keydown', { key: 'ArrowRight' })),
    ).toBe('arrowright');
    expect(
      normalizeShortcut(
        new KeyboardEvent('keydown', { key: '+', ctrlKey: true }),
      ),
    ).toBe('ctrl+plus');
    expect(
      normalizeShortcut(
        new KeyboardEvent('keydown', { key: 'Control', ctrlKey: true }),
      ),
    ).toBe('ctrl');
  });
});

describe('markdown + LaTeX tokenizer', () => {
  it('returns empty array for empty or whitespace-only input', () => {
    expect(tokenizeMarkdown('')).toEqual([]);
    expect(tokenizeMarkdown('   \n\t\r\n  ')).toEqual([]);
    expect(tokenizeMarkdownBlocks).toBe(tokenizeMarkdown);
  });

  it('parses inline math including inequalities, subscripts, and norms', () => {
    expect(tokenizeInlineMarkdown('Cho $x < y$ và $w_{i,j}$ với $x_1 + x_2 = 1$.')).toEqual([
      { type: 'text', value: 'Cho ' },
      { type: 'math-inline', value: 'x < y' },
      { type: 'text', value: ' và ' },
      { type: 'math-inline', value: 'w_{i,j}' },
      { type: 'text', value: ' với ' },
      { type: 'math-inline', value: 'x_1 + x_2 = 1' },
      { type: 'text', value: '.' },
    ]);

    expect(tokenizeInlineMarkdown('Thuật toán $k$-means có độ phức tạp $O(n)$.')).toEqual([
      { type: 'text', value: 'Thuật toán ' },
      { type: 'math-inline', value: 'k' },
      { type: 'text', value: '-means có độ phức tạp ' },
      { type: 'math-inline', value: 'O(n)' },
      { type: 'text', value: '.' },
    ]);
  });

  it('does NOT falsely trigger inline math on currency values or escaped dollars', () => {
    expect(tokenizeInlineMarkdown('Chi phí là $10 cho mỗi server.')).toEqual([
      { type: 'text', value: 'Chi phí là $10 cho mỗi server.' },
    ]);
    expect(tokenizeInlineMarkdown('Giá tăng từ $10 lên $20.')).toEqual([
      { type: 'text', value: 'Giá tăng từ $10 lên $20.' },
    ]);
    expect(tokenizeInlineMarkdown('Khoảng giá $5-$10 hoặc $100+$200.')).toEqual([
      { type: 'text', value: 'Khoảng giá $5-$10 hoặc $100+$200.' },
    ]);
    expect(tokenizeInlineMarkdown('Giảm từ 10$-20$.')).toEqual([
      { type: 'text', value: 'Giảm từ 10$-20$.' },
    ]);
    expect(tokenizeInlineMarkdown('Ký hiệu \\$x\\$ không phải công thức.')).toEqual([
      { type: 'text', value: 'Ký hiệu $x$ không phải công thức.' },
    ]);
    // Currency followed by valid inline math in the same sentence
    expect(
      tokenizeInlineMarkdown('Ngân sách $1000 với hệ số $x = 5$.'),
    ).toEqual([
      { type: 'text', value: 'Ngân sách $1000 với hệ số ' },
      { type: 'math-inline', value: 'x = 5' },
      { type: 'text', value: '.' },
    ]);
    // Escaped dollar inside math expression
    expect(tokenizeInlineMarkdown('Biểu thức $\\$5 + x$')).toEqual([
      { type: 'text', value: 'Biểu thức ' },
      { type: 'math-inline', value: '\\$5 + x' },
    ]);
  });

  it('never parses raw HTML tags (safe against XSS injection)', () => {
    const xss = '<script>alert("xss")</script> <img src=x onerror=alert(1)>';
    const blocks = tokenizeMarkdown(xss);
    expect(blocks).toEqual([
      {
        type: 'paragraph',
        children: [{ type: 'text', value: xss }],
      },
    ]);
  });

  it('parses block math matrices (multi-line, single-line, and inline-split)', () => {
    const stem = [
      'Xét ma trận hiệp phương sai:',
      '$$',
      '\\Sigma = \\begin{bmatrix}',
      '1 & 0.5 \\\\',
      '0.5 & 2',
      '\\end{bmatrix}',
      '$$',
      'Tính $\\det(\\Sigma)$.',
    ].join('\n');

    expect(tokenizeMarkdown(stem)).toEqual([
      {
        type: 'paragraph',
        children: [{ type: 'text', value: 'Xét ma trận hiệp phương sai:' }],
      },
      {
        type: 'math-block',
        value: '\\Sigma = \\begin{bmatrix}\n1 & 0.5 \\\\\n0.5 & 2\n\\end{bmatrix}',
      },
      {
        type: 'paragraph',
        children: [
          { type: 'text', value: 'Tính ' },
          { type: 'math-inline', value: '\\det(\\Sigma)' },
          { type: 'text', value: '.' },
        ],
      },
    ]);

    const inlineSplit = 'Định lý Bayes: $$P(A|B) = \\frac{P(B|A)P(A)}{P(B)}$$ với $P(B) > 0$.';
    expect(tokenizeMarkdown(inlineSplit)).toEqual([
      { type: 'paragraph', children: [{ type: 'text', value: 'Định lý Bayes:' }] },
      { type: 'math-block', value: 'P(A|B) = \\frac{P(B|A)P(A)}{P(B)}' },
      {
        type: 'paragraph',
        children: [
          { type: 'text', value: 'với ' },
          { type: 'math-inline', value: 'P(B) > 0' },
          { type: 'text', value: '.' },
        ],
      },
    ]);
  });

  it('falls back gracefully on unclosed $$ block delimiter', () => {
    expect(tokenizeMarkdown('$$x + 1 không đóng')).toEqual([
      {
        type: 'paragraph',
        children: [{ type: 'text', value: '$$x + 1 không đóng' }],
      },
    ]);
  });

  it('parses fenced pseudocode/code blocks verbatim without touching $ or **', () => {
    const md = [
      'Cho đoạn mã giả:',
      '```python',
      'def entropy(p):',
      '    # $not_math$ **not_bold**',
      '    return -sum(x * log2(x) for x in p if x > 0)',
      '```',
    ].join('\n');

    expect(tokenizeMarkdown(md)).toEqual([
      { type: 'paragraph', children: [{ type: 'text', value: 'Cho đoạn mã giả:' }] },
      {
        type: 'code-block',
        language: 'python',
        value:
          'def entropy(p):\n    # $not_math$ **not_bold**\n    return -sum(x * log2(x) for x in p if x > 0)',
      },
    ]);
  });

  it('parses pipe tables with alignment and preserves | inside math/code/escapes', () => {
    const md = [
      '| Ký hiệu | Công thức | Ghi chú |',
      '| :--- | :---: | ---: |',
      '| Bayes | $P(A | B)$ | **Quan trọng** |',
      '| Bitwise | `a | b` | a \\| b |',
    ].join('\n');

    expect(tokenizeMarkdown(md)).toEqual([
      {
        type: 'table',
        headers: [
          [{ type: 'text', value: 'Ký hiệu' }],
          [{ type: 'text', value: 'Công thức' }],
          [{ type: 'text', value: 'Ghi chú' }],
        ],
        alignments: ['left', 'center', 'right'],
        rows: [
          [
            [{ type: 'text', value: 'Bayes' }],
            [{ type: 'math-inline', value: 'P(A | B)' }],
            [{ type: 'strong', children: [{ type: 'text', value: 'Quan trọng' }] }],
          ],
          [
            [{ type: 'text', value: 'Bitwise' }],
            [{ type: 'code', value: 'a | b' }],
            [{ type: 'text', value: 'a | b' }],
          ],
        ],
      },
    ]);
  });

  it('parses bullet lists, ordered lists, inline formatting, code spans, and line breaks', () => {
    const md = [
      '- Mục **đậm** và *nghiêng*',
      '- Mục có `$x$` và `foo__bar`',
      '',
      '3. Bước ba',
      '   dòng tiếp theo',
      '4. Bước ***bốn***',
    ].join('\n');

    expect(tokenizeMarkdown(md)).toEqual([
      {
        type: 'list',
        ordered: false,
        start: 1,
        items: [
          [
            { type: 'text', value: 'Mục ' },
            { type: 'strong', children: [{ type: 'text', value: 'đậm' }] },
            { type: 'text', value: ' và ' },
            { type: 'em', children: [{ type: 'text', value: 'nghiêng' }] },
          ],
          [
            { type: 'text', value: 'Mục có ' },
            { type: 'code', value: '$x$' },
            { type: 'text', value: ' và ' },
            { type: 'code', value: 'foo__bar' },
          ],
        ],
      },
      {
        type: 'list',
        ordered: true,
        start: 3,
        items: [
          [
            { type: 'text', value: 'Bước ba' },
            { type: 'line-break' },
            { type: 'text', value: 'dòng tiếp theo' },
          ],
          [
            { type: 'text', value: 'Bước ' },
            {
              type: 'strong',
              children: [{ type: 'em', children: [{ type: 'text', value: 'bốn' }] }],
            },
          ],
        ],
      },
    ]);

    // Multi-line MCQ option with underscores in Python identifiers kept verbatim
    const multiLineOption = 'max_depth = 5\n**min_samples_split** = $2 * k$';
    expect(tokenizeInlineMarkdown(multiLineOption)).toEqual([
      { type: 'text', value: 'max_depth = 5' },
      { type: 'line-break' },
      { type: 'strong', children: [{ type: 'text', value: 'min_samples_split' }] },
      { type: 'text', value: ' = ' },
      { type: 'math-inline', value: '2 * k' },
    ]);

    // Nested bold + italic
    expect(tokenizeInlineMarkdown('**đậm *và nghiêng***')).toEqual([
      {
        type: 'strong',
        children: [
          { type: 'text', value: 'đậm ' },
          { type: 'em', children: [{ type: 'text', value: 'và nghiêng' }] },
        ],
      },
    ]);

    // Spaced arithmetic asterisks stay plain text
    expect(tokenizeInlineMarkdown('2 * 3 * 4 và 2 ** 3')).toEqual([
      { type: 'text', value: '2 * 3 * 4 và 2 ** 3' },
    ]);
  });
});

describe('id utilities', () => {
  it('validates stable IDs per AGENTS.md rules', () => {
    expect(STABLE_ID_REGEX.source).toBe('^[a-z0-9][a-z0-9-]*$');

    const validIds = [
      'it3190',
      'it3190-mat-001',
      'it3180-ch-03',
      'it3120-tp-use-case',
      'it3190-les-04-svm',
      'it3120-exam-20211-final',
      'it3180-q-lms242-014',
      'it3120-fig-m04-p12-01',
      'it3190-fc-02-007',
    ];
    for (const id of validIds) {
      expect(isValidStableId(id)).toBe(true);
    }

    const invalidIds = [
      '',
      '-it3190',
      'IT3190',
      'it3190_01',
      'it3190 mat',
      'đề-thi-1',
      'it3190.01',
    ];
    for (const id of invalidIds) {
      expect(isValidStableId(id)).toBe(false);
    }
  });

  it('slugifies Vietnamese NFC/NFD strings to lowercase ASCII hyphens', () => {
    expect(slugifyAscii('Đồ thị & Cây quyết định (ID3)')).toBe(
      'do-thi-cay-quyet-dinh-id3',
    );
    expect(slugifyAscii('O\u0302n thi cuo\u0302\u0301i ky\u0300 — IT3190!')).toBe(
      'on-thi-cuoi-ky-it3190',
    );
    expect(slugifyAscii('   ---   ')).toBe('');
  });

  it('creates unique valid runtime IDs with crypto.randomUUID and fallback', () => {
    const id1 = createRuntimeId('Attempt');
    const id2 = createRuntimeId('Attempt');
    expect(id1).not.toBe(id2);
    expect(id1.startsWith('attempt-')).toBe(true);
    expect(isValidStableId(id1)).toBe(true);
    expect(isValidStableId(id2)).toBe(true);

    // Fallback path when crypto is unavailable
    vi.stubGlobal('crypto', undefined);
    try {
      const fb1 = createRuntimeId('Phiên thi');
      const fb2 = createRuntimeId('Phiên thi');
      expect(fb1).not.toBe(fb2);
      expect(fb1.startsWith('phien-thi-')).toBe(true);
      expect(isValidStableId(fb1)).toBe(true);
      expect(isValidStableId(fb2)).toBe(true);

      const emptyPrefix = createRuntimeId('---');
      expect(emptyPrefix.startsWith('id-')).toBe(true);
      expect(isValidStableId(emptyPrefix)).toBe(true);
    } finally {
      vi.unstubAllGlobals();
    }
  });
});
