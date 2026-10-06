import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {sectionUnloadComparison} from '../src/sectionComparison.ts';
import {syntheticMaterialCurve} from '../src/materialCurve.ts';
import {defaultSection,sectionResponse} from '../src/sectionBending.ts';
const curve=syntheticMaterialCurve(),spec=defaultSection(curve,3);
const near=(a,b)=>assert.ok(Math.abs(a-b)<=1e-10*Math.max(1,Math.abs(a),Math.abs(b)),`${a} ≠ ${b}`);
test('identical remembered and selected steps have exactly zero differences',()=>{
 for(const fraction of [0,.25,1]){const c=sectionUnloadComparison(curve,spec,fraction,fraction);assert.ok(Object.values(c.difference).every(v=>Object.is(v,0)));assert.equal(c.qualification,'not_evaluated');assert.equal(c.differenceConvention,'selected_minus_reference');}
});
test('elastic comparison follows independent section stiffness and signed tip geometry',()=>{
 const s={...spec,curvaturePerMm:.0001},EI=curve.E_MPa*s.widthMm*s.thicknessMm**3/12;
 const c=sectionUnloadComparison(curve,s,.2,.7),dk=-.5*s.curvaturePerMm;
 near(c.difference.appliedMomentNmm,EI*dk);near(c.difference.curvaturePerMm,dk);near(c.difference.rotationRad,dk*s.lengthMm);near(c.difference.tipDisplacementMm,-dk*s.lengthMm**2/2);
 assert.equal(c.selected.completeUnloading,false);
});
test('plastic unload differences obey elastic recovery while plastic history stays fixed',()=>{
 const peak=sectionResponse(curve,spec),c=sectionUnloadComparison(curve,spec,.2,.8),dm=-.6*peak.momentNmm;
 near(c.difference.appliedMomentNmm,dm);near(c.difference.curvaturePerMm,dm/(curve.E_MPa*peak.inertiaMm4));
 assert.deepEqual(c.reference.profile.map(p=>p.plasticStrain),c.selected.profile.map(p=>p.plasticStrain));
 assert.ok(c.selected.profile.some(p=>p.plasticStrain!==0));
});
test('cursor direction reverses every signed difference without changing states',()=>{
 const a=sectionUnloadComparison(curve,spec,.1,.9),b=sectionUnloadComparison(curve,spec,.9,.1);
 assert.deepEqual(a.reference,b.selected);assert.deepEqual(a.selected,b.reference);
 for(const key of Object.keys(a.difference))near(a.difference[key],-b.difference[key]);
});
test('reversing loading sign reverses moment, rotation, curvature and displacement differences',()=>{
 const a=sectionUnloadComparison(curve,spec,0,1),b=sectionUnloadComparison(curve,{...spec,curvaturePerMm:-spec.curvaturePerMm},0,1);
 for(const key of Object.keys(a.difference))near(a.difference[key],-b.difference[key]);
 assert.equal(a.selected.completeUnloading,true);assert.notEqual(a.selected.tipDisplacementMm,0);
});
test('zero loading has finite exact zero differences and a flat unloaded coupon',()=>{
 const c=sectionUnloadComparison(curve,{...spec,curvaturePerMm:0},0,1);
 assert.ok(Object.values(c.difference).every(v=>Object.is(v,0)));assert.equal(c.selected.tipDisplacementMm,0);
});
test('independent Python reference verifies loaded-to-residual displacement changes',()=>{
 const f=JSON.parse(readFileSync(new URL('./fixtures/section-bending-reference.json',import.meta.url),'utf8'));
 for(const {reference:r} of f.cases){
  const s={...f.strip,curvaturePerMm:-r.curvature_per_mm};
  const c=sectionUnloadComparison({...curve,points:[[0,250],[.1,250]]},s,0,1);
  near(c.difference.tipDisplacementMm,r.residual_tip_z_mm-r.tip_z_mm);
 }
});
test('reverse-yield limit stays an intermediate state and both fractions are bounded',()=>{
 const hard={...curve,points:[[0,20],[.001,20],[.001001,900],[.01,1000]]},s={...spec,lengthMm:30,curvaturePerMm:.004/1.5},peak=sectionResponse(hard,s),limit=peak.unloading.maximumElasticUnloadFraction;
 assert.ok(limit<1);const c=sectionUnloadComparison(hard,s,0,limit);
 assert.equal(c.selected.completeUnloading,false);assert.ok(c.selected.appliedMomentNmm>0);
 assert.throws(()=>sectionUnloadComparison(hard,s,1,0),/inverse/);assert.throws(()=>sectionUnloadComparison(hard,s,0,1),/inverse/);
});
test('invalid fractions and invalid coupon dimensions never yield a comparison',()=>{
 for(const fraction of [NaN,Infinity,-.1,1.1,'0',null]){
  assert.throws(()=>sectionUnloadComparison(curve,spec,fraction,0));assert.throws(()=>sectionUnloadComparison(curve,spec,0,fraction));
 }
 assert.throws(()=>sectionUnloadComparison(curve,{...spec,lengthMm:NaN},0,1));
});
