import {test} from 'node:test';
import assert from 'node:assert/strict';
import {capabilityRows} from '../src/machineCapabilities.ts';

test('no diagnosis or partial results are unknown, never tool absence',()=>{
 for(const data of [null,{}, {gmsh:{},docker:{available:null},solvers:{aster:{available:'false'}}}]){
  assert.ok(capabilityRows(data).every(row=>row.state==='unknown'&&row.label==='Non vérifié'));
 }
 const rows=capabilityRows({gmsh:{available:true}});
 assert.equal(rows[0].state,'available');assert.ok(rows.slice(1).every(row=>row.state==='unknown'));
});
test('actual unavailable results distinguish Docker, images and architecture',()=>{
 const rows=capabilityRows({gmsh:{available:false,detail:'library missing'},docker:{available:false},solvers:{
  aster:{available:false,reason:'native_linux_x86_required',image:'aster:stable'},
  calculix:{available:false,reason:'image_missing'}}});
 assert.deepEqual(rows.map(r=>r.label),['Indisponible','Indisponible','Linux x86 nécessaire','Image du solveur indisponible']);
 assert.equal(rows[2].detail,'Image : aster:stable');
 assert.equal(capabilityRows({solvers:{aster:{available:false,reason:'docker_unavailable'}}})[2].label,'Docker inaccessible');
});
test('available and unverified probes never inherit a stale failure reason',()=>{
 for(const available of [true,undefined]){
  const row=capabilityRows({solvers:{aster:{available,reason:'image_missing'}}})[2];
  assert.equal(row.reason,undefined);
  assert.equal(row.state,available?'available':'unknown');
 }
});
