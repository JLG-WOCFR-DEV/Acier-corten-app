import type { Point3, ViewData } from './plateGeometry';

export type Axis = 'x' | 'y' | 'z';
export type ViewName = 'iso' | 'front' | 'back' | 'top' | 'side' | 'flat';
export type Bounds = { min: Point3; max: Point3 };
export type ProbeReading =
  | { covered: false }
  | {
      covered: true;
      element: number;
      face: 1 | -1;
      position_mm: Point3;
      displacement_mm: Point3;
      displacement_norm_mm: number;
      von_mises_MPa: number;
      method: string;
      interpolation: string;
    };

const VIEWS: ViewName[] = ['iso', 'front', 'back', 'top', 'side', 'flat'];
const fmt = (value: number) => new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 4 }).format(value);

// Camera sits on this side of the target. Plate frame: X horizontal, Y up, Z normal.
const DIRECTION: Record<ViewName, Point3> = {
  front: [0, 0, 1],
  back: [0, 0, -1],
  top: [0, 1, 0],
  side: [1, 0, 0],
  flat: normalize([0.52, -1, 0.54]),
  iso: normalize([0.62, 0.24, 1]),
};

function normalize(value: Point3): Point3 {
  const length = Math.hypot(value[0], value[1], value[2]) || 1;
  return [value[0] / length, value[1] / length, value[2] / length];
}

function axisIndex(axis: Axis) {
  return axis === 'x' ? 0 : axis === 'y' ? 1 : 2;
}

export function deformedBounds(data: ViewData, scale: number): Bounds {
  if (data.kind !== 'result' || !data.positions_mm || !data.displacements_mm) {
    const hx = data.width_mm / 2,
      hy = data.height_mm / 2,
      hz = data.thickness_mm / 2;
    return { min: [-hx, -hy, -hz], max: [hx, hy, hz] };
  }
  const min: Point3 = [Infinity, Infinity, Infinity];
  const max: Point3 = [-Infinity, -Infinity, -Infinity];
  data.positions_mm.forEach((point, index) => {
    const displacement = data.displacements_mm![index];
    for (const face of [1, -1]) {
      const placed: Point3 = [
        point[0] - data.width_mm / 2 + displacement[0] * scale,
        point[1] - data.height_mm / 2 + displacement[1] * scale,
        point[2] + (face * data.thickness_mm) / 2 + displacement[2] * scale,
      ];
      for (let axis = 0; axis < 3; axis++) {
        min[axis] = Math.min(min[axis], placed[axis]);
        max[axis] = Math.max(max[axis], placed[axis]);
      }
    }
  });
  return { min, max };
}

export function frameTarget(bounds: Bounds): Point3 {
  return [
    (bounds.min[0] + bounds.max[0]) / 2,
    (bounds.min[1] + bounds.max[1]) / 2,
    (bounds.min[2] + bounds.max[2]) / 2,
  ];
}

export function frameDistance(bounds: Bounds, aspect: number): number {
  const size = [0, 1, 2].map((axis) => bounds.max[axis] - bounds.min[axis]);
  const safeAspect = Math.max(aspect, 0.25);
  const span = Math.max(size[0], size[1], size[2], size[0] / safeAspect, size[1], 1);
  return span * 2;
}

export function viewPose(view: string, bounds: Bounds, aspect: number) {
  const name: ViewName = VIEWS.includes(view as ViewName) ? (view as ViewName) : 'iso';
  const direction = DIRECTION[name];
  const up: Point3 = name === 'top' || name === 'flat' ? [0, 0, 1] : [0, 1, 0];
  const target = frameTarget(bounds);
  const distance = frameDistance(bounds, aspect);
  const position: Point3 = [
    target[0] + direction[0] * distance,
    target[1] + direction[1] * distance,
    target[2] + direction[2] * distance,
  ];
  return { view: name, position, target, up, distance };
}

// THREE discards a fragment when normal·point + constant < 0.
// The plane keeps coordinates at or below `position` on the chosen axis.
export function clipSpecification(bounds: Bounds, axis: Axis, t: number) {
  const index = axisIndex(axis);
  const clamped = Math.min(1, Math.max(0, Number.isFinite(t) ? t : 1));
  const position = bounds.min[index] + clamped * (bounds.max[index] - bounds.min[index]);
  const normal: Point3 = [0, 0, 0];
  normal[index] = -1;
  // At 100 % the plane would sit exactly on the outer face and clip it at random (coplanar
  // fragments): pushed just past the bounds, it keeps the whole plate.
  const margin = clamped === 1 ? Math.max(0.01, 0.01 * (bounds.max[index] - bounds.min[index])) : 0;
  return { axis, t: clamped, position_mm: position, normal, constant: position + margin };
}

