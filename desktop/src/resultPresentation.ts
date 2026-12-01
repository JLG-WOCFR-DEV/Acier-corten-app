/** One presentation for the selected calculation. No theme, no worker, no new qualification. */

import { numericalVerdict } from './numericalVerdict.ts';
import { summarizeRun } from './resultSummary.ts';

type CalculationRun = NonNullable<Parameters<typeof summarizeRun>[0]> & {
  solver?: string;
  study?: boolean;
  numerical_status?: string;
  data?: {
    numerical_status?: string;
    case?: { thickness_mm?: number; loads?: { gravity_m_s2?: number[] } };
    convergence?: unknown[];
    runs?: unknown[];
    tolerances?: { convergence?: number };
    case_mesh_levels?: unknown;
  } | null;
};

export type ExecutionClass =
  | 'terminée'
  | 'annulée'
  | 'échouée'
  | 'délai dépassé'
  | 'en cours'
  | 'incomplète'
  | 'illisible';
export type NumericalClass = 'isolé' | 'convergée' | 'non convergée' | 'preuves incomplètes' | 'non évaluée';
export type MaterialLimit = 'absente' | 'renseignée' | 'non lue';

export type ResultPresentation = ReturnType<typeof summarizeRun> & {
  calculationId: string | null;
  solver: string | null;
  caseThicknessMm: number | null;
  freshness: 'courante' | 'ancienne';
  execution: ExecutionClass;
  numerical: string;
  numericalClass: NumericalClass;
  qualification: 'Non évaluée';
  materialLimit: MaterialLimit;
  modelStatus: string | null;
};

function caseThicknessMm(run: CalculationRun | null | undefined): number | null {
  if (!run || run.read_error) return null;
  const value = run.data?.case?.thickness_mm;
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : null;
}

function executionClass(run: CalculationRun | null | undefined, usable: boolean): ExecutionClass {
  if (!run) return 'incomplète';
  if (run.read_error) return 'illisible';
  if (run.execution_status === 'cancelled') return 'annulée';
  if (run.execution_status === 'failed') return 'échouée';
  if (run.execution_status === 'timed_out') return 'délai dépassé';
  if (run.execution_status === 'running') return 'en cours';
  if (run.execution_status === 'completed' && usable) return 'terminée';
  return 'incomplète';
}

function numericalClass(convergence: string, usable: boolean): NumericalClass {
  if (!usable) return 'non évaluée';
  if (convergence === 'Non étudiée · calcul isolé') return 'isolé';
  if (convergence === 'Critères de déplacement satisfaits') return 'convergée';
  if (convergence === 'Non convergée' || convergence === 'Critères non satisfaits') return 'non convergée';
  if (convergence === 'Preuves incomplètes') return 'preuves incomplètes';
  return 'non évaluée';
}

function modelOf(
  run: CalculationRun | null | undefined,
  usable: boolean,
): { status: string | null; limit: MaterialLimit } {
  if (!usable || !run?.results) return { status: null, limit: 'non lue' };
  const assessment = (run.results as { model_assessment?: { status?: unknown; yield?: { strength_MPa?: unknown } } })
    .model_assessment;
  const status = typeof assessment?.status === 'string' ? assessment.status : null;
  const strength = assessment?.yield?.strength_MPa;
  return { status, limit: typeof strength === 'number' && Number.isFinite(strength) ? 'renseignée' : 'absente' };
}

/** Figures, states and identity come from this run alone. */
export function presentCalculation(run: CalculationRun | null | undefined, unsaved = false): ResultPresentation {
  const figures = summarizeRun(run, unsaved);
  const verdict = numericalVerdict(run);
  const model = modelOf(run, figures.usable);
  return {
    ...figures,
    calculationId: figures.id,
    solver: run?.solver ?? null,
    caseThicknessMm: caseThicknessMm(run),
    freshness: figures.current ? 'courante' : 'ancienne',
    execution: executionClass(run, figures.usable),
    numerical: verdict.convergence,
    numericalClass: numericalClass(verdict.convergence, figures.usable),
    qualification: 'Non évaluée',
    materialLimit: model.limit,
    modelStatus: model.status,
  };
}

/** A named calculation is returned only when that id belongs to the panel. */
export function selectedCalculation<T extends { id?: string; panel?: number }>(
  runs: readonly T[],
  panel: number,
  choice: string,
): T | null {
  const onPanel = runs.filter((run) => run.panel === panel);
  if (choice === 'geometry') return null;
  if (choice) return onPanel.find((run) => run.id === choice) ?? null;
  return onPanel[0] ?? null;
}

export function figuresForChoice<T extends CalculationRun>(
  runs: readonly T[],
  panel: number,
  choice: string,
  unsaved = false,
): ResultPresentation {
  return presentCalculation(selectedCalculation(runs, panel, choice), unsaved);
}

/** Geometry stays with the calculation that produced it. */
export function pairedGeometry<T extends { calculationId: string | null }>(
  presentation: Pick<ResultPresentation, 'calculationId'>,
  geometry: T | null | undefined,
): T | null {
  if (!geometry || !presentation.calculationId || geometry.calculationId !== presentation.calculationId) return null;
  return geometry;
}
