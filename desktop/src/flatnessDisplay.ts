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
// Older analyses used the reference wind without load factor: beyond 1/1.5 of the elastic
// limit their margin was gone. Newer ones already include cp_net × γ, so the limit itself alerts.
const WIND_MARGIN = 2 / 3;
const SUPPORT_LABELS: Record<string, string> = {
  two_posts: 'Vent entre deux poteaux',
  top_bottom_rails: 'Vent entre rails haut et bas',
  four_edges: 'Vent sur cadre (quatre bords)',
  posts_with_brackets: 'Vent entre poteaux à pattes',
  ground_stakes: 'Vent sur pied planté',
};

const finite = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);
const fr = (value: number, digits = 0) =>
  value.toLocaleString('fr-FR', { maximumFractionDigits: digits, minimumFractionDigits: 0 });

/** Rows to show, or null when the analysis predates these indicators. */
export function flatnessRows(metrics: unknown): FlatnessRow[] | null {
  const flat = (metrics as { flatness?: Record<string, unknown> } | null | undefined)?.flatness;
  if (!flat || typeof flat !== 'object') return null;
  const rows: FlatnessRow[] = [];
  const designed = finite(flat.load_factor) && finite(flat.cp_net);
  const governing = typeof flat.governing_support === 'string' ? flat.governing_support : 'vertical_edges';
  const posts = (flat.supports as Record<string, Support> | undefined)?.[governing];
  const label = SUPPORT_LABELS[typeof flat.site_supports === 'string' ? flat.site_supports : 'two_posts'];
  const between =
    governing === 'horizontal_stiffeners'
      ? 'entre les traverses horizontales'
      : governing === 'horizontal_edges'
        ? 'entre les rails'
        : governing === 'ground'
          ? 'du pied au sommet'
          : 'entre les poteaux';
  const wind = finite(flat.wind_pressure_kN_m2) ? fr(flat.wind_pressure_kN_m2, 2) : '—';
  const margin = designed ? 1 : WIND_MARGIN;
  // A porous panel (below 80 % solid) takes the lattice coefficient 2.0 × solidity instead of cp_net.
  const porous = flat.pressure_coefficient_rule === 'porous_lattice' && finite(flat.solidity);
  const coefficient = finite(flat.pressure_coefficient) ? flat.pressure_coefficient : (flat.cp_net as number);
  const coefficientText = porous
    ? `coefficient de paroi ajourée 2 × ${fr(Math.round((flat.solidity as number) * 100))} % de plein`
    : 'cp_net';
  const loadText = designed
    ? `Vent de calcul ${wind} × ${fr(coefficient, 2)} × ${fr(flat.load_factor as number, 2)} = ${fr(
        flat.design_pressure_kN_m2 as number,
        2,
      )} kN/m² (vent × ${coefficientText} × γ) : contrainte`
    : `Vent de référence ${wind} kN/m², sans coefficient de sécurité : contrainte`;
  const siteText = designed && typeof flat.site_text === 'string' ? ` Site et pose : ${flat.site_text}.` : '';
  const bracket = finite(flat.bracket_force_N) ? ` Effort moyen par patte : ${fr(flat.bracket_force_N)} N.` : '';
  // Straightened photograph whose corners decide whether the panel holds: the verdict line gives the range.
  const unsettled = (flat.corner_placement as { decides?: unknown } | undefined)?.decides === true;
  if (posts) {
    const span = finite(posts.span_mm) ? posts.span_mm : NaN;
    // Older analyses carry no source: their limit was the provisional default.
    const source = typeof flat.yield_source === 'string' ? flat.yield_source : 'provisional_default';
    const sourceText =
      typeof flat.yield_source_text === 'string' ? ` Limite élastique : ${flat.yield_source_text}.` : '';
    if (finite(posts.max_stress_MPa) && finite(posts.deflection_mm)) {
      const load =
        `${loadText} ${fr(posts.max_stress_MPa)} MPa dans le métal continu ${between}` +
        (finite(posts.all_metal_max_stress_MPa)
          ? ` (${fr(posts.all_metal_max_stress_MPa)} MPa si tout le métal portait)`
          : '') +
        `, flèche ${fr(posts.deflection_mm, 1)} mm` +
        (Number.isFinite(span) && posts.deflection_mm > 0 ? ` (portée / ${fr(span / posts.deflection_mm)})` : '') +
        (designed ? ', sans γ ; la flèche reste un indicateur.' : '.') +
        bracket +
        siteText;
      if (source !== 'missing_from_project_material' && finite(posts.yield_ratio)) {
        rows.push({
          label,
          value: `${fr(Math.round(posts.yield_ratio * 100))} % de la limite élastique`,
          detail:
            load +
            (!designed && posts.yield_ratio > WIND_MARGIN && posts.yield_ratio <= 1
              ? ' Marge faible : un coefficient de 1,5 la dépasserait.'
              : '') +
            sourceText,
          alert: posts.yield_ratio > margin || unsettled,
        });
      } else {
        rows.push({
          label,
          value: `${fr(posts.max_stress_MPa)} MPa`,
          detail: `${load} Limite élastique non renseignée dans la matière du projet : contrainte comparée à aucune limite.`,
          alert: false,
        });
      }
    } else {
      rows.push({
        label,
        value: 'Non porté',
        detail: `Une section ne croise aucun métal continu : le panneau ne peut pas porter ${between}.`,
        alert: true,
      });
    }
  }
  // The traverse itself, checked as a beam between its fixings before it counts as a support.
  const traverse = (
    (flat.supports as Record<string, { stiffener?: Record<string, unknown> }> | undefined)?.horizontal_stiffeners ?? {}
  ).stiffener;
  if (traverse && typeof traverse.status === 'string') {
    if (traverse.status === 'unverified')
      rows.push({
        label: 'Traverse horizontale',
        value: 'Non vérifiée',
        detail:
          'Traverse déclarée sans section : elle n’est pas comptée comme appui. Renseignez sa section dans Site et pose.',
        alert: true,
      });
    else if (finite(traverse.max_stress_MPa) && finite(traverse.deflection_mm) && finite(traverse.span_mm))
      rows.push({
        label: 'Traverse horizontale',
        value: traverse.status === 'verified' ? 'Porte le vent' : 'Trop souple ou trop sollicitée',
        detail:
          `Poutre sur deux appuis de ${fr(traverse.span_mm)} mm : ${fr(traverse.max_stress_MPa)} MPa` +
          (finite(traverse.yield_MPa) ? ` pour ${fr(traverse.yield_MPa)} MPa admis (acier courant, provisoire)` : '') +
          `, flèche ${fr(traverse.deflection_mm, 1)} mm` +
          (finite(traverse.deflection_limit_mm) ? ` pour ${fr(traverse.deflection_limit_mm, 1)} mm admis` : '') +
          (traverse.status === 'verified'
            ? '. Fixations et liaison à la tôle restent à confirmer.'
            : '. Elle n’est pas comptée comme appui : le panneau est jugé sans elle.'),
        alert: traverse.status !== 'verified',
      });
  }
  if (finite(flat.max_local_cut_density_m_per_m2) && finite(flat.cut_density_limit_m_per_m2)) {
    rows.push({
      label: 'Densité de coupe',
      value: `${fr(flat.max_local_cut_density_m_per_m2)} m/m² au plus dense`,
      detail:
        `Seuil ${fr(flat.cut_density_limit_m_per_m2)} m/m² ` +
        (flat.cut_density_source === 'workshop_profile'
          ? 'déclaré dans le profil atelier'
          : 'provisoire pour cette épaisseur (20 m/m² par mm, à confirmer par Oxymax)') +
        ', au-delà duquel la tôle risque de se voiler à la découpe.',
      alert: flat.max_local_cut_density_m_per_m2 > flat.cut_density_limit_m_per_m2,
    });
  }
  if (finite(flat.open_percent) && finite(flat.max_open_percent)) {
    rows.push({
      label: 'Ajour global',
      value: `${fr(flat.open_percent)} % de vide`,
      detail: `Repère provisoire de ${fr(flat.max_open_percent)} %, au-delà duquel la tôle risque nettement plus de se voiler à la découpe.`,
      alert: flat.open_percent > flat.max_open_percent,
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
    const lifting = flat.mass_kg > 2 * flat.handling_limit_kg;
    rows.push({
      label: 'Manutention',
      value: lifting ? 'Moyen de levage à prévoir' : two ? 'À deux personnes' : 'Une personne',
      detail: `${fr(flat.mass_kg, 1)} kg de métal ; repère provisoire de ${fr(flat.handling_limit_kg)} kg par personne.`,
      alert: lifting,
    });
  }
  return rows;
}
