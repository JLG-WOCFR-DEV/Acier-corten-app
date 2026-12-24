/** What the window shows after a calculation. Display only: no file rewrite, no worker command. */

export const CANCELLATION_SENTENCE = 'Annulé par l\u2019utilisateur';

/** A signal acknowledgement says nothing about rollback or the final worker result. */
export function cancellationMessage(value: unknown): string {
  if (typeof value === 'object' && value !== null && 'status' in value) {
    if (value.status === 'interrupt_requested' || value.status === 'cancellation_recorded')
      return 'Annulation demandée. Attendez la fin de l’opération.';
    if (value.status === 'already_finished') return 'L’opération est déjà terminée.';
    if (value.status === 'already_requested' || value.status === 'stale_acknowledgement') return '';
  }
  return 'Annulation non confirmée. Attendez la fin de l’opération.';
}
const PROJECT_SUMMARY_REASON = 'Annulation utilisateur';

export type CalculationRef = {
  id?: string;
  execution_status?: string;
  read_error?: unknown;
  results?: unknown;
  reason?: unknown;
  data?: { execution_status?: string; reason?: unknown; results?: unknown } | null;
};

export type WindowView = { mode: string; view: string; runChoice: string };

function statusOf(run: CalculationRef | null | undefined): string | undefined {
  return run?.data?.execution_status ?? run?.execution_status;
}

/** A completed calculation with figures can stay on screen. A cancelled attempt cannot supply a stress map. */
export function hasValidView(run: CalculationRef | null | undefined): boolean {
  if (!run || run.read_error) return false;
  return statusOf(run) === 'completed' && !!run.results;
}

/**
 * One sentence for the project summary and the result file.
 * Empty and « Annulation utilisateur » are the stored forms; the result file already uses the sentence.
 * The stored files are not rewritten.
 */
export function harmonizedCancellationReason(summary: unknown, detail: unknown): string {
  const left = typeof summary === 'string' ? summary.trim() : '';
  const right = typeof detail === 'string' ? detail.trim() : '';
  const pick = right || left;
  if (pick === '' || pick === CANCELLATION_SENTENCE || pick === PROJECT_SUMMARY_REASON) return CANCELLATION_SENTENCE;
  return pick;
}

export function historyReason(run: CalculationRef | null | undefined): string {
  if (statusOf(run) !== 'cancelled') return '';
  return harmonizedCancellationReason(run?.reason, run?.data?.reason);
}

/**
 * Empty choice keeps the newest calculation that still has a map.
 * An explicit id stays, including a cancelled attempt.
 * An id from another panel keeps the first calculation of this panel.
 */
export function displayedCalculationChoice<T extends CalculationRef>(runs: readonly T[], choice: string): string {
  if (choice === 'geometry') return 'geometry';
  if (choice) {
    if (runs.some((run) => run.id === choice)) return choice;
    return runs[0]?.id ?? 'geometry';
  }
  return runs.find((run) => hasValidView(run))?.id ?? 'geometry';
}

/**
 * A new calculation with a map opens that result.
 * A new attempt without a map leaves the view and the choice as they were and shows the history.
 */
export function outcomeView(
  previous: WindowView,
  before: readonly CalculationRef[],
  after: readonly CalculationRef[],
): WindowView {
  const newest = after[0];
  const known = new Set(before.map((run) => run.id));
  const created = newest?.id && !known.has(newest.id) ? newest : null;
  if (created?.id && hasValidView(created)) return { mode: 'results', view: '3d', runChoice: created.id };
  if (created && !hasValidView(created)) return { mode: 'results', view: previous.view, runChoice: previous.runChoice };
  return previous;
}

/** Journal line for a calculate snapshot. A cancelled attempt is not a completed calculation. */
export function calculationJournal(run: CalculationRef | null | undefined): { level: 'info' | 'error'; text: string } {
  if (!run || hasValidView(run)) return { level: 'info', text: 'Calcul terminé. Résultats à examiner.' };
  if (statusOf(run) === 'cancelled') {
    return { level: 'error', text: `Calcul interrompu : ${historyReason(run)}. La vue précédente est conservée.` };
  }
  return { level: 'error', text: 'Calcul interrompu. La vue précédente est conservée.' };
}
