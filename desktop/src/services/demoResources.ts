import { Context, Effect, Layer, Schema } from 'effect';
import { ApplicationServiceError } from './applicationErrors.ts';
import { ProjectSnapshot, VariantComparison } from './contracts/project.ts';
import { RecordedStudyScene, ResultView, VariantView, View3D } from './contracts/mechanics.ts';
import {
  integer,
  LoadsInput,
  MaterialInput,
  nonnegative,
  optional,
  positive,
  record,
  sha256,
  support,
  text,
} from './contracts/primitives.ts';

export const DemoProject = record({
  ...ProjectSnapshot.schema.fields,
  preview_3d: optional(Schema.Record(Schema.String, View3D)),
  preview_variant_views: optional(Schema.Record(Schema.String, VariantView)),
  preview_variant_comparisons: optional(Schema.Array(VariantComparison)),
});
export const StudyPreview = record({
  schema_version: Schema.Literal(1),
  kind: Schema.Literal('VerifiedStudyPreview'),
  read_only: Schema.Literal(true),
  case: record({
    schema_version: optional(Schema.Literal(1)),
    units: optional(Schema.Literal('mm,N,MPa,s')),
    name: text,
    width_mm: positive,
    height_mm: positive,
    thickness_mm: positive,
    material: MaterialInput,
    loads: LoadsInput,
    support,
    source_sha256: sha256,
  }),
  scene: RecordedStudyScene,
  convergence: Schema.Array(
    record({
      levels: Schema.Tuple([integer, integer]).check(Schema.makeFilter((pair) => pair[1] > pair[0])),
      characteristic_relative_change: nonnegative,
      field_relative_change: nonnegative,
      passed: Schema.Boolean,
    }),
  ).check(Schema.isMinLength(1)),
  study_sha256: sha256,
  scope: text,
  qualification_status: Schema.Literal('not_evaluated'),
  sample_count: integer,
}).check(
  Schema.makeFilter(
    (value) =>
      value.case.width_mm === value.scene.width_mm &&
      value.case.height_mm === value.scene.height_mm &&
      value.case.thickness_mm === value.scene.thickness_mm &&
      value.convergence.at(-1)!.levels[1] === value.scene.study_level,
  ),
);
const HttpReply = Schema.Struct({
  status: integer.check(Schema.isLessThanOrEqualTo(599)),
  body: Schema.String.check(Schema.isMaxLength(4 * 1024 * 1024)),
});
/** Workshop: a real privacy screen with two deliberate defects. Project: the mechanical 3/1 mm comparison. */
export type StudyName = 'ramures' | 'treillis' | 'poids-bambou-ramures' | 'bambou-renforce';
export type WeightMotif = 'bambou' | 'ramures' | 'bambou-renforce';
const WEIGHT_PATHS: Record<WeightMotif, string> = {
  bambou: '/preview-poids-bambou.json',
  ramures: '/preview-poids-ramures.json',
  'bambou-renforce': '/preview-poids-bambou-renforce.json',
};
export type DemoKind = 'project' | 'variants' | 'workshop';
const DEMO_PATHS: Record<DemoKind, string> = {
  project: '/preview-project.json',
  variants: '/preview-variants.json',
  workshop: '/preview-workshop.json',
};
export type DemoDriver = { read: (path: string, signal: AbortSignal) => Promise<unknown> };
type Result<A> = Effect.Effect<A, ApplicationServiceError>;
type Service = {
  project: (kind: DemoKind) => Result<typeof DemoProject.Type>;
  study: Result<typeof StudyPreview.Type>;
  trellis: Result<typeof ResultView.Type>;
  weight: (motif: WeightMotif) => Result<typeof ResultView.Type>;
};
export class DemoResources extends Context.Service<DemoResources, Service>()('acier/DemoResources') {}
const failure = (contract = false) =>
  new ApplicationServiceError({
    operation: 'demo_resource',
    code: contract ? 'resource_contract' : 'resource_unavailable',
    message: contract ? 'Exemple incompatible. Le projet ouvert est conservé.' : 'Exemple indisponible. Réessayez.',
  });
const decode = <S extends Schema.ConstraintDecoder<unknown>>(schema: S, input: unknown) =>
  Schema.decodeUnknownEffect(schema, { onExcessProperty: 'error' })(input).pipe(Effect.mapError(() => failure(true)));
export function demoLayer(driver: DemoDriver) {
  function read<S extends Schema.ConstraintDecoder<unknown>>(path: string, schema: S) {
    return Effect.gen(function* () {
      const reply = yield* decode(
        HttpReply,
        yield* Effect.tryPromise({ try: (signal) => driver.read(path, signal), catch: () => failure() }),
      );
      if (reply.status < 200 || reply.status >= 300) return yield* Effect.fail(failure());
      const input = yield* Effect.try({ try: () => JSON.parse(reply.body) as unknown, catch: () => failure(true) });
      return yield* decode(schema, input);
    });
  }
  return Layer.succeed(DemoResources, {
    project: (kind) =>
      decode(Schema.Literals(['project', 'variants', 'workshop']), kind).pipe(
        Effect.flatMap((kind) => read(DEMO_PATHS[kind], DemoProject)),
      ),
    weight: (motif) => read(WEIGHT_PATHS[motif], ResultView),
    study: read('/preview-ramures.json', StudyPreview),
    trellis: read('/preview-treillis.json', ResultView),
  });
}
export function createDemoResources(driver: DemoDriver) {
  const layer = demoLayer(driver);
  const run = <A>(program: Effect.Effect<A, ApplicationServiceError, DemoResources>, signal?: AbortSignal) =>
    Effect.runPromise(program.pipe(Effect.provide(layer)), { signal }).catch((cause) => {
      if (signal?.aborted)
        throw new ApplicationServiceError({
          operation: 'demo_resource',
          code: 'service_closed',
          message: 'Chargement de l’exemple abandonné.',
        });
      throw cause;
    });
  return {
    project: (kind: DemoKind, signal?: AbortSignal) =>
      run(
        Effect.flatMap(DemoResources, (service) => service.project(kind)),
        signal,
      ),
    weight: (motif: WeightMotif, signal?: AbortSignal) =>
      run(
        Effect.flatMap(DemoResources, (service) => service.weight(motif)),
        signal,
      ),
    trellis: (signal?: AbortSignal) =>
      run(
        Effect.flatMap(DemoResources, (service) => service.trellis),
        signal,
      ),
    study: (signal?: AbortSignal) =>
      run(
        Effect.flatMap(DemoResources, (service) => service.study),
        signal,
      ),
  };
}
const resources = createDemoResources({
  read: async (path, signal) => {
    const reply = await fetch(path, { signal });
    return { status: reply.status, body: await reply.text() };
  },
});
export const loadDemoProject = resources.project;
export const loadWeightView = resources.weight;
export const loadTrellisView = resources.trellis;
export const loadStudyPreview = resources.study;

/** The catalogue ships with the app, beside the matching SVG thumbnails. */
export async function readBundledCatalog(url: string): Promise<unknown> {
  const response = await fetch(url);
  if (!response.ok) throw Error('Lecture du catalogue de motifs impossible.');
  return response.json();
}
