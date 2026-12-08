// @vitest-environment node
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const TEST_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(TEST_DIR, '../..');
const SRC_DIR = path.join(REPO_ROOT, 'src');
const TOKENS_CSS_PATH = path.join(SRC_DIR, 'styles/tokens.css');
const BASE_CSS_PATH = path.join(SRC_DIR, 'styles/base.css');
const PRINT_CSS_PATH = path.join(SRC_DIR, 'styles/print.css');
const PACKAGE_JSON_PATH = path.join(REPO_ROOT, 'package.json');
const CHECK_TOKENS_SCRIPT = path.join(REPO_ROOT, 'scripts/check-css-tokens.mjs');

/**
 * Recursively collect files matching the given extensions under a directory.
 */
function collectFiles(dir: string, extensions: ReadonlySet<string>): string[] {
  const results: string[] = [];
  if (!fs.existsSync(dir)) return results;

  const entries = fs.readdirSync(dir, { withFileTypes: true });
  for (const entry of entries) {
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      results.push(...collectFiles(fullPath, extensions));
    } else if (entry.isFile() && extensions.has(path.extname(entry.name))) {
      results.push(fullPath);
    }
  }
  return results.sort();
}

/**
 * Extract all hex values assigned to a CSS custom property across a stylesheet block.
 */
function extractHexTokens(cssText: string, tokenName: string): string[] {
  const escaped = tokenName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const pattern = new RegExp(`${escaped}\\s*:\\s*(#[0-9a-fA-F]{6})\\b`, 'g');
  const matches: string[] = [];
  let match: RegExpExecArray | null;
  while ((match = pattern.exec(cssText)) !== null) {
    const hex = match[1];
    if (hex) matches.push(hex.toUpperCase());
  }
  return matches;
}

/**
 * Compute WCAG 2.1 relative luminance for a 6-digit `#RRGGBB` sRGB color.
 */
