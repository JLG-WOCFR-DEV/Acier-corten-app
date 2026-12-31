import type { ViewData } from './plateGeometry';

/** Closed interval along one axis, in mm. */
export type Interval = [number, number];
type Ring = number[][];

/** A-A cuts along X at a height; B-B cuts along Y at an abscissa. */
export type Axis = 'horizontal' | 'vertical';

export type SectionCut = {
  axis: Axis;
  /** Height (horizontal cut) or abscissa (vertical cut) of the cut line, in mm from the bottom-left corner (Y up, as in ViewData). */
  at_mm: number;
  /** Metal crossed by the cut: along X left to right, or along Y bottom to top. */
  metal: Interval[];
  /** Narrowest metal interval of the cut: the bridge most likely to bend. */
  narrowest: Interval | null;
  /** Metal under the targeted finding when the cut goes through it. */
  target: Interval | null;
};

export type DetailWindow = {
  axis: Axis;
  x0: number;
  x1: number;
  /** Metal of the section, clipped to the window. */
  metal: Interval[];
  /** The bridge the window frames. */
  bridge: Interval;
};

/** A finding the cuts aim at, in ViewData coordinates. */
export type CutTarget = { code: string; x_mm: number; y_mm: number; axis: Axis };

export type Cuts = {
  /** Height of A-A. */
  a_mm: number;
  /** Abscissa of B-B, or null when A-A already shows the thinnest metal. */
  b_mm: number | null;
  target: CutTarget | null;
};

export type ViewSheet = {
  width_mm: number;
  height_mm: number;
  thickness_mm: number;
  /** Front face, Y down for SVG, even-odd fill. */
  front: string;
  /** Back face: the front mirrored about the vertical axis. */
  back: string;
  /** Metal seen from above (projection on X) and from the side (projection on Y). */
  top: Interval[];
  side: Interval[];
  /** A-A, then B-B when there is one. */
  sections: SectionCut[];
  detail: DetailWindow | null;
};

function rings(data: ViewData): Ring[] {
  return (data.polygons ?? []).flatMap((polygon) => [polygon.outer, ...polygon.holes]);
}

function path(data: ViewData, mirror: boolean): string {
  const x = (value: number) => (mirror ? data.width_mm - value : value);
  return rings(data)
    .filter((ring) => ring.length >= 3)
    .map((ring) => 'M' + ring.map(([px, py]) => `${round(x(px))},${round(data.height_mm - py)}`).join('L') + 'Z')
    .join('');
}

function round(value: number) {
  return Math.round(value * 1000) / 1000;
}

/** Union of closed intervals, sorted. */
export function mergeIntervals(intervals: Interval[]): Interval[] {
  const sorted = intervals.filter(([a, b]) => b > a).sort((p, q) => p[0] - q[0]);
  const merged: Interval[] = [];
  for (const [a, b] of sorted) {
    const last = merged[merged.length - 1];
    if (last && a <= last[1]) last[1] = Math.max(last[1], b);
    else merged.push([a, b]);
  }
  return merged;
}

/**
 * Each polygon is connected, so its shadow on an axis is one interval:
 * the union of those shadows is what an edge view shows.
 */
function projection(data: ViewData, axis: 0 | 1): Interval[] {
  return mergeIntervals(
    (data.polygons ?? [])
      .filter((polygon) => polygon.outer.length)
      .map((polygon) => {
        const values = polygon.outer.map((point) => point[axis]);
        return [Math.min(...values), Math.max(...values)] as Interval;
      }),
  );
}

/**
 * Metal crossed by the horizontal line at height `at` (or the vertical line at
 * abscissa `at`). Outer rings and holes of a valid panel never overlap, so
 * even-odd pairing of the crossings is exact. A vertex exactly on the line
 * counts once (half-open rule on each edge).
 */
