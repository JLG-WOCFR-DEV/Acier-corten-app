/** Perspective of a panel photographed at an angle. Same corners, order and formula as `straighten.py`. */
export type Corner = readonly [number, number];
/** Top left, top right, bottom right, bottom left, as fractions of the photograph. */
export type Corners = readonly [Corner, Corner, Corner, Corner];
export const CORNER_NAMES = ['haut gauche', 'haut droit', 'bas droit', 'bas gauche'] as const;
export const initialCorners = (): Corners => [
  [0.2, 0.15],
  [0.8, 0.15],
  [0.8, 0.85],
  [0.2, 0.85],
];
const clamp = (v: number) => Math.max(0, Math.min(1, v));
export const moveCorner = (corners: Corners, index: number, x: number, y: number) =>
  corners.map((corner, i) => (i === index ? [clamp(x), clamp(y)] : corner)) as unknown as Corners;

/** Neither crossed, nor folded, nor seen from behind: the same turn at every corner. */
export const validCorners = (corners: Corners) =>
  corners.every((a, i) => {
    const b = corners[(i + 1) % 4],
      c = corners[(i + 2) % 4];
    return (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) > 1e-6;
  });

type Matrix = [number, number, number, number, number, number, number, number];
/** Coefficients of the perspective that sends the unit square onto the corners of a picture of this size. */
export function homography(corners: Corners, width: number, height: number): Matrix {
  const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = corners.map(([x, y]) => [x * width, y * height]);
  const dx1 = x1 - x2,
    dx2 = x3 - x2,
    sx = x0 - x1 + x2 - x3;
  const dy1 = y1 - y2,
    dy2 = y3 - y2,
    sy = y0 - y1 + y2 - y3;
  const area = dx1 * dy2 - dx2 * dy1;
  const g = (sx * dy2 - dx2 * sy) / area,
    h = (dx1 * sy - sx * dy1) / area;
  return [x1 - x0 + g * x1, x3 - x0 + h * x3, x0, y1 - y0 + g * y1, y3 - y0 + h * y3, y0, g, h];
}

/** Millimetres covered by one pixel of the photograph at the corner where it is coarsest. */
export function coarsestMm(
  corners: Corners,
  photo: { width: number; height: number },
  widthMm: number,
  heightMm: number,
) {
  const [a, b, c, d, e, f, g, h] = homography(corners, photo.width, photo.height);
  const stretch = [
    [0, 0],
    [1, 0],
    [1, 1],
    [0, 1],
  ].map(([u, v]) => {
    const w = g * u + h * v + 1,
      x = (a * u + b * v + c) / w,
      y = (d * u + e * v + f) / w;
    const p = (a - g * x) / (w * widthMm),
      q = (b - h * x) / (w * heightMm),
      r = (d - g * y) / (w * widthMm),
      s = (e - h * y) / (w * heightMm);
    const total = p * p + q * q + r * r + s * s;
    return Math.sqrt(Math.max(0, total - Math.sqrt(Math.max(0, total * total - 4 * (p * s - q * r) ** 2))) / 2);
  });
  return 1 / Math.min(...stretch);
}

type Pixels = { data: Uint8ClampedArray; width: number; height: number };
/** Face-on preview, bilinear. The engine redoes it from the full photograph. */
export function straightenPixels(photo: Pixels, corners: Corners, width: number, height: number) {
  const out = new Uint8ClampedArray(width * height * 4);
  const [a, b, c, d, e, f, g, h] = homography(corners, photo.width, photo.height);
  const { data } = photo;
  for (let row = 0, at = 0; row < height; row++) {
    const v = (row + 0.5) / height;
    for (let column = 0; column < width; column++) {
      const u = (column + 0.5) / width,
        w = g * u + h * v + 1;
      const x = Math.max(0, Math.min(photo.width - 1, (a * u + b * v + c) / w - 0.5));
      const y = Math.max(0, Math.min(photo.height - 1, (d * u + e * v + f) / w - 0.5));
      const left = Math.floor(x),
        top = Math.floor(y),
        fx = x - left,
        fy = y - top;
      const p = (top * photo.width + left) * 4,
        right = left + 1 < photo.width ? 4 : 0,
        below = top + 1 < photo.height ? photo.width * 4 : 0;
      for (let k = 0; k < 4; k++)
        out[at++] =
          (data[p + k] * (1 - fx) + data[p + right + k] * fx) * (1 - fy) +
          (data[p + below + k] * (1 - fx) + data[p + below + right + k] * fx) * fy;
    }
  }
  return out;
}
