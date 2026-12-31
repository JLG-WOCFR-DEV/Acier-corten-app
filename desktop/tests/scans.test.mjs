import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {cortenExposures,defaultAppearance,materialPreset,materialPresets} from '../src/materialAppearance.ts';
import {composeScanned,createScanComposer,createScanQueue,prepareLayer,scanLayersFor} from '../src/view3d/scans.ts';
import {rustClouds} from '../src/view3d/weathering.ts';
import {normaliseLuminance} from '../src/view3d/environments.ts';
import {createMetalMaterials} from '../src/metalRendering.ts';

// Synthetic scans: a flat colour, a varying height, flat normals; the brushed one has stripes along x.
const S=64;
function layer(rgb,roughness,metalness,stripes=false){
 const color=new Uint8Array(S*S*4),normal=new Uint8Array(S*S*4),data=new Uint8Array(32*32*4);
 for(let y=0;y<S;y++)for(let x=0;x<S;x++){const i=(y*S+x)*4,k=stripes?(y%4<2?0.8:1.2):1;color.set([rgb[0]*k,rgb[1]*k,rgb[2]*k,255],i);normal.set([stripes?160:128,128,255,255],i);}
 for(let y=0;y<32;y++)for(let x=0;x<32;x++)data.set([Math.round(127+100*Math.sin(x*1.3+y*0.7)),roughness,metalness,255],(y*32+x)*4);
 return prepareLayer({size:S,color,normal,dataSize:32,data});
}
const layers={millscale:layer([60,60,60],90,210),flashrust:layer([170,90,40],205,0),rust:layer([120,70,40],200,0),patina:layer([75,35,18],230,5),brushed:layer([150,150,150],120,255,true)};
const mean=(bytes,channel)=>{let s=0;for(let i=channel;i<bytes.length;i+=4)s+=bytes[i];return s/(bytes.length/4);};