export function sectionAt(data: ViewData, at: number, axis: Axis = 'horizontal'): Interval[] {
  const [u, v] = axis === 'horizontal' ? [0, 1] : [1, 0];
  const crossings: number[] = [];
  for (const ring of rings(data)) {
    for (let index = 0; index < ring.length; index++) {
      const p = ring[index],
        q = ring[(index + 1) % ring.length];
      if (p[v] > at !== q[v] > at) crossings.push(p[u] + ((at - p[v]) * (q[u] - p[u])) / (q[v] - p[v]));
    }
  }
  crossings.sort((a, b) => a - b);
  const metal: Interval[] = [];
  for (let index = 0; index + 1 < crossings.length; index += 2) metal.push([crossings[index], crossings[index + 1]]);
  return mergeIntervals(metal);
}

function narrowest(metal: Interval[]): Interval | null {
  return metal.reduce<Interval | null>(
    (best, interval) => (!best || interval[1] - interval[0] < best[1] - best[0] ? interval : best),
    null,
  );
}

/** Length of the panel across the cut lines of an axis: the range of `at`. */
function across(data: ViewData, axis: Axis) {
  return axis === 'horizontal' ? data.height_mm : data.width_mm;
}

/**
 * The most informative cut along an axis: the one through the thinnest metal
 * (the bridge or tongue most likely to bend), the number of bridges crossed
 * breaking ties. Equivalent cuts form bands; the middle of the band nearest to
 * the middle of the panel is returned, so the cut never grazes an outline.
 */
function scan(data: ViewData, axis: Axis, samples: number) {
  const span = across(data, axis);
  const scores = Array.from({ length: samples - 1 }, (_, index) => {
    const at = (span * (index + 1)) / samples;
    const metal = sectionAt(data, at, axis);
    const thin = narrowest(metal);
    return { at, count: metal.length, thinnest: thin ? thin[1] - thin[0] : Infinity };
  });
  const thinnest = Math.min(...scores.map((score) => score.thinnest));
  if (!Number.isFinite(thinnest)) return { at: span / 2, thinnest };
  const thin = (score: (typeof scores)[number]) => Math.abs(score.thinnest - thinnest) <= 1e-9;
  const count = Math.max(...scores.filter(thin).map((score) => score.count));
  const best = scores.map((score) => thin(score) && score.count === count);
  let choice = span / 2,
    distance = Infinity;
  for (let start = 0; start < best.length; start++) {
    if (!best[start] || (start > 0 && best[start - 1])) continue;
    let end = start;
    while (end + 1 < best.length && best[end + 1]) end++;
    const middle = (scores[start].at + scores[end].at) / 2;
    if (Math.abs(middle - span / 2) < distance) {
      choice = middle;
      distance = Math.abs(middle - span / 2);
    }
  }
  return { at: choice, thinnest };
}

/** Height of the best horizontal cut, or abscissa of the best vertical one. */
export function chooseSection(data: ViewData, samples = 360, axis: Axis = 'horizontal'): number {
  return scan(data, axis, samples).at;
}

/** Findings worth a cut: metal that may bend, by how far it is past its limit. */
const TARGET_CODES = ['THIN_METAL', 'CLOSE_CUTS', 'CANTILEVER'];

type FindingLike = { code?: unknown; position_mm?: unknown; evidence?: unknown };

function ratio(value: unknown, limit: unknown) {
  return typeof value === 'number' && typeof limit === 'number' && value > 0 && limit > 0 ? value / limit : null;
}

/**
 * How far a finding is past its limit (> 1 is past it), comparable across
 * codes: threshold over measured width or gap, stress over yield strength.
 */
export function findingSeverity(finding: FindingLike): number {
  const evidence = (finding.evidence ?? {}) as Record<string, unknown>;
  const value =
    finding.code === 'THIN_METAL'
      ? ratio(evidence.threshold_mm, evidence.measured_width_mm ?? evidence.mean_width_mm)
      : finding.code === 'CLOSE_CUTS'
        ? ratio(evidence.threshold_mm, evidence.measured_gap_mm ?? evidence.min_gap_mm)
        : finding.code === 'CANTILEVER'
          ? ratio(evidence.stress_MPa, evidence.yield_MPa)
          : null;
  return value ?? 0;
}

/** The metal interval at `point` along a section, or the nearest one. */
function intervalAt(metal: Interval[], point: number): Interval | null {
  let best: Interval | null = null,
    distance = Infinity;
  for (const interval of metal) {
    const gap = Math.max(interval[0] - point, point - interval[1], 0);
    if (gap < distance) [best, distance] = [interval, gap];
  }
  return best;
}

