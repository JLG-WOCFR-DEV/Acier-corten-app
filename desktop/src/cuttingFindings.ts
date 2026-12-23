import { findingMessage } from './journeyMessages.ts';

// Apart from cuttingPrompt: the startup views name findings, only the brief dialog writes prompts.
export function cuttingFindingTitle(code: string): string {
  return findingMessage(code).title;
}

const ruleSources: Record<string, string> = {
  long_bridge_factor: 'facteur provisoire de pont long',
  project_material: 'matière du projet',
  workshop_profile: 'profil atelier',
  cutting_brief: 'brief de découpe',
  oxymax_public: 'capacités publiées d’Oxymax',
  default: 'valeur par défaut',
  workshop_conflict: 'seuil conservateur en attente de confirmation',
  thickness_factor: 'facteur d’épaisseur provisoire',
};

export function cuttingEvidence(evidence: Record<string, unknown>): string {
  const labels: Record<string, [string, string]> = {
    open_area_percent: ['Surface ajourée', '%'],
    threshold_percent: ['Seuil d’ajour', '%'],
    max_stress_MPa: ['Contrainte maximale estimée', 'MPa'],
    yield_MPa: ['Limite élastique', 'MPa'],
    stress_MPa: ['Contrainte estimée', 'MPa'],
    force_N: ['Force appliquée', 'N'],
    root_width_mm: ['Largeur à la base', 'mm'],
    cut_density_m_per_m2: ['Densité locale de coupe', 'm/m²'],
    threshold_m_per_m2: ['Limite de densité', 'm/m²'],
    window_width_mm: ['Largeur de la fenêtre', 'mm'],
    window_height_mm: ['Hauteur de la fenêtre', 'mm'],
    rule_date: ['Date de la règle', ''],
    rule_reference: ['Référence atelier', ''],
    rule_status: ['Statut du seuil', ''],
    measured_gap_mm: ['Distance mesurée', 'mm'],
    threshold_mm: ['Seuil appliqué', 'mm'],
    rule_source: ['Source de la règle', ''],
    inscribed_width_mm: ['Largeur inscrite de l’ouverture', 'mm'],
    length_mm: ['Longueur de la zone', 'mm'],
    measured_width_mm: ['Largeur de métal mesurée', 'mm'],
    source_mm_per_pixel: ['Échelle du tracé', 'mm/px'],
    measured_metal_px: ['Métal restant sur la photo', 'px'],
    bridge_threshold_px: ['Seuil de pont sur la photo', 'px'],
    mean_width_mm: ['Largeur moyenne', 'mm'],
    thickness_mm: ['Épaisseur du projet', 'mm'],
    minimum_mm: ['Épaisseur minimale du profil', 'mm'],
    maximum_mm: ['Épaisseur maximale du profil', 'mm'],
    area_mm2: ['Surface détachée', 'mm²'],
    radius_mm: ['Rayon d’érosion', 'mm'],
    components_after: ['Pièces après érosion', ''],
    required_border_mm: ['Bordure demandée', 'mm'],
    missing_metal_mm2: ['Métal manquant dans la bordure', 'mm²'],
    largest_table_mm: ['Plus grande table publiée', 'mm'],
    largest_sheet_mm: ['Plus grand format de tôle', 'mm'],
    margin_mm: ['Marge de bord', 'mm'],
    count: ['Nombre d’écarts', ''],
    min_gap_mm: ['Écart minimal', 'mm'],
    max_gap_mm: ['Écart maximal', 'mm'],
    profile_revision: ['Révision du profil', ''],
    verified: ['Relevé publié le', ''],
    doubt_percent: ['Zones de teinte proche du seuil', '%'],
    conflict_percent: ['Désaccord entre couleur et luminosité', '%'],
  };
  return Object.entries(evidence)
    .filter(([key]) => key in labels)
    .map(([key, value]) => {
      const [label, unit] = labels[key];
      const formatted =
        key === 'rule_status'
          ? value === 'confirmed'
            ? 'confirmé'
            : 'provisoire'
          : key === 'rule_source'
            ? (ruleSources[String(value)] ?? String(value))
            : typeof value === 'number'
              ? new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 3 }).format(value)
              : String(value);
      return `${label} : ${formatted}${unit ? ' ' + unit : ''}`;
    })
    .join(' · ');
}
