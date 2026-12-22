import * as THREE from 'three';

// Repeatable periodic noise: no downloaded assets and no baked lighting in the color maps.
export const fract = (n: number) => n - Math.floor(n);
export const hash = (x: number, y: number) => fract(Math.sin(x * 127.1 + y * 311.7 + 41.7) * 43758.5453);
export function noise(u: number, v: number, cells: number, rows = cells): number {
  const x = fract(u) * cells,
    y = fract(v) * rows,
    i = Math.floor(x),
    j = Math.floor(y);
  const smooth = (n: number) => n * n * (3 - 2 * n),
    a = smooth(x - i),
    b = smooth(y - j);
  const get = (dx: number, dy: number) => hash((i + dx + cells) % cells, (j + dy + rows) % rows);
  return (get(0, 0) * (1 - a) + get(1, 0) * a) * (1 - b) + (get(0, 1) * (1 - a) + get(1, 1) * a) * b;
}
/** Periodic cellular noise: distance to the nearest and second nearest feature point, and the nearest cell's id. */
export function cells(u: number, v: number, count: number) {
  const x = fract(u) * count,
    y = fract(v) * count,
    i = Math.floor(x),
    j = Math.floor(y);
  let d1 = 9,
    d2 = 9,
    id = 0;
  for (let dy = -1; dy <= 1; dy++)
    for (let dx = -1; dx <= 1; dx++) {
      const ci = (i + dx + count) % count,
        cj = (j + dy + count) % count,
        px = i + dx + hash(ci, cj),
        py = j + dy + hash(cj + 17.3, ci + 5.1),
        d = Math.hypot(px - x, py - y);
      if (d < d1) {
        d2 = d1;
        d1 = d;
        id = hash(ci + 3.7, cj + 9.2);
      } else if (d < d2) d2 = d;
    }
  return { d1, d2, id };
}
export type Rgb = [number, number, number];
export const hexRgb = (hex: string): Rgb => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255) as Rgb;
export const mix = (a: number, b: number, t: number) => a + (b - a) * t;
export const mixRgb = (a: Rgb, b: Rgb, t: number): Rgb => [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t)];
export const clamp01 = (n: number) => Math.max(0, Math.min(1, n));
export const smoothstep = (e0: number, e1: number, n: number) => {
  const t = clamp01((n - e0) / (e1 - e0));
  return t * t * (3 - 2 * t);
};
export function dataTexture(bytes: Uint8Array, size: number, color = false): THREE.DataTexture {
  const map = new THREE.DataTexture(bytes, size, size, THREE.RGBAFormat);
  map.wrapS = map.wrapT = THREE.RepeatWrapping;
  map.magFilter = THREE.LinearFilter;
  map.minFilter = THREE.LinearMipmapLinearFilter;
  map.generateMipmaps = true;
  map.colorSpace = color ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  map.needsUpdate = true;
  return map;
}
/** Frees the page's copy of the pixels at once. They are tens of megabytes per finish, and waiting for the garbage
 * collector kept several finishes in memory. The texture stays drawable: its pixels are on the graphics card. */
export function releasePixels(map: THREE.DataTexture) {
  const image = map.image as { data: { buffer: ArrayBufferLike } | null },
    buffer = image.data?.buffer as (ArrayBufferLike & { transfer?: (length: number) => ArrayBuffer }) | undefined;
  image.data = null;
  // Moving the bytes to an empty buffer frees them; older engines leave them to the collector.
  buffer?.transfer?.(0);
}
export function writeRgb(bytes: Uint8Array, offset: number, rgb: Rgb) {
  for (let i = 0; i < 3; i++) bytes[offset + i] = Math.round(clamp01(rgb[i]) * 255);
  bytes[offset + 3] = 255;
}
/** Tangent-space normal map of a periodic height field. */
export function normalBytes(heights: Float32Array, size: number, strength = 2) {
  const normal = new Uint8Array(size * size * 4),
    n = new THREE.Vector3(),
    height = (x: number, y: number) => heights[((y + size) % size) * size + ((x + size) % size)];
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const offset = (y * size + x) * 4;
      n.set(
        -(height(x + 1, y) - height(x - 1, y)) * strength,
        -(height(x, y + 1) - height(x, y - 1)) * strength,
        1,
      ).normalize();
      normal[offset] = Math.round((n.x * 0.5 + 0.5) * 255);
      normal[offset + 1] = Math.round((n.y * 0.5 + 0.5) * 255);
      normal[offset + 2] = Math.round((n.z * 0.5 + 0.5) * 255);
      normal[offset + 3] = 255;
    }
  return normal;
}
/** Colour and normal maps of a periodic surface sampled on a size × size grid. */
export function surfaceMaps(
  size: number,
  sample: (u: number, v: number) => { rgb: Rgb; height: number },
  strength = 2,
) {
  const color = new Uint8Array(size * size * 4),
    heights = new Float32Array(size * size);
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const s = sample(x / size, y / size);
      writeRgb(color, (y * size + x) * 4, s.rgb);
      heights[y * size + x] = s.height;
    }
  return { map: dataTexture(color, size, true), normalMap: dataTexture(normalBytes(heights, size, strength), size) };
}
