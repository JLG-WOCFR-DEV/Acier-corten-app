import { frameLayout, framingInput, type FramingOptions } from './importFraming.ts';

/** Pure layout of the assembled plates shown in the 3D overview. Units are mm. */
export type PlatesConfig = {
  panels: number;
  panel_width_mm: number;
  panel_height_mm: number;
  gap_mm: number;
  thickness_mm: number;
};
/** Motif drawn over the whole composition (all panels and gaps), in composition mm. */
export type CompositionMotif = {
  kind: 'composition';
  href: string;
  x: number;
  y: number;
  width: number;
  height: number;
  /** `metal`: dark areas of the drawing are metal. `cut`: they are cut out of the plate. */
  motif: 'metal' | 'cut';
  invert?: boolean;
};
/** One analysed drawing per panel, dark areas are metal. */
export type PanelMotifs = { kind: 'panels'; hrefs: string[] };
export type PlatesMotif = CompositionMotif | PanelMotifs | null;

export function validPlates(config: PlatesConfig) {
  return (
    Number.isInteger(config.panels) &&
    config.panels >= 1 &&
    config.panels <= 3 &&
    [config.panel_width_mm, config.panel_height_mm, config.thickness_mm].every((v) => Number.isFinite(v) && v > 0) &&
    Number.isFinite(config.gap_mm) &&
    config.gap_mm >= 0
  );
}
/** Thin sheets are drawn at least this thick so their edges stay visible; the summary says so. */
export const MIN_SHOWN_THICKNESS_MM = 1;
export const shownThickness = (c: PlatesConfig) => Math.max(c.thickness_mm, MIN_SHOWN_THICKNESS_MM);
export const compositionWidth = (c: PlatesConfig) => c.panels * c.panel_width_mm + (c.panels - 1) * c.gap_mm;
/** Left edge of each panel in composition mm. */
export const panelOffsets = (c: PlatesConfig) =>
  Array.from({ length: c.panels }, (_, i) => i * (c.panel_width_mm + c.gap_mm));
export type OverviewView = 'front' | 'perspective';
/** Fit every corner of the assembly in the actual viewport, with a small readable margin. Units are metres. */
export function overviewCamera(config: PlatesConfig, aspect: number, view: OverviewView = 'front') {
  const width = compositionWidth(config) / 1000;
  const height = config.panel_height_mm / 1000;
  const thickness = shownThickness(config) / 1000;
  const yaw = view === 'perspective' ? Math.PI / 10 : 0;
  const pitch = view === 'perspective' ? Math.PI / 24 : 0;
  const right = [Math.cos(yaw), 0, -Math.sin(yaw)];
  const up = [-Math.sin(yaw) * Math.sin(pitch), Math.cos(pitch), -Math.cos(yaw) * Math.sin(pitch)];
  const direction = [Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch)];
  const tanY = Math.tan((35 * Math.PI) / 360);
  const tanX = tanY * (Number.isFinite(aspect) && aspect > 0 ? aspect : 1);
  const dot = (point: number[], axis: number[]) => point.reduce((sum, value, i) => sum + value * axis[i], 0);
  let distance = 0;
  for (const x of [-width / 2, width / 2])
    for (const y of [-height / 2, height / 2])
      for (const z of [-thickness / 2, thickness / 2]) {
        const point = [x, y, z];
        distance = Math.max(
          distance,
          dot(point, direction) + 1.1 * Math.max(Math.abs(dot(point, right)) / tanX, Math.abs(dot(point, up)) / tanY),
        );
      }
  return {
    position: [direction[0] * distance, height / 2 + direction[1] * distance, direction[2] * distance] as [
      number,
      number,
      number,
    ],
    target: [0, height / 2, 0] as [number, number, number],
    near: distance / 100,
    far: distance * 20,
  };
}
/** Orthographic box of the sun's shadow camera, in metres, around the assembly's centre.
 *
 * A point and its shadow on the ground lie on the same light ray, so covering the plates seen from the
 * sun covers their shadow too; the depth range reaches the ground behind them. */
