import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {validateCatalog, legacyEntries} from '../src/motifCatalog.ts';

const root = new URL('../../src/oxypanel/data/motifs/', import.meta.url);
const catalog = JSON.parse(readFileSync(new URL('catalog.json', root), 'utf8'));

test('frontend reads the packaged catalog and verifies sources and thumbnails', () => {
  const value = validateCatalog(catalog);
  assert.equal(value.entries.length, 27);
  for (const entry of value.entries) {
    for (const [field, hash] of [['source','sourceSha256'],['thumbnail','thumbnailSha256']]) {
      const bytes = readFileSync(new URL('sources/'+entry[field], root));
      assert.equal(createHash('sha256').update(bytes).digest('hex'), entry[hash]);
    }
  }
  assert.deepEqual(legacyEntries(value,'preset').map(x=>x.id), ['solid','rounds','botanical','island','bridge','slots','dense','triptych','raster']);
  assert.deepEqual(legacyEntries(value,'trial').map(x=>x.id), ['sparse','leaves','fronds','tight','close','island']);
  // No decorative motif is refused. Bambou and Canopée stay "to review": at 3 mm between two posts,
  // their vertical stems leave the wind moment to the borders (WIND_YIELD), a design choice to confirm.
  const decorative=value.entries.filter(x=>x.category==='decorative');
  assert.ok(decorative.every(x=>x.expectedGeometry!=='rejected'));
  assert.deepEqual(decorative.filter(x=>x.expectedGeometry==='review_required').map(x=>x.id).sort(),['atelier-bambou','atelier-canopee']);
});

test('incomplete or incoherent metadata never enters the gallery', () => {
  for (const [key, bad] of [
    ['panelWidthMm',NaN],['panelHeightMm',Infinity],['panelWidthMm',true],['panels',true],
    ['version',false],['source','../private.svg'],['thumbnail','/image.svg'],['thumbnail','a.dxf'],
    ['sourceSha256','bad'],['provenance',null],['polarity','filled_is_void'],
  ]) {
    const value = structuredClone(catalog); value.entries[0][key] = bad;
    assert.throws(()=>validateCatalog(value), Error, key);
  }
  const missing = structuredClone(catalog); delete missing.entries[0].thumbnailSha256;
  assert.throws(()=>validateCatalog(missing));
  const future = structuredClone(catalog); future.schemaVersion = 2;
  assert.throws(()=>validateCatalog(future));
  const duplicate = structuredClone(catalog); duplicate.entries.push(structuredClone(duplicate.entries[0]));
  assert.throws(()=>validateCatalog(duplicate));
  duplicate.entries[duplicate.entries.length-1]=structuredClone(duplicate.entries.find(x=>x.legacy));
  duplicate.entries.at(-1).id = 'other-id';
  assert.throws(()=>validateCatalog(duplicate));
});

test('decorative metrics are tied to the exact source and dimensions',()=>{
  const entries=catalog.entries.filter(x=>x.collection==='atelier');
  assert.equal(entries.length,12);
  assert.equal(entries.reduce((n,x)=>n+x.panels,0),16);
  for(const [key,bad] of [['sourceSha256','0'.repeat(64)],['massKg',0],['openAreaPercent',99],['metalAreaMm2',NaN],['densityKgM3',0],['panelWidthMm',800],['dxfRoundtrip','yes']]){
    const changed=structuredClone(catalog);changed.entries[0].reference[key]=bad;
    assert.throws(()=>validateCatalog(changed),Error,key);
  }
});
