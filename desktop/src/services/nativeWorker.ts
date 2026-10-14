import { invoke } from '@tauri-apps/api/core';
import { listen } from '@tauri-apps/api/event';
import { recordDebug } from '../debugLog';
import { createEffectWorkerTransport } from './workerService';
import { createCorrelatedWorkerDriver } from './correlatedWorker';
import { createScheduledWorkerDriver } from './workerScheduler';

// The promise owns the physical lock, so interrupting a frontend fiber cannot
// unlock an unfinished Python operation or start a second request after remount.
const reportProtocol = () => recordDebug('error', 'Réponse ou événement du moteur non confirmé.');
const nativeDriver = createScheduledWorkerDriver(
  createCorrelatedWorkerDriver(
    {
      request: (payload, requestId) => invoke<unknown>('request', { payload, requestId }),
      cancel: (requestId) => invoke<unknown>('cancel', { requestId }),
      listen: (receive) => listen<unknown>('worker-progress', (event) => receive(event.payload)),
    },
    reportProtocol,
  ),
);

export function createNativeWorkerTransport() {
  return createEffectWorkerTransport(nativeDriver, () =>
    recordDebug('error', 'Fermeture ou événement du moteur non confirmé.'),
  );
}