export function clipKeeps(spec: { normal: Point3; constant: number }, point: Point3) {
  return spec.normal[0] * point[0] + spec.normal[1] * point[1] + spec.normal[2] * point[2] + spec.constant >= -1e-9;
}

export function firstVisibleHit<T extends { point: { x: number; y: number; z: number } }>(
  hits: T[],
  spec: { normal: Point3; constant: number },
): T | undefined {
  // Raycaster returns distance-sorted hits but does not apply material clipping.
  return hits.find((hit) => clipKeeps(spec, [hit.point.x, hit.point.y, hit.point.z]));
}

type ProbePointer = { pointerId: number; button: number; clientX: number; clientY: number };
export function createProbeGesture(pick: (x: number, y: number) => void) {
  let down: { pointerId: number; x: number; y: number; moved: boolean } | null = null;
  const cancel = () => {
    down = null;
  };
  return {
    press(event: ProbePointer) {
      down =
        event.button === 0 && !down
          ? { pointerId: event.pointerId, x: event.clientX, y: event.clientY, moved: false }
          : null;
    },
    move(event: ProbePointer) {
      if (down && event.pointerId === down.pointerId && Math.hypot(event.clientX - down.x, event.clientY - down.y) > 4)
        down.moved = true;
    },
    release(event: ProbePointer) {
      const start = down;
      cancel();
      if (
        !start ||
        event.pointerId !== start.pointerId ||
        event.button !== 0 ||
        start.moved ||
        Math.hypot(event.clientX - start.x, event.clientY - start.y) > 4
      )
        return;
      // Read at release, including touch/clicks with no preceding hover event.
      pick(event.clientX, event.clientY);
    },
    cancel,
  };
}

function barycentric(point: [number, number], a: Point3, b: Point3, c: Point3): [number, number, number] | null {
  const denominator = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]);
  if (Math.abs(denominator) < 1e-12) return null;
  const w0 = ((b[1] - c[1]) * (point[0] - c[0]) + (c[0] - b[0]) * (point[1] - c[1])) / denominator;
  const w1 = ((c[1] - a[1]) * (point[0] - c[0]) + (a[0] - c[0]) * (point[1] - c[1])) / denominator;
  return [w0, w1, 1 - w0 - w1];
}

export function probeFromVertices(
  data: ViewData,
  element: number,
  face: 1 | -1,
  weights: [number, number, number],
  nodeIndices: [number, number, number],
): ProbeReading {
  const triangles = data.triangles,
    nodes = data.positions_mm,
    displacement = data.displacements_mm,
    stress = data.stress;
  const triangle = triangles?.[element - 1];
  if (!triangle || !nodes || !displacement || !stress || (face !== 1 && face !== -1)) return { covered: false };
  const same = [...triangle]
    .sort((a, b) => a - b)
    .every((node, index) => node === [...nodeIndices].sort((a, b) => a - b)[index]);
  const weightSum = weights[0] + weights[1] + weights[2];
  if (!same || weights.some((weight) => !Number.isFinite(weight) || weight < -1e-6) || Math.abs(weightSum - 1) > 1e-5)
    return { covered: false };
  const position: Point3 = [0, 0, 0];
  const motion: Point3 = [0, 0, 0];
  let vonMises = 0;
  for (let index = 0; index < 3; index++) {
    const node = nodeIndices[index];
    const source = nodes[node];
    const moved = displacement[node];
    if (!source || !moved) return { covered: false };
    position[0] += weights[index] * source[0];
    position[1] += weights[index] * source[1];
    position[2] += weights[index] * (source[2] + (face * data.thickness_mm) / 2);
    motion[0] += weights[index] * moved[0];
    motion[1] += weights[index] * moved[1];
    motion[2] += weights[index] * moved[2];
    const scalar =
      stress.location === 'node_faces'
        ? (face > 0 ? stress.top_MPa : stress.bottom_MPa)?.[node]
        : stress.element_MPa?.[element - 1];
    if (scalar === undefined || !Number.isFinite(scalar)) return { covered: false };
    vonMises += weights[index] * scalar;
  }
  if (![...position, ...motion, vonMises].every(Number.isFinite)) return { covered: false };
  return {
    covered: true,
    element,
    face,
    position_mm: position,
    displacement_mm: motion,
    displacement_norm_mm: Math.hypot(...motion),
    von_mises_MPa: vonMises,
    method: stress.display_method,
    interpolation:
      stress.location === 'node_faces'
        ? 'interpolation linéaire des sommets de la face, sans interpolation quadratique S6 ni rotation des normales'
        : 'enveloppe constante de l’élément affiché, sans moyenne entre éléments ni interpolation quadratique S6',
  };
}

