import {test} from 'node:test';
import assert from 'node:assert/strict';
import {defaultThicknesses, measuredPoints, thicknessErrors, comparisonMatches} from '../src/variantForm.ts';

test('a comparison is displayed only for the requested batch and both selected variants',()=>{
 const loaded={study_id:'lot-a',index_a:1,index_b:2};
 assert.equal(comparisonMatches(loaded,'lot-a',1,2),true);
 assert.equal(comparisonMatches(loaded,'lot-b',1,2),false);
 assert.equal(comparisonMatches(loaded,'lot-a',1,3),false);
 assert.equal(comparisonMatches(loaded,'lot-a',2,1),false);
 assert.equal(comparisonMatches(null,'lot-a',1,2),false);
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

test('curves keep only calculated finite points',()=>{
 const rows=[
  {status:'completed',thickness_mm:3,mass_kg:3,missing_reason:null},
  {status:'failed',thickness_mm:1,mass_kg:null,missing_reason:'panne',reason:'panne'},
  {status:'completed',thickness_mm:2,mass_kg:2,missing_reason:'Preuve refusée'},
  {status:'completed',thickness_mm:1.5,mass_kg:1.5,missing_reason:null},
 ];
 assert.deepEqual(measuredPoints(rows,'mass_kg'),[{thickness:1.5,value:1.5},{thickness:3,value:3}]);
});
