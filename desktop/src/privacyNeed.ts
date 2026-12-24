import type { PrivacyMeasurement, PrivacyNeed } from './services/contracts/geometry.ts';
import { SIGHTLINE_PRESETS, type SightlinePreset } from './situation.ts';

export type Need = (typeof PrivacyNeed)['Type'];
export type Situation = Need['situations'][number];
export type Limit = NonNullable<Situation['limit']>;
export type Measurement = (typeof PrivacyMeasurement)['Type'];
export type MeasuredSituation = Measurement['situations'][number];

export const MAX_SITUATIONS = 8;
/** The bounds of the engine (privacy_record.py), said before it refuses. */
export const NEED_FIELDS = {
  observer_distance_mm: { label: 'Distance des yeux au panneau (mm)', min: 100, max: 50000, step: 100 },
  observer_eye_mm: { label: 'Hauteur des yeux (mm)', min: 100, max: 15000, step: 50 },
  observer_offset_mm: {
    label: 'Décalage des yeux, + vers la droite du dessin (mm)',
    min: -20000,
    max: 20000,
    step: 100,
  },
  walk_mm: { label: 'Longueur du passage, 0 si immobile (mm)', min: 0, max: 20000, step: 500 },
  target_distance_mm: { label: 'Distance de la cible au panneau (mm)', min: 100, max: 50000, step: 100 },
  target_offset_mm: {
    label: 'Décalage de la cible, + vers la droite du dessin (mm)',
    min: -20000,
    max: 20000,
    step: 100,
  },
  target_bottom_mm: { label: 'Bas de la cible (mm)', min: 0, max: 10000, step: 50 },
  target_top_mm: { label: 'Haut de la cible (mm)', min: 10, max: 15000, step: 50 },
} as const;
export type NeedField = keyof typeof NEED_FIELDS;
export const INSTALLATION_FIELDS = {
  post_width_mm: { label: 'Largeur des poteaux entre panneaux (mm)', min: 0, max: 500, step: 5 },
  ground_clearance_mm: { label: 'Garde au sol ou muret (mm)', min: 0, max: 3000, step: 50 },
} as const;
export const LIMIT_RANGES = {
  visible_percent: { min: 0, max: 100, step: 1 },
  tolerance_points: { min: 0, max: 50, step: 0.5 },
} as const;
export const WIDTH_RANGE = { min: 50, max: 20000, step: 50 };

const taken = (name: string, rows: readonly Situation[]) =>
  rows.some((row) => row.name.trim().toLocaleLowerCase('fr') === name.trim().toLocaleLowerCase('fr'));
/** A preset becomes a situation of its own name, without a limit: the person alone says what must be hidden. */
export function situationFrom(preset: SightlinePreset, rows: readonly Situation[]): Situation {
  let name = preset.label;
  for (let n = 2; taken(name, rows); n++) name = `${preset.label} (${n})`;
  return {
    name,
    observer_distance_mm: preset.observerDistanceMm,
    observer_eye_mm: preset.observerEyeMm,
    observer_offset_mm: 0,
    walk_mm: preset.walkMm ?? 0,
    target_distance_mm: preset.targetDistanceMm,
    target_width_mm: null,
    target_bottom_mm: preset.targetBottomMm,
    target_top_mm: preset.targetTopMm,
    target_offset_mm: 0,
    limit: null,
  };
}
const SITUATION_KEYS = [...(Object.keys(NEED_FIELDS) as NeedField[]), 'name', 'target_width_mm', 'limit'] as const;
/** The post of the series the project was composed as, while its interval is unchanged. */
export function declaredPost(project: {
  settings: { gap_mm?: number };
  format_adaptation?: { series?: { gap_mm: number; post_width_mm: number } };
}): number | undefined {
  const series = project.format_adaptation?.series;
  return series && series.gap_mm === project.settings.gap_mm ? series.post_width_mm : undefined;
}

/** The need as it was last measured, stale or not; a first one otherwise, with the declared post of the series. */
export function startingNeed(recorded: Measurement | null | undefined, gapMm: number, postMm?: number): Need {
  if (!recorded)
    return {
      post_width_mm: Math.min(gapMm, postMm ?? 40),
      ground_clearance_mm: 0,
      situations: [situationFrom(SIGHTLINE_PRESETS[0], [])],
    };
  return {
    post_width_mm: recorded.post_width_mm,
    ground_clearance_mm: recorded.ground_clearance_mm,
    situations: recorded.situations.map(
      (row) => Object.fromEntries(SITUATION_KEYS.map((key) => [key, row[key]])) as unknown as Situation,
    ),
  };
}
/** Same values in any key order. */
export function sameNeed(a: Need, b: Need) {
  const read = (need: Need) =>
    JSON.stringify([
      need.post_width_mm,
      need.ground_clearance_mm,
      need.situations.map((row) => [
        ...SITUATION_KEYS.filter((key) => key !== 'limit').map((key) => (key === 'name' ? row.name.trim() : row[key])),
        row.limit && [row.limit.sense, row.limit.visible_percent, row.limit.tolerance_points],
      ]),
    ]);
  return read(a) === read(b);
}

