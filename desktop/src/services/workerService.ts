import { Context, Effect, Layer, ManagedRuntime, Option, Schema, Scope } from 'effect';
import type { WorkerData, WorkerTransport } from '../workerSession.ts';
import { decodeWorkerResponse, decodeWorkerPayload, WorkerProgress, WorkerErrorEnvelope } from './workerContracts.ts';
import { TRANSIENT_READS } from './transientReads.ts';
import {
  attachWorkerTrace,
  beginWorkerTrace,
  isWorkerTraceEnabled,
  scheduleFirstUsefulFrame,
  type WorkerTraceHandle,
} from './workerTrace.ts';
import {
  WorkerBusinessError,
  WorkerContractError,
  WorkerTransportError,
  type WorkerServiceError,
} from './workerErrors.ts';

export type WorkerDriver = {
  request: (payload: Schema.JsonObject, owner?: symbol, signal?: AbortSignal) => Promise<unknown>;
  cancel: (owner?: symbol) => Promise<unknown>;
  captureCancellation?: (owner?: symbol) => () => Promise<unknown>;
  listen: (receive: (input: unknown) => void, owner?: symbol) => Promise<() => void>;
};

type RequestIntent = { cancelled: boolean; started: boolean };
type Service = {
  request: (payload: unknown, intent?: RequestIntent) => Effect.Effect<Schema.JsonObject, WorkerServiceError>;
  cancel: (captured?: () => Promise<unknown>) => Effect.Effect<unknown, WorkerServiceError>;
  subscribe: (receive: (input: unknown) => void) => Effect.Effect<() => void, WorkerServiceError>;
};
export class WorkerService extends Context.Service<WorkerService, Service>()('acier/WorkerService') {}

function failure(cause: unknown, operation: string): WorkerServiceError {
  if (
    cause instanceof WorkerTransportError ||
    cause instanceof WorkerContractError ||
    cause instanceof WorkerBusinessError
  )
    return cause;
  let envelope: unknown = cause;
  if (typeof cause === 'string') {
    try {
      envelope = JSON.parse(cause);
    } catch {
      /* Older/native shell failures have no structured worker envelope. */
    }
  }
  const parsed = Schema.decodeUnknownOption(WorkerErrorEnvelope)(envelope);
  if (Option.isSome(parsed)) {
    const code = parsed.value.code;
    if (
      code === 'service_closed' ||
      code === 'worker_io' ||
      code === 'worker_busy' ||
      code === 'worker_protocol' ||
      code === 'worker_terminated' ||
      code === 'worker_unavailable' ||
      code === 'worker_cancel' ||
      code === 'cancel_mismatch'
    )
      return new WorkerTransportError({
        code,
        message: parsed.value.message,
        operation: parsed.value.operation ?? operation,
      });
    return new WorkerBusinessError({
      message: parsed.value.message,
      code: parsed.value.code ?? 'input',
      operation: parsed.value.operation ?? operation,
    });
  }
  return new WorkerTransportError({
    operation,
    code: 'worker_io',
    message: 'Communication avec le moteur interrompue. Rouvrez le projet pour vérifier son état.',
  });
}

