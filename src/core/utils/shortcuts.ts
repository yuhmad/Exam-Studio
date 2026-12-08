const EDITABLE_TAG_NAMES = new Set(['INPUT', 'TEXTAREA', 'SELECT']);

const KEY_ALIASES: Readonly<Record<string, string>> = {
  ' ': 'space',
  spacebar: 'space',
  esc: 'escape',
  escape: 'escape',
  del: 'delete',
  delete: 'delete',
  '+': 'plus',
};

const MODIFIER_KEYS = new Set(['control', 'meta', 'alt', 'shift']);

export type KeyboardEventLike = Pick<
  KeyboardEvent,
  'key' | 'ctrlKey' | 'metaKey' | 'altKey' | 'shiftKey'
>;

function resolveElementFromTarget(target: EventTarget | null): Element | null {
  if (target === null || typeof target !== 'object') {
    return null;
  }
  if (typeof Element !== 'undefined' && target instanceof Element) {
    return target;
  }
  if (typeof Node !== 'undefined' && target instanceof Node) {
    return target.parentElement;
  }
  return null;
}

/**
 * Returns true when the event target is an interactive text-entry control
 * (`<input>`, `<textarea>`, `<select>`, or inside `[contenteditable="true"]` /
 * `[contenteditable=""]` / `[contenteditable="plaintext-only"]`), so global
 * keyboard shortcuts never fire while the user is typing.
 */
export function isEditableTarget(target: EventTarget | null): boolean {
  const element = resolveElementFromTarget(target);
  if (element === null) {
    return false;
  }

  if (EDITABLE_TAG_NAMES.has(element.tagName.toUpperCase())) {
    return true;
  }

  let current: Element | null = element;
  while (current !== null) {
    const contentEditableAttr = current.getAttribute('contenteditable');
    if (contentEditableAttr !== null) {
      const normalized = contentEditableAttr.trim().toLowerCase();
      if (normalized === 'false') {
        return false;
      }
      if (
        normalized === '' ||
        normalized === 'true' ||
        normalized === 'plaintext-only'
      ) {
        return true;
      }
    }
    if (
      'isContentEditable' in current &&
      (current as HTMLElement).isContentEditable === true
    ) {
      return true;
    }
    current = current.parentElement;
  }

  return false;
}

/**
 * Normalizes a KeyboardEvent into a canonical lowercase shortcut string
 * with deterministic modifier order (`ctrl+meta+alt+shift+<key>`).
 */
export function normalizeShortcut(e: KeyboardEventLike): string {
  const parts: string[] = [];
  if (e.ctrlKey) {
    parts.push('ctrl');
  }
  if (e.metaKey) {
    parts.push('meta');
  }
  if (e.altKey) {
    parts.push('alt');
  }
  if (e.shiftKey) {
    parts.push('shift');
  }

  const rawKey = e.key ?? '';
  const lowerKey = rawKey.toLowerCase();
  const mappedKey = KEY_ALIASES[rawKey] ?? KEY_ALIASES[lowerKey] ?? lowerKey;

  if (mappedKey.length === 0) {
    return parts.join('+');
  }

  if (MODIFIER_KEYS.has(mappedKey)) {
    const modifierToken = mappedKey === 'control' ? 'ctrl' : mappedKey;
    if (!parts.includes(modifierToken)) {
      parts.push(modifierToken);
    }
    return parts.join('+');
  }

  parts.push(mappedKey);
  return parts.join('+');
}
