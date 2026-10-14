import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createBrowserFiles } from '../src/services/browserFiles.ts';
import { ApplicationServiceError } from '../src/services/applicationErrors.ts';
const png =
  'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl6ZQAAAABJRU5ErkJggg==';
const fixture = () => {
  const calls = [],
    cleanup = [];
  const driver = {
    read: async (file) => {
      calls.push(['read', file.size]);
      return 'unchanged text';
    },
    copy: async (text) => {
      calls.push(['copy', text]);
    },
    createUrl: (text, mime) => {
      calls.push(['create', text, mime]);
      return 'blob:owned';
    },
    revokeUrl: (url) => {
      calls.push(['revoke', url]);
    },
    clickDownload: (url, name) => {
      calls.push(['download', url, name]);
    },
  };
  return { driver, calls, cleanup, make: () => createBrowserFiles(driver, (error) => cleanup.push(error)) };
};
test('Effect file read, clipboard and downloads retain exact contents; object URLs are released after dispatch', async () => {
  const f = fixture(),
    files = f.make();
  assert.equal(await files.readText({ size: 10 }), 'unchanged text');
  await files.copyText('Été\nAtelier');
  await files.downloadText('{"exact":"JSON"}\n', 'dossier.json');
  await files.downloadImage(png, 'capture.png');
  assert.deepEqual(
    f.calls.map((call) => call[0]),
    ['read', 'copy', 'create', 'download', 'revoke', 'download'],
  );
  assert.equal(f.calls[2][1], '{"exact":"JSON"}\n');
  assert.equal(f.calls[3][2], 'dossier.json');
  assert.equal(f.calls[4][1], 'blob:owned');
});
test('oversized files, invalid replies, unsafe names and non-PNG images cannot be adopted or downloaded', async () => {
  const f = fixture();
  await assert.rejects(f.make().readText({ size: 8 * 1024 * 1024 + 1 }), ApplicationServiceError);
  assert.equal(f.calls.length, 0);
  for (const name of ['../dossier.json', '', '.', 'x\\y.json'])
    await assert.rejects(f.make().downloadText('content', name), ApplicationServiceError);
  for (const uri of [
    'https://example.invalid/image.png',
    'data:text/html;base64,aGVsbG8=',
    'data:image/png;base64,invalid',
  ])
    await assert.rejects(f.make().downloadImage(uri, 'capture.png'), ApplicationServiceError);
  assert.equal(f.calls.length, 0);
  f.driver.read = async () => ({ file: 'unknown' });
  await assert.rejects(f.make().readText({ size: 1 }), ApplicationServiceError);
});
test('failed download still releases its object URL without automatic replay', async () => {
  const f = fixture();
  let count = 0;
  f.driver.clickDownload = () => {
    count++;
    throw Error('private raw cause');
  };
  await assert.rejects(
    f.make().downloadText('text', 'fiche.txt', 'text/plain;charset=utf-8'),
    (error) => !String(error).includes('private'),
  );
  assert.equal(count, 1);
  assert.deepEqual(
    f.calls.map((call) => call[0]),
    ['create', 'revoke'],
  );
  assert.equal(f.cleanup.length, 0);
});
test('scope closure releases the URL; non-critical cleanup refusal is reported without claiming rollback', async () => {
  const f = fixture(),
    controller = new AbortController();
  f.driver.clickDownload = (url, name) => {
    f.calls.push(['download', url, name]);
    controller.abort();
  };
  const result = await f
    .make()
    .downloadText('text', 'fiche.txt', 'text/plain;charset=utf-8', controller.signal)
    .catch((error) => error);
  assert.equal(result.code, 'service_closed');
  assert.deepEqual(
    f.calls.map((call) => call[0]),
    ['create', 'download', 'revoke'],
  );
  f.driver.revokeUrl = () => {
    throw Error('private cleanup cause');
  };
  await f.make().downloadText('text', 'fiche.txt');
  assert.equal(f.cleanup.length, 1);
  assert.equal(f.cleanup[0].code, 'file_cleanup');
  assert.ok(!String(f.cleanup[0]).includes('private'));
});
test('closing a file read ignores late input; denied clipboard is actionable and never retried', async () => {
  const f = fixture(),
    controller = new AbortController();
  let resolve,
    count = 0;
  f.driver.read = () =>
    new Promise((done) => {
      resolve = done;
    });
  const result = f
    .make()
    .readText({ size: 1 }, controller.signal)
    .catch((error) => error);
  controller.abort();
  assert.equal((await result).code, 'service_closed');
  resolve('late text');
  f.driver.copy = async () => {
    count++;
    throw Error('private clipboard detail');
  };
  await assert.rejects(
    f.make().copyText('text'),
    (error) => error.code === 'clipboard_copy' && !String(error).includes('private'),
  );
  assert.equal(count, 1);
});