export function workerLayer(
  driver: WorkerDriver,
  previewTimeoutMs = 10_000,
  reportCleanup: (error: unknown) => void = () => {},
  owner = Symbol('worker-mount'),
) {
  return Layer.succeed(WorkerService, {
    request: (input, intent) =>
      Effect.gen(function* () {
        const tracing = isWorkerTraceEnabled();
        const tReq0 = tracing ? performance.now() : 0;
        const payload = yield* decodeWorkerPayload(input);
        const operation = payload.operation;
        const slot = TRANSIENT_READS.has(operation) ? 'preview' : 'action';
        const trace: WorkerTraceHandle | null = tracing ? beginWorkerTrace(operation, slot) : null;
        if (trace) {
          trace.markDecodeRequest(performance.now() - tReq0);
          attachWorkerTrace(payload, trace);
        }
        const request = Effect.tryPromise({
          try: (signal) => {
            if (intent?.cancelled) {
              trace?.markDroppedBeforeStart('cancelled');
              throw new WorkerBusinessError({
                operation,
                code: 'cancelled',
                message: 'Opération annulée avant démarrage.',
              });
            }
            if (intent) intent.started = true;
            return driver.request(payload, owner, signal);
          },
          catch: (cause) => {
            const err = failure(cause, operation);
            const isCancel = err.code === 'cancelled' || Boolean(intent?.cancelled);
            trace?.markSettled(isCancel ? 'cancelled' : 'error', { errorCode: err.code });
            return err;
          },
        });
        // Only this transient, non-persisting read is eligible. No mutation,
        // export, proposal creation or paid request is retried automatically.
        const response = yield* TRANSIENT_READS.has(operation)
          ? request.pipe(
              Effect.retry({
                times: 1,
                while: (error) =>
                  error instanceof WorkerTransportError && ['worker_io', 'worker_unavailable'].includes(error.code),
              }),
              Effect.timeoutOrElse({
                duration: previewTimeoutMs,
                orElse: () =>
                  Effect.tryPromise({
                    try: () => driver.cancel(owner),
                    catch: (cause) => failure(cause, 'cancel'),
                  }).pipe(
                    Effect.timeoutOption(1_000),
                    Effect.catch((error) => Effect.sync(() => reportCleanup(error))),
                    Effect.andThen(
                      Effect.fail(
                        new WorkerTransportError({
                          operation,
                          code: 'preview_timeout',
                          message: 'Aperçu trop long. Réessayez après la fin de l’opération.',
                        }),
                      ),
                    ),
                  ),
              }),
            )
          : request;
        trace?.markWorkerReceived();
        const tRes0 = trace ? performance.now() : 0;
        const decoded = yield* decodeWorkerResponse(response, operation);
        if (trace) {
          trace.markDecodeResponse(performance.now() - tRes0);
          trace.markSettled('ok', { ignoredResult: Boolean(intent?.cancelled) });
          scheduleFirstUsefulFrame(trace);
        }
        return decoded;
      }),
    cancel: (captured) =>
      Effect.tryPromise({ try: captured ?? (() => driver.cancel(owner)), catch: (cause) => failure(cause, 'cancel') }),
    subscribe: (receive) =>
      Effect.tryPromise({
        try: () => driver.listen(receive, owner),
        catch: (cause) => failure(cause, 'worker_subscription'),
      }),
  });
}

/** Hold the physical lock until the driver settles, independently of fibers. */
export function createSerializedWorkerDriver(driver: WorkerDriver): WorkerDriver {
  let active: { owner: symbol | undefined } | null = null;
  return {
    async request(payload, owner) {
      if (active)
        throw new WorkerTransportError({
          operation: String(payload.operation),
          code: 'worker_busy',
          message: 'Une opération est encore en cours. Attendez sa fin.',
        });
      const task = { owner };
      active = task;
      try {
        return await driver.request(payload, owner);
      } finally {
        if (active === task) active = null;
      }
    },
    cancel(owner) {
      // A just-remounted window must not cancel an operation owned by its predecessor.
      if (!active || active.owner !== owner) return Promise.resolve({ status: 'already_finished' });
      return driver.cancel(owner);
    },
    listen: driver.listen,
  };
}

