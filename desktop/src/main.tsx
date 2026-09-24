import React, { useEffect, useState, useRef, lazy, Suspense } from 'react';
import { createRoot } from 'react-dom/client';
import { invoke, isTauri } from '@tauri-apps/api/core';
import { listen } from '@tauri-apps/api/event';
import { open } from '@tauri-apps/plugin-dialog';
import './style.css';
import './view3d.css';
import type {ViewData} from './plateGeometry';
import AssessmentCard,{assessmentTitle} from './ModelAssessment';
import VariantStudyPanel from './VariantStudyPanel';
import CorrectionOverlay from './CorrectionOverlay';
import RecipePanel from './RecipePanel';
import CommandPalette from './CommandPalette';
import {TrialDialog,TrialList} from './PrivacyTrials';
import DebugPanel from './DebugPanel';
import {recordDebug} from './debugLog';
import {type Command,PANEL_BREAKPOINT,clampPanelWidth,isTypingTarget,readPanelWidths} from './commands';
import {UNSAVED_MESSAGE,acceptSceneResponse,configurationReady,displayedScene,explicitSaveBlock,geometryViewMessage,resultContext} from './sessionState';
import {recoveryActions} from './recoveryActions';
const Plate3D=lazy(()=>import('./Plate3D'));

type Data = Record<string, any>;
const number = (v: unknown, digits=4) => typeof v === 'number' && Number.isFinite(v) ? new Intl.NumberFormat('fr-FR',{maximumSignificantDigits:digits}).format(v) : '—';
const status: Record<string,string> = {completed:'Terminé',failed:'Échoué',cancelled:'Annulé',timed_out:'Délai dépassé',running:'En cours',not_evaluated:'Non évalué',satisfactory:'Satisfaisant',insufficient:'Insuffisant',not_converged:'Non convergé'};
const runStatus = (run: Data) => run.read_error ? 'Preuve refusée' : (status[run.execution_status] ?? run.execution_status);
const svgImage = (svg:string) => 'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg.replaceAll('fill="black"','fill="#8e5338"'));
function Field({label,value,onChange,unit,min,step='any'}:{label:string,value:number,onChange:(v:number)=>void,unit?:string,min?:number,step?:string}) {
 return <label className="field"><span>{label}</span><div><input type="number" value={Number.isFinite(value)?value:''} min={min} step={step} onChange={e=>onChange(e.target.valueAsNumber)}/>{unit&&<small>{unit}</small>}</div></label>
}
function App(){
 const [data,setData]=useState<Data|null>(null),[config,setConfig]=useState<Data|null>(null),[capabilities,setCapabilities]=useState<Data|null>(null);
 const [mode,setMode]=useState('geometry'),[panel,setPanel]=useState(1),[busy,setBusy]=useState(false),[unsaved,setUnsaved]=useState(false);
 const [error,setError]=useState(''),[messages,setMessages]=useState<string[]>([]),[solver,setSolver]=useState('aster'),[study,setStudy]=useState(true),[recoveryPath,setRecoveryPath]=useState('');
 const [finding,setFinding]=useState<Data|null>(null),[capOpen,setCapOpen]=useState(false);
 const [proposal,setProposal]=useState<Data|null>(null),[showProposal,setShowProposal]=useState(true),[livePreview,setLivePreview]=useState<Data|null>(null);
 const [correction,setCorrection]=useState('bridge'),[points,setPoints]=useState({x:40,y:80,x2:70,y2:80,width:8,radius:30,amount:3});
 const [view,setView]=useState('3d'),[runChoice,setRunChoice]=useState(''),[palette,setPalette]=useState(false),[debugOpen,setDebugOpen]=useState(false),[trialsOpen,setTrialsOpen]=useState(false);
 const paletteReturn=useRef<HTMLElement|null>(null),paletteOpen=useRef(false);
 const [panelWidths,setPanelWidths]=useState(()=>readPanelWidths(typeof localStorage==='undefined'?null:localStorage.getItem('oxypanel.panels'),typeof window==='undefined'?1400:window.innerWidth));
 const [wideLayout,setWideLayout]=useState(()=>typeof window!=='undefined'&&window.innerWidth>=PANEL_BREAKPOINT);
 const [scene,setScene]=useState<{key:string;data:ViewData}|null>(null),[sceneError,setSceneError]=useState('');
 const attempted=useRef('');
 const native=isTauri();
 function adopt(value:Data){if(!data){setMode(value.runs.length?'results':'geometry');}setData(value);setConfig(structuredClone(value.project));setUnsaved(false);setProposal(null);setLivePreview(null);setPanel(p=>Math.min(p,value.project.settings.panels));}
 async function perform(payload:Data){
   if(!native)return;const operation=String(payload.operation??'opération');setBusy(true);setError('');setMessages([]);
   recordDebug('info',`${operation} demandé`);
   try { const response=await invoke<Data>('request',{payload});if(response.project)adopt(response);recordDebug('info',`${operation} terminé`);return response; }
   catch(e){const message=String(e);recordDebug('error',`${operation} : ${message}`);setError(message);}finally{setBusy(false)}
 }
 useEffect(()=>{let unlisten:(()=>void)|undefined;
   if(native){listen<Data>('worker-progress',e=>setMessages(m=>[...m.slice(-30),String(e.payload.message??e.payload.stage)])).then(f=>unlisten=f);
     perform({operation:'doctor'}).then(async value=>{if(value)setCapabilities(value);const path=await invoke<string|null>('initial_project');if(path)await perform({operation:'open_project',path});});
   } else {fetch('/preview-project.json').then(r=>r.ok?r.json():null).then(v=>{if(v)adopt(v)}).catch(()=>{});}
   return()=>unlisten?.();
 },[]);
 useEffect(()=>{setProposal(null)},[points,correction,panel]);
 useEffect(()=>{const onResize=()=>setWideLayout(window.innerWidth>=PANEL_BREAKPOINT);window.addEventListener('resize',onResize);return()=>window.removeEventListener('resize',onResize);},[]);
 useEffect(()=>{
  function onKey(event:KeyboardEvent){
   if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){event.preventDefault();setPalette(open=>{if(!open)paletteReturn.current=document.activeElement as HTMLElement;return !open;});return;}
   if(event.key==='Escape'&&trialsOpen){event.preventDefault();setTrialsOpen(false);return;}
   if(event.key==='Escape'&&paletteOpen.current){event.preventDefault();setPalette(false);paletteReturn.current?.focus();return;}
   if(isTypingTarget(event.target))return;
   if(event.altKey&&!event.ctrlKey&&!event.metaKey){
    if(event.key.toLowerCase()==='d'){event.preventDefault();setDebugOpen(open=>!open);return;}
    const go=(next:string)=>{event.preventDefault();setMode(next);setView(next==='results'?'3d':'2d');};
    if(event.key==='1')go('geometry');if(event.key==='2')go('mechanics');if(event.key==='3')go('results');if(event.key==='4')go('variants');
   }
  }
  window.addEventListener('keydown',onKey);return()=>window.removeEventListener('keydown',onKey);
 },[trialsOpen]);
 function closePalette(){setPalette(false);paletteReturn.current?.focus();}
 paletteOpen.current=palette;
 function runCommand(id:string){
  if(id==='go-geometry'){setMode('geometry');setView('2d');}
  if(id==='go-mechanics'){setMode('mechanics');setView('2d');}
  if(id==='go-results'){setMode('results');setView('3d');}
  if(id==='go-variants')setMode('variants');
  if(id==='view-2d')setView('2d');
  if(id==='view-3d')setView('3d');
  if(id==='create-project')void create();
  if(id==='try-privacy')setTrialsOpen(true);
  if(id==='open-project')void openProject();
  if(id==='export-review')void exportReview();
  if(id==='debug-log')setDebugOpen(true);
  if(id==='analyze')void analyze();
  if(id==='save-config')void save();
  if(id==='calculate')void calculate();
 }
 function beginDrag(role:'parameters'|'inspection',event:React.PointerEvent){
  event.preventDefault();const start=event.clientX,initial=panelWidths[role];
  function move(pointer:PointerEvent){const delta=role==='parameters'?pointer.clientX-start:start-pointer.clientX;setPanelWidths(current=>{const next={...current,[role]:clampPanelWidth(initial+delta,window.innerWidth,role)};try{localStorage.setItem('oxypanel.panels',JSON.stringify(next));}catch{/* navigation privée */}return next;});}
  function up(){window.removeEventListener('pointermove',move);window.removeEventListener('pointerup',up);}
  window.addEventListener('pointermove',move);window.addEventListener('pointerup',up);
 }
 const edit=(section:string,key:string,value:any)=>{setConfig(c=>c?({...c,[section]:{...c[section],[key]:value}}):null);setUnsaved(true)};
 const mechanical=(key:string,value:any)=>edit('mechanical',key,value);
 const nested=(section:string,key:string,value:any)=>mechanical(section,{...config!.mechanical[section],[key]:value});
 async function create(){
   const source=await open({multiple:false,filters:[{name:'Motif',extensions:['svg','dxf','png','jpg','jpeg']}]});if(typeof source!=='string')return;
   const parent=await open({directory:true,multiple:false,title:'Choisir le dossier parent du nouveau projet'});if(typeof parent!=='string')return;
   const name='Acier-Corten-'+new Date().toISOString().replace(/[:.]/g,'-');
   await perform({operation:'new_project',source,path:parent+'/'+name});setMode('geometry');
 }
 async function startTrial(id:string){
   const parent=await open({directory:true,multiple:false,title:'Dossier parent du brise-vue d’essai'});if(typeof parent!=='string')return;
   setTrialsOpen(false);
   const name='Brise-vue-'+id+'-'+new Date().toISOString().replace(/[:.]/g,'-');
   await perform({operation:'new_project_from_trial',trial:id,path:parent+'/'+name});setMode('geometry');setView('2d');
 }
 async function openProject(){const path=await open({directory:true,multiple:false,title:'Ouvrir un dossier de projet Acier Corten'});if(typeof path!=='string')return;const response=await perform({operation:'open_project',path});if(response)setRecoveryPath('');else setRecoveryPath(path);}
 async function save(){if(!data||!config)return;return perform({operation:'configure',path:data.path,settings:config.settings,mechanical:config.mechanical,raster:config.raster});}
 function abandon(){if(!data)return;setConfig(structuredClone(data.project));setUnsaved(false);setError('');}
 function requireSaved(){const block=explicitSaveBlock(unsaved);if(block)setError(block);return !block;}
 async function analyze(){if(!requireSaved())return;await perform({operation:'analyze',path:data!.path});}
 async function calculate(){if(!requireSaved())return;setMode('results');setView('3d');setRunChoice('');await perform({operation:'calculate',path:data!.path,panel,solver,study});}
 async function exportReview(){const parent=await open({directory:true,multiple:false,title:'Dossier parent de l’export de revue'});if(typeof parent!=='string')return;
   const response=await perform({operation:'export_review',path:data!.path,destination:parent+'/Revue-Acier-'+Date.now()});if(response)setMessages(['Dossier de revue créé : '+response.directory]);}
 const original=data?.panels.find((x:Data)=>x.index===panel);
 const selected=mode==='geometry'&&livePreview?.preview_svg?{...original,preview_svg:livePreview.preview_svg}:mode==='geometry'&&proposal&&showProposal&&proposal.panel===panel?{...original,...proposal.after,preview_svg:proposal.preview_svg}:original;
 const settings=config?.settings, mechanics=config?.mechanical;
 const drawn=data?.project.revisions.find((r:Data)=>r.id===data?.project.active_revision)?.settings??settings;
 const usable=configurationReady(!!data?.project.dirty,unsaved,!!data?.project.active_revision,data?.panels.length??0);
 const panelRuns=data?.runs.filter((r:Data)=>r.panel===panel)??[];
 const chosen=panelRuns.find((r:Data)=>r.id===runChoice)??panelRuns[0];
 const latest=runChoice==='geometry'?null:chosen,results=latest?.results;
 const sceneRun=runChoice==='geometry'||mode!=='results'?null:chosen;
 const sceneKey=data?`${data.path}:${data.project.updated_utc}:${panel}:${sceneRun?.id??'geometry'}`:'';
 const sceneRequest=useRef('');
 const visibleScene=displayedScene(scene,sceneKey);
 useEffect(()=>{
  if(view!=='3d'||!['geometry','results'].includes(mode)||!data||!sceneKey)return;
  sceneRequest.current=sceneKey;
  if(busy||attempted.current===sceneKey)return;
  const requestKey=sceneKey;
  attempted.current=requestKey;setSceneError('');
  const waiting=geometryViewMessage(!!data.project.active_revision||!!sceneRun);
  if(waiting){setSceneError(waiting);return;}
  if(sceneRun?.read_error){setSceneError(String(sceneRun.read_error));return;}
  if(native){perform({operation:'view_3d',path:data.path,panel,run_id:sceneRun?.id??null}).then(value=>{if(!acceptSceneResponse(requestKey,sceneRequest.current))return;if(value)setScene({key:requestKey,data:value as ViewData});else setSceneError('Vue 3D indisponible pour cette sélection. Le détail figure dans le message d’erreur.');});}
  else {const preview=data.preview_3d?.[sceneRun?.id??`geometry-${panel}`];if(!acceptSceneResponse(requestKey,sceneRequest.current))return;if(preview)setScene({key:requestKey,data:preview});else setSceneError('Cette démonstration ne contient pas les données 3D de cette sélection.');}
 },[view,data,busy,sceneKey,mode]);
 const unavailable=!native?'Aperçu en lecture seule.':busy?'Opération en cours.':'';
 const commandList:Command[]=[
  {id:'go-geometry',label:'Motif et géométrie',shortcut:'Alt+1',enabled:!!data,reason:data?'':'Ouvrez un projet.'},
  {id:'go-mechanics',label:'Configuration mécanique',shortcut:'Alt+2',enabled:!!data,reason:data?'':'Ouvrez un projet.'},
  {id:'go-results',label:'Résultats et historique',shortcut:'Alt+3',enabled:!!data,reason:data?'':'Ouvrez un projet.'},
  {id:'go-variants',label:'Épaisseurs',shortcut:'Alt+4',enabled:!!data,reason:data?'':'Ouvrez un projet.'},
  {id:'view-2d',label:'Dessin 2D',enabled:!!data,reason:data?'':'Ouvrez un projet.'},
  {id:'view-3d',label:'Vue 3D',enabled:!!data,reason:data?'':'Ouvrez un projet.'},
  {id:'create-project',label:'Nouveau projet',enabled:native&&!busy,reason:unavailable},
  {id:'try-privacy',label:'Essayer un brise-vue',enabled:!busy,reason:busy?'Opération en cours.':''},
  {id:'open-project',label:'Ouvrir un projet',enabled:native&&!busy,reason:unavailable},
  {id:'analyze',label:'Analyser la géométrie',enabled:native&&!busy&&!!data&&!unsaved,reason:unavailable||!data?'Ouvrez un projet.':unsaved?UNSAVED_MESSAGE:''},
  {id:'save-config',label:'Enregistrer la configuration',enabled:native&&!busy&&!!unsaved,reason:unavailable||!unsaved?'Aucun réglage à enregistrer.':''},
  {id:'calculate',label:'Lancer le calcul',enabled:native&&!busy&&usable&&capabilities?.solvers?.[solver]?.available!==false,reason:!native?'Aperçu en lecture seule.':busy?'Opération en cours.':!usable?'Enregistrez et analysez la géométrie.':capabilities?.solvers?.[solver]?.available===false?'Solveur indisponible sur cette machine.':''},
  {id:'export-review',label:'Exporter la revue',enabled:native&&!busy&&usable,reason:!native?'Aperçu en lecture seule.':busy?'Opération en cours.':!usable?'Enregistrez et analysez la géométrie.':''},
  {id:'debug-log',label:'Journal de débogage',shortcut:'Alt+D',enabled:true,reason:''},
 ];
 return <div className="app">
 <header className="topbar"><div className="brand"><span className="brand-mark">AC</span><div>ACIER CORTEN<small>ATELIER EXPÉRIMENTAL</small></div></div>
 <div className="project-title">{data?.project.name??'Votre prochain panneau'}<small>{data?'Projet local · '+data.project.revisions.length+' révision(s)':'Concevoir, examiner, comparer'}</small></div>
 <div className="header-actions"><button onClick={()=>setDebugOpen(open=>!open)}>Journal</button><button onClick={()=>{paletteReturn.current=document.activeElement as HTMLElement;setPalette(true);}}>Commandes</button><button disabled={busy} onClick={()=>setTrialsOpen(true)}>Essayer</button><button disabled={busy||!native} onClick={create}>＋ Nouveau</button><button disabled={busy||!native} onClick={openProject}>Ouvrir</button><button disabled={busy||!usable||!native} onClick={exportReview}>Exporter la revue ↗</button></div></header>
 {!native&&<div className="preview-banner">Aperçu navigateur en lecture seule. L’application Tauri utilise le worker local pour les opérations.</div>}
 <nav className="tabs"><div>{[['geometry','01','Motif & géométrie'],['mechanics','02','Configuration mécanique'],['results','03','Résultats & historique'],['variants','04','Épaisseurs']].map(([id,n,label])=><button className={mode===id?'active':''} key={id} onClick={()=>{setMode(id);setView(id==='results'?'3d':'2d');}}><span>{n}</span>{label}</button>)}</div><button className="capability" onClick={()=>setCapOpen(!capOpen)}>● Capacités de la machine</button></nav>
 {capOpen&&<section className="capabilities"><div><strong>{capabilities?.host?.system??'Environnement'} · {capabilities?.host?.architecture??'à diagnostiquer'}</strong><p>Gmsh {capabilities?.gmsh?.available?'disponible':'indisponible'} · Docker {capabilities?.docker?.available?'disponible':'indisponible'}</p></div>{capabilities&&Object.entries(capabilities.solvers).map(([name,c]:[string,any])=><div key={name}><strong>{name==='aster'?'Code_Aster':'CalculiX'}</strong><p>{c.available?'Disponible localement':c.reason==='native_linux_x86_required'?'Machine Linux x86 nécessaire':c.reason==='image_missing'?'Image Docker à installer':'Docker inaccessible'}</p></div>)}<button disabled={busy||!native} onClick={()=>perform({operation:'doctor'}).then(v=>v&&setCapabilities(v))}>Actualiser</button></section>}
 {error&&<div role="alert" className="error"><strong>Opération interrompue</strong><span>{error}</span>{recoveryPath&&recoveryActions(error).map(action=><button key={action} onClick={()=>perform({operation:action,path:recoveryPath})}>{action==='recover_project'?'Restaurer la copie validée':'Reprendre l’écriture en attente'}</button>)}<button onClick={()=>setError('')}>Fermer</button></div>}
 {data?.pending_save&&<div role="status" className="error"><strong>Écriture en attente</strong><span>{data.pending_save}</span><button onClick={()=>perform({operation:'resume_pending_project',path:data.path})}>Reprendre explicitement</button></div>}
 {!data||!config?<main className="welcome"><div className="eyebrow">DU MOTIF À LA PREUVE NUMÉRIQUE</div><h1>Donnez forme<br/>à votre prochain panneau.</h1><p>Importez un motif, contrôlez la continuité du métal et examinez sa réponse dans un modèle mécanique explicite.</p><button className="primary" disabled={!native||busy} onClick={create}>Créer un projet avec un motif →</button><div className="welcome-grid"><div><b>01 / Géométrie</b><p>SVG, DXF et images.<br/>Un à trois panneaux.</p></div><div><b>02 / Mécanique</b><p>Appuis et charges visibles.<br/>Deux solveurs indépendants.</p></div><div><b>03 / Traçabilité</b><p>Sources, révisions, rapports.<br/>Un dossier de revue local.</p></div></div><section className="trials"><h2>Essayer un brise-vue</h2><p>Motifs originaux, du plus simple au plus découpé. Ce choix crée un projet et ne lance aucun calcul. Analyser dit si la découpe tient. Le calcul, ensuite, montre où la plaque fléchit.</p><TrialList disabled={!native||busy} onPick={id=>{void startTrial(id);}}/></section></main>:
 <main className="workspace" style={wideLayout&&mode!=='variants'?{gridTemplateColumns:`${panelWidths.parameters}px 8px minmax(340px,1fr) 8px ${panelWidths.inspection}px`}:undefined}>{mode==='variants'?<VariantStudyPanel key={data.path} configurationReady={usable} unsaved={unsaved} path={data.path} panel={panel} solver={solver} setSolver={setSolver} mechanical={mechanics} studies={data.variant_studies??[]} native={native} busy={busy} perform={perform}/>:<><aside className="parameters" inert={busy||undefined}><div className="section-heading"><span>{mode==='mechanics'?'LE CAS MÉCANIQUE':'VOTRE COMPOSITION'}</span><span>mm · N · MPa</span></div>
 {mode!=='mechanics'?<><h2>Dimensions & matière</h2><div className="form-pair"><Field label="Largeur / panneau" value={settings.panel_width_mm} unit="mm" min={1} onChange={v=>edit('settings','panel_width_mm',v)}/><Field label="Hauteur" value={settings.panel_height_mm} unit="mm" min={1} onChange={v=>edit('settings','panel_height_mm',v)}/></div>
 <div className="form-pair"><label className="field"><span>Panneaux</span><select value={settings.panels} onChange={e=>edit('settings','panels',Number(e.target.value))}>{[1,2,3].map(n=><option key={n}>{n}</option>)}</select></label><Field label="Intervalle" value={settings.gap_mm} unit="mm" min={0} onChange={v=>edit('settings','gap_mm',v)}/></div>
 <Field label="Épaisseur" value={settings.thickness_mm} unit="mm" min={.1} onChange={v=>edit('settings','thickness_mm',v)}/>
 <div className="divider"/><h2>Lecture du motif</h2><p className="helper">Les zones remplies représentent le métal conservé. Les réglages ci-dessous concernent les images PNG/JPEG.</p><Field label="Seuil de vectorisation" value={config.raster.threshold} min={0} step="1" onChange={v=>edit('raster','threshold',v)}/><label className="check"><input type="checkbox" checked={config.raster.invert} onChange={e=>edit('raster','invert',e.target.checked)}/>Inverser métal et vide</label>
 {data.original_image&&<details><summary>Comparer à l’image maîtresse originale</summary><img src={data.original_image} alt="Image importée avant vectorisation, composition complète" style={{width:'100%',marginTop:12}}/><p className="helper">L’aperçu central montre le panneau vectorisé. Cette image est la composition originale complète.</p></details>}
 <button className="primary full" disabled={busy||!native||unsaved} onClick={analyze}>Analyser la géométrie →</button>{unsaved&&<p className="helper" role="status">{UNSAVED_MESSAGE}</p>}<p className="helper">Une analyse crée une nouvelle révision. Les dessins précédents restent conservés.</p>
 <details><summary>Corrections locales réversibles</summary><label className="field"><span>Proposition</span><select value={correction} onChange={e=>{setCorrection(e.target.value);setProposal(null)}}><option value="bridge">Ajouter un pont</option><option value="thicken">Épaissir le métal dans le plan</option><option value="remove_hole">Supprimer un évidement</option></select></label>
 <p className="helper">Positions dans le dessin : X vers la droite, Y vers le bas. Une proposition reste un aperçu jusqu’à son application.</p>
 <div className="form-pair"><Field label="Point X" value={points.x} unit="mm" onChange={v=>setPoints(p=>({...p,x:v}))}/><Field label="Point Y" value={points.y} unit="mm" onChange={v=>setPoints(p=>({...p,y:v}))}/></div>
 {correction==='bridge'&&<><div className="form-pair"><Field label="Arrivée X" value={points.x2} unit="mm" onChange={v=>setPoints(p=>({...p,x2:v}))}/><Field label="Arrivée Y" value={points.y2} unit="mm" onChange={v=>setPoints(p=>({...p,y2:v}))}/></div><Field label="Largeur du pont" value={points.width} unit="mm" onChange={v=>setPoints(p=>({...p,width:v}))}/></>}
 {correction==='thicken'&&<><Field label="Rayon de la zone" value={points.radius} unit="mm" onChange={v=>setPoints(p=>({...p,radius:v}))}/><Field label="Ajout dans le plan" value={points.amount} unit="mm" onChange={v=>setPoints(p=>({...p,amount:v}))}/></>}
 <button className="full" disabled={!native||busy||!usable} onClick={async()=>{const value=await perform({operation:'propose_correction',path:data.path,panel,correction,parameters:{start:[points.x,points.y],end:[points.x2,points.y2],center:[points.x,points.y],width_mm:points.width,radius_mm:points.radius,amount_mm:points.amount}});if(value){setProposal(value);setShowProposal(true);setView('2d')}}}>Prévisualiser la proposition</button>
 {proposal&&<><p className="helper">Métal ajouté : {number(proposal.added_metal_mm2)} mm². Régions : {proposal.before.metrics.metal_components} → {proposal.after.metrics.metal_components}.</p><label className="check"><input type="checkbox" checked={showProposal} onChange={e=>setShowProposal(e.target.checked)}/>Afficher après correction</label><button className="primary full" disabled={!native||busy||!usable} onClick={()=>perform({operation:'apply_correction',path:data.path,proposal:proposal.id})}>Appliquer et réanalyser</button></>}
 <div className="form-pair"><button disabled={!native||busy||unsaved||!(config.source_cursor>0)} onClick={()=>perform({operation:'undo',path:data.path})}>Annuler</button><button disabled={!native||busy||unsaved||!config.source_versions||config.source_cursor>=config.source_versions.length-1} onClick={()=>perform({operation:'redo',path:data.path})}>Rétablir</button></div>
 <RecipePanel key={data.path} usable={usable} recipe={data.recipe??null} path={data.path} panel={panel} correction={correction} points={points} native={native} busy={busy} perform={perform} onPreview={svg=>setLivePreview(svg?{preview_svg:svg}:null)}/></details></>:
 <><h2>Appui idéal</h2><label className="field"><span>Maintien du panneau</span><select value={mechanics.support} onChange={e=>mechanical('support',e.target.value)}><option value="clamped_perimeter">Pourtour encastré</option><option value="clamped_bottom">Bord inférieur encastré</option><option value="simply_supported_perimeter">Pourtour simplement appuyé</option></select></label><p className="helper">Le cadre, les soudures et les fixations réels ne sont pas représentés.</p>
 <h2>Charges signées</h2><Field label="Pression uniforme (+Z)" value={mechanics.loads.pressure_MPa} unit="MPa" onChange={v=>nested('loads','pressure_MPa',v)}/><p className="helper">Appliquée au métal restant. Valeur expérimentale, sans calcul de vent réglementaire.</p>
 <div className="gravity">{['X','Y','Z'].map((axis,i)=><Field key={axis} label={'Gravité '+axis} value={mechanics.loads.gravity_m_s2[i]} unit="m/s²" onChange={v=>nested('loads','gravity_m_s2',mechanics.loads.gravity_m_s2.map((x:number,j:number)=>j===i?v:x))}/>)}</div>
 <details open><summary>Matériau et limite élastique</summary><label className="field"><span>Nom / nuance renseignée</span><input value={mechanics.material.name} onChange={e=>nested('material','name',e.target.value)}/></label><Field label="Module d’Young" value={mechanics.material.E_MPa} unit="MPa" onChange={v=>nested('material','E_MPa',v)}/><Field label="Coefficient de Poisson" value={mechanics.material.poisson} onChange={v=>nested('material','poisson',v)}/><Field label="Masse volumique" value={mechanics.material.density_kg_m3} unit="kg/m³" onChange={v=>nested('material','density_kg_m3',v)}/>
 <Field label="Limite élastique (facultative)" value={mechanics.material.yield_strength_MPa??NaN} unit="MPa" min={.001} onChange={v=>nested('material','yield_strength_MPa',Number.isFinite(v)?v:null)}/>
 <label className="field"><span>Source de la limite (fiche, certificat…)</span><input maxLength={2000} value={mechanics.material.yield_strength_source??''} onChange={e=>nested('material','yield_strength_source',e.target.value||null)}/></label>
 <div className="form-pair"><Field label="Épaisseur mini couverte" value={mechanics.material.yield_thickness_min_mm??NaN} unit="mm" min={.001} onChange={v=>nested('material','yield_thickness_min_mm',Number.isFinite(v)?v:null)}/><Field label="Épaisseur maxi couverte" value={mechanics.material.yield_thickness_max_mm??NaN} unit="mm" min={.001} onChange={v=>nested('material','yield_thickness_max_mm',Number.isFinite(v)?v:null)}/></div>
 <p className="helper">Renseigner les quatre champs de résistance ensemble, uniquement avec une donnée applicable à cette tôle. Le nom d’un acier ne remplit aucune valeur automatiquement. Hors plage d’épaisseur, la limite ne sera pas appliquée.</p>
 <button className="full" onClick={()=>mechanical('material',{...mechanics.material,yield_strength_MPa:null,yield_strength_source:null,yield_thickness_min_mm:null,yield_thickness_max_mm:null})}>Effacer les données de résistance</button></details>
 <details open><summary>Répétitions du chargement</summary><label className="field"><span>Usage de la charge saisie</span><select value={mechanics.loads.application??'unspecified'} onChange={e=>mechanical('loads',{...mechanics.loads,application:e.target.value,cycles:e.target.value==='repeated'?mechanics.loads.cycles??null:null})}><option value="unspecified">Non renseigné</option><option value="single_static">Charge statique isolée</option><option value="repeated">Charge répétée / cyclique</option></select></label>
 {mechanics.loads.application==='repeated'&&<Field label="Nombre de cycles connu (facultatif)" value={mechanics.loads.cycles??NaN} min={1} step="1" onChange={v=>nested('loads','cycles',Number.isFinite(v)?v:null)}/>}
 <p className="helper">Le calcul reste statique, à la charge saisie. Des répétitions peuvent causer une fatigue même sous la limite élastique ; aucune durée de vie n’est déduite du nombre de cycles seul.</p></details>
 <details open><summary>Maillage & solveur</summary><Field label="Taille de maille initiale" value={mechanics.mesh.size_mm} unit="mm" min={.01} onChange={v=>nested('mesh','size_mm',v)}/><label className="field"><span>Solveur explicite</span><select value={solver} onChange={e=>setSolver(e.target.value)}><option value="aster">Code_Aster · Linux x86</option><option value="calculix">CalculiX</option></select></label><label className="check"><input type="checkbox" checked={study} onChange={e=>setStudy(e.target.checked)}/>Étude de convergence (3 à 4 niveaux)</label><p className="helper">{number(mechanics.resources.cpus)} CPU · {number(mechanics.resources.memory_mb)} Mio · {number(mechanics.resources.timeout_seconds)} s maximum par calcul. Aucun changement automatique de solveur.</p></details>
 <button disabled={!native||busy||!usable||capabilities?.solvers?.[solver]?.available===false} onClick={calculate} className="primary full">Lancer sur le panneau {panel} →</button>{(!usable)&&<p className="helper">Enregistrez puis analysez la configuration courante avant le calcul.</p>}</>}
 <div className="form-pair"><button disabled={!native||busy||!unsaved} onClick={save}>Enregistrer</button><button disabled={!native||busy||!unsaved} onClick={abandon}>Abandonner</button></div>
 {unsaved&&<p className="helper" role="status">{UNSAVED_MESSAGE}</p>}
 <div className="project-location"><span>SOURCE CONSERVÉE</span><strong>{data.project.source.original_name}</strong><small>{data.path}</small></div></aside>
 {wideLayout&&<div className="panel-resize" role="separator" aria-orientation="vertical" aria-label="Largeur des paramètres" onPointerDown={event=>beginDrag('parameters',event)}/>}
 <section className="canvas-area"><div className="canvas-toolbar"><div><span className="eyebrow">{mode==='results'?'EXAMEN DES RÉSULTATS':mode==='geometry'&&proposal&&showProposal?'PROPOSITION NON APPLIQUÉE':'APERÇU DU MÉTAL'}</span><h2>{data.project.name}</h2></div><span className={'badge '+(data.project.dirty||unsaved?'warning':'neutral')}>{unsaved?'Réglages non enregistrés':data.project.dirty?'Analyse à refaire':'Révision conservée'}</span></div>
 <div className="panel-tabs">{Array.from({length:settings.panels},(_,i)=><button className={panel===i+1?'selected':''} key={i} onClick={()=>{setPanel(i+1);setFinding(null)}}>Panneau {String(i+1).padStart(2,'0')}</button>)}</div>
 <div className="view-switch" role="group" aria-label="Type de vue"><button className={view==='2d'?'selected':''} onClick={()=>setView('2d')}>Dessin 2D</button><button className={view==='3d'?'selected':''} onClick={()=>setView('3d')}>3D · masse & contraintes</button></div>
 {view==='3d'&&mode==='results'&&<select className="view3d-source" aria-label="Calcul affiché en 3D" value={sceneRun?.id??'geometry'} onChange={e=>setRunChoice(e.target.value)}><option value="geometry">Géométrie analysée · sans contraintes</option>{panelRuns.map((r:Data)=><option value={r.id} key={r.id}>{r.solver} · t {number(r.data?.case?.thickness_mm)} mm · {new Date(r.created_utc).toLocaleString('fr-FR')} · {resultContext(!!r.current,unsaved).short} · {runStatus(r)}</option>)}</select>}
 {view==='3d'?visibleScene?<Suspense fallback={<div className="view3d-loading">Chargement du rendu 3D…</div>}><Plate3D key={sceneKey} data={visibleScene.data} unsaved={unsaved} onExit={()=>setView('2d')}/></Suspense>:<div className="view3d-loading" role="status">{sceneError||'Préparation de la tôle 3D…'}<button onClick={()=>setView('2d')}>Revenir au dessin 2D</button></div>:<><div className="drawing"><div className="dimension horizontal">{number(drawn.panel_width_mm)} mm</div><div className="plate" style={{aspectRatio:drawn.panel_width_mm/drawn.panel_height_mm}}>
 {selected?<div className="metal-preview"><img src={svgImage(selected.preview_svg)} alt={`Métal conservé du panneau ${panel}`}/></div>:<div className="empty-preview">Analyser le motif<br/>pour afficher le métal</div>}
 {mode==='mechanics'&&<svg className="overlay" viewBox={`0 0 ${drawn.panel_width_mm} ${drawn.panel_height_mm}`}><path d={mechanics.support==='clamped_bottom'?`M0 ${drawn.panel_height_mm}H${drawn.panel_width_mm}`:`M0 0H${drawn.panel_width_mm}V${drawn.panel_height_mm}H0Z`} stroke="#346b8f" fill="none" strokeDasharray="12 8" strokeWidth={drawn.panel_width_mm/80}/></svg>}
 {finding?.position_mm&&<svg className="overlay" viewBox={`0 0 ${drawn.panel_width_mm} ${drawn.panel_height_mm}`}><circle cx={finding.position_mm[0]} cy={finding.position_mm[1]} r={drawn.panel_width_mm/30} fill="#f4b04e88" stroke="#f5a623" strokeWidth={drawn.panel_width_mm/150}/></svg>}
 {mode==='geometry'&&selected&&<CorrectionOverlay width={drawn.panel_width_mm} height={drawn.panel_height_mm} panel={panel} path={data.path} correction={correction} points={points} bridgeWidth={points.width} radius={points.radius} amount={points.amount} native={native} busy={busy} onPreview={setLivePreview} onPoints={next=>setPoints(current=>({...current,...next}))} onCommit={parameters=>{setLivePreview(null);void perform({operation:'propose_correction',path:data.path,panel,correction,parameters}).then(value=>{if(value){setProposal(value);setShowProposal(true);setView('2d')}})}}/>}
 </div><div className="dimension vertical">{number(drawn.panel_height_mm)} mm</div><div className="axis">Y ↑<br/>└── X →<br/><small>Z ⊙</small></div></div>
 {mode==='mechanics'&&<div className="load-caption"><span>▬ Appui idéal en bleu</span><span>{mechanics.loads.pressure_MPa>=0?'⊙ +Z':'⊗ −Z'} · {number(mechanics.loads.pressure_MPa)} MPa</span></div>}
 <div className="metrics"><div><strong>{number(selected?.metrics.mass_kg)}</strong><span>kg · métal seul</span></div><div><strong>{number(selected?.metrics.open_area_percent,3)}<small> %</small></strong><span>surface ajourée</span></div><div><strong>{number(selected?.metrics.holes)}</strong><span>évidements</span></div><div><strong>{number((selected?.metrics.cut_length_mm??NaN)/1000,3)}</strong><span>m · contour de coupe</span></div></div></>}
 </section>
 {wideLayout&&<div className="panel-resize" role="separator" aria-orientation="vertical" aria-label="Largeur des résultats" onPointerDown={event=>beginDrag('inspection',event)}/>}
 <aside className="inspection">{mode==='results'?<><span className="eyebrow">MÉCANIQUE EXPÉRIMENTALE</span><h2>Résultats du panneau {panel}</h2>{latest?<><span className={'badge '+(resultContext(!!latest.current,unsaved).short==='courant'?'neutral':'warning')}>{resultContext(!!latest.current,unsaved).long}</span><div className="result-main"><strong>{number(results?.max_displacement_mm,5)}</strong><span>mm · déplacement maximal</span></div><dl><dt>Exécution</dt><dd>{runStatus(latest)}</dd><dt>{latest.study?'Convergence':'Contrôles élémentaires'}</dt><dd>{status[latest.numerical_status]??'Non évalué'}</dd><dt>Hypothèses du modèle</dt><dd>{assessmentTitle[results?.model_assessment?.status]??'Non évaluées'}</dd><dt>Qualification physique</dt><dd>Non évaluée</dd><dt>Équilibre forces</dt><dd>{number((results?.balance.relative_force_error??NaN)*100,3)} %</dd><dt>Équilibre moments</dt><dd>{number((results?.balance.relative_moment_error??NaN)*100,3)} %</dd><dt>Contraintes maximales</dt><dd>{number(results?.max_von_mises_MPa)} MPa</dd></dl>{view==='2d'&&<AssessmentCard value={results?.model_assessment}/>}<p className="helper">Les contraintes dépendent de la méthode d’extraction. Elles ne constituent pas un verdict de résistance.</p><button className="full" disabled={!native||!results} onClick={()=>invoke('open_report',{path:latest.report_path}).catch(e=>setError(String(e)))}>Ouvrir le rapport détaillé ↗</button></>:<p className="helper">Sélectionnez un calcul dans la liste 3D ou lancez-en un depuis la configuration mécanique.</p>}
 <div className="divider"/><h2>Historique conservé</h2>{data.runs.filter((r:Data)=>r.panel===panel).map((r:Data)=><button className={"history-row "+(sceneRun?.id===r.id?"selected":"")} key={r.id} disabled={busy} onClick={()=>{setRunChoice(r.id);setView("3d")}}><span>{r.solver} · t {number(r.data?.case?.thickness_mm)} mm · {new Date(r.created_utc).toLocaleDateString('fr-FR')}</span><strong>{number(r.results?.max_displacement_mm)} mm</strong><small>{number(r.results?.mass_kg)} kg · {resultContext(!!r.current,unsaved).long} · {runStatus(r)}{r.read_error?` · ${r.read_error}`:''}</small></button>)}</>:
 <><span className="eyebrow">CONTRÔLE GÉOMÉTRIQUE</span><h2>Points à examiner</h2>{selected?<><span className={'badge '+(selected.geometry_status==='rejected'?'danger':selected.findings.length?'warning':'neutral')}>{selected.geometry_status==='rejected'?'Géométrie refusée':selected.findings.length?selected.findings.length+' observation(s)':'Contrôles géométriques passés'}</span><div className="finding-list">{selected.findings.map((f:Data,i:number)=><button key={i} className={'finding '+(finding===f?'focused':'')} onClick={()=>{setFinding(f);setView('2d')}}><span>{f.severity==='error'?'●':'◐'} {f.code.replaceAll('_',' ')}</span><p>{f.message}</p><small>{f.position_mm?'Localiser sur le panneau ↗':'Observation globale'}</small></button>)}</div>{selected.findings.length===0&&<div className="quiet-state"><span>✓</span><p>Métal continu et contours contrôlés dans le périmètre pris en charge.</p></div>}<button className="full" disabled={!native||busy} onClick={()=>invoke('open_report',{path:selected.report_path}).catch(e=>setError(String(e)))}>Rapport géométrique ↗</button></>:<p className="helper">Les observations apparaîtront après l’analyse du motif.</p>}<div className="scope-note"><strong>Un dossier de revue</strong><p>Les règles atelier restent provisoires. Le maillage et la géométrie ne suffisent pas à vérifier la résistance d’un montage réel.</p></div></>}
 </aside></>}</main>}
 {palette&&<CommandPalette commands={commandList} onRun={runCommand} onClose={closePalette}/>}
 {trialsOpen&&<TrialDialog disabled={!native||busy} onPick={id=>{void startTrial(id);}} onClose={()=>setTrialsOpen(false)}/>}
 {debugOpen&&<DebugPanel onClose={()=>setDebugOpen(false)}/>}
 <footer className="statusbar"><div><span className={busy?'pulse':''}>●</span>{busy?messages.at(-1)??'Opération en cours…':messages.at(-1)??'Prêt · fichiers conservés localement'}</div>{busy&&<button onClick={()=>invoke('cancel').then(()=>setMessages(m=>[...m,'Annulation demandée ; nettoyage du calcul en cours…'])).catch(e=>setError(String(e)))}>Annuler</button>}<span>Expérimental · qualification physique non évaluée</span></footer>
 </div>
}
createRoot(document.getElementById('root')!).render(<App/>);
