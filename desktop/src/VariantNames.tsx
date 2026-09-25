import {useState} from 'react';

type Data=Record<string,any>;
export default function VariantNames({study,path,disabled,perform,onCopy}:{study:Data;path:string;disabled:boolean;perform:(payload:Data)=>Promise<Data|undefined>;onCopy:(id:string)=>void}){
 disabled=disabled||!!study.identity?.read_error;
 const [name,setName]=useState(study.name??`Épaisseurs — panneau ${study.panel}`);
 const [names,setNames]=useState<Record<string,string>>(()=>Object.fromEntries(study.variants.map((row:Data)=>[String(row.index),row.name??`Tôle ${row.thickness_mm} mm`])));
 const valid=[name,...Object.values(names)].every(v=>v.trim().length>0&&v.length<=120&&!/[\u0000-\u001f]/.test(v));
 async function save(){await perform({operation:'rename_variant_study',path,study:study.id,expected_version:study.identity?.version??0,names:{name,variants:names}});}
 async function history(direction:number){await perform({operation:'variant_names_history',path,study:study.id,expected_version:study.identity?.version??0,direction});}
 async function copy(){const response=await perform({operation:'duplicate_variant_study',path,study:study.id});if(response?.variant_study_id)onCopy(response.variant_study_id);}
 return <details className="variant-names"><summary>Nommer ou dupliquer ce lot</summary>
  {study.identity?.read_error&&<p role="alert">Noms conservés mais illisibles : {study.identity.read_error}. Les données mécaniques gardent leurs propres contrôles.</p>}
  <p className="helper">Les noms sont enregistrés séparément du calcul. Annuler/rétablir agit uniquement sur les noms enregistrés. La copie reprend les entrées figées, sans résultats.</p>
  <form onSubmit={event=>{event.preventDefault();void save()}}>
   <label className="field"><span>Nom du lot</span><input maxLength={120} value={name} disabled={disabled} onChange={e=>setName(e.target.value)}/></label>
   {study.variants.map((row:Data)=><label className="field" key={row.index}><span>Nom de la variante {row.thickness_mm} mm</span><input maxLength={120} value={names[String(row.index)]} disabled={disabled} onChange={e=>setNames({...names,[String(row.index)]:e.target.value})}/></label>)}
   <p className="helper">Appliquez les noms avant de changer de lot ou d’onglet.</p>
   <div className="issue-actions"><button disabled={disabled||!valid}>Appliquer les noms</button><button type="button" disabled={disabled||!study.identity?.can_undo} onClick={()=>history(-1)}>Annuler les noms</button><button type="button" disabled={disabled||!study.identity?.can_redo} onClick={()=>history(1)}>Rétablir les noms</button></div>
  </form>
  <button className="full" disabled={disabled||study.execution_status==='running'} onClick={copy}>Créer une copie indépendante · sans calcul</button>
 </details>;
}
