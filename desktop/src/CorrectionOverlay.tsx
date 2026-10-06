import {errorMessage} from './actionableError';
import {useEffect,useRef,useState} from 'react';
import {invoke,isTauri} from '@tauri-apps/api/core';
import {screenToPanel} from './panelCoordinates';
import {createQueue,enqueue,finishDrag,gestureContext,invalidate,nudge,settle} from './correctionGesture';

type Data=Record<string,any>;
type Point={x:number;y:number};
type Points={x:number;y:number;x2:number;y2:number;width:number;radius:number;amount:number};
export default function CorrectionOverlay({width,height,panel,path,correction,points,bridgeWidth,radius,amount,native,busy,onPreview,onCommit,onPoints}:{width:number;height:number;panel:number;path:string;correction:string;points:Points;bridgeWidth:number;radius:number;amount:number;native:boolean;busy:boolean;onPreview:(value:Data|null)=>void;onCommit:(parameters:Data)=>void;onPoints:(points:Partial<Points>)=>void}){
 const host=useRef<HTMLDivElement>(null),timer=useRef<number|undefined>(undefined),dropped=useRef(false),committed=useRef(false);
 const preview=useRef(onPreview);preview.current=onPreview;
 const queue=useRef(createQueue(gestureContext(path,panel,correction)));
 const [zoom,setZoom]=useState(1),[pan,setPan]=useState({x:0,y:0}),[draft,setDraft]=useState<Point|null>(null),[end,setEnd]=useState<Point|null>(null),[note,setNote]=useState('');
 const context=gestureContext(path,panel,correction);
 function drop(message=''){
  dropped.current=true;window.clearTimeout(timer.current);
  queue.current=invalidate(queue.current);setDraft(null);setEnd(null);preview.current(null);setNote(message);
 }
 useEffect(()=>()=>{window.clearTimeout(timer.current);queue.current=invalidate(queue.current);},[]);
 useEffect(()=>{if(queue.current.context===context)return;drop();queue.current=invalidate(queue.current,context);},[context]);
 useEffect(()=>{if(busy)drop(draft?'Opération en cours : le geste est annulé.':'');},[busy]);
 useEffect(()=>{
  if(!draft)return;
  function onKey(event:KeyboardEvent){if(event.key==='Escape'){event.preventDefault();drop('Geste annulé.');}}
  window.addEventListener('keydown',onKey);return()=>window.removeEventListener('keydown',onKey);
 },[draft]);
 useEffect(()=>{const plate=host.current?.parentElement;if(!plate)return;plate.style.setProperty('--plate-transform',`translate(${pan.x}px, ${pan.y}px) scale(${zoom})`);plate.style.setProperty('--correction-zoom',String(zoom));return()=>{plate.style.removeProperty('--plate-transform');plate.style.removeProperty('--correction-zoom');};},[zoom,pan]);
 function frame(){const rect=host.current!.getBoundingClientRect();return {left:rect.left,top:rect.top,width:rect.width,height:rect.height,panelWidthMm:width,panelHeightMm:height,zoom,panX:pan.x,panY:pan.y};}
 function locate(event:React.PointerEvent){return screenToPanel(event.clientX,event.clientY,frame(),panel);}
 function parameters(point:Point,other=point){return {start:[draft?.x??point.x,draft?.y??point.y],end:[other.x,other.y],center:[point.x,point.y],width_mm:bridgeWidth,radius_mm:radius,amount_mm:amount};}
 function dispatch(body:unknown,generation:number){
  void invoke<Data>('request',{payload:{operation:'preview_correction',path,panel,correction,parameters:body}}).then(answer=>{
    const settled=settle(queue.current,generation);queue.current=settled.queue;
    if(!settled.accept)return;preview.current(answer);
    if(settled.send)dispatch(settled.send,queue.current.generation);
  }).catch(error=>{
    const settled=settle(queue.current,generation);queue.current=settled.queue;
    if(!settled.accept)return;preview.current(null);setNote(errorMessage(error));
  });
 }
 function schedule(value:Data){
  if(!native||busy){setNote(native?'Opération en cours : aperçu différé.':'Aperçu disponible dans l’application native.');return;}
  window.clearTimeout(timer.current);
  timer.current=window.setTimeout(()=>{
    const queued=enqueue(queue.current,context,value);queue.current=queued.queue;
    if(queued.send)dispatch(queued.send,queued.queue.generation);
  },80);
 }
 function down(event:React.PointerEvent){
  if((event.target as HTMLElement).closest('.correction-tools, .correction-handle'))return;
  const point=locate(event);if(!point){setNote('Point hors du panneau : aucune correction créée.');preview.current(null);return;}
  dropped.current=false;committed.current=false;setNote('');setDraft(point);setEnd(point);event.currentTarget.setPointerCapture(event.pointerId);
  if(correction!=='bridge')schedule(parameters(point));
 }
 function move(event:React.PointerEvent){
  if(!draft||correction!=='bridge'||dropped.current)return;const point=locate(event);
  if(!point){setNote('Le geste sort du panneau.');return;}
  setNote('');setEnd(point);schedule(parameters(draft,point));
 }
 function up(event:React.PointerEvent){
  const point=locate(event);window.clearTimeout(timer.current);queue.current=invalidate(queue.current);
  const decision=finishDrag(dropped.current,!!draft&&!!point);
  dropped.current=false;setDraft(null);setEnd(null);
  if(decision!=='commit'||!point||committed.current)return;
  committed.current=true;
  const origin=draft??point;
  const value=parameters(correction==='bridge'?origin:point,point);
  onPoints(correction==='bridge'?{x:value.start[0],y:value.start[1],x2:value.end[0],y2:value.end[1]}:{x:value.center[0],y:value.center[1]});
  if(native&&!busy)onCommit(value);
 }
 function onHandleKey(event:React.KeyboardEvent,which:'start'|'end'|'center'){
  if(event.key==='Escape'){event.preventDefault();drop('Geste annulé.');return;}
  if(event.key==='Enter'){
    event.preventDefault();
    if(committed.current||!native||busy)return;committed.current=true;
    const value={start:[points.x,points.y],end:[points.x2,points.y2],center:[points.x,points.y],width_mm:bridgeWidth,radius_mm:radius,amount_mm:amount};
    onCommit(value);return;
  }
  const current=which==='end'?{x:points.x2,y:points.y2}:{x:points.x,y:points.y};
  const moved=nudge(current,event.key,event.shiftKey?10:1,width,height);
  if(!moved)return;event.preventDefault();
  onPoints(which==='end'?{x2:moved.x,y2:moved.y}:{x:moved.x,y:moved.y});
 }
 const start=draft??{x:points.x,y:points.y},arrival=end??{x:points.x2,y:points.y2};
 const mark=Math.max(width,height)/45;
 return <div ref={host} className="correction-overlay" onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={()=>drop('Geste annulé.')}>
  <div className="correction-tools" onPointerDown={event=>event.stopPropagation()}><button type="button" onClick={()=>setZoom(value=>Math.min(6,value*1.25))}>Zoom +</button><button type="button" onClick={()=>setZoom(value=>Math.max(.5,value/1.25))}>Zoom −</button><button type="button" onClick={()=>setPan(value=>({x:value.x+20,y:value.y}))}>Pan</button><button type="button" onClick={()=>{setZoom(1);setPan({x:0,y:0});}}>Cadrage</button></div>
  <svg className="correction-handles" viewBox={`0 0 ${width} ${height}`} role="group" aria-label="Poignées de correction">
   {correction==='bridge'&&<line x1={start.x} y1={start.y} x2={arrival.x} y2={arrival.y}/>}
   {correction==='thicken'&&<circle className="zone" cx={start.x} cy={start.y} r={radius}/>}
   <circle className="correction-handle" tabIndex={0} role="button" aria-label={correction==='bridge'?'Départ du pont':correction==='thicken'?'Centre de la zone':'Évidement'} cx={start.x} cy={start.y} r={mark} onKeyDown={event=>onHandleKey(event,'start')}/>
   {correction==='bridge'&&<circle className="correction-handle" tabIndex={0} role="button" aria-label="Arrivée du pont" cx={arrival.x} cy={arrival.y} r={mark} onKeyDown={event=>onHandleKey(event,'end')}/>}
   {correction==='bridge'&&<text x={(start.x+arrival.x)/2} y={(start.y+arrival.y)/2}>{bridgeWidth} mm</text>}
  </svg>
  {note&&<p role="alert">{note}</p>}
 </div>;
}
