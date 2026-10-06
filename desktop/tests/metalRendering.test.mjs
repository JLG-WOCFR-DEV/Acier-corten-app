import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {materialPresets,defaultAppearance,parseAppearance,serializeAppearance,appearanceCaption} from '../src/materialAppearance.ts';
import {createMetalMaterials,physicalUVs,surfaceSample,createPresentation} from '../src/metalRendering.ts';
import {solidGeometry,resultGeometry} from '../src/plateGeometry.ts';

const base={kind:'geometry',width_mm:200,height_mm:300,thickness_mm:3,mass_kg:1,weight_N:9.8,polygons:[{outer:[[0,0],[200,0],[200,300],[0,300]],holes:[[[20,20],[180,20],[180,280],[20,280]]]}]};

test('appearance preferences never contain physical project settings',()=>{
 assert.deepEqual(parseAppearance(serializeAppearance({...defaultAppearance,preset:'inox-brushed',grain:'horizontal',scene:'garden',density:8000})),{preset:'inox-brushed',grain:'horizontal',scene:'garden'});
 for(const raw of [null,'{',JSON.stringify({schema_version:2,preset:'inox-brushed'}),JSON.stringify({schema_version:1,preset:'unknown',grain:'vertical',scene:'studio'})])assert.deepEqual(parseAppearance(raw),defaultAppearance);
 assert.match(appearanceCaption({...defaultAppearance,preset:'inox-brushed'}),/grain vertical/);
});
test('color, roughness and normal textures have correct color spaces and preserve geometry',()=>{
 const source=JSON.stringify(base),g=solidGeometry(base),positions=Array.from(g.getAttribute('position').array);
 for(const preset of materialPresets){
  const set=createMetalMaterials({...defaultAppearance,preset:preset.id},new THREE.Plane(),8,16);
  assert.equal(set.maps.color.colorSpace,THREE.SRGBColorSpace);assert.equal(set.maps.normal.colorSpace,THREE.NoColorSpace);assert.equal(set.maps.roughness.colorSpace,THREE.NoColorSpace);
  assert.equal(set.face.displacementMap,null);assert.equal(set.edge.displacementMap,null);
  assert.equal(set.face.normalMap,set.maps.normal);assert.equal(set.face.roughnessMap,set.maps.roughness);
  physicalUVs(g,set.tileMm);assert.deepEqual(Array.from(g.getAttribute('position').array),positions);
  assert.ok(Array.from(g.getAttribute('uv').array).every(Number.isFinite));set.dispose();
  const tangents=g.getAttribute('tangent'),normals=g.getAttribute('normal');
  for(let i=0;i<tangents.count;i++){
   const t=new THREE.Vector3().fromBufferAttribute(tangents,i),n=new THREE.Vector3().fromBufferAttribute(normals,i);
   assert.ok(Math.abs(t.length()-1)<1e-6);assert.ok(Math.abs(t.dot(n))<1e-6);assert.ok(Math.abs(tangents.getW(i))===1);
  }
 }
 assert.equal(JSON.stringify(base),source);g.dispose();
});
test('texture coordinates use millimetres and do not stretch to the panel dimensions',()=>{
 const first=new THREE.PlaneGeometry(100,100),second=new THREE.PlaneGeometry(200,100);
 physicalUVs(first,50);physicalUVs(second,50);
 const a=first.getAttribute('uv'),b=second.getAttribute('uv');
 assert.equal(Math.abs(a.getX(1)-a.getX(0)),2);assert.equal(Math.abs(b.getX(1)-b.getX(0)),4);
 assert.equal(Math.abs(a.getY(2)-a.getY(0)),Math.abs(b.getY(2)-b.getY(0)));
 assert.throws(()=>physicalUVs(first,0));first.dispose();second.dispose();
});
test('amplification does not slide textures on result faces or change stress colors',()=>{
 const data={...base,kind:'result',positions_mm:[[0,0,0],[200,0,0],[0,300,0]],triangles:[[0,1,2]],displacements_mm:[[0,0,0],[5,0,3],[0,8,2]],stress:{location:'element_envelope',element_MPa:[7],max_MPa:7}};
 const before=resultGeometry(data),after=resultGeometry(data,100);
 const colors=Array.from(after.faces.getAttribute('color').array),stress=Array.from(after.faces.getAttribute('stress').array);
 physicalUVs(before.faces,100);physicalUVs(after.faces,100);
 assert.deepEqual(before.faces.getAttribute('uv').array,after.faces.getAttribute('uv').array);
 assert.deepEqual(Array.from(after.faces.getAttribute('color').array),colors);assert.deepEqual(Array.from(after.faces.getAttribute('stress').array),stress);
 for(const result of [before,after]){result.faces.dispose();result.walls.dispose();}
});
test('procedural maps are deterministic, periodic, and show directional brushing',()=>{
 for(const preset of materialPresets){
  for(const grain of ['vertical','horizontal']){
   const sample=surfaceSample(preset.id,.27,.39,grain);
   assert.deepEqual(sample,surfaceSample(preset.id,.27,.39,grain));
   const wrapped=surfaceSample(preset.id,1.27,1.39,grain);
   for(const key of ['color','roughness','height'])assert.ok(Math.abs(sample[key]-wrapped[key])<1e-9);
   assert.ok(sample.roughness>=0&&sample.roughness<=1);
  }
 }
 assert.notEqual(surfaceSample('inox-brushed',.1,.3,'vertical').height,surfaceSample('inox-brushed',.1,.3,'horizontal').height);
 const a=createMetalMaterials({...defaultAppearance,preset:'inox-brushed',grain:'vertical'},new THREE.Plane(),1,16),b=createMetalMaterials({...defaultAppearance,preset:'inox-brushed',grain:'horizontal'},new THREE.Plane(),1,16);
 assert.equal(a.face.anisotropyRotation,Math.PI/2);assert.equal(b.face.anisotropyRotation,0);assert.ok(a.face.anisotropy>0);
 a.dispose();b.dispose();
});
test('presentation is separate from the physical panel and all resources are released',()=>{
 const scene=new THREE.Scene();
 for(const garden of [false,true]){
  const presentation=createPresentation(scene,200,300,3,garden);
  assert.equal(presentation.group.userData.role,'presentation');assert.ok(scene.children.includes(presentation.group));
  let released=0,resources=0;presentation.group.traverse(mesh=>{if(mesh instanceof THREE.Mesh){resources+=2;mesh.geometry.addEventListener('dispose',()=>released++);mesh.material.addEventListener('dispose',()=>released++);}});
  presentation.dispose();assert.equal(released,resources);assert.equal(scene.children.length,0);
 }
 const set=createMetalMaterials(defaultAppearance,new THREE.Plane(),1,16);let released=0;
 for(const resource of [set.face,set.edge,...Object.values(set.maps)])resource.addEventListener('dispose',()=>released++);
 set.dispose();assert.equal(released,5);
});
