import data from '../../src/oxypanel/data/oxymax_public.json' with { type: 'json' };

/** What Oxymax publishes on its site, with source and date. Bounds what is possible; confirms nothing for an order. */
export const oxymaxPublic = data;
export const OXYMAX_LASER_SOURCE = data.sources.laser.url;
export const OXYMAX_MATERIAL_SOURCE = data.sources.grades.url;

const mm = (n: number) => n.toLocaleString('fr-FR').replace(/ /g, ' ');
export const publishedDate = new Date(data.verified + 'T12:00:00Z').toLocaleDateString('fr-FR', {
  day: 'numeric',
  month: 'long',
  year: 'numeric',
});

/** One line per published capacity, each ending with its status; used by the profile screen and the AI brief. */
export function publishedCapacityLines(): string[] {
  const { tables_mm, thickness_minimum_mm, thickness_maximum_mm } = data.laser;
  return [
    `Découpe laser fibre et CO₂, tables de ${tables_mm.map((t) => `${mm(t.width_mm)} × ${mm(t.height_mm)}`).join(', ')} mm.`,
    `Épaisseur de découpe : ${thickness_minimum_mm.toString().replace('.', ',')} mm au minimum, ${thickness_maximum_mm.steel} mm au maximum en acier (${thickness_maximum_mm.inox} mm en inox et en aluminium).`,
    `Nuances citées : ${data.grades.published.join(', ')}. ${data.grades.reading_note}`,
  ];
}

/** Paragraph added to the brief sent to a chat assistant when the target workshop is Oxymax. */
export function publishedBriefLines(): string {
  const { tables_mm, thickness_minimum_mm, thickness_maximum_mm } = data.laser;
  const largest = tables_mm.reduce((a, b) => (b.width_mm * b.height_mm > a.width_mm * a.height_mm ? b : a));
  return [
    `Capacités publiées par Oxymax (site officiel, relevé du ${data.verified}) : un panneau tient au plus sur une table de ${mm(largest.width_mm)} × ${mm(largest.height_mm)} mm ; l’acier se découpe de ${thickness_minimum_mm} à ${thickness_maximum_mm.steel} mm.`,
    `Le site ne publie ni largeur minimale de pont, ni diamètre minimal d’évidement, ni compensation du trait : ces valeurs restent celles du brief, à confirmer.`,
  ].join(' ');
}

/** Same reading as the Python side: no supplier named, or Oxymax under either spelling. */
export const isOxymax = (name: string) =>
  /^(oxymax( \(bretagne\))?)?$/.test(name.trim().toLowerCase().replace(/\s+/g, ' '));
