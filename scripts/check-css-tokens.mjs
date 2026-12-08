#!/usr/bin/env node
/**
 * check-css-tokens.mjs
 *
 * Scans `src/**\/*.css` and inline `var(--...)` references in `src/**\/*.{ts,tsx}`
 * against CSS custom properties declared in `src/styles/tokens.css` (plus local
 * component-scoped declarations). Exits non-zero on undefined tokens to prevent
 * DB Studio REG-020 regressions (`--accent-primary`, `--border-subtle`, `--font-display`).
 */
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const KNOWN_THIRD_PARTY_PREFIXES = ['--katex-', '--pdfjs-'];

// Explicit DB Studio REG-020 ghosts: always fail if referenced without being defined,
// even when written with a fallback value.
const BANNED_UNDEFINED_LEGACY = new Set([
  '--accent-primary',
  '--border-subtle',
  '--font-display',
]);

function printHelp() {
  console.log(`Usage: node scripts/check-css-tokens.mjs [options]

Options:
  --root <dir>     Workspace root (default: process.cwd())
  --strict-fallbacks  Fail even if an undefined var(--x, fallback) has a fallback value
  --json           Output JSON report
  -h, --help       Show this help message
`);
}

function parseArgs(argv) {
  const opts = {
    root: process.cwd(),
    strictFallbacks: false,
    json: false,
    help: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '-h' || arg === '--help') {
      opts.help = true;
    } else if (arg === '--strict-fallbacks') {
      opts.strictFallbacks = true;
    } else if (arg === '--json') {
      opts.json = true;
    } else if (arg === '--root' && argv[i + 1]) {
      opts.root = path.resolve(argv[i + 1]);
      i += 1;
    }
  }
  return opts;
}

function walkFiles(dir, exts, out = []) {
  if (!fs.existsSync(dir)) return out;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === 'node_modules' || entry.name === 'dist') continue;
      walkFiles(full, exts, out);
    } else if (entry.isFile()) {
      const ext = path.extname(entry.name).toLowerCase();
      if (exts.has(ext)) out.push(full);
    }
  }
  return out;
}

/**
 * Strip comments while preserving line count and column offsets using spaces.
 */
function blankCssComments(source) {
  return source.replace(/\/\*[\s\S]*?\*\//g, (match) =>
    match.replace(/[^\n]/g, ' '),
  );
}

function blankTsComments(source) {
  let result = '';
  let i = 0;
  const len = source.length;
  let inSingle = false;
  let inDouble = false;
  let inTemplate = false;

  while (i < len) {
    const ch = source[i];
    const next = source[i + 1];

    if (inSingle) {
      result += ch;
      if (ch === '\\' && i + 1 < len) {
        result += next;
        i += 2;
        continue;
      }
      if (ch === "'") inSingle = false;
      i += 1;
      continue;
    }

    if (inDouble) {
      result += ch;
      if (ch === '\\' && i + 1 < len) {
        result += next;
        i += 2;
        continue;
      }
      if (ch === '"') inDouble = false;
      i += 1;
      continue;
    }

    if (inTemplate) {
      result += ch;
      if (ch === '\\' && i + 1 < len) {
        result += next;
        i += 2;
        continue;
      }
      if (ch === '`') inTemplate = false;
      i += 1;
      continue;
    }

    if (ch === '/' && next === '*') {
      result += '  ';
      i += 2;
      while (i < len && !(source[i] === '*' && source[i + 1] === '/')) {
        result += source[i] === '\n' ? '\n' : ' ';
        i += 1;
      }
      if (i < len) {
        result += '  ';
        i += 2;
      }
      continue;
    }

    if (ch === '/' && next === '/') {
      while (i < len && source[i] !== '\n') {
        result += ' ';
        i += 1;
      }
      continue;
    }

    if (ch === "'") inSingle = true;
    else if (ch === '"') inDouble = true;
    else if (ch === '`') inTemplate = true;

    result += ch;
    i += 1;
  }
  return result;
}

function indexToLineCol(text, index) {
  let line = 1;
  let lastNewline = -1;
  for (let i = 0; i < index; i += 1) {
    if (text.charCodeAt(i) === 10) {
      line += 1;
      lastNewline = i;
    }
  }
  return { line, col: index - lastNewline };
}

function isThirdParty(name) {
  return KNOWN_THIRD_PARTY_PREFIXES.some((prefix) => name.startsWith(prefix));
}

