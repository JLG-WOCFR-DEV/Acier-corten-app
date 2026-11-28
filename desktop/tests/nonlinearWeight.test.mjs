import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import {
  planeStressReturn,
  layerGauss,
  decodeRitzResource,
  prepareRitz,
  evaluateRitz,
  positiveSolve,
  solveNonlinearWeight,
  nonlinearSettingsError,
} from '../src/nonlinearWeight.ts';

const material = { E: 210000, nu: 0.3, yield: 355, H: 1000 };
const zero = new Float64Array(4);
const close = (a, b, tol = 1e-6) =>
  assert.ok(Math.abs(a - b) <= tol * Math.max(1, Math.abs(a), Math.abs(b)), `${a} != ${b}`);
function response(strain, old = zero, mat = material) {
  const out = new Float64Array(9),
    state = new Float64Array(4);
  planeStressReturn(...strain, old, 0, mat, out, state);
  return { out, state };
}
test('plane stress J2: elastic law, yield consistency, pure shear and immutable history', () => {
  const e = response([0.0001, -0.00003, 0]);
  close(e.out[0], 21);
  close(e.out[1], 0);
  assert.equal(e.state[3], 0);
  const G = material.E / (2 * (1 + material.nu)),
    gamma = 0.02;
  const a = response([0, 0, gamma]);
  const p = (Math.sqrt(3) * G * gamma - material.yield) / (3 * G + material.H);
  close(a.state[3], p);
  close(a.out[2], (material.yield + material.H * p) / Math.sqrt(3));
  assert.deepEqual([...zero], [0, 0, 0, 0]);
  const unload = response([a.state[0], a.state[1], a.state[2]], a.state);
  close(Math.hypot(...unload.out.slice(0, 3)), 0);
  close(unload.state[3], a.state[3]);
  const perfect = response([0.003, -0.001, 0.004], zero, { ...material, H: 0 });
  const [x, y, s] = perfect.out;
  close(Math.sqrt(x * x - x * y + y * y + 3 * s * s), material.yield);
});
test('consistent plane-stress tangent agrees with independent finite differences in plastic flow', () => {
  const old = response([0.003, 0.001, 0.004]).state;
  const strain = [0.005, -0.0002, 0.009],
    { out } = response(strain, old);
  const matrix = [
    [out[3], out[4], out[5]],
    [out[4], out[6], out[7]],
    [out[5], out[7], out[8]],
  ];
  for (let j = 0; j < 3; j++) {
    const plus = strain.slice(),
      minus = strain.slice();
    plus[j] += 1e-8;
    minus[j] -= 1e-8;
    const a = response(plus, old).out,
      b = response(minus, old).out;
    for (let i = 0; i < 3; i++) close((a[i] - b[i]) / 2e-8, matrix[i][j], 2e-6);
  }
});
test('rectangular section torsion: independent bilinear moment and permanent curvature reference', () => {
  const G = material.E / (2 * (1 + material.nu)),
    t = 3,
    sy = material.yield / Math.sqrt(3);
  const ky = (2 * sy) / (G * t),
    r = 2,
    eta = material.H / (material.H + 3 * G),
    I = t ** 3 / 12;
  const states = [],
    k = r * ky;
  let moment = 0;
  for (const [z0, w] of layerGauss) {
    const z = (z0 * t) / 2,
      local = response([0, 0, k * z]);
    states.push(local.state);
    moment += ((w * t) / 2) * z * local.out[2];
  }
  const expectedRatio = eta * r + (1 - eta) * (1.5 - 0.5 / r ** 2);
  close(moment / (G * I * ky), expectedRatio, 0.006);
  const residual = k - moment / (G * I);
  const expectedResidual = ky * (1 - eta) * (r - 1.5 + 0.5 / r ** 2);
  assert.ok(Math.abs(residual / expectedResidual - 1) < 0.012);
  let unloadedMoment = 0;
  layerGauss.forEach(([z0, w], i) => {
    const z = (z0 * t) / 2;
    unloadedMoment += ((w * t) / 2) * z * response([0, 0, residual * z], states[i]).out[2];
  });
  close(unloadedMoment, 0);
  assert.ok(residual > 0);
});
test('unstable equilibria cannot pass the positive tangent solve', () => {
  assert.equal(positiveSolve([1, 0, 0, 0, -1, 0, 0, 0, 1], [0, 0, 0]), null);
  const k = [4, 1, 0, 1, 3, 1, 0, 1, 2],
    f = [3, 2, 1],
    q = positiveSolve(k, f);
  k.forEach((_, i) => {
    if (i % 3 === 0)
      close(
        k.slice(i, i + 3).reduce((s, v, j) => s + v * q[j], 0),
        f[i / 3],
      );
  });
});
const settings = {
  thickness: 3,
  density: 7850,
  inclination: 0,
  support: 'clamped_bottom',
  yieldMPa: 355,
  hardeningMPa: 1000,
  imperfectionMm: 1.8,
};
const read = (name) => {
  const bytes = readFileSync(new URL(name, import.meta.url)),
    value = JSON.parse(bytes);
  if (value.kind === 'BrowserSelfWeightModel') value.resourceSha256 = createHash('sha256').update(bytes).digest('hex');
  return value;
};
test('true catalogue instability stops without inventing zero permanent deformation', () => {
  const model = read('../public/browser-mechanics/preset-bridge.json');
  const basis = decodeRitzResource(
    read('../public/browser-nonlinear/preset-bridge-1-clamped_bottom.json'),
    model,
    0,
    settings.support,
  );
  const result = solveNonlinearWeight(model, 0, settings, basis);
  assert.ok(result.bucklingFactor > 0 && result.bucklingFactor < 1);
  assert.equal(result.status, 'limit');
  assert.equal(result.residualMm, null);
  assert.equal(result.unloaded, undefined);
  assert.ok(result.history.length > 0);
  assert.ok(result.reachedLoad < 1);
  assert.ok(result.history.every((p) => p.residual < 1e-8));
});
test('Ritz force derivative includes geometric stiffness and the membrane relaxation load', () => {
  const model = read('../public/browser-mechanics/preset-bridge.json');
  const basis = decodeRitzResource(
    read('../public/browser-nonlinear/preset-bridge-1-clamped_bottom.json'),
    model,
    0,
    settings.support,
  );
  const sys = prepareRitz(model, 0, settings, basis),
    old = new Float64Array((sys.points.length / 13) * layerGauss.length * 4);
  assert.ok(Math.abs(sys.load[2]) > 0);
  const q = [0.0001, 0.2, 0.0004],
    a = evaluateRitz(sys, q, old, material, 3, 1.8);
  for (let j = 0; j < 3; j++) {
    const p = q.slice(),
      m = q.slice();
    p[j] += 1e-7;
    m[j] -= 1e-7;
    const plus = evaluateRitz(sys, p, old, material, 3, 1.8),
      minus = evaluateRitz(sys, m, old, material, 3, 1.8);
    for (let i = 0; i < 3; i++) close((plus.force[i] - minus.force[i]) / 2e-7, a.tangent[i * 3 + j], 2e-6);
  }
});
test('invalid nonlinear inputs are refused, including nonfinite material values', () => {
  for (const update of [
    { yieldMPa: 0 },
    { hardeningMPa: -1 },
    { imperfectionMm: NaN },
    { thickness: 0 },
    { yieldMPa: Infinity },
  ])
    assert.ok(nonlinearSettingsError({ ...settings, ...update }));
});
test('Greenhill benchmark: distributed self-weight Rayleigh quotient is 8, above exact 7.837347', () => {
  const n = 80,
    L = 1800,
    t = 3,
    E = 210000,
    rho = 7850,
    g = 9.80665;
  const positions = [],
    triangles = [];
  for (let j = 0; j <= n; j++) for (let i = 0; i < 2; i++) positions.push([i, (j * L) / n, 0]);
  for (let j = 0; j < n; j++) {
    triangles.push([2 * j, 2 * j + 1, 2 * j + 3], [2 * j, 2 * j + 3, 2 * j + 2]);
  }
  const f = (s) => (6 * s * s - 4 * s ** 3 + s ** 4) / 3;
  const integral = (s) => (16 / 3) * s ** 3 - 8 * s ** 4 + (16 / 3) * s ** 5 - (16 / 9) * s ** 6 + (16 / 63) * s ** 7;
  const scale = integral(1) / (2 * L);
  const y = { displacements_mm: positions.map((p) => [0, -((2 * p[1]) / L - (p[1] / L) ** 2), 0]) };
  const z = { displacements_mm: positions.map((p) => [0, 0, -f(p[1] / L)]) };
  const basis = {
    relaxation_mm: positions.map((p) => [0, -integral(p[1] / L) / (2 * L * scale)]),
    relaxation_amplitude_per_mm2: scale,
    curvature_per_mm: triangles.map((tri) => {
      const result = [];
      for (let j = 0; j < 3; j++) {
        const s = tri.reduce((v, node, k) => v + (positions[node][1] / L) * (k === j ? 2 / 3 : 1 / 6), 0);
        result.push(0, -(4 - 8 * s + 4 * s * s) / L ** 2, 0);
      }
      return result;
    }),
  };
  const model = {
    panels: [{ positions_mm: positions, triangles, responses: { clamped_bottom: { y, z } } }],
    material: { E_MPa: E, poisson: 0 },
    gravity_m_s2: g,
  };
  const sys = prepareRitz(model, 0, { ...settings, thickness: t, density: rho }, basis);
  const quotient = (sys.bucklingFactor * (rho * 1e-9 * t * g) * L ** 3) / ((E * t ** 3) / 12);
  close(quotient, 8, 0.001);
  assert.ok(quotient > 7.8373474389);
  close(quotient / 7.8373474389 - 1, 0.02075, 0.001);
});
test('elastic complete cycle returns to the imperfect initial shape and preserves supports', () => {
  const model = read('../public/browser-mechanics/preset-solid.json');
  const support = 'clamped_perimeter';
  const basis = decodeRitzResource(
    read(`../public/browser-nonlinear/preset-solid-1-${support}.json`),
    model,
    0,
    support,
  );
  const s = { ...settings, support, inclination: 90, thickness: 6 };
  const result = solveNonlinearWeight(model, 0, s, basis);
  assert.equal(result.status, 'complete');
  assert.equal(result.residualMm, 0);
  assert.ok(result.loaded.max_displacement_mm > 0);
  assert.ok(result.initial.positions_mm.some((p) => p[2] !== 0));
  assert.equal(result.unloaded.weight_N, 0);
  result.unloaded.load_context.gravity_force_N.forEach((v) => close(v, 0));
  for (const [node, ds] of model.panels[0].responses[support].constraints)
    for (const d of ds) if (d <= 3) close(result.loaded.displacements_mm[node][d - 1], 0, 1e-8);
  const bad = read(`../public/browser-nonlinear/preset-solid-1-${support}.json`);
  bad.linear_model_sha256 = 'a'.repeat(64);
  assert.throws(() => decodeRitzResource(bad, model, 0, support));
});

