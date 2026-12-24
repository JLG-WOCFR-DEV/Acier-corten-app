/** One recorded situation, 25 % visible, judged as the engine does. */
export const situation = {
  name: 'Voisin debout',
  observer_distance_mm: 3000,
  observer_eye_mm: 1650,
  observer_offset_mm: 0,
  walk_mm: 0,
  target_distance_mm: 2000,
  target_width_mm: null,
  target_bottom_mm: 450,
  target_top_mm: 1200,
  target_offset_mm: 0,
  limit: null,
};
export function measured(change = {}) {
  const row = { ...situation, ...change },
    visible = change.visible_fraction ?? 0.25,
    margin = row.limit && (row.limit.sense === 'at_most' ? 1 : -1) * (row.limit.visible_percent - 100 * visible);
  return {
    ...row,
    visible_fraction: visible,
    verdict: !row.limit
      ? 'undefined'
      : margin >= row.limit.tolerance_points
        ? 'met'
        : margin < -row.limit.tolerance_points
          ? 'missed'
          : 'review',
    margin_points: margin,
    breakdown: { blocked_by_metal: 1 - visible, through_cutout: visible, through_gap: 0, around_frame: 0 },
    by_panel: [{ panel: 1, metal_ratio: 0.6, target_share: 1, visible_fraction: visible }],
    seen_from_offset_mm: row.observer_offset_mm,
    ...change,
  };
}
export function measurement(...changes) {
  const situations = changes.map(measured),
    ranks = ['undefined', 'met', 'review', 'missed'],
    verdict = situations.map((row) => row.verdict).sort((a, b) => ranks.indexOf(b) - ranks.indexOf(a))[0];
  return {
    current: true,
    stale_reason: null,
    revision_id: 'rev-1',
    measured_utc: '2026-12-24T10:00:00Z',
    verdict,
    least_favourable: 0,
    post_width_mm: 0,
    ground_clearance_mm: 0,
    situations,
    visible_fraction: situations[0].visible_fraction,
    occluded_fraction: 1 - situations[0].visible_fraction,
    metal_ratio: 0.6,
    scene: {},
  };
}
