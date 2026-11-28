/** Catalogue audit and actual load/unload runs; split into independent CPU shards. */
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
import { decodeRitzResource, solveNonlinearWeight } from '../desktop/src/nonlinearWeight.ts';

const shard = Number(process.argv[2] ?? 0), shards = Number(process.argv[3] ?? 1);
const root = resolve(import.meta.dirname, '..');
const catalogue = JSON.parse(readFileSync(resolve(root, 'src/oxypanel/data/motifs/catalog.json')));
const rows = [];
for (const [index, entry] of catalogue.entries.entries()) {
  if (index % shards !== shard) continue;
  const raw = readFileSync(resolve(root, `desktop/public/browser-mechanics/${entry.id}.json`));
  const model = JSON.parse(raw); model.resourceSha256 = createHash('sha256').update(raw).digest('hex');
  for (const [panelIndex, panel] of model.panels.entries()) {
    if (panel.status !== 'available') { rows.push({ id: entry.id, panel: panel.panel, status: panel.status }); continue; }
    const bases = {};
    const assets = [];
    for (const support of Object.keys(panel.responses)) {
      const bytes = readFileSync(resolve(root, `desktop/public/browser-nonlinear/${entry.id}-${panel.panel}-${support}.json`));
      bases[support] = decodeRitzResource(JSON.parse(bytes), model, panelIndex, support);
      assets.push({ support, bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex'),
        bending_work_error: bases[support].bending_work_error, membrane_work_error: bases[support].membrane_work_error,
        membrane_residual: bases[support].membrane_residual });
    }
    const settings = { thickness: 3, density: 7850, inclination: 0, support: 'clamped_bottom',
      yieldMPa: 355, hardeningMPa: 1000, imperfectionMm: Math.min(10, panel.geometry.height_mm / 1000) };
    const start = performance.now();
    const result = solveNonlinearWeight(model, panelIndex, settings, bases.clamped_bottom);
    assert.ok(['complete', 'limit'].includes(result.status));
    assert.ok(result.history.every((p) => p.residual < 1e-8));
    if (result.status === 'complete') {
      assert.ok(Number.isFinite(result.residualMm));
      assert.equal(result.unloaded.weight_N, 0);
    } else {
      assert.equal(result.residualMm, null); assert.ok(result.message);
    }
    for (const view of [result.loaded, result.unloaded, result.last].filter(Boolean)) {
      assert.ok(view.displacements_mm.every((u) => u.every(Number.isFinite)));
      for (const [node, dofs] of panel.responses.clamped_bottom.constraints)
        for (const d of dofs) if (d <= 3) assert.ok(Math.abs(view.displacements_mm[node][d - 1]) < 1e-8);
    }
    const row = { id: entry.id, panel: panel.panel, assets, settings, status: result.status, message: result.message,
      duration_ms: performance.now() - start, reached_load: result.reachedLoad, steps: result.history.length,
      buckling_factor: result.bucklingFactor, max_displacement_mm: result.loaded?.max_displacement_mm,
      residual_mm: result.residualMm, max_plastic_strain: result.maxPlasticStrain,
      max_relative_residual: Math.max(0, ...result.history.map((p) => p.residual)) };
    rows.push(row); console.log(JSON.stringify(row));
  }
}
mkdirSync(resolve(root, 'output/nonlinear-weight'), { recursive: true });
writeFileSync(resolve(root, `output/nonlinear-weight/catalogue-${shard}.json`), JSON.stringify(rows, null, 2) + '\n');