/**
 * The most severe finding on metal that may bend, placed in ViewData
 * coordinates (findings are Y down), with the cut direction that crosses its
 * metal most narrowly.
 */
export function cutTarget(data: ViewData, findings: readonly FindingLike[] = []): CutTarget | null {
  const candidates = findings
    .filter((finding) => TARGET_CODES.includes(finding.code as string))
    .map((finding) => ({ finding, position: finding.position_mm, severity: findingSeverity(finding) }))
    .filter(
      ({ position }) =>
        Array.isArray(position) &&
        Number.isFinite(position[0]) &&
        Number.isFinite(position[1]) &&
        position[0] > 0 &&
        position[0] < data.width_mm &&
        position[1] > 0 &&
        position[1] < data.height_mm,
    );
  if (!candidates.length) return null;
  const { finding, position } = candidates.reduce((best, next) => (next.severity > best.severity ? next : best));
  const x = (position as number[])[0],
    y = data.height_mm - (position as number[])[1];
  const width = (interval: Interval | null) => (interval ? interval[1] - interval[0] : Infinity);
  const along = width(intervalAt(sectionAt(data, y, 'horizontal'), x));
  const up = width(intervalAt(sectionAt(data, x, 'vertical'), y));
  return { code: finding.code as string, x_mm: x, y_mm: y, axis: up < along ? 'vertical' : 'horizontal' };
}

/**
 * A-A through the targeted finding or the thinnest horizontal metal; B-B
 * through the targeted finding, or wherever a vertical cut finds thinner metal
 * than any horizontal one (a horizontal bridge).
 */
export function chooseCuts(data: ViewData, findings: readonly FindingLike[] = [], samples = 360): Cuts {
  const target = cutTarget(data, findings);
  const horizontal = scan(data, 'horizontal', samples),
    vertical = scan(data, 'vertical', samples);
  const a = target?.axis === 'horizontal' ? target.y_mm : horizontal.at;
  const b =
    target?.axis === 'vertical' ? target.x_mm : vertical.thinnest < horizontal.thinnest - 1e-9 ? vertical.at : null;
  return { a_mm: a, b_mm: b, target };
}

function section(data: ViewData, axis: Axis, at: number, target: CutTarget | null): SectionCut {
  const metal = sectionAt(data, at, axis);
  const [cut, along] = axis === 'horizontal' ? [target?.y_mm, target?.x_mm] : [target?.x_mm, target?.y_mm];
  const aimed = target?.axis === axis && Math.abs(cut! - at) <= 1e-6;
  return { axis, at_mm: at, metal, narrowest: narrowest(metal), target: aimed ? intervalAt(metal, along!) : null };
}

/**
 * Window of a section around its targeted or thinnest bridge, at true
 * proportions. It is at most 40 thicknesses wide so the thickness stays
 * readable; a bridge wider than the window is framed on the edge where it
 * meets a cut.
 */
export function detailWindow(section: SectionCut, length: number, thickness: number): DetailWindow | null {
  const bridge = section.target ?? section.narrowest;
  if (!bridge) return null;
  const [a, b] = bridge;
  const span = Math.min(length, Math.max(40 * thickness, 30), Math.max(2.5 * (b - a), 12 * thickness, 20));
  const fits = b - a <= 0.8 * span;
  // A wide bridge is framed where it meets a cut, not on the plate's outer edge.
  const center = fits ? (a + b) / 2 : a > 1e-9 ? a : b;
  const x0 = Math.max(0, Math.min(length - span, center - span / 2));
  const x1 = x0 + span;
  const metal = section.metal.map(([p, q]) => [Math.max(p, x0), Math.min(q, x1)] as Interval).filter(([p, q]) => q > p);
  return { axis: section.axis, x0, x1, metal, bridge };
}

