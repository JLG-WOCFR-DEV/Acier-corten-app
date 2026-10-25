import SolidWorker from './solidWorker.ts?worker';
import { packSolidInput, packedBuffers, tiledSolidBuffers, type SolidBuffers, type SolidInput } from './tiledSolid.ts';

type Reply = { id: number; buffers?: SolidBuffers; error?: string };
let worker: InstanceType<typeof SolidWorker> | null = null;
let nextId = 0;
const waiting = new Map<number, { resolve: (buffers: SolidBuffers) => void; reject: (error: Error) => void }>();

function fail(error: Error) {
  worker?.terminate();
  worker = null;
  for (const job of waiting.values()) job.reject(error);
  waiting.clear();
}
function started() {
  if (!worker) {
    worker = new SolidWorker();
    worker.onmessage = (event: MessageEvent<Reply>) => {
      const job = waiting.get(event.data.id);
      waiting.delete(event.data.id);
      if (!job) return;
      if (event.data.buffers) job.resolve(event.data.buffers);
      else job.reject(Error(event.data.error ?? 'Construction 3D interrompue.'));
    };
    worker.onerror = (event) => {
      event.preventDefault();
      fail(Error(event.message || 'Construction 3D interrompue.'));
    };
  }
  return worker;
}

/** Tiled plate buffers built in a worker; built here when no worker can start. */
export function buildSolidBuffers(input: SolidInput): Promise<SolidBuffers> {
  let target: InstanceType<typeof SolidWorker>;
  try {
    target = started();
  } catch {
    return Promise.resolve().then(() => tiledSolidBuffers(input));
  }
  const id = nextId++,
    packed = packSolidInput(input);
  return new Promise((resolve, reject) => {
    waiting.set(id, { resolve, reject });
    target.postMessage({ id, input: packed }, packedBuffers(packed));
  });
}
