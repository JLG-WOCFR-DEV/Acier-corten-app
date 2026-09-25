import {test} from 'node:test';
import assert from 'node:assert/strict';
import {defaultThicknesses, measuredPoints, thicknessErrors, comparisonMatches, exportCapture, variantMetric} from '../src/variantForm.ts';

test('a comparison is displayed only for the requested batch and both selected variants',()=>{
 const signature='a'.repeat(64);
 const loaded={study_id:'lot-a',index_a:1,index_b:2,result_signature_sha256:signature};
 assert.equal(comparisonMatches(loaded,'lot-a',1,2,signature),true);
 assert.equal(comparisonMatches(loaded,'lot-b',1,2,signature),false);
 assert.equal(comparisonMatches(loaded,'lot-a',1,3,signature),false);
 assert.equal(comparisonMatches(loaded,'lot-a',2,1,signature),false);
 assert.equal(comparisonMatches(null,'lot-a',1,2,signature),false);
 assert.equal(comparisonMatches(loaded,'lot-a',1,2,'b'.repeat(64)),false);
 assert.equal(comparisonMatches(loaded,'lot-a',1,2),false);
});

test('default thicknesses are the four requested gauges',()=>{
 assert.deepEqual(defaultThicknesses,[1,1.5,2,3]);
 assert.deepEqual(thicknessErrors(defaultThicknesses),[]);
});

test('invalid thickness lists are reported and not repaired',()=>{
 assert.ok(thicknessErrors([1]).length);
 assert.ok(thicknessErrors([1,1]).length);
 assert.ok(thicknessErrors([3,Number.NaN]).length);
 assert.ok(thicknessErrors([1,-2]).some(error=>error.includes('2')));
 assert.deepEqual(thicknessErrors([3,1]),[]);
});

test('a displayed comparison can be recorded without turning the picture into a result',()=>{
 const shown={superposition_allowed:true,variants:[{index:1,thickness_mm:1,max_displacement_mm:0.2,min_uz_mm:-0.2,max_uz_mm:0,max_von_mises_MPa:12}]};
 const capture=exportCapture(shown,{position:[0,0,1],target:[0,0,0]},'stress',1,false);
 assert.ok(capture);
 assert.equal(capture.field,'stress');
 assert.equal(capture.range,'commune');
 assert.equal(exportCapture(shown,null,'yield',1,true).range,'rapport fixe 0 à 2');
 assert.equal(exportCapture(shown,null,'yield',1,true).local_scale,false);
 assert.equal(exportCapture(shown,null,'metal',1,true).range,'sans échelle');
 assert.equal(capture.variants[0].min_uz_mm,-0.2);
 assert.equal(exportCapture({superposition_allowed:false,variants:shown.variants},null,'stress',1,false),null);
 assert.equal(exportCapture(shown,null,'inconnu',1,false),null);
});

test('curves keep only calculated finite points',()=>{
 const rows=[
  {status:'completed',thickness_mm:3,mass_kg:3,missing_reason:null},
  {status:'failed',thickness_mm:1,mass_kg:null,missing_reason:'panne',reason:'panne'},
  {status:'completed',thickness_mm:2,mass_kg:2,missing_reason:'Preuve refusée'},
  {status:'completed',thickness_mm:1.5,mass_kg:1.5,missing_reason:null},
 ];
 assert.deepEqual(measuredPoints(rows,'mass_kg'),[{thickness:1.5,value:1.5},{thickness:3,value:3}]);
});

test('table cells and curves cannot resurrect scalar values from refused attempts',()=>{
 for(const row of [{status:'failed',mass_kg:9},{status:'completed',missing_reason:'preuve modifiée',mass_kg:9},{status:'completed',mass_kg:NaN}])assert.equal(variantMetric(row,'mass_kg'),null);
 assert.equal(variantMetric({status:'completed',max_von_mises_MPa:0},'max_von_mises_MPa'),0);
 assert.deepEqual(measuredPoints([{status:'completed',thickness_mm:NaN,mass_kg:9},{status:'completed',thickness_mm:0,mass_kg:9}],'mass_kg'),[]);
});