export function viewSheet(data: ViewData, cuts: Cuts = chooseCuts(data)): ViewSheet {
  const sections = [section(data, 'horizontal', cuts.a_mm, cuts.target)];
  if (cuts.b_mm !== null) sections.push(section(data, 'vertical', cuts.b_mm, cuts.target));
  // The detail shows the targeted bridge, else the thinnest one of the sections drawn.
  const width = (cut: SectionCut) => (cut.narrowest ? cut.narrowest[1] - cut.narrowest[0] : Infinity);
  const focus =
    sections.find((cut) => cut.target) ?? sections.reduce((best, next) => (width(next) < width(best) ? next : best));
  return {
    width_mm: data.width_mm,
    height_mm: data.height_mm,
    thickness_mm: data.thickness_mm,
    front: path(data, false),
    back: path(data, true),
    top: projection(data, 0),
    side: projection(data, 1),
    sections,
    detail: detailWindow(focus, focus.axis === 'horizontal' ? data.width_mm : data.height_mm, data.thickness_mm),
  };
}

/** Readable millimetre values for dimensions: 0.1 mm below 100 mm, whole mm above. */
export function formatMm(value: number) {
  const digits = Math.abs(value) < 100 ? 1 : 0;
  return value.toLocaleString('fr-FR', { maximumFractionDigits: digits, minimumFractionDigits: 0 });
}

// Sheet layout, in sheet units: a fixed 1000-unit wide drawing that the
// screen scales to its column and the SVG export prints on an A3 width.
export const SHEET_WIDTH = 1000;
/** Printed width of the exported sheet: an A3 landscape page. */
export const PAPER_WIDTH_MM = 420;
const UNIT_MM = PAPER_WIDTH_MM / SHEET_WIDTH;
const FRAME = 12;
const MARGIN = 72;
const GAP = 48;
export const SECTION_HEIGHT = 18;
const DETAIL_WIDTH = 400;
const CARTOUCHE_WIDTH = 390;
const CARTOUCHE_HEIGHT = 150;
/** Room for the face: two faces and the left view side by side, at most this high. */
const FACE_ROOM_WIDTH = (SHEET_WIDTH - MARGIN - FRAME - 24 - 2 * GAP) / 2;
const FACE_ROOM_HEIGHT = 460;
/** ISO 5455 reductions and full size, as denominators. */
const SCALES = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000];

export type Box = { x: number; y: number; width: number; height: number };

/**
 * ISO 5456-2 first-angle symbol: a truncated cone seen from the front (a
 * trapezoid, its wide end towards the circles) to the right of the same cone
 * seen from its wide end (two concentric circles).
 */
export type ProjectionSymbol = {
  circles: { cx: number; cy: number; r: number }[];
  trapezoid: number[][];
  axis: { x1: number; x2: number; y: number };
};

export type SheetLayout = {
  width: number;
  height: number;
  /** Denominator of the face scale on the printed sheet (10 for 1:10). */
  scale: number;
  /** Sheet units per millimetre of panel, for every orthographic view. */
  s: number;
  frame: Box;
  face: Box;
  /** Left edge view: first angle draws it to the right of the face. */
  left: Box;
  /** View from above: first angle draws it below the face. */
  top: Box;
  back: Box;
  sections: { box: Box; sx: number }[];
  detail: { box: Box; d: number } | null;
  cartouche: Box;
  symbol: ProjectionSymbol;
};

/** Largest standard scale at which the face fits its room on the printed sheet. */
export function faceScale(width: number, height: number) {
  const fit = Math.min(FACE_ROOM_WIDTH / width, FACE_ROOM_HEIGHT / height) * UNIT_MM;
  return SCALES.find((denominator) => 1 / denominator <= fit + 1e-12) ?? SCALES[SCALES.length - 1];
}

export function projectionSymbol(x: number, y: number, size: number): ProjectionSymbol {
  const big = size / 2,
    small = size / 4,
    cy = y + big;
  const left = x + size + size * 0.4,
    right = left + size * 1.2;
  return {
    circles: [
      { cx: x + big, cy, r: big },
      { cx: x + big, cy, r: small },
    ],
    trapezoid: [
      [left, cy - big],
      [right, cy - small],
      [right, cy + small],
      [left, cy + big],
    ],
    axis: { x1: x - size * 0.15, x2: right + size * 0.15, y: cy },
  };
}

