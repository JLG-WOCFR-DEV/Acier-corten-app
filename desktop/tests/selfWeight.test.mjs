import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { calculateSelfWeight, decodeWeightModel, matchesProjectPanel, weightSettingsError, weightSupports } from '../src/selfWeight.ts';
import { createWeightResources, decodeCalculationBytes } from '../src/services/selfWeightResources.ts';
import { gzipSync } from 'node:zlib';
import { solidGeometry, resultGeometry } from '../src/plateGeometry.ts';

const catalog = JSON.parse(readFileSync(new URL('../../src/oxypanel/data/motifs/catalog.json', import.meta.url)));
const entry = catalog.entries.find((r) => r.id === 'preset-solid');
const raw = JSON.parse(readFileSync(new URL('../public/browser-mechanics/preset-solid.json', import.meta.url)));
const model = decodeWeightModel(raw, entry);
const settings = { thickness: 3, density: 7850, inclination: 90, support: 'clamped_perimeter' };
const close = (a, b, tolerance = 1e-9) =>
  assert.ok(Math.abs(a - b) <= tolerance * Math.max(1, Math.abs(a), Math.abs(b)), `${a} ≠ ${b}`);

test('a project preview uses exactly the analysed piece of the catalogue triptych', () => {
  const motif = catalog.entries.find((row) => row.id === 'preset-triptych');
  const raw = JSON.parse(readFileSync(new URL('../public/browser-mechanics/preset-triptych.json', import.meta.url)));
  const triptych = decodeWeightModel(raw, motif);
  const hash = triptych.panels[1].geometry_sha256;
  assert.ok(matchesProjectPanel(triptych, { index: 2, hash }));
  for (const selection of [{ index: 1, hash }, { index: 4, hash }, { index: 2, hash: '0'.repeat(64) }])
    assert.equal(matchesProjectPanel(triptych, selection), false);
});

test('compressed delivery preserves every JSON byte and handles host-side decompression', async () => {
  const source = readFileSync(new URL('../public/browser-mechanics/preset-solid.json', import.meta.url));
  const encoded = gzipSync(source);
  const asBuffer = (bytes) => bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
  assert.equal(await decodeCalculationBytes(asBuffer(encoded)), source.toString('utf8'));
  assert.equal(await decodeCalculationBytes(asBuffer(source)), source.toString('utf8'));
  await assert.rejects(decodeCalculationBytes(asBuffer(encoded.subarray(0, encoded.length - 12))));
});

test('every catalogue entry has its own original 3D geometry and source identity', () => {
  for (const motif of catalog.entries) {
    const input = JSON.parse(readFileSync(new URL(`../public/browser-mechanics/${motif.id}.json`, import.meta.url)));
    const data = decodeWeightModel(input, motif);
    assert.equal(data.panels.length, motif.panels);
    data.panels.forEach((p, index) => {
      assert.ok(p.geometry.polygons.length);
      assert.ok(['available', 'unsupported'].includes(p.status), `${motif.id}: ${p.status}`);
      if (p.status === 'unsupported') assert.ok(p.geometry.polygons.length > 1, 'only unattached metal is unsupported');
      const original = solidGeometry(p.geometry);
      original.computeBoundingBox();
      assert.ok(original.getAttribute('position').count > 0);
      assert.ok(original.getAttribute('position').array.every(Number.isFinite));
      original.dispose();
      if (p.status === 'available')
        for (const support of weightSupports) {
          const view = calculateSelfWeight(data, index, { ...settings, support, inclination: 45 });
          assert.ok(view.max_displacement_mm > 0);
          const parts = Object.values(resultGeometry(view, 1));
          parts.forEach((part) => {
            assert.ok(part.getAttribute('position').array.every(Number.isFinite));
            part.dispose();
          });
        }
    });
  }
});
test('self weight is mg, with no pressure, and flexion changes with thickness squared', () => {
  const thin = calculateSelfWeight(model, 0, settings),
    thick = calculateSelfWeight(model, 0, { ...settings, thickness: 6 });
  assert.equal(thin.kind, 'result');
  assert.ok(thin.max_displacement_mm > 0);
  close(thick.mass_kg, 2 * thin.mass_kg);
  close(thick.weight_N, 2 * thin.weight_N);
  close(thin.weight_N, thin.mass_kg * 9.80665);
  close(thick.max_displacement_mm, thin.max_displacement_mm / 4);
  close(thick.stress.max_MPa, thin.stress.max_MPa / 2);
  close(thin.self_weight_force_N[2], -thin.weight_N);
  assert.equal(thin.load_context.pressure_MPa, 0);
});
test('vertical self weight acts in plane, its displacement is independent of thickness', () => {
  const a = calculateSelfWeight(model, 0, { ...settings, inclination: 0 }),
    b = calculateSelfWeight(model, 0, { ...settings, inclination: 0, thickness: 6 });
  assert.ok(a.max_displacement_mm > 0);
  close(a.max_displacement_mm, b.max_displacement_mm);
  close(a.self_weight_force_N[1], -a.weight_N);
  assert.equal(a.self_weight_force_N[2], 0);
  a.displacements_mm.forEach((u) => close(u[2], 0, 1e-12));
});
test('inclined load superposes vector fields; each support remains blocked', () => {
  for (const support of weightSupports) {
    const y = calculateSelfWeight(model, 0, { ...settings, support, inclination: 0 });
    const z = calculateSelfWeight(model, 0, { ...settings, support, inclination: 90 });
    const both = calculateSelfWeight(model, 0, { ...settings, support, inclination: 45 });
    both.displacements_mm.forEach((u, i) =>
      u.forEach((v, d) => close(v, (y.displacements_mm[i][d] + z.displacements_mm[i][d]) / Math.sqrt(2))),
    );
    for (const [node, dofs] of model.panels[0].responses[support].constraints)
      dofs.filter((d) => d <= 3).forEach((d) => close(both.displacements_mm[node][d - 1], 0, 1e-8));
    close(Math.hypot(...both.self_weight_force_N), both.weight_N);
  }
});
test('density scales mass and the response, without mutating saved fields', () => {
  const before = JSON.stringify(model),
    a = calculateSelfWeight(model, 0, settings),
    b = calculateSelfWeight(model, 0, { ...settings, density: 3925 });
  close(b.mass_kg, a.mass_kg / 2);
  close(b.max_displacement_mm, a.max_displacement_mm / 2);
  assert.equal(JSON.stringify(model), before);
});
test('invalid settings, wrong sources and incomplete fields never become results', () => {
  for (const change of [
    { thickness: 0 },
    { thickness: NaN },
    { density: Infinity },
    { inclination: 91 },
    { support: 'free' },
  ]) {
    assert.ok(weightSettingsError({ ...settings, ...change }));
    assert.throws(() => calculateSelfWeight(model, 0, { ...settings, ...change }));
  }
  assert.throws(() => decodeWeightModel({ ...raw, source_sha256: '0'.repeat(64) }, entry));
  const broken = structuredClone(raw);
  broken.panels[0].responses.clamped_bottom.y.displacements_mm.pop();
  assert.throws(() => decodeWeightModel(broken, entry));
});
test('resource loader refuses HTTP errors and wrong identity, and accepts the real model', async () => {
  assert.equal(
    (await createWeightResources(async () => ({ status: 200, body: JSON.stringify(raw) }))(entry)).motif_id,
    entry.id,
  );
  await assert.rejects(createWeightResources(async () => ({ status: 404, body: JSON.stringify(raw) }))(entry));
  await assert.rejects(createWeightResources(async () => ({ status: 200, body: '{}' }))(entry));
});
