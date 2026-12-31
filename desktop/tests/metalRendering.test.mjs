import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {materialPresets,materialFamilies,familyPresets,defaultAppearance,parseAppearance,serializeAppearance,appearanceCaption,cortenExposures,presetForGrade,projectAppearance,presetCaption,materialPreset,zincDulling} from '../src/materialAppearance.ts';
import {readdirSync,readFileSync} from 'node:fs';
import {dataTexture,releasePixels} from '../src/view3d/procedural.ts';
import {createMetalMaterials,physicalUVs,surfaceSample,edgeSample,EDGE_TILE_MM} from '../src/metalRendering.ts';
import {createPresentation,scaleReferenceBounds,gardenBounds,HUMAN_HEIGHT_MM} from '../src/view3d/presentation.ts';
import {solidGeometry,resultGeometry} from '../src/plateGeometry.ts';

const base={kind:'geometry',width_mm:200,height_mm:300,thickness_mm:3,mass_kg:1,weight_N:9.8,polygons:[{outer:[[0,0],[200,0],[200,300],[0,300]],holes:[[[20,20],[180,20],[180,280],[20,280]]]}]};

test('appearance preferences never contain physical project settings',()=>{
 assert.deepEqual(parseAppearance(serializeAppearance({...defaultAppearance,preset:'inox-brushed',grain:'horizontal',scene:'garden',density:8000})),{preset:'inox-brushed',followProject:true,grain:'horizontal',scene:'garden',exposure:'1y'});
 for(const raw of [null,'{',JSON.stringify({schema_version:2,preset:'inox-brushed'}),JSON.stringify({schema_version:4,preset:'corten',followProject:true,grain:'vertical',scene:'studio',exposure:'3m'}),JSON.stringify({schema_version:3,preset:'corten',grain:'vertical',scene:'studio',exposure:'3m'}),JSON.stringify({schema_version:2,preset:'corten',grain:'vertical',scene:'studio',exposure:'10y'}),JSON.stringify({schema_version:1,preset:'unknown',grain:'vertical',scene:'studio'})])assert.deepEqual(parseAppearance(raw),defaultAppearance);
 assert.equal(JSON.parse(serializeAppearance({...defaultAppearance,exposure:'3m'})).schema_version,3);
 assert.match(appearanceCaption({...defaultAppearance,preset:'inox-brushed'}),/grain vertical · chants coupe laser azote/);
 assert.match(appearanceCaption({...defaultAppearance,exposure:'3m'}),/^Aspect indicatif · Corten · 3 mois d’exposition · chants coupe laser oxygène/);
 assert.match(appearanceCaption({...defaultAppearance,exposure:'delivery'}),/^Aspect indicatif · Corten · livraison, calamine/);
 assert.match(appearanceCaption({...defaultAppearance,preset:'paint-anthracite'}),/chants revêtus/);
});
test('version 1 Corten finishes migrate to the nearest exposure stage',()=>{
 const v1=(preset,extra={})=>JSON.stringify({schema_version:1,preset,grain:'horizontal',scene:'garden',...extra});
 assert.deepEqual(parseAppearance(v1('corten-raw')),{preset:'corten',followProject:true,grain:'horizontal',scene:'garden',exposure:'delivery'});
 assert.equal(parseAppearance(v1('corten-young')).exposure,'1m');
 assert.equal(parseAppearance(v1('corten-aged')).exposure,'1y');
 // A version 1 file never carried an exposure: a stray field is ignored.
 assert.deepEqual(parseAppearance(v1('steel-zinc',{exposure:'3y'})),{preset:'steel-zinc',followProject:false,grain:'horizontal',scene:'garden',exposure:'1y'});
 assert.equal(JSON.parse(serializeAppearance(parseAppearance(v1('corten-young')))).preset,'corten');
});
test('every material offers its finishes and only the project grade proposes one',()=>{
 for(const family of materialFamilies)assert.ok(familyPresets(family.id).length>=1,family.id);
 assert.equal(new Set(materialPresets.map(p=>p.id)).size,materialPresets.length);
 assert.equal(materialPresets.filter(p=>!materialFamilies.some(f=>f.id===p.family)).length,0);
 for(const grade of ['S355J2W','S355J2WP','S235J2W'])assert.equal(presetForGrade(grade),'corten');
 for(const grade of ['S235JR','S355JR'])assert.equal(presetForGrade(grade),'steel-raw');
 for(const grade of ['X5CrNi18-10','',null,undefined])assert.equal(presetForGrade(grade),null);
 assert.equal(projectAppearance(defaultAppearance,'S235JR').preset,'steel-raw');
 assert.equal(projectAppearance(defaultAppearance,'X5CrNi18-10'),defaultAppearance);
 const chosen={...defaultAppearance,preset:'inox-brushed',followProject:false};
 assert.equal(projectAppearance(chosen,'S235JR'),chosen);
 // The grade never overwrites what is stored.
 assert.deepEqual(JSON.parse(serializeAppearance(defaultAppearance)).preset,'corten');
});
test('captions name the material and the finish; zinc exposes like Corten',()=>{
 assert.equal(presetCaption(materialPreset('anodised-bronze')),'Aluminium AG3 / AG4 · Anodisé bronze');
 assert.match(appearanceCaption({...defaultAppearance,preset:'paint-9010-fine'}),/^Aspect indicatif · Thermolaquage · RAL 9010 blanc pur · fine texture · chants revêtus/);
 assert.match(appearanceCaption({...defaultAppearance,preset:'inox-2b'}),/^Aspect indicatif · Inox 304L \/ 316L · 2B laminé à froid · chants coupe laser azote/);
 assert.match(appearanceCaption({...defaultAppearance,preset:'steel-zinc',exposure:'delivery'}),/^Aspect indicatif · Acier galvanisé · neuf/);
 assert.match(appearanceCaption({...defaultAppearance,preset:'steel-zinc',exposure:'3m'}),/^Aspect indicatif · Acier galvanisé · 3 mois d’exposition/);
 assert.equal(zincDulling('delivery'),0);
 const dulling=cortenExposures.map(s=>zincDulling(s.id));
 assert.deepEqual(dulling,[...dulling].sort((a,b)=>a-b));assert.equal(dulling.at(-1),1);
});
test('color, roughness and normal textures have correct color spaces and preserve geometry',()=>{
 const source=JSON.stringify(base),g=solidGeometry(base),positions=Array.from(g.getAttribute('position').array);
 for(const preset of materialPresets){
  const set=createMetalMaterials({...defaultAppearance,preset:preset.id},new THREE.Plane(),8,16);
  assert.equal(set.maps.color.colorSpace,THREE.SRGBColorSpace);assert.equal(set.maps.normal.colorSpace,THREE.NoColorSpace);assert.equal(set.maps.orm.colorSpace,THREE.NoColorSpace);
  assert.equal(set.maps.edgeColor.colorSpace,THREE.SRGBColorSpace);assert.equal(set.maps.edgeOrm.colorSpace,THREE.NoColorSpace);
  assert.equal(set.face.displacementMap,null);assert.equal(set.edge.displacementMap,null);
  assert.equal(set.face.normalMap,set.maps.normal);assert.equal(set.face.roughnessMap,set.maps.orm);assert.equal(set.face.metalnessMap,set.maps.orm);assert.equal(set.face.metalness,1);
  assert.equal(set.edge.map,set.maps.edgeColor);assert.equal(set.edge.roughnessMap,set.maps.edgeOrm);assert.equal(set.edge.metalnessMap,set.maps.edgeOrm);
  assert.equal(set.maps.edgeColor.repeat.x,preset.tileMm/EDGE_TILE_MM);assert.equal(set.maps.edgeOrm.repeat.y,preset.tileMm/EDGE_TILE_MM);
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
 physicalUVs(before.faces,100);physicalUVs(after.faces,100);
 assert.deepEqual(before.faces.getAttribute('uv').array,after.faces.getAttribute('uv').array);
 assert.deepEqual(before.faces.getAttribute('stress').array,after.faces.getAttribute('stress').array);
 for(const result of [before,after]){result.faces.dispose();result.walls.dispose();}
});
test('procedural maps are deterministic, periodic, and show directional brushing',()=>{
 for(const preset of materialPresets){
  for(const grain of ['vertical','horizontal']){
   const sample=surfaceSample(preset.id,.27,.39,grain);
   assert.deepEqual(sample,surfaceSample(preset.id,.27,.39,grain));
   const wrapped=surfaceSample(preset.id,1.27,1.39,grain);
   for(const key of ['roughness','metalness','height'])assert.ok(Math.abs(sample[key]-wrapped[key])<1e-9);
   sample.rgb.forEach((c,i)=>assert.ok(Math.abs(c-wrapped.rgb[i])<1e-9));
   assert.ok(sample.roughness>=0&&sample.roughness<=1&&sample.metalness>=0&&sample.metalness<=1);
  }
 }
 assert.notEqual(surfaceSample('inox-brushed',.1,.3,'vertical').height,surfaceSample('inox-brushed',.1,.3,'horizontal').height);
 const a=createMetalMaterials({...defaultAppearance,preset:'inox-brushed',grain:'vertical'},new THREE.Plane(),1,16),b=createMetalMaterials({...defaultAppearance,preset:'inox-brushed',grain:'horizontal'},new THREE.Plane(),1,16);
 assert.equal(a.face.anisotropyRotation,Math.PI/2);assert.equal(b.face.anisotropyRotation,0);assert.ok(a.face.anisotropy>0);
 a.dispose();b.dispose();
});
test('presentation is separate from the physical panel and all resources are released',()=>{
 const scene=new THREE.Scene();
 for(const [setting,w,h] of [['studio',200,300],['raking',200,300],['garden',200,300],['garden',600,900]]){
  const presentation=createPresentation(scene,w,h,3,setting);
  assert.equal(presentation.group.userData.role,'presentation');assert.ok(scene.children.includes(presentation.group));
  let released=0,resources=0;presentation.group.traverse(mesh=>{if(mesh instanceof THREE.Mesh){resources+=2;mesh.geometry.addEventListener('dispose',()=>released++);mesh.material.addEventListener('dispose',()=>released++);}});
  presentation.dispose();assert.equal(released,resources);assert.equal(scene.children.length,0);
 }
 const set=createMetalMaterials(defaultAppearance,new THREE.Plane(),1,16);let released=0;
 for(const resource of [set.face,set.edge,...Object.values(set.maps)])resource.addEventListener('dispose',()=>released++);
 set.dispose();assert.equal(released,7);
});
const average=(fn,n=64)=>{const sum={rust:0,metalness:0,luminance:0,roughness:0};for(let y=0;y<n;y++)for(let x=0;x<n;x++){const s=fn(x/n,y/n);sum.rust+=s.rust;sum.metalness+=s.metalness;sum.roughness+=s.roughness;sum.luminance+=s.rgb[0]*.2126+s.rgb[1]*.7152+s.rgb[2]*.0722;}for(const k in sum)sum[k]/=n*n;return sum;};
test('Corten exposure turns metallic mill scale into dielectric rust, stage by stage',()=>{
 const stages=cortenExposures.map(stage=>({...stage,face:average((u,v)=>surfaceSample('corten',u,v,'vertical',stage.id))}));
 assert.equal(stages[0].face.rust,0);assert.ok(Math.abs(stages[0].face.metalness-.7)<1e-9);
 for(const stage of stages.filter(s=>s.rust>0&&s.rust<1))assert.ok(Math.abs(stage.face.rust-stage.rust)<.06,`${stage.id} : ${stage.face.rust}`);
 for(const stage of stages.filter(s=>s.rust>=1))assert.equal(stage.face.rust,1);
 for(let i=1;i<stages.length;i++){
  assert.ok(stages[i].face.rust>=stages[i-1].face.rust);
  assert.ok(stages[i].face.metalness<=stages[i-1].face.metalness+1e-9);
 }
 assert.ok(stages.at(-1).face.metalness<.05);
 // Fresh rust is lighter than mill scale; from one month on the patina darkens.
 const fromMonth=stages.slice(stages.findIndex(s=>s.id==='1m'));
 for(let i=1;i<fromMonth.length;i++)assert.ok(fromMonth[i].face.luminance<fromMonth[i-1].face.luminance,fromMonth[i].id);
 // The stabilised patina is redder than blue: a rust tone, not a grey.
 const old=surfaceSample('corten',.3,.6,'vertical','3y').rgb;assert.ok(old[0]>old[2]*1.3);
});
test('Corten maps mix metal and rust on the same face at intermediate stages',()=>{
 const set=createMetalMaterials({...defaultAppearance,exposure:'2w'},new THREE.Plane(),1,64),orm=set.maps.orm.image.data;
 const metals=new Set();for(let i=0;i<orm.length;i+=4)metals.add(orm[i+2]>128?'metal':orm[i+2]<20?'oxide':'blend');
 assert.ok(metals.has('metal')&&metals.has('oxide'));set.dispose();
 const fresh=createMetalMaterials({...defaultAppearance,exposure:'delivery'},new THREE.Plane(),1,16),aged=createMetalMaterials({...defaultAppearance,exposure:'3y'},new THREE.Plane(),1,16);
 assert.notDeepEqual(Array.from(fresh.maps.color.image.data),Array.from(aged.maps.color.image.data));
 for(let i=0;i<aged.maps.orm.image.data.length;i+=4)assert.ok(aged.maps.orm.image.data[i+2]<20);
 fresh.dispose();aged.dispose();
});
test('edges follow the laser cutting process and Corten edges rust with the face',()=>{
 const edge=(id,exposure='1y')=>average((u,v)=>edgeSample(id,u,v,exposure));
 for(const id of ['inox-brushed','inox-polished','aluminium-satin'])assert.equal(edge(id).metalness,1);
 for(const id of ['steel-raw','steel-zinc'])assert.ok(Math.abs(edge(id).metalness-.55)<1e-9);
 const zinc=edge('steel-zinc'),zincFace=average((u,v)=>surfaceSample('steel-zinc',u,v));
 assert.ok(zinc.luminance<zincFace.luminance*.5,'oxygen cut edges of galvanised steel lose their zinc');
 assert.equal(edge('paint-anthracite').metalness,0);
 const bright=edge('inox-brushed'),oxide=edge('steel-raw');assert.ok(bright.luminance>oxide.luminance*3);
 assert.equal(edge('corten','delivery').rust,0);assert.equal(edge('corten','1y').rust,1);
 assert.ok(edge('corten','2w').rust>average((u,v)=>surfaceSample('corten',u,v,'vertical','2w')).rust,'edges rust ahead of the face');
 for(const exposure of ['2w','3y'])assert.equal(edge('steel-raw',exposure).rust,0);
 // Striations cross the thickness: constant through it (v), varying along the cut (u).
 const a=edgeSample('steel-raw',.31,.1).rgb,b=edgeSample('steel-raw',.31,.8).rgb,c=edgeSample('steel-raw',.36,.1).rgb;
 assert.deepEqual(a,b);assert.notDeepEqual(a,c);
});
test('result walls receive cut coordinates so their striation maps resolve',()=>{
 const data={...base,kind:'result',positions_mm:[[0,0,0],[200,0,0],[0,300,0]],triangles:[[0,1,2]],displacements_mm:[[0,0,0],[0,0,0],[0,0,0]],stress:{location:'element_envelope',element_MPa:[7],max_MPa:7}};
 const built=resultGeometry(data);physicalUVs(built.walls,240);
 const uv=built.walls.getAttribute('uv');assert.equal(uv.count,built.walls.getAttribute('position').count);assert.ok(Array.from(uv.array).every(Number.isFinite));
 built.faces.dispose();built.walls.dispose();
});

test('the garden puts a 1.75 m person and two posts beside a panel, and a small part on a plinth',async t=>{
 // No photographed place, person or concrete here: the plain ones take their place.
 t.mock.method(console,'warn',()=>{});
 const shown=async(w,h)=>{
  const scene=new THREE.Scene(),p=createPresentation(scene,w,h,3,'garden');await new Promise(done=>setTimeout(done,20));p.group.updateMatrixWorld(true);
  const box=role=>{const all=p.group.children.filter(m=>m.userData.role===role),b=new THREE.Box3();all.forEach(m=>b.expandByObject(m));return {count:all.length,...b};};
  const found={post:box('support'),person:box('target'),plinth:box('plinth'),ground:box('ground')};p.dispose();assert.equal(scene.children.length,0);return found;
 };
 const small=await shown(80,80);assert.deepEqual([small.post.count,small.person.count,small.plinth.count],[0,0,1]);assert.equal(scaleReferenceBounds(80,80,3),null);
 assert.ok(Math.abs(small.plinth.max.y-(-40-0.1))<.01,'the part stands on the plinth');
 assert.ok(Math.abs(small.plinth.min.y-small.ground.max.y)<.01&&Math.abs(small.plinth.max.y-small.plinth.min.y-1000)<.01,'which stands 1 m above the ground');
 const panel=await shown(600,900);assert.deepEqual([panel.post.count,panel.person.count,panel.plinth.count],[2,1,0]);
 assert.ok(Math.abs(panel.person.min.y-(-450-0.1))<1,'standing on the ground');
 assert.ok(Math.abs(panel.person.max.y-(-450-0.1+HUMAN_HEIGHT_MM))<1,'1.75 m tall');
 const framed=scaleReferenceBounds(600,900,3);assert.ok(framed.min[0]<=panel.person.min.x&&framed.max[0]>=panel.post.max.x&&framed.max[1]>=panel.person.max.y-1&&framed.min[2]<=panel.person.min.z);
});

test('the camera frames the garden references with a margin, and the plate alone elsewhere',()=>{
 const plate={min:[-300,-450,-1.5],max:[300,450,1.5]},size={width_mm:600,height_mm:900,thickness_mm:3};
 assert.equal(gardenBounds(plate,size,false),plate);
 assert.equal(gardenBounds({min:[-40,-40,-1.5],max:[40,40,1.5]},{width_mm:80,height_mm:80,thickness_mm:3},true).max[0],40);
 const framed=gardenBounds(plate,size,true),refs=scaleReferenceBounds(600,900,3);
 for(let i=0;i<3;i++){assert.ok(framed.min[i]<Math.min(plate.min[i],refs.min[i]));assert.ok(framed.max[i]>Math.max(plate.max[i],refs.max[i]));}
});
test('changing finish reuses the compiled program and the procedural maps already computed',()=>{
 const make=preset=>createMetalMaterials({...defaultAppearance,preset},new THREE.Plane(),1,16);
 const corten=make('corten'),zinc=make('steel-zinc'),again=make('corten');
 // One shader program for every finish: its amounts are uniforms of each material.
 assert.equal(corten.face.customProgramCacheKey(),zinc.face.customProgramCacheKey());
 const uniforms=material=>{const shader={uniforms:{},fragmentShader:'#include <common>\n#include <map_fragment>'};material.onBeforeCompile(shader);return shader.uniforms;};
 assert.notEqual(uniforms(corten.face).macroAmount.value,uniforms(zinc.face).macroAmount.value);
 assert.notEqual(uniforms(corten.face).macroTile.value,uniforms(zinc.face).macroTile.value);
 // Coming back to Corten reuses its computed maps, in new textures that can be released on their own.
 assert.equal(again.maps.color.image.data,corten.maps.color.image.data);
 assert.notEqual(again.maps.color,corten.maps.color);
 assert.notEqual(make('corten').maps.color.image.data,make('steel-raw').maps.color.image.data);
 corten.dispose();
 assert.equal(again.maps.color.image.data.length,16*16*4);
 for(const set of [zinc,again])set.dispose();
});
test('metal shader samples ORM once and lets light mode toggle noTile without recompiling',()=>{
 const standard=createMetalMaterials(defaultAppearance,new THREE.Plane(),1,16,undefined,true);
 const light=createMetalMaterials(defaultAppearance,new THREE.Plane(),1,16,undefined,false);
 assert.equal(standard.face.customProgramCacheKey(),light.face.customProgramCacheKey());
 const compile=material=>{
  const shader={
   uniforms:{},
   fragmentShader:[
    '#include <common>',
    '#include <map_fragment>',
    '#include <roughnessmap_fragment>',
    '#include <metalnessmap_fragment>',
    '#include <normal_fragment_maps>',
    '#include <lights_physical_fragment>',
   ].join('\n'),
  };
  material.onBeforeCompile(shader);
  return shader;
 };
 const stdShader=compile(standard.face);
 const lightShader=compile(light.face);
 assert.equal(stdShader.uniforms.noTileEnabled.value,1);
 assert.equal(lightShader.uniforms.noTileEnabled.value,0);
 standard.setNoTile(false);
 assert.equal(stdShader.uniforms.noTileEnabled.value,0);
 // ORM is sampled once in roughnessmap_fragment and reused for metalness and diffuse roughness.
 assert.match(stdShader.fragmentShader,/ormSample = noTile\( roughnessMap, vRoughnessMapUv \)/);
 assert.doesNotMatch(stdShader.fragmentShader,/noTile\(\s*metalnessMap/);
 assert.doesNotMatch(stdShader.fragmentShader,/noTile\(\s*diffuseRoughnessMap/);
 assert.match(stdShader.fragmentShader,/vec4 texelMetalness = ormSample;/);
 assert.match(stdShader.fragmentShader,/diffuseRoughnessFactor \*= ormSample\.r;/);
 standard.dispose();
 light.dispose();
});
test('presentation in light graphics mode keeps compact shadow maps',()=>{
 const scene=new THREE.Scene();
 const sun=new THREE.DirectionalLight('#ffffff',2);
 sun.shadow.mapSize.set(512,512);
 scene.add(sun);
 const p=createPresentation(scene,600,900,3,'studio',undefined,undefined,undefined,'leger');
 assert.equal(sun.shadow.mapSize.x,512);
 p.dispose();
 const pStd=createPresentation(scene,600,900,3,'studio',undefined,undefined,undefined,'standard');
 assert.equal(sun.shadow.mapSize.x,2048);
 pStd.dispose();
 sun.dispose();
});
test('changing the tile rewrites the coordinates in the buffers already on the graphics card',()=>{
 const geometry=new THREE.PlaneGeometry(100,100);physicalUVs(geometry,50);
 const uv=geometry.getAttribute('uv'),tangent=geometry.getAttribute('tangent'),version=uv.version;
 physicalUVs(geometry,25);
 // A replaced attribute would keep its GPU buffer until the view closes.
 assert.equal(geometry.getAttribute('uv'),uv);assert.equal(geometry.getAttribute('tangent'),tangent);assert.ok(uv.version>version);
 assert.equal(Math.abs(uv.getX(1)-uv.getX(0)),4);geometry.dispose();
});
test('released pixels leave the page at once and the texture keeps its size',()=>{
 const bytes=new Uint8Array(16*16*4),map=dataTexture(bytes,16);releasePixels(map);
 assert.equal(map.image.data,null);assert.equal(map.image.width,16);assert.equal(bytes.byteLength,typeof ArrayBuffer.prototype.transfer==='function'?0:1024);
 releasePixels(map);map.dispose();
});
test('every finish of a view shares one redraw callback, so none retains the previous one',()=>{
 const source=readFileSync(new URL('../src/view3d/sceneController.ts',import.meta.url),'utf8');
 assert.equal(source.match(/const redraw = /g).length,1);
 assert.doesNotMatch(source,/\(\) => state\??\.render\??\.?\(\),/);
});
test('the grain keeps its size in millimetres whatever the format',()=>{
 const uvAt=(w,h)=>{const g=physicalUVs(new THREE.PlaneGeometry(w,h),240),uv=g.getAttribute('uv'),span=[Math.abs(uv.getX(1)-uv.getX(0)),Math.abs(uv.getY(2)-uv.getY(0))];g.dispose();return span;};
 for(const [w,h] of [[200,300],[900,1800],[1500,3000]]){const [u,v]=uvAt(w,h);assert.ok(Math.abs(u*240-w)<1e-3&&Math.abs(v*240-h)<1e-3);}
});
test('the visual arris is shading only: placed by the thickness, off without it, no vertex moved',()=>{
 const set=createMetalMaterials(defaultAppearance,new THREE.Plane(),1,16);
 assert.equal(set.arris.value,0,'views that give no thickness draw none');
 set.arris.value=1.5;
 const shader={uniforms:{},vertexShader:'#include <begin_vertex>',fragmentShader:'#include <common>\n#include <normal_fragment_maps>'};
 set.edge.onBeforeCompile(shader);
 assert.equal(shader.uniforms.halfThickness,set.arris);
 assert.equal(shader.vertexShader,'#include <begin_vertex>');
 assert.match(shader.fragmentShader,/halfThickness \* 0\.3/);set.dispose();
});
test('the raking key lights the front face at a low angle and is undone with its set',()=>{
 const scene=new THREE.Scene(),key=new THREE.DirectionalLight('#ffffff',2.2);scene.add(key);
 const set=createPresentation(scene,600,900,3,'raking'),angle=Math.asin(key.userData.direction.z)*180/Math.PI;
 assert.ok(angle>5&&angle<20,String(angle));assert.ok(key.intensity>2.2);
 set.dispose();assert.equal(key.intensity,2.2);
});
test('the appearance and the sun stay in the 3D view: no service, project or export reads them',()=>{
 const root=new URL('../src/',import.meta.url),readers=[];
 for(const name of readdirSync(root,{recursive:true}).map(String).filter(name=>/\.tsx?$/.test(name)))
  if(/from '[^']*(materialAppearance|view3d\/sun|\.\/sun)(\.ts)?'/.test(readFileSync(new URL(name,root),'utf8')))readers.push(name);
 assert.deepEqual(readers.filter(name=>!name.startsWith('view3d/')).sort(),['Plate3D.tsx','WorkshopBending.tsx','metalRendering.ts']);
});
