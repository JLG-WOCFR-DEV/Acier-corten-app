import { Data } from 'effect';

// Preserve the existing actionable-error envelope at the React boundary.
// The typed Effect channel distinguishes contract, business and transport failures.
export class WorkerContractError extends Data.TaggedError('WorkerContractError')<{
  operation: string;
  message: string;
  code?: 'schema' | 'worker_protocol';
}> {
  readonly kind = 'worker_error';
  toString() {
    return JSON.stringify({
      kind: this.kind,
      code: this.code ?? 'worker_protocol',
      operation: this.operation,
      message: this.message,
    });
  }
}

export class WorkerBusinessError extends Data.TaggedError('WorkerBusinessError')<{
  operation: string;
  code: string;
  message: string;
}> {
  readonly kind = 'worker_error';
  toString() {
    return JSON.stringify({ kind: this.kind, code: this.code, operation: this.operation, message: this.message });
  }
}

export class WorkerTransportError extends Data.TaggedError('WorkerTransportError')<{
  operation: string;
  code:
    | 'worker_io'
    | 'worker_busy'
    | 'service_closed'
    | 'worker_protocol'
    | 'worker_terminated'
    | 'worker_unavailable'
    | 'worker_cancel'
    | 'cancel_mismatch'
    | 'preview_timeout';
  message: string;
}> {
  readonly kind = 'worker_error';
  toString() {
    return JSON.stringify({ kind: this.kind, code: this.code, operation: this.operation, message: this.message });
  }
}

export type WorkerServiceError = WorkerContractError | WorkerBusinessError | WorkerTransportError;
