import type { CuttingReviewData } from './services/contracts/cuttingReview';

type Item = CuttingReviewData['items'][number];
/** `number` is the one the drawing gives the finding: its place in the report of the panel. */
export type ReviewPoint = { item: Item; number: number; width: number | null };
export type ReviewGroup = { key: string; code: string; points: ReviewPoint[]; examined: number; reach: string };

export const millimetres = (value: number) => `${value.toLocaleString('fr-FR', { maximumFractionDigits: 1 })} mm`;
// The width or the gap each check compares with its threshold: the smaller, the more at risk.
const widths = ['measured_gap_mm', 'measured_width_mm', 'min_gap_mm', 'mean_width_mm', 'inscribed_width_mm'];

function reviewWidth(item: Item): number | null {
  const evidence = (item.finding?.evidence ?? {}) as Record<string, unknown>;
  const key = widths.find((name) => typeof evidence[name] === 'number');
  return key ? (evidence[key] as number) : null;
}

/** "de 0,4 mm à 2,9 mm, pour un seuil provisoire de 3 mm", or nothing when the check measures no width. */
function reach(points: ReviewPoint[]): string {
  const measured = points.map(({ width }) => width);
  if (measured.some((value) => value === null)) return '';
  const low = millimetres(Math.min(...(measured as number[])));
  const high = millimetres(Math.max(...(measured as number[])));
  const rules = new Set(
    points.map(({ item: { finding } }) => {
      const { threshold_mm: threshold, rule_status: status } = (finding!.evidence ?? {}) as Record<string, unknown>;
      return typeof threshold === 'number'
        ? `, pour un seuil ${status === 'confirmed' ? '' : 'provisoire '}de ${millimetres(threshold)}`
        : '';
    }),
  );
  return `${low === high ? low : `de ${low} à ${high}`}${rules.size === 1 ? [...rules][0] : ''}`;
}

/** The findings of one panel by kind, in the order the report gives them, the narrowest first in each. */
export function reviewGroups(items: readonly Item[], panel: number): ReviewGroup[] {
  const kinds = new Map<string, ReviewPoint[]>();
  items
    .filter((item) => item.panel === panel && item.finding)
    .forEach((item, index) => {
      const key = `${item.finding!.code}:${item.finding!.severity}`;
      kinds.set(key, [...(kinds.get(key) ?? []), { item, number: index + 1, width: reviewWidth(item) }]);
    });
  return [...kinds].map(([key, points]) => ({
    key,
    code: points[0].item.finding!.code,
    points: points.sort((a, b) => (a.width ?? Infinity) - (b.width ?? Infinity) || a.number - b.number),
    examined: points.filter(({ item }) => item.examined).length,
    reach: reach(points),
  }));
}
