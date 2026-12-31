import type { Corners } from './straighten.ts';
export type FramingOptions = {
  mode: 'crop' | 'pad' | 'adapt' | 'place';
  position_x: number;
  position_y: number;
  zoom: number;
  margin: number;
  motif?: 'metal' | 'cut';
};
export type FrameDimensions = { panel_width_mm: number; panel_height_mm: number; panels: number; gap_mm: number };
export const MIN_PLACE_ZOOM = 0.02;
export const MAX_ZOOM = 10;
export const initialFraming = (): FramingOptions => ({
  mode: 'crop',
  position_x: 0.5,
  position_y: 0.5,
  zoom: 1,
  margin: 0,
});
export const initialPlacement = (): FramingOptions => ({
  mode: 'place',
  position_x: 0.5,
  position_y: 0.5,
  zoom: 0.9,
  margin: 0,
  motif: 'cut',
});
export type FramingInput = { width: number; height: number; image: string; invert: boolean; kind: 'svg' | 'raster' };
/** What the placement dialog needs from a project snapshot, or `null` when the source cannot be placed. */
export function framingInput(data: Record<string, any> | null | undefined): FramingInput | null {
  const info = data?.input_metadata;
  // The straightened picture, when the photograph was taken at an angle.
  const image = data?.source_image ?? data?.original_image;
  if (!data || !info || info.status !== 'known' || !image) return null;
  const [width, height] =
    info.format === 'svg'
      ? [info.viewport?.[2], info.viewport?.[3]]
      : info.format === 'raster'
        ? [info.width, info.height]
        : [];
  if (!width || !height || !(width > 0) || !(height > 0)) return null;
  return {
    width,
    height,
    image,
    invert: info.format === 'raster' && data.project.raster.invert,
    kind: info.format === 'svg' ? 'svg' : 'raster',
  };
}
/** The imported photograph, in pixels, and the corners last placed on it. */
type SourceVersion = { sha256: string; straightening?: unknown };
/**
 * Analyses of the picture the drawing comes from now. Straightening replaces that picture and its proportions:
 * an analysis made across it says nothing about the format of the current one.
 */
export function revisionsOfPicture<
  P extends {
    source: SourceVersion;
    source_versions?: readonly SourceVersion[];
    source_cursor?: number;
    revisions: readonly { source_sha256: string }[];
  },
>(project: P): readonly P['revisions'][number][] {
  const versions = project.source_versions ?? [project.source];
  let straightened = 0;
  const picture = versions.map((version) => (version.straightening ? ++straightened : straightened));
  if (!straightened) return project.revisions;
  const current = picture[project.source_cursor ?? versions.length - 1];
  return project.revisions.filter(({ source_sha256 }) =>
    versions.some((version, i) => version.sha256 === source_sha256 && picture[i] === current),
  );
}

