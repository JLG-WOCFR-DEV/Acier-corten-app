/** Lossless delivery encoding; the readable JSON sources stay in public/. */
import { readdir, readFile, writeFile, unlink, stat } from 'node:fs/promises';
import { gzipSync, gunzipSync } from 'node:zlib';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';

const root = resolve(process.argv[2] ?? 'dist');
let before = 0, after = 0, files = 0;
for (const name of ['browser-mechanics', 'browser-nonlinear']) {
  const folder = resolve(root, name);
  const listed = await readdir(folder).catch((error) => {
    if (error.code !== 'ENOENT') throw error;
    // Git leaves these bases out: a fresh clone builds the desktop app without them.
    console.warn(`${name}: no precomputed base, the browser preview will have no self-weight figure. See .gitignore to rebuild them.`);
    return [];
  });
  for (const file of listed) if (file.endsWith('.json')) {
    const path = resolve(folder, file), source = await readFile(path);
    const encoded = gzipSync(source, { level: 9 });
    assert.ok(gunzipSync(encoded).equals(source), 'Lossless roundtrip');
    await writeFile(path + '.gz', encoded);
    assert.equal((await stat(path + '.gz')).size, encoded.length);
    await unlink(path);
    before += source.length; after += encoded.length; files++;
  }
}
console.log(JSON.stringify({ compressed_calculation_assets: files, original_bytes: before, delivered_bytes: after }));
