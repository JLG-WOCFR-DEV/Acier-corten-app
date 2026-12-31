import type { Rect } from './RectInputs';

/** A painted polygon zone: 3 to 64 vertices [x, y] in drawing millimetres (origin top-left, Y down). */
export type PaintedZone = [number, number][];
/** Either a legacy axis-aligned rectangle [x, y, w, h] or a painted polygon [[x, y], ...]. */
export type ProtectedZone = Rect | PaintedZone;
export type ReadonlyZone = readonly number[] | readonly (readonly number[])[];

export const MAX_POLYGON_VERTICES = 64;

/** Protected drawing zones, shared by the junction, AI retouch, composition and reinforcement tools. */
export type ProtectedZones = { key: string; zones: ProtectedZone[] };

/** Zones belong to one project and panel: another one starts with none. */
export const protectedZonesKey = (path: string | undefined, panel: number) => (path ? `${path}\u0000${panel}` : '');

/** The zones drawn for this project and panel, whichever tool drew them. */
export function zonesFor(state: ProtectedZones, key: string): ProtectedZone[] {
  return key && state.key === key ? state.zones : NO_ZONES;
}

// One empty list for every render: a new one each time would look like a change of zones.
const NO_ZONES: ProtectedZone[] = [];

export function isPolygonZone(zone: unknown): zone is readonly (readonly number[])[] {
  return Array.isArray(zone) && zone.length > 0 && Array.isArray(zone[0]);
}

export function polygonArea(pts: readonly (readonly number[])[]): number {
  let twice = 0;
  for (let i = 0; i < pts.length; i++) {
    const [x1, y1] = pts[i];
    const [x2, y2] = pts[(i + 1) % pts.length];
    twice += x1 * y2 - x2 * y1;
  }
  return Math.abs(twice) / 2;
}

export function isValidZone(zone: ReadonlyZone): boolean {
  if (isPolygonZone(zone)) {
    return (
      zone.length >= 3 &&
      zone.length <= MAX_POLYGON_VERTICES &&
      zone.every(
        (point) =>
          point.length === 2 &&
          Number.isFinite(point[0]) &&
          Number.isFinite(point[1]) &&
          point[0] >= 0 &&
          point[1] >= 0,
      ) &&
      polygonArea(zone) > 1e-3
    );
  }
  return zone.length === 4 && zone.every(Number.isFinite) && zone[2] > 0 && zone[3] > 0;
}

export function zoneCentroid(zone: ReadonlyZone): [number, number] {
  if (!isPolygonZone(zone)) return [zone[0] + zone[2] / 2, zone[1] + zone[3] / 2];
  let cx = 0,
    cy = 0;
  for (const [x, y] of zone) {
    cx += x;
    cy += y;
  }
  return [cx / zone.length, cy / zone.length];
}

export function zoneSvgPoints(pts: readonly (readonly number[])[]): string {
  return pts.map(([x, y]) => `${x},${y}`).join(' ');
}

function sameZone(a: ReadonlyZone, b: ReadonlyZone): boolean {
  if (isPolygonZone(a) || isPolygonZone(b)) {
    if (!isPolygonZone(a) || !isPolygonZone(b) || a.length !== b.length) return false;
    return a.every((pt, i) => pt.length === b[i].length && pt[0] === b[i][0] && pt[1] === b[i][1]);
  }
  return a.length === b.length && a.every((value, n) => value === b[n]);
}

/** True when two lists protect the same rectangles or painted polygons in the same order. */
export function sameZones(a: readonly ReadonlyZone[] | undefined | null, b: readonly ReadonlyZone[]) {
  const left = a ?? [];
  return left.length === b.length && left.every((zone, i) => sameZone(zone, b[i]));
}
