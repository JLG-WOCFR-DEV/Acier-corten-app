import type { Motif } from './motifCatalog';
import type { Point3, ViewData } from './plateGeometry';
import type { LoadContext } from './loadOverlay';

export const weightSupports = ['clamped_bottom', 'clamped_perimeter', 'simply_supported_perimeter'] as const;
export type WeightSupport = (typeof weightSupports)[number];
export type WeightSettings = { thickness: number; density: number; inclination: number; support: WeightSupport };
type Basis = {
  displacements_mm: Point3[];
  resultants: number[][];
  reaction_force_N: Point3;
  reaction_moment_Nmm: Point3;
  balance: { passed: boolean; relative_force_error: number; relative_moment_error: number };
  free_dof_equilibrium: { relative_force_error: number; relative_moment_error: number; tolerance: number };
};
type Response = { status: 'available'; constraints: [number, number[]][]; y: Basis; z: Basis };
export type WeightPanel = {
  panel: number;
  geometry: ViewData;
  geometry_sha256: string;
  area_mm2: number;
  calculation_area_mm2?: number;
  centroid_mm: Point3;
  status: 'available' | 'unsupported' | 'failed' | 'preparing';
  reason?: string;
  positions_mm?: Point3[];
  triangles?: number[][];
  responses?: Record<WeightSupport, Response>;
  mesh_quality?: Record<string, unknown>;
};
export type WeightModel = {
  schema_version: 1;
  kind: 'BrowserSelfWeightModel';
  motif_id: string;
  source_sha256: string;
  title: string;
  reference_thickness_mm: number;
  material: { E_MPa: number; poisson: number; density_kg_m3: number };
  gravity_m_s2: number;
  solver: string;
  solver_image: string;
  resourceSha256?: string;
  panels: WeightPanel[];
};

export type ProjectWeightPanel = { index: number; hash: string };

/** A catalogue source can survive edits to the panel geometry and its framing. */
export function matchesProjectPanel(model: WeightModel, panel: ProjectWeightPanel) {
  return model.panels[panel.index - 1]?.geometry_sha256 === panel.hash;
}

export function weightSettingsError(settings: WeightSettings): string | null {
  if (!Number.isFinite(settings.thickness) || settings.thickness < 0.5 || settings.thickness > 12)
    return 'Épaisseur : saisir une valeur entre 0,5 et 12 mm.';
  if (!Number.isFinite(settings.density) || settings.density < 1000 || settings.density > 12000)
    return 'Masse volumique : saisir une valeur entre 1 000 et 12 000 kg/m³.';
  if (!Number.isFinite(settings.inclination) || settings.inclination < 0 || settings.inclination > 90)
    return 'Inclinaison : saisir une valeur entre 0° (verticale) et 90° (couchée).';
  if (!weightSupports.includes(settings.support)) return 'Choisir un appui proposé.';
  return null;
}

const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);
const positive = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v) && v > 0;
const equilibrated = (v: unknown) => typeof v === 'number' && Number.isFinite(v) && v >= 0 && v <= 1e-5;
const vector = (v: unknown, length: number): v is number[] =>
  Array.isArray(v) && v.length === length && v.every((x) => typeof x === 'number' && Number.isFinite(x));
const table = (v: unknown, length: number, width: number) =>
  Array.isArray(v) && v.length === length && v.every((row) => vector(row, width));

