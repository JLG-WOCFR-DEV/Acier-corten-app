/**
 * Control-character guards shared by the input validators. A loop on char codes says the same as
 * `/[\u0000-\u001f]/` without a control character inside a regular expression.
 */
type Options = { del?: boolean; separators?: boolean };

const isControl = (code: number, { del = false, separators = false }: Options) =>
  code < 0x20 || (del && code === 0x7f) || (separators && (code === 0x2028 || code === 0x2029));

/** True when the text holds a C0 control character; `del` adds U+007F, `separators` U+2028 and U+2029. */
export function hasControlChars(text: string, options: Options = {}): boolean {
  for (let i = 0; i < text.length; i++) if (isControl(text.charCodeAt(i), options)) return true;
  return false;
}

/** The text with each C0 control character replaced by `replacement`. */
export function replaceControlChars(text: string, replacement: string): string {
  let out = '';
  for (let i = 0; i < text.length; i++) out += isControl(text.charCodeAt(i), {}) ? replacement : text[i];
  return out;
}
