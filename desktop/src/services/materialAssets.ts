import { Context, Effect, Layer, Schema } from 'effect';
import { ApplicationServiceError } from './applicationErrors.ts';

/** Files published under public/materials by scripts/build_material_textures.py (scanned layers and HDR studio) and
 * scripts/build_site_assets.py (photographed places, people and plinth). */
export const MaterialAssetName = Schema.String.check(
  Schema.isPattern(
    /^(?:(?:millscale|flashrust|rust|patina|brushed)-(?:color\.webp|normal\.jpg|hrm\.jpg)|studio\.hdr|plinth-(?:color\.webp|normal\.jpg)|place-(?:garden|terrace|courtyard)\.(?:webp|hdr)|figure-(?:standing|seated)(?:\.bin|-color\.webp|-normal\.jpg))$/,
  ),
);
const MAX_BYTES = 4.5 * 1024 * 1024;
export type MaterialAssetDriver = {
  read: (path: string, signal: AbortSignal) => Promise<{ status: number; body: ArrayBuffer }>;
};
type Service = { read: (name: string) => Effect.Effect<ArrayBuffer, ApplicationServiceError> };
export class MaterialAssets extends Context.Service<MaterialAssets, Service>()('acier/MaterialAssets') {}
const failure = (code: string) =>
  new ApplicationServiceError({
    operation: 'material_asset',
    code,
    message: 'Texture photographique indisponible. Le rendu calculé est conservé.',
  });
export function materialAssetsLayer(driver: MaterialAssetDriver, base: string) {
  return Layer.succeed(MaterialAssets, {
    read: (name) =>
      Effect.gen(function* () {
        const file = yield* Schema.decodeUnknownEffect(MaterialAssetName)(name).pipe(
          Effect.mapError(() => failure('resource_contract')),
        );
        const reply = yield* Effect.tryPromise({
          try: (signal) => driver.read(`${base}materials/${file}`, signal),
          catch: () => failure('resource_unavailable'),
        });
        if (reply.status < 200 || reply.status >= 300) return yield* Effect.fail(failure('resource_unavailable'));
        if (reply.body.byteLength > MAX_BYTES) return yield* Effect.fail(failure('resource_contract'));
        return reply.body;
      }),
  });
}
export function createMaterialAssets(driver: MaterialAssetDriver, base: string) {
  const layer = materialAssetsLayer(driver, base);
  return (name: string) =>
    Effect.runPromise(Effect.flatMap(MaterialAssets, (service) => service.read(name)).pipe(Effect.provide(layer)));
}
/** Reads one bundled material file from the app's own origin. */
export const readMaterialAsset = createMaterialAssets(
  {
    read: async (path, signal) => {
      const reply = await fetch(path, { signal });
      return { status: reply.status, body: await reply.arrayBuffer() };
    },
  },
  (import.meta as { env?: { BASE_URL?: string } }).env?.BASE_URL ?? '/',
);
