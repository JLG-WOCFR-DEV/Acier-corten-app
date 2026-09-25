import {test} from 'node:test';
import assert from 'node:assert/strict';
import {summarizeRun} from '../src/resultSummary.ts';
const run={id:'old-1mm',revision:'rev-original',panel:2,current:false,execution_status:'completed',results:{mass_kg:2,max_displacement_mm:12,max_von_mises_MPa:180},data:{case:{thickness_mm:1,loads:{gravity_m_s2:[0,-9.81,0]}}}};
test('old run retains its own mass, thickness, signed applied weight and revision without a 3D scene',()=>{
 const summary=summarizeRun(run);
 assert.equal(summary.id,'old-1mm');assert.equal(summary.revision,'rev-original');assert.equal(summary.panel,2);
 assert.equal(summary.thicknessMm,1);assert.equal(summary.massKg,2);assert.equal(summary.weightN,19.6133);
 assert.deepEqual(summary.gravityForceN,[0,-19.62,0]);assert.equal(summary.displacementMm,12);assert.equal(summary.stressMPa,180);assert.equal(summary.current,false);
 assert.equal(summarizeRun({...run,current:true},true).current,false);
});
test('failed, truncated or refused calculation cannot resurrect stale values',()=>{
 for(const state of [{execution_status:'failed'},{execution_status:'timed_out'},{execution_status:'cancelled'},{results:null},{read_error:'manifest changed'}]){
  const summary=summarizeRun({...run,...state});
  assert.equal(summary.usable,false);assert.equal(summary.massKg,null);assert.equal(summary.weightN,null);assert.equal(summary.stressMPa,null);assert.equal(summary.gravityForceN,null);
 }
 assert.equal(summarizeRun(null).id,null);
});
test('zero applied gravity differs from missing gravity and reference weight',()=>{
 const zero=summarizeRun({...run,data:{case:{thickness_mm:1,loads:{gravity_m_s2:[0,0,0]}}}});
 assert.equal(zero.weightN,19.6133);assert.deepEqual(zero.gravityForceN,[0,0,0]);
 for(const values of [undefined,[0,0],[0,NaN,0]])assert.equal(summarizeRun({...run,data:{case:{loads:{gravity_m_s2:values}}}}).gravityForceN,null);
 const corrupt=summarizeRun({...run,results:{mass_kg:NaN,max_displacement_mm:Infinity,max_von_mises_MPa:-1}});
 assert.equal(corrupt.weightN,null);assert.equal(corrupt.displacementMm,null);assert.equal(corrupt.stressMPa,null);
});
