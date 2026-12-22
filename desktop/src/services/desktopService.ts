import { readClipboardPng } from './browserFiles.ts';
import { hasControlChars } from '../textGuards.ts';
import { Context, Effect, Layer, Schema } from 'effect';
import { invoke, isTauri } from '@tauri-apps/api/core';
import { open, save } from '@tauri-apps/plugin-dialog';
import { listen } from '@tauri-apps/api/event';
import { documentDir } from '@tauri-apps/api/path';
import { recordDebug } from '../debugLog.ts';
import { ApplicationServiceError } from './applicationErrors.ts';
import { natural, positive, text } from './contracts/primitives.ts';

// The only window of tauri.conf.json. Two direct calls spare the 13 KiB window and webview API.
const WEBVIEW = 'main';

const common = {
  title: Schema.optionalKey(text),
  defaultPath: Schema.optionalKey(text),
  filters: Schema.optionalKey(
    Schema.Array(Schema.Struct({ name: text, extensions: Schema.Array(text).check(Schema.isMinLength(1)) })),
  ),
};
export const OpenOptions = Schema.Struct({
  ...common,
  directory: Schema.optionalKey(Schema.Boolean),
  multiple: Schema.optionalKey(Schema.Boolean),
});
export const SaveOptions = Schema.Struct(common);
export const RuntimeIdentity = Schema.Struct({ version: text, executable: Schema.NullOr(text) });
export const ViewerDiagnostic = Schema.Union([
  Schema.Struct({ status: Schema.Literal('webgl_unavailable') }),
  Schema.Struct({
    status: Schema.Literal('rendered'),
    triangles: natural,
    kind: Schema.Literals(['geometry', 'result']),
    solver: Schema.NullOr(Schema.Literals(['aster', 'calculix'])),
  }),
]);
type Open = typeof OpenOptions.Type;
type Save = typeof SaveOptions.Type;
type Identity = typeof RuntimeIdentity.Type;
type Diagnostic = typeof ViewerDiagnostic.Type;
export type DesktopDriver = {
  native: () => unknown;
  open: (options: Open) => Promise<unknown>;
  save: (options: Save) => Promise<unknown>;
  initialProject: () => Promise<unknown>;
  runtimeIdentity: () => Promise<unknown>;
  openReport: (path: string) => Promise<unknown>;
  openExternalUrl?: (url: string) => Promise<unknown>;
  viewerDiagnostic: (payload: Diagnostic) => Promise<unknown>;
  setZoom: (value: number) => Promise<unknown>;
  documentsDir?: () => Promise<unknown>;
};
type Result<A> = Effect.Effect<A, ApplicationServiceError>;
type Service = {
  native: Result<boolean>;
  open: (options: Open) => Result<string | string[] | null>;
  save: (options: Save) => Result<string | null>;
  initialProject: Result<string | null>;
  runtimeIdentity: Result<Identity>;
  openReport: (path: string) => Result<void>;
  openExternalUrl: (url: string) => Result<void>;
  viewerDiagnostic: (payload: unknown) => Result<void>;
  setZoom: (value: number) => Result<void>;
  documentsDir: Result<string>;
};
export class DesktopService extends Context.Service<DesktopService, Service>()('acier/DesktopService') {}
const failure = (operation: string, contract = false) =>
  new ApplicationServiceError({
    operation,
    code: contract ? 'native_contract' : 'native_shell',
    message: contract
      ? 'Réponse de l’application native non reconnue. Réessayez après réouverture.'
      : ((
          {
            dialog_open: 'Sélection interrompue. Réessayez.',
            dialog_save: 'Destination non confirmée. Réessayez.',
            report_open: 'Rapport non ouvert. Vérifiez que son fichier existe.',
            external_url_open: 'Lien externe non ouvert. Seules les adresses https:// valides sont autorisées.',
            runtime_identity: 'Version de l’application non confirmée.',
            initial_project: 'Projet de démarrage non confirmé.',
            viewer_diagnostic: 'Diagnostic graphique non confirmé.',
            webview_zoom: 'Zoom non modifié. Réessayez.',
            documents_dir: 'Dossier Documents introuvable. Choisissez le dossier des projets dans Paramètres.',
            native_capability: 'Fonction native indisponible.',
          } as Record<string, string>
        )[operation] ?? 'Opération native non confirmée.'),
  });
