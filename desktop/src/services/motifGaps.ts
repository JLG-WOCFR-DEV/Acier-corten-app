import type { WorkerData, WorkerTransport } from '../workerSession.ts';
import { WorkerContractError } from './workerErrors.ts';

export type MotifGapsRequest = { path: string; source_sha256: string; motif: 'metal' | 'cut'; reach: number };

/** The latest request per role wins; switching roles must not discard a reusable table. */
export function createMotifGapsSession(
  transport: WorkerTransport,
  receive: (value: WorkerData | null, error: unknown, request: MotifGapsRequest) => void,
) {
  let alive = true,
    generation = 0,
    running = 0;
  const latest = new Map<MotifGapsRequest['motif'], number>();
  transport.mount?.();
  return {
    request(request: MotifGapsRequest) {
      if (!alive) return;
      const mine = ++generation;
      latest.set(request.motif, mine);
      running++;
      void transport
        .request({ operation: 'motif_gaps', path: request.path, motif: request.motif, reach: request.reach })
        .then((value) => {
          if (!alive || latest.get(request.motif) !== mine) return;
          if (value.source_sha256 !== request.source_sha256 || (value.motif ?? request.motif) !== request.motif)
            throw new WorkerContractError({
              operation: 'motif_gaps',
              message: 'Le projet a changé. Fermez et rouvrez le placement.',
            });
          receive(value, undefined, request);
        })
        .catch((error) => {
          if (alive && latest.get(request.motif) === mine) receive(null, error, request);
        })
        .finally(() => {
          running--;
        });
    },
    /** Forget what is in flight: its answer will not be delivered. */
    supersede() {
      latest.clear();
    },
    dispose() {
      alive = false;
      latest.clear();
      // Only this session's own read is cancelled, and only if one is still running.
      if (running) void transport.cancel().catch((error) => transport.reportCleanup?.(error));
      transport.dispose?.();
    },
  };
}
