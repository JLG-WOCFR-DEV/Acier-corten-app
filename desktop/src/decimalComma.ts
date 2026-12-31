/**
 * WebKitGTK drops a typed comma from a number field and joins the digits: "0,2791" became 2791 mm
 * in the recette of 17 December 2026. The field never turned empty, so nothing warned the user.
 * A comma typed or pasted into a number field is inserted as a decimal point instead.
 */

type NumberField = { type: string; tagName: string };

const isNumberField = (target: unknown): target is NumberField =>
  typeof target === 'object' &&
  target !== null &&
  (target as NumberField).tagName === 'INPUT' &&
  (target as NumberField).type === 'number';

/** Text to insert in a number field: a decimal comma becomes a point; spaces used as group separators go. */
export function numberFieldText(text: string): string {
  return text.replace(/[\s\u00a0\u202f]/g, '').replace(',', '.');
}

type KeyEventLike = { key: string; target: unknown; ctrlKey?: boolean; metaKey?: boolean; altKey?: boolean };

/** True when this key press must be replaced by a decimal point. */
export function replacesDecimalComma(event: KeyEventLike): boolean {
  return event.key === ',' && !event.ctrlKey && !event.metaKey && !event.altKey && isNumberField(event.target);
}

type DocumentLike = Pick<Document, 'addEventListener' | 'removeEventListener' | 'execCommand'>;

/** Listen on the whole document, before React, so every number field accepts a decimal comma. */
export function installDecimalComma(doc: DocumentLike): () => void {
  const onKeyDown = (event: KeyboardEvent) => {
    if (!replacesDecimalComma(event)) return;
    event.preventDefault();
    // insertText goes through the field's editor, so React receives the usual input event.
    doc.execCommand('insertText', false, '.');
  };
  const onPaste = (event: ClipboardEvent) => {
    if (!isNumberField(event.target) || !event.clipboardData) return;
    const text = event.clipboardData.getData('text/plain');
    const replaced = numberFieldText(text);
    if (replaced === text) return;
    event.preventDefault();
    doc.execCommand('insertText', false, replaced);
  };
  doc.addEventListener('keydown', onKeyDown, true);
  doc.addEventListener('paste', onPaste, true);
  return () => {
    doc.removeEventListener('keydown', onKeyDown, true);
    doc.removeEventListener('paste', onPaste, true);
  };
}