const within = (value: unknown, { min, max }: { min: number; max: number }) =>
  typeof value === 'number' && value >= min && value <= max;
const range = ({ min, max }: { min: number; max: number }) =>
  `entre ${min.toLocaleString('fr-FR')} et ${max.toLocaleString('fr-FR')}`;
/** What keeps the need from being measured, in the words of its first field at fault; '' when nothing does. */
export function needProblem(need: Need): string {
  for (const key of Object.keys(INSTALLATION_FIELDS) as (keyof typeof INSTALLATION_FIELDS)[])
    if (!within(need[key], INSTALLATION_FIELDS[key]))
      return `${INSTALLATION_FIELDS[key].label} : valeur ${range(INSTALLATION_FIELDS[key])} attendue.`;
  for (const [index, row] of need.situations.entries()) {
    const named = row.name.trim();
    if (!named) return `Situation ${index + 1} : donnez-lui un nom.`;
    if (taken(named, need.situations.slice(0, index))) return `Deux situations portent le nom « ${named} ».`;
    const at = `« ${named} » : `;
    for (const key of Object.keys(NEED_FIELDS) as NeedField[])
      if (!within(row[key], NEED_FIELDS[key]))
        return `${at}${NEED_FIELDS[key].label}, valeur ${range(NEED_FIELDS[key])} attendue.`;
    if (row.target_width_mm !== null && !within(row.target_width_mm, WIDTH_RANGE))
      return `${at}Largeur de la cible (mm), valeur ${range(WIDTH_RANGE)} attendue.`;
    if (row.target_top_mm <= row.target_bottom_mm) return `${at}le haut de la cible doit dépasser son bas.`;
    if (row.limit && !within(row.limit.visible_percent, LIMIT_RANGES.visible_percent))
      return `${at}part visible limite ${range(LIMIT_RANGES.visible_percent)} % attendue.`;
    if (row.limit && !within(row.limit.tolerance_points, LIMIT_RANGES.tolerance_points))
      return `${at}tolérance ${range(LIMIT_RANGES.tolerance_points)} points attendue.`;
  }
  return '';
}

const figure = (value: number, digits = 1) =>
  value.toLocaleString('fr-FR', { minimumFractionDigits: digits, maximumFractionDigits: digits });
export const percent = (fraction: number) => `${figure(100 * fraction)}\u00a0%`;
export const VERDICTS: Record<Measurement['verdict'], string> = {
  undefined: 'Mesuré, objectif non défini',
  met: 'Besoin tenu',
  review: 'À revoir : écart inférieur à la tolérance',
  missed: 'Besoin non tenu',
};
/** « au plus 15 % ± 2 pts », or what is missing. */
export function limitText(limit: Limit | null) {
  if (!limit) return 'Aucune limite';
  const plain = (value: number) => value.toLocaleString('fr-FR', { maximumFractionDigits: 2 });
  return (
    `${limit.sense === 'at_most' ? 'Au plus' : 'Au moins'} ${plain(limit.visible_percent)}\u00a0%` +
    (limit.tolerance_points
      ? ` ±\u00a0${plain(limit.tolerance_points)}\u00a0pt${limit.tolerance_points >= 2 ? 's' : ''}`
      : '')
  );
}
/** Where the seen part passes, the largest first; nothing for a target fully hidden. */
export function leaks({ breakdown }: Pick<MeasuredSituation, 'breakdown'>) {
  return (
    [
      ['les ajours', breakdown.through_cutout],
      ['les joints', breakdown.through_gap],
      ['le tour du panneau', breakdown.around_frame],
    ] as const
  )
    .filter(([, share]) => share >= 0.0005)
    .sort((a, b) => b[1] - a[1])
    .map(([way, share]) => `${percent(share)} par ${way}`)
    .join(', ');
}
/** « Pire endroit : à 1,2 m vers la droite du dessin » for a walk; '' when the observer stands still. */
export function worstPlace(row: MeasuredSituation) {
  if (!row.walk_mm) return '';
  const offset = row.seen_from_offset_mm;
  if (Math.abs(offset) < 50) return 'Pire endroit : face au milieu de l’ensemble';
  return `Pire endroit : à ${figure(Math.abs(offset) / 1000)} m vers la ${offset > 0 ? 'droite' : 'gauche'} du dessin`;
}
