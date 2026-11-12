import type { WorkerData, WorkerTransport } from '../workerSession.ts';
import { WorkerContractError } from './workerErrors.ts';

export type MotifGapsRequest = { path: string; source_sha256: string; motif: 'metal' | 'cut'; reach: number };

/** The latest request wins; a table measured on another source than the one being placed is refused. */
export function createMotifGapsSession(
  transport: WorkerTransport,
  receive: (value: WorkerData | null, error: unknown, request: MotifGapsRequest) => void,
) {
  let alive = true,
    generation = 0,
    running = 0;
  transport.mount?.();
  return {
    request(request: MotifGapsRequest) {
      if (!alive) return;
      const mine = ++generation;
      running++;
      void transport
        .request({ operation: 'motif_gaps', path: request.path, motif: request.motif, reach: request.reach })
        .then((value) => {
          if (!alive || mine !== generation) return;
          if (value.source_sha256 !== request.source_sha256 || (value.motif ?? request.motif) !== request.motif)
            throw new WorkerContractError({
              operation: 'motif_gaps',
              message: 'Le projet a changé. Fermez et rouvrez le placement.',
            });
          receive(value, undefined, request);
        })
        .catch((error) => {
          if (alive && mine === generation) receive(null, error, request);
        })
        .finally(() => {
          running--;
        });
    },
    /** Forget what is in flight: its answer will not be delivered. */
    supersede() {
      generation++;
    },
    dispose() {
      alive = false;
      generation++;
      // Only this session's own read is cancelled, and only if one is still running.
      if (running) void transport.cancel().catch((error) => transport.reportCleanup?.(error));
      transport.dispose?.();
    },
  };
}
