import test from 'node:test';
import assert from 'node:assert/strict';
import {initialCuttingSpec} from '../src/cuttingPrompt.ts';
import {cuttingDraftKey,loadCuttingDraft,saveCuttingDraft,clearCuttingDraft} from '../src/cuttingDraft.ts';
const storage=()=>{const data=new Map();return {data,getItem:key=>data.get(key)??null,setItem:(key,value)=>data.set(key,value),removeItem:key=>data.delete(key)};};
test('draft restores inputs and no previous verdict or supplier confirmation',()=>{
  const port=storage(),draft={brief:'Un arbre',svg:'<svg/>',spec:initialCuttingSpec()};
  saveCuttingDraft(port,{...draft,result:{geometry_status:'accepted'},profile:{status:'confirmed'}});
  assert.deepEqual(loadCuttingDraft(port),draft);
  assert.equal(JSON.parse(port.getItem(cuttingDraftKey)).result,undefined);
  clearCuttingDraft(port);assert.equal(loadCuttingDraft(port),null);
});
test('unfinished numeric inputs stay unfinished after restart',()=>{
  const port=storage();saveCuttingDraft(port,{brief:'',svg:'',spec:{...initialCuttingSpec(),width_mm:NaN}});
  assert.ok(Number.isNaN(loadCuttingDraft(port).spec.width_mm));
});
test('incompatible or corrupted drafts are refused and preserved',()=>{
  for(const raw of ['{',JSON.stringify({schema_version:2}),JSON.stringify({schema_version:1,kind:'CuttingDraft',brief:1,svg:''})]){
    const port=storage();port.setItem(cuttingDraftKey,raw);assert.throws(()=>loadCuttingDraft(port));assert.equal(port.getItem(cuttingDraftKey),raw);
  }
});
test('quota failure does not replace the previous draft',()=>{
  const port=storage();saveCuttingDraft(port,{brief:'Original',svg:'',spec:initialCuttingSpec()});const before=port.getItem(cuttingDraftKey);
  assert.throws(()=>saveCuttingDraft({...port,setItem:()=>{throw Error('Quota');}},{brief:'Modifié',svg:'',spec:initialCuttingSpec()}));
  assert.equal(port.getItem(cuttingDraftKey),before);
  assert.throws(()=>saveCuttingDraft(port,{brief:'x'.repeat(2001),svg:'',spec:initialCuttingSpec()}));
});
test('A3 (D11): draft preserves target, tolerance and arbitration, and rejects corrupted arbitration', async () => {
  const { briefContradictions, buildArbitration } = await import('../src/cuttingPrompt.ts');
  const spec = initialCuttingSpec();
  const [conflict] = briefContradictions(spec, 30, 5);
  const arbitration = buildArbitration({
    choice: 'explore_study',
    author: 'Jérôme',
    reason: 'Étude bambou ajouré.',
    contradiction: conflict,
    spec,
    target: 30,
    tolerance: 5,
    now: new Date('2026-12-21T12:00:00Z'),
  });
  const port = storage();
  saveCuttingDraft(port, { brief: 'Bambou', svg: '', spec, target: 30, tolerance: 5, arbitration });
  const loaded = loadCuttingDraft(port);
  assert.equal(loaded.target, 30);
  assert.equal(loaded.tolerance, 5);
  assert.deepEqual(loaded.arbitration, arbitration);

  // Corrupted arbitration fails closed.
  const badPort = storage();
  badPort.setItem(
    cuttingDraftKey,
    JSON.stringify({ schema_version: 1, kind: 'CuttingDraft', brief: 'Bambou', svg: '', spec, arbitration: { choice: 'bad' } }),
  );
  assert.throws(() => loadCuttingDraft(badPort));
});
test('B1: draft persists optional composition cues and rejects unknown enum values fail-closed', () => {
  const spec = initialCuttingSpec();
  const composition = {
    rhythm: 'clustered',
    dense_zones: 'bottom',
    dominant_direction: 'diagonal',
    asymmetry: 'medium',
    viewpoint: 'seated_terrace',
    preserve_detail: 'pointes libres',
    forbidden_repetitions: 'pas de damier',
  };
  const port = storage();
  saveCuttingDraft(port, { brief: 'Bambou', svg: '', spec, composition });
  assert.deepEqual(loadCuttingDraft(port).composition, composition);

  const badPort = storage();
  badPort.setItem(
    cuttingDraftKey,
    JSON.stringify({ schema_version: 1, kind: 'CuttingDraft', brief: 'Bambou', svg: '', spec, composition: { rhythm: 'invalid' } }),
  );
  assert.throws(() => loadCuttingDraft(badPort));
});
