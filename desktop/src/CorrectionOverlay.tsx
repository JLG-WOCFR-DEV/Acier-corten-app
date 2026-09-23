import {useEffect,useRef,useState} from 'react';
import {invoke,isTauri} from '@tauri-apps/api/core';
import {screenToPanel} from './panelCoordinates';

type Data=Record<string,any>;
export default function CorrectionOverlay({width,height,panel,path,correction,bridgeWidth,radius,amount,native,busy,onPreview,onCommit}:{width:number;height:number;panel:number;path:string;correction:string;bridgeWidth:number;radius:number;amount:number;native:boolean;busy:boolean;onPreview:(value:Data|null)=>void;onCommit:(parameters:Data)=>void}){
 const host=useRef<HTMLDivElement>(null),request=useRef(0),timer=useRef<number|undefined>(undefined);
 const [zoom,setZoom]=useState(1),[pan,setPan]=useState({x:0,y:0}),[draft,setDraft]=useState<{x:number;y:number}|null>(null),[note,setNote]=useState('');
 useEffect(()=>()=>window.clearTimeout(timer.current),[]);
 useEffect(()=>{const plate=host.current?.parentElement;if(!plate)return;plate.style.setProperty('--plate-transform',`translate(${pan.x}px, ${pan.y}px) scale(${zoom})`);return()=>{plate.style.removeProperty('--plate-transform');};},[zoom,pan]);
 function frame(){const rect=host.current!.getBoundingClientRect();return {left:rect.left,top:rect.top,width:rect.width,height:rect.height,panelWidthMm:width,panelHeightMm:height,zoom,panX:pan.x,panY:pan.y};}
 function locate(event:React.PointerEvent){return screenToPanel(event.clientX,event.clientY,frame(),panel);}
 function parameters(point:{x:number;y:number},end=point){return {start:[draft?.x??point.x,draft?.y??point.y],end:[end.x,end.y],center:[point.x,point.y],width_mm:bridgeWidth,radius_mm:radius,amount_mm:amount};}
 function schedule(value:Data){
  const token=++request.current;window.clearTimeout(timer.current);
  if(!native||busy){setNote('Aperçu disponible dans l’application native.');return;}
  timer.current=window.setTimeout(()=>{void invoke<Data>('request',{payload:{operation:'preview_correction',path,panel,correction,parameters:value}}).then(answer=>{if(token===request.current)onPreview(answer);}).catch(error=>{if(token===request.current){onPreview(null);setNote(String(error));}});},80);
 }
 function down(event:React.PointerEvent){
  const point=locate(event);if(!point){setNote('Point hors du panneau : aucune correction créée.');onPreview(null);return;}
  setNote('');setDraft(point);event.currentTarget.setPointerCapture(event.pointerId);
  if(correction!=='bridge')schedule(parameters(point));
 }
 function move(event:React.PointerEvent){
  if(!draft||correction!=='bridge')return;const point=locate(event);
  if(!point){setNote('Le geste sort du panneau.');return;}
  setNote('');schedule(parameters(draft,point));
 }
 function up(event:React.PointerEvent){
  const point=locate(event);window.clearTimeout(timer.current);request.current++;
  if(!draft||!point){setDraft(null);return;}
  const value=parameters(correction==='bridge'?draft:point,point);
  setDraft(null);if(native&&!busy)onCommit(value);
 }
 return <div ref={host} className="correction-overlay" onPointerDown={down} onPointerMove={move} onPointerUp={up}>
  <div className="correction-tools" onPointerDown={event=>event.stopPropagation()}><button type="button" onClick={()=>setZoom(value=>Math.min(6,value*1.25))}>Zoom +</button><button type="button" onClick={()=>setZoom(value=>Math.max(.5,value/1.25))}>Zoom −</button><button type="button" onClick={()=>setPan(value=>({x:value.x+20,y:value.y}))}>Pan</button><button type="button" onClick={()=>{setZoom(1);setPan({x:0,y:0});}}>Cadrage</button></div>
  {note&&<p role="alert">{note}</p>}
 </div>;
}
