/** Single native worker with a mount generation and synchronous request lock. */
export type WorkerData = Record<string, any>;
export type WorkerTransport = {
  mount?: () => void;
  dispose?: () => void;
  reportCleanup?: (error: unknown) => void;
  request: (payload: WorkerData) => Promise<WorkerData>;
  cancel: () => Promise<unknown>;
  listen: (receive: (data: WorkerData) => void) => Promise<() => void>;
};
export type WorkerCallbacks<Context> = {
  capture: () => Context;
  current: (context: Context) => boolean;
  /** `background` marks a write that replaces nothing on screen: the entry in progress goes on. */
  busy: (value: boolean, background: boolean) => void;
  start: (payload: WorkerData) => void;
  result: (value: WorkerData, payload: WorkerData, context: Context) => boolean;
  error: (error: unknown, payload: WorkerData) => void;
  progress: (value: WorkerData) => void;
  /** Window-wide activity follows its running request even when another project opens. */
  activity?: (value: WorkerData) => void;
};

export function createWorkerSession<Context>(transport: WorkerTransport, callbacks: WorkerCallbacks<Context>) {
  let mounted = false,
    generation = 0,
    sequence = 0;
  let active: { id: number; generation: number; context: Context; cancelling: boolean } | null = null;
  let unsubscribe: (() => void) | null = null;
  let copying: Promise<void> = Promise.resolve();
  function alive(token = generation) {
    return mounted && token === generation;
  }
  function mount() {
    if (mounted) return;
    mounted = true;
    const token = ++generation;
    transport.mount?.();
    void transport
      .listen((data) => {
        if (!alive(token) || !active) return;
        callbacks.activity?.(data);
        if (callbacks.current(active.context)) callbacks.progress(data);
      })
      .then((stop) => {
        if (!alive(token)) stop();
        else unsubscribe = stop;
      })
      .catch((error) => {
        if (alive(token)) callbacks.error(error, { operation: 'worker_subscription' });
      });
  }
  async function cancel() {
    if (!active) return { status: 'already_finished' };
    if (active.cancelling) return { status: 'already_requested' };
    const task = active;
    task.cancelling = true;
    const current = () => alive(task.generation) && active === task && callbacks.current(task.context);
    try {
      const ack = await transport.cancel();
      return current() ? ack : { status: 'stale_acknowledgement' };
    } catch (error) {
      task.cancelling = false;
      if (!current()) {
        transport.reportCleanup?.(error);
        return { status: 'stale_acknowledgement' };
      }
      throw error;
    }
  }
  function dispose() {
    // Cancellation is a request, not a guarantee of rollback. A late response
    // after unmount is ignored; persisted state is re-read on the next mount.
    if (active) void cancel().catch((error) => transport.reportCleanup?.(error));
    mounted = false;
    generation++;
    active = null;
    unsubscribe?.();
    unsubscribe = null;
    transport.dispose?.();
  }
  async function run(payload: WorkerData, background = false): Promise<WorkerData | undefined> {
    if (!mounted || active) {
      if (background) throw Error('Worker indisponible ou déjà occupé ; aucune écriture confirmée.');
      return;
    }
    const task = { id: ++sequence, generation, context: callbacks.capture(), cancelling: false };
    active = task;
    const accepts = () => alive(task.generation) && active === task && callbacks.current(task.context);
    callbacks.busy(true, background);
    if (!background) callbacks.start(payload);
    try {
      const value = await transport.request(payload);
      if (!accepts()) {
        if (background) throw Error('Réponse périmée : la sélection ou la fenêtre a changé.');
        return;
      }
      if (background || callbacks.result(value, payload, task.context)) return value;
    } catch (error) {
      if (background) throw error;
      if (accepts()) callbacks.error(error, payload);
    } finally {
      if (alive(task.generation) && active === task) {
        active = null;
        callbacks.busy(false, background);
      }
    }
  }
  const perform = (payload: WorkerData) => run(payload);
  async function background(payload: WorkerData): Promise<WorkerData> {
    const running = run(payload, true);
    copying = Promise.allSettled([copying, running]).then(() => {});
    const value = await running;
    if (!value) throw Error('Aucune réponse du worker ; écriture non confirmée.');
    return value;
  }
  /** Ends with the background writes already sent: what the person asked meanwhile can start. */
  const settled = () => copying;
  return { mount, dispose, perform, background, settled, cancel, alive };
}
