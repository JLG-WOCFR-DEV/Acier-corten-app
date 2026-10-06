import {ArrowLeft,ChevronRight,Copy,Download,FileInput,Focus,FolderOpen,Library,Pause,Pin,PinOff,Play,Plus,RotateCcw,Save,ScanLine,Search,Sparkles,Trash2,Wrench,X} from 'lucide-react';
import {useCallback,useState,type ButtonHTMLAttributes} from 'react';
import {Button} from './components/ui/button';
import {Tooltip,TooltipContent,TooltipProvider,TooltipTrigger} from './components/ui/tooltip';
import './actionIcon.css';

const icons={back:ArrowLeft,next:ChevronRight,copy:Copy,download:Download,import:FileInput,frame:Focus,open:FolderOpen,library:Library,tools:Wrench,pause:Pause,pin:Pin,unpin:PinOff,play:Play,create:Plus,reset:RotateCcw,save:Save,check:ScanLine,search:Search,prompt:Sparkles,remove:Trash2,close:X};
export type ActionIconName=keyof typeof icons;
/** Decorative library SVG: the button's text or accessible label names the action. */
export function ActionIcon({name}:{name:ActionIconName}){
 const Icon=icons[name];
 return <Icon className="action-icon size-4" data-action-icon={name} aria-hidden="true" focusable="false"/>;
}

type IconButtonProps=Omit<ButtonHTMLAttributes<HTMLButtonElement>,'children'|'aria-label'|'title'|'type'> & {label:string;icon:ActionIconName};
export function IconButton({label,icon,className='',...props}:IconButtonProps){
 const [container,setContainer]=useState<HTMLElement|null>(null);
 const ref=useCallback((node:HTMLButtonElement|null)=>{setContainer(node?.closest('dialog')??null);},[]);
 // A body portal would sit behind a native dialog's top layer. Keep its tooltip
 // in that dialog, while non-modal buttons retain the default body portal.
 return <TooltipProvider delay={250}><Tooltip><TooltipTrigger disabled={props.disabled} render={<Button {...props} ref={ref} type="button" variant="outline" size="icon-lg" className={`app-icon-button ${className}`} aria-label={label}/> }><ActionIcon name={icon}/></TooltipTrigger><TooltipContent role="tooltip" container={container??undefined} side="bottom">{label}</TooltipContent></Tooltip></TooltipProvider>;
}
