/** The three situations a panel goes through, with what really holds it and what can be calculated. */
import { STANDARD_GRAVITY } from './resultSummary.ts';
import { SITE_SUPPORTS, type Site, type SiteSupports } from './siteForm.ts';

export type Edge = 'top' | 'bottom' | 'left' | 'right';
export type Loads = { pressure_MPa: number; gravity_m_s2: number[]; application?: string; cycles?: number | null };
type Mechanics = { support: string; loads: Loads };

/** Two cases the solver can take as they are. Their weight is the only load. */
export const CALCULABLE_CASES = [
  {
    id: 'handling',
    title: 'Manutention à plat',
    support: 'simply_supported_perimeter',
    gravity: [0, 0, -STANDARD_GRAVITY],
    edges: ['top', 'bottom', 'left', 'right'] as Edge[],
    clamped: false,
    held: 'Posée sur tout son pourtour ; les bords peuvent tourner.',
    weight: 'Poids perpendiculaire à la tôle (−Z).',
  },
  {
    id: 'standing',
    title: 'Dressée sur son bord inférieur',
    support: 'clamped_bottom',
    gravity: [0, -STANDARD_GRAVITY, 0],
    edges: ['bottom'] as Edge[],
    clamped: true,
    held: 'Bord inférieur encastré ; les trois autres bords sont libres.',
    weight: 'Poids dans le plan de la tôle, vers le bas (−Y).',
  },
] as const;
export type CalculableCase = (typeof CALCULABLE_CASES)[number];

export const caseLoads = (item: CalculableCase): Loads => ({
  pressure_MPa: 0,
  gravity_m_s2: [...item.gravity],
  application: 'single_static',
  cycles: null,
});

/** The calculable case now entered, or null for any other support or load. */
export function enteredCase({ support, loads }: Mechanics): CalculableCase | null {
  return (
    CALCULABLE_CASES.find(
      (item) =>
        item.support === support &&
        loads.pressure_MPa === 0 &&
        item.gravity.every((g, axis) => Math.abs(g - loads.gravity_m_s2[axis]) < 1e-6),
    ) ?? null
  );
}

type CaseRun = {
  id?: string;
  current?: boolean;
  read_error?: string | null;
  execution_status?: string;
  results?: unknown;
  data?: { case?: Mechanics } | null;
};
/** Newest completed run of each calculable case that still matches the drawing. */
export function completedCases(runs: readonly CaseRun[]): Partial<Record<CalculableCase['id'], string>> {
  const found: Partial<Record<CalculableCase['id'], string>> = {};
  for (const run of runs) {
    if (!run.current || run.read_error || run.execution_status !== 'completed' || !run.results) continue;
    const item = run.data?.case?.loads && enteredCase(run.data.case);
    if (item && run.id) found[item.id] ??= run.id;
  }
  return found;
}

const SITE_EDGES: Record<SiteSupports, Edge[]> = {
  two_posts: ['left', 'right'],
  posts_with_brackets: ['left', 'right'],
  top_bottom_rails: ['top', 'bottom'],
  four_edges: ['top', 'bottom', 'left', 'right'],
  ground_stakes: ['bottom'],
};

export type SiteCase = {
  edges: Edge[];
  /** Only a planted panel is held like a clamped edge; rails and posts let the sheet turn. */
  clamped: boolean;
  held: string;
  /** Wind of the declared site, or the provisional one, and never a figure drawn from the openings alone. */
  windKnM2: number;
  windDeclared: boolean;
  /** Beam estimate of the last analysis for these supports; null before an analysis or once the site changed. */
  estimate: { deflectionMm: number; limitMm: number | null; yieldRatio: number | null; designKnM2: number } | null;
};

const finite = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);

export function siteCase(site: Site, declared: boolean, metrics: unknown): SiteCase {
  const flat = (metrics as { flatness?: Record<string, unknown> } | null | undefined)?.flatness;
  const supports = flat?.supports as Record<string, Record<string, unknown>> | undefined;
  const row = supports?.[String(flat?.governing_support)];
  const same = flat?.site_supports === site.supports && flat?.wind_pressure_kN_m2 === site.wind_pressure_kN_m2;
  return {
    edges: SITE_EDGES[site.supports],
    clamped: site.supports === 'ground_stakes',
    held: SITE_SUPPORTS.find(([value]) => value === site.supports)![1],
    windKnM2: site.wind_pressure_kN_m2,
    windDeclared: declared && !!site.source.trim(),
    estimate:
      same && row && finite(row.deflection_mm) && finite(flat?.design_pressure_kN_m2)
        ? {
            deflectionMm: row.deflection_mm,
            limitMm: finite(row.deflection_limit_mm) ? row.deflection_limit_mm : null,
            yieldRatio: finite(row.yield_ratio) ? row.yield_ratio : null,
            designKnM2: flat.design_pressure_kN_m2,
          }
        : null,
  };
}
