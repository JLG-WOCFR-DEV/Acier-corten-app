/** Plain-language rows for the quick flatness and stiffness indicators of one panel. */
export type FlatnessRow = { label: string; value: string; detail: string; alert: boolean };

type Support = {
  span_mm?: unknown;
  deflection_mm?: unknown;
  deflection_limit_mm?: unknown;
  max_stress_MPa?: unknown;
  yield_ratio?: unknown;
  all_metal_max_stress_MPa?: unknown;
};
// The reference wind carries no load factor: beyond 1/1.5 of the elastic limit the margin is gone.
const WIND_MARGIN = 2 / 3;

const finite = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);
const fr = (value: number, digits = 0) =>
  value.toLocaleString('fr-FR', { maximumFractionDigits: digits, minimumFractionDigits: 0 });

/** Rows to show, or null when the analysis predates these indicators. */
export function flatnessRows(metrics: unknown): FlatnessRow[] | null {
  const flat = (metrics as { flatness?: Record<string, unknown> } | null | undefined)?.flatness;
  if (!flat || typeof flat !== 'object') return null;
  const rows: FlatnessRow[] = [];
  const posts = (flat.supports as { vertical_edges?: Support } | undefined)?.vertical_edges;
  const wind = finite(flat.wind_pressure_kN_m2) ? fr(flat.wind_pressure_kN_m2, 2) : '—';
  if (posts) {
    const span = finite(posts.span_mm) ? posts.span_mm : NaN;
    // Older analyses carry no source: their limit was the provisional default.
    const source = typeof flat.yield_source === 'string' ? flat.yield_source : 'provisional_default';
    const sourceText =
      typeof flat.yield_source_text === 'string' ? ` Limite élastique : ${flat.yield_source_text}.` : '';
    if (finite(posts.max_stress_MPa) && finite(posts.deflection_mm)) {
      const load =
        `Vent de référence ${wind} kN/m², sans coefficient de sécurité : contrainte ${fr(posts.max_stress_MPa)} MPa ` +
        `dans le métal continu entre les poteaux` +
        (finite(posts.all_metal_max_stress_MPa)
          ? ` (${fr(posts.all_metal_max_stress_MPa)} MPa si tout le métal portait)`
          : '') +
        `, flèche ${fr(posts.deflection_mm, 1)} mm` +
        (Number.isFinite(span) && posts.deflection_mm > 0 ? ` (portée / ${fr(span / posts.deflection_mm)}).` : '.');
      if (source !== 'missing_from_project_material' && finite(posts.yield_ratio)) {
        rows.push({
          label: 'Vent entre deux poteaux',
          value: `${fr(Math.round(posts.yield_ratio * 100))} % de la limite élastique`,
          detail:
            load +
            (posts.yield_ratio > WIND_MARGIN && posts.yield_ratio <= 1
              ? ' Marge faible : un coefficient de 1,5 la dépasserait.'
              : '') +
            sourceText,
          alert: posts.yield_ratio > WIND_MARGIN,
        });
      } else {
        rows.push({
          label: 'Vent entre deux poteaux',
          value: `${fr(posts.max_stress_MPa)} MPa`,
          detail: `${load} Limite élastique non renseignée dans la matière du projet : contrainte comparée à aucune limite.`,
          alert: false,
        });
      }
    } else {
      rows.push({
        label: 'Vent entre deux poteaux',
        value: 'Non porté',
        detail:
          'Une section verticale ne croise aucun métal continu : le panneau ne peut pas porter entre deux poteaux.',
        alert: true,
      });
    }
  }
  if (finite(flat.max_local_cut_density_m_per_m2) && finite(flat.cut_density_limit_m_per_m2)) {
    rows.push({
      label: 'Densité de coupe',
      value: `${fr(flat.max_local_cut_density_m_per_m2)} m/m² au plus dense`,
      detail: `Seuil indicatif ${fr(flat.cut_density_limit_m_per_m2)} m/m² pour cette épaisseur, au-delà duquel la tôle risque de se voiler à la découpe.`,
      alert: flat.max_local_cut_density_m_per_m2 > flat.cut_density_limit_m_per_m2,
    });
  }
  if (finite(flat.max_local_open_percent) && finite(flat.window_mm)) {
    rows.push({
      label: 'Ajour local',
      value: `${fr(flat.max_local_open_percent)} % au plus ouvert`,
      detail: `Part de vide dans le carré de ${fr(flat.window_mm)} mm le plus ajouré.`,
      alert: false,
    });
  }
  if (finite(flat.mass_kg) && finite(flat.handling_limit_kg)) {
    const two = flat.mass_kg > flat.handling_limit_kg;
    rows.push({
      label: 'Manutention',
      value: two ? 'À deux personnes' : 'Une personne',
      detail: `${fr(flat.mass_kg, 1)} kg de métal ; repère de ${fr(flat.handling_limit_kg)} kg par personne.`,
      alert: false,
    });
  }
  return rows;
}
