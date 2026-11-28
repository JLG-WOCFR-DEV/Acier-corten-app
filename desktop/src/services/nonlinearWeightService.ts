import { Effect } from 'effect';
import { decodeRitzResource, type NonlinearResult, type NonlinearSettings } from '../nonlinearWeight.ts';
import type { WeightModel } from '../selfWeight.ts';
import { readCalculationResource } from './selfWeightResources.ts';

/** Aborting terminates the CPU worker as well as the resource request. No remote solver. */
export function runNonlinearWeight(
  model: WeightModel,
  panel: number,
  settings: NonlinearSettings,
  onProgress: (stage: string, load: number) => void,
  signal: AbortSignal,
): Promise<NonlinearResult> {
  return Effect.runPromise(
    Effect.tryPromise({
      try: async (scope) => {
        const response = await readCalculationResource(
          `/browser-nonlinear/${model.motif_id}-${panel + 1}-${settings.support}.json`,
          scope,
        );
        if (response.status < 200 || response.status >= 300)
          throw Error('Données non linéaires indisponibles. Réessayez.');
        const basis = decodeRitzResource(JSON.parse(response.body), model, panel, settings.support);
        if (scope.aborted) throw Error('Calcul annulé.');
        return new Promise<NonlinearResult>((resolve, reject) => {
          const worker = new Worker(new URL('../nonlinearWeight.worker.ts', import.meta.url), { type: 'module' });
          const cleanup = () => {
            worker.terminate();
            scope.removeEventListener('abort', abort);
            clearTimeout(timer);
          };
          const abort = () => {
            cleanup();
            reject(Error('Calcul annulé.'));
          };
          const timer = setTimeout(() => {
            cleanup();
            reject(Error('Calcul trop long sur cet appareil. Essayez le mode linéaire ou un autre réglage.'));
          }, 180000);
          scope.addEventListener('abort', abort, { once: true });
          worker.onerror = () => {
            cleanup();
            reject(Error('Le calcul non linéaire n’a pas abouti sur cet appareil.'));
          };
          worker.onmessage = (event: MessageEvent) => {
            if (event.data.type === 'progress') onProgress(event.data.stage, event.data.load);
            else if (event.data.type === 'result') {
              cleanup();
              resolve(event.data.result as NonlinearResult);
            } else {
              cleanup();
              reject(Error(event.data.message || 'Calcul interrompu.'));
            }
          };
          worker.postMessage({ model, panel, settings, basis });
        });
      },
      catch: (error) => (error instanceof Error ? error : Error('Calcul non linéaire indisponible.')),
    }),
    { signal },
  );
}
