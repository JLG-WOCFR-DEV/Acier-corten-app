import { StrictMode, useState } from 'react';
import { createRoot } from 'react-dom/client';
import IssueNotice from '../src/IssueNotice';
import { KNOWN_ISSUE_CODES, operationIssue } from '../src/actionableError';
import { GeometryInspection } from '../src/views/GeometryView';
import DossierView from '../src/views/DossierView';
import { cuttingReadiness } from '../src/cuttingReadiness';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
function Fixture() {
 const [code,setCode]=useState('file_missing'),[quantity,setQuantity]=useState(1),[panels,setPanels]=useState(true),[selected,setSelected]=useState(null);
 const data={panels:[{findings:[{code:'EROSION_DISCONNECTION',severity:'warning'}]}],project:{source:{original_name:'fixture.svg'}}};
 const state=cuttingReadiness({native:true,busy:false,unsaved:false,dirty:false,hasRevision:true,pendingPreview:false,panel:{geometry_status:'review_required',findings:data.panels[0].findings,dxf_roundtrip:{passed:true}}});
 return <main className="app fixture-messages" style={{height:'auto',padding:'1rem'}}>
  <label>Code de recette<select value={code} onChange={e=>setCode(e.target.value)}>{KNOWN_ISSUE_CODES.map(code=><option key={code}>{code}</option>)}</select></label>
  <div id="fixture-issue"><IssueNotice alert issue={operationIssue({kind:'worker_error',code,operation:'open_project',message:'RAW_TAG request_id sha256 /private/file <script>window.__unexpected=true</script>'})}/></div>
  <button onClick={()=>setPanels(p=>!p)}>Basculer les contrôles des panneaux</button>
  <div id="fixture-dossier"><DossierView data={data} settings={{panel_width_mm:200,panel_height_mm:300,thickness_mm:3,panels:2}} exportState={state} packagePanelsReady={panels} packageQuantity={quantity} packageQuantityReady={Number.isInteger(quantity)&&quantity>=1&&quantity<=999} quantityIssue="" setPackageQuantity={setQuantity} onCutting={()=>{}} onWorkshop={()=>{}} native busy={false}/></div>
  <aside className="inspection" id="fixture-findings"><GeometryInspection selected={{geometry_status:'rejected',findings:[{code:'INTERNAL_UNKNOWN_23',severity:'error',message:'RAW_FINDING sha256 0123',evidence:{measured_gap_mm:0.12},position_mm:[50,60]}],report_path:'fixture.html'}} original={null} native={false} busy={false} usable proposal={null} livePreview={null} prepareBridges={async()=>{}} mode="geometry" finding={selected} setFinding={setSelected} setView={()=>{}} prepareBridge={async()=>{}} setError={()=>{}}/></aside>
 </main>;
}
createRoot(document.getElementById('root')!).render(<StrictMode><Fixture/></StrictMode>);
