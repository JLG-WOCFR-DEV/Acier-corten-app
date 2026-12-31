/** Simulated answers of `preview_format`, for the model tests and the browser recipe. */
export const hole = { panel: 1, kind: 'hole', rect_mm: [20, 20, 12, 12], x: 'left', y: 'top', position_mm: null };
const svg = ([w, h]) =>
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}"><path fill="black" fill-rule="evenodd" d="M0 0H${w}V${h}H0ZM60 60V${h - 60}H${w - 60}V60Z"/></svg>`;
const figures = {
  metal_area_mm2: 5e5,
  mass_kg: 12,
  cut_length_mm: 9000,
  geometry_status: 'review_required',
  verdict: { status: 'ok', label: 'Découpable selon les seuils provisoires' },
  findings: [],
};
const edges = ([x, y, w, h], [width, height]) => ({ left: x, top: y, right: width - x - w, bottom: height - y - h });

/** A narrow format whose drawing no longer holds in the wind. */
export const windy = {
  verdict: { status: 'blocked', label: 'Non découpable selon les seuils provisoires' },
  findings: [
    { code: 'THIN_METAL', severity: 'warning', message: 'Métal étroit à vérifier.', blocking: false },
    { code: 'WIND_YIELD', severity: 'warning', message: 'La flexion dépasse la limite élastique.', blocking: true },
  ],
};

export function formatPreview({ width_mm, height_mm, mode, locks = [hole] }) {
  const before = [900, 1800],
    after = [width_mm, height_mm];
  const rows = locks.map((lock) => {
    const [x, y, w, h] = lock.rect_mm;
    const move = (side, start, i) => (side === 0 ? start : start + (after[i] - before[i]) / (side === 1 ? 2 : 1));
    const placed = lock.position_mm ?? [
      move(['left', 'center', 'right'].indexOf(lock.x), x, 0),
      move(['top', 'center', 'bottom'].indexOf(lock.y), y, 1),
    ];
    const rect = [...placed, w, h];
    return {
      ...lock,
      new_rect_mm: rect,
      problem: placed[0] < 0 || placed[0] + w > after[0] ? 'outside' : null,
      edges_before_mm: edges(lock.rect_mm, before),
      edges_after_mm: edges(rect, after),
      clearance_before_mm: lock.kind === 'hole' ? 20 : null,
      clearance_after_mm: lock.kind === 'hole' ? 20 : null,
    };
  });
  const applicable = rows.every((row) => !row.problem);
  const frame = { left: 60, top: 60, right: 60, bottom: 60 };
  return {
    schema_version: 1,
    purpose: 'format_preview_not_applied',
    base_revision: 'revision-1',
    mode,
    before_mm: before,
    after_mm: after,
    applicable,
    locks: rows,
    panels: [
      {
        panel: 1,
        before: figures,
        after: applicable ? { ...figures, mass_kg: 12.4, ...(width_mm < 600 ? windy : {}) } : null,
        before_svg: svg(before),
        after_svg: applicable ? svg(after) : null,
        drawing: applicable
          ? {
              frame_before_mm: frame,
              frame_after_mm: frame,
              scale: 1,
              cut_openings: 0,
              dropped_openings: 0,
              merged_openings: 0,
            }
          : null,
      },
    ],
  };
}

export function seriesPreview(series) {
  const [row] = formatPreview({ width_mm: 900, height_mm: 1800, mode: 'crop' }).panels;
  const gap = series.post_width_mm ? series.post_width_mm + 2 * series.play_mm : series.play_mm;
  const width = series.panels * 900 + (series.panels - 1) * gap;
  const same = (index) => (series.layout === 'repeat' ? 0 : series.layout === 'mirror' ? index % 2 : index);
  const indexes = Array.from({ length: series.panels }, (_, index) => index);
  return {
    ...formatPreview({ width_mm: 900, height_mm: 1800, mode: 'crop', locks: [] }),
    panels: indexes.map((index) => ({ ...row, panel: index + 1 })),
    assembly_svg: svg([width, 1800]),
    series: {
      ...series,
      gap_mm: gap,
      assembly_width_mm: width,
      pieces: indexes.map((index) => ({
        mark: `P${index + 1}`,
        panel: index + 1,
        same_as: same(index) === index ? null : `P${same(index) + 1}`,
      })),
    },
  };
}
