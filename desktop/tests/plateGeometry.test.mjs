import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {BufferGeometry} from 'three';
import {solidGeometry,resultGeometry,deformationInfluences,ratioColor,stressColor,solidKey,cachedSolidGeometry} from '../src/plateGeometry.ts';
import {createFieldMaterial,fieldSettings} from '../src/view3d/fieldMaterial.ts';
import {inspectionRecord} from '../src/inspection.ts';

const base={kind:'geometry',width_mm:10,height_mm:20,thickness_mm:2,mass_kg:.003,weight_N:.029,
 polygons:[{outer:[[0,0],[10,0],[10,20],[0,20]],holes:[[[4,5],[6,5],[6,15],[4,15]]]}]};

test('cache distinguishes sub-hundredth-millimetre contour changes and exact physical inputs',()=>{
 const changed=structuredClone(base);changed.polygons[0].outer[1][0]=9.996;
 assert.notEqual(solidKey(base),solidKey(changed));
 for(const update of [{width_mm:10.0001},{height_mm:20.0001},{thickness_mm:2.0001},
   {polygons:[{...base.polygons[0],holes:[]}]}])assert.notEqual(solidKey(base),solidKey({...base,...update}));
 const first=cachedSolidGeometry(base),next=cachedSolidGeometry(changed),fresh=solidGeometry(changed);
 assert.deepEqual(next.getAttribute('position').array,fresh.getAttribute('position').array);
 assert.notDeepEqual(first.getAttribute('position').array,next.getAttribute('position').array);
 first.getAttribute('position').array.fill(0);first.dispose();
 const untouched=cachedSolidGeometry(base),expected=solidGeometry(base);
 assert.deepEqual(untouched.getAttribute('position').array,expected.getAttribute('position').array);
 for(const g of [next,fresh,untouched,expected])g.dispose();
});

test('bounded cache disposes evicted originals and keeps independent caller copies',()=>{
 const original=BufferGeometry.prototype.dispose,disposed=[],copies=[];
 BufferGeometry.prototype.dispose=function(){disposed.push(this);return original.call(this);};
 try {
   for(let i=0;i<5;i++)copies.push(cachedSolidGeometry({...base,thickness_mm:100+i}));
   assert.ok(disposed.length>=2);
   assert.ok(disposed.every(g=>!copies.includes(g)));
   copies.forEach((g,i)=>{g.computeBoundingBox();assert.equal(g.boundingBox.max.z-g.boundingBox.min.z,100+i);});
 } finally {BufferGeometry.prototype.dispose=original;copies.forEach(g=>g.dispose());}
});

