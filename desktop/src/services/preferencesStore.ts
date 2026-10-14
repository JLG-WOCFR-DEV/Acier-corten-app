import { Context, Effect, Layer, Schema } from 'effect';
import { recordDebug } from '../debugLog.ts';
import { ApplicationServiceError } from './applicationErrors.ts';

export type PreferencesDriver = {
  get: (key: string) => unknown;
  set: (key: string, value: string) => unknown;
  remove: (key: string) => unknown;
  matchesArea: (area: unknown) => unknown;
};
type Failure = ApplicationServiceError;
type Service = {
  get: (key: string) => Effect.Effect<string | null, Failure>;
  set: (key: string, value: string) => Effect.Effect<void, Failure>;
  remove: (key: string) => Effect.Effect<void, Failure>;
  matchesArea: (area: unknown) => Effect.Effect<boolean, Failure>;
};
export class PreferencesService extends Context.Service<PreferencesService, Service>()('acier/PreferencesService') {}
const keySchema = Schema.String.check(Schema.makeFilter((value) => value.length > 0));
function error(cause: unknown, operation: string) {
  if (cause instanceof ApplicationServiceError) return cause;
  const quota = typeof cause === 'object' && cause !== null && 'name' in cause && cause.name === 'QuotaExceededError';
  return new ApplicationServiceError({
    operation,
    code: quota ? 'storage_quota' : 'storage_unavailable',
    message: quota
      ? 'Espace local insuffisant. Votre saisie reste affichée.'
      : 'Stockage local inaccessible. Votre saisie reste affichée.',
  });
}
const contract = (operation: string) =>
  new ApplicationServiceError({
    operation,
    code: 'storage_contract',
    message: 'Réponse du stockage local non reconnue. Vérifiez la copie avant de réessayer.',
  });
function decode<S extends Schema.ConstraintDecoder<unknown>>(schema: S, input: unknown, operation: string): S['Type'] {
  try {
    return Schema.decodeUnknownSync(schema)(input);
  } catch {
    throw contract(operation);
  }
}
export function preferencesLayer(driver: PreferencesDriver) {
  return Layer.succeed(PreferencesService, {
    get: (key) =>
      Effect.try({
        try: () =>
          decode(Schema.NullOr(Schema.String), driver.get(decode(keySchema, key, 'storage_read')), 'storage_read'),
        catch: (cause) => error(cause, 'storage_read'),
      }),
    set: (key, value) =>
      Effect.try({
        try: () => {
          decode(
            Schema.Undefined,
            driver.set(decode(keySchema, key, 'storage_write'), decode(Schema.String, value, 'storage_write')),
            'storage_write',
          );
        },
        catch: (cause) => error(cause, 'storage_write'),
      }),
    remove: (key) =>
      Effect.try({
        try: () => {
          decode(Schema.Undefined, driver.remove(decode(keySchema, key, 'storage_remove')), 'storage_remove');
        },
        catch: (cause) => error(cause, 'storage_remove'),
      }),
    // StorageEvent.storageArea is an opaque browser capability, not JSON data.
    matchesArea: (area) =>
      Effect.try({
        try: () => decode(Schema.Boolean, driver.matchesArea(area), 'storage_event'),
        catch: (cause) => error(cause, 'storage_event'),
      }),
  });
}

/** Synchronous UI facade; every I/O still runs through the injectable Effect layer. */
export function createPreferencesStore(driver: PreferencesDriver, report: (error: unknown) => void = () => {}) {
  const layer = preferencesLayer(driver);
  function run<A>(program: Effect.Effect<A, Failure, PreferencesService>) {
    try {
      return Effect.runSync(program.pipe(Effect.provide(layer)));
    } catch (cause) {
      report(cause);
      throw cause;
    }
  }
  return {
    getItem: (key: string) => run(Effect.flatMap(PreferencesService, (service) => service.get(key))),
    setItem: (key: string, value: string) =>
      run(Effect.flatMap(PreferencesService, (service) => service.set(key, value))),
    removeItem: (key: string) => run(Effect.flatMap(PreferencesService, (service) => service.remove(key))),
    matchesArea: (area: unknown) => run(Effect.flatMap(PreferencesService, (service) => service.matchesArea(area))),
  };
}
// Access the browser capability lazily: unavailable/private storage must be a
// typed failure at the boundary, never an exception while importing a module.
export const preferencesStorage = createPreferencesStore(
  {
    get: (key) => globalThis.localStorage.getItem(key),
    set: (key, value) => globalThis.localStorage.setItem(key, value),
    remove: (key) => globalThis.localStorage.removeItem(key),
    matchesArea: (area) => area === globalThis.localStorage,
  },
  () => recordDebug('error', 'Stockage local non confirmé.'),
);

export function readOptionalPreference(key: string) {
  try {
    return preferencesStorage.getItem(key);
  } catch {
    return null;
  }
}
export function writeOptionalPreference(key: string, value: string) {
  try {
    preferencesStorage.setItem(key, value);
    return true;
  } catch {
    return false;
  }
}
export function isPreferencesStorageArea(area: unknown) {
  try {
    return preferencesStorage.matchesArea(area);
  } catch {
    return false;
  }
}
