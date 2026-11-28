import { calculateSelfWeight, weightSettingsError, type WeightModel, type WeightSettings } from './selfWeight.ts';
import type { Point3, ViewData } from './plateGeometry';

export type NonlinearSettings = WeightSettings & {
  yieldMPa: number;
  hardeningMPa: number;
  imperfectionMm: number;
};
export type RitzBasis = {
  relaxation_mm: number[][];
  relaxation_amplitude_per_mm2: number;
  curvature_per_mm: number[][];
  membrane_residual: number;
  bending_work_error: number;
  membrane_work_error: number;
};
export type RitzResource = {
  schema_version: 1;
  kind: 'BrowserRitzBasis';
  motif_id: string;
  source_sha256: string;
  linear_model_sha256: string;
  panel: number;
  support: WeightSettings['support'];
  basis: RitzBasis;
};
export const nonlinearSettingsError = (s: NonlinearSettings): string | null =>
  weightSettingsError(s) ??
  (!Number.isFinite(s.yieldMPa) || s.yieldMPa < 50 || s.yieldMPa > 1200
    ? 'Limite élastique : saisir entre 50 et 1 200 MPa.'
    : !Number.isFinite(s.hardeningMPa) || s.hardeningMPa < 0 || s.hardeningMPa > 21000
      ? 'Écrouissage H : saisir entre 0 et 21 000 MPa.'
      : !Number.isFinite(s.imperfectionMm) || Math.abs(s.imperfectionMm) > 10
        ? 'Défaut initial : saisir entre −10 et +10 mm.'
        : null);

const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object';
const table = (v: unknown, rows: number, columns: number) =>
  Array.isArray(v) &&
  v.length === rows &&
  v.every((r) => Array.isArray(r) && r.length === columns && r.every(Number.isFinite));
export function decodeRitzResource(
  value: unknown,
  model: WeightModel,
  panel: number,
  support: WeightSettings['support'],
): RitzBasis {
  const p = model.panels[panel];
  const invalid = () => {
    throw Error('Base non linéaire incompatible avec le motif ou les appuis.');
  };
  if (
    !record(value) ||
    value.schema_version !== 1 ||
    value.kind !== 'BrowserRitzBasis' ||
    value.motif_id !== model.motif_id ||
    value.source_sha256 !== model.source_sha256 ||
    !model.resourceSha256 ||
    value.linear_model_sha256 !== model.resourceSha256 ||
    value.panel !== panel + 1 ||
    value.support !== support ||
    !record(value.basis) ||
    !table(value.basis.relaxation_mm, p.positions_mm?.length ?? 0, 2) ||
    !table(value.basis.curvature_per_mm, p.triangles?.length ?? 0, 9)
  )
    return invalid();
  const basis = value.basis as unknown as RitzBasis;
  if (!Number.isFinite(basis.relaxation_amplitude_per_mm2) || basis.relaxation_amplitude_per_mm2 <= 0) return invalid();
  if (
    ![basis.bending_work_error, basis.membrane_work_error, basis.membrane_residual].every(
      (v) => Number.isFinite(v) && v >= 0,
    ) ||
    basis.bending_work_error > 0.005 ||
    basis.membrane_work_error > 0.005 ||
    basis.membrane_residual > 1e-7
  )
    return invalid();
  for (const [node, ds] of p.responses![support].constraints)
    for (const d of ds) if (d <= 2 && Math.abs(basis.relaxation_mm[node][d - 1]) > 1e-12) return invalid();
  return basis;
}

export type PlaneMaterial = { E: number; nu: number; yield: number; H: number };
/** Associative J2, plane stress, isotropic linear hardening. Engineering shear strain.
 * Scalar consistency solve; never a 3D radial return with sigma_zz discarded.
 * old = [plastic ex, plastic ey, plastic gamma_xy, equivalent plastic strain].
 * out = stress xyz (xy shear), then symmetric consistent tangent xx,xy,xs,yy,ys,ss.
 * Every Newton trial reads the SAME last converged history.
 */
