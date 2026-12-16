import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {bendPoint,bendSetup,bendProgress,defaultBend,workshopBendNote} from '../src/workshopBendingModel.ts';
import {bendEnvelope,prepareBendGeometry,deformBendGeometry} from '../src/bendGeometry.ts';

const panel=(t=3)=>({kind:'geometry',schema_version:1,panel:1,current:true,revision_id:'test-rev',width_mm:200,height_mm:300,thickness_mm:t,mass_kg:1,weight_N:9.8,polygons:[{outer:[[0,0],[200,0],[200,300],[0,300]],holes:[]}]});
const near=(a,b,tolerance=1e-5)=>assert.ok(Math.abs(a-b)<tolerance,`${a} != ${b}`);

test('invalid, unsupported and oversized bends are refused before geometry generation',()=>{
 const d=panel(),base=defaultBend(d);
 for(const [key,values] of Object.entries({angleDeg:[NaN,Infinity,-Infinity,-151,151,180],radiusMm:[NaN,Infinity,0,-1],positionMm:[NaN,-1,0,200,201],axis:['bad']}))for(const value of values){
  const spec={...base,[key]:value};assert.equal(bendSetup(d,spec).valid,false);assert.throws(()=>prepareBendGeometry(d,spec));
 }
 for(const data of [{...d,kind:'result'},{...d,polygons:[]},{...d,thickness_mm:0},{...d,width_mm:NaN}])assert.equal(bendSetup(data,base).valid,false);
 assert.equal(bendSetup(d,{...base,radiusMm:500}).valid,false);
 assert.equal(bendSetup(d,{...base,positionMm:1}).valid,false);
 assert.equal(bendSetup(d,{...base,angleDeg:0,positionMm:1}).valid,true);
 assert.equal(bendSetup({...d,polygons:[{outer:[[0,0],[NaN,0],[200,300]],holes:[]}]},base).valid,false);
 assert.equal(bendSetup({...d,polygons:[{outer:Array.from({length:50001},()=>[0,0]),holes:[]}]},base).valid,false);
 assert.throws(()=>bendPoint([NaN,0,0],d,base,1));
});
test('bend path stays continuous at both tangent boundaries and preserves the stationary wing',()=>{
 const d=panel();
 for(const axis of ['vertical','horizontal'])for(const angleDeg of [-150,-90,-30,30,90,150]){
  const spec={...defaultBend(d),axis,angleDeg,positionMm:axis==='vertical'?100:150},s=bendSetup(d,spec),u=axis==='vertical'?0:1;
  const p=[0,0,1.5];p[u]=s.start-s.extent/2-20;assert.deepEqual(bendPoint(p,d,spec,1),p);
  for(const boundary of [s.start,s.end]){
   const a=[0,0,.7],b=[0,0,.7];a[u]=boundary-s.extent/2-1e-7;b[u]=boundary-s.extent/2+1e-7;
   const pa=bendPoint(a,d,spec,1),pb=bendPoint(b,d,spec,1);assert.ok(Math.hypot(...pa.map((v,i)=>v-pb[i]))<3e-7);
  }
 }
});
test('target inner radius, outer radius and real thickness match the prescribed circular arc',()=>{
 const d=panel(3),spec=defaultBend(d),s=bendSetup(d,spec),start=s.start-d.width_mm/2,R=spec.radiusMm+d.thickness_mm/2;
 for(const sign of [-1,1]){
  const bend={...spec,angleDeg:sign*90};
  for(const fraction of [.1,.3,.7,.9]){
   const u=start+s.length*fraction,a=bendPoint([u,0,1.5],d,bend,1),b=bendPoint([u,0,-1.5],d,bend,1);
   near(Math.hypot(a[0]-b[0],a[2]-b[2]),3);
   const inside=sign>0?a:b,outside=sign>0?b:a;
   near(Math.hypot(inside[0]-start,inside[2]-sign*R),spec.radiusMm);
   near(Math.hypot(outside[0]-start,outside[2]-sign*R),spec.radiusMm+3);
  }
 }
});
test('prescribed fold/unfold/refold is reversible geometrically without being a material history',()=>{
 assert.deepEqual([0,1,2,3].map(bendProgress),[0,1,0,1]);
 for(const value of [-.1,3.1,NaN,Infinity])assert.throws(()=>bendProgress(value));
 const d=panel(),spec=defaultBend(d),prepared=prepareBendGeometry(d,spec),source=JSON.stringify(d);
 deformBendGeometry(prepared,1);const folded=new Float32Array(prepared.geometry.getAttribute('position').array);
 deformBendGeometry(prepared,0);assert.deepEqual(prepared.geometry.getAttribute('position').array,prepared.flatPositions);
 deformBendGeometry(prepared,1);assert.deepEqual(prepared.geometry.getAttribute('position').array,folded);
 assert.equal(JSON.stringify(d),source);assert.throws(()=>deformBendGeometry(prepared,NaN));prepared.geometry.dispose();
 const note=workshopBendNote(d,spec,'Nuance inconnue',true);
 for(const text of ['pliage','déplier','rupture non calculés','retour à plat affiché ne démontre pas','Aucun développé'])assert.ok(note.includes(text));
 assert.ok(!/sans risque|sans casse|validé|admissible :/.test(note));
});
test('angle signs mirror the prescribed shape, with stable UVs and unit perpendicular tangents',()=>{
 const d=panel(),spec=defaultBend(d);
 for(const x of [-100,-2,0,2,100])for(const z of [-1.5,0,1.5]){
  const positive=bendPoint([x,20,z],d,spec,1),negative=bendPoint([x,20,-z],d,{...spec,angleDeg:-90},1);
  near(positive[0],negative[0]);near(positive[1],negative[1]);near(positive[2],-negative[2]);
 }
 const a=prepareBendGeometry(d,spec),b=prepareBendGeometry(d,{...spec,angleDeg:-90});
 const uv=new Float32Array(a.geometry.getAttribute('uv').array);
 deformBendGeometry(a,1);deformBendGeometry(b,1);
 const pa=a.geometry.getAttribute('position'),pb=b.geometry.getAttribute('position'),normal=a.geometry.getAttribute('normal'),tangent=a.geometry.getAttribute('tangent');
 for(let i=0;i<pa.count;i++){
  const n=new THREE.Vector3().fromBufferAttribute(normal,i),t=new THREE.Vector3().fromBufferAttribute(tangent,i);near(n.length(),1);near(t.length(),1);near(n.dot(t),0);
 }
 assert.deepEqual(a.geometry.getAttribute('uv').array,uv);a.geometry.dispose();b.geometry.dispose();
});
test('triangulation preserves holes and complete face areas at every bend-band slice',()=>{
 const d=panel();d.polygons[0].holes=[[[85,120],[115,120],[115,180],[85,180]]];
 const spec=defaultBend(d),setup=bendSetup(d,spec);assert.equal(setup.holes,1);assert.ok(setup.warnings[0].includes('ajour'));
 const prepared=prepareBendGeometry(d,spec),positions=prepared.flatPositions;let area=0;
 for(const group of prepared.geometry.groups.filter(g=>g.materialIndex===0))for(let i=group.start;i<group.start+group.count;i+=3){
  const vertices=[0,1,2].map(j=>new THREE.Vector3(...positions.slice((i+j)*3,(i+j)*3+3)));
  const [a,b,c]=vertices;if(a.z<0)continue;
  area+=new THREE.Vector3().subVectors(b,a).cross(new THREE.Vector3().subVectors(c,a)).length()/2;
  const center=a.clone().add(b).add(c).multiplyScalar(1/3);assert.ok(!(center.x>-15&&center.x<15&&center.y>-30&&center.y<30));
 }
 near(area,200*300-30*60,.1);prepared.geometry.dispose();
});
test('matrix of axes, thicknesses, radii, angles and stages produces finite geometry without changing input',()=>{
 let cases=0;
 for(const thickness of [.5,3,10])for(const axis of ['vertical','horizontal'])for(const angleDeg of [-150,-90,-30,0,30,90,150])for(const factor of [.1,2,5])for(const hole of [null,[[85,135],[115,135],[115,165],[85,165]],[[1,1],[10,1],[10,10],[1,10]]]){
  const d=panel(thickness),spec={axis,positionMm:axis==='vertical'?100:150,angleDeg,radiusMm:thickness*factor};
  if(hole)d.polygons[0].holes=[hole];const input=JSON.stringify(d);
  const setup=bendSetup(d,spec);if(!setup.valid){assert.throws(()=>prepareBendGeometry(d,spec));continue;}
  const prepared=prepareBendGeometry(d,spec),envelope=bendEnvelope(d,spec);
  for(const stage of [0,.5,1,1.5,2,2.5,3]){
   deformBendGeometry(prepared,bendProgress(stage));const points=prepared.geometry.getAttribute('position');assert.ok(Array.from(points.array).every(Number.isFinite));
   for(let i=0;i<points.count;i++)assert.ok(envelope.containsPoint(new THREE.Vector3().fromBufferAttribute(points,i)));
   cases++;
  }
  assert.equal(JSON.stringify(d),input);prepared.geometry.dispose();
 }
 assert.ok(cases>=2500,`${cases} cases`);
});
test('valid bends near both stock edges stay in frame for intermediate angles',()=>{
 const d=panel();
 for(const axis of ['vertical','horizontal'])for(const angleDeg of [-150,150]){
  const spec={...defaultBend(d),axis,angleDeg,positionMm:axis==='vertical'?100:150},setup=bendSetup(d,spec);
  for(const positionMm of [setup.length/2+1e-5,setup.extent-setup.length/2-1e-5]){
   const bend={...spec,positionMm};assert.equal(bendSetup(d,bend).valid,true);
   const prepared=prepareBendGeometry(d,bend),envelope=bendEnvelope(d,bend);
   for(const progress of [.01,.19,.37,.61,.83,1]){
    deformBendGeometry(prepared,progress);const points=prepared.geometry.getAttribute('position');
    for(let i=0;i<points.count;i++)assert.ok(envelope.containsPoint(new THREE.Vector3().fromBufferAttribute(points,i)));
   }
   prepared.geometry.dispose();
  }
 }
});