function decode<S extends Schema.ConstraintDecoder<unknown>>(schema: S, value: unknown, operation: string) {
  return Schema.decodeUnknownEffect(schema, { onExcessProperty: 'error' })(value).pipe(
    Effect.mapError(() => failure(operation, true)),
  );
}
const request = (operation: string, send: () => Promise<unknown>) =>
  Effect.tryPromise({ try: send, catch: () => failure(operation) });
const unit = Schema.Union([Schema.Null, Schema.Undefined]);
export function desktopLayer(driver: DesktopDriver) {
  return Layer.succeed(DesktopService, {
    native: Effect.try({ try: driver.native, catch: () => failure('native_capability') }).pipe(
      Effect.flatMap((value) => decode(Schema.Boolean, value, 'native_capability')),
    ),
    open: (options) =>
      Effect.gen(function* () {
        const input = yield* decode(OpenOptions, options, 'dialog_open');
        const value = yield* request('dialog_open', () => driver.open(input));
        const selected = yield* decode(
          Schema.NullOr(Schema.Union([text, Schema.Array(text).check(Schema.isMinLength(1))])),
          value,
          'dialog_open',
        );
        if (typeof selected !== 'string' && selected !== null) {
          if (!input.multiple) return yield* Effect.fail(failure('dialog_open', true));
          return [...selected];
        }
        return selected;
      }),
    save: (options) =>
      Effect.gen(function* () {
        const input = yield* decode(SaveOptions, options, 'dialog_save');
        return yield* decode(
          Schema.NullOr(text),
          yield* request('dialog_save', () => driver.save(input)),
          'dialog_save',
        );
      }),
    initialProject: request('initial_project', driver.initialProject).pipe(
      Effect.flatMap((value) => decode(Schema.NullOr(text), value, 'initial_project')),
    ),
    runtimeIdentity: request('runtime_identity', driver.runtimeIdentity).pipe(
      Effect.flatMap((value) => decode(RuntimeIdentity, value, 'runtime_identity')),
    ),
    openReport: (path) =>
      Effect.gen(function* () {
        const input = yield* decode(text, path, 'report_open');
        yield* decode(Schema.Null, yield* request('report_open', () => driver.openReport(input)), 'report_open');
      }),
    openExternalUrl: (url) =>
      Effect.gen(function* () {
        const input = yield* decode(
          text.check(
            Schema.isMaxLength(2048),
            Schema.makeFilter(
              (value) =>
                value.length > 8 && value.startsWith('https://') && !/\s/.test(value) && !hasControlChars(value),
            ),
          ),
          url,
          'external_url_open',
        );
        yield* decode(
          unit,
          yield* request('external_url_open', () =>
            driver.openExternalUrl ? driver.openExternalUrl(input) : Promise.reject(new Error('unavailable')),
          ),
          'external_url_open',
        );
      }),
    viewerDiagnostic: (payload) =>
      Effect.gen(function* () {
        const input = yield* decode(ViewerDiagnostic, payload, 'viewer_diagnostic');
        yield* decode(
          Schema.Null,
          yield* request('viewer_diagnostic', () => driver.viewerDiagnostic(input)),
          'viewer_diagnostic',
        );
      }),
    setZoom: (value) =>
      Effect.gen(function* () {
        const input = yield* decode(
          positive.check(Schema.isBetween({ minimum: 0.25, maximum: 4 })),
          value,
          'webview_zoom',
        );
        yield* decode(unit, yield* request('webview_zoom', () => driver.setZoom(input)), 'webview_zoom');
      }),
    documentsDir: request('documents_dir', () =>
      driver.documentsDir ? driver.documentsDir() : Promise.reject(new Error('unavailable')),
    ).pipe(Effect.flatMap((value) => decode(text, value, 'documents_dir'))),
  });
}
/** Per-call Effect scope; no command is retried, including shell side effects. */
export function createDesktopServices(driver: DesktopDriver) {
  const layer = desktopLayer(driver);
  const run = <A>(program: Effect.Effect<A, ApplicationServiceError, DesktopService>, signal?: AbortSignal) =>
    Effect.runPromise(program.pipe(Effect.provide(layer)), { signal }).catch((cause) => {
      if (signal?.aborted)
        throw new ApplicationServiceError({
          operation: 'native_scope',
          code: 'service_closed',
          message: 'La fenêtre a changé. Reprenez depuis le projet affiché.',
        });
      throw cause;
    });
  return {
    isNative: () =>
      Effect.runSync(Effect.flatMap(DesktopService, (service) => service.native).pipe(Effect.provide(layer))),
    open: (options: Open, signal?: AbortSignal) =>
      run(
        Effect.flatMap(DesktopService, (service) => service.open(options)),
        signal,
      ),
    save: (options: Save, signal?: AbortSignal) =>
      run(
        Effect.flatMap(DesktopService, (service) => service.save(options)),
        signal,
      ),
    initialProject: (signal?: AbortSignal) =>
      run(
        Effect.flatMap(DesktopService, (service) => service.initialProject),
        signal,
      ),
    runtimeIdentity: (signal?: AbortSignal) =>
      run(
        Effect.flatMap(DesktopService, (service) => service.runtimeIdentity),
        signal,
      ),
    openReport: (path: string, signal?: AbortSignal) =>
      run(
        Effect.flatMap(DesktopService, (service) => service.openReport(path)),
        signal,
      ),
    openExternalUrl: (url: string, signal?: AbortSignal) =>
      run(
        Effect.flatMap(DesktopService, (service) => service.openExternalUrl(url)),
        signal,
      ),
    viewerDiagnostic: (payload: unknown) =>
      run(Effect.flatMap(DesktopService, (service) => service.viewerDiagnostic(payload))),
    setZoom: (value: number) => run(Effect.flatMap(DesktopService, (service) => service.setZoom(value))),
    documentsDir: () => run(Effect.flatMap(DesktopService, (service) => service.documentsDir)),
  };
}
const filters = (options: Save) =>
  options.filters?.map((filter) => ({ ...filter, extensions: [...filter.extensions] }));
