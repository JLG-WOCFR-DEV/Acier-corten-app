import {lazy,Suspense,useState} from 'react';
import {open} from '@tauri-apps/plugin-dialog';
import type {ViewData} from './plateGeometry';
import type {SharedCamera} from './Plate3D';
import {defaultThicknesses,measuredPoints,thicknessErrors,comparisonMatches,exportCapture} from './variantForm';
import {studiesForPanel} from './sessionState';

const Plate3D=lazy(()=>import('./Plate3D'));
type Data=Record<string,any>;
const number=(v:unknown,digits=4)=>typeof v==='number'&&Number.isFinite(v)?new Intl.NumberFormat('fr-FR',{maximumSignificantDigits:digits}).format(v):'—';
const labels:Record<string,string>={created:'Préparé',running:'En cours',completed:'Terminé',partial:'Partiel',failed:'Échoué',cancelled:'Annulé',interrupted:'Interrompu',unreadable:'Illisible',not_started:'Non démarrée',pending:'En attente',timed_out:'Délai dépassé'};
const supports:Record<string,string>={clamped_perimeter:'Pourtour encastré',clamped_bottom:'Bord inférieur encastré',simply_supported_perimeter:'Pourtour simplement appuyé'};

function Curve({title,rows,metric}:{title:string;rows:Data[];metric:string}){
 const points=measuredPoints(rows,metric);
 const missing=rows.filter(row=>!(row.status==='completed'&&!row.missing_reason&&typeof row[metric]==='number'));
 if(!points.length)return <p className="helper">{title} : aucun point calculé. {missing.map(row=>`${row.thickness_mm} mm — ${row.missing_reason||row.reason||row.status}`).join(' · ')}</p>;
 const width=280,height=120,minT=Math.min(...points.map(point=>point.thickness)),maxT=Math.max(...points.map(point=>point.thickness));
 const minV=Math.min(0,...points.map(point=>point.value)),maxV=Math.max(...points.map(point=>point.value));
 const x=(value:number)=>20+(width-36)*((maxT===minT?0.5:(value-minT)/(maxT-minT)));
 const y=(value:number)=>height-24-(height-40)*((maxV===minV?0.5:(value-minV)/(maxV-minV)));
 const line=points.map(point=>`${x(point.thickness)},${y(point.value)}`).join(' ');
 return <figure className="variant-curve"><figcaption>{title}</figcaption><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={title}><polyline points={line} fill="none" stroke="#985236" strokeWidth="2"/>{points.map(point=><circle key={point.thickness} cx={x(point.thickness)} cy={y(point.value)} r="3.5" fill="#243044"><title>{point.thickness} mm : {point.value}</title></circle>)}</svg><p>Points calculés seulement. Le segment est visuel et n’indique aucun optimum.</p>{missing.length>0&&<p>Absents : {missing.map(row=>`${number(row.thickness_mm)} mm (${row.missing_reason||row.reason||labels[row.status]||row.status})`).join(' · ')}</p>}</figure>;
}

