import {useEffect,useRef,useState} from 'react';
import {type Command,filterCommands} from './commands';

export default function CommandPalette({commands,onRun,onClose}:{commands:Command[];onRun:(id:string)=>void;onClose:()=>void}){
 const [query,setQuery]=useState(''),[index,setIndex]=useState(0);
 const input=useRef<HTMLInputElement>(null);
 const dialog=useRef<HTMLDialogElement>(null);
 const matches=filterCommands(commands,query);
 const chosen=matches[Math.min(index,Math.max(0,matches.length-1))];
 useEffect(()=>{const element=dialog.current;const previous=document.activeElement as HTMLElement|null;element?.showModal();input.current?.focus();return()=>{element?.close();previous?.focus();};},[]);
 useEffect(()=>{setIndex(0);},[query]);
 function run(command:Command|undefined){if(!command?.enabled)return;onClose();onRun(command.id);}
 return <dialog ref={dialog} aria-label="Commandes" className="palette command-dialog" onCancel={event=>{event.preventDefault();onClose();}} onKeyDown={event=>{
  if(event.key!=='Tab')return;
  const targets=[...event.currentTarget.querySelectorAll<HTMLElement>('input,button:not(:disabled)')].filter(element=>element.getClientRects().length);
  const first=targets[0],last=targets.at(-1);
  if(event.shiftKey&&document.activeElement===first){event.preventDefault();last?.focus();}
  if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first?.focus();}
 }} onClick={event=>{if(event.target===event.currentTarget){const box=event.currentTarget.getBoundingClientRect();if(event.clientX<box.left||event.clientX>box.right||event.clientY<box.top||event.clientY>box.bottom)onClose();}}}>
  <input ref={input} aria-label="Rechercher une commande" placeholder="Rechercher une action" value={query} onChange={event=>setQuery(event.target.value)} onKeyDown={event=>{
   if(event.key==='ArrowDown'){event.preventDefault();setIndex(value=>Math.min(matches.length-1,value+1));}
   if(event.key==='ArrowUp'){event.preventDefault();setIndex(value=>Math.max(0,value-1));}
   if(event.key==='Enter'){event.preventDefault();run(chosen);}
   if(event.key==='Escape'){event.preventDefault();onClose();}
  }}/>
  <ul>{matches.length===0&&<li>Aucune commande</li>}{matches.map(command=><li key={command.id}><button disabled={!command.enabled} className={command===chosen?'selected':''} onClick={()=>run(command)}><span>{command.label}</span>{command.shortcut&&<small>{command.shortcut}</small>}{!command.enabled&&<em>{command.reason}</em>}</button></li>)}</ul>
  <button className="dialog-close" onClick={onClose}>Fermer</button>
 </dialog>;
}
