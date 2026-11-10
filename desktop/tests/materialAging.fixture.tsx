/** Capture fixture for finishes: ?preset=corten&exposure=3m&scene=studio&piece=panel|detail&grade=S235JR&follow=1.
 * ?source=preview shows the demo project's tiled geometry scene; ?source=/path.json any scene the engine published.
 * Writes the appearance preference before mounting; no project, worker or solver. */
import {createRoot} from 'react-dom/client';
import Plate3D from '../src/Plate3D';
import type {ViewData} from '../src/plateGeometry';
import {appearanceKey,serializeAppearance,defaultAppearance} from '../src/materialAppearance';
import '../src/style.css';
import '../src/workbench.css';
const q=new URLSearchParams(location.search);
localStorage.setItem(appearanceKey,serializeAppearance({...defaultAppearance,preset:q.get('preset')??'corten',followProject:q.get('follow')==='1',exposure:(q.get('exposure')??'1y') as any,scene:q.get('scene')==='garden'?'garden':'studio'}));
const circle=(cx:number,cy:number,r:number)=>Array.from({length:48},(_,i)=>[cx+r*Math.cos(-i/48*Math.PI*2),cy+r*Math.sin(-i/48*Math.PI*2)]);
// Panel: 600 × 900 mm with a grid of holes. Detail: 80 × 80 mm offcut so the 3 mm laser edges fill the frame.
const detail=q.get('piece')==='detail',w=detail?80:600,h=detail?80:900,t=3;
const holes=detail?[circle(40,40,22)]:Array.from({length:35},(_,k)=>{const i=k%5,j=Math.floor(k/5),r=16+24*((Math.sin(i*12.9+j*78.2)*43758.5)%1+1)%1;return circle(100+i*100,120+j*110,r);});
const area=w*h-holes.reduce((s,ring)=>s+Math.PI*((ring[0][0]-ring[24][0])/2)**2,0),mass=area*t*7.85e-6;
const data:ViewData={schema_version:1,kind:'geometry',panel:1,current:true,revision_id:'fixture-materials',width_mm:w,height_mm:h,thickness_mm:t,mass_kg:mass,weight_N:mass*9.80665,polygons:[{outer:[[0,0],[w,0],[w,h],[0,h]],holes}]} as ViewData;
const source=q.get('source');
const shown:ViewData=source==='preview'?(await (await fetch('/preview-project.json')).json()).preview_3d['geometry-1']:source?.startsWith('/')?await (await fetch(source)).json():data;
createRoot(document.getElementById('root')!).render(<main className="app" style={{maxWidth:1280,margin:'auto',padding:0}}><Plate3D data={shown} unsaved={false} materialGrade={q.get('grade')}/></main>);
