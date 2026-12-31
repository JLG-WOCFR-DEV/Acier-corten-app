import { calculationStages } from '../calculationProgress.ts';
import { Option, Schema } from 'effect';
import { WorkerProgress } from './workerContracts.ts';
import { WorkerContractError, WorkerTransportError } from './workerErrors.ts';
import type { WorkerDriver } from './workerService.ts';

const requestId = Schema.String.check(Schema.makeFilter((value) => /^[a-zA-Z0-9_-]{1,128}$/.test(value)));
const metadata = { protocol_version: Schema.Literal(1), request_id: requestId, operation: Schema.String };
export const NativeResponse = Schema.Struct({ ...metadata, data: Schema.Unknown });
export const NativeProgress = Schema.Struct({ ...metadata, data: WorkerProgress });
export const NativeFailure = Schema.Struct({
  ...metadata,
  kind: Schema.Literal('worker_error'),
  code: Schema.NullOr(Schema.String),
  message: Schema.String,
});
export const NativeCancellation = Schema.Struct({
  protocol_version: Schema.Literal(1),
  request_id: requestId,
  status: Schema.Literals(['interrupt_requested', 'already_finished', 'cancellation_recorded']),
});

export type NativeWorkerDriver = {
  request: (payload: Schema.JsonObject, requestId: string) => Promise<unknown>;
  cancel: (requestId: string) => Promise<unknown>;
  listen: (receive: (input: unknown) => void) => Promise<() => void>;
};
const protocolError = (operation: string) =>
  new WorkerContractError({
    operation,
    message: 'Réponse du moteur non reconnue. Rouvrez le projet pour vérifier son état.',
  });
const stages = (operation: string) =>
  operation === 'calculate'
    ? [operation, 'calculation', 'study-level', ...calculationStages]
    : ['launch_variant_study', 'resume_variant_study'].includes(operation)
      ? [operation, 'variant']
      : [operation];

function nativeFailure(input: unknown, id: string, operation: string) {
  let value = input;
  if (typeof input === 'string') {
    try {
      value = JSON.parse(input);
    } catch {
      /* A Tauri invocation can fail before the command runs. */
    }
  }
  const parsed = Schema.decodeUnknownOption(NativeFailure, { onExcessProperty: 'error' })(value);
  if (Option.isSome(parsed)) {
    if (parsed.value.request_id !== id || parsed.value.operation !== operation) return protocolError(operation);
    // This is still a failure. The Effect service classifies its checked code.
    return JSON.stringify(parsed.value);
  }
  if (typeof value === 'object' && value !== null && ('request_id' in value || 'protocol_version' in value))
    return protocolError(operation);
  return new WorkerTransportError({
    operation,
    code: 'worker_io',
    message: 'Communication avec le moteur interrompue. Rouvrez le projet pour vérifier son état.',
  });
}

/** Tauri envelopes correlate responses, errors, cancellation and mount ownership. */
export function createCorrelatedWorkerDriver(
  native: NativeWorkerDriver,
  reportProtocol: (error: unknown) => void,
  nextId: () => string = () => crypto.randomUUID(),
): WorkerDriver {
  let active: { id: string; owner: symbol | undefined; operation: string } | null = null;
  function captureCancellation(owner?: symbol) {
    const task = active;
    return async () => {
      if (!task || task.owner !== owner || active !== task) return { status: 'already_finished' };
      let input;
      try {
        input = await native.cancel(task.id);
      } catch (error) {
        throw nativeFailure(error, task.id, 'cancel');
      }
      const parsed = Schema.decodeUnknownOption(NativeCancellation, { onExcessProperty: 'error' })(input);
      if (Option.isNone(parsed) || parsed.value.request_id !== task.id) throw protocolError('cancel');
      return parsed.value;
    };
  }
  return {
    async request(payload, owner) {
      if (active)
        throw new WorkerTransportError({
          operation: String(payload.operation),
          code: 'worker_busy',
          message: 'Une opération est encore en cours. Attendez sa fin.',
        });
      const operation = payload.operation;
      if (typeof operation !== 'string') throw protocolError('request');
      const id = nextId();
      if (!Schema.is(requestId)(id)) throw protocolError(operation);
      // The Effect layer has already decoded the operation-specific payload.
      const task = { id, owner, operation };
      active = task;
      try {
        let input;
        try {
          input = await native.request(payload, id);
        } catch (error) {
          throw nativeFailure(error, id, operation);
        }
        const parsed = Schema.decodeUnknownOption(NativeResponse, { onExcessProperty: 'error' })(input);
        if (Option.isNone(parsed) || parsed.value.request_id !== id || parsed.value.operation !== operation)
          throw protocolError(operation);
        return parsed.value.data;
      } finally {
        if (active === task) active = null;
      }
    },
    captureCancellation,
    cancel: (owner) => captureCancellation(owner)(),
    listen(receive, owner) {
      return native.listen((input) => {
        const task = active;
        // Metadata is only inspected to discard unrelated events. It is never
        // used as proof of a valid progress payload without decoding the frame.
        if (
          !task ||
          task.owner !== owner ||
          typeof input !== 'object' ||
          input === null ||
          !('request_id' in input) ||
          input.request_id !== task.id
        )
          return;
        const parsed = Schema.decodeUnknownOption(NativeProgress, { onExcessProperty: 'error' })(input);
        if (
          Option.isSome(parsed) &&
          parsed.value.operation === task.operation &&
          stages(task.operation).includes(parsed.value.data.stage)
        )
          receive(parsed.value.data);
        else reportProtocol(protocolError(task.operation));
      });
    },
  };
}