function extractCssDefinitions(cleanedCss, definedSet) {
  // Match `--custom-prop:` at rule declaration boundary (after `{`, `;`, newline, or whitespace)
  const defRe = /(?:^|[{;\s])(--[a-zA-Z0-9_-]+)\s*:/gm;
  let m;
  while ((m = defRe.exec(cleanedCss)) !== null) {
    definedSet.add(m[1]);
  }
}

function extractTsDefinitions(cleanedTs, definedSet) {
  // Match component-scoped inline CSS variable declarations:
  //   '--my-var': value   |  "--my-var": value  |  setProperty('--my-var', value)
  const propKeyRe = /['"`](--[a-zA-Z0-9_-]+)['"`]\s*:/g;
  let m;
  while ((m = propKeyRe.exec(cleanedTs)) !== null) {
    definedSet.add(m[1]);
  }
  const setPropRe = /\.setProperty\(\s*['"`](--[a-zA-Z0-9_-]+)['"`]/g;
  while ((m = setPropRe.exec(cleanedTs)) !== null) {
    definedSet.add(m[1]);
  }
}

function extractVarReferences(cleanedText, fileRel, refs) {
  const varRe = /\bvar\(\s*(--[a-zA-Z0-9_-]+)\s*(,|\))/g;
  let m;
  while ((m = varRe.exec(cleanedText)) !== null) {
    const token = m[1];
    const hasFallback = m[2] === ',';
    const { line, col } = indexToLineCol(cleanedText, m.index);
    refs.push({ file: fileRel, line, col, token, hasFallback });
  }
}

function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.help) {
    printHelp();
    process.exit(0);
  }

  const srcDir = path.join(opts.root, 'src');
  const tokensPath = path.join(srcDir, 'styles', 'tokens.css');
  const hasTokensFile = fs.existsSync(tokensPath);

  const cssFiles = walkFiles(srcDir, new Set(['.css']));
  const tsFiles = walkFiles(srcDir, new Set(['.ts', '.tsx'])).filter(
    (f) => !/\.(test|spec)\.(ts|tsx)$/.test(f),
  );

  const definedGlobal = new Set();
  const definedScoped = new Set();
  const references = [];

  for (const file of cssFiles) {
    const raw = fs.readFileSync(file, 'utf8');
    const cleaned = blankCssComments(raw);
    const rel = path.relative(opts.root, file);
    if (path.resolve(file) === path.resolve(tokensPath)) {
      extractCssDefinitions(cleaned, definedGlobal);
    } else {
      extractCssDefinitions(cleaned, definedScoped);
    }
    extractVarReferences(cleaned, rel, references);
  }

  for (const file of tsFiles) {
    const raw = fs.readFileSync(file, 'utf8');
    const cleaned = blankTsComments(raw);
    const rel = path.relative(opts.root, file);
    extractTsDefinitions(cleaned, definedScoped);
    extractVarReferences(cleaned, rel, references);
  }

  if (!hasTokensFile && references.length === 0) {
    const payload = {
      status: 'skipped',
      reason: 'src/styles/tokens.css not found yet and zero var(--*) references scanned.',
      cssFiles: cssFiles.length,
      tsFiles: tsFiles.length,
      definedCount: definedGlobal.size + definedScoped.size,
      referenceCount: 0,
      errors: [],
      runtimeFallbacks: [],
    };
    if (opts.json) {
      console.log(JSON.stringify(payload, null, 2));
    } else {
      console.log(
        `[check:tokens] SKIP: src/styles/tokens.css not found yet (0 var(--*) references in ${cssFiles.length} CSS / ${tsFiles.length} TS(X) files).`,
      );
    }
    process.exit(0);
  }

  const allDefined = new Set([...definedGlobal, ...definedScoped]);
  const errors = [];
  const runtimeFallbacks = [];

  for (const ref of references) {
    if (allDefined.has(ref.token) || isThirdParty(ref.token)) {
      continue;
    }
    if (ref.hasFallback && !opts.strictFallbacks && !BANNED_UNDEFINED_LEGACY.has(ref.token)) {
      runtimeFallbacks.push(ref);
      continue;
    }
    errors.push({
      ...ref,
      reason: BANNED_UNDEFINED_LEGACY.has(ref.token)
        ? 'Legacy undefined DB Studio token (REG-020)'
        : ref.hasFallback
          ? 'Undefined token (--strict-fallbacks)'
          : 'Undefined CSS custom property (no fallback)',
    });
  }

  const report = {
    status: errors.length === 0 ? 'ok' : 'fail',
    hasTokensFile,
    cssFiles: cssFiles.length,
    tsFiles: tsFiles.length,
    definedGlobalCount: definedGlobal.size,
    definedScopedCount: definedScoped.size,
    referenceCount: references.length,
    uniqueReferencedCount: new Set(references.map((r) => r.token)).size,
    runtimeFallbacks,
    errors,
  };

  if (opts.json) {
    console.log(JSON.stringify(report, null, 2));
  } else if (errors.length === 0) {
    console.log(
      `[check:tokens] PASS: ${report.referenceCount} refs (${report.uniqueReferencedCount} unique) across ${report.cssFiles} CSS + ${report.tsFiles} TS(X) files. Defined: ${report.definedGlobalCount} tokens.css + ${report.definedScopedCount} scoped. Undefined: 0` +
        (runtimeFallbacks.length > 0
          ? ` (${runtimeFallbacks.length} runtime-fallback refs allowed).`
          : '.'),
    );
  } else {
    console.error(
      `[check:tokens] FAIL: Found ${errors.length} undefined CSS custom property reference(s):`,
    );
    for (const err of errors) {
      console.error(`  ${err.file}:${err.line}:${err.col}  ${err.token}  — ${err.reason}`);
    }
    if (!hasTokensFile) {
      console.error('  Note: src/styles/tokens.css is missing.');
    }
  }

  process.exit(errors.length === 0 ? 0 : 1);
}

main();
