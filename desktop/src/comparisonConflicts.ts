/** One condition of the two calculations that differs, as the engine compared it. */
export type Conflict = { key: string; a: unknown; b: unknown };

const SUPPORTS: Record<string, string> = {
  clamped_bottom: 'bord inférieur encastré',
  clamped_perimeter: 'pourtour encastré',
  simply_supported_perimeter: 'pourtour simplement appuyé',
};
const SOLVERS: Record<string, string> = { aster: 'Code_Aster', calculix: 'CalculiX' };
const LABELS: Record<string, [string, string?]> = {
  source_sha256: ['Géométrie calculée'],
  width_mm: ['Largeur', 'mm'],
  height_mm: ['Hauteur', 'mm'],
  support: ['Appuis'],
  units: ['Unités'],
  source_coordinates: ['Repère'],
  'loads.pressure_MPa': ['Pression', 'MPa'],
  'loads.gravity_m_s2': ['Gravité', 'm/s²'],
  'loads.application': ['Répétition de la charge'],
  'loads.cycles': ['Nombre de cycles'],
  'material.name': ['Matériau'],
  'material.grade': ['Nuance'],
  'material.E_MPa': ['Module d’Young', 'MPa'],
  'material.poisson': ['Coefficient de Poisson'],
  'material.density_kg_m3': ['Masse volumique', 'kg/m³'],
  'material.qualification': ['Qualification du matériau'],
  'material.yield_strength_MPa': ['Limite élastique', 'MPa'],
  'material.yield_strength_source': ['Source de la limite élastique'],
  'material.yield_thickness_min_mm': ['Épaisseur mini couverte par la limite', 'mm'],
  'material.yield_thickness_max_mm': ['Épaisseur maxi couverte par la limite', 'mm'],
  solver: ['Solveur'],
  study: ['Mode de calcul'],
  stress_method: ['Méthode de contraintes'],
};
const WORDS: Record<string, string> = {
  unspecified: 'non renseignée',
  single_static: 'charge statique isolée',
  repeated: 'charge répétée',
  experimental: 'expérimentale',
};
const digits = new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 6 });

function shown(key: string, value: unknown, unit = ''): string {
  if (key === 'source_sha256') return `dessin ${String(value).slice(0, 8)}`;
  if (key === 'study') return value ? 'étude de convergence' : 'calcul isolé';
  if (value === null || value === undefined || value === '') return 'non renseigné';
  const number = (item: unknown) => (typeof item === 'number' ? digits.format(item).replace('-', '−') : String(item));
  const text = Array.isArray(value)
    ? value.map(number).join(' ; ')
    : key === 'support'
      ? (SUPPORTS[String(value)] ?? String(value))
      : key === 'solver'
        ? (SOLVERS[String(value)] ?? String(value))
        : typeof value === 'string'
          ? (WORDS[value] ?? value)
          : number(value);
  return text + (unit && `\u00a0${unit}`);
}

export const conflictLabel = ({ key }: Conflict) => LABELS[key]?.[0] ?? key;
/** « Appuis : A pourtour encastré, B bord inférieur encastré » */
export function conflictText(conflict: Conflict): string {
  const unit = LABELS[conflict.key]?.[1];
  return `${conflictLabel(conflict)} : A ${shown(conflict.key, conflict.a, unit)}, B ${shown(conflict.key, conflict.b, unit)}`;
}

/** Why a difference is not given, short enough for a cell; the values are listed once beside the table. */
export function refusalText(conflicts: readonly Conflict[], reasons: readonly string[]): string {
  const names = [...new Set(conflicts.map(conflictLabel))].map((name) => name.toLocaleLowerCase('fr-FR'));
  if (!names.length) return reasons.join(' ; ') || 'Conditions différentes';
  return `Conditions différentes : ${names.slice(0, 3).join(', ')}${names.length > 3 ? `, et ${names.length - 3} de plus` : ''}`;
}

export type Limit = { key: string; a: number | null; b: number | null };
const LIMITS: Record<string, string> = {
  bridges: 'pont minimal',
  holes: 'ouverture minimale',
  borders: 'distance au bord',
  long_bridges: 'pont long',
};
/** Two counts of findings only compare under the same limits. */
export function rulesRefusal(limits: readonly Limit[], same: boolean): string | undefined {
  if (same) return undefined;
  const mm = (value: number | null) => (value === null ? 'non renseigné' : `${digits.format(value)}\u00a0mm`);
  if (!limits.length) return 'Règles de contrôle différentes (procédé, matière ou pose)';
  return `Seuils différents : ${limits.map((row) => `${LIMITS[row.key] ?? row.key} A ${mm(row.a)}, B ${mm(row.b)}`).join(' ; ')}`;
}
