import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {motifMass,motifOptionsValid} from '../src/motifProperties.ts';
import {validateCatalog} from '../src/motifCatalog.ts';
const catalog=validateCatalog(JSON.parse(readFileSync(new URL('../../src/oxypanel/data/motifs/catalog.json',import.meta.url))));
const defaults={thickness_mm:3,density_kg_m3:7850};
test('reference area gives total mass for every motif, including triptychs, with linear scaling',()=>{
 for(const row of catalog.entries.filter(r=>r.reference)){
  // Each reference has its own thickness: 3 mm, or 5 mm for a stake panel.
  const ref=row.reference.massKg,at={...defaults,thickness_mm:row.reference.thicknessMm};
  assert.ok(Math.abs(motifMass(row,at)-ref)<1e-9);
  assert.ok(Math.abs(motifMass(row,{...at,thickness_mm:1})-ref/row.reference.thicknessMm)<1e-9);
  assert.ok(Math.abs(motifMass(row,{...at,density_kg_m3:8000})-ref*8000/7850)<1e-9);
 }
});
test('invalid selections and stale or missing geometry cannot display a mass',()=>{
 const row=catalog.entries.find(r=>r.reference);
 for(const value of [NaN,Infinity,0,-1,'3',true])for(const key of Object.keys(defaults)){
  const options={...defaults,[key]:value};assert.equal(motifOptionsValid(options),false);assert.equal(motifMass(row,options),null);
 }
 for(const altered of [{reference:undefined},{sourceSha256:'changed'},{panels:1===row.panels?3:1},{panelWidthMm:row.panelWidthMm+1}])assert.equal(motifMass({...row,...altered},defaults),null);
 assert.equal(motifMass(row,{thickness_mm:Number.MAX_VALUE,density_kg_m3:Number.MAX_VALUE}),null);
});
