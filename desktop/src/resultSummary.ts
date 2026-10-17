/** Read exclusively from the selected, verified run. Never use editable settings or a 3D cache. */
export const STANDARD_GRAVITY = 9.80665;
type Run = {
  id?: string;
  revision?: string;
  panel?: number;
  current?: boolean;
  read_error?: string | null;
  execution_status?: string;
  results?: Record<string, unknown> | null;
  data?: { case?: { thickness_mm?: number; loads?: { gravity_m_s2?: number[] } } } | null;
};
const finite = (value: unknown): number | null => (typeof value === 'number' && Number.isFinite(value) ? value : null);
const nonnegative = (value: unknown): number | null => {
  const n = finite(value);
  return n !== null && n >= 0 ? n : null;
};
export function summarizeRun(run: Run | null | undefined, unsaved = false) {
  const usable = !!run && !run.read_error && run.execution_status === 'completed' && !!run.results;
  const results = usable ? run!.results! : null;
  const mass = nonnegative(results?.mass_kg);
  const acceleration = run?.data?.case?.loads?.gravity_m_s2;
  const gravity =
    usable && Array.isArray(acceleration) && acceleration.length === 3 && acceleration.every((v) => finite(v) !== null)
      ? acceleration
      : null;
  return {
    id: run?.id ?? null,
    revision: run?.revision ?? null,
    panel: run?.panel ?? null,
    current: !!run?.current && !unsaved,
    usable,
    massKg: mass,
    weightN: mass === null ? null : mass * STANDARD_GRAVITY,
    thicknessMm: usable ? nonnegative(run?.data?.case?.thickness_mm) : null,
    displacementMm: nonnegative(results?.max_displacement_mm),
    stressMPa: nonnegative(results?.max_von_mises_MPa),
    gravityForceN: mass !== null && gravity ? gravity.map((value) => mass * value) : null,
  };
}
