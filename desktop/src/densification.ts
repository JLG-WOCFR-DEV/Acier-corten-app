import type { Measurement } from './privacyNeed.ts';
import type { PrivacyVariants } from './services/contracts/geometry.ts';

export type Answer = (typeof PrivacyVariants)['Type'];
export type Variant = Answer['variants'][number];

/** The situations that show too much: adding metal can only help those. */
export const unheld = ({ situations }: Measurement) =>
  situations.filter((row) => row.limit?.sense === 'at_most' && (row.verdict === 'missed' || row.verdict === 'review'));

const figure = (value: number, digits: number) =>
  value.toLocaleString('fr-FR', { minimumFractionDigits: digits, maximumFractionDigits: digits });
export const signed = (value: number, digits: number) =>
  `${value > 0 ? '+' : value < 0 ? '−' : ''}${figure(Math.abs(value), digits)}`;
export const share = (value: number) => `${figure(value, 1)}\u00a0%`;
const openings = (count: number) => `${count} ajour${count > 1 ? 's' : ''}`;

/** What the variant does to the drawing, in one line. */
export function change({ kind, parameters: p, openings_changed: count }: Variant): string {
  if (kind === 'shrink')
    return `${openings(count)} resserré${count > 1 ? 's' : ''} de ${figure(p.margin_mm ?? 0, 1)}\u00a0mm sur tout leur contour ; les plus étroits sont fermés.`;
  if (kind === 'bars')
    return `Barres horizontales de ${figure(p.bar_mm ?? 0, 0)}\u00a0mm, une tous les ${figure(p.pitch_mm ?? 0, 0)}\u00a0mm, dans ${openings(count)}.`;
  return `${openings(count)} fermé${count > 1 ? 's' : ''}, en commençant par ceux qui montrent le plus la cible.`;
}

export const blocked = ({ conflicts }: Variant) => conflicts.some((row) => row.blocking);
/** What was found, and whether a way holds both the need and the rules. */
export function outcome({ variants, wanted }: Answer): string {
  if (!variants.length)
    return 'Aucune façon de densifier ne tient le besoin avec les seuils de l’atelier : revoyez l’implantation ou la limite.';
  const free = variants.filter((variant) => !blocked(variant)).length,
    band = 'Le cadre tracé sur chaque dessin est la bande par laquelle la cible se voit.';
  if (!free)
    return `Le besoin (${wanted.join(', ')}) et les règles sont incompatibles sur ce panneau : chaque façon de densifier en enfreint une, nommée ci-dessous. Revoyez l’implantation, la limite ou l’épaisseur. ${band}`;
  return `${free} façon${free > 1 ? 's' : ''} de tenir le besoin (${wanted.join(', ')}) sans enfreindre de règle provisoire. ${band}`;
}

type Limiting = NonNullable<Answer['limiting']>;
/** Is the joint the first way through? Then a post closes it; otherwise the places have to be reviewed. */
export const byJoint = (row: Limiting) =>
  row.through_gap_percent >= Math.max(row.around_frame_percent, row.through_cutout_percent);
/** Why no drawing holds the need: what is still seen with every opening of the band filled, and through where. */
export function limitingText(row: Limiting): string {
  const ways = [
    ['les joints', row.through_gap_percent],
    ['le tour du panneau', row.around_frame_percent],
    ['des ajours protégés ou des trous de fixation', row.through_cutout_percent],
  ] as const;
  const seen = ways
    .filter(([, value]) => value >= 0.05)
    .sort((a, b) => b[1] - a[1])
    .map(([way, value]) => `${share(value)} par ${way}`);
  return (
    `« ${row.name} » : même avec tous les ajours utiles fermés, ${share(row.visible_percent)} de la cible restent visibles` +
    `${seen.length ? ` (${seen.join(', ')})` : ''}, pour ${share(row.limit_percent)} au plus.`
  );
}
