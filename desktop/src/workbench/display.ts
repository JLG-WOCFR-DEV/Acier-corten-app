import type { WorkerData as Data } from '../workerSession';
export const number = (v: unknown, digits = 4) =>
  typeof v === 'number' && Number.isFinite(v)
    ? new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: digits }).format(v)
    : '—';
const status: Record<string, string> = {
  completed: 'Terminé',
  failed: 'Échoué',
  cancelled: 'Annulé',
  timed_out: 'Délai dépassé',
  running: 'En cours',
  not_evaluated: 'Non évalué',
  satisfactory: 'Satisfaisant',
  insufficient: 'Insuffisant',
  not_converged: 'Non convergé',
};
export const runStatus = (run: Data) =>
  run.read_error ? 'Preuve refusée' : (status[run.execution_status] ?? run.execution_status);
export const svgImage = (svg: string, metal = '#8e5338') =>
  'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg.replaceAll('fill="black"', `fill="${metal}"`));
