import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createDemoResources } from '../src/services/demoResources.ts';
import { ApplicationServiceError } from '../src/services/applicationErrors.ts';
const read = (name) => JSON.parse(readFileSync(new URL(`../public/preview-${name}.json`, import.meta.url), 'utf8'));
const project = read('project'),
  variants = read('variants'),
  workshop = read('workshop'),
  study = read('ramures');
test('recorded project, variant and standalone study resources retain their full JSON through Effect contracts', async () => {
  const paths = [],
    data = {
      '/preview-project.json': project,
      '/preview-variants.json': variants,
      '/preview-workshop.json': workshop,
      '/preview-ramures.json': study,
      '/preview-treillis.json': read('treillis'),
    };
  const resources = createDemoResources({
    read: async (path) => {
      paths.push(path);
      return { status: 200, body: JSON.stringify(data[path]) };
    },
  });
  assert.deepEqual(await resources.project('project'), project);
  assert.deepEqual(await resources.project('variants'), variants);
  assert.deepEqual(await resources.project('workshop'), workshop);
  assert.deepEqual(await resources.study(), study);
  const trellis = await resources.trellis();
  assert.deepEqual(trellis, data['/preview-treillis.json']);
  assert.equal(trellis.peak_normal.signed_mm, trellis.peak_normal.displacement_mm[2]);
  assert.deepEqual(paths, Object.keys(data));
});

test('the workshop demo is a real privacy screen with exactly a thin bridge and a fragile tongue', () => {
  const [panel] = workshop.panels;
  assert.deepEqual(panel.findings.map((finding) => finding.code).sort(), ['CLOSE_CUTS', 'THIN_METAL']);
  assert.deepEqual(
    [
      workshop.project.settings.panel_width_mm,
      workshop.project.settings.panel_height_mm,
      workshop.project.settings.thickness_mm,
    ],
    [900, 1800, 3],
  );
  assert.equal(workshop.preview_3d['geometry-1'].thickness_mm, 3);
  // No local path is published with the browser demo.
  assert.ok(!/\/(home|tmp|Users)\//.test(JSON.stringify(workshop)));
});

test('future versions, mutable standalone studies and invalid geometry/case contexts are rejected before display', async () => {
  for (const change of [
    (value) => {
      value.schema_version = 2;
    },
    (value) => {
      value.read_only = false;
    },
    (value) => {
      value.case.units = 'm,kN,Pa,s';
    },
    (value) => {
      value.scene.schema_version = 2;
    },
    (value) => {
      value.scene.triangles[0][0] = value.scene.positions_mm.length;
    },
    (value) => {
      value.case.width_mm += 1;
    },
    (value) => {
      value.scene.qualification_status = 'qualified';
    },
  ]) {
    const value = structuredClone(study);
    change(value);
    const resources = createDemoResources({ read: async () => ({ status: 200, body: JSON.stringify(value) }) });
    await assert.rejects(
      resources.study(),
      (error) => error instanceof ApplicationServiceError && error.code === 'resource_contract',
    );
  }
  const value = structuredClone(project);
  Object.values(value.preview_3d)[0].width_mm = -1;
  await assert.rejects(
    createDemoResources({ read: async () => ({ status: 200, body: JSON.stringify(value) }) }).project('project'),
    ApplicationServiceError,
  );
});

test('HTTP failure, invalid JSON and unknown resource names never yield a project or retry the read', async () => {
  for (const response of [
    { status: 404, body: 'private html' },
    { status: 200, body: 'private invalid json' },
    { status: 200, body: 'null' },
  ]) {
    let count = 0;
    const resources = createDemoResources({
      read: async () => {
        count++;
        return response;
      },
    });
    await assert.rejects(resources.project('project'), (error) => !String(error).includes('private'));
    assert.equal(count, 1);
  }
  let count = 0;
  const resources = createDemoResources({
    read: async () => {
      count++;
      throw Error('should not read');
    },
  });
  await assert.rejects(resources.project('/external-url'), ApplicationServiceError);
  assert.equal(count, 0);
});

test('closing a resource wait aborts its HTTP signal and ignores the late body', async () => {
  let signal, reply;
  const controller = new AbortController();
  const resources = createDemoResources({
    read: (_, input) => {
      signal = input;
      return new Promise((resolve) => {
        reply = resolve;
      });
    },
  });
  const pending = resources.project('project', controller.signal).catch((error) => error);
  assert.ok(reply);
  controller.abort();
  assert.equal((await pending).code, 'service_closed');
  assert.equal(signal.aborted, true);
  reply({ status: 200, body: JSON.stringify(project) });
});

test('the two gravity studies open the corrected motifs with matched loads and supports', async () => {
  const resources = createDemoResources({
    read: async (path) => ({status: 200, body: readFileSync(new URL('../public' + path, import.meta.url), 'utf8')}),
  });
  const [bamboo, branches, reinforced] = await Promise.all([
    resources.weight('bambou'), resources.weight('ramures'), resources.weight('bambou-renforce'),
  ]);
  for (const scene of [bamboo, branches, reinforced]) {
    assert.equal(scene.width_mm, 400);
    assert.equal(scene.height_mm, 400);
    assert.equal(scene.thickness_mm, 3);
    assert.equal(scene.load_context.support, 'simply_supported_perimeter');
    assert.deepEqual(scene.load_context.gravity_m_s2, [0, 0, -9.80665]);
    assert.equal(scene.load_context.pressure_MPa, 0);
    assert.equal(scene.numerical_status, 'satisfactory');
  }
  assert.notEqual(bamboo.physical_sha256, branches.physical_sha256);
  assert.notEqual(bamboo.physical_sha256, reinforced.physical_sha256);
  assert.ok(reinforced.mass_kg > bamboo.mass_kg);
  assert.ok(Math.abs(reinforced.peak_normal.signed_mm) < Math.abs(bamboo.peak_normal.signed_mm));
  assert.ok(Math.abs(bamboo.peak_normal.signed_mm) > 3 * Math.abs(branches.peak_normal.signed_mm));
});
