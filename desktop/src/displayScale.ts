export const DISPLAY_SCALE_KEY = 'oxypanel.display-scale';
export const DISPLAY_SCALES = [1, 1.25, 1.5, 1.75, 2] as const;
export type DisplayScale = (typeof DISPLAY_SCALES)[number];

export function readDisplayScale(value: string | null): DisplayScale {
  return DISPLAY_SCALES.find((scale) => String(scale) === value) ?? 1;
}

export function displayViewport(width: number, height: number, scale: DisplayScale) {
  return { width: width / scale, height: height / scale };
}
