/** Radius of a numbered marker, in millimetres. Markers grow more slowly than the drawing: zooming in makes room for
 * more numbers. */
export const markerRadius = (width: number, height: number, zoom: number, least = 0) =>
  Math.max(
    Math.max(width, height) / 45 / Math.sqrt(Math.max(1, zoom)),
    // On a drawing smaller than a few numbers, they would hide it.
    Math.min(least, Math.max(width, height) / 12),
  );

/** Smallest radius at which a number is read, in the unit of the text: eight pixels at 100 %. */
const READABLE_REM = 0.62;
/** The same in millimetres of a drawing whose millimetre takes `pixels` on screen. */
export const readableRadius = (pixels: number, rem: number) => (pixels > 0 ? (READABLE_REM * rem) / pixels : 0);

type Place = readonly [number, number] | null;
// Up to this many findings, a number only gives way to one it would overlap; beyond, numbers keep the drawing visible.
const FEW = 24;

/** Findings whose numbered disc has room on the drawing, errors first; the others are drawn as plain dots.
 * The selected one always has its number, and takes the room of the discs it covers. */
export function numberedPlaces(
  places: readonly Place[],
  radius: number,
  findings: readonly { severity?: unknown }[],
  selected: number,
): Set<number> {
  const apart = (a: number, b: number, gap: number) =>
    Math.hypot(places[a]![0] - places[b]![0], places[a]![1] - places[b]![1]) >= gap;
  const drawn = places.flatMap((place, i) => (place ? [i] : []));
  const error = (i: number) => findings[i].severity === 'error';
  const gap = radius * (drawn.length > FEW ? 4 : 2);
  const kept: number[] = [];
  for (const i of [...drawn.filter(error), ...drawn.filter((i) => !error(i))])
    if (kept.every((other) => apart(i, other, gap))) kept.push(i);
  if (!places[selected]) return new Set(kept);
  return new Set([selected, ...kept.filter((i) => apart(i, selected, radius * 2))]);
}
