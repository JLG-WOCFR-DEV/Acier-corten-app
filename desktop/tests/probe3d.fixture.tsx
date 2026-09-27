import {useState} from 'react';
import {createRoot} from 'react-dom/client';
import Plate3D from '../src/Plate3D';
import type {ViewData} from '../src/plateGeometry';
import '../src/style.css';
import '../src/workbench.css';
const data:ViewData={schema_version:1,kind:'result',panel:1,current:true,revision_id:'fixture',run_id:'synthetic-probe',
 width_mm:100,height_mm:100,thickness_mm:10,mass_kg:.785,weight_N:.785*9.80665,weight_reference_m_s2:9.80665,
 solver:'aster',numerical_status:'not_evaluated',max_displacement_mm:0,self_weight_force_N:[0,0,0],
 positions_mm:[[0,0,0],[100,0,0],[0,100,0],[100,100,0]],triangles:[[0,1,2],[2,1,3]],
 displacements_mm:[[0,0,0],[0,0,0],[0,0,0],[0,0,0]],
 stress:{location:'node_faces',top_MPa:[80,80,80,80],bottom_MPa:[20,20,20,20],max_MPa:80,units:'MPa',display_method:'Champ synthétique : 80 MPa sur +Z, 20 MPa sur −Z.'}};
function Fixture(){
 const [switched,setSwitched]=useState(false);
 return <main className="app" style={{maxWidth:1100,margin:'auto',padding:16}}><h1>Recette des sondes 3D</h1>
 <p>Champ synthétique, aucun solveur : face +Z à 80 MPa et face −Z à 20 MPa. Une coupe Z au milieu masque +Z ; depuis la vue Face, la sonde doit alors lire −Z à 20 MPa.</p>
 <button onClick={()=>setSwitched(!switched)}>Changer le résultat synthétique</button>
 <Plate3D data={switched?{...data,run_id:'synthetic-probe-2',stress:{...data.stress!,top_MPa:[40,40,40,40],bottom_MPa:[10,10,10,10],max_MPa:40}}:data} unsaved={false}/>
 </main>;
}
createRoot(document.getElementById('root')!).render(<Fixture/>);