export type PhotoInput = { image: string; width: number; height: number; corners?: Corners };
/** What straightening needs, or `null` once the drawing no longer comes straight from an imported image. */
export function photoInput(data: Record<string, any> | null | undefined): PhotoInput | null {
  const photo = data?.project?.import_origin?.metadata;
  if (data?.input_metadata?.format !== 'raster' || photo?.format !== 'raster' || !data.original_image) return null;
  if (!(photo.width > 0) || !(photo.height > 0)) return null;
  const corners = data.project.source.straightening?.corners;
  return { image: data.original_image, width: photo.width, height: photo.height, ...(corners ? { corners } : {}) };
}
export const frameWidth = (d: FrameDimensions) => d.panels * d.panel_width_mm + (d.panels - 1) * d.gap_mm;
export function validFraming(options: FramingOptions) {
  const minZoom = options.mode === 'place' ? MIN_PLACE_ZOOM : 1;
  return (
    ['crop', 'pad', 'adapt', 'place'].includes(options.mode) &&
    (options.motif === undefined || options.motif === 'metal' || options.motif === 'cut') &&
    [options.position_x, options.position_y, options.zoom, options.margin].every(Number.isFinite) &&
    options.position_x >= 0 &&
    options.position_x <= 1 &&
    options.position_y >= 0 &&
    options.position_y <= 1 &&
    options.zoom >= minZoom &&
    options.zoom <= MAX_ZOOM &&
    options.margin >= 0 &&
    options.margin <= 0.45 &&
    (options.mode === 'crop' || options.mode === 'place' || options.zoom === 1) &&
    (options.mode === 'pad' || options.margin === 0) &&
    (options.mode !== 'adapt' || (options.position_x === 0.5 && options.position_y === 0.5))
  );
}
export function frameLayout(sw: number, sh: number, dimensions: FrameDimensions, options: FramingOptions) {
  const width = frameWidth(dimensions),
    height = dimensions.panel_height_mm;
  if (
    ![sw, sh, width, height, dimensions.panel_width_mm].every((v) => Number.isFinite(v) && v > 0) ||
    ![1, 2, 3].includes(dimensions.panels) ||
    !Number.isFinite(dimensions.gap_mm) ||
    dimensions.gap_mm < 0 ||
    !validFraming(options)
  )
    return null;
  const scale =
    options.mode === 'crop'
      ? Math.max(width / sw, height / sh) * options.zoom
      : options.mode === 'place'
        ? Math.min(width / sw, height / sh) * options.zoom
        : options.mode === 'pad'
          ? Math.min((width * (1 - 2 * options.margin)) / sw, (height * (1 - 2 * options.margin)) / sh)
          : width / sw;
  const x =
    options.mode === 'adapt'
      ? 0
      : options.mode === 'place'
        ? width * options.position_x - (sw * scale) / 2
        : options.mode === 'pad'
          ? width * options.margin + (width * (1 - 2 * options.margin) - sw * scale) * options.position_x
          : (width - sw * scale) * options.position_x;
  const y =
    options.mode === 'adapt'
      ? 0
      : options.mode === 'place'
        ? height * options.position_y - (sh * scale) / 2
        : options.mode === 'pad'
          ? height * options.margin + (height * (1 - 2 * options.margin) - sh * scale) * options.position_y
          : (height - sh * scale) * options.position_y;
  const visible = [
    Math.max(0, -x / scale),
    Math.max(0, -y / scale),
    Math.min(sw, (width - x) / scale),
    Math.min(sh, (height - y) / scale),
  ];
  if (![scale, x, y, sw * scale, sh * scale, ...visible].every(Number.isFinite) || scale <= 0) return null;
  if (visible[0] >= visible[2] || visible[1] >= visible[3]) return null;
  if (options.mode === 'adapt' && Math.abs(scale * sh - height) > 1e-8 * Math.max(1, height)) return null;
  return {
    width,
    height,
    scale,
    x,
    y,
    imageWidth: sw * scale,
    imageHeight: sh * scale,
    visible,
    clipped: visible.some((v, i) => Math.abs(v - [0, 0, sw, sh][i]) > 1e-8),
  };
}
export function adaptDimensions(sw: number, sh: number, dimensions: FrameDimensions): FrameDimensions {
  return { ...dimensions, panel_height_mm: (frameWidth(dimensions) * sh) / sw };
}
export function changeFramingMode(options: FramingOptions, mode: FramingOptions['mode']): FramingOptions {
  return {
    ...options,
    mode,
    zoom: mode === 'place' ? 0.9 : 1,
    margin: mode === 'pad' ? 0.05 : 0,
    position_x: 0.5,
    position_y: 0.5,
  };
}
const clamp = (v: number, low = 0, high = 1) => Math.max(low, Math.min(high, v));
export function moveFraming(
  options: FramingOptions,
  dx: number,
  dy: number,
  layout: NonNullable<ReturnType<typeof frameLayout>>,
) {
  if (options.mode === 'adapt') return options;
  if (options.mode === 'place')
    return {
      ...options,
      position_x: clamp(options.position_x + dx / layout.width),
      position_y: clamp(options.position_y + dy / layout.height),
    };
  const availableX = layout.width * (options.mode === 'pad' ? 1 - 2 * options.margin : 1) - layout.imageWidth;
  const availableY = layout.height * (options.mode === 'pad' ? 1 - 2 * options.margin : 1) - layout.imageHeight;
  return {
    ...options,
    position_x: Math.abs(availableX) > 1e-8 ? clamp(options.position_x + dx / availableX) : options.position_x,
    position_y: Math.abs(availableY) > 1e-8 ? clamp(options.position_y + dy / availableY) : options.position_y,
  };
}
/** Scale a placed motif around its centre so that its width becomes `widthMm`. */
export function resizePlacement(
  options: FramingOptions,
  widthMm: number,
  layout: NonNullable<ReturnType<typeof frameLayout>>,
): FramingOptions {
  if (options.mode !== 'place' || !Number.isFinite(widthMm) || widthMm <= 0) return options;
  return { ...options, zoom: clamp((options.zoom * widthMm) / layout.imageWidth, MIN_PLACE_ZOOM, MAX_ZOOM) };
}
/** Position in mm of the motif's top-left corner, as shown to the user. */
export function placeAt(
  options: FramingOptions,
  xMm: number,
  yMm: number,
  layout: NonNullable<ReturnType<typeof frameLayout>>,
): FramingOptions {
  if (options.mode !== 'place' || !Number.isFinite(xMm) || !Number.isFinite(yMm)) return options;
  return {
    ...options,
    position_x: clamp((xMm + layout.imageWidth / 2) / layout.width),
    position_y: clamp((yMm + layout.imageHeight / 2) / layout.height),
  };
}
/** Largest placement that keeps the whole motif on the plate, centred. */
export const fitPlacement = (options: FramingOptions): FramingOptions => ({
  ...options,
  mode: 'place',
  zoom: 1,
  margin: 0,
  position_x: 0.5,
  position_y: 0.5,
});
/** Smallest placement that covers the whole plate, centred. */
export function fillPlacement(options: FramingOptions, sw: number, sh: number, dimensions: FrameDimensions) {
  const width = frameWidth(dimensions),
    height = dimensions.panel_height_mm;
  const zoom = Math.max(width / sw, height / sh) / Math.min(width / sw, height / sh);
  return { ...fitPlacement(options), zoom: clamp(zoom, MIN_PLACE_ZOOM, MAX_ZOOM) };
}