export function planeStressReturn(
  ex: number,
  ey: number,
  gamma: number,
  old: Float64Array,
  index: number,
  material: PlaneMaterial,
  out: Float64Array,
  next?: Float64Array,
) {
  const { E, nu, yield: fy, H } = material,
    c = E / (1 - nu * nu),
    g = E / (2 * (1 + nu));
  const tx = c * (ex - old[index] + nu * (ey - old[index + 1]));
  const ty = c * (ey - old[index + 1] + nu * (ex - old[index]));
  const ts = g * (gamma - old[index + 2]),
    y = fy + H * old[index + 3];
  const trial = Math.sqrt(Math.max(0, tx * tx - tx * ty + ty * ty + 3 * ts * ts));
  let sx = tx,
    sy = ty,
    ss = ts,
    eta = 0,
    q = trial;
  if (trial > y * (1 + 1e-12)) {
    const sum = tx + ty,
      diff = tx - ty,
      a = E / (2 * (1 - nu)),
      b = 3 * g;
    let lo = 0,
      hi = H > 0 ? 1 / H : Math.max(1 / g, trial / (g * y));
    for (let it = 0; it < 45; it++) {
      const da = 1 + a * eta,
        db = 1 + b * eta;
      const s = sum / da,
        d = diff / db,
        t = ts / db;
      q = Math.sqrt((s * s) / 4 + (3 * d * d) / 4 + 3 * t * t);
      const f = q * (1 - H * eta) - y;
      if (Math.abs(f) <= y * 1e-11) break;
      if (f > 0) lo = eta;
      else hi = eta;
      const dq = -((a * s * s) / (4 * da) + (b * ((3 * d * d) / 4 + 3 * t * t)) / db) / q;
      const candidate = eta - f / (dq * (1 - H * eta) - H * q);
      eta = candidate > lo && candidate < hi ? candidate : (lo + hi) / 2;
    }
    const s = sum / (1 + a * eta),
      d = diff / (1 + b * eta);
    sx = (s + d) / 2;
    sy = (s - d) / 2;
    ss = ts / (1 + b * eta);
    q = Math.sqrt(sx * sx - sx * sy + sy * sy + 3 * ss * ss);
    if (!Number.isFinite(q) || Math.abs(q * (1 - H * eta) - y) > y * 1e-8)
      throw Error('Retour plastique non convergé.');
  }
  out[0] = sx;
  out[1] = sy;
  out[2] = ss;
  if (eta === 0) {
    out[3] = out[6] = c;
    out[4] = c * nu;
    out[5] = out[7] = 0;
    out[8] = g;
  } else {
    const sumT = E / (1 - nu) / (1 + (eta * E) / (2 * (1 - nu)));
    const diffT = E / (1 + nu) / (1 + eta * 3 * g);
    const a = (sumT + diffT) / 2,
      b = (sumT - diffT) / 2,
      d = g / (1 + eta * 3 * g);
    const nx = (sx - sy / 2) / q,
      ny = (sy - sx / 2) / q,
      ns = (3 * ss) / q;
    const vx = a * nx + b * ny,
      vy = b * nx + a * ny,
      vs = d * ns;
    const factor = (1 - H * eta) / ((1 - H * eta) * (nx * vx + ny * vy + ns * vs) + H);
    out[3] = a - factor * vx * vx;
    out[4] = b - factor * vx * vy;
    out[5] = -factor * vx * vs;
    out[6] = a - factor * vy * vy;
    out[7] = -factor * vy * vs;
    out[8] = d - factor * vs * vs;
  }
  if (next) {
    next[index] = old[index] + eta * (sx - sy / 2);
    next[index + 1] = old[index + 1] + eta * (sy - sx / 2);
    next[index + 2] = old[index + 2] + eta * 3 * ss;
    next[index + 3] = old[index + 3] + eta * q;
  }
}

