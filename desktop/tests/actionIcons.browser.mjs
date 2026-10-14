/** Inspect rendered library icons separately from scientific SVG plots.
 * Does not mutate projects, storage or clipboard. Disabled contrast is excluded.
 */
export function auditActionIcons(root=document.body){
 for(const a of document.getAnimations())if(a.effect?.getComputedTiming().iterations!==Infinity)a.finish();
 const canvas=document.createElement('canvas');canvas.width=canvas.height=1;
 const ctx=canvas.getContext('2d',{willReadFrequently:true});
 const rgba=color=>{ctx.clearRect(0,0,1,1);ctx.fillStyle=color;ctx.fillRect(0,0,1,1);return [...ctx.getImageData(0,0,1,1).data].map((v,i)=>i===3?v/255:v);};
 const over=(a,b)=>a.slice(0,3).map((v,i)=>v*a[3]+b[i]*(1-a[3])).concat(1);
 const lum=c=>c.slice(0,3).map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4;}).reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
 const visible=e=>{for(let p=e;p;p=p.parentElement){const s=getComputedStyle(p);if(s.display==='none'||s.visibility!=='visible'||p.hidden||(p.tagName==='DIALOG'&&!p.open)||(p.tagName==='DETAILS'&&!p.open&&!p.querySelector(':scope>summary')?.contains(e)))return false;}return !!e.getBoundingClientRect().width;};
 const failures=[],icons=[];
 for(const e of root.querySelectorAll('[data-action-icon]')){
  if(!visible(e))continue;
  const name=e.dataset.actionIcon,rect=e.getBoundingClientRect(),button=e.closest('button'),label=button?.getAttribute('aria-label')??button?.textContent.trim();
  if(e.getAttribute('aria-hidden')!=='true'||e.getAttribute('focusable')!=='false')failures.push({name,reason:'decorative icon exposed to assistive technology'});
  const expectedSize=parseFloat(getComputedStyle(document.documentElement).fontSize)*16/13;
  if(Math.abs(rect.width-expectedSize)>.1||Math.abs(rect.height-expectedSize)>.1)failures.push({name,reason:'inconsistent icon size',width:rect.width,height:rect.height});
  if(button&&!label)failures.push({name,reason:'button missing accessible name'});
  let contrast=null;
  if(!e.closest(':disabled,[aria-disabled=true],[data-disabled]')){
   const parents=[];for(let p=e;p;p=p.parentElement)parents.push(p);
   let bg=[255,255,255,1],opacity=1;for(const p of parents.reverse()){const s=getComputedStyle(p);bg=over(rgba(s.backgroundColor),bg);opacity*=Number(s.opacity);}
   const color=rgba(getComputedStyle(e).color),fg=over([...color.slice(0,3),color[3]*opacity],bg),a=lum(fg),b=lum(bg);
   contrast=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);
   if(contrast<3)failures.push({name,reason:'icon contrast below 3',contrast});
  }
  const target=button?.classList.contains('app-icon-button')?button.getBoundingClientRect():null;
  if(target){const minimum=matchMedia('(max-width:720px),(pointer:coarse)').matches?44:36;if(target.width<minimum-.1||target.height<minimum-.1)failures.push({name,reason:'compact button too small',width:target.width,height:target.height});}
  icons.push({name,label:label??null,contrast,width:rect.width,height:rect.height,target:target?{width:target.width,height:target.height}:null});
 }
 return {theme:document.documentElement.classList.contains('dark')?'dark':'light',checked:icons.length,failures,icons};
}
