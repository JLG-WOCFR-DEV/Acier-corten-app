/** Close-up of one finish under the studio light of the 3D view, for captures:
 * ?preset=corten&exposure=3m&grain=vertical&view=close|wide&tone=neutral|aces|agx (neutral, as the 3D view)&eon=0.
 * The status line says whether the photographic maps and environment were shown. */
import * as THREE from 'three';
import {createMetalMaterials,createStudioEnvironment,physicalUVs} from '../src/metalRendering';
import {defaultAppearance,appearanceCaption,type MaterialAppearance} from '../src/materialAppearance';
import {composeScannedAsync} from '../src/view3d/scanComposer';
const q=new URLSearchParams(location.search),status=document.getElementById('status')!;
const appearance:MaterialAppearance={...defaultAppearance,preset:q.get('preset')??'corten',exposure:(q.get('exposure')??'1y') as MaterialAppearance['exposure'],grain:q.get('grain')==='horizontal'?'horizontal':'vertical'};
const renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
renderer.setSize(1280,720);renderer.outputColorSpace=THREE.SRGBColorSpace;
renderer.toneMapping={aces:THREE.ACESFilmicToneMapping,agx:THREE.AgXToneMapping}[q.get('tone') as 'aces'|'agx']??THREE.NeutralToneMapping;
renderer.setClearColor('#efefef');document.body.append(renderer.domElement);
const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(30,1280/720,1,20000);
let environment=false;
const disposeEnvironment=createStudioEnvironment(renderer,scene,()=>{environment=true;});
scene.add(new THREE.HemisphereLight('#ffffff','#77736c',0.6));
const light=new THREE.DirectionalLight('#ffffff',2.2);light.position.set(800,1200,1500);scene.add(light);
const set=createMetalMaterials(appearance,new THREE.Plane(new THREE.Vector3(0,0,-1),1e6),renderer.capabilities.getMaxAnisotropy());
// ?eon=0 compares with the Lambertian diffuse of three r186 and earlier.
if(q.get('eon')==='0')set.face.diffuseRoughness=0;
const geometry=physicalUVs(new THREE.BoxGeometry(1200,1800,3).toNonIndexed(),set.tileMm);
geometry.clearGroups();const index=geometry.getAttribute('position').count;
// Box faces 4 and 5 are ±Z: the face material; the four sides take the edge material.
for(let f=0;f<6;f++)geometry.addGroup(f*index/6,index/6,f>=4?0:1);
scene.add(new THREE.Mesh(geometry,[set.face,set.edge]));
if(q.get('view')==='wide'){camera.position.set(1900,300,3400);camera.lookAt(0,0,0);}
else{camera.position.set(260,-120,520);camera.lookAt(-40,40,0);}
const started=performance.now();
const settle=new Promise(r=>setTimeout(r,4000));
Promise.all([set.scanned,Promise.race([new Promise<void>(r=>{const t=setInterval(()=>{if(environment){clearInterval(t);r();}},50);}),settle])]).then(([scanned])=>{
 renderer.render(scene,camera);
 status.textContent=`three r${THREE.REVISION} · ${appearanceCaption(appearance)} · ${scanned?'textures photographiques':'textures calculées'} · ${environment?'environnement photographié':'environnement calculé'} · ${Math.round(performance.now()-started)} ms`;
 const gl=renderer.getContext(),info=gl.getExtension('WEBGL_debug_renderer_info');
 status.textContent+=` · composition ${composeScannedAsync.mode()} · ${info?gl.getParameter(info.UNMASKED_RENDERER_WEBGL):'GPU inconnu'}`;
 document.title=status.textContent;
});
addEventListener('pagehide',()=>{set.dispose();disposeEnvironment();});