// Same linear weights as sample_fields on the shell mid-surface. Outside every
// triangle, including a hole, this returns no value instead of raising.
export function probeMesh(data: ViewData, xy: [number, number], face: 1 | -1 = 1): ProbeReading {
  const triangles = data.triangles ?? [],
    nodes = data.positions_mm;
  if (!nodes) return { covered: false };
  for (let index = 0; index < triangles.length; index++) {
    const [a, b, c] = triangles[index];
    const weights = barycentric(xy, nodes[a], nodes[b], nodes[c]);
    if (!weights || weights.some((weight) => weight < -1e-7)) continue;
    return probeFromVertices(data, index + 1, face, weights, [a, b, c]);
  }
  return { covered: false };
}

export function formatProbe(reading: ProbeReading) {
  if (!reading.covered) return 'Hors métal : aucune valeur';
  const [x, y, z] = reading.displacement_mm;
  const [px, py, pz] = reading.position_mm;
  const side = reading.face > 0 ? 'face +Z' : 'face −Z';
  return `Élément ${reading.element} du maillage affiché · ${side} · ${reading.interpolation} · Ux ${fmt(x)} mm · Uy ${fmt(y)} mm · Uz ${fmt(z)} mm · norme ${fmt(reading.displacement_norm_mm)} mm · σVM ${fmt(reading.von_mises_MPa)} MPa · ${reading.method} · position ${fmt(px)} ; ${fmt(py)} ; ${fmt(pz)} mm`;
}

/** Where the camera looks from, in words: what the arrow keys changed. */
export function describeDirection([x, y, z]: Point3) {
  const degrees = (angle: number) => Math.round((angle * 180) / Math.PI);
  const around = degrees(Math.atan2(x, z)),
    above = degrees(Math.atan2(y, Math.hypot(x, z)));
  const side = Math.abs(around) > 90 ? 180 - Math.abs(around) : Math.abs(around);
  return [
    Math.abs(around) > 90 ? 'Face arrière' : 'Face avant',
    side && `vue ${side}° à ${around > 0 ? 'droite' : 'gauche'} du panneau`,
    above && `${Math.abs(above)}° ${above > 0 ? 'au-dessus' : 'au-dessous'}`,
  ]
    .filter(Boolean)
    .join(' · ');
}

export function formatSurface(kind: 'wall' | 'geometry') {
  return kind === 'wall'
    ? 'Chant : aucune contrainte calculée. Les valeurs sont limitées aux faces +Z et −Z.'
    : 'Géométrie sans résultat mécanique : aucune contrainte ni déplacement.';
}

const statuses: Record<string, string> = {
  satisfactory: 'Satisfaisant',
  insufficient: 'Insuffisant',
  not_converged: 'Non convergé',
  not_evaluated: 'Non évalué',
};
export const numericalLabel = (status?: string) => statuses[status ?? ''] ?? status ?? 'Non renseigné';

