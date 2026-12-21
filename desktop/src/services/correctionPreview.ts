import type { WorkerData, WorkerTransport } from '../workerSession.ts';
import { WorkerContractError } from './workerErrors.ts';

export type PreviewRequest = {
  revision: string;
  identity: string;
  payload: WorkerData;
};
const exactJson = (value: unknown): string =>
  JSON.stringify(value, (_key, input) =>
    input && typeof input === 'object' && !Array.isArray(input)
      ? Object.fromEntries(
          Object.keys(input)
            .sort()
            .map((key) => [key, input[key]]),
        )
      : input,
  );
/** Exact, mount-local cache; latest gesture wins even while another read runs. */
export function createCorrectionPreviewSession(
  transport: WorkerTransport,
  receive: (value: WorkerData | null, error: unknown | undefined, request: PreviewRequest) => void,
) {
  let alive = true,
    generation = 0,
    paused = false;
  let active: { generation: number; request: PreviewRequest } | null = null;
  let pending: { generation: number; request: PreviewRequest } | null = null;
  const cache = new Map<string, WorkerData>();
  const key = (request: PreviewRequest) => exactJson([request.identity, request.revision, request.payload]);
  transport.mount?.();
  function pump() {
    if (!alive || paused || active || !pending) return;
    const task = pending;
    pending = null;
    active = task;
    const identity = key(task.request),
      cached = cache.get(identity);
    void (cached ? Promise.resolve(structuredClone(cached)) : transport.request(task.request.payload))
      .then((value) => {
        if (!alive || task.generation !== generation) return;
        if (
          value.base_revision !== task.request.revision ||
          value.panel !== task.request.payload.panel ||
          value.operation !== task.request.payload.correction ||
          exactJson(value.parameters) !== exactJson(task.request.payload.parameters) ||
          exactJson(value.preserved_zones ?? []) !== exactJson(task.request.payload.preserved_zones ?? [])
        )
          throw new WorkerContractError({
            operation: 'preview_correction',
            message: 'Le dessin a changé. Rouvrez son aperçu.',
          });
        cache.delete(identity);
        cache.set(identity, structuredClone(value));
        if (cache.size > 8) cache.delete(cache.keys().next().value!);
        receive(value, undefined, task.request);
      })
      .catch((error) => {
        if (alive && task.generation === generation) receive(null, error, task.request);
      })
      .finally(() => {
        if (active === task) active = null;
        pump();
      });
  }
  function invalidate() {
    generation++;
    pending = null;
    cache.clear();
    if (active) void transport.cancel().catch((error) => transport.reportCleanup?.(error));
  }
  return {
    supersede() {
      generation++;
      pending = null;
    },
    request(request: PreviewRequest) {
      if (!alive) return;
      const next = { generation: ++generation, request: structuredClone(request) };
      if (!paused && active && key(active.request) === key(next.request)) {
        active.generation = next.generation;
        pending = null;
        return;
      }
      pending = next;
      pump();
    },
    pause(value: boolean) {
      if (value && !paused) {
        generation++;
        const latest = pending ?? active;
        if (latest) pending = { generation, request: latest.request };
      }
      paused = value;
      // An action can change the project or supplier profile without changing
      // revision. Never reuse a preview cached before that action.
      if (value) cache.clear();
      pump();
    },
    invalidate,
    dispose() {
      invalidate();
      alive = false;
      transport.dispose?.();
    },
  };
}
