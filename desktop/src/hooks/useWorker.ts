import { useEffect, useRef, useState } from 'react';
import { invoke } from '@tauri-apps/api/core';
import { listen } from '@tauri-apps/api/event';
import { createWorkerSession, type WorkerCallbacks, type WorkerData, type WorkerTransport } from '../workerSession';

const nativeTransport: WorkerTransport = {
  request: (payload) => invoke<WorkerData>('request', { payload }),
  cancel: () => invoke('cancel'),
  listen: (receive) => listen<WorkerData>('worker-progress', (event) => receive(event.payload)),
};
export function useWorker<Context>(
  native: boolean,
  callbacks: Omit<WorkerCallbacks<Context>, 'busy'>,
  transport = nativeTransport,
) {
  const [busy, setBusy] = useState(false);
  const latest = useRef(callbacks);
  latest.current = callbacks;
  const [session] = useState(() =>
    createWorkerSession(transport, {
      capture: () => latest.current.capture(),
      current: (context) => latest.current.current(context),
      busy: setBusy,
      start: (payload) => latest.current.start(payload),
      result: (value, payload, context) => latest.current.result(value, payload, context),
      error: (error, payload) => latest.current.error(error, payload),
      progress: (data) => latest.current.progress(data),
    }),
  );
  useEffect(() => {
    if (!native) return;
    session.mount();
    setBusy(false);
    return () => session.dispose();
  }, [native, session]);
  return {
    busy,
    perform: session.perform,
    background: session.background,
    cancel: session.cancel,
    alive: session.alive,
  };
}
