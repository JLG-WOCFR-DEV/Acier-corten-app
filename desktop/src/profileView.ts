import * as THREE from 'three';
import { cachedSolidGeometry, resultGeometry, solidGeometry, type ViewData } from './plateGeometry.ts';
import { createFieldMaterial, fieldSettings } from './view3d/fieldMaterial.ts';

export type Sample = { name: string; milliseconds: number[]; vertices?: number };

function now() {
  return performance.now();
}

export function repeat(name: string, count: number, work: () => { vertices: number }): Sample {
  const milliseconds: number[] = [];
  let vertices = 0;
  for (let index = 0; index < count; index++) {
    const start = now();
    vertices = work().vertices;
    milliseconds.push(now() - start);
  }
  return { name, milliseconds, vertices };
}

export function profileSolid(data: ViewData, count = 3): Sample {
  return repeat('extrusion', count, () => {
    const geometry = solidGeometry(data);
    const vertices = geometry.getAttribute('position').count;
    geometry.dispose();
    return { vertices };
  });
}

export function profileCachedSolid(data: ViewData, count = 3): Sample {
  return repeat('extrusion-réutilisée', count, () => {
    const geometry = cachedSolidGeometry(data);
    const vertices = geometry.getAttribute('position').count;
    geometry.dispose();
    return { vertices };
  });
}

export function profileResult(data: ViewData, count = 3): Sample {
  return repeat('buffers-contraintes', count, () => {
    const built = resultGeometry(data, 1);
    // Reading the stress attribute is part of the measured work; only positions are counted.
    const vertices = built.faces.getAttribute('position').count;
    built.faces.getAttribute('stress');
    built.faces.dispose();
    built.walls.dispose();
    return { vertices };
  });
}

export function profileFieldChange(data: ViewData, count = 3): Sample {
  // The faces are built once; a field change only sets the material's uniforms.
  const built = resultGeometry(data),
    field = createFieldMaterial(new THREE.Plane()),
    vertices = built.faces.getAttribute('position').count;
  const sample = repeat('changement-de-champ', count, () => {
    field.apply(fieldSettings(data, 'yield'));
    field.apply(fieldSettings(data, 'stress'));
    return { vertices };
  });
  built.faces.dispose();
  built.walls.dispose();
  field.material.dispose();
  return sample;
}

export function median(values: number[]) {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}
