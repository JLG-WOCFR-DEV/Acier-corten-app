import {StrictMode,useState} from 'react';
import {createRoot} from 'react-dom/client';
import CuttingPromptWorkflow from '../src/CuttingPromptWorkflow';
import '../src/style.css';
import '../src/workbench.css';
import type {CuttingSpec} from '../src/cuttingPrompt';
const requests:Record<string,any>[]=[];
let finish:(value:any)=>void=()=>{};
const creations:any[]=[];
let showError:(value:string)=>void=()=>{};
let finishCreate:(value:boolean)=>void=()=>{};
export const fixtureControl={requests,creations,showError:(value:string)=>showError(value),resolveCheck:(value:any)=>finish(value),resolveCreation:(value:boolean)=>finishCreate(value)};
function Fixture(){const[open,setOpen]=useState(false);const[error,setError]=useState('');showError=setError;return <div className="app"><button onClick={()=>setOpen(true)}>Décrire une idée</button><CuttingPromptWorkflow open={open} onClose={()=>setOpen(false)} native={true} busy={false} error={error} perform={payload=>{requests.push(payload);return new Promise(resolve=>{finish=resolve;});}} onCreate={(svg:string,spec:CuttingSpec,prompt:string,repair,brief)=>{creations.push({svg,spec,prompt,repair,brief});return new Promise(resolve=>{finishCreate=resolve;});}}/></div>}
createRoot(document.getElementById('root')!).render(<StrictMode><Fixture/></StrictMode>);
