import { useRef, useState } from 'react';
import { createDiagnosticRefresh, emptyDiagnostic, runtimeDiagnostic } from '../machineCapabilitiesModel';
import { runtimeIdentity } from '../services/desktopService';
import type { Data } from '../workbench/types';

/** Machine capabilities (Gmsh, Docker, solvers) and the interface/engine identity, refreshed on demand. */
export function useMachineDiagnostic(perform: (payload: Data) => Promise<Data | undefined>) {
  const [state, setState] = useState(emptyDiagnostic);
  // The latest perform is read at refresh time; the refresh function itself stays stable.
  const probe = useRef<() => Promise<Data | undefined>>(() => perform({ operation: 'doctor' }));
  probe.current = () =>
    runtimeDiagnostic(
      () => perform({ operation: 'doctor' }),
      () => runtimeIdentity(),
    );
  const [refreshCapabilities] = useState(() => createDiagnosticRefresh(() => probe.current(), setState));
  return { capabilities: state.diagnostic, diagnosing: state.phase === 'loading', refreshCapabilities };
}
