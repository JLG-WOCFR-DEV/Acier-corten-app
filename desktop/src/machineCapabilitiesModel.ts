type Probe = { available?: unknown; reason?: unknown; detail?: unknown; image?: unknown };
type WorkerRuntime = {
  version?: string | null;
  package?: string;
  executable?: string;
  state?: string;
  release_id?: string | null;
  expected_desktop?: string;
  detail?: string;
};
type UIRuntime = { version?: string; executable?: string | null };
export type MachineDiagnostic = {
  host?: { system?: string; architecture?: string };
  gmsh?: Probe;
  docker?: Probe;
  solvers?: Record<string, Probe>;
  worker_runtime?: WorkerRuntime;
  ui_runtime?: UIRuntime;
};

// Keep the native interface identity visible even if its Python worker fails.
export async function runtimeDiagnostic(
  worker: () => Promise<MachineDiagnostic | undefined>,
  ui: () => Promise<UIRuntime>,
): Promise<MachineDiagnostic | undefined> {
  const [w, u] = await Promise.allSettled([Promise.resolve().then(worker), Promise.resolve().then(ui)]);
  const diagnostic = w.status === 'fulfilled' ? w.value : undefined;
  return u.status === 'fulfilled' ? { ...diagnostic, ui_runtime: u.value } : diagnostic;
}
export function installationStatus(diagnostic: MachineDiagnostic | null): { label: string; warning: boolean } {
  const worker = diagnostic?.worker_runtime,
    ui = diagnostic?.ui_runtime;
  if (worker?.state === 'invalid')
    return { label: 'Installation altérée ou incohérente. Réinstallez une version vérifiée.', warning: true };
  if (worker?.version && ui?.version && worker.version !== ui.version)
    return {
      label: 'Versions de l’interface et du moteur différentes. Fermez puis relancez l’application installée.',
      warning: true,
    };
  if (worker?.state === 'verified' && worker.expected_desktop && ui?.executable) {
    if (worker.expected_desktop !== ui.executable)
      return {
        label: 'Interface et moteur issus d’installations différentes. Vérifiez le lanceur et ACIER_CORTEN_PYTHON.',
        warning: true,
      };
    if (worker.version && ui.version)
      return {
        label: 'Interface et moteur associés à la même installation ; fichiers installés vérifiés.',
        warning: false,
      };
  }
  if (worker?.state === 'unversioned')
    return {
      label: 'Moteur hors installation versionnée. Provenance non attestée par un manifeste de version.',
      warning: false,
    };
  return { label: 'Association de l’interface et du moteur non vérifiée.', warning: false };
}
export type CapabilityRow = {
  id: string;
  name: string;
  state: 'available' | 'unavailable' | 'unknown';
  label: string;
  reason?: unknown;
  detail: string;
};
export function capabilityRows(diagnostic: MachineDiagnostic | null): CapabilityRow[] {
  const probes: [string, string, Probe | undefined][] = [
    ['gmsh', 'Gmsh', diagnostic?.gmsh],
    ['docker', 'Docker', diagnostic?.docker],
    ['aster', 'Code_Aster', diagnostic?.solvers?.aster],
    ['calculix', 'CalculiX', diagnostic?.solvers?.calculix],
  ];
  return probes.map(([id, name, probe]) => {
    const state = probe?.available === true ? 'available' : probe?.available === false ? 'unavailable' : 'unknown';
    let label = state === 'available' ? 'Disponible localement' : state === 'unknown' ? 'Non vérifié' : 'Indisponible';
    if (state === 'unavailable') {
      if (probe?.reason === 'native_linux_x86_required') label = 'Linux x86 nécessaire';
      else if (probe?.reason === 'image_missing') label = 'Image du solveur indisponible';
      else if (probe?.reason === 'docker_unavailable') label = 'Docker inaccessible';
    }
    return {
      id,
      name,
      state,
      label,
      reason: state === 'unavailable' ? probe?.reason : undefined,
      detail: [
        typeof probe?.detail === 'string' ? probe.detail : '',
        typeof probe?.image === 'string' ? `Image : ${probe.image}` : '',
      ]
        .filter(Boolean)
        .join('\n'),
    };
  });
}

export type DiagnosticState = { phase: 'idle' | 'loading' | 'ready' | 'error'; diagnostic: MachineDiagnostic | null };
export const emptyDiagnostic: DiagnosticState = { phase: 'idle', diagnostic: null };
// Shared by the application and browser recipe. One request at a time; an old
// successful result is removed before querying and never restored on failure.
export function createDiagnosticRefresh(
  probe: () => Promise<MachineDiagnostic | undefined>,
  publish: (state: DiagnosticState) => void,
) {
  let pending: Promise<void> | null = null;
  return function refresh(): Promise<void> {
    if (pending) return pending;
    publish({ phase: 'loading', diagnostic: null });
    pending = Promise.resolve()
      .then(probe)
      .then(
        (value) => {
          const valid = !!value && typeof value === 'object' && !Array.isArray(value);
          publish({ phase: valid ? 'ready' : 'error', diagnostic: valid ? value : null });
        },
        () => publish({ phase: 'error', diagnostic: null }),
      )
      .finally(() => {
        pending = null;
      });
    return pending;
  };
}
