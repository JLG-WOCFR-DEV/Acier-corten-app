import type { ViewData } from '../plateGeometry';

const fmt = (value?: number) =>
  value === undefined ? '—' : new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 4 }).format(value);
const VIEW_NAMES: Record<string, string> = {
  iso: 'de trois quarts',
  flat: 'à plat',
  front: 'de face',
  back: 'de dos',
  top: 'du dessus',
  side: 'de côté',
};
const FIELD_NAMES: Record<string, [string, string]> = {
  stress: ['Contrainte de von Mises', ' MPa'],
  deflection: ['Flèche normale', ' mm'],
  yield: ['Rapport à la limite élastique', ''],
};

/** The 3D view in words, for who does not see it, then its keys. */
export function sceneDescription({
  data,
  view,
  caption,
  field,
  maximum,
  fixed,
}: {
  data: Pick<ViewData, 'panel' | 'width_mm' | 'height_mm' | 'thickness_mm' | 'peak_normal' | 'model_assessment'>;
  view: string | null;
  /** The finish shown, instead of a field. */
  caption?: string;
  field: string;
  maximum: number;
  /** The photo of a site fixes the point of view. */
  fixed: boolean;
}): string {
  const [name, unit] = FIELD_NAMES[field] ?? FIELD_NAMES.stress;
  const peak = data.peak_normal;
  return [
    `Panneau ${data.panel}, ${fmt(data.width_mm)} × ${fmt(data.height_mm)} mm, épaisseur ${fmt(data.thickness_mm)} mm`,
    view && VIEW_NAMES[view] && `Vu ${VIEW_NAMES[view]}`,
    caption ??
      (field === 'yield'
        ? `${name}, ${fmt(data.model_assessment?.yield.ratio ?? undefined)} au plus`
        : `${name}, de 0 en bleu à ${fmt(maximum)}${unit} en rouge`),
    !caption &&
      peak &&
      `Flèche normale la plus grande : ${fmt(peak.signed_mm)} mm, à X ${fmt(peak.position_mm[0])} et Y ${fmt(peak.position_mm[1])} mm`,
    fixed
      ? 'Point de vue fixé par la photo'
      : 'Flèches pour tourner, plus et moins pour zoomer, zéro pour recadrer, Entrée pour sonder au centre',
  ]
    .filter(Boolean)
    .join('. ')
    .concat('.');
}