test('each finish names the scans it is built from; paint and polish stay procedural',()=>{
 assert.deepEqual(scanLayersFor('corten'),['millscale','flashrust','rust','patina']);
 assert.deepEqual(scanLayersFor('steel-raw'),['millscale']);assert.deepEqual(scanLayersFor('steel-zinc'),['millscale']);
 assert.deepEqual(scanLayersFor('inox-brushed'),['brushed']);assert.deepEqual(scanLayersFor('aluminium-satin'),['brushed']);
 for(const id of ['paint-anthracite','paint-9010-fine','inox-polished','inox-2b'])assert.deepEqual(scanLayersFor(id),[]);
 for(const id of ['aluminium-raw','anodised-black'])assert.deepEqual(scanLayersFor(id),['brushed']);
 assert.throws(()=>composeScanned(defaultAppearance,{millscale:layers.millscale}),/manquantes/);
});
test('a layer is resampled to its colour size with a centred, unit-spread height',()=>{
 const l=layers.patina;
 assert.equal(l.height.length,S*S);assert.equal(l.roughness.length,S*S);
 const m=l.height.reduce((a,b)=>a+b,0)/l.height.length,sd=Math.sqrt(l.height.reduce((a,b)=>a+(b-m)**2,0)/l.height.length);
 assert.ok(Math.abs(m)<1e-6);assert.ok(Math.abs(sd-1)<1e-3);
 assert.ok(Math.abs(l.meanRgb[0]-75/255)<1e-6);assert.ok(Math.abs(l.meanRoughness-230/255)<0.01);
});
test('Corten stages spread rust over the mill scale and age it towards the patina',()=>{
 const out=cortenExposures.map(stage=>({stage,maps:composeScanned({...defaultAppearance,exposure:stage.id},layers)}));
 const delivery=out[0].maps;
 assert.equal(delivery.oxideRgb,null);
 // Mill scale only: blue-cast grey, part of its metalness.
 assert.ok(mean(delivery.color,2)>mean(delivery.color,0));assert.ok(Math.abs(mean(delivery.orm,2)-210*0.55)<2);
 const reddish=maps=>{let n=0;for(let i=0;i<maps.color.length;i+=4)n+=maps.color[i]>maps.color[i+2]*1.5;return n/(maps.color.length/4);};
 for(const {stage,maps} of out.slice(1))assert.ok(maps.oxideRgb,stage.id);
 const twoWeeks=reddish(out[1].maps);assert.ok(twoWeeks>0.3&&twoWeeks<0.6,`2w : ${twoWeeks}`);
 // Covered from six months on, but for the last flecks of mill scale.
 for(const {stage,maps} of out.filter(o=>o.stage.rust>=1)){const share=reddish(maps);assert.ok(share>0.93,`${stage.id} : ${share}`);}
 // Metalness falls while rust spreads; once covered, the face is a dielectric oxide.
 for(let i=1;i<out.length&&out[i-1].stage.rust<1;i++)assert.ok(mean(out[i].maps.orm,2)<mean(out[i-1].maps.orm,2),out[i].stage.id);
 for(const {maps} of out.filter(o=>o.stage.rust>=1))assert.ok(mean(maps.orm,2)<10);
 // Diffuse roughness (ORM.R): smooth mill scale at delivery, rough oxide once covered.
 assert.ok(Math.abs(mean(delivery.orm,0)-0.3*255)<1);assert.ok(mean(out.at(-1).maps.orm,0)>248);
 // Three years: the patina's dark brown, matte.
 const old=out.at(-1).maps;assert.ok(mean(old.color,0)<110&&mean(old.color,0)>60);assert.ok(mean(old.orm,1)>200);
 // Normals stay unit length.
 for(let i=0;i<old.normal.length;i+=4*97){const n=[0,1,2].map(c=>old.normal[i+c]/127.5-1);assert.ok(Math.abs(Math.hypot(...n)-1)<0.02);}
});
test('the year evolves in place: clouds darken where they are, and the tile still joins its edges',()=>{
 const red=exposure=>{const {color}=composeScanned({...defaultAppearance,exposure},layers);return Float64Array.from({length:color.length/4},(_,i)=>color[i*4]);};
 const [m3,m6,y1,y3]=['3m','6m','1y','3y'].map(red),avg=a=>a.reduce((x,y)=>x+y,0)/a.length;
 assert.ok(avg(m3)>avg(m6)&&avg(m6)>avg(y1)&&avg(y1)>avg(y3));
 // What is already dark at six months stays darker than the rest at one year.
 const m=avg(m6),dark=[],light=[];m6.forEach((v,i)=>(v<m?dark:light).push(y1[i]));
 assert.ok(avg(dark)<avg(light)-15,`${avg(dark)} / ${avg(light)}`);
 for(const t of [0,.23,.5,.91])for(const [p,q] of [[rustClouds(0,t),rustClouds(1,t)],[rustClouds(t,0),rustClouds(t,1)]])
  for(const key of ['cloud','deposit','scar'])assert.ok(Math.abs(p[key]-q[key])<1e-9);
});
test('zinc is faceted when new and fades into a matt grey as it exposes',()=>{
 const stage=(exposure)=>composeScanned({...defaultAppearance,preset:'steel-zinc',exposure},{millscale:layers.millscale}),
  fresh=stage('delivery'),aged=stage('3y');
 const spread=(bytes,channel)=>{const m=mean(bytes,channel);let s=0;for(let i=channel;i<bytes.length;i+=4)s+=(bytes[i]-m)**2;return Math.sqrt(s/(bytes.length/4));};
 assert.ok(spread(fresh.normal,0)>spread(aged.normal,0)*1.5);assert.ok(spread(fresh.color,0)>spread(aged.color,0)*2);
 assert.ok(mean(aged.orm,1)>mean(fresh.orm,1)+30);assert.ok(mean(aged.orm,2)<mean(fresh.orm,2)-60);
 assert.equal(mean(fresh.orm,0),0);assert.equal(mean(aged.orm,0),255);
 assert.equal(fresh.oxideRgb,null);
});
test('brushed scans take the preset tone and turn with the grain',()=>{
 const horizontal=composeScanned({...defaultAppearance,preset:'inox-brushed',grain:'horizontal'},layers),
  vertical=composeScanned({...defaultAppearance,preset:'inox-brushed',grain:'vertical'},layers);
 const p=materialPreset('inox-brushed'),target=[1,3,5].map(i=>(parseInt(p.colors[0].slice(i,i+2),16)+parseInt(p.colors[1].slice(i,i+2),16))/2);
 for(let c=0;c<3;c++)assert.ok(Math.abs(mean(horizontal.color,c)-target[c])<3);
 assert.equal(mean(horizontal.orm,2),255);
 // Stripes along x in the scan: rows differ, columns do not; the vertical grain swaps both, normals too.
 const px=(maps,x,y)=>maps.color[(y*S+x)*4];
 assert.notEqual(px(horizontal,5,0),px(horizontal,5,2));assert.equal(px(horizontal,0,5),px(horizontal,9,5));
 assert.notEqual(px(vertical,0,5),px(vertical,2,5));assert.equal(px(vertical,5,0),px(vertical,5,9));
 assert.ok(horizontal.normal[0]>140&&Math.abs(horizontal.normal[1]-128)<2);assert.ok(vertical.normal[1]>140&&Math.abs(vertical.normal[0]-128)<2);
});
test('photographed environments are scaled to the mean luminance the computed ones were tuned for',()=>{
 const data=new Float32Array([4,4,4,1,0,0,0,1,2,2,2,1,10,10,10,1]);
 const factor=normaliseLuminance(data,0.8);
 const lum=[0,4,8,12].reduce((s,i)=>s+data[i]*0.2126+data[i+1]*0.7152+data[i+2]*0.0722,0)/4;
 assert.ok(Math.abs(lum-0.8)<1e-6);assert.ok(Math.abs(factor-0.2)<1e-6);assert.equal(data[3],1);
});
test('without a browser the procedural maps stay, and every face samples without visible tiling',async()=>{
 for(const preset of materialPresets){
  const set=createMetalMaterials({...defaultAppearance,preset:preset.id},new THREE.Plane(),1,16);
  assert.equal(await set.scanned,false);
  // EON rough diffuse (r187) on oxides and paint, per pixel through ORM.R; bare metals keep no diffuse layer.
  assert.equal(set.face.diffuseRoughnessMap,set.maps.orm);
  assert.equal(set.face.diffuseRoughness>0,['weathering','raw','paint','zinc'].includes(preset.finish),preset.id);
  const shader={uniforms:{},vertexShader:THREE.ShaderLib.physical.vertexShader,fragmentShader:THREE.ShaderLib.physical.fragmentShader};
  set.face.onBeforeCompile(shader,null);
  // Roughness, metalness and diffuse roughness are one map: it is sampled once, then reused.
  for(const lookup of ['noTile( map, vMapUv )','ormSample = noTile( roughnessMap, vRoughnessMapUv )','texelMetalness = ormSample','diffuseRoughnessFactor *= ormSample.r','noTile( normalMap, vNormalMapUv )'])assert.ok(shader.fragmentShader.includes(lookup),`${preset.id} : ${lookup}`);
  for(const chunk of ['lights_physical_fragment','map_fragment','roughnessmap_fragment','metalnessmap_fragment','normal_fragment_maps'])assert.ok(!shader.fragmentShader.includes(`#include <${chunk}>`));
  assert.ok(shader.fragmentShader.indexOf('noTileSetup(vMapUv)')<shader.fragmentShader.indexOf('noTile( normalMap'));
  set.dispose();
 }
});
test('the scan composer prepares each layer once and composes on request',()=>{
 const compose=createScanComposer(),raw=name=>({size:S,color:layers[name].color,normal:layers[name].normal,dataSize:32,data:new Uint8Array(32*32*4).fill(128)});
 const first=compose({id:1,appearance:defaultAppearance,raw:{millscale:raw('millscale'),flashrust:raw('flashrust'),rust:raw('rust'),patina:raw('patina')}});
 assert.equal(first.id,1);assert.ok(first.maps);assert.equal(first.maps.color.length,S*S*4);
 // Later requests send nothing new: the prepared layers are kept.
 const again=compose({id:2,appearance:{...defaultAppearance,exposure:'2w'},raw:{}});
 assert.ok(again.maps);assert.notDeepEqual(again.maps.color,first.maps.color);
 assert.match(compose({id:3,appearance:{...defaultAppearance,preset:'inox-brushed'},raw:{}}).error,/manquantes/);
});
function fakeWorker(log){
 const compose=createScanComposer();
 return ()=>{const worker={onmessage:null,onerror:null,terminated:false,
  postMessage(request){log.push({id:request.id,sent:Object.keys(request.raw).sort(),exposure:request.appearance.exposure});
   queueMicrotask(()=>worker.onmessage({data:compose(request)}));},
  terminate(){worker.terminated=true;}};return worker;};
}
const loadRaw=async names=>Object.fromEntries(names.map(name=>[name,{size:S,color:layers[name].color,normal:layers[name].normal,dataSize:32,data:new Uint8Array(32*32*4).fill(128)}]));
test('the queue sends each layer to the worker once and skips materials disposed while waiting',async()=>{
 const log=[],queue=createScanQueue(fakeWorker(log),loadRaw);
 const disposed=new Set();
 const ask=exposure=>queue({...defaultAppearance,exposure},()=>disposed.has(exposure));
 // A drag over the slider: 2w starts, 1m and 3m queue, 1m is disposed before its turn.
 const [a,b,c]=[ask('2w'),ask('1m'),ask('3m')];disposed.add('1m');
 const [ra,rb,rc]=await Promise.all([a,b,c]);
 assert.ok(ra&&rc);assert.equal(rb,null);
 assert.deepEqual(log.map(entry=>entry.exposure),['2w','3m']);
 assert.deepEqual(log[0].sent,['flashrust','millscale','patina','rust']);assert.deepEqual(log[1].sent,[]);
 assert.equal(await queue({...defaultAppearance,preset:'paint-anthracite'},()=>false),null);
});
test('without a worker, or after it fails, the page composes the same maps',async()=>{
 const direct=createScanQueue(()=>{throw Error('no worker');},loadRaw);
 const viaWorker=createScanQueue(fakeWorker([]),loadRaw);
 const maps=await direct(defaultAppearance,()=>false),reference=await viaWorker(defaultAppearance,()=>false);
 assert.deepEqual(maps.color,reference.color);
 let failing;const dying=createScanQueue(()=>(failing={onmessage:null,onerror:null,terminate(){failing.dead=true;},postMessage(){queueMicrotask(()=>failing.onerror({message:'boom',preventDefault(){}}));}}),loadRaw);
 const recovered=await dying(defaultAppearance,()=>false);
 assert.ok(failing.dead);assert.deepEqual(recovered.color,reference.color);
});
test('raw layers are moved to the worker, decoded once and kept when their request is cancelled first',async()=>{
 const compose=createScanComposer(),asked=[],moved=[];let crash=false;
 const decode=async names=>{asked.push([...names].sort());const raw=await loadRaw(names);for(const one of Object.values(raw))for(const key of ['color','normal','data'])one[key]=one[key].slice();return raw;};
 const start=()=>{const worker={onmessage:null,onerror:null,terminate(){},postMessage(request,transfer){moved.push(transfer.length);
  const received=structuredClone(request,{transfer});
  queueMicrotask(()=>crash?worker.onerror({message:'boom',preventDefault(){}}):worker.onmessage({data:compose(received)}));}};return worker;};
 const queue=createScanQueue(start,decode),four=['flashrust','millscale','patina','rust'];
 let gone=false;const first=queue(defaultAppearance,()=>gone);gone=true;
 assert.equal(await first,null);assert.deepEqual(asked,[four]);assert.deepEqual(moved,[]);
 // The next request uses the layers already decoded, and later ones send none.
 assert.ok(await queue(defaultAppearance,()=>false));assert.ok(await queue({...defaultAppearance,exposure:'2w'},()=>false));
 assert.deepEqual(asked.filter(names=>names.length),[four]);assert.deepEqual(moved,[12,0]);
 // The layers die with the worker: the page decodes them again.
 crash=true;const recovered=await queue(defaultAppearance,()=>false);
 assert.ok(recovered);assert.deepEqual(asked.filter(names=>names.length),[four,four]);
});