export function sheetLayout(sheet: ViewSheet, headerLines = 0): SheetLayout {
  const { width_mm: w, height_mm: h, thickness_mm: t } = sheet;
  const scale = faceScale(w, h);
  const s = 1 / scale / UNIT_MM;
  const edge = Math.max(t * s, 2);
  const face = { x: MARGIN, y: FRAME + 52 + headerLines * 14, width: w * s, height: h * s };
  const left = { x: face.x + face.width + GAP - edge / 2, y: face.y, width: edge, height: face.height };
  const back = { ...face, x: face.x + face.width + 2 * GAP };
  const top = { x: face.x, y: face.y + face.height + GAP - edge / 2, width: face.width, height: edge };

  const length = SHEET_WIDTH - MARGIN - FRAME - 20;
  let y = top.y + edge / 2 + 84;
  const sections = sheet.sections.map((cut) => {
    const box = { x: MARGIN, y, width: length, height: SECTION_HEIGHT };
    y += SECTION_HEIGHT + 64;
    return { box, sx: length / (cut.axis === 'horizontal' ? w : h) };
  });
  const block = y - 8;
  let bottom = block + 20;
  let detail: SheetLayout['detail'] = null;
  if (sheet.detail) {
    const d = DETAIL_WIDTH / (sheet.detail.x1 - sheet.detail.x0);
    detail = { box: { x: MARGIN, y: block + 48, width: DETAIL_WIDTH, height: t * d }, d };
    bottom = block + 48 + t * d + 30;
  }
  const cartouche = {
    x: SHEET_WIDTH - FRAME - 10 - CARTOUCHE_WIDTH,
    y: block - 16,
    width: CARTOUCHE_WIDTH,
    height: CARTOUCHE_HEIGHT,
  };
  const height = Math.max(bottom, cartouche.y + cartouche.height) + 10 + FRAME;
  return {
    width: SHEET_WIDTH,
    height,
    scale,
    s,
    frame: { x: FRAME, y: FRAME, width: SHEET_WIDTH - 2 * FRAME, height: height - 2 * FRAME },
    face,
    left,
    top,
    back,
    sections,
    detail,
    cartouche,
    symbol: projectionSymbol(cartouche.x + 12, cartouche.y + cartouche.height - 30, 22),
  };
}

/** What the title block says about the project, read from a project snapshot. */
export type SheetCaption = {
  project: string | null;
  panel: number;
  panels: number | null;
  material: string | null;
  grade: string | null;
  quantity: number | null;
  date: string;
};

type ProjectSnapshot = {
  project?: {
    name?: unknown;
    settings?: { panels?: unknown };
    mechanical?: { material?: { name?: unknown; grade?: unknown } };
    site?: { supports?: unknown; horizontal_stiffeners?: { count?: unknown; profile?: unknown } | null } | null;
  };
  dossier_inputs?: { quantity_state?: unknown; inputs?: { quantities?: { values?: unknown } | null } };
};

const text = (value: unknown) => (typeof value === 'string' && value.trim() ? value.trim() : null);

export function sheetCaption(snapshot: ProjectSnapshot | null | undefined, panel: number, today: Date): SheetCaption {
  const project = snapshot?.project;
  const material = project?.mechanical?.material;
  const panels = project?.settings?.panels;
  // Only a quantity saved for the current panel count belongs to this panel.
  const dossier = snapshot?.dossier_inputs;
  const values = dossier?.quantity_state === 'current' ? dossier.inputs?.quantities?.values : null;
  const quantity = Array.isArray(values) ? values[panel - 1] : null;
  return {
    project: text(project?.name),
    panel,
    panels: Number.isInteger(panels) ? (panels as number) : null,
    material: text(material?.name),
    grade: text(material?.grade),
    quantity: Number.isInteger(quantity) && quantity > 0 ? quantity : null,
    date: today.toLocaleDateString('fr-FR'),
  };
}

export type SheetStiffeners = { profile: string; heights_mm: number[] };

/** Horizontal stiffeners of the site block, drawn where the quick beam model puts them: `count`
 * axes splitting the panel height into `count + 1` equal spans, heights from the bottom. */
