import * as THREE from 'three';

type Finding = { position_mm?: unknown; [key: string]: unknown };
type Plate = {
  width_mm: number;
  height_mm: number;
  thickness_mm: number;
  kind?: string;
  positions_mm?: number[][];
  displacements_mm?: number[][];
};
type Point3 = [number, number, number];
export type FindingSprite = { number: number; finding: Finding; position: Point3 };

/** Offset of the shown surface at a centred, Y-up point: the nearest mesh node's out-of-plane
 * position plus its displacement times the amplification. `undefined` for a flat, undeformed view. */
export function surfaceOffset(plate: Plate, scale: number): ((x: number, y: number) => Point3) | undefined {
  const nodes = plate.positions_mm,
    moves = plate.displacements_mm;
  if (plate.kind !== 'result' || !nodes?.length || moves?.length !== nodes.length) return undefined;
  const { width_mm: w, height_mm: h } = plate;
  return (x, y) => {
    let best = 0,
      distance = Infinity;
    nodes.forEach(([nx, ny], i) => {
      const d = (nx - w / 2 - x) ** 2 + (ny - h / 2 - y) ** 2;
      if (d < distance) [best, distance] = [i, d];
    });
    const u = moves[best];
    return [u[0] * scale, u[1] * scale, nodes[best][2] + u[2] * scale];
  };
}

/** Scene positions of the findings drawn on the plate, numbered like the 2D markers (report index + 1).
 *
 * `position_mm` is in the panel's drawing frame, Y down; the plate is centred, Y up, front face at +t/2.
 * On a calculated result the discs follow the shown (amplified) deformation of the nearest node.
 * Positions that are malformed, non-finite or off the physical format are skipped, as in FindingMarkers. */
export function findingSprites(plate: Plate, findings: readonly Finding[], scale = 0): FindingSprite[] {
  const { width_mm: w, height_mm: h, thickness_mm: t } = plate;
  const offset = surfaceOffset(plate, scale);
  const sprites: FindingSprite[] = [];
  findings.forEach((finding, i) => {
    const position = finding.position_mm;
    if (!Array.isArray(position) || position.length !== 2 || !position.every(Number.isFinite)) return;
    const [x, y] = position as [number, number];
    if (x < 0 || x > w || y < 0 || y > h) return;
    const at: Point3 = [x - w / 2, h / 2 - y, t / 2],
      [dx, dy, dz] = offset?.(at[0], at[1]) ?? [0, 0, 0];
    sprites.push({ number: i + 1, finding, position: [at[0] + dx, at[1] + dy, at[2] + dz] });
  });
  return sprites;
}

// Same colours as the 2D markers (importPreview.css): white disc with a rust ring, amber when selected.
function label(number: number, selected: boolean): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 64;
  const ctx = canvas.getContext('2d')!;
  ctx.beginPath();
  ctx.arc(32, 32, 27, 0, Math.PI * 2);
  ctx.fillStyle = selected ? '#ffe5b7' : '#ffffff';
  ctx.fill();
  ctx.lineWidth = selected ? 6 : 4;
  ctx.strokeStyle = selected ? '#171717' : '#ad3c12';
  ctx.stroke();
  ctx.fillStyle = '#171717';
  ctx.font = `700 ${number > 99 ? 20 : 28}px system-ui, sans-serif`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(String(number), 32, 34);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

/** Numbered discs of constant screen size, readable from any angle and in front of the metal;
 * `userData.finding` for picking. */
export function createFindingSprites(
  plate: Plate,
  findings: readonly Finding[],
  selected: Finding | null | undefined,
  scale = 0,
): THREE.Group {
  const group = new THREE.Group();
  group.userData.role = 'findings';
  for (const sprite of findingSprites(plate, findings, scale)) {
    const chosen = sprite.finding === selected;
    const material = new THREE.SpriteMaterial({
      map: label(sprite.number, chosen),
      depthTest: false,
      toneMapped: false,
      sizeAttenuation: false,
    });
    const disc = new THREE.Sprite(material);
    disc.position.set(...sprite.position);
    // Share of the view's height, like the 2D markers that keep their size when zooming.
    disc.scale.setScalar(chosen ? 0.07 : 0.055);
    disc.renderOrder = 6;
    disc.userData.finding = sprite.finding;
    group.add(disc);
  }
  return group;
}

export function disposeFindingSprites(group: THREE.Group) {
  for (const child of group.children)
    if (child instanceof THREE.Sprite) {
      child.material.map?.dispose();
      child.material.dispose();
    }
}