export function inspectionRecord(
  data: ViewData,
  options: {
    projection: 'perspective' | 'orthographic';
    scale: number;
    reference: boolean;
    showLoads?: boolean;
    clipAxis: Axis;
    clipPositionMm: number;
    field: string;
    shownMax: number;
    physicalMax: number;
    stressSqrt?: boolean;
  },
) {
  const solver = data.solver === 'aster' ? 'Code_Aster' : data.solver === 'calculix' ? 'CalculiX' : 'Sans solveur';
  const deflection = options.field === 'deflection';
  const stressSqrt = !deflection && options.field === 'stress' && Boolean(options.stressSqrt);
  const saturated =
    !deflection &&
    options.field === 'stress' &&
    options.shownMax > 0 &&
    options.physicalMax > options.shownMax * (1 + 1e-6);
  const scaleText = deflection
    ? `Flèche normale |Uz| de 0 à ${fmt(options.shownMax)} mm`
    : options.field === 'yield'
      ? 'Échelle du rapport σVM/fy, 0 à 2, sans unité'
      : options.field === 'metal'
        ? 'Affichage métal, sans carte de contraintes'
        : `Échelle des contraintes${stressSqrt ? ' (racine carrée √)' : ''} 0 à ${fmt(options.shownMax)}${saturated ? '+' : ''} MPa${options.shownMax !== options.physicalMax ? ` · maximum calculé ${fmt(options.physicalMax)} MPa` : ''}`;
  const lines = [
    `Calcul ${data.run_id ?? 'aucun'} · panneau ${data.panel} · épaisseur ${fmt(data.thickness_mm)} mm`,
    `Révision ${data.revision_id ?? 'non renseignée'} · ${data.current ? 'configuration courante' : 'ancienne configuration'} · masse ${fmt(data.mass_kg)} kg · poids de référence ${fmt(data.weight_N)} N`,
    `Solveur ${solver} · état numérique ${numericalLabel(data.numerical_status)} · qualification physique non évaluée`,
    `Unités mm et MPa · amplification ×${fmt(options.scale)} · ${options.scale === 0 ? 'géométrie non déformée' : options.scale === 1 ? 'déformée élastique réelle' : 'facteur d’affichage, pas un pli permanent'}`,
    scaleText,
    `Projection ${options.projection === 'orthographic' ? 'orthographique' : 'perspective'} · coupe ${options.clipAxis.toUpperCase()} = ${fmt(options.clipPositionMm)} mm · repère centré`,
    options.reference
      ? 'Référence non déformée superposée, même repère et épaisseur réelle. Ce n’est pas un pli permanent.'
      : 'Référence non déformée masquée.',
    deflection
      ? 'Déplacement normal interpolé aux sommets, en millimètres réels.'
      : (data.stress?.display_method ?? 'Pas de champ de contraintes sur cette vue.'),
    'La face coupée n’est pas une contrainte calculée. La coupe montre l’approximation du rendu, pas une solution dans l’épaisseur.',
  ];
  if (options.showLoads && data.load_context?.status === 'available') {
    const c = data.load_context;
    const peak = data.peak_normal;
    if (peak?.displacement_mm && Math.abs(peak.signed_mm) >= 0.0005)
      lines.push(
        `Point rose · flèche normale ${fmt(peak.signed_mm)} mm · position [${peak.position_mm.map(fmt).join(' ; ')}] mm`,
      );
    lines.push(
      `Appuis bleus : ${c.support} · pression violette ${fmt(c.pressure_MPa)} MPa selon +Z · poids propre noir [${c.gravity_force_N.map(fmt).join(' ; ')}] N`,
      'Symboles sur référence non déformée, non coupés ; taille schématique, sans échelle de force.',
    );
  }
  const legend =
    options.field === 'yield'
      ? {
          title: 'σVM / limite · sans unité',
          labels: ['0', '1', '≥ 2'],
          stops: ['#397092', '#ddd1a1', '#f1ad46', '#b43242'],
        }
      : {
          title: deflection ? '|Uz| · mm' : `von Mises · MPa${stressSqrt ? ' (échelle √)' : ''}`,
          labels: [
            '0',
            fmt(stressSqrt ? options.shownMax / 4 : options.shownMax / 2),
            fmt(options.shownMax) + (saturated ? '+' : ''),
          ],
          stops: ['#2443a2', '#1786ba', '#54c7b7', '#f1d45d', '#df6e32', '#a91d39'],
        };
  return { lines, legend };
}

/** Lines cut between words so that each fits the width: squeezed text is not read. */
export function wrapLines(lines: readonly string[], width: number, measure: (text: string) => number): string[] {
  return lines.flatMap((line) => {
    const wrapped = [''];
    for (const word of line.split(' ')) {
      const longer = wrapped.at(-1) ? `${wrapped.at(-1)} ${word}` : word;
      if (wrapped.at(-1) && measure(longer) > width) wrapped.push(word);
      else wrapped[wrapped.length - 1] = longer;
    }
    return wrapped;
  });
}

export function captureLayout(viewWidth: number, viewHeight: number, lineCount: number) {
  const lineHeight = 18,
    padding = 16,
    legendHeight = 48,
    gap = 8;
  const textBlock = lineCount * lineHeight;
  const legendTop = padding + textBlock + gap;
  const footerHeight = legendTop + legendHeight + padding;
  return {
    viewWidth,
    viewHeight,
    footerHeight,
    legendTop,
    legendHeight,
    legendBottom: legendTop + legendHeight,
    labelBaseline: legendTop + 28,
    textTop: padding,
    lineHeight,
    totalHeight: viewHeight + footerHeight,
  };
}

export function inspectionFilename(data: ViewData) {
  const raw = `inspection-panneau-${data.panel}-${data.solver ?? 'geometrie'}-${data.run_id ?? 'sans-calcul'}`;
  return `${raw.replace(/[^a-zA-Z0-9._-]+/g, '-')}.png`;
}

export function parseViewPreference(raw: string | null): {
  projection: 'perspective' | 'orthographic';
  view: ViewName;
} {
  try {
    const value = JSON.parse(raw ?? '');
    return {
      projection: value.projection === 'orthographic' ? 'orthographic' : 'perspective',
      view: VIEWS.includes(value.view) ? value.view : 'iso',
    };
  } catch {
    return { projection: 'perspective', view: 'iso' };
  }
}

export function serializeViewPreference(value: { projection: string; view: string }) {
  const parsed = parseViewPreference(JSON.stringify(value));
  return JSON.stringify({ projection: parsed.projection, view: parsed.view, units: 'mm' });
}
