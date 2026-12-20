import type { Rect } from './RectInputs';

/** Protected drawing zones, shared by the junction, AI retouch and reinforcement search tools. */
export type ProtectedZones = { key: string; zones: Rect[] };

/** Zones belong to one project and panel: another one starts with none. */
export const protectedZonesKey = (path: string | undefined, panel: number) => (path ? `${path}\u0000${panel}` : '');

/** The zones drawn for this project and panel, whichever tool drew them. */
export function zonesFor(state: ProtectedZones, key: string): Rect[] {
  return key && state.key === key ? state.zones : NO_ZONES;
}

// One empty list for every render: a new one each time would look like a change of zones.
const NO_ZONES: Rect[] = [];

/** True when two lists protect the same rectangles in the same order; a proposal records its own. */
export function sameZones(a: readonly (readonly number[])[] | undefined | null, b: readonly (readonly number[])[]) {
  const left = a ?? [];
  return (
    left.length === b.length &&
    left.every((rect, i) => rect.length === b[i].length && rect.every((value, n) => value === b[i][n]))
  );
}
