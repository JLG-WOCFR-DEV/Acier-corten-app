import * as THREE from 'three';
import { readMaterialAsset } from '../services/materialAssets.ts';

/** Height of the plinth a small part stands on in the garden. */
export const PLINTH_MM = 1000;
/** Side of the ground covered by the photographed concrete before it is mirrored. */
const TILE_MM = 600;
export const plinthSize = (width: number) => {
  const across = Math.max(width * 1.35, 260);
  return { width: across, depth: Math.max(across * 0.5, 220) };
};

let concrete: Promise<ImageBitmap[]> | undefined;
/** The photographs of the concrete, read once per session. */
function readConcrete() {
  concrete ??= Promise.all(
    [
      ['plinth-color.webp', 'image/webp'],
      ['plinth-normal.jpg', 'image/jpeg'],
    ].map(async ([name, type]) =>
      createImageBitmap(new Blob([await readMaterialAsset(name)], { type }), {
        colorSpaceConversion: 'none',
        premultiplyAlpha: 'none',
      }),
    ),
  );
  concrete.catch(() => (concrete = undefined));
  return concrete;
}
type Triple = [number, number, number];
/** Rounding of the edges, and the rows of facets that draw it. */
const EDGE_MM = 4,
  ROWS = 4;
/** A box with rounded edges, its pictures at their real size on every side. */
function block(width: number, height: number, depth: number) {
  const across = 2 * ROWS + 1,
    geometry = new THREE.BoxGeometry(across, across, across, across, across, across),
    position = geometry.getAttribute('position'),
    normal = geometry.getAttribute('normal'),
    uv = geometry.getAttribute('uv'),
    core = new THREE.Vector3(width, height, depth).divideScalar(2).subScalar(EDGE_MM),
    at = new THREE.Vector3(),
    inner = new THREE.Vector3();
  for (let i = 0; i < position.count; i++) {
    const flat = [normal.getX(i), normal.getY(i), normal.getZ(i)].map(Math.abs);
    // The rows on either side of the middle one turn around the edge, a quarter circle seen from its centre.
    at.fromBufferAttribute(position, i);
    inner.set(Math.sign(at.x), Math.sign(at.y), Math.sign(at.z)).multiply(core);
    at.set(
      ...(at.toArray().map((c) => Math.sign(c) * Math.tan(((Math.abs(c) - 0.5) / ROWS) * (Math.PI / 4))) as Triple),
    );
    at.normalize();
    normal.setXYZ(i, at.x, at.y, at.z);
    at.multiplyScalar(EDGE_MM).add(inner);
    position.setXYZ(i, at.x, at.y, at.z);
    const [u, v] = flat[1] > 0.5 ? [at.x, at.z] : flat[0] > 0.5 ? [at.z, at.y] : [at.x, at.y];
    uv.setXY(i, u / TILE_MM, v / TILE_MM);
  }
  return geometry;
}
/** A concrete block centred on the origin, plain until its photographs are read. */
export function plinth(partWidth: number, onChange: () => void) {
  const { width, depth } = plinthSize(partWidth),
    geometry = block(width, PLINTH_MM, depth);
  const material = new THREE.MeshStandardMaterial({
      color: '#8b8a85',
      roughness: 0.85,
      normalScale: new THREE.Vector2(0.6, 0.6),
    }),
    mesh = new THREE.Mesh(geometry, material),
    maps: THREE.Texture[] = [];
  // Pale and matt, it shows the blue of the sky in its shadows far more than an eye used to daylight would.
  material.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <lights_fragment_end>',
      `#include <lights_fragment_end>
reflectedLight.indirectDiffuse = mix(vec3(luminance(reflectedLight.indirectDiffuse)), reflectedLight.indirectDiffuse, 0.35);`,
    );
  };
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  let gone = false;
  readConcrete().then(
    (images) => {
      if (gone) return;
      for (const image of images) {
        const map = new THREE.Texture(image);
        map.wrapS = map.wrapT = THREE.MirroredRepeatWrapping;
        map.anisotropy = 8;
        map.needsUpdate = true;
        maps.push(map);
      }
      maps[0].colorSpace = THREE.SRGBColorSpace;
      material.color.set('#ffffff');
      material.map = maps[0];
      material.normalMap = maps[1];
      material.needsUpdate = true;
      onChange();
    },
    (error) => console.warn('Béton photographié indisponible, socle uni conservé.', error),
  );
  return {
    mesh,
    dispose: () => {
      gone = true;
      for (const map of maps) map.dispose();
    },
  };
}
