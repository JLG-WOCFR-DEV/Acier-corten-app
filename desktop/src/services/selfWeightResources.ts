import { Effect } from 'effect';
import type { Motif } from '../motifCatalog';
import { decodeWeightModel } from '../selfWeight.ts';
import { ApplicationServiceError } from './applicationErrors.ts';

type Driver = (path: string, signal: AbortSignal) => Promise<{ status: number; body: string }>;
const failure = (contract = false) =>
  new ApplicationServiceError({
    operation: 'self_weight_resource',
    code: contract ? 'resource_contract' : 'resource_unavailable',
    message: contract ? 'Modèle de poids propre incompatible avec ce motif.' : 'Modèle 3D indisponible. Réessayez.',
  });

/** One bounded, abortable read; no native worker, upload or solver credentials in the browser. */
export function createWeightResources(read: Driver) {
  return (motif: Motif, signal?: AbortSignal) =>
    Effect.runPromise(
      Effect.gen(function* () {
        if (!/^[a-z][a-z0-9-]*$/.test(motif.id)) return yield* Effect.fail(failure(true));
        const response = yield* Effect.tryPromise({
          try: (scope) => read(`/browser-mechanics/${motif.id}.json`, scope),
          catch: () => failure(),
        });
        if (response.status < 200 || response.status >= 300) return yield* Effect.fail(failure());
        return yield* Effect.tryPromise({
          try: async () => {
            const model = decodeWeightModel(JSON.parse(response.body), motif);
            const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(response.body));
            return {
              ...model,
              resourceSha256: Array.from(new Uint8Array(hash), (v) => v.toString(16).padStart(2, '0')).join(''),
            };
          },
          catch: () => failure(true),
        });
      }),
      { signal },
    );
}
export const loadWeightModel = createWeightResources(async (path, signal) => {
  return readCalculationResource(path, signal);
});

/** Published assets use gzip at rest to stay within hosting's expanded bundle limit.
 * Some hosts decode Content-Encoding themselves; inspect magic bytes to avoid
 * decompressing twice. The plain fallback serves the original JSON in local dev.
 */
export async function readCalculationResource(path: string, signal: AbortSignal) {
  let response = await fetch(path + '.gz', { signal });
  if (response.status === 404 || response.headers.get('content-type')?.includes('text/html'))
    response = await fetch(path, { signal });
  return { status: response.status, body: await decodeCalculationBytes(await response.arrayBuffer()) };
}
export async function decodeCalculationBytes(bytes: ArrayBuffer): Promise<string> {
  const data = new Uint8Array(bytes);
  if (data[0] === 0x1f && data[1] === 0x8b) {
    const stream = new ReadableStream<BufferSource>({
      start(controller) {
        controller.enqueue(data);
        controller.close();
      },
    });
    return new Response(stream.pipeThrough(new DecompressionStream('gzip'))).text();
  }
  return new TextDecoder().decode(data);
}