export function sheetStiffeners(
  snapshot: ProjectSnapshot | null | undefined,
  height_mm: number,
): SheetStiffeners | null {
  const block = snapshot?.project?.site?.horizontal_stiffeners;
  const count = block?.count;
  const profile = text(block?.profile);
  if (!(height_mm > 0) || !Number.isInteger(count) || (count as number) < 1 || (count as number) > 3 || !profile)
    return null;
  const spans = (count as number) + 1;
  return { profile, heights_mm: Array.from({ length: spans - 1 }, (_, i) => (height_mm * (i + 1)) / spans) };
}

const clip = (value: string, length: number) => (value.length > length ? value.slice(0, length - 1) + '…' : value);

/** Lines of the title block. */
export function cartoucheText(caption: SheetCaption, sheet: ViewSheet, scale: number) {
  const { width_mm: w, height_mm: h, thickness_mm: t } = sheet;
  return {
    project: clip(caption.project ?? 'Projet sans nom', 34),
    panel: `Panneau ${caption.panel}${caption.panels ? ` / ${caption.panels}` : ''}`,
    size: `Dimensions : ${formatMm(w)} × ${formatMm(h)} mm`,
    thickness: `Épaisseur ${formatMm(t)} mm`,
    material: caption.material
      ? clip(`Matière : ${caption.material}${caption.grade ? ` · nuance ${caption.grade}` : ''}`, 60)
      : 'Matière non renseignée',
    quantity: caption.quantity ? `Quantité : ${caption.quantity} (dossier)` : 'Quantité : non saisie au dossier',
    date: `Date : ${caption.date}`,
    scale: `Échelle de la face 1:${scale} · A3 (${PAPER_WIDTH_MM} mm)`,
    projection: '1ᵉʳ dièdre · méthode E',
    note: 'Cotes en mm — contours non compensés du trait de coupe',
  };
}

/** Fixed colours and system fonts: the exported file depends on nothing else. */
const EXPORT_STYLE = [
  'text{font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;font-size:12px;fill:#222}',
  '.sheet-face,.sheet-metal rect,.sheet-section rect{fill:#8e5338}',
  '.sheet-section rect{stroke:#222;stroke-width:.6}',
  '.sheet-title{font-weight:600}',
  '.sheet-note,.sheet-dimension text,.sheet-dimension-label,.sheet-cartouche .sheet-note{fill:#555}',
  '.sheet-dimension line{stroke:#555;stroke-width:.8}',
  '.sheet-cut-line line{stroke:#222;stroke-width:1;stroke-dasharray:10 4 2 4}',
  '.sheet-cut-line text,.sheet-detail-mark text{font-weight:600}',
  '.sheet-stiffener line{stroke:#2a5d8f;stroke-width:1.2;stroke-dasharray:6 3}',
  '.sheet-stiffener text{fill:#2a5d8f;font-size:10.5px}',
  '.sheet-detail-mark rect{fill:none;stroke:#222;stroke-width:1;stroke-dasharray:4 3}',
  '.sheet-frame,.sheet-cartouche rect,.sheet-cartouche line{fill:none;stroke:#222;stroke-width:1}',
  '.sheet-symbol *{fill:none;stroke:#222;stroke-width:1}',
  '.sheet-symbol .sheet-axis{stroke-width:.5;stroke-dasharray:6 2 1 2}',
  '.sheet-cartouche text{font-size:10.5px}',
  '.sheet-cartouche .sheet-title{font-size:13px}',
].join('');

function escapeXml(value: string) {
  return value.replace(/[<>&"]/g, (c) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;' })[c]!);
}

/**
 * A self-contained SVG file of the sheet, printed at its true face scale on an
 * A3 width. `drawing` is the serialized markup of the drawing group.
 */
export function standaloneSheet(drawing: string, layout: SheetLayout, title: string) {
  const height = round(layout.height * UNIT_MM);
  return (
    `<?xml version="1.0" encoding="UTF-8"?>\n` +
    `<svg xmlns="http://www.w3.org/2000/svg" width="${PAPER_WIDTH_MM}mm" height="${height}mm" viewBox="0 0 ${layout.width} ${round(layout.height)}">\n` +
    `<title>${escapeXml(title)}</title>\n<style>${EXPORT_STYLE}</style>\n` +
    `<rect width="100%" height="100%" fill="#fff"/>\n${drawing}\n</svg>\n`
  );
}
