// Pure production functions: a successful table can still leave the UI waiting forever.
import { reachToRequest, estimateGaps, gapsReport, summarizeGaps } from '../../../desktop/src/motifGaps.ts';

const scale = 0.576;
const thresholds = { bridge_mm: 20, border_mm: 20, hole_mm: 15, provisional: true };
const table = {
  motif: 'metal', thresholds, reach: reachToRequest(null, scale), truncated: false, pieces: 1, islands: 0,
  cutouts: { count: 0, bounds: [], width: [], outline_gap: null, outline_point: null },
  pairs: { count: 0, first: [], second: [], gap: [], point: [] },
};
const estimate = estimateGaps(table, { scale, x: 0, y: 0 }, {
  panels: 1, panel_width_mm: 576, panel_height_mm: 288, gap_mm: 0,
}, thresholds);
console.log(JSON.stringify({
  scale, requestedReach: table.reach, physicalReach: table.reach * scale,
  threshold: thresholds.bridge_mm, covered: estimate.covered,
  nextRequest: reachToRequest(table, scale),
  report: gapsReport(summarizeGaps(estimate), thresholds, table),
}, null, 2));