export default function VariantStudyPanel({path,panel,solver,setSolver,mechanical,studies,native,busy,configurationReady,unsaved,perform}:{path:string;panel:number;solver:string;setSolver:(value:string)=>void;mechanical:Data;studies:Data[];native:boolean;busy:boolean;configurationReady:boolean;unsaved:boolean;perform:(payload:Data)=>Promise<Data|undefined>}){
 const [thicknesses,setThicknesses]=useState<number[]>(defaultThicknesses),[mode,setMode]=useState<'study'|'run'>('study');
 const [chosen,setChosen]=useState(''),[indexA,setIndexA]=useState(1),[indexB,setIndexB]=useState(2),[comparisonResult,setComparison]=useState<Data|null>(null);
 const [localScale,setLocalScale]=useState(false),[amplification,setAmplification]=useState(0),[field,setField]=useState('stress'),[camera,setCamera]=useState<SharedCamera|null>(null),[notice,setNotice]=useState(''),[contents,setContents]=useState<'light'|'complete'>('light');
 const errors=thicknessErrors(thicknesses);
 const panelStudies=studiesForPanel(studies,panel);
 const study=panelStudies.find(item=>item.id===(chosen||panelStudies.at(-1)?.id))??panelStudies.at(-1)??null;
 const active=study?.id??'';
 const comparison=comparisonMatches(comparisonResult,active,indexA,indexB)?comparisonResult:null;
 const contextCurrent=study?.configuration_matches_active??study?.revision_matches_active;
 const blocked=busy||unsaved;
 const levels=mode==='study'?mechanical.mesh.max_levels??4:1;
 const previewCost={variants:thicknesses.length,levels,maximum:thicknesses.length*levels};
 async function prepare(){if(errors.length||!configurationReady)return;const response=await perform({operation:'create_variant_study',path,panel,solver,mode,thicknesses});if(response?.variant_study_id){setChosen(response.variant_study_id);setComparison(null);setNotice('Lot figé. Aucun calcul n’a encore été lancé.');}}
 async function launch(){if(!active)return;setNotice('');const response=await perform({operation:'launch_variant_study',path,study:active});if(response?.variant_study_id)setChosen(response.variant_study_id);}
 async function resume(){if(!active)return;const response=await perform({operation:'resume_variant_study',path,study:active});if(response?.variant_study_id)setChosen(response.variant_study_id);}
 async function compare(){if(!active)return;const response=await perform({operation:'variant_comparison',path,study:active,index_a:indexA,index_b:indexB});if(response){setComparison(response);setAmplification(0);setField('stress');setCamera(null);}}
 async function exportStudy(){if(!active)return;const parent=await open({directory:true,multiple:false,title:'Dossier parent de l’export du lot'});if(typeof parent!=='string')return;const capture=exportCapture(comparison,camera,field,amplification,localScale);const response=await perform({operation:'export_variant_study',path,study:active,destination:parent+'/Epaisseurs-'+Date.now(),contents,capture});if(response?.directory)setNotice(`Export ${contents==='light'?'léger':'complet'} : ${response.directory}`);}
 function publish(owner:string,pose:{position:[number,number,number];target:[number,number,number]}){setCamera(current=>({...pose,owner,revision:(current?.revision??0)+1}));}
 const sharedMax=comparison?.superposition_allowed&&!localScale?comparison.shared_stress_max_MPa??null:null;
 return <section className="variant-layout" aria-label="Comparaison des épaisseurs">
  <div>
   <span className="eyebrow">MÊME TÔLE · PLUSIEURS ÉPAISSEURS</span><h2>Comparer les épaisseurs</h2>
   <p className="helper">Panneau {panel}. La configuration active reste inchangée : chaque épaisseur a son cas figé et ses propres calculs. Mode scientifique : étude de convergence. Le calcul isolé est exploratoire.</p>
   {!native&&<p className="helper">Aperçu navigateur : lecture seule. Le worker natif prépare et calcule le lot.</p>}
   {!configurationReady&&<p role="alert" className="view3d-warning">Enregistrez puis analysez vos réglages dans les onglets Configuration mécanique et Motif avant de préparer un lot. Les réglages non enregistrés ne sont jamais envoyés au calcul.</p>}
   {thicknesses.map((value,index)=><label className="field" key={index}><span>Épaisseur {index+1}</span><div><input aria-label={`Épaisseur ${index+1}`} type="number" min={0} step="any" value={Number.isFinite(value)?value:''} onChange={event=>{const next=[...thicknesses];next[index]=event.target.valueAsNumber;setThicknesses(next);}}/><small>mm</small></div></label>)}
   <div className="form-pair"><button disabled={thicknesses.length>=8} onClick={()=>setThicknesses(values=>[...values,Number((values.at(-1)??1)+1)])}>Ajouter</button><button disabled={thicknesses.length<=2} onClick={()=>setThicknesses(values=>values.slice(0,-1))}>Retirer</button></div>
   {errors.map(error=><p className="helper" role="alert" key={error}>{error}</p>)}
   <label className="field"><span>Solveur explicite</span><select aria-label="Solveur du lot" value={solver} onChange={event=>setSolver(event.target.value)}><option value="aster">Code_Aster</option><option value="calculix">CalculiX</option></select></label>
   <label className="field"><span>Mode</span><select aria-label="Mode du lot" value={mode} onChange={event=>setMode(event.target.value as 'study'|'run')}><option value="study">Étude de convergence</option><option value="run">Calcul isolé exploratoire</option></select></label>
   <p className="helper">Coût maximal : {previewCost.variants} variantes × {previewCost.levels} niveau{previewCost.levels>1?'x':''} autorisé{previewCost.levels>1?'s':''} = {previewCost.maximum} calcul{previewCost.maximum>1?'s':''}. Limites solveur inchangées : {number(mechanical.resources.cpus)} CPU, {number(mechanical.resources.memory_mb)} Mio, {number(mechanical.resources.timeout_seconds)} s. Délai Gmsh distinct : {number(mechanical.mesh.timeout_seconds)} s.</p>
   <p className="helper">Appui : {supports[mechanical.support]??mechanical.support}. Pression {number(mechanical.loads.pressure_MPa)} MPa. Gravité [{mechanical.loads.gravity_m_s2.map((value:number)=>number(value)).join(' ; ')}] m/s². E {number(mechanical.material.E_MPa)} MPa, ν {number(mechanical.material.poisson)}, ρ {number(mechanical.material.density_kg_m3)} kg/m³. {mechanical.material.yield_strength_MPa?`fy ${number(mechanical.material.yield_strength_MPa)} MPa de ${number(mechanical.material.yield_thickness_min_mm)} à ${number(mechanical.material.yield_thickness_max_mm)} mm.`:'fy non renseignée.'}</p>
   <button className="full" disabled={!native||blocked||!configurationReady||errors.length>0} onClick={prepare}>Préparer le lot figé</button>
   <button className="primary full" disabled={!native||blocked||!active||study?.execution_status!=='created'} onClick={launch}>Lancer les calculs</button>
   <button className="full" disabled={!native||blocked||!['partial','failed','cancelled','interrupted'].includes(study?.execution_status)} onClick={resume}>Reprendre explicitement</button>
   {panelStudies.length>0&&<label className="field"><span>Lot du panneau {panel}</span><select aria-label="Lot d’épaisseurs" value={active} onChange={event=>{setChosen(event.target.value);setComparison(null);}}>{panelStudies.map(item=><option value={item.id} key={item.id}>{item.thicknesses_mm?.join(' / ')??item.id} mm · {item.solver} · {labels[item.execution_status]??item.execution_status}</option>)}</select></label>}
   {studies.length>0&&panelStudies.length===0&&<p className="helper">Aucun lot n’est enregistré pour le panneau {panel}. Les lots des autres panneaux restent dans le projet et ne sont pas affichés ici.</p>}
   {notice&&<p className="helper">{notice}</p>}
  </div>
  <div>
   {!study?<p className="helper">Préparez un lot pour figer la géométrie, les appuis et les charges. Le lancement est une action séparée.</p>:<>
    {contextCurrent===false&&<p className="view3d-warning">La géométrie ou les paramètres mécaniques ont changé depuis ce lot. Le lot figé reste celui qui a été calculé.</p>}
    <p className="helper">Panneau calculé : {study.panel} · solveur : {study.solver} · pression figée : {number(study.context?.loads?.pressure_MPa)} MPa.</p>
    <p className="helper">Exécution du lot : {labels[study.execution_status]??study.execution_status}. Lot complet : {study.batch_complete?'oui':'non'}. Vérification numérique : par variante. Qualification physique : non évaluée. {study.reason??''}</p>
    {study.estimate&&<p className="helper">Coût figé à la préparation : {study.estimate.maximum_solver_runs} calculs au maximum, {study.estimate.solver_cpus} CPU, {study.estimate.solver_memory_mb} Mio, {study.estimate.solver_timeout_seconds} s solveur, {study.estimate.mesh_timeout_seconds} s maillage.</p>}
    <div className="variant-table-wrap"><table className="variant-table"><thead><tr><th></th><th>t mm</th><th>Exécution</th><th>Masse kg</th><th>Poids N</th><th>U mm</th><th>Uz min</th><th>Uz max</th><th>σVM MPa</th><th>σ/fy</th><th>Numérique</th></tr></thead><tbody>
     {(study.variants??[]).map((row:Data)=><tr key={row.index}><td><label><input type="radio" name="variant-a" checked={indexA===row.index} onChange={()=>setIndexA(row.index)} aria-label={`Variante A ${row.thickness_mm} mm`}/> A</label> <label><input type="radio" name="variant-b" checked={indexB===row.index} onChange={()=>setIndexB(row.index)} aria-label={`Variante B ${row.thickness_mm} mm`}/> B</label></td><td>{number(row.thickness_mm)}</td><td>{labels[row.status]??row.status}{row.reason?` — ${row.reason}`:''}</td><td>{number(row.mass_kg)}</td><td>{number(row.reference_weight_N)}</td><td>{number(row.max_displacement_mm,5)}</td><td>{number(row.min_uz_mm,5)}</td><td>{number(row.max_uz_mm,5)}</td><td>{number(row.max_von_mises_MPa)}{row.stress_method?` · ${row.stress_method}`:''}</td><td>{row.yield_ratio==null?row.yield_reason??'absent':number(row.yield_ratio)}</td><td>{labels[row.numerical_status]??row.numerical_status??'—'}</td></tr>)}
    </tbody></table></div>
    <div className="variant-curves"><Curve title="Épaisseur → masse" rows={study.variants??[]} metric="mass_kg"/><Curve title="Épaisseur → déplacement maximal" rows={study.variants??[]} metric="max_displacement_mm"/><Curve title="Épaisseur → contrainte maximale" rows={study.variants??[]} metric="max_von_mises_MPa"/></div>
    <div className="form-pair"><button disabled={!native||blocked||indexA===indexB} onClick={compare}>Comparer A et B</button><label className="field"><span>Dossier exporté</span><select aria-label="Contenu du dossier exporté" value={contents} onChange={event=>setContents(event.target.value as 'light'|'complete')}><option value="light">Léger · cas, géométrie, tableau</option><option value="complete">Complet · avec les résultats retenus</option></select></label></div>
    <button disabled={!native||blocked} onClick={exportStudy}>Exporter le dossier autonome</button>
    <p className="helper">Le dossier se relit sans le projet. Une capture n’est jointe que si une comparaison est affichée, et elle ne prouve pas la convergence.</p>
    {comparison&&<div className="variant-comparison">{comparison.superposition_allowed?<><p className="helper">{comparison.calculation_policy} {comparison.shared_scale_note} {comparison.yield_comparison_reason}</p><label className="check"><input type="checkbox" checked={localScale} onChange={event=>setLocalScale(event.target.checked)}/>Échelle de contraintes locale, annoncée comme un choix d’affichage</label><div className="view3d-options"><button onClick={()=>setAmplification(0)}>Non déformée · les deux vues</button><button onClick={()=>setAmplification(1)}>Déformée réelle ×1 · les deux vues</button></div><div className="variant-views">{comparison.views?.map((view:ViewData,position:number)=><Suspense key={view.thickness_mm??position} fallback={<div className="view3d-loading">Chargement de la vue…</div>}><Plate3D data={{...view,panel:study.panel,current:contextCurrent!==false}} unsaved={unsaved} viewId={position===0?'A':'B'} colorMaximum={sharedMax} amplification={amplification} onAmplification={setAmplification} fieldValue={field} onField={setField} camera={camera} onCamera={pose=>publish(position===0?'A':'B',pose)} yieldComparison={comparison.yield_comparison_allowed}/></Suspense>)}</div></>:<div role="alert"><strong>Superposition refusée</strong><ul>{comparison.differences?.map((item:string)=><li key={item}>{item}</li>)}</ul><p className="helper">Les variantes restent lisibles dans le tableau. Aucune échelle commune n’est appliquée.</p></div>}</div>}
   </>}
  </div>
 </section>;
}