/** Reject obsolete sources, incomplete fields and non-finite responses before displaying any result. */
export function decodeWeightModel(value: unknown, motif: Motif): WeightModel {
  const fail = (): never => {
    throw Error('Données de poids propre incompatibles avec ce motif.');
  };
  if (
    !record(value) ||
    value.schema_version !== 1 ||
    value.kind !== 'BrowserSelfWeightModel' ||
    value.motif_id !== motif.id ||
    value.source_sha256 !== motif.sourceSha256 ||
    value.support_model !== 'simple_perimeter_with_continuous_bottom_in_plane_bearing_v1' ||
    !positive(value.reference_thickness_mm) ||
    !positive(value.gravity_m_s2) ||
    !record(value.material) ||
    !positive(value.material.E_MPa) ||
    !positive(value.material.density_kg_m3) ||
    typeof value.material.poisson !== 'number' ||
    value.material.poisson <= -1 ||
    value.material.poisson >= 0.5 ||
    !Array.isArray(value.panels) ||
    value.panels.length !== motif.panels
  )
    return fail();
  for (const [index, p] of value.panels.entries()) {
    if (
      !record(p) ||
      p.panel !== index + 1 ||
      !positive(p.area_mm2) ||
      (p.calculation_area_mm2 !== undefined && !positive(p.calculation_area_mm2)) ||
      !vector(p.centroid_mm, 3) ||
      !record(p.geometry) ||
      p.geometry.kind !== 'geometry' ||
      p.geometry.width_mm !== motif.panelWidthMm ||
      p.geometry.height_mm !== motif.panelHeightMm ||
      !Array.isArray(p.geometry.polygons) ||
      !p.geometry.polygons.length
    )
      return fail();
    for (const poly of p.geometry.polygons) {
      if (
        !record(poly) ||
        !Array.isArray(poly.outer) ||
        poly.outer.length < 4 ||
        !poly.outer.every((point) => vector(point, 2)) ||
        !Array.isArray(poly.holes) ||
        !poly.holes.every((ring) => Array.isArray(ring) && ring.length >= 4 && ring.every((point) => vector(point, 2)))
      )
        return fail();
    }
    if (p.status !== 'available') {
      if (!['unsupported', 'failed', 'preparing'].includes(String(p.status))) return fail();
      continue;
    }
    if (
      !Array.isArray(p.positions_mm) ||
      !p.positions_mm.length ||
      p.positions_mm.length > 200000 ||
      !p.positions_mm.every((v) => vector(v, 3)) ||
      !Array.isArray(p.triangles) ||
      !p.triangles.length ||
      p.triangles.length > 200000 ||
      !record(p.responses)
    )
      return fail();
    const count = p.positions_mm.length;
    if (!p.triangles.every((t) => vector(t, 3) && t.every((i) => Number.isInteger(i) && i >= 0 && i < count)))
      return fail();
    for (const support of weightSupports) {
      const response = p.responses[support];
      if (
        !record(response) ||
        response.status !== 'available' ||
        !Array.isArray(response.constraints) ||
        !response.constraints.length
      )
        return fail();
      for (const c of response.constraints) {
        if (
          !Array.isArray(c) ||
          c.length !== 2 ||
          !Number.isInteger(c[0]) ||
          c[0] < 0 ||
          c[0] >= count ||
          !Array.isArray(c[1]) ||
          !c[1].every((d: unknown) => Number.isInteger(d) && Number(d) >= 1 && Number(d) <= 6)
        )
          return fail();
      }
      for (const axis of ['y', 'z']) {
        const b = response[axis];
        if (
          !record(b) ||
          !table(b.displacements_mm, count, 3) ||
          !table(b.resultants, count, 6) ||
          !vector(b.reaction_force_N, 3) ||
          !vector(b.reaction_moment_Nmm, 3) ||
          !record(b.balance) ||
          b.balance.passed !== true ||
          !equilibrated(b.balance.relative_force_error) ||
          !equilibrated(b.balance.relative_moment_error) ||
          !record(b.free_dof_equilibrium) ||
          !equilibrated(b.free_dof_equilibrium.relative_force_error) ||
          !equilibrated(b.free_dof_equilibrium.relative_moment_error)
        )
          return fail();
      }
    }
  }
  return value as unknown as WeightModel;
}

const mises = (sx: number, sy: number, xy: number) => Math.sqrt(Math.max(0, sx * sx - sx * sy + sy * sy + 3 * xy * xy));

/** Exact parameter evaluation of the discretized, flat, homogeneous linear DKT model.
 * K_membrane ∝ t, K_bending ∝ t³, F_weight ∝ density*t. Recombine tensors BEFORE von Mises.
 * Basis Y and Z contain real gravitational loads, never the old pressure demonstrations.
 */
