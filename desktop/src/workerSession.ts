/** Single native worker with a mount generation and synchronous request lock. */
export type WorkerData = Record<string, any>;
export type WorkerTransport = {
  request: (payload: WorkerData) => Promise<WorkerData>;
  cancel: () => Promise<unknown>;
  listen: (receive: (data: WorkerData) => void) => Promise<() => void>;
};
export type WorkerCallbacks<Context> = {
  capture: () => Context;
  current: (context: Context) => boolean;
  busy: (value: boolean) => void;
  start: (payload: WorkerData) => void;
  result: (value: WorkerData, payload: WorkerData, context: Context) => boolean;
  error: (error: unknown, payload: WorkerData) => void;
  progress: (value: WorkerData) => void;
};

export function createWorkerSession<Context>(transport: WorkerTransport, callbacks: WorkerCallbacks<Context>) {
  let mounted = false,
    generation = 0,
    sequence = 0;
  let active: { id: number; generation: number; context: Context; cancelling: boolean } | null = null;
  let unsubscribe: (() => void) | null = null;
  function alive(token = generation) {
    return mounted && token === generation;
  }
  function mount() {
    if (mounted) return;
    mounted = true;
    const token = ++generation;
    void transport
      .listen((data) => {
        if (alive(token) && active) callbacks.progress(data);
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
    if (!active || active.cancelling) return;
    const task = active;
    task.cancelling = true;
    try {
      return await transport.cancel();
    } catch (error) {
      task.cancelling = false;
      throw error;
    }
  }
  function dispose() {
    // Cancellation is a request, not a guarantee of rollback. A late response
    // after unmount is ignored; persisted state is re-read on the next mount.
    if (active) void cancel().catch(() => {});
    mounted = false;
    generation++;
    active = null;
    unsubscribe?.();
    unsubscribe = null;
  }
  async function run(payload: WorkerData, background = false): Promise<WorkerData | undefined> {
    if (!mounted || active) {
      if (background) throw Error('Worker indisponible ou déjà occupé ; aucune écriture confirmée.');
      return;
    }
    const task = { id: ++sequence, generation, context: callbacks.capture(), cancelling: false };
    active = task;
    const accepts = () => alive(task.generation) && active === task && callbacks.current(task.context);
    callbacks.busy(true);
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
        callbacks.busy(false);
      }
    }
  }
  const perform = (payload: WorkerData) => run(payload);
  async function background(payload: WorkerData): Promise<WorkerData> {
    const value = await run(payload, true);
    if (!value) throw Error('Aucune réponse du worker ; écriture non confirmée.');
    return value;
  }
  return { mount, dispose, perform, background, cancel, alive };
}
