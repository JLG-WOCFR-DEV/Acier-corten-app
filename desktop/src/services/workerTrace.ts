/**
 * Roadmap C1: opt-in, privacy-safe local action tracing across workerScheduler and workerService.
 *
 * Disabled by default (zero allocations outside diagnostic mode). Never records payloads,
 * SVGs, drawings, prompts, or filesystem paths — only action ID, operation name, slot,
 * phase durations in ms, and explicit cancellation classification.
 */

export type WorkerCancelState =
  | 'none'
  | 'requested'
  | 'effective_before_start'
  | 'effective_in_flight'
  | 'ignored_result';

export type WorkerTraceOutcome = 'pending' | 'ok' | 'cancelled' | 'error';

export type WorkerTraceEntry = {
  actionId: string;
  operation: string;
  slot: 'action' | 'preview';
  startedUtc: string;
  outcome: WorkerTraceOutcome;
  cancelState: WorkerCancelState;
  errorCode: string | null;
  queueMs: number | null;
  decodeRequestMs: number | null;
  workerMs: number | null;
  decodeResponseMs: number | null;
  firstFrameMs: number | null;
  totalMs: number | null;
};

export type WorkerTraceHandle = {
  readonly actionId: string;
  markDecodeRequest: (durationMs: number) => void;
  markStart: () => void;
  markWorkerReceived: () => void;
  markDecodeResponse: (durationMs: number) => void;
  markCancelRequested: () => void;
  markDroppedBeforeStart: (reason?: string) => void;
  markSettled: (
    outcome: 'ok' | 'cancelled' | 'error',
    options?: { errorCode?: string; ignoredResult?: boolean },
  ) => void;
  markFirstFrame: () => void;
};

const LIMIT = 100;
const OP_RE = /^[a-z][a-z0-9_]{0,63}$/;
const CODE_RE = /^[a-z0-9_]{1,64}$/;

let enabled = false;
let sequence = 0;
let entries: WorkerTraceEntry[] = [];
const listeners = new Set<(rows: WorkerTraceEntry[]) => void>();
const byActionId = new Map<string, { entry: WorkerTraceEntry; tEnqueue: number }>();
const attachedByPayload = new WeakMap<object, WorkerTraceHandle>();

export function attachWorkerTrace(payload: object, handle: WorkerTraceHandle | null): void {
  if (handle) attachedByPayload.set(payload, handle);
}

export function takeWorkerTrace(payload: object): WorkerTraceHandle | null {
  const handle = attachedByPayload.get(payload) ?? null;
  if (handle) attachedByPayload.delete(payload);
  return handle;
}

function nowMs(): number {
  return typeof performance !== 'undefined' && typeof performance.now === 'function' ? performance.now() : Date.now();
}

function roundMs(value: number): number {
  return Math.round(Math.max(0, value) * 1000) / 1000;
}

function sanitizeOp(value: unknown): string {
  return typeof value === 'string' && OP_RE.test(value) ? value : 'unknown';
}

function sanitizeCode(value: unknown): string | null {
  return typeof value === 'string' && CODE_RE.test(value) ? value : null;
}

function notify() {
  for (const listener of listeners) listener(entries);
}

export function isWorkerTraceEnabled(): boolean {
  return enabled;
}

export function setWorkerTraceEnabled(value: boolean): void {
  enabled = Boolean(value);
}

export function currentWorkerTraces(): readonly WorkerTraceEntry[] {
  return entries;
}

export function resetWorkerTraces(): void {
  entries = [];
  byActionId.clear();
  notify();
}

export function subscribeWorkerTraces(listener: (rows: WorkerTraceEntry[]) => void): () => void {
  listeners.add(listener);
  listener(entries);
  return () => {
    listeners.delete(listener);
  };
}

export function formatWorkerTracesJsonl(rows: readonly WorkerTraceEntry[] = entries): string {
  return rows.map((row) => JSON.stringify(row)).join('\n');
}