// Seven through-thickness Gauss points; three exact DKT surface integration points.
export const layerGauss = [
  [-0.9491079123427585, 0.1294849661688697],
  [-0.7415311855993945, 0.2797053914892767],
  [-0.4058451513773972, 0.3818300505051189],
  [0, 0.4179591836734694],
  [0.4058451513773972, 0.3818300505051189],
  [0.7415311855993945, 0.2797053914892767],
  [0.9491079123427585, 0.1294849661688697],
];
export type RitzSystem = {
  points: Float64Array; // 13 values per surface Gauss point: area, Bpsi(3), Bchi(3), H(3), curvature(3)
  psi: number[][];
  phi: number[];
  chi: number[][];
  load: number[];
  maxSlope: number;
  bucklingFactor: number | null;
  elasticBending: number;
  relaxationScale: number;
};
export function prepareRitz(
  model: WeightModel,
  panelIndex: number,
  settings: NonlinearSettings,
  basis: RitzBasis,
): RitzSystem {
  const panel = model.panels[panelIndex],
    positions = panel.positions_mm!,
    triangles = panel.triangles!;
  const r = panel.responses![settings.support];
  let ay = 0,
    az = 0;
  for (const u of r.y.displacements_mm) ay = Math.max(ay, Math.hypot(u[0], u[1]));
  for (const u of r.z.displacements_mm) az = Math.max(az, Math.abs(u[2]));
  if (!(ay > 0) || !(az > 0)) throw Error('Mode de référence nul pour le calcul non linéaire.');
  const psi = r.y.displacements_mm.map((u) => [u[0] / ay, u[1] / ay]);
  const phi = r.z.displacements_mm.map((u) => u[2] / az),
    chi = basis.relaxation_mm;
  const points = new Float64Array(triangles.length * 3 * 13),
    load = [0, 0, 0];
  const t = settings.thickness,
    E = model.material.E_MPa,
    nu = model.material.poisson;
  const c = E / (1 - nu * nu),
    g = E / (2 * (1 + nu));
  const cy = settings.inclination === 90 ? 0 : Math.cos((settings.inclination * Math.PI) / 180);
  const cz = settings.inclination === 0 ? 0 : Math.sin((settings.inclination * Math.PI) / 180);
  const traction = -settings.density * 1e-9 * t * model.gravity_m_s2;
  let maxSlope = 0,
    kb = 0;
  const km = [0, 0, 0],
    fm = [0, 0],
    geo = [0, 0];
  triangles.forEach((tri, i) => {
    const [a, b, d] = tri.map((n) => positions[n]);
    const determinant = (b[0] - a[0]) * (d[1] - a[1]) - (d[0] - a[0]) * (b[1] - a[1]);
    const area = Math.abs(determinant) / 2;
    const dx = [(b[1] - d[1]) / determinant, (d[1] - a[1]) / determinant, (a[1] - b[1]) / determinant];
    const dy = [(d[0] - b[0]) / determinant, (a[0] - d[0]) / determinant, (b[0] - a[0]) / determinant];
    const ep = [0, 0, 0],
      ec = [0, 0, 0];
    let gx = 0,
      gy = 0;
    tri.forEach((n, j) => {
      ep[0] += dx[j] * psi[n][0];
      ep[1] += dy[j] * psi[n][1];
      ep[2] += dy[j] * psi[n][0] + dx[j] * psi[n][1];
      ec[0] += dx[j] * chi[n][0];
      ec[1] += dy[j] * chi[n][1];
      ec[2] += dy[j] * chi[n][0] + dx[j] * chi[n][1];
      gx += dx[j] * phi[n];
      gy += dy[j] * phi[n];
      load[0] += (area / 3) * traction * cy * psi[n][1];
      load[1] += (area / 3) * traction * cz * phi[n];
      load[2] += (area / 3) * traction * cy * chi[n][1];
      fm[0] += (area / 3) * traction * cy * psi[n][1];
      fm[1] += (area / 3) * traction * cy * chi[n][1];
    });
    const h = [(gx * gx) / 2, (gy * gy) / 2, gx * gy];
    maxSlope = Math.max(maxSlope, Math.hypot(gx, gy));
    const product = (x: number[], y: number[]) =>
      c * (x[0] * y[0] + x[1] * y[1] + nu * (x[0] * y[1] + x[1] * y[0])) + g * x[2] * y[2];
    km[0] += area * t * product(ep, ep);
    km[1] += area * t * product(ep, ec);
    km[2] += area * t * product(ec, ec);
    geo[0] += area * t * 2 * product(h, ep);
    geo[1] += area * t * 2 * product(h, ec);
    for (let j = 0; j < 3; j++) {
      const curvature = basis.curvature_per_mm[i].slice(j * 3, j * 3 + 3);
      points.set([area / 3, ...ep, ...ec, ...h, ...curvature], (i * 3 + j) * 13);
      kb += (((area / 3) * t ** 3) / 12) * product(curvature, curvature);
    }
  });
  const det = km[0] * km[2] - km[1] ** 2;
  const qa = (fm[0] * km[2] - fm[1] * km[1]) / det,
    qc = (fm[1] * km[0] - fm[0] * km[1]) / det;
  const kg = qa * geo[0] + qc * geo[1];
  return {
    points,
    psi,
    phi,
    chi,
    load,
    maxSlope,
    bucklingFactor: kg < -kb * 1e-12 ? -kb / kg : null,
    elasticBending: kb,
    relaxationScale: basis.relaxation_amplitude_per_mm2,
  };
}

