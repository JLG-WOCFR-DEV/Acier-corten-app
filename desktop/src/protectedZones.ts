import type { Rect } from './RectInputs';

/** Protected drawing zones, shared by the junction, AI retouch and reinforcement search tools. */
export type ProtectedZones = { key: string; zones: Rect[] };

/** Zones belong to one project and panel: another one starts with none. */
export const protectedZonesKey = (path: string | undefined, panel: number) => (path ? `${path}\u0000${panel}` : '');

/** The zones drawn for this project and panel, whichever tool drew them. */
export function zonesFor(state: ProtectedZones, key: string): Rect[] {
  return key && state.key === key ? state.zones : [];
}
