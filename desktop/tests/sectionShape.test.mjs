import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {sectionCentreline,sectionShapeView} from '../src/sectionShape.ts';
import {defaultSection,sectionResponse,sectionUnloadPath} from '../src/sectionBending.ts';
import {syntheticMaterialCurve} from '../src/materialCurve.ts';
const near=(a,b,rel=1e-10)=>assert.ok(Math.abs(a-b)<=rel*Math.max(1,Math.abs(a),Math.abs(b)),`${a} ≠ ${b}`);
test('line begins at aligned origin and tangent, remains flat for zero curvature',()=>{
 const s=sectionCentreline(60,0);assert.equal(s.points.length,61);assert.deepEqual(s.points[0],{xMm:0,zMm:0,slopeRad:0});
 assert.ok(s.points.every(p=>p.zMm===0&&p.slopeRad===0));assert.equal(s.tipDisplacementMm,0);assert.equal(s.qualification,'not_evaluated');
});
test('signed displacement and slope match Python bending reference at load and unload',()=>{
 const f=JSON.parse(readFileSync(new URL('./fixtures/section-bending-reference.json',import.meta.url),'utf8'));
 for(const {reference:r} of f.cases){
  const loaded=sectionCentreline(f.strip.lengthMm,-r.curvature_per_mm),unloaded=sectionCentreline(f.strip.lengthMm,-r.residual_curvature_per_mm);
  near(loaded.tipDisplacementMm,r.tip_z_mm);near(unloaded.tipDisplacementMm,r.residual_tip_z_mm);
  near(loaded.endSlopeRad,r.curvature_per_mm*f.strip.lengthMm);near(unloaded.endSlopeRad,r.residual_curvature_per_mm*f.strip.lengthMm);
 }
});
test('independent finite differences recover constant curvature and linear slopes',()=>{
 for(const k of [-.001,0,.001]){const s=sectionCentreline(60,k,100),dx=.6;
  for(let i=1;i<s.points.length-1;i++){const [a,b,c]=s.points.slice(i-1,i+2);near((c.zMm-2*b.zMm+a.zMm)/dx**2,-k,1e-11);near((c.zMm-a.zMm)/(2*dx),b.slopeRad,1e-11);}
 }
});
test('physical shape and section stresses obey the same signed axial strain convention',()=>{
 const c=syntheticMaterialCurve();for(const k of [-.0001,.0001]){
  const s={thicknessMm:3,widthMm:15,lengthMm:60,curvaturePerMm:k},r=sectionResponse(c,s),line=sectionCentreline(60,k,60),[a,b,d]=line.points.slice(29,32),second=(d.zMm-2*b.zMm+a.zMm);
  for(const p of r.profile)near(p.peakStressMPa/c.E_MPa,-p.zMm*second,1e-12);
 }
});
test('all physical dimensions remain unchanged by visual gain and display coordinates fit',()=>{
 let count=0;for(const L of [.01,.5,10,60,10000])for(const sign of [-1,1])for(const rotation of [0,.000001,.03,.1])for(const gain of [1,5,20]){
  const k=sign*rotation/L,v=sectionShapeView(L,k,k*.4,gain);
  near(v.loaded.tipDisplacementMm,-k*L*L/2);near(v.current.tipDisplacementMm,-k*.4*L*L/2);near(v.verticalScalePxPerMm/v.scalePxPerMm,gain);
  for(const p of [...v.loadedPixels,...v.currentPixels])assert.ok(p.x>=80&&p.x<=500&&p.y>=50&&p.y<=230);
  assert.ok(Number.isFinite(v.verticalTickMm));count++;
 }
 assert.equal(count,120);
});
test('cursor changes preserve plot frame, gain one uses identical axis scales',()=>{
 const peak=sectionShapeView(60,.001,.001,1),half=sectionShapeView(60,.001,.0005,1),free=sectionShapeView(60,.001,0,1);
 for(const v of [half,free]){for(const key of ['originX','originY','endX','scalePxPerMm','verticalTickMm'])assert.equal(v[key],peak[key]);assert.deepEqual(v.loadedPixels,peak.loadedPixels);}
 assert.equal(peak.scalePxPerMm,peak.verticalScalePxPerMm);near(peak.currentPixels.at(-1).y-peak.originY,2*(half.currentPixels.at(-1).y-half.originY));
});
test('all computed unload shapes follow stored curvature, not virgin material loading',()=>{
 const c=syntheticMaterialCurve(),s=defaultSection(c,3),peak=sectionResponse(c,s),path=sectionUnloadPath(c,s);
 let previous=Infinity;for(const state of path.states){const v=sectionShapeView(s.lengthMm,peak.loadedCurvaturePerMm,state.curvaturePerMm,20);near(v.current.endSlopeRad,-state.rotationRad);assert.ok(Math.abs(v.current.tipDisplacementMm)<=previous);previous=Math.abs(v.current.tipDisplacementMm);}
 near(previous,peak.unloading.residualCurvaturePerMm*s.lengthMm**2/2);assert.ok(previous>0);
 const elastic={...c,points:[[0,250],[.1,250]]},es={thicknessMm:1,widthMm:5,lengthMm:10,curvaturePerMm:.001};
 const last=sectionUnloadPath(elastic,es).states.at(-1);assert.equal(sectionCentreline(es.lengthMm,last.curvaturePerMm).tipDisplacementMm,0);
});
test('inverse-yield stop produces only an intermediate loaded shape',()=>{
 const c={...syntheticMaterialCurve(),points:[[0,20],[.001,20],[.001001,900],[.01,1000]]},s={thicknessMm:3,widthMm:15,lengthMm:30,curvaturePerMm:.004/1.5},path=sectionUnloadPath(c,s),last=path.states.at(-1);
 assert.equal(last.completeUnloading,false);assert.ok(last.appliedMomentNmm>0);assert.ok(sectionCentreline(s.lengthMm,last.curvaturePerMm).tipDisplacementMm<0);
});
test('unbounded input, large rotations, foreign states and sample counts are refused',()=>{
 for(const L of [0,.009,10001,NaN,Infinity,true,'60',null])assert.throws(()=>sectionCentreline(L,0));
 for(const k of [.002,-.002,NaN,Infinity,true,'0',null])assert.throws(()=>sectionCentreline(60,k));
 for(const n of [0,1,201,2.5,NaN,true,'20'])assert.throws(()=>sectionCentreline(60,0,n));
 for(const gain of [0,-1,2,21,NaN,Infinity,true,'1'])assert.throws(()=>sectionShapeView(60,.001,0,gain));
 for(const k of [-.0001,.0011])assert.throws(()=>sectionShapeView(60,.001,k));
 assert.throws(()=>sectionShapeView(60,0,.000001));assert.equal(sectionCentreline(60,.001,200).points.length,201);
});
