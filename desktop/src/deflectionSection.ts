/** Figures and cut lines read from the displacement field of a run. The display amplification never enters here. */
import type { Point3, ViewData } from './plateGeometry';

export type Direction = 'x' | 'y';
/** Along the cut line: place in millimetres and displacement across the sheet. */
export type SectionPoint = { at: number; uz: number };
/** One stretch of metal the line goes through; a gap between two stretches is an opening. */
export type SectionRun = SectionPoint[];

export type DisplacementPeak = { position_mm: Point3; displacement_mm: Point3; total_mm: number };

/** Null when the run carries no usable displacement at every node: nothing is drawn from a partial field. */
export function displacementPeaks(data: ViewData): { total: DisplacementPeak; normal: DisplacementPeak } | null {
  const { positions_mm: nodes, displacements_mm: moves } = data;
  if (data.kind !== 'result' || !nodes?.length || moves?.length !== nodes.length) return null;
  let total = 0,
    normal = 0;
  const length = (i: number) => Math.hypot(moves[i][0], moves[i][1], moves[i][2]);
  for (let i = 0; i < moves.length; i++) {
    if (!moves[i].every(Number.isFinite)) return null;
    if (length(i) > length(total)) total = i;
    if (Math.abs(moves[i][2]) > Math.abs(moves[normal][2])) normal = i;
  }
  const at = (i: number) => ({ position_mm: nodes[i], displacement_mm: moves[i], total_mm: length(i) });
  return { total: at(total), normal: at(normal) };
}

/** The sheet stays in its plane: what the solver leaves across it is rounding, not a deflection. */
export const staysInPlane = (peaks: { total: DisplacementPeak; normal: DisplacementPeak }) =>
  Math.abs(peaks.normal.displacement_mm[2]) <= 1e-6 * peaks.total.total_mm;

/** Displacement across the sheet where the metal meets a straight line along `direction`, at `place` on the other axis. */
export function section(data: ViewData, direction: Direction, place: number): SectionRun[] {
  const { positions_mm: nodes, displacements_mm: moves, triangles } = data;
  if (!nodes || !moves || !triangles) return [];
  const along = direction === 'x' ? 0 : 1,
    across = 1 - along;
  const pieces: [SectionPoint, SectionPoint][] = [];
  for (const triangle of triangles) {
    const side = triangle.map((n) => nodes[n][across] - place);
    if (Math.min(...side) > 0 || Math.max(...side) < 0) continue;
    const found: SectionPoint[] = [];
    for (let i = 0; i < 3; i++) {
      const j = (i + 1) % 3,
        a = triangle[i],
        b = triangle[j];
      if (side[i] === 0) found.push({ at: nodes[a][along], uz: moves[a][2] });
      if (side[i] * side[j] < 0) {
        const t = side[i] / (side[i] - side[j]);
        found.push({
          at: nodes[a][along] + t * (nodes[b][along] - nodes[a][along]),
          uz: moves[a][2] + t * (moves[b][2] - moves[a][2]),
        });
      }
    }
    if (found.length < 2) continue;
    found.sort((a, b) => a.at - b.at);
    pieces.push([found[0], found[found.length - 1]]);
  }
  pieces.sort((a, b) => a[0].at - b[0].at || a[1].at - b[1].at);
  const runs: SectionRun[] = [];
  for (const [start, end] of pieces) {
    const run = runs[runs.length - 1],
      last = run?.[run.length - 1];
    if (!last || start.at > last.at + 1e-6) runs.push([start, end]);
    else if (end.at > last.at + 1e-9) run.push(end);
  }
  return runs;
}

/** The stretch of metal holding `at`, and how long it is. */
export const runAt = (runs: readonly SectionRun[], at: number) =>
  runs.find((run) => run[0].at - 1e-6 <= at && at <= run[run.length - 1].at + 1e-6);
export const runLength = (run: SectionRun | undefined) => (run ? run[run.length - 1].at - run[0].at : 0);

/** The cut that follows the metal holding the point: the longer of the two stretches that meet there. */
export function connectedDirection(data: ViewData, [x, y]: Point3): Direction {
  return runLength(runAt(section(data, 'x', y), x)) >= runLength(runAt(section(data, 'y', x), y)) ? 'x' : 'y';
}

/** Factor that brings the largest displacement to a tenth of the panel; the same as the caption announces. */
export function examinationScale(data: ViewData) {
  const size = Math.max(data.width_mm, data.height_mm);
  return Math.max(1, Math.min(1000, Math.round((0.1 * size) / (data.max_displacement_mm || 1))));
}

/** Below one pixel of a 500-pixel panel, the true shape cannot be told from a flat sheet. */
export const invisibleAtTrueScale = (displacementMm: number, sizeMm: number) => displacementMm < sizeMm / 500;
