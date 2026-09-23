import {useEffect,useRef,useState} from 'react';
import {type Command,filterCommands} from './commands';

export default function CommandPalette({commands,onRun,onClose}:{commands:Command[];onRun:(id:string)=>void;onClose:()=>void}){
 const [query,setQuery]=useState(''),[index,setIndex]=useState(0);
 const input=useRef<HTMLInputElement>(null);
 const matches=filterCommands(commands,query);
 const chosen=matches[Math.min(index,Math.max(0,matches.length-1))];
 useEffect(()=>{input.current?.focus();},[]);
 useEffect(()=>{setIndex(0);},[query]);
 function run(command:Command|undefined){if(!command?.enabled)return;onClose();onRun(command.id);}
 return <div className="palette-backdrop" onMouseDown={onClose}><div role="dialog" aria-modal="true" aria-label="Commandes" className="palette" onMouseDown={event=>event.stopPropagation()}>
  <input ref={input} aria-label="Rechercher une commande" placeholder="Rechercher une action" value={query} onChange={event=>setQuery(event.target.value)} onKeyDown={event=>{
   if(event.key==='ArrowDown'){event.preventDefault();setIndex(value=>Math.min(matches.length-1,value+1));}
   if(event.key==='ArrowUp'){event.preventDefault();setIndex(value=>Math.max(0,value-1));}
   if(event.key==='Enter'){event.preventDefault();run(chosen);}
   if(event.key==='Escape'){event.preventDefault();onClose();}
  }}/>
  <ul role="listbox">{matches.length===0&&<li>Aucune commande</li>}{matches.map(command=><li key={command.id} role="option" aria-selected={command===chosen} aria-disabled={!command.enabled}><button disabled={!command.enabled} className={command===chosen?'selected':''} onClick={()=>run(command)}><span>{command.label}</span>{command.shortcut&&<small>{command.shortcut}</small>}{!command.enabled&&<em>{command.reason}</em>}</button></li>)}</ul>
 </div></div>;
}
