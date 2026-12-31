import { sameZones, type ReadonlyZone } from './protectedZones.ts';

export type MillimetrePoint = { x: number; y: number };

/** A proposal can only be applied to the controls which produced its preview. */
export function proposalMatches(
  proposal: Record<string, any> | null,
  panel: number,
  operation: string,
  points: { x: number; y: number; x2: number; y2: number; width: number; radius: number; amount: number },
  tolerance: number,
  zones: readonly ReadonlyZone[] = [],
) {
  if (!proposal || proposal.panel !== panel) return false;
  // Computed with other protected zones, the proposal no longer says what the drawing keeps: ask again.
  if (!sameZones(proposal.preserved_zones ?? proposal.parameters?.preserved_zones, zones)) return false;
  // A one-click finding repair carries its own steps: no gesture of the selected tool describes it.
  if (proposal.operation === 'reinforcement_set' && proposal.finding_repair) return true;
  // Tools with their own panel: the proposal carries their parameters and the preview shows exactly what applies.
  // Without these, a junction, an AI retouch or a reinforcement search could never be applied (recette 2.4).
  if (operation === 'reinforce_junction' || operation === 'ai_retouch') return proposal.operation === operation;
  if (operation === 'reinforcement_search')
    return proposal.operation === 'reinforcement_set' && Boolean(proposal.reinforcement_search);
  if (proposal.operation !== operation) return false;
  if (operation === 'retrace') return true;
  const p = proposal.parameters;
  if (operation === 'bridge_group')
    return (
      Array.isArray(p.bridges) &&
      (p.bridges.length > 0 || p.specks?.count > 0) &&
      p.bridges.every((b: Record<string, any>) => b.width_mm === points.width)
    );
  const at = (value: unknown, x: number, y: number) => Array.isArray(value) && value[0] === x && value[1] === y;
  if (operation === 'bridge')
    return at(p.start, points.x, points.y) && at(p.end, points.x2, points.y2) && p.width_mm === points.width;
  if (operation === 'thicken')
    return at(p.center, points.x, points.y) && p.radius_mm === points.radius && p.amount_mm === points.amount;
  if (operation === 'remove_hole') return at(p.center, points.x, points.y);
  return operation === 'simplify_contours' && p.tolerance_mm === tolerance;
}

/** What tracing the kept image again takes away; empty when nothing was corrected since. */
export function retraceLoss(corrections: number) {
  if (!(corrections > 0)) return '';
  return corrections === 1
    ? 'Une correction faite depuis l’import quittera le dessin.'
    : `${corrections} corrections faites depuis l’import quitteront le dessin.`;
}

export function gestureContext(path: string, panel: number, correction: string) {
  return `${path}\u0000${panel}\u0000${correction}`;
}

export function finishDrag(dropped: boolean, inside: boolean) {
  return !dropped && inside ? ('commit' as const) : ('drop' as const);
}

export function nudge(point: MillimetrePoint, key: string, step: number, width: number, height: number) {
  const delta =
    key === 'ArrowLeft'
      ? [-step, 0]
      : key === 'ArrowRight'
        ? [step, 0]
        : key === 'ArrowUp'
          ? [0, -step]
          : key === 'ArrowDown'
            ? [0, step]
            : null;
  if (!delta || !(step > 0) || !(width > 0) || !(height > 0)) return null;
  return {
    x: Math.min(width, Math.max(0, point.x + delta[0])),
    y: Math.min(height, Math.max(0, point.y + delta[1])),
  };
}
