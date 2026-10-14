export type FramingOptions = {
  mode: 'crop' | 'pad' | 'adapt';
  position_x: number;
  position_y: number;
  zoom: number;
  margin: number;
};
export type FrameDimensions = { panel_width_mm: number; panel_height_mm: number; panels: number; gap_mm: number };
export const initialFraming = (): FramingOptions => ({
  mode: 'crop',
  position_x: 0.5,
  position_y: 0.5,
  zoom: 1,
  margin: 0,
});
export const frameWidth = (d: FrameDimensions) => d.panels * d.panel_width_mm + (d.panels - 1) * d.gap_mm;
export function frameLayout(sw: number, sh: number, dimensions: FrameDimensions, options: FramingOptions) {
  const width = frameWidth(dimensions),
    height = dimensions.panel_height_mm;
  if (
    ![sw, sh, width, height, dimensions.panel_width_mm].every((v) => Number.isFinite(v) && v > 0) ||
    ![1, 2, 3].includes(dimensions.panels) ||
    !Number.isFinite(dimensions.gap_mm) ||
    dimensions.gap_mm < 0
  )
    return null;
  if (
    !['crop', 'pad', 'adapt'].includes(options.mode) ||
    ![options.position_x, options.position_y, options.zoom, options.margin].every(Number.isFinite) ||
    options.position_x < 0 ||
    options.position_x > 1 ||
    options.position_y < 0 ||
    options.position_y > 1 ||
    options.zoom < 1 ||
    options.zoom > 10 ||
    options.margin < 0 ||
    options.margin > 0.45 ||
    (options.mode !== 'crop' && options.zoom !== 1) ||
    (options.mode !== 'pad' && options.margin !== 0) ||
    (options.mode === 'adapt' && (options.position_x !== 0.5 || options.position_y !== 0.5))
  )
    return null;
  const scale =
    options.mode === 'crop'
      ? Math.max(width / sw, height / sh) * options.zoom
      : options.mode === 'pad'
        ? Math.min((width * (1 - 2 * options.margin)) / sw, (height * (1 - 2 * options.margin)) / sh)
        : width / sw;
  const x =
    options.mode === 'adapt'
      ? 0
      : options.mode === 'pad'
        ? width * options.margin + (width * (1 - 2 * options.margin) - sw * scale) * options.position_x
        : (width - sw * scale) * options.position_x;
  const y =
    options.mode === 'adapt'
      ? 0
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
  return { ...options, mode, zoom: 1, margin: mode === 'pad' ? 0.05 : 0, position_x: 0.5, position_y: 0.5 };
}
export function moveFraming(
  options: FramingOptions,
  dx: number,
  dy: number,
  layout: NonNullable<ReturnType<typeof frameLayout>>,
) {
  if (options.mode === 'adapt') return options;
  const availableX = layout.width * (options.mode === 'pad' ? 1 - 2 * options.margin : 1) - layout.imageWidth;
  const availableY = layout.height * (options.mode === 'pad' ? 1 - 2 * options.margin : 1) - layout.imageHeight;
  const clamp = (v: number) => Math.max(0, Math.min(1, v));
  return {
    ...options,
    position_x: Math.abs(availableX) > 1e-8 ? clamp(options.position_x + dx / availableX) : options.position_x,
    position_y: Math.abs(availableY) > 1e-8 ? clamp(options.position_y + dy / availableY) : options.position_y,
  };
}
