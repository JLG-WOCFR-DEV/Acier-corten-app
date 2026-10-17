/** Bounded JSON imports reject duplicate keys, including escaped spellings. */
export function readStrictJson(text: string, limit: number, invalidMessage: string): unknown {
  if (typeof text !== 'string' || text.length > limit || new TextEncoder().encode(text).length > limit)
    throw Error(`Fichier trop volumineux : ${limit.toLocaleString('fr-FR')} octets maximum.`);
  const content = text.replace(/^\uFEFF/, '');
  let raw: unknown;
  try {
    raw = JSON.parse(content);
  } catch {
    throw Error(invalidMessage);
  }
  const tokens =
    content.match(/"(?:\\[\s\S]|[^"\\])*"|[{}\[\]:,]|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null/g) ?? [];
  const stack: (Set<string> | null)[] = [];
  for (let i = 0; i < tokens.length; i++) {
    const token = tokens[i];
    if (token === '{') stack.push(new Set());
    else if (token === '[') stack.push(null);
    else if (token === '}' || token === ']') stack.pop();
    else if (token.startsWith('"') && tokens[i + 1] === ':') {
      const key = JSON.parse(token),
        set = stack.at(-1);
      if (set?.has(key)) throw Error(`Clé JSON dupliquée : ${key}.`);
      set?.add(key);
    }
  }
  return raw;
}