const native = createDesktopServices({
  native: isTauri,
  open: (options) => open({ ...options, filters: filters(options) }),
  save: (options) => save({ ...options, filters: filters(options) }),
  initialProject: () => invoke('initial_project'),
  runtimeIdentity: () => invoke('runtime_identity'),
  openReport: (path) => invoke('open_report', { path }),
  openExternalUrl: (url) => invoke('open_external_url', { url }),
  viewerDiagnostic: (payload) => invoke('viewer_diagnostic', { payload }),
  setZoom: (value) => invoke('plugin:webview|set_webview_zoom', { label: WEBVIEW, value }),
  documentsDir: () => documentDir(),
});
export const isNativeDesktop = native.isNative;
export const openDialog = native.open;
export const saveDialog = native.save;
export const initialProject = native.initialProject;
export const runtimeIdentity = native.runtimeIdentity;
export const openReport = native.openReport;
export const openExternalUrl = native.openExternalUrl;
export const setWebviewZoom = native.setZoom;
export const documentsDir = native.documentsDir;
export function reportViewerDiagnostic(payload: unknown) {
  return native.viewerDiagnostic(payload).catch(() => recordDebug('error', 'Diagnostic graphique non confirmé.'));
}

export function listenDroppedFiles(onDrop: (paths: string[]) => void) {
  return listen<{ paths: string[] }>('tauri://drag-drop', ({ payload }) => onDrop(payload.paths), {
    target: { kind: 'Webview', label: WEBVIEW },
  });
}
export async function clipboardPngPath(file: File) {
  return Schema.decodeUnknownSync(text)(await invoke('stage_clipboard_png', await readClipboardPng(file)));
}