type Evaluation = {
  force: number[];
  tangent: number[];
  next: Float64Array;
  stress: number[];
  maxPlastic: number;
  plasticVolume: number;
};
export function evaluateRitz(
  system: RitzSystem,
  q: number[],
  history: Float64Array,
  material: PlaneMaterial,
  thickness: number,
  imperfection: number,
): Evaluation {
  const { points } = system,
    out = new Float64Array(9),
    next = new Float64Array(history.length);
  const force = [0, 0, 0],
    tangent = Array(9).fill(0),
    stress = Array(points.length / 39).fill(0);
  let maxPlastic = 0,
    plasticVolume = 0;
  const shape = new Float64Array(9),
    db = new Float64Array(9),
    strain = new Float64Array(3);
  const transverse = q[1] * (q[1] + 2 * imperfection),
    derivative = 2 * (q[1] + imperfection);
  for (let at = 0, ip = 0; at < points.length; at += 13, ip++) {
    for (let layer = 0; layer < layerGauss.length; layer++) {
      const z = (layerGauss[layer][0] * thickness) / 2,
        weight = (points[at] * layerGauss[layer][1] * thickness) / 2;
      const state = (ip * layerGauss.length + layer) * 4;
      for (let j = 0; j < 3; j++) {
        shape[j] = points[at + 1 + j];
        shape[j + 3] = derivative * points[at + 7 + j] + z * points[at + 10 + j];
        shape[j + 6] = points[at + 4 + j];
        strain[j] =
          q[0] * shape[j] + q[2] * shape[j + 6] + transverse * points[at + 7 + j] + q[1] * z * points[at + 10 + j];
      }
      planeStressReturn(strain[0], strain[1], strain[2], history, state, material, out, next);
      maxPlastic = Math.max(maxPlastic, next[state + 3]);
      if (next[state + 3] > 1e-9) plasticVolume += weight;
      const vm = Math.sqrt(Math.max(0, out[0] ** 2 - out[0] * out[1] + out[1] ** 2 + 3 * out[2] ** 2));
      const element = Math.floor(ip / 3);
      stress[element] = Math.max(stress[element], vm);
      for (let i = 0; i < 3; i++) {
        const k = i * 3,
          x = shape[k],
          y = shape[k + 1],
          s = shape[k + 2];
        force[i] += weight * (x * out[0] + y * out[1] + s * out[2]);
        db[k] = out[3] * x + out[4] * y + out[5] * s;
        db[k + 1] = out[4] * x + out[6] * y + out[7] * s;
        db[k + 2] = out[5] * x + out[7] * y + out[8] * s;
      }
      for (let i = 0; i < 3; i++)
        for (let j = 0; j < 3; j++)
          tangent[i * 3 + j] +=
            weight * (shape[i * 3] * db[j * 3] + shape[i * 3 + 1] * db[j * 3 + 1] + shape[i * 3 + 2] * db[j * 3 + 2]);
      tangent[4] += weight * 2 * (points[at + 7] * out[0] + points[at + 8] * out[1] + points[at + 9] * out[2]);
    }
  }
  return { force, tangent, next, stress, maxPlastic, plasticVolume };
}

