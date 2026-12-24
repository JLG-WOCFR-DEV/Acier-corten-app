import { useEffect, useRef, useState } from 'react';
import { createWorkerSession, type WorkerCallbacks, type WorkerData, type WorkerTransport } from '../workerSession';
import { createNativeWorkerTransport } from '../services/nativeWorker';
export function useWorker<Context>(
  native: boolean,
  callbacks: Omit<WorkerCallbacks<Context>, 'busy'> & { prepare?: (payload: WorkerData) => WorkerData },
  transport?: WorkerTransport,
) {
  const [busy, setBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const latest = useRef(callbacks);
  latest.current = callbacks;
  const [session] = useState(() =>
    createWorkerSession(transport ?? createNativeWorkerTransport(), {
      capture: () => latest.current.capture(),
      current: (context) => latest.current.current(context),
      busy: (value, background) => {
        setBusy(value);
        setSaving(value && background);
      },
      start: (payload) => latest.current.start(payload),
      result: (value, payload, context) => latest.current.result(value, payload, context),
      error: (error, payload) => latest.current.error(error, payload),
      progress: (data) => latest.current.progress(data),
      activity: (data) => latest.current.activity?.(data),
    }),
  );
  const [perform] = useState(
    () => (payload: WorkerData) => session.perform(latest.current.prepare?.(payload) ?? payload),
  );
  const [background] = useState(
    () => (payload: WorkerData) => session.background(latest.current.prepare?.(payload) ?? payload),
  );
  useEffect(() => {
    if (!native) return;
    session.mount();
    setBusy(false);
    setSaving(false);
    return () => session.dispose();
  }, [native, session]);
  return {
    busy,
    saving,
    perform,
    background,
    settled: session.settled,
    cancel: session.cancel,
    alive: session.alive,
  };
}
