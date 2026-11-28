import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createDesktopServices } from '../src/services/desktopService.ts';
import { ApplicationServiceError } from '../src/services/applicationErrors.ts';
import { parseError } from '../src/actionableError.ts';
const fixture = () => {
  const calls = [];
  const driver = {
    native: () => true,
    open: async (options) => {
      calls.push(['open', options]);
      return '/directory';
    },
    save: async (options) => {
      calls.push(['save', options]);
      return '/file.svg';
    },
    initialProject: async () => '/project',
    runtimeIdentity: async () => ({ version: '0.1.0', executable: '/application' }),
    openReport: async (path) => {
      calls.push(['report', path]);
      return null;
    },
    viewerDiagnostic: async (payload) => {
      calls.push(['diagnostic', payload]);
      return null;
    },
    setZoom: async (value) => {
      calls.push(['zoom', value]);
      return undefined;
    },
  };
  return { driver, calls, make: () => createDesktopServices(driver) };
};

test('native shell, dialog and identity responses are decoded through Effect; each side effect runs once', async () => {
  const f = fixture(),
    service = f.make();
  assert.equal(service.isNative(), true);
  const options = { title: 'Ouvrir', directory: true, multiple: false };
  assert.equal(await service.open(options), '/directory');
  assert.equal(await service.save({ filters: [{ name: 'SVG', extensions: ['svg'] }] }), '/file.svg');
  assert.equal(await service.initialProject(), '/project');
  assert.deepEqual(await service.runtimeIdentity(), { version: '0.1.0', executable: '/application' });
  await service.openReport('/report.html');
  await service.viewerDiagnostic({ status: 'rendered', triangles: 10, kind: 'geometry', solver: null });
  await service.setZoom(1);
  assert.deepEqual(
    f.calls.map((call) => call[0]),
    ['open', 'save', 'report', 'diagnostic', 'zoom'],
  );
});

test('dialog cancellation is normal and unsupported selections are refused instead of treated as file paths', async () => {
  const f = fixture();
  f.driver.open = async () => null;
  f.driver.save = async () => null;
  assert.equal(await f.make().open({ multiple: false }), null);
  assert.equal(await f.make().save({}), null);
  for (const result of [false, {}, '', [], ['/one', '/two']]) {
    f.driver.open = async () => result;
    await assert.rejects(
      f.make().open({ multiple: false }),
      (e) => e instanceof ApplicationServiceError && e.code === 'native_contract',
    );
  }
  f.driver.open = async () => ['/one', '/two'];
  assert.deepEqual(await f.make().open({ multiple: true }), ['/one', '/two']);
});

test('invalid command inputs and future or malformed replies never cross the native boundary as success', async () => {
  const f = fixture();
  await assert.rejects(f.make().open({ directory: 'yes' }), ApplicationServiceError);
  await assert.rejects(f.make().save({ unrecognized: true }), ApplicationServiceError);
  await assert.rejects(
    f.make().viewerDiagnostic({ status: 'rendered', triangles: NaN, kind: 'result', solver: 'aster' }),
    ApplicationServiceError,
  );
  await assert.rejects(f.make().openReport(''), ApplicationServiceError);
  await assert.rejects(f.make().setZoom(0), ApplicationServiceError);
  assert.equal(f.calls.length, 0);
  f.driver.runtimeIdentity = async () => ({ version: '0.1.0', executable: '/app', future: true });
  await assert.rejects(f.make().runtimeIdentity(), ApplicationServiceError);
  f.driver.openReport = async () => ({ opened: true });
  await assert.rejects(f.make().openReport('/a.html'), ApplicationServiceError);
  f.driver.native = () => ({ native: true });
  assert.throws(() => f.make().isNative(), ApplicationServiceError);
});

test('native failures have actionable messages without a raw cause or any automatic retry', async () => {
  const f = fixture();
  let count = 0;
  f.driver.open = async () => {
    count++;
    throw Error('private stderr path');
  };
  await assert.rejects(
    f.make().open({}),
    (error) => parseError(error).operation === 'dialog_open' && !String(error).includes('private'),
  );
  assert.equal(count, 1);
});

test('aborted dialog scope rejects the frontend wait and cannot adopt a late native answer', async () => {
  const f = fixture(),
    controller = new AbortController();
  let resolve;
  f.driver.open = () =>
    new Promise((done) => {
      resolve = done;
    });
  const answer = f
    .make()
    .open({}, controller.signal)
    .catch((error) => error);
  assert.ok(resolve);
  controller.abort();
  assert.equal((await answer).code, 'service_closed');
  resolve('/late/file');
  assert.equal(f.calls.length, 0);
});

test('Documents directory is decoded through Effect without invoking a folder dialog or retrying', async () => {
  const f = fixture();
  let calls = 0;
  f.driver.documentsDir = async () => {
    calls++;
    return '/home/u/Documents';
  };
  assert.equal(await f.make().documentsDir(), '/home/u/Documents');
  assert.equal(calls, 1);
  assert.deepEqual(f.calls, []);
  for (const value of ['', null, {}, 42]) {
    f.driver.documentsDir = async () => value;
    await assert.rejects(
      f.make().documentsDir(),
      (error) => error instanceof ApplicationServiceError && error.code === 'native_contract',
    );
  }
  delete f.driver.documentsDir;
  await assert.rejects(f.make().documentsDir(), ApplicationServiceError);
});

test('external URLs are validated strictly as https:// before crossing the native boundary', async () => {
  const f = fixture();
  const opened = [];
  f.driver.openExternalUrl = async (url) => {
    opened.push(url);
    return null;
  };
  await f.make().openExternalUrl('https://www.oxymax.fr/decoupe-laser/');
  assert.deepEqual(opened, ['https://www.oxymax.fr/decoupe-laser/']);
  for (const bad of [
    '',
    'http://example.com',
    'javascript:alert(1)',
    'https://example.com/a b',
    'file:///etc/passwd',
  ]) {
    await assert.rejects(
      f.make().openExternalUrl(bad),
      (error) => error instanceof ApplicationServiceError && error.code === 'native_contract',
    );
  }
  assert.equal(opened.length, 1);
});