export function beginWorkerTrace(
  operation: unknown,
  slot: 'action' | 'preview',
  existingActionId?: string,
): WorkerTraceHandle | null {
  if (!enabled) return null;
  const actionId = existingActionId || `act-${++sequence}`;
  const tEnqueue = nowMs();
  let tStart: number | null = null;
  let cancelRequested = false;
  let settled = false;

  const entry: WorkerTraceEntry = {
    actionId,
    operation: sanitizeOp(operation),
    slot,
    startedUtc: new Date().toISOString(),
    outcome: 'pending',
    cancelState: 'none',
    errorCode: null,
    queueMs: null,
    decodeRequestMs: null,
    workerMs: null,
    decodeResponseMs: null,
    firstFrameMs: null,
    totalMs: null,
  };

  entries = [...entries, entry].slice(-LIMIT);
  byActionId.set(actionId, { entry, tEnqueue });
  while (byActionId.size > LIMIT) {
    const oldest = byActionId.keys().next().value;
    if (oldest) byActionId.delete(oldest);
    else break;
  }
  notify();

  return {
    actionId,
    markDecodeRequest(durationMs: number) {
      entry.decodeRequestMs = roundMs(durationMs);
    },
    markStart() {
      if (tStart === null) {
        tStart = nowMs();
        entry.queueMs = roundMs(tStart - tEnqueue);
      }
    },
    markWorkerReceived() {
      const now = nowMs();
      if (tStart === null) {
        tStart = tEnqueue;
        entry.queueMs = 0;
      }
      if (entry.workerMs === null) entry.workerMs = roundMs(now - tStart);
    },
    markDecodeResponse(durationMs: number) {
      entry.decodeResponseMs = roundMs(durationMs);
    },
    markCancelRequested() {
      cancelRequested = true;
      if (!settled && entry.cancelState === 'none') {
        entry.cancelState = 'requested';
        notify();
      }
    },
    markDroppedBeforeStart(reason = 'cancelled') {
      settled = true;
      entry.outcome = 'cancelled';
      entry.cancelState = 'effective_before_start';
      entry.errorCode = sanitizeCode(reason);
      entry.queueMs = roundMs(nowMs() - tEnqueue);
      entry.totalMs = entry.queueMs;
      notify();
    },
    markSettled(outcome, options) {
      settled = true;
      const tEnd = nowMs();
      if (entry.workerMs === null && tStart !== null) entry.workerMs = roundMs(tEnd - tStart);
      entry.totalMs = roundMs(tEnd - tEnqueue);
      entry.errorCode = sanitizeCode(options?.errorCode ?? null);
      if (options?.ignoredResult) {
        entry.outcome = 'cancelled';
        entry.cancelState = 'ignored_result';
      } else if (outcome === 'cancelled') {
        entry.outcome = 'cancelled';
        entry.cancelState = tStart === null ? 'effective_before_start' : 'effective_in_flight';
      } else if (cancelRequested && outcome === 'ok') {
        entry.outcome = 'cancelled';
        entry.cancelState = 'ignored_result';
      } else {
        entry.outcome = outcome;
        if (cancelRequested && outcome === 'error') entry.cancelState = 'effective_in_flight';
      }
      notify();
    },
    markFirstFrame() {
      if (entry.firstFrameMs === null) {
        entry.firstFrameMs = roundMs(nowMs() - tEnqueue);
        notify();
      }
    },
  };
}

export function markWorkerTraceFirstFrame(actionId: string): void {
  if (!enabled) return;
  const rec = byActionId.get(actionId);
  if (rec && rec.entry.firstFrameMs === null) {
    rec.entry.firstFrameMs = roundMs(nowMs() - rec.tEnqueue);
    notify();
  }
}

export function scheduleFirstUsefulFrame(handle: WorkerTraceHandle | null): void {
  if (!handle) return;
  if (typeof requestAnimationFrame === 'function') {
    requestAnimationFrame(() => handle.markFirstFrame());
  } else {
    queueMicrotask(() => handle.markFirstFrame());
  }
}
