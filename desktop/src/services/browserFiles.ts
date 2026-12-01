import { hasControlChars } from '../textGuards.ts';
import { Context, Effect, Layer, Schema } from 'effect';
import { ApplicationServiceError } from './applicationErrors.ts';
import { recordDebug } from '../debugLog.ts';
import { natural } from './contracts/primitives.ts';
type TextFile = Pick<File, 'size' | 'text'>;
type Mime = 'application/json;charset=utf-8' | 'text/plain;charset=utf-8';
export type BrowserFileDriver = {
  read: (file: TextFile) => Promise<unknown>;
  copy: (text: string) => Promise<unknown>;
  createUrl: (text: string, mime: Mime) => unknown;
  revokeUrl: (url: string) => unknown;
  clickDownload: (url: string, name: string) => unknown;
};
type Result<A> = Effect.Effect<A, ApplicationServiceError>;
type Service = {
  read: (file: TextFile) => Result<string>;
  copy: (text: string) => Result<void>;
  download: (text: string, name: string, mime: Mime) => Result<void>;
  image: (uri: string, name: string) => Result<void>;
};
export class BrowserFiles extends Context.Service<BrowserFiles, Service>()('acier/BrowserFiles') {}
const content = Schema.String.check(Schema.isMaxLength(8 * 1024 * 1024));
const name = Schema.String.check(
  Schema.isMaxLength(180),
  Schema.makeFilter(
    (value) =>
      value.trim().length > 0 && !['.', '..'].includes(value) && !/[\\/]/.test(value) && !hasControlChars(value),
  ),
);
const mime = Schema.Literals(['application/json;charset=utf-8', 'text/plain;charset=utf-8']);
const imageUri = Schema.String.check(
  Schema.isMaxLength(32 * 1024 * 1024),
  Schema.makeFilter(
    (value) =>
      /^data:image\/png;base64,iVBORw0KGgo[A-Za-z0-9+/]+={0,2}$/.test(value) &&
      (value.length - 'data:image/png;base64,'.length) % 4 === 0,
  ),
);
const unit = Schema.Union([Schema.Undefined, Schema.Null]);
const failure = (operation: string, contract = false) =>
  new ApplicationServiceError({
    operation,
    code: contract ? 'file_contract' : operation,
    message: contract
      ? 'Fichier incompatible. Vérifiez son contenu ou son nom.'
      : ((
          {
            file_read: 'Lecture impossible. Le contenu courant est conservé.',
            clipboard_copy: 'Copie non confirmée. Utilisez le téléchargement.',
            file_download: 'Téléchargement non confirmé. Réessayez.',
            file_cleanup: 'Nettoyage du téléchargement non confirmé.',
          } as Record<string, string>
        )[operation] ?? 'Accès au fichier non confirmé.'),
  });
const decode = <S extends Schema.ConstraintDecoder<unknown>>(schema: S, input: unknown, operation: string) =>
  Schema.decodeUnknownEffect(schema)(input).pipe(Effect.mapError(() => failure(operation, true)));
export function browserFilesLayer(driver: BrowserFileDriver, reportCleanup: (error: unknown) => void = () => {}) {
  const click = (url: string, filename: string) =>
    Effect.try({ try: () => driver.clickDownload(url, filename), catch: () => failure('file_download') }).pipe(
      Effect.flatMap((value) => decode(unit, value, 'file_download')),
      Effect.asVoid,
    );
  return Layer.succeed(BrowserFiles, {
    read: (file) =>
      Effect.gen(function* () {
        const size = yield* Effect.try({ try: () => file.size, catch: () => failure('file_read') });
        yield* decode(natural.check(Schema.isLessThanOrEqualTo(8 * 1024 * 1024)), size, 'file_read');
        const value = yield* Effect.tryPromise({ try: () => driver.read(file), catch: () => failure('file_read') });
        return yield* decode(content, value, 'file_read');
      }),
    copy: (text) =>
      Effect.gen(function* () {
        const input = yield* decode(content, text, 'clipboard_copy');
        yield* decode(
          unit,
          yield* Effect.tryPromise({ try: () => driver.copy(input), catch: () => failure('clipboard_copy') }),
          'clipboard_copy',
        );
      }),
    download: (text, filename, type) =>
      Effect.gen(function* () {
        const input = yield* decode(content, text, 'file_download'),
          savedName = yield* decode(name, filename, 'file_download'),
          savedMime = yield* decode(mime, type, 'file_download');
        yield* Effect.acquireUseRelease(
          Effect.try({ try: () => driver.createUrl(input, savedMime), catch: () => failure('file_download') }).pipe(
            Effect.flatMap((value) =>
              decode(Schema.String.check(Schema.makeFilter((url) => url.startsWith('blob:'))), value, 'file_download'),
            ),
          ),
          (url) => click(url, savedName).pipe(Effect.andThen(Effect.sleep(1))),
          (url) =>
            Effect.sync(() => {
              try {
                driver.revokeUrl(url);
              } catch {
                reportCleanup(failure('file_cleanup'));
              }
            }),
        );
      }),
    image: (uri, filename) =>
      Effect.gen(function* () {
        const input = yield* decode(imageUri, uri, 'file_download'),
          savedName = yield* decode(name, filename, 'file_download');
        yield* click(input, savedName);
      }),
  });
}
export function createBrowserFiles(driver: BrowserFileDriver, reportCleanup: (error: unknown) => void = () => {}) {
  const layer = browserFilesLayer(driver, reportCleanup);
  const run = <A>(program: Effect.Effect<A, ApplicationServiceError, BrowserFiles>, signal?: AbortSignal) =>
    Effect.runPromise(program.pipe(Effect.provide(layer)), { signal }).catch((cause) => {
      if (signal?.aborted)
        throw new ApplicationServiceError({
          operation: 'file_scope',
          code: 'service_closed',
          message: 'Accès au fichier abandonné.',
        });
      throw cause;
    });
  return {
    readText: (file: TextFile, signal?: AbortSignal) =>
      run(
        Effect.flatMap(BrowserFiles, (service) => service.read(file)),
        signal,
      ),
    copyText: (text: string) => run(Effect.flatMap(BrowserFiles, (service) => service.copy(text))),
    downloadText: (text: string, name: string, mime: Mime = 'application/json;charset=utf-8', signal?: AbortSignal) =>
      run(
        Effect.flatMap(BrowserFiles, (service) => service.download(text, name, mime)),
        signal,
      ),
    downloadImage: (uri: string, name: string) =>
      run(Effect.flatMap(BrowserFiles, (service) => service.image(uri, name))),
  };
}
const browser = createBrowserFiles(
  {
    read: (file) => file.text(),
    copy: (text) => navigator.clipboard.writeText(text),
    createUrl: (text, mime) => URL.createObjectURL(new Blob([text], { type: mime })),
    revokeUrl: (url) => URL.revokeObjectURL(url),
    clickDownload: (url, name) => {
      const link = document.createElement('a');
      link.href = url;
      link.download = name;
      link.click();
    },
  },
  () => recordDebug('error', 'Nettoyage du téléchargement non confirmé.'),
);
export const readLocalText = browser.readText;
export const copyText = browser.copyText;
export const downloadText = browser.downloadText;
export const downloadImage = browser.downloadImage;

export async function readClipboardPng(file: File) {
  if (file.type !== 'image/png' || file.size > 8 * 1024 * 1024) throw Error('Image PNG attendue, 8 Mio maximum.');
  return new Uint8Array(await file.arrayBuffer());
}