/** One scoped runtime per mount. A physical driver remains shared across mounts. */
export function createEffectWorkerTransport(
  driver: WorkerDriver,
  reportCleanup: (error: unknown) => void,
  options: { previewTimeoutMs?: number } = {},
): WorkerTransport {
  let live: ManagedRuntime.ManagedRuntime<WorkerService, never> | null = null;
  const closing = new WeakMap<ManagedRuntime.ManagedRuntime<WorkerService, never>, Promise<void>>();
  const cancellations = new WeakMap<ManagedRuntime.ManagedRuntime<WorkerService, never>, Set<Promise<unknown>>>();
  const owners = new WeakMap<ManagedRuntime.ManagedRuntime<WorkerService, never>, symbol>();
  const requests = new WeakMap<ManagedRuntime.ManagedRuntime<WorkerService, never>, Set<RequestIntent>>();
  function close(owner: ManagedRuntime.ManagedRuntime<WorkerService, never>) {
    const pending = closing.get(owner);
    if (pending) return pending;
    // Let an already dispatched cancellation finish before closing its runtime.
    // The wait is bounded; a missing acknowledgement cannot retain the scope.
    const pendingCancels = [...(cancellations.get(owner) ?? [])];
    const done = Effect.runPromise(
      Effect.promise(() => Promise.allSettled(pendingCancels)).pipe(Effect.timeoutOption(1_000)),
    ).then(() => owner.dispose());
    closing.set(owner, done);
    return done;
  }
  function current() {
    if (!live)
      throw new WorkerTransportError({
        operation: 'request',
        code: 'service_closed',
        message: 'La fenêtre a changé. Rouvrez le projet.',
      });
    return live;
  }
  function run<A>(
    owner: ManagedRuntime.ManagedRuntime<WorkerService, never>,
    program: Effect.Effect<A, WorkerServiceError, WorkerService>,
  ) {
    // Closing the mount interrupts the frontend fiber. The driver promise may
    // still persist files; only its actual settlement releases the native lock.
    // Effect 4 ManagedRuntime already owns and interrupts its running fibers.
    return owner.runPromise(program).catch((error) => {
      if (closing.has(owner))
        throw new WorkerTransportError({
          operation: 'request',
          code: 'service_closed',
          message: 'La fenêtre a changé. Rouvrez le projet.',
        });
      throw error;
    });
  }
  return {
    reportCleanup,
    mount() {
      if (!live) {
        const owner = Symbol('worker-mount');
        live = ManagedRuntime.make(workerLayer(driver, options.previewTimeoutMs, reportCleanup, owner));
        owners.set(live, owner);
      }
    },
    dispose() {
      const owner = live;
      live = null;
      if (owner) void close(owner).catch(reportCleanup);
    },
    request(payload: WorkerData) {
      const owner = current();
      const intent = { cancelled: false, started: false };
      let set = requests.get(owner);
      if (!set) {
        set = new Set();
        requests.set(owner, set);
      }
      set.add(intent);
      return run(
        owner,
        Effect.flatMap(WorkerService, (service) => service.request(payload, intent)),
      ).finally(() => set!.delete(intent));
    },
    cancel() {
      const owner = current();
      const captured = driver.captureCancellation?.(owners.get(owner));
      let beforeStart = false;
      for (const intent of requests.get(owner) ?? []) {
        beforeStart ||= !intent.started;
        intent.cancelled = true;
      }
      // Dispatch is deliberately outside the mount's interruptible request
      // scope: closing that scope must not interrupt its own cancel command.
      const pending = owner.runPromise(
        Effect.uninterruptible(Effect.flatMap(WorkerService, (service) => service.cancel(captured))).pipe(
          Effect.map((ack) =>
            beforeStart &&
            typeof ack === 'object' &&
            ack !== null &&
            'status' in ack &&
            ack.status === 'already_finished'
              ? { status: 'cancellation_recorded' }
              : ack,
          ),
        ),
      );
      let set = cancellations.get(owner);
      if (!set) {
        set = new Set();
        cancellations.set(owner, set);
      }
      set.add(pending);
      const release = () => set!.delete(pending);
      void pending.then(release, release);
      return pending;
    },
    async listen(receive) {
      const owner = current();
      // An acquisition resolving after disposal is still finalized, exactly once.
      await owner
        .runPromise(
          Effect.acquireRelease(
            Effect.flatMap(WorkerService, (service) =>
              service.subscribe((input) => {
                const parsed = Schema.decodeUnknownOption(WorkerProgress)(input);
                if (Option.isSome(parsed)) receive(parsed.value);
                else
                  reportCleanup(
                    new WorkerContractError({
                      operation: 'worker_subscription',
                      message: 'Événement moteur illisible.',
                    }),
                  );
              }),
            ),
            (stop) => Effect.sync(stop),
          ).pipe(Effect.provideService(Scope.Scope, owner.scope)),
        )
        .catch((error) => {
          if (closing.has(owner))
            throw new WorkerTransportError({
              operation: 'worker_subscription',
              code: 'service_closed',
              message: 'Abonnement fermé avec la fenêtre.',
            });
          throw error;
        });
      if (closing.has(owner))
        throw new WorkerTransportError({
          operation: 'worker_subscription',
          code: 'service_closed',
          message: 'Abonnement fermé avec la fenêtre.',
        });
      return () => {
        void close(owner).catch(reportCleanup);
      };
    },
  };
}