export function shadowCamera(config: PlatesConfig) {
  const reach = Math.hypot(compositionWidth(config), config.panel_height_mm) / 1000;
  return { half: reach * 0.55, distance: reach * 2, far: reach * 5 };
}
/** Pixel size of the alpha canvas: longest side `maxSide`, proportions kept. */
export function canvasSize(width: number, height: number, maxSide = 1024) {
  const scale = maxSide / Math.max(width, height);
  return { width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)) };
}
/** Whether the drawing's dark areas must be opaque once drawn on white. */
export function darkIsOpaque(motif: PlatesMotif) {
  if (!motif) return true;
  if (motif.kind === 'panels') return true;
  return (motif.motif === 'metal') !== !!motif.invert;
}
const sameSize = (a: number, b: number) => Math.abs(a - b) <= 1e-6 * Math.max(1, Math.abs(a), Math.abs(b));
/**
 * Best drawing for the configuration being edited: the analysed panels when they still match it,
 * otherwise the source placed as saved, otherwise the source over the whole composition.
 */
export function overviewMotif(
  config: PlatesConfig,
  data: Record<string, any> | null | undefined,
  framing: FramingOptions | null | undefined,
  panelImage: (svg: string) => string,
  fallbackImage?: string,
): PlatesMotif {
  if (!validPlates(config)) return null;
  const analysed = data?.project?.settings;
  const panels: Record<string, any>[] = Array.isArray(data?.panels) ? data.panels : [];
  if (
    analysed &&
    !data?.project?.dirty &&
    panels.length === config.panels &&
    panels.every((p) => typeof p?.preview_svg === 'string') &&
    sameSize(analysed.panel_width_mm, config.panel_width_mm) &&
    sameSize(analysed.panel_height_mm, config.panel_height_mm) &&
    analysed.panels === config.panels
  )
    return {
      kind: 'panels',
      hrefs: [...panels].sort((a, b) => a.index - b.index).map((p) => panelImage(p.preview_svg)),
    };
  const input = framingInput(data);
  const width = compositionWidth(config);
  if (input && framing) {
    const layout = frameLayout(input.width, input.height, config, framing);
    if (!layout) return null;
    return {
      kind: 'composition',
      href: input.image,
      x: layout.x,
      y: layout.y,
      width: layout.imageWidth,
      height: layout.imageHeight,
      motif: framing.motif ?? 'metal',
      invert: input.invert,
    };
  }
  const href = input?.image ?? fallbackImage;
  if (!href) return null;
  return {
    kind: 'composition',
    href,
    x: 0,
    y: 0,
    width,
    height: config.panel_height_mm,
    motif: 'metal',
    invert: input?.invert,
  };
}
const hrefKey = (href: string) => `${href.length}:${href.slice(0, 48)}:${href.slice(-96)}`;
/** Cheap identity of a motif; drawings can be large data URLs that must not be serialised on every render. */
export function motifKey(motif: PlatesMotif) {
  if (!motif) return '';
  if (motif.kind === 'panels') return 'panels|' + motif.hrefs.map(hrefKey).join('|');
  return [
    'composition',
    hrefKey(motif.href),
    motif.x,
    motif.y,
    motif.width,
    motif.height,
    motif.motif,
    !!motif.invert,
  ].join('|');
}
export function summary(c: PlatesConfig) {
  const n = (v: number) => v.toLocaleString('fr-FR', { maximumFractionDigits: 1 });
  const plates = c.panels === 1 ? '1 plaque' : `${c.panels} plaques`;
  const gap = c.panels > 1 ? ` · écart ${n(c.gap_mm)} mm` : '';
  const floor = c.thickness_mm < MIN_SHOWN_THICKNESS_MM ? ` (affichée à ${MIN_SHOWN_THICKNESS_MM} mm minimum)` : '';
  return `${plates} ${n(c.panel_width_mm)} × ${n(c.panel_height_mm)} mm · ép. ${n(c.thickness_mm)} mm${floor}${gap} · ensemble ${n(compositionWidth(c))} mm`;
}