test('plastic cycle leaves a real residual field, converged under load-step refinement', () => {
  const model = read('../public/browser-mechanics/preset-bridge.json');
  const support = 'simply_supported_perimeter';
  const basis = decodeRitzResource(
    read(`../public/browser-nonlinear/preset-bridge-1-${support}.json`),
    model,
    0,
    support,
  );
  // Deliberately low synthetic yield stress to exercise plasticity, not a steel certificate.
  const s = { ...settings, support, thickness: 1, inclination: 90, yieldMPa: 50, imperfectionMm: 0.1 };
  const coarse = solveNonlinearWeight(model, 0, s, basis, () => {}, 20);
  const fine = solveNonlinearWeight(model, 0, s, basis, () => {}, 40);
  assert.equal(coarse.status, 'complete');
  assert.equal(fine.status, 'complete');
  assert.ok(coarse.residualMm > 0.01 && coarse.maxPlasticStrain > 0);
  assert.ok(Math.abs(coarse.residualMm / fine.residualMm - 1) < 0.001);
  assert.ok(coarse.unloaded.displacements_mm.some((u) => Math.hypot(...u) > 0.01));
  assert.ok(coarse.unloaded.stress.max_MPa > 0, 'self-equilibrated residual stresses survive unloading');
  assert.ok(coarse.history.every((p, i) => i === 0 || p.plasticStrain >= coarse.history[i - 1].plasticStrain));
  assert.ok(coarse.history.every((p) => p.residual < 1e-8));
});