function relativeLuminance(hex: string): number {
  const normalized = hex.trim().replace(/^#/, '');
  if (!/^[0-9a-fA-F]{6}$/.test(normalized)) {
    throw new Error(`Invalid 6-digit hex color: ${hex}`);
  }
  const linearize = (offset: number): number => {
    const channel = Number.parseInt(normalized.slice(offset, offset + 2), 16) / 255;
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  };
  const r = linearize(0);
  const g = linearize(2);
  const b = linearize(4);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/**
 * Compute WCAG 2.1 contrast ratio `(L1 + 0.05) / (L2 + 0.05)`.
 */
function contrastRatio(foregroundHex: string, backgroundHex: string): number {
  const l1 = relativeLuminance(foregroundHex);
  const l2 = relativeLuminance(backgroundHex);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

/**
 * Scan source files line-by-line and return `relativePath:line: excerpt` matches.
 */
function findMatches(files: readonly string[], pattern: RegExp): string[] {
  const hits: string[] = [];
  for (const filePath of files) {
    const rel = path.relative(REPO_ROOT, filePath).split(path.sep).join('/');
    const lines = fs.readFileSync(filePath, 'utf8').split(/\r?\n/);
    lines.forEach((line, idx) => {
      if (pattern.test(line)) {
        hits.push(`${rel}:${idx + 1}: ${line.trim().slice(0, 120)}`);
      }
    });
  }
  return hits;
}

describe('CSS token integrity & anti-regression contracts (FP-073)', () => {
  it('passes check-css-tokens.mjs --strict-fallbacks with 0 undefined CSS variables (REG-020)', () => {
    const result = spawnSync(
      process.execPath,
      [CHECK_TOKENS_SCRIPT, '--strict-fallbacks'],
      {
        cwd: REPO_ROOT,
        encoding: 'utf8',
      },
    );

    const combinedOutput = `${result.stdout ?? ''}\n${result.stderr ?? ''}`.trim();
    expect(result.status, `check-css-tokens failed:\n${combinedOutput}`).toBe(0);
    expect(combinedOutput).toContain('Undefined: 0');
  });

  it('enforces REG-001 flex scroll-region anti-collapse rule (.scroll-region > * { flex-shrink: 0 })', () => {
    const baseCss = fs.readFileSync(BASE_CSS_PATH, 'utf8');
    expect(baseCss).toMatch(/\.scroll-region\s*>\s*\*\s*\{[^}]*flex-shrink\s*:\s*0\s*;/s);
  });

  it('enforces REG-007 short-viewport sticky-bar unstick rule (@media (max-height: 620px))', () => {
    const baseCss = fs.readFileSync(BASE_CSS_PATH, 'utf8');
    const mediaMatch = baseCss.match(
      /@media\s*\(\s*max-height\s*:\s*620px\s*\)\s*\{([\s\S]*?\}\s*)\}/,
    );
    expect(mediaMatch, 'Missing @media (max-height: 620px) block in base.css').not.toBeNull();
    expect(mediaMatch?.[1] ?? '').toMatch(/position\s*:\s*static\s*;/);
  });

  it('enforces REG-021 @media print stylesheet with A4 pagination and overflow unlock', () => {
    const printCss = fs.readFileSync(PRINT_CSS_PATH, 'utf8');
    expect(printCss).toMatch(/@page\s*\{[^}]*size\s*:\s*A4\b/s);
    expect(printCss).toMatch(/@media\s+print\s*\{/);
    expect(printCss).toMatch(/overflow\s*:\s*visible\s*!important\s*;/);
  });

  it('pins fixed #FAF8F3 diagram matte (--visual-paper-bg) in both Ivory Light and Dark themes', () => {
    const tokensCss = fs.readFileSync(TOKENS_CSS_PATH, 'utf8');
    const matteValues = extractHexTokens(tokensCss, '--visual-paper-bg');
    expect(matteValues.length).toBeGreaterThanOrEqual(2);
    for (const hex of matteValues) {
      expect(hex).toBe('#FAF8F3');
    }
  });

  it('meets WCAG AA (>= 4.5:1) contrast for light --text-muted (#666B65) against #F5F4EF canvas and dark theme equivalent', () => {
    const tokensCss = fs.readFileSync(TOKENS_CSS_PATH, 'utf8');
    const mutedHexes = extractHexTokens(tokensCss, '--text-muted');
    const canvasHexes = extractHexTokens(tokensCss, '--bg-canvas');
    const surfaceHexes = extractHexTokens(tokensCss, '--bg-surface');

    const lightMuted = mutedHexes[0];
    const lightCanvas = canvasHexes[0];
    const lightSurface = surfaceHexes[0];

    expect(lightMuted).toBe('#666B65');
    expect(lightCanvas).toBe('#F5F4EF');
    expect(lightSurface).toBe('#FFFEFB');

    // Explicit WCAG relative luminance calculation (fixes DB Studio 3.64:1 failure)
    const ratioOnCanvas = contrastRatio(lightMuted!, '#F5F4EF');
    const ratioOnSurface = contrastRatio(lightMuted!, lightSurface!);
    expect(ratioOnCanvas).toBeGreaterThanOrEqual(4.5);
    expect(ratioOnSurface).toBeGreaterThanOrEqual(4.5);

    // Also guard dark-theme muted contrast when defined
    const darkMuted = mutedHexes[1];
    const darkCanvas = canvasHexes[1];
    const darkSurface = surfaceHexes[1];
    expect(darkMuted).toBeDefined();
    expect(darkCanvas).toBeDefined();
    expect(darkSurface).toBeDefined();
    expect(contrastRatio(darkMuted!, darkCanvas!)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(darkMuted!, darkSurface!)).toBeGreaterThanOrEqual(4.5);
  });
});

describe('Static source & scope hygiene across src/ and package.json', () => {
  const tsFiles = collectFiles(SRC_DIR, new Set(['.ts', '.tsx']));
  const srcFiles = collectFiles(SRC_DIR, new Set(['.ts', '.tsx', '.css']));

  it('has 0 <iframe> elements in src/ (REG-019 mandates PDF.js viewer)', () => {
    const iframeHits = findMatches(tsFiles, /<iframe\b/i);
    expect(iframeHits, `Found forbidden <iframe> usage:\n${iframeHits.join('\n')}`).toEqual([]);
  });

  it('has 0 barrel imports from "@/components" (keeps pdfjs-dist lazy-isolated)', () => {
    const barrelHits = findMatches(
      tsFiles,
      /\b(?:import|export)\b[^;\n]*\bfrom\s*['"]@\/components(?:\/index(?:\.tsx?)?)?['"]/,
    );
    expect(
      barrelHits,
      `Found barrel "@/components" import (import individual components instead):\n${barrelHits.join('\n')}`,
    ).toEqual([]);
  });

  it('has 0 TODO / FIXME / HACK / STUB markers in src/', () => {
    const markerHits = findMatches(srcFiles, /\b(?:TODO|FIXME|HACK|STUB)\b/);
    expect(markerHits, `Found unresolved marker(s):\n${markerHits.join('\n')}`).toEqual([]);
  });

  it('has 0 excluded SQL / MySQL / SQL-Lab dependencies in package.json', () => {
    const pkg = JSON.parse(fs.readFileSync(PACKAGE_JSON_PATH, 'utf8')) as {
      dependencies?: Record<string, string>;
      devDependencies?: Record<string, string>;
      optionalDependencies?: Record<string, string>;
      peerDependencies?: Record<string, string>;
    };
    const allDepNames = [
      ...Object.keys(pkg.dependencies ?? {}),
      ...Object.keys(pkg.devDependencies ?? {}),
      ...Object.keys(pkg.optionalDependencies ?? {}),
      ...Object.keys(pkg.peerDependencies ?? {}),
    ];
    const forbiddenSqlPattern =
      /(?:^|[-_/])(?:mysql2?|sqlite3?|better-sqlite3|sql\.js|sql-lab|postgres|pg|mariadb|mssql|sequelize|typeorm|prisma|knex|monaco-editor|fastify)(?:$|[-_/])/i;

    const leaked = allDepNames.filter((dep) => forbiddenSqlPattern.test(dep));
    expect(leaked, `Forbidden DB/SQL-Lab dependencies detected: ${leaked.join(', ')}`).toEqual([]);
  });
});
