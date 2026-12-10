import { useCallback, useMemo, useState } from 'react';
import { Check, Copy } from 'lucide-react';
import {
  isJavaLanguage,
  tokenizeJavaByLine,
  tokenizePlainByLine,
} from './javaSyntax';

async function copyCodeToClipboard(text: string): Promise<boolean> {
  if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fallback below
    }
  }
  if (typeof document === 'undefined') return false;
  try {
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', 'true');
    area.style.position = 'fixed';
    area.style.left = '-9999px';
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand('copy');
    area.remove();
    return ok;
  } catch {
    return false;
  }
}

function formatLanguageLabel(language: string | undefined): string {
  const raw = (language ?? '').trim();
  if (!raw) return 'Code';
  if (isJavaLanguage(raw)) return 'Java';
  if (raw.toLowerCase() === 'text' || raw.toLowerCase() === 'plaintext') return 'Văn bản';
  return raw;
}

export interface CodeBlockViewProps {
  readonly code: string;
  readonly language?: string;
  readonly caption?: string;
  readonly filename?: string;
  readonly highlightLines?: readonly number[];
  readonly showLineNumbers?: boolean;
  readonly compact?: boolean;
  readonly className?: string;
}

export function CodeBlockView({
  code,
  language,
  caption,
  filename,
  highlightLines,
  showLineNumbers,
  compact = false,
  className,
}: CodeBlockViewProps) {
  const [copied, setCopied] = useState(false);

  const normalizedCode = useMemo(() => code.replace(/\r\n?/g, '\n'), [code]);
  const isJava = isJavaLanguage(language);
  const langLabel = formatLanguageLabel(language);

  const lines = useMemo(
    () => (isJava ? tokenizeJavaByLine(normalizedCode) : tokenizePlainByLine(normalizedCode)),
    [isJava, normalizedCode],
  );

  const highlightSet = useMemo(
    () => new Set(highlightLines ?? []),
    [highlightLines],
  );

  const renderLineNumbers = showLineNumbers ?? lines.length >= 2;

  const handleCopy = useCallback(async () => {
    const ok = await copyCodeToClipboard(normalizedCode);
    if (ok) {
      setCopied(true);
      window.setTimeout(() => {
        setCopied(false);
      }, 1800);
    }
  }, [normalizedCode]);

  const classes = [
    'es-codeview',
    compact ? 'es-codeview--compact' : '',
    renderLineNumbers ? 'es-codeview--numbered' : '',
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <figure className={classes} data-code-lang={language?.toLowerCase() || 'text'}>
      <div className="es-codeview__header">
        <div className="es-codeview__meta">
          <span className="es-codeview__lang">{langLabel}</span>
          {filename ? <span className="es-codeview__filename">{filename}</span> : null}
          {caption && !filename ? (
            <span className="es-codeview__caption-inline">{caption}</span>
          ) : null}
        </div>
        <button
          type="button"
          className={`es-codeview__copy ${copied ? 'is-copied' : ''}`}
          onClick={() => void handleCopy()}
          aria-label={copied ? 'Đã sao chép mã nguồn' : 'Sao chép mã nguồn'}
        >
          {copied ? <Check size={13} aria-hidden="true" /> : <Copy size={13} aria-hidden="true" />}
          <span>{copied ? 'Đã chép' : 'Sao chép'}</span>
        </button>
      </div>

      <div
        className="es-codeview__scroll"
        tabIndex={0}
        role="region"
        aria-label={`Đoạn mã ${langLabel}${filename ? ` (${filename})` : ''}`}
      >
        <pre className="es-codeview__pre">
          <code className="es-codeview__code" data-lang={language || undefined}>
            {lines.map((lineTokens, idx) => {
              const lineNumber = idx + 1;
              const isHighlighted = highlightSet.has(lineNumber);
              return (
                <span
                  key={lineNumber}
                  className={`es-codeview__line ${isHighlighted ? 'is-highlighted' : ''}`}
                  data-line={lineNumber}
                >
                  {renderLineNumbers ? (
                    <span className="es-codeview__gutter" aria-hidden="true">
                      {lineNumber}
                    </span>
                  ) : null}
                  <span className="es-codeview__line-content">
                    {lineTokens.length === 0 ? (
                      '\u200B'
                    ) : (
                      lineTokens.map((tok, tIdx) =>
                        tok.kind === 'plain' ? (
                          tok.value
                        ) : (
                          <span key={tIdx} className={`es-tok es-tok--${tok.kind}`}>
                            {tok.value}
                          </span>
                        ),
                      )
                    )}
                  </span>
                </span>
              );
            })}
          </code>
        </pre>
      </div>

      {caption && filename ? (
        <figcaption className="es-codeview__figcaption">{caption}</figcaption>
      ) : null}
    </figure>
  );
}
