import {test} from 'node:test';
import assert from 'node:assert/strict';
import {numericalVerdict} from '../src/numericalVerdict.ts';
const single={execution_status:'completed',numerical_status:'satisfactory',study:false,results:{balance:{relative_force_error:0.002,relative_moment_error:0.003,tolerance:0.01,passed:true},model_assessment:{status:'no_limit_detected'}}};
const converged={...single,study:true,data:{numerical_status:'satisfactory',case:{mesh:{levels:3}},tolerances:{convergence:0.01},runs:Array.from({length:3},()=>({execution_status:'completed'})),convergence:[{levels:[2,3],characteristic_relative_change:0.004,field_relative_change:0.005,passed:true}]}};
test('successful isolated calculation never becomes converged or physically qualified',()=>{
 const v=numericalVerdict(single);
 assert.equal(v.balancePassed,true);assert.equal(v.converged,false);assert.equal(v.convergence,'Non étudiée · calcul isolé');assert.equal(v.qualification,'Non évaluée');
 assert.ok(v.alerts.some(s=>s.includes('Calcul isolé')));
});
test('convergence requires completed levels, recorded checks and their actual tolerance',()=>{
 const v=numericalVerdict(converged);assert.equal(v.converged,true);assert.equal(v.characteristicChange,0.004);assert.equal(v.fieldChange,0.005);assert.equal(v.alerts.length,0);assert.equal(v.qualification,'Non évaluée');
 for(const change of [{runs:[]},{runs:[{execution_status:'failed'}]},{case:{mesh:{levels:4}}},{convergence:[]},{tolerances:{}},{numerical_status:'not_converged'},
  {convergence:[{levels:[1,2],characteristic_relative_change:0.004,field_relative_change:0.005,passed:true}]},
  {convergence:[{levels:[2,3],characteristic_relative_change:NaN,field_relative_change:0.005,passed:true}]},
  {convergence:[{levels:[2,3],characteristic_relative_change:0.004,field_relative_change:0.02,passed:true}]}]){
   assert.equal(numericalVerdict({...converged,data:{...converged.data,...change}}).converged,false);
 }
});
test('finished but nonconverged and physically exceeded retain independent warnings',()=>{
 const v=numericalVerdict({...converged,data:{...converged.data,numerical_status:'not_converged'},results:{...single.results,model_assessment:{status:'beyond_elastic_model'}}});
 assert.equal(v.usable,true);assert.equal(v.balancePassed,true);assert.equal(v.convergence,'Non convergée');assert.ok(v.alerts.some(s=>s.includes('Limite élastique')));assert.ok(v.alerts.some(s=>s.includes('Convergence insuffisante')));
});
test('failed, unreadable and missing results cannot keep old checks or verdicts',()=>{
 for(const change of [{execution_status:'failed'},{execution_status:'cancelled'},{execution_status:'timed_out'},{read_error:'changed digest'},{results:null}]){
  const v=numericalVerdict({...converged,...change});assert.equal(v.usable,false);assert.equal(v.converged,false);assert.equal(v.force,null);assert.equal(v.moment,null);assert.equal(v.balanceLabel,'Non établi');assert.equal(v.convergence,'Non évaluée');
 }
});
test('missing and contradictory balance proofs never earn a favorable label',()=>{
 for(const balance of [null,{}, {...single.results.balance,relative_force_error:NaN},{...single.results.balance,relative_moment_error:-1},{...single.results.balance,tolerance:undefined},{...single.results.balance,passed:undefined},{...single.results.balance,passed:false},{...single.results.balance,relative_force_error:0.02}]){
  const v=numericalVerdict({...converged,results:{...single.results,balance}});assert.equal(v.balancePassed,false);assert.equal(v.converged,false);assert.ok(v.alerts.length>0);
 }
});
test('a favorable numerical result leaves missing matter and geometric warnings visible',()=>{
 for(const status of ['missing_data','review_required',undefined]){
  const v=numericalVerdict({...converged,results:{...single.results,model_assessment:{status}}});assert.equal(v.converged,true);assert.equal(v.alerts.length,1);assert.equal(v.qualification,'Non évaluée');
 }
});