/** Symmetric scaled Cholesky: refuses unstable stationary points. */
export function positiveSolve(matrix: number[], rhs: number[]): number[] | null {
  const scale = [0, 1, 2].map((i) => Math.sqrt(matrix[i * 3 + i]));
  if (!scale.every((v) => Number.isFinite(v) && v > 0)) return null;
  const a = matrix.map((v, i) => v / (scale[Math.floor(i / 3)] * scale[i % 3]));
  const l10 = a[3],
    l20 = a[6],
    p1 = 1 - l10 * l10;
  if (p1 <= 1e-12) return null;
  const l11 = Math.sqrt(p1),
    l21 = (a[7] - l20 * l10) / l11,
    p2 = 1 - l20 * l20 - l21 * l21;
  if (p2 <= 1e-12) return null;
  const l22 = Math.sqrt(p2),
    y0 = rhs[0] / scale[0],
    y1 = (rhs[1] / scale[1] - l10 * y0) / l11;
  const y2 = (rhs[2] / scale[2] - l20 * y0 - l21 * y1) / l22;
  const x2 = y2 / l22,
    x1 = (y1 - l21 * x2) / l11,
    x0 = y0 - l10 * x1 - l20 * x2;
  return [x0 / scale[0], x1 / scale[1], x2 / scale[2]];
}

