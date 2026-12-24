import { Effect, Schema } from 'effect';
import { WorkerContractError } from './workerErrors.ts';
import { text } from './contracts/primitives.ts';
import { ProjectSnapshot } from './contracts/project.ts';
import { RequestContracts, WorkerRequest, type WorkerOperation } from './contracts/requests.ts';
import { ResponseContracts, WorkerProgress } from './contracts/responses.ts';

export { ProjectSnapshot, RequestContracts, ResponseContracts, WorkerProgress, WorkerRequest };
export type { WorkerOperation };
export const OpenProjectRequest = RequestContracts.open_project;
export const WorkerErrorEnvelope = Schema.Struct({
  kind: Schema.Literal('worker_error'),
  message: text,
  code: Schema.NullOr(Schema.String),
  operation: Schema.NullOr(Schema.String),
});

export function decodeWorkerObject(input: unknown, operation: string) {
  return Schema.decodeUnknownEffect(Schema.JsonObject)(input).pipe(
    Effect.mapError(
      () => new WorkerContractError({ operation, message: 'Réponse du moteur illisible. Rouvrez le projet.' }),
    ),
  );
}
export function decodeWorkerPayload(input: unknown) {
  const operation =
    typeof input === 'object' && input !== null && 'operation' in input && typeof input.operation === 'string'
      ? input.operation
      : 'request';
  // JSON drops an undefined option before the engine sees it: it is an absent one, not a mistyped value.
  const sent =
    typeof input === 'object' && input !== null && !Array.isArray(input)
      ? Object.fromEntries(Object.entries(input).filter(([, value]) => value !== undefined))
      : input;
  // Reject excess request fields, including at nested configuration boundaries.
  // A mistyped option must not silently revert to backend defaults.
  return Schema.decodeUnknownEffect(Schema.JsonObject)(sent).pipe(
    Effect.flatMap((json) => Schema.decodeUnknownEffect(WorkerRequest, { onExcessProperty: 'error' })(json)),
    Effect.mapError(
      () =>
        new WorkerContractError({
          operation,
          code: 'schema',
          message: 'Réglages incomplets ou invalides. Vérifiez les valeurs saisies.',
        }),
    ),
  );
}
export function decodeWorkerResponse(input: unknown, operation: WorkerOperation) {
  const contract: Schema.ConstraintDecoder<Schema.JsonObject> = ResponseContracts[operation];
  return Schema.decodeUnknownEffect(contract)(input).pipe(
    Effect.mapError(
      () =>
        new WorkerContractError({
          operation,
          message: 'Format de réponse incompatible ou incomplet. Rouvrez le projet avec une version compatible.',
        }),
    ),
  );
}
export function decodeProjectSnapshot(input: unknown) {
  return decodeWorkerResponse(input, 'open_project');
}
