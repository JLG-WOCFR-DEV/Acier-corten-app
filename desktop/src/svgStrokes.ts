/** Thick-stroke choice offered while normalizing an SVG, and the counts the reader reports (svg.read_svg). */
export type SvgStrokes = 'refuse' | 'metal' | 'ignore';
export const svgStrokeChoices: readonly { value: SvgStrokes; label: string }[] = [
  { value: 'refuse', label: 'Refuser' },
  { value: 'metal', label: 'Convertir en métal' },
  { value: 'ignore', label: 'Ignorer' },
];

const finiteCount = (value: unknown): value is number => Number.isInteger(value) && (value as number) > 0;
const plural = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`;

/** « 3 traits convertis en métal · 1 symbole résolu », only the non-zero counts; '' when nothing changed. */
export function svgReadSummary(read: unknown): string {
  const counts = (read ?? {}) as { strokes_converted?: unknown; strokes_ignored?: unknown; symbols_resolved?: unknown };
  return [
    finiteCount(counts.strokes_converted) &&
      plural(counts.strokes_converted, 'trait converti en métal', 'traits convertis en métal'),
    finiteCount(counts.strokes_ignored) && plural(counts.strokes_ignored, 'trait ignoré', 'traits ignorés'),
    finiteCount(counts.symbols_resolved) && plural(counts.symbols_resolved, 'symbole résolu', 'symboles résolus'),
  ]
    .filter(Boolean)
    .join(' · ');
}
