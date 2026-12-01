export const calculationStages = ['mesh', 'solver', 'fields', 'reuse', 'publication'] as const;

const labels = {
  preparing: 'Préparation',
  mesh: 'Maillage',
  solver: 'Solveur',
  fields: 'Champs',
  reuse: 'Reprise du calcul enregistré',
  publication: 'Enregistrement',
} as const;

export type CalculationProgress = {
  stage: keyof typeof labels;
  started: number;
  stageStarted: number;
  level?: number;
  projectName?: string;
};

export function beginCalculation(now: number, projectName?: string): CalculationProgress {
  return { stage: 'preparing', started: now, stageStarted: now, projectName };
}

export function advanceCalculation(
  current: CalculationProgress,
  event: { stage?: unknown; level?: unknown },
  now: number,
): CalculationProgress {
  if (event.stage === 'study-level' && typeof event.level === 'number')
    return { ...current, stage: 'preparing', stageStarted: now, level: event.level };
  if (typeof event.stage !== 'string' || !Object.hasOwn(labels, event.stage) || event.stage === current.stage)
    return current;
  return { ...current, stage: event.stage as CalculationProgress['stage'], stageStarted: now };
}

export function calculationLabel(progress: CalculationProgress) {
  return [progress.projectName, progress.level ? 'Niveau ' + progress.level : null, labels[progress.stage]]
    .filter(Boolean)
    .join(' · ');
}

export function elapsedTime(milliseconds: number) {
  const seconds = Math.max(0, Math.floor(milliseconds / 1000));
  return Math.floor(seconds / 60) + ' min ' + String(seconds % 60).padStart(2, '0') + ' s';
}
