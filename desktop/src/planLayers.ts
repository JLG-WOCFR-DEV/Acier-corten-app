import { cuttingFindingTitle } from './cuttingFindings.ts';
import { bridgeContours } from './bridgeSnap.ts';
import type { DrawingPoint } from './drawingTools';
import { isValidZone, type ReadonlyZone } from './protectedZones.ts';

/** What the 2D plan shows over the metal, on request. The drawing and the exported files never change. */
export type PlanLayers = {
  /** Black metal on white voids: every overlay stays readable without its colour. */
  mono: boolean;
  cuts: boolean;
  reserves: boolean;
  protections: boolean;
  risk: boolean;
  loupe: boolean;
};
export const DEFAULT_LAYERS: PlanLayers = {
  mono: false,
  cuts: false,
  reserves: false,
  protections: true,
  risk: true,
  loupe: true,
};
export const LAYERS_KEY = 'oxypanel.planLayers';

export function readLayers(raw: string | null): PlanLayers {
  try {
    const saved = JSON.parse(raw ?? '{}');
    const entries = Object.entries(DEFAULT_LAYERS).map(([key, value]) => [
      key,
      typeof saved?.[key] === 'boolean' ? saved[key] : value,
    ]);
    return Object.fromEntries(entries) as PlanLayers;
  } catch {
    return DEFAULT_LAYERS;
  }
}

/** The path data of a panel drawn by oxypanel.svg.write_svg, in drawing millimetres. */
export function metalPath(svg: string | null | undefined): string {
  return [...(svg ?? '').matchAll(/<path\b[^>]*\sd="([^"]*)"/g)].map((match) => match[1]).join(' ');
}

export type Zone = ReadonlyZone;
/** Rectangles [X, Y, width, height] or painted polygons [[X, Y], ...] that can be drawn. */
export const drawableZones = (zones: readonly Zone[] | null | undefined): Zone[] =>
  (zones ?? []).filter((zone) => isValidZone(zone));

/** Where to write the sign of a change: the middle of its largest pieces. */
export function changePlaces(svg: string | null | undefined, limit = 8): DrawingPoint[] {
  return bridgeContours(svg ?? '')
    .map((ring) => {
      const x = ring.map((point) => point.x),
        y = ring.map((point) => point.y);
      const [left, right, top, bottom] = [Math.min(...x), Math.max(...x), Math.min(...y), Math.max(...y)];
      return { x: (left + right) / 2, y: (top + bottom) / 2, size: (right - left) * (bottom - top) };
    })
    .sort((a, b) => b.size - a.size)
    .slice(0, limit)
    .map(({ x, y }) => ({ x, y }));
}

type Finding = {
  code?: unknown;
  message?: unknown;
  position_mm?: number[] | null;
  evidence?: Record<string, unknown> | null;
};
const OPENINGS = ['SMALL_CUTOUT', 'CUTOUT_NECK', 'CUTOUT_TIP', 'NARROW_SLOT'];
const METAL = ['THIN_METAL', 'CLOSE_CUTS', 'LONG_BRIDGE', 'EROSION_DISCONNECTION', 'DISCONNECTED_METAL'];
const positive = (value: unknown) => (typeof value === 'number' && Number.isFinite(value) && value > 0 ? value : null);

export type LocalWidth = {
  /** What the width crosses: metal between two cuts, or an opening. */
  across: 'metal' | 'opening';
  /** Null: the analysis found the place but no width there. A mean is not a local width. */
  widthMm: number | null;
  meanMm: number | null;
  minimumMm: number | null;
  provisional: boolean;
};

/** The width a finding is about, or null when it is not about a width. */
export function localWidth(finding: Finding): LocalWidth | null {
  const code = String(finding.code);
  const across = OPENINGS.includes(code) ? 'opening' : METAL.includes(code) ? 'metal' : null;
  if (!across) return null;
  const evidence = finding.evidence ?? {};
  return {
    across,
    widthMm:
      positive(evidence.measured_width_mm) ??
      positive(evidence.measured_gap_mm) ??
      (across === 'opening' ? positive(evidence.inscribed_width_mm) : null),
    meanMm: positive(evidence.mean_width_mm),
    minimumMm: positive(evidence.threshold_mm),
    provisional: evidence.rule_status !== 'confirmed',
  };
}

function nearestEdge(point: DrawingPoint, rings: DrawingPoint[][]) {
  let best = { x: 0, y: 0, distance: Infinity };
  for (const ring of rings) {
    let a = ring[ring.length - 1];
    for (const b of ring) {
      const dx = b.x - a.x,
        dy = b.y - a.y;
      const length2 = dx * dx + dy * dy;
      const t = length2 ? Math.min(1, Math.max(0, ((point.x - a.x) * dx + (point.y - a.y) * dy) / length2)) : 0;
      const x = a.x + t * dx,
        y = a.y + t * dy;
      const distance = Math.hypot(point.x - x, point.y - y);
      if (distance < best.distance) best = { x, y, distance };
      a = b;
    }
  }
  return best;
}

/** The two edges a measured width joins, when the drawing confirms it: `centre` halfway between two edges, that far
 * apart. Otherwise null: the value is still shown, without arrows that would point at the wrong place. */
export function measuredChord(
  centre: DrawingPoint,
  widthMm: number,
  rings: DrawingPoint[][],
): [DrawingPoint, DrawingPoint] | null {
  const tolerance = Math.max(0.02, widthMm * 0.02);
  const near = nearestEdge(centre, rings);
  if (Math.abs(near.distance - widthMm / 2) > tolerance) return null;
  const across = { x: 2 * centre.x - near.x, y: 2 * centre.y - near.y };
  if (nearestEdge(across, rings).distance > tolerance) return null;
  return [{ x: near.x, y: near.y }, across];
}

/** Side of the square shown by the magnifier, in millimetres: the measured place with its surroundings. */
export function loupeSpan(width: LocalWidth | null, panelMm: number): number {
  const wanted = Math.max(5 * (width?.minimumMm ?? 0), 4 * (width?.widthMm ?? 0), 24);
  return Math.min(wanted, panelMm);
}

const millimetres = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 2 });
export const inMillimetres = (value: number) => `${millimetres.format(value)} mm`;
export const TO_MEASURE = 'À mesurer';

/** One sentence for the finding just selected: its number, its name and its local width. */
export function findingSummary(finding: Finding, index: number): string {
  // A place read by the laser inspection is not one of the numbered findings.
  if (finding.code === 'LASER_ZONE') return `Zone inspectée : ${finding.message ?? ''}`;
  const width = localWidth(finding);
  const measure = width ? ` · ${width.widthMm === null ? TO_MEASURE : inMillimetres(width.widthMm)}` : '';
  return `Observation ${index + 1} : ${cuttingFindingTitle(String(finding.code))}${measure}`;
}
