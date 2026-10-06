import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {syntheticMaterialCurve} from '../src/materialCurve.ts';
import {defaultSection,sectionLimits,sectionResponse,sectionUnloadState,sectionUnloadPath} from '../src/sectionBending.ts';
const curve=(points=[[0,250],[.1,250]])=>({...syntheticMaterialCurve(),points});
const spec=(curvaturePerMm=0)=>({thicknessMm:1,widthMm:5,lengthMm:10,curvaturePerMm});
const near=(a,b,rel=1e-10)=>assert.ok(Math.abs(a-b)<=rel*Math.max(1,Math.abs(a),Math.abs(b)),`${a} ≠ ${b}`);
const ky=c=>2*c.points[0][1]/c.E_MPa;
test('zero loading and virgin elastic unload give exactly zero residuals',()=>{
 for(const fraction of [-1,-.8,0,.8,1]){
  const r=sectionResponse(curve(),spec(ky(curve())*fraction));
  assert.equal(r.yielded,false);assert.equal(r.surfacePlasticFraction,0);
  near(r.momentNmm,210000*5/12*r.loadedCurvaturePerMm);
  assert.equal(r.unloading.residualCurvaturePerMm,0);assert.equal(r.unloading.residualMomentNmm,0);
  for(const p of r.profile){assert.equal(p.plasticStrain,0);assert.equal(p.residualStressMPa,0);}
 }
});
test('perfect plasticity agrees with independent analytical moment/curvature relations',()=>{
 const c=curve();for(const sign of [-1,1])for(const ratio of [1.0001,1.25,2,4]){
  const k=sign*ky(c)*ratio,r=sectionResponse(c,spec(k)),My=250*5/6;
  near(r.momentNmm,sign*My*(1.5-.5/ratio**2));near(r.unloading.residualCurvaturePerMm,k-r.momentNmm/(210000*5/12));
  near(r.surfacePlasticFraction,1-1/ratio);near(r.unloading.residualMomentNmm,0);
  assert.equal(r.unloading.status,'elastic_unloading_computed');
 }
});
test('Python reference fixture agrees after explicit curvature sign conversion',()=>{
 const f=JSON.parse(readFileSync(new URL('./fixtures/section-bending-reference.json',import.meta.url),'utf8'));
 for(const {reference:ref,profile} of f.cases){
  const r=sectionResponse(curve(),{...f.strip,curvaturePerMm:-ref.curvature_per_mm});
  near(r.momentNmm,ref.moment_y_Nmm);near(r.unloading.residualCurvaturePerMm,-ref.residual_curvature_per_mm);
  for(const p of profile){const actual=r.profile.find(v=>v.zMm===p.z_mm);assert.ok(actual);near(actual.peakStressMPa,p.loaded_MPa);near(actual.residualStressMPa,p.unloaded_MPa);}
 }
});
test('linear hardening follows closed-form tangent modulus through elastic/plastic sections',()=>{
 for(const E of [70000,210000])for(const fy of [20,100])for(const H of [0,1000,10000,100000])for(const ratio of [.5,1,1.2,2]){
  const c={...curve([[0,fy],[.1,fy+H*.1]]),E_MPa:E},k=2*fy/E*ratio,Et=E*H/(E+H),I=5/12;
  const r=sectionResponse(c,spec(k));const perfect=ratio<=1?E*I*k:fy*5/6*(1.5-.5/ratio**2);
  near(r.momentNmm,ratio<=1?perfect:Et*I*k+(1-Et/E)*perfect);
  near(r.unloading.residualCurvaturePerMm,ratio<=1?0:k-r.momentNmm/(E*I));
 }
});
test('multisegment hardening agrees with independent midpoint stress integration',()=>{
 const c=curve([[0,30],[.0001,60],[.0003,65],[.001,110],[.01,200]]),k=.004;
 const r=sectionResponse(c,spec(k)),nodes=[[0,0],...c.points.map(([p,s])=>[p+s/c.E_MPa,s])];
 const sigma=e=>{const a=Math.abs(e);for(let j=1;j<nodes.length;j++)if(a<=nodes[j][0]){const [x0,s0]=nodes[j-1],[x1,s1]=nodes[j];return Math.sign(e)*(s0+(s1-s0)*(a-x0)/(x1-x0));}throw Error('outside');};
 let M=0,N=0,Mres=0;const count=100000,dz=1/count;
 for(let i=0;i<count;i++){const z=-.5+(i+.5)*dz,s=sigma(k*z);M+=5*s*z*dz;N+=5*s*dz;Mres+=5*(s-c.E_MPa*r.momentNmm/(c.E_MPa*5/12)*z)*z*dz;}
 near(r.momentNmm,M,1e-8);near(N,0,1e-8);near(Mres,0,1e-7);near(r.unloading.residualMomentNmm,0);
});
test('curvature sign reverses moments and stresses, not plastic fractions or admissibility',()=>{
 const c=syntheticMaterialCurve(),p=sectionResponse(c,spec(.004)),n=sectionResponse(c,spec(-.004));
 near(p.momentNmm,-n.momentNmm);near(p.unloading.residualCurvaturePerMm,-n.unloading.residualCurvaturePerMm);
 near(p.surfacePlasticFraction,n.surfacePlasticFraction);near(p.unloading.reverseYieldRatio,n.unloading.reverseYieldRatio);
 for(let i=0;i<p.profile.length;i++){near(p.profile[i].peakStressMPa,-n.profile[i].peakStressMPa);near(p.profile[i].residualStressMPa,-n.profile[i].residualStressMPa);near(p.profile[i].plasticStrain,n.profile[i].plasticStrain);}
});
test('section width scales moments while residual curvature and stresses are invariant',()=>{
 const a=sectionResponse(curve(),spec(.004)),b=sectionResponse(curve(),{...spec(.004),widthMm:25});
 near(b.momentNmm,5*a.momentNmm);near(b.yieldMomentNmm,5*a.yieldMomentNmm);near(b.unloading.residualCurvaturePerMm,a.unloading.residualCurvaturePerMm);assert.deepEqual(a.profile,b.profile);
});
test('thickness cubic stiffness and independent length rotation are respected',()=>{
 const c=curve(),a=sectionResponse(c,spec(.0001)),b=sectionResponse(c,{...spec(.0001),thicknessMm:2,lengthMm:20});
 near(b.momentNmm,8*a.momentNmm);near(b.loadedRotationRad,2*a.loadedRotationRad);near(b.limits.yieldCurvaturePerMm,a.limits.yieldCurvaturePerMm/2);
});
test('reverse yielding is detected at material interfaces and suppresses residual predictions',()=>{
 const c=curve([[0,20],[.001,20],[.001001,900],[.01,1000]]);
 for(const sign of [-1,1]){const r=sectionResponse(c,{thicknessMm:3,widthMm:15,lengthMm:30,curvaturePerMm:sign*.004/1.5});
  assert.equal(r.unloading.status,'reverse_yield_not_modelled');assert.ok(r.unloading.reverseYieldRatio>1);
  for(const k of ['residualCurvaturePerMm','residualRotationRad','residualMomentNmm','axialResultantN'])assert.equal(r.unloading[k],null);
  assert.ok(r.profile.every(p=>p.residualStressMPa===null));assert.ok(Number.isFinite(r.momentNmm));
 }
});
test('software dimensions, specimen scope and slender-section assumptions are enforced',()=>{
 for(const patch of [{thicknessMm:0},{thicknessMm:.1},{thicknessMm:101},{widthMm:0},{widthMm:10001},{lengthMm:0},{lengthMm:10001},{lengthMm:9.99}])assert.throws(()=>sectionResponse(curve(),{...spec(),...patch}));
 for(const key of Object.keys(spec()))for(const v of [NaN,Infinity,-Infinity,true,'1',null])assert.throws(()=>sectionResponse(curve(),{...spec(),[key]:v}));
 assert.doesNotThrow(()=>sectionResponse(curve(),{...spec(),thicknessMm:.5,lengthMm:5}));
});
test('strain, rotation and curve endpoint bounds refuse extrapolation',()=>{
 const c=curve();assert.throws(()=>sectionResponse(c,spec(.02)),/Rotation/);
 assert.throws(()=>sectionResponse(c,{...spec(.02001),lengthMm:10}),/surface/);
 const short=curve([[0,250],[.0001,260]]),end=.0001+260/210000;
 const r=sectionResponse(short,spec(2*end));near(r.peakSurfaceStressMPa,260);
 assert.throws(()=>sectionResponse(short,spec(2*end*(1+1e-8))),/extrapolation/);
 near(sectionLimits(short,spec()).maxCurvaturePerMm,2*end);
});
test('ambiguous or overflowing numerical material data cannot produce a response',()=>{
 assert.throws(()=>sectionResponse({...curve(),points:[[0,250],[Number.MIN_VALUE,250]]},spec()),/nœuds/);
 assert.throws(()=>sectionResponse({...curve(),E_MPa:1e308}, {...spec(),widthMm:10000,thicknessMm:10,lengthMm:100}),/Rigidité/);
 assert.throws(()=>sectionResponse({...curve(),stress_measure:'engineering'},spec()));
});
test('reports preserve source and scope, never qualify, and never mutate curve or specification',()=>{
 const c=syntheticMaterialCurve(),s=defaultSection(c,3),before=JSON.stringify({c,s}),r=sectionResponse(c,s);
 assert.equal(JSON.stringify({c,s}),before);assert.equal(r.qualification,'not_evaluated');assert.equal(r.source.provenance,'synthetic');assert.equal(r.source.source,c.source);
 assert.ok(r.scope.includes('Ni panneau ajouré'));assert.ok(r.assumptions.some(a=>a.includes('Bauschinger')));
 r.spec.widthMm=1;assert.equal(s.widthMm,15);assert.equal(JSON.parse(JSON.stringify(r)).qualification,'not_evaluated');
});
test('default loading remains inside short curves and high elastic yield limits',()=>{
 for(const c of [curve([[0,250],[.000001,250]]),curve([[0,10000],[.1,10000]])]){
  const s=defaultSection(c,3),r=sectionResponse(c,s);assert.ok(r.surfaceStrain<=.01);assert.ok(Math.abs(r.loadedRotationRad)<=.1);
 }
});
test('progressive unloading matches elastic-perfect-plastic analytical stress and curvature',()=>{
 const c=curve(),E=c.E_MPa,I=5/12;
 for(const sign of [-1,1])for(const ratio of [.5,1,1.5,3]){
  const s=spec(sign*ky(c)*ratio),peakM=sign*250*5/6*(ratio<=1?ratio:1.5-.5/ratio**2);
  for(const f of [0,.2,.5,.8,1]){const state=sectionUnloadState(c,s,f);
   near(state.appliedMomentNmm,(1-f)*peakM);near(state.curvaturePerMm,s.curvaturePerMm-f*peakM/(E*I));
   for(const p of state.profile)near(p.stressMPa,Math.max(-250,Math.min(250,E*s.curvaturePerMm*p.zMm))-f*peakM*p.zMm/I);
   assert.equal(state.completeUnloading,f===1);assert.equal(state.qualification,'not_evaluated');
  }
 }
});
test('every partial step equilibrates the remaining applied moment by independent integration',()=>{
 const c=curve(),s=spec(.006),r=sectionResponse(c,s),I=5/12,count=100000,dz=1/count;
 for(const f of [.1,.35,.7,.95,1]){
  const state=sectionUnloadState(c,s,f);let M=0,N=0;
  for(let i=0;i<count;i++){const z=-.5+(i+.5)*dz,stress=Math.max(-250,Math.min(250,210000*s.curvaturePerMm*z))-f*r.momentNmm*z/I;M+=5*stress*z*dz;N+=5*stress*dz;}
  near(M,state.appliedMomentNmm,1e-7);near(N,0,1e-8);
 }
});
test('unload path preserves the loaded plastic strains instead of reloading virgin material',()=>{
 const c=syntheticMaterialCurve(),s=spec(.006),peak=sectionResponse(c,s),path=sectionUnloadPath(c,s,40),before=JSON.stringify({c,s});
 assert.equal(path.states.length,41);assert.equal(path.status,'complete_elastic_unload');
 assert.ok(peak.yielded);for(const state of path.states){assert.deepEqual(state.profile.map(p=>p.plasticStrain),peak.profile.map(p=>p.plasticStrain));assert.ok(state.curvaturePerMm<=s.curvaturePerMm);}
 const last=path.states.at(-1);near(last.curvaturePerMm,peak.unloading.residualCurvaturePerMm);assert.equal(last.appliedMomentNmm,0);
 assert.deepEqual(last.profile.map(p=>p.stressMPa),peak.profile.map(p=>p.residualStressMPa));assert.equal(JSON.stringify({c,s}),before);
 // Monotonic law from a virgin state would be tensile at +z, unlike residuals.
 assert.ok(last.profile.at(-1).stressMPa<0);
});
test('partial path stops exactly at inverse yield even between display sample positions',()=>{
 const c=curve([[0,20],[.001,20],[.001001,900],[.01,1000]]),s={thicknessMm:3,widthMm:15,lengthMm:30,curvaturePerMm:.004/1.5},r=sectionResponse(c,s);
 const z=(.001+20/210000)/s.curvaturePerMm,I=15*3**3/12,expected=40/(r.momentNmm*z/I),limit=r.unloading.maximumElasticUnloadFraction;
 near(limit,expected);assert.ok(limit>0&&limit<1);assert.ok(!r.profile.some(p=>p.zMm===z));
 const path=sectionUnloadPath(c,s,17);assert.equal(path.status,'stopped_at_reverse_yield');assert.equal(path.states.at(-1).unloadFraction,limit);
 assert.ok(path.states.every(v=>!v.completeUnloading&&v.unloadFraction<=limit&&v.appliedMomentNmm>0));
 for(const sign of [-1,1]){const state=sectionUnloadState(c,{...s,curvaturePerMm:sign*s.curvaturePerMm},limit);assert.ok(Number.isFinite(state.curvaturePerMm));assert.throws(()=>sectionUnloadState(c,{...s,curvaturePerMm:sign*s.curvaturePerMm},limit*(1+1e-8)),/inverse/);}
 assert.throws(()=>sectionUnloadState(c,s,1),/inverse/);
});
test('fraction and sample limits cannot smuggle a reload, reverse load or unbounded report',()=>{
 for(const f of [-.001,1.001,NaN,Infinity,true,'0',null,undefined])assert.throws(()=>sectionUnloadState(curve(),spec(),f));
 for(const steps of [0,201,1.5,NaN,Infinity,true,'20',null])assert.throws(()=>sectionUnloadPath(curve(),spec(),steps));
 assert.equal(sectionUnloadPath(curve(),spec(),200).states.length,201);
 const state=sectionUnloadState(curve(),spec(),.7);assert.equal(state.curvaturePerMm,0);assert.equal(state.appliedMomentNmm,0);assert.ok(state.profile.every(p=>p.stressMPa===0));
});
test('extreme elastic constants and linear hardening corpus remain finite across unloading',()=>{
 for(const E of [70000,210000])for(const fy of [20,100])for(const H of [0,1000,10000,100000])for(const sign of [-1,1]){
  const c={...curve([[0,fy],[.1,fy+H*.1]]),E_MPa:E},s=spec(sign*2*fy/E*2),peak=sectionResponse(c,s),path=sectionUnloadPath(c,s,10),Et=E*H/(E+H),I=5/12,ep=sign*fy*5/6*(1.5-.5/4),M=Et*I*s.curvaturePerMm+(1-Et/E)*ep;
  for(const state of path.states){near(state.appliedMomentNmm,(1-state.unloadFraction)*M);near(state.curvaturePerMm,s.curvaturePerMm-state.unloadFraction*M/(E*I));near(state.profile.at(-1).plasticStrain,peak.peakSurfacePlasticStrain);}
 }
});
test('numerically collapsed knots give a readable calculation error rather than a React init crash',()=>{
 const c=curve([[0,250],[Number.MIN_VALUE,250]]);assert.doesNotThrow(()=>defaultSection(c,3));
 assert.throws(()=>sectionUnloadPath(c,defaultSection(c,3)),/nœuds/);
});
