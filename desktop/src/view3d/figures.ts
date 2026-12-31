import * as THREE from 'three';
import { readMaterialAsset } from '../services/materialAssets.ts';

/** Height of the standing figure, for scale only. */
export const HUMAN_HEIGHT_MM = 1750;
export type Pose = 'standing' | 'seated';
/** A plain stone-like mannequin facing +Z, feet at the origin: a scale cue, shown when the figures cannot be read. */
export function personFigure(pose: Pose, color: string) {
  const figure = new THREE.Group(),
    material = new THREE.MeshStandardMaterial({ color, roughness: 0.8 });
  const add = (geometry: THREE.BufferGeometry, x: number, y: number, z = 0) => {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set(x, y, z);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    figure.add(mesh);
    return mesh;
  };
  // Seated, the trunk comes down to a 450 mm stool and the thighs go forward.
  const drop = pose === 'seated' ? 450 : 0;
  for (const leg of [-1, 1])
    if (drop) {
      add(new THREE.CapsuleGeometry(65, 330, 4, 12), leg * 85, 230, 400);
      add(new THREE.CapsuleGeometry(70, 330, 4, 12), leg * 85, 520, 200).rotation.x = Math.PI / 2;
    } else add(new THREE.CapsuleGeometry(65, 760, 4, 12), leg * 85, 445);
  for (const arm of [-1, 1]) add(new THREE.CapsuleGeometry(45, 560, 4, 12), arm * 245, 1130 - drop);
  add(new THREE.CapsuleGeometry(150, 400, 4, 16), 0, 1180 - drop).scale.set(1.15, 1, 0.65);
  add(new THREE.SphereGeometry(105, 20, 14), 0, HUMAN_HEIGHT_MM - 105 - drop);
  if (drop) add(new THREE.CylinderGeometry(180, 180, 440, 24), 0, 220);
  return figure;
}

/** Buffers and pictures of a person, as written by scripts/build_site_assets.py. */
export type Person = {
  position: Float32Array;
  normal: Int8Array;
  uv: Uint16Array;
  index: Uint16Array;
  /** Indices before this one are opaque; the others are locks of hair, cut out by the picture. */
  opaque: number;
  color?: ImageBitmap;
  relief?: ImageBitmap;
};
export function readPerson(file: ArrayBuffer): Person {
  const [vertices, indices, opaque] = new Uint32Array(file, 0, 4),
    normals = 16 + vertices * 12,
    uvs = normals + vertices * 4,
    index = uvs + vertices * 4;
  if (index + indices * 2 !== file.byteLength) throw new Error('Personnage illisible.');
  return {
    position: new Float32Array(file, 16, vertices * 3),
    normal: new Int8Array(file, normals, vertices * 4),
    uv: new Uint16Array(file, uvs, vertices * 2),
    index: new Uint16Array(file, index, indices),
    opaque,
  };
}
const people = new Map<Pose, { ready?: Person; loading: Promise<Person> }>();
/** The person, at once when already read. */
export function loadPerson(pose: Pose) {
  let entry = people.get(pose);
  if (!entry) {
    const bitmap = async (name: string, type: string) =>
        createImageBitmap(new Blob([await readMaterialAsset(name)], { type }), {
          colorSpaceConversion: 'none',
          premultiplyAlpha: 'none',
        }),
      created: { ready?: Person; loading: Promise<Person> } = {
        loading: Promise.all([
          readMaterialAsset(`figure-${pose}.bin`),
          bitmap(`figure-${pose}-color.webp`, 'image/webp'),
          bitmap(`figure-${pose}-normal.jpg`, 'image/jpeg'),
        ]).then(([file, color, relief]) => ({ ...readPerson(file), color, relief })),
      };
    entry = created;
    people.set(pose, created);
    created.loading.then(
      (ready) => (created.ready = ready),
      () => people.delete(pose),
    );
  }
  return entry;
}
/** A dressed person facing +Z, feet at the origin; `dispose` releases the pictures. */
export function person(source: Person) {
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(source.position, 3));
  geometry.setAttribute('normal', new THREE.BufferAttribute(source.normal, 4, true));
  geometry.setAttribute('uv', new THREE.BufferAttribute(source.uv, 2, true));
  geometry.setIndex(new THREE.BufferAttribute(source.index, 1));
  geometry.addGroup(0, source.opaque, 0);
  geometry.addGroup(source.opaque, source.index.length - source.opaque, 1);
  const texture = (image: ImageBitmap | undefined, space: THREE.ColorSpace) => {
    if (!image) return null;
    const map = new THREE.Texture(image);
    map.flipY = false;
    map.colorSpace = space;
    map.anisotropy = 4;
    map.needsUpdate = true;
    return map;
  };
  const map = texture(source.color, THREE.SRGBColorSpace),
    normalMap = texture(source.relief, THREE.NoColorSpace),
    // The rows of the sheet go down: so does the relief's second axis.
    common = { map, normalMap, normalScale: new THREE.Vector2(0.8, -0.8), roughness: 0.78 },
    hair = new THREE.MeshStandardMaterial({ ...common, alphaTest: 0.45, side: THREE.DoubleSide }),
    mesh = new THREE.Mesh(geometry, [new THREE.MeshStandardMaterial(common), hair]);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return {
    mesh,
    dispose: () => {
      map?.dispose();
      normalMap?.dispose();
    },
  };
}