export type CyclePoint = {
  load: number;
  stage: 'loading' | 'unloading';
  displacementMm: number;
  plasticStrain: number;
  residual: number;
};
export type NonlinearResult = {
  status: 'complete' | 'limit';
  message?: string;
  initial: ViewData;
  loaded?: ViewData;
  unloaded?: ViewData;
  last?: ViewData;
  reachedLoad: number;
  bucklingFactor: number | null;
  maxPlasticStrain: number;
  plasticVolumeFraction: number;
  residualMm: number | null;
  history: CyclePoint[];
};
export function solveNonlinearWeight(
  model: WeightModel,
  panelIndex: number,
  settings: NonlinearSettings,
  basis: RitzBasis,
  progress: (stage: string, load: number) => void = () => {},
  increments = 20,
): NonlinearResult {
  const invalid = nonlinearSettingsError(settings);
  if (invalid) throw Error(invalid);
  const panel = model.panels[panelIndex];
  if (panel.status !== 'available') throw Error(panel.reason ?? 'Panneau sans équilibre statique.');
  const system = prepareRitz(model, panelIndex, settings, basis);
  const linear = calculateSelfWeight(model, panelIndex, settings),
    t = settings.thickness;
  const material = {
    E: model.material.E_MPa,
    nu: model.material.poisson,
    yield: settings.yieldMPa,
    H: settings.hardeningMPa,
  };
  const initialPositions = panel.positions_mm!.map(
    (p, i) => [p[0], p[1], p[2] + settings.imperfectionMm * system.phi[i]] as Point3,
  );
  const view = (q: number[], evaluation: Evaluation, load: number): ViewData => {
    const displacement = system.phi.map(
      (v, i) =>
        [
          q[0] * system.psi[i][0] + q[2] * system.chi[i][0],
          q[0] * system.psi[i][1] + q[2] * system.chi[i][1],
          q[1] * v,
        ] as Point3,
    );
    return {
      ...linear,
      model_assessment: undefined,
      solver: 'ritz-von-karman-j2',
      numerical_status: 'reduced_model_only',
      weight_N: linear.weight_N * load,
      self_weight_force_N: linear.self_weight_force_N?.map((v) => v * load),
      positions_mm: initialPositions,
      displacements_mm: displacement,
      max_displacement_mm: displacement.reduce((m, u) => Math.max(m, Math.hypot(...u)), 0),
      stress: {
        location: 'element_envelope',
        element_MPa: evaluation.stress,
        max_MPa: evaluation.stress.reduce((m, v) => Math.max(m, v), 0),
        units: 'MPa',
        display_method: 'Maximum aux 3 × 7 points d’intégration par triangle · modèle réduit élastoplastique J2.',
      },
      load_context:
        linear.load_context?.status === 'available'
          ? {
              ...linear.load_context,
              gravity_m_s2: linear.load_context.gravity_m_s2.map((v) => v * load) as Point3,
              gravity_force_N: linear.load_context.gravity_force_N.map((v) => v * load) as Point3,
              applied_force_N: linear.load_context.applied_force_N.map((v) => v * load) as Point3,
              source:
                load === 0 ? 'Après retrait du poids, appuis conservés' : 'Poids propre · modèle réduit non linéaire',
            }
          : undefined,
    };
  };
  let state: Float64Array = new Float64Array((system.points.length / 13) * layerGauss.length * 4),
    q = [0, 0, 0];
  let evaluation = evaluateRitz(system, q, state, material, t, settings.imperfectionMm);
  const result: NonlinearResult = {
    status: 'limit',
    initial: view(q, evaluation, 0),
    reachedLoad: 0,
    bucklingFactor: system.bucklingFactor,
    maxPlasticStrain: 0,
    plasticVolumeFraction: 0,
    residualMm: null,
    history: [],
  };
  const forceScale = Math.max(1, linear.weight_N),
    tolerance = forceScale * 1e-8;
  const norm = (f: number[], load: number) => Math.hypot(...f.map((v, i) => v - load * system.load[i]));
  const fail = (message: string) => {
    result.message = message;
    return result;
  };
  if (Math.abs(settings.imperfectionMm) * system.maxSlope > 0.35)
    return fail('Défaut initial trop incliné pour ce modèle de plaque.');
  for (const stage of ['loading', 'unloading'] as const) {
    let load = stage === 'loading' ? 0 : 1,
      step = 1 / increments;
    while (stage === 'loading' ? load < 1 - 1e-12 : load > 1e-12) {
      const target = stage === 'loading' ? Math.min(1, load + step) : Math.max(0, load - step);
      let trial = q.slice(),
        converged = false,
        reason = 'Équilibre non atteint : calcul interrompu, aucune forme permanente validée.';
      for (let iteration = 0; iteration < 25; iteration++) {
        evaluation = evaluateRitz(system, trial, state, material, t, settings.imperfectionMm);
        const residual = evaluation.force.map((v, i) => target * system.load[i] - v);
        const delta = positiveSolve(evaluation.tangent, residual);
        if (!delta) {
          reason = 'Perte de stabilité dans le mode retenu : le modèle ne fournit pas de forme post-flambée stable.';
          break;
        }
        const error = Math.hypot(...residual);
        if (error < tolerance) {
          converged = true;
          break;
        }
        let accepted = false;
        for (let line = 0; line < 10; line++) {
          const factor = 2 ** -line,
            candidate = trial.map((v, i) => v + factor * delta[i]);
          // The static membrane derivative supplies the quadratic predictor; the
          // subsequent Newton iteration still solves all three independent DOFs.
          candidate[2] += system.relaxationScale * (factor * delta[1]) ** 2;
          if (Math.abs(candidate[1] + settings.imperfectionMm) * system.maxSlope > 0.35) {
            reason =
              'Rotations trop grandes pour le modèle réduit (pente > 0,35). Un calcul de coque à rotations finies est nécessaire.';
            continue;
          }
          const test = evaluateRitz(system, candidate, state, material, t, settings.imperfectionMm);
          if (norm(test.force, target) < error) {
            trial = candidate;
            accepted = true;
            break;
          }
        }
        if (!accepted) break;
      }
      if (!converged) {
        step /= 2;
        if (step < 1 / 2048) return fail(reason);
        continue;
      }
      q = trial;
      state = evaluation.next;
      load = target;
      result.reachedLoad = load;
      result.last = view(q, evaluation, load);
      result.maxPlasticStrain = Math.max(result.maxPlasticStrain, evaluation.maxPlastic);
      const volume = (panel.calculation_area_mm2 ?? panel.area_mm2) * t;
      result.plasticVolumeFraction = Math.max(result.plasticVolumeFraction, evaluation.plasticVolume / volume);
      result.history.push({
        load,
        stage,
        displacementMm: result.last.max_displacement_mm!,
        plasticStrain: evaluation.maxPlastic,
        residual: norm(evaluation.force, load) / forceScale,
      });
      progress(stage, load);
      step = Math.min(1 / increments, step * 1.4);
    }
    if (stage === 'loading') result.loaded = result.last;
    else result.unloaded = result.last;
  }
  result.status = 'complete';
  result.residualMm = result.unloaded!.max_displacement_mm!;
  // A fully elastic cycle returns exactly to its stress-free initial state.
  if (result.maxPlasticStrain === 0 && result.residualMm < 1e-5) {
    result.unloaded = result.initial;
    result.residualMm = 0;
  }
  return result;
}
