import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const presets = JSON.parse(readFileSync(new URL('../../src/oxypanel/data/motifs/catalog.json', import.meta.url), 'utf8')).entries.filter(row => row.legacy?.kind === 'preset').map(row => ({...row, id:row.legacy.id}));

test('default motif presets stay in a stable order and name a shipped file', () => {
  assert.deepEqual(presets.map(preset => preset.id), ['solid', 'rounds', 'botanical', 'island', 'bridge', 'slots', 'dense', 'triptych', 'raster']);
  for (const preset of presets) {
    assert.equal(typeof preset.title, 'string');
    assert.equal(typeof preset.summary, 'string');
    assert.match(preset.source, /^[0-9]{2}-[a-z0-9-]+\.(svg|png)$/);
    assert.ok(preset.panels === 1 || preset.panels === 3);
    assert.equal(preset.panelWidthMm, 900);
    assert.equal(preset.panelHeightMm, 1800);
  }
  assert.equal(presets.find(preset => preset.id === 'triptych').panels, 3);
  assert.equal(presets.find(preset => preset.id === 'raster').source, '09-raster.png');
});
