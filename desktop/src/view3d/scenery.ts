import * as THREE from 'three';
// The studios' sets, illustrative and outside the physics.

/** Towards the key light. From the left while the 3/4 camera looks from the right, so the cast shadow falls beside
 * the plate, in view, and grazing light shows the surface relief. */
export const STUDIO_KEY_DIRECTION = new THREE.Vector3(-1, 1.2, 1.1).normalize();
/** Twelve degrees off the face: relief and cut edges stand out, and light still crosses the openings. */
export const RAKING_KEY_DIRECTION = new THREE.Vector3(-1, 0.75, 0.28).normalize();

/** Photographic paper sweep: floor under the plate, a cove behind it, then a wall. Faces +Z and +Y. Its outer
 * edges fade out (vertex alpha), so no paper edge cuts the background when the camera looks along the plate. */
export function coveGeometry(width: number, front: number, back: number, radius: number, wall: number) {
  // z, y, then the normal's angle from the vertical: exact normals, as averaged ones band the flat parts.
  const profile: [number, number, number][] = [
    [front, 0, 0],
    [front * 0.5, 0, 0],
  ];
  for (let i = 0; i <= 24; i++) {
    const a = (i / 24) * (Math.PI / 2);
    profile.push([-back - Math.sin(a) * radius, radius - Math.cos(a) * radius, a]);
  }
  profile.push([-back - radius, wall * 0.6, Math.PI / 2], [-back - radius, wall, Math.PI / 2]);
  const columns = [-0.5, -0.4, 0.4, 0.5],
    positions: number[] = [],
    normals: number[] = [],
    colors: number[] = [],
    index: number[] = [];
  profile.forEach(([z, y, angle], row) =>
    columns.forEach((x, column) => {
      positions.push(x * width, y, z);
      normals.push(0, Math.cos(angle), Math.sin(angle));
      const outer = row === 0 || row === profile.length - 1 || column === 0 || column === columns.length - 1;
      colors.push(1, 1, 1, outer ? 0 : 1);
    }),
  );
  for (let row = 0; row < profile.length - 1; row++)
    for (let column = 0; column < columns.length - 1; column++) {
      const a = row * columns.length + column,
        b = a + columns.length;
      index.push(a, a + 1, b, a + 1, b + 1, b);
    }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 4));
  geometry.setIndex(index);
  return geometry;
}
