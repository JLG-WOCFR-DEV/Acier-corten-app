import { Data } from 'effect';

/** Public, actionable envelope shared with the existing presentation layer. */
export class ApplicationServiceError extends Data.TaggedError('ApplicationServiceError')<{
  operation: string;
  code: string;
  message: string;
}> {
  readonly kind = 'worker_error';
  toString() {
    return JSON.stringify({ kind: this.kind, operation: this.operation, code: this.code, message: this.message });
  }
}
