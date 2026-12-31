export type ComparedRow = {
  label: string;
  unit?: string;
  a: number | null;
  b: number | null;
  /** Unit of the difference, when it is not the one of the values: two percentages differ by points. */
  deltaUnit?: string;
  /** Significant digits of the two values. */
  digits?: number;
  /** Where the two values come from. */
  origin: string;
  /** Why the difference must not be read. The two values stay visible. */
  refusal?: string;
  /** A difference said in words instead of a number. */
  words?: (delta: number) => string;
};
const shown = (value: number, digits: number) =>
  new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: digits }).format(value);

/** Decimals common to both values: enough for the digits asked and for the first two digits of their difference. */
function commonDecimals(a: number, b: number, digits: number): number {
  const order = (value: number) => (value ? Math.floor(Math.log10(Math.abs(value))) : 0);
  if (Number.isInteger(a) && Number.isInteger(b)) return 0;
  const delta = isNoise(a, b) ? 0 : b - a;
  return Math.min(
    12,
    Math.max(0, digits - 1 - order(Math.max(Math.abs(a), Math.abs(b))), delta ? 1 - order(delta) : 0),
  );
}

/** The two values of a row, written with the same number of decimals. */
export function comparedPair(a: number | null, b: number | null, unit = '', digits = 4): [string, string] {
  const known = [a, b].filter((value): value is number => value !== null && Number.isFinite(value));
  const decimals = known.length ? commonDecimals(known[0], known.at(-1)!, digits) : 0;
  const format = new Intl.NumberFormat('fr-FR', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  const text = (value: number | null) => {
    if (value === null || !Number.isFinite(value)) return '—';
    return `${value === 0 ? '0' : format.format(value).replace('-', '−')}${unit && `\u00a0${unit}`}`;
  };
  return [text(a), text(b)];
}

const isNoise = (a: number, b: number) => Math.abs(b - a) <= 1e-9 * Math.max(Math.abs(a), Math.abs(b));

/** B − A with its sign and its unit. Two values equal up to the noise of the subtraction have no difference. */
export function signedDelta(a: number | null, b: number | null, unit = ''): string | null {
  if (a === null || b === null || !Number.isFinite(a) || !Number.isFinite(b)) return null;
  const delta = b - a;
  if (isNoise(a, b)) return 'Aucun écart';
  const name = unit === 'point' && Math.abs(delta) >= 2 ? 'points' : unit;
  return `${delta > 0 ? '+' : '−'}${shown(Math.abs(delta), 3)}${name && `\u00a0${name}`}`;
}
