import type { WorkerData, WorkerTransport } from '../workerSession.ts';

/**
 * Reads the saved drawings of the projects about to show, one after the other: the worker keeps a single
 * waiting read, and a newer one would replace it. Nothing is calculated.
 */
export function createProjectDrawingReader(
  transport: WorkerTransport,
  receive: (path: string, value: WorkerData | null) => void,
) {
  let alive = true,
    reading = false;
  const waiting: string[] = [];
  transport.mount?.();
  function next() {
    if (!alive || reading) return;
    const path = waiting.shift();
    if (path === undefined) return;
    reading = true;
    void transport
      .request({ operation: 'project_drawing', path })
      .then(
        (value) => alive && receive(path, value),
        () => alive && receive(path, null),
      )
      .finally(() => {
        reading = false;
        next();
      });
  }
  return {
    request(path: string) {
      if (!alive || waiting.includes(path)) return;
      waiting.push(path);
      next();
    },
    dispose() {
      alive = false;
      waiting.length = 0;
      if (reading) void transport.cancel().catch((error) => transport.reportCleanup?.(error));
      transport.dispose?.();
    },
  };
}