test('extrusion preserves the hole, physical thickness and volume',()=>{
 const g=solidGeometry(base),p=g.getAttribute('position');g.computeBoundingBox();
 assert.equal(g.boundingBox.max.z-g.boundingBox.min.z,2);
 let topArea=0,volume=0;
 for(let i=0;i<p.count;i+=3){
  const a=[p.getX(i),p.getY(i),p.getZ(i)],b=[p.getX(i+1),p.getY(i+1),p.getZ(i+1)],c=[p.getX(i+2),p.getY(i+2),p.getZ(i+2)];
  volume+=(a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6;
  if(a[2]===1&&b[2]===1&&c[2]===1)topArea+=Math.abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2;
 }
 assert.equal(topArea,180);assert.ok(Math.abs(volume-360)<1e-8);g.dispose();
});

const result={...base,kind:'result',positions_mm:[[0,0,0],[10,0,0],[0,20,0],[10,20,0]],triangles:[[0,1,2],[2,1,3]],
 displacements_mm:[[0,0,0],[0,0,.1],[0,0,.1],[0,0,.2]],
 stress:{location:'element_envelope',element_MPa:[2,9],max_MPa:9}};

test('element envelopes stay discontinuous and no wall is added on interior edges',()=>{
 const {faces,walls}=resultGeometry(result);
 assert.deepEqual(Array.from(faces.getAttribute('stress').array),[...Array(6).fill(2),...Array(6).fill(9)]);
 assert.equal(walls.getAttribute('position').count,4*6); // Only four perimeter edges, not shared diagonal.
 assert.equal(faces.getAttribute('position').getZ(0),1);assert.equal(faces.getAttribute('position').getZ(3),-1);
 faces.dispose();walls.dispose();
});

test('deformation changes coordinates only, preserving stress and actual thickness',()=>{
 const a=resultGeometry(result),b=resultGeometry(result,100);
 assert.deepEqual(a.faces.getAttribute('stress').array,b.faces.getAttribute('stress').array);
 assert.equal(b.faces.getAttribute('position').getZ(1),11);
 assert.equal(b.faces.getAttribute('position').getZ(1)-b.faces.getAttribute('position').getZ(4),2);
 for(const o of [a,b]){o.faces.dispose();o.walls.dispose();}
});

test('distinct DKT faces are retained and zero stress has a finite color',()=>{
 const data={...result,stress:{location:'node_faces',top_MPa:[1,2,3,4],bottom_MPa:[5,6,7,8],max_MPa:8}};
 const {faces,walls}=resultGeometry(data);
 assert.deepEqual(Array.from(faces.getAttribute('stress').array).slice(0,6),[1,2,3,7,6,5]);
 assert.ok(stressColor(0,0).toArray().every(Number.isFinite));faces.dispose();walls.dispose();
});

test('yield ratio settings need a supplied strength and ratio; the faces carry stress, not colours',()=>{
 const data={...result,model_assessment:{yield:{strength_MPa:4,ratio:9/4}}};
 const {faces,walls}=resultGeometry(data);
 assert.equal(faces.hasAttribute('color'),false);
 assert.deepEqual(fieldSettings(data,'yield'),{ratio:true,deflection:false,maximum:9,yield:4});
 assert.equal(fieldSettings(data,'stress').ratio,false);
 data.model_assessment.yield.ratio=null;
 assert.equal(fieldSettings(data,'yield').ratio,false);
 assert.deepEqual(ratioColor(3).toArray(),ratioColor(2).toArray());
 faces.dispose();walls.dispose();
});

test('a shared colour scale is a uniform, including a zero maximum',()=>{
 assert.equal(fieldSettings(result,'stress').maximum,9);
 assert.equal(fieldSettings(result,'stress',100).maximum,100);
 assert.equal(fieldSettings(result,'stress',0).maximum,0);
 const field=createFieldMaterial(new THREE.Plane());
 field.apply(fieldSettings(result,'stress',100));
 assert.equal(field.uniforms.fieldMaximum.value,100);
 assert.equal(field.uniforms.fieldRatioMode.value,false);
 // The colour comes from the stress attribute: the colour chunk must still exist to be replaced.
 const shader={uniforms:{},vertexShader:THREE.ShaderLib.basic.vertexShader,fragmentShader:THREE.ShaderLib.basic.fragmentShader};
 field.material.onBeforeCompile(shader);
 assert.ok(shader.vertexShader.includes('fieldColor(fieldDeflectionMode ? abs(displacement.z) : stress)'));
 assert.doesNotMatch(shader.vertexShader,/#include <color_vertex>/);
 assert.equal(shader.uniforms.fieldMaximum,field.uniforms.fieldMaximum);
 field.material.dispose();
});

test('the GPU amplification reproduces the rebuilt geometry, positions and face normals',()=>{
 const rest=resultGeometry(result),bent=resultGeometry(result,100),[t,t2]=deformationInfluences(100);
 assert.equal(t2,1e4);
 for(const name of ['faces','walls']){
  const base=rest[name].getAttribute('position'),move=rest[name].morphAttributes.position[0],want=bent[name].getAttribute('position');
  const n=rest[name].getAttribute('normal'),n1=rest[name].morphAttributes.normal[0],n2=rest[name].morphAttributes.normal[1];
  const reference=bent[name].clone();reference.computeVertexNormals();
  const expected=reference.getAttribute('normal');
  assert.equal(rest[name].morphTargetsRelative,true);
  for(let i=0;i<base.count;i++){
   for(let k=0;k<3;k++)assert.ok(Math.abs(base.getComponent(i,k)+t*move.getComponent(i,k)-want.getComponent(i,k))<1e-4);
   const v=[0,1,2].map(k=>n.getComponent(i,k)+t*n1.getComponent(i,k)+t2*n2.getComponent(i,k)),length=Math.hypot(...v);
   for(let k=0;k<3;k++)assert.ok(Math.abs(v[k]/length-expected.getComponent(i,k))<1e-5);
  }
  reference.dispose();
 }
 // A mesh's raycast follows the amplified plate.
 const mesh=new THREE.Mesh(rest.faces,new THREE.MeshBasicMaterial({side:THREE.DoubleSide}));
 mesh.morphTargetInfluences=deformationInfluences(100);
 const hit=new THREE.Raycaster(new THREE.Vector3(3,8,100),new THREE.Vector3(0,0,-1)).intersectObject(mesh)[0];
 assert.ok(hit.point.z>10);
 for(const o of [rest,bent]){o.faces.dispose();o.walls.dispose();}
});

test('re-rendering the same view reuses its ring key without serialising the contours again',()=>{
 const rings=Array.from({length:2000},(_,i)=>[[i,0],[i+.5,0],[i+.5,1],[i,1]]);
 const big={...base,width_mm:3000,polygons:[{outer:[[0,0],[3000,0],[3000,20],[0,20]],holes:rings}]};
 const first=solidKey(big);
 const original=JSON.stringify,lengths=[];
 JSON.stringify=function(...args){const text=original.apply(this,args);lengths.push(text.length);return text;};
 try{
  assert.equal(solidKey(big),first);
  assert.notEqual(solidKey({...big,thickness_mm:3}),first);
 }finally{JSON.stringify=original;}
 // Only the three physical scalars were serialised again, never the 2 000 rings.
 assert.equal(lengths.length,2);
 assert.ok(lengths.every(n=>n<40));
});

test('normal deflection uses the physical peak in mm even when a stress scale is given', () => {
 const settings = fieldSettings({peak_normal:{signed_mm:-0.062},stress:{max_MPa:9}}, 'deflection', 40);
 const map = createFieldMaterial(new THREE.Plane());
 map.apply(settings);
 assert.equal(map.uniforms.fieldDeflectionMode.value,true);
 assert.equal(map.uniforms.fieldMaximum.value,0.062);
 map.material.dispose();
});

test('paired flexion maps share a millimetre maximum independent of the MPa maximum', () => {
  const scene = {peak_normal:{signed_mm:-0.131}, stress:{max_MPa:11}};
  assert.equal(fieldSettings(scene, 'deflection', 25, 0.41).maximum, 0.41);
  assert.equal(fieldSettings(scene, 'stress', 25, 0.41).maximum, 25);
});

test('sqrt stress scale and capped saturation marker preserve physical peak and match midpoint ticks', () => {
  // sqrt(25 / 100) == 0.5 == 50 / 100
  assert.deepEqual(stressColor(25, 100, true).toArray(), stressColor(50, 100, false).toArray());
  const scene = {
    kind: 'result',
    panel: 1,
    width_mm: 400,
    height_mm: 400,
    thickness_mm: 3,
    mass_kg: 1.5,
    weight_N: 14.7,
    solver: 'calculix',
    current: true,
    stress: { max_MPa: 120 },
  };
  const settings = fieldSettings(scene, 'stress', 60, undefined, true);
  assert.equal(settings.sqrt, true);
  assert.equal(settings.maximum, 60);
  const map = createFieldMaterial(new THREE.Plane());
  map.apply(settings);
  assert.equal(map.uniforms.fieldSqrtScale.value, true);
  map.apply(fieldSettings(scene, 'deflection', 60, 0.5, true));
  assert.equal(map.uniforms.fieldSqrtScale.value, false);
  map.material.dispose();

  const record = inspectionRecord(scene, {
    projection: 'perspective',
    scale: 0,
    reference: false,
    clipAxis: 'z',
    clipPositionMm: 3,
    field: 'stress',
    shownMax: 60,
    physicalMax: 120,
    stressSqrt: true,
  });
  assert.equal(record.legend.title, 'von Mises · MPa (échelle √)');
  // Midpoint of sqrt scale [0, 60] is 60 / 4 = 15, top tick carries '+' because physicalMax 120 > 60.
  assert.equal(record.legend.labels[0], '0');
  assert.match(record.legend.labels[1], /^15/);
  assert.match(record.legend.labels[2], /^60.*\+$/);
  assert.ok(record.lines.some((line) => line.includes('(racine carrée √)') && line.includes('60') && line.includes('120')));
});
