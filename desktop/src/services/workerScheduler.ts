import type { WorkerDriver } from './workerService.ts';
import { WorkerBusinessError, WorkerTransportError } from './workerErrors.ts';
import { TRANSIENT_READS } from './transientReads.ts';

/** One physical request, one user action waiting, one latest preview waiting. */
export function createScheduledWorkerDriver(driver: WorkerDriver): WorkerDriver {
  type Task = {
    payload: Parameters<WorkerDriver['request']>[0];
    owner?: symbol;
    signal?: AbortSignal;
    resolve: (value: unknown) => void;
    reject: (error: unknown) => void;
    stop: () => void;
  };
  let active: Task | null = null,
    action: Task | null = null,
    preview: Task | null = null;
  const cancelled = (task: Task) =>
    new WorkerBusinessError({
      operation: String(task.payload.operation),
      code: 'cancelled',
      message: 'Opération annulée avant démarrage.',
    });
  function drop(task: Task) {
    if (action === task) action = null;
    if (preview === task) preview = null;
    task.stop();
    task.reject(cancelled(task));
  }
  function pump() {
    if (active) return;
    const task = action ?? preview;
    if (!task) return;
    if (action === task) action = null;
    if (preview === task) preview = null;
    task.stop();
    if (task.signal?.aborted) {
      task.reject(cancelled(task));
      pump();
      return;
    }
    active = task;
    // Fibers can be interrupted, but this promise still owns the physical slot.
    let running: Promise<unknown>;
    try {
      running = driver.request(task.payload, task.owner, task.signal);
    } catch (error) {
      running = Promise.reject(error);
    }
    void running.then(task.resolve, task.reject).finally(() => {
      if (active === task) active = null;
      pump();
    });
  }
  function captureCancellation(owner?: symbol) {
    const captured = [action, preview].filter((task): task is Task => !!task && task.owner === owner);
    const running = active?.owner === owner ? active : null;
    const cancelRunning = driver.captureCancellation?.(owner) ?? (() => driver.cancel(owner));
    return async () => {
      let removed = false;
      for (const task of captured)
        if (action === task || preview === task) {
          removed = true;
          drop(task);
        }
      if (!running || active !== running) return { status: removed ? 'cancellation_recorded' : 'already_finished' };
      return cancelRunning();
    };
  }
  return {
    request(payload, owner, signal) {
      return new Promise((resolve, reject) => {
        const abort = () => {
          if (active !== task) drop(task);
        };
        const task: Task = {
          payload,
          owner,
          signal,
          resolve,
          reject,
          stop: () => signal?.removeEventListener('abort', abort),
        };
        if (signal?.aborted) {
          reject(cancelled(task));
          return;
        }
        if (TRANSIENT_READS.has(String(payload.operation))) {
          if (preview) drop(preview);
          preview = task;
        } else {
          if (action) {
            reject(
              new WorkerTransportError({
                operation: String(payload.operation),
                code: 'worker_busy',
                message: 'Une action attend déjà. Patientez.',
              }),
            );
            return;
          }
          action = task;
        }
        signal?.addEventListener('abort', abort, { once: true });
        pump();
      });
    },
    captureCancellation,
    cancel: (owner) => captureCancellation(owner)(),
    listen: (receive, owner) => driver.listen(receive, owner),
  };
}