export function calculateSelfWeight(model: WeightModel, panelIndex: number, settings: WeightSettings): ViewData {
  const error = weightSettingsError(settings);
  if (error) throw Error(error);
  const panel = model.panels[panelIndex];
  if (!panel) throw Error('Panneau absent du motif.');
  const area = panel.status === 'available' ? (panel.calculation_area_mm2 ?? panel.area_mm2) : panel.area_mm2;
  const mass = area * settings.thickness * settings.density * 1e-9;
  const common = {
    ...panel.geometry,
    thickness_mm: settings.thickness,
    mass_kg: mass,
    weight_N: mass * model.gravity_m_s2,
    current: true,
  };
  if (panel.status !== 'available' || !panel.responses || !panel.positions_mm || !panel.triangles) return common;
  const response = panel.responses[settings.support];
  const angle = (settings.inclination * Math.PI) / 180;
  const cy = settings.inclination === 90 ? 0 : Math.cos(angle);
  const cz = settings.inclination === 0 ? 0 : Math.sin(angle);
  const density = settings.density / model.material.density_kg_m3;
  const thickness = settings.thickness / model.reference_thickness_mm;
  const displacements = response.y.displacements_mm.map(
    (y, i) =>
      y.map(
        (v, d) => ((cy * v + cz * response.z.displacements_mm[i][d]) * density) / (d === 2 ? thickness * thickness : 1),
      ) as Point3,
  );
  const top: number[] = [],
    bottom: number[] = [];
  response.y.resultants.forEach((y, i) => {
    const r = y.map((v, d) => (cy * v + cz * response.z.resultants[i][d]) * density * thickness);
    for (const [sign, face] of [
      [1, top],
      [-1, bottom],
    ] as const) {
      const s = r.slice(0, 3).map((n, d) => n / settings.thickness + (sign * 6 * r[d + 3]) / settings.thickness ** 2);
      face.push(mises(s[0], s[1], s[2]));
    }
  });
  const maximum = displacements.reduce((m, u) => Math.max(m, Math.hypot(...u)), 0);
  const maxNormal = displacements.reduce((m, u) => Math.max(m, Math.abs(u[2])), 0);
  const maxStress = top.reduce((m, v, i) => Math.max(m, v, bottom[i]), 0);
  const gravity: Point3 = [0, cy ? -model.gravity_m_s2 * cy : 0, cz ? -model.gravity_m_s2 * cz : 0];
  const force = gravity.map((v) => v * mass) as Point3;
  const constrained = new Set(response.constraints.filter(([, dofs]) => dofs.includes(3)).map(([node]) => node));
  const edges = new Map<string, { pair: number[]; count: number }>();
  for (const tri of panel.triangles)
    for (let j = 0; j < 3; j++) {
      const pair = [tri[j], tri[(j + 1) % 3]].sort((a, b) => a - b),
        key = pair.join(':');
      const edge = edges.get(key);
      if (edge) edge.count++;
      else edges.set(key, { pair, count: 1 });
    }
  const positions = panel.positions_mm;
  const context: LoadContext = {
    status: 'available',
    coordinates: 'mechanical_y_up',
    support: settings.support,
    support_segments_mm: [...edges.values()]
      .filter((e) => e.count === 1 && e.pair.every((i) => constrained.has(i)))
      .map(({ pair }) => [positions[pair[0]], positions[pair[1]]]),
    anchors:
      settings.support === 'simply_supported_perimeter'
        ? response.constraints
            .filter(([, ds]) => ds.some((d) => d < 3))
            .map(([i, dofs]) => ({ position_mm: positions[i], dofs }))
        : [],
    pressure_MPa: 0,
    pressure_force_N: [0, 0, 0],
    pressure_points_mm: [],
    gravity_m_s2: gravity,
    gravity_force_N: force,
    centroid_mm: panel.centroid_mm,
    applied_force_N: force,
    symbol_convention: 'undeformed_reference_schematic_lengths',
    source: 'Poids propre recalculé · bases Code_Aster DKT',
  };
  const large = maxNormal / settings.thickness > 0.2;
  return {
    ...common,
    kind: 'result',
    positions_mm: positions,
    triangles: panel.triangles,
    displacements_mm: displacements,
    stress: {
      location: 'node_faces',
      top_MPa: top,
      bottom_MPa: bottom,
      max_MPa: maxStress,
      units: 'MPa',
      display_method:
        'Code_Aster DKT : tenseurs N/t ± 6M/t² recombinés sous poids propre, puis von Mises aux deux faces.',
    },
    max_displacement_mm: maximum,
    self_weight_force_N: force,
    load_context: context,
    solver: 'aster',
    numerical_status: 'not_evaluated',
    model_assessment: {
      status: large ? 'review_required' : 'missing_data',
      messages: large ? ['Flèche supérieure à 0,2 épaisseur : les petits déplacements sont à examiner.'] : [],
      limitations: [
        'Plaque plane élastique linéaire. Appuis idéaux ; flambement, contact, fixations et déformations permanentes non calculés.',
      ],
      yield: {
        status: 'not_evaluated',
        strength_MPa: null,
        stress_MPa: maxStress,
        ratio: null,
        source: null,
        thickness_range_mm: null,
      },
      geometric: {
        status: large ? 'review_required' : 'not_evaluated',
        max_normal_mm: maxNormal,
        deflection_over_thickness: maxNormal / settings.thickness,
        indicative_threshold: 0.2,
        normative: false,
      },
      fatigue: { status: 'not_evaluated', application: 'single_static', cycles: null, life_cycles: null },
      permanent_set: { status: 'not_computed', residual_displacement_mm: null },
    },
  };
}
