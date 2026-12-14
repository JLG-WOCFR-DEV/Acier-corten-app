export type HandlingClass = 'one_person' | 'two_people' | 'lifting_required';

export const THICKNESS_PRESETS: ReadonlyArray<{ id: string; label: string; values: readonly number[] }> = [
  { id: '4-5', label: '4 et 5 mm (banc brise-vue)', values: [4, 5] },
  { id: '3-4-5', label: '3, 4 et 5 mm', values: [3, 4, 5] },
];

export const HANDLING_LABELS: Record<HandlingClass, string> = {
  one_person: '1 personne',
  two_people: '2 personnes',
  lifting_required: 'Levage requis',
};

export const STIFFENER_STATUS_LABELS: Record<string, string> = {
  verified: 'Traverse vérifiée',
  insufficient: 'Traverse insuffisante (non comptée)',
  unverified: 'Traverse sans section (non comptée)',
};

export function formatMm(value: number | null | undefined, digits = 2): string {
  if (value == null || !Number.isFinite(value)) return 'Non borné';
  return `${new Intl.NumberFormat('fr-FR', { maximumFractionDigits: digits }).format(value)} mm`;
}

export function formatMpa(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return 'Non borné';
  return `${new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 }).format(value)} MPa`;
}

export function formatReduction(percent: number | null | undefined): string {
  if (percent == null || !Number.isFinite(percent)) return '—';
  const sign = percent > 0 ? '−' : '+';
  return `${sign}${new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 }).format(Math.abs(percent))} %`;
}

export function formatYieldPercent(ratio: number | null | undefined): string {
  if (ratio == null || !Number.isFinite(ratio)) return 'Re non renseignée';
  return `${new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 0 }).format(ratio * 100)} % Re`;
}

export function methodBadge(row: {
  method: string;
  fea_covered: boolean;
  fea_match: { current: boolean; solver: string } | null;
}): string {
  if (row.fea_match?.current) return `Estimation rapide + EF courant (${row.fea_match.solver})`;
  if (row.fea_match) return `Estimation rapide + EF périmé (${row.fea_match.solver})`;
  return row.fea_covered ? 'Estimation rapide (EF possible)' : 'Estimation rapide seule (hors EF)';
}
