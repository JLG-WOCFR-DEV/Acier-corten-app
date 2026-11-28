import * as THREE from 'three';
import { overlaySymbols } from '../loadOverlay';
import { resultGeometry, type ViewData } from '../plateGeometry';

export type BuiltLoadOverlay = {
  group: THREE.Group;
  markers: THREE.Object3D[];
  peakMarker?: THREE.Mesh;
};

export function createReferenceOverlayGroup(data: ViewData, referenceMaterial: THREE.Material): THREE.Group {
  const ghost = resultGeometry(data);
  const group = new THREE.Group();
  const shell = new THREE.Mesh(ghost.faces, referenceMaterial);
  shell.userData.role = 'reference';
  group.add(shell);
  const edgesGeometry = new THREE.EdgesGeometry(ghost.walls, 20);
  const edgesMaterial = new THREE.LineBasicMaterial({ color: '#2f2924', depthTest: false });
  const outline = new THREE.LineSegments(edgesGeometry, edgesMaterial);
  outline.renderOrder = 3;
  outline.userData.role = 'reference';
  group.add(outline);
  ghost.walls.dispose();
  return group;
}

export function disposeReferenceOverlayGroup(group: THREE.Group, referenceMaterial: THREE.Material): void {
  group.traverse((mesh: any) => {
    mesh.geometry?.dispose();
    const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
    for (const material of materials) if (material && material !== referenceMaterial) material.dispose();
  });
}

export function createLoadOverlayGroup(data: ViewData): BuiltLoadOverlay | null {
  const symbols = overlaySymbols(data);
  if (!symbols) return null;
  const group = new THREE.Group();
  group.userData.role = 'loads';
  const peak = data.peak_normal;
  const markers: THREE.Object3D[] = [];
  let peakMarker: THREE.Mesh | undefined;
  if (peak?.displacement_mm && Math.abs(peak.signed_mm) >= 0.0005) {
    const marker = new THREE.Mesh(
      new THREE.SphereGeometry(1, 16, 12),
      new THREE.MeshBasicMaterial({ color: '#d41173', depthTest: false, depthWrite: false }),
    );
    marker.renderOrder = 6;
    group.add(marker);
    peakMarker = marker;
  }
  const positions = symbols.segments.flat(2);
  const lines = new THREE.LineSegments(
    new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(positions, 3)),
    new THREE.LineBasicMaterial({ color: '#125c96', depthTest: false }),
  );
  lines.renderOrder = 4;
  group.add(lines);
  for (const anchor of symbols.anchors) {
    const marker = new THREE.Mesh(
      new THREE.SphereGeometry(1, 8, 6),
      new THREE.MeshBasicMaterial({ color: '#125c96', depthTest: false }),
    );
    marker.position.set(...anchor.position_mm);
    marker.renderOrder = 4;
    group.add(marker);
    markers.push(marker);
  }
  for (const arrow of symbols.arrows) {
    const helper = new THREE.ArrowHelper(
      new THREE.Vector3(...arrow.direction),
      new THREE.Vector3(...arrow.origin),
      arrow.length,
      arrow.kind === 'pressure' ? '#732b9d' : '#222b29',
      arrow.length * 0.3,
      arrow.length * 0.22,
    );
    for (const part of [helper.line, helper.cone])
      for (const material of Array.isArray(part.material) ? part.material : [part.material]) material.depthTest = false;
    helper.line.renderOrder = 5;
    helper.cone.renderOrder = 5;
    group.add(helper);
  }
  return { group, markers, peakMarker };
}

export function disposeLoadOverlayGroup(group: THREE.Group): void {
  group.traverse((mesh: any) => {
    mesh.geometry?.dispose();
    const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
    for (const material of materials) material?.dispose();
  });
}
