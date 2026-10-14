import type { WorkerData, WorkerTransport } from '../workerSession.ts';
import { WorkerContractError } from './workerErrors.ts';

export const IMPORT_PREVIEW_CACHE_BYTES = 8 * 1024 * 1024;
export type ImportPreviewRequest = { identity: string; payload: WorkerData };
export const exactPreviewJson = (v: unknown): string =>
  JSON.stringify(v, (_k, item) =>
    item && typeof item === 'object' && !Array.isArray(item)
      ? Object.fromEntries(
          Object.keys(item)
            .sort()
            .map((k) => [k, item[k]]),
        )
      : item,
  );

/** One running request, one latest pending, exact context and a bounded mount-local cache. */
export function createImportPreviewSession(
  transport: WorkerTransport,
  receive: (value: WorkerData | null, error: unknown, request: ImportPreviewRequest) => void,
) {
  let alive = true,
    generation = 0,
    paused = false,
    bytes = 0;
  type Task = { generation: number; request: ImportPreviewRequest };
  let active: Task | null = null,
    pending: Task | null = null;
  const cache = new Map<string, { value: WorkerData; bytes: number }>();
  const key = (r: ImportPreviewRequest) => exactPreviewJson(r);
  const clear = () => {
    cache.clear();
    bytes = 0;
  };
  transport.mount?.();
  function pump() {
    if (!alive || paused || active || !pending) return;
    const task = pending;
    pending = null;
    active = task;
    const identity = key(task.request),
      cached = cache.get(identity);
    void (cached ? Promise.resolve(structuredClone(cached.value)) : transport.request(task.request.payload))
      .then((value) => {
        if (!alive || task.generation !== generation) return;
        const p = task.request.payload;
        if (
          value.path !== p.path ||
          value.updated_utc !== p.expected_updated_utc ||
          value.source_sha256 !== p.expected_source_sha256 ||
          value.base_revision !== p.expected_revision ||
          value.panel !== p.panel ||
          exactPreviewJson(value.settings) !== exactPreviewJson(p.settings) ||
          exactPreviewJson(value.raster) !== exactPreviewJson(p.raster)
        )
          throw new WorkerContractError({
            operation: 'preview_import',
            message: 'Le projet a changé. Actualisez la comparaison.',
          });
        if (cached) {
          cache.delete(identity);
          bytes -= cached.bytes;
        }
        const size =
          new TextEncoder().encode(JSON.stringify(value)).byteLength + new TextEncoder().encode(identity).byteLength;
        if (size <= 2 * 1024 * 1024) {
          cache.set(identity, { value: structuredClone(value), bytes: size });
          bytes += size;
        }
        while (cache.size > 8 || bytes > IMPORT_PREVIEW_CACHE_BYTES) {
          const oldest = cache.keys().next().value!;
          bytes -= cache.get(oldest)!.bytes;
          cache.delete(oldest);
        }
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
    clear();
    if (active) void transport.cancel().catch((e) => transport.reportCleanup?.(e));
  }
  return {
    request(request: ImportPreviewRequest) {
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
    supersede() {
      generation++;
      pending = null;
    },
    pause(value: boolean) {
      if (value && !paused) {
        generation++;
        const latest = pending ?? active;
        if (latest) pending = { generation, request: latest.request };
        clear();
      }
      paused = value;
      pump();
    },
    invalidate,
    inspect() {
      return { entries: cache.size, bytes, pending: !!pending, running: !!active };
    },
    dispose() {
      invalidate();
      alive = false;
      transport.dispose?.();
    },
  };
}
