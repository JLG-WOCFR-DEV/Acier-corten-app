import {useEffect, useRef, useState, type CSSProperties} from 'react';
import {motifCatalog, motifImage} from './motifLibrary';
import type {Motif} from './motifCatalog';
import {motifMass,motifOptionsValid,type MotifOptions} from './motifProperties';
import './motifGallery.css';

import LocalProjects,{type Draft} from './LocalProjects';
export type {Draft} from './LocalProjects';
const families: Record<Motif['family'], string> = {botanical:'Végétal',geometric:'Géométrique',linear:'Lignes',triptych:'Triptyque',reference:'Référence'};

export default function MotifGallery({native,busy,onPick,onImport,onClose,drafts,onOpenDraft,onDemo,onVariantDemo,onRamuresDemo,onRefreshDrafts,perform}: {
  native:boolean; busy:boolean; onPick:(id:string,options:MotifOptions)=>void; onImport:()=>void; onClose?:()=>void;
  drafts:Draft[]; onOpenDraft:(path:string)=>void; onDemo:()=>void; onVariantDemo?:()=>void; onRamuresDemo?:()=>void; onRefreshDrafts?:()=>void; perform?:(payload:Record<string,any>)=>Promise<Record<string,any>|undefined>;
}) {
  const [family,setFamily]=useState('all'),[collection,setCollection]=useState('atelier'),[ambience,setAmbience]=useState(false);
  const [thickness,setThickness]=useState(3),[density,setDensity]=useState(7850);
  const options={thickness_mm:thickness,density_kg_m3:density},valid=motifOptionsValid(options);
  const mass=(row:Motif)=>{const value=motifMass(row,options);return value===null?'Non disponible':fmt(value)+' kg'};
  const parameter=(value:number)=>new Intl.NumberFormat('fr-FR',{maximumSignificantDigits:6}).format(value);
  const technical=collection==='technical';
  const inCollection=(row:Motif)=>technical?row.category==='technical':row.category==='decorative'&&(row.collection??'examples')===collection;
  const fmt=(value:number)=>new Intl.NumberFormat('fr-FR',{maximumFractionDigits:1}).format(value);
  function picture(row:Motif,detail=false){const staged=ambience&&row.source.endsWith('.svg');return <div className={'motif-picture'+(staged?' is-scene':'')+(detail?' is-detail':'')}><img src={motifImage(row)} alt={(staged?'Ambiance schématique : ':'Découpe : ')+row.title} loading="lazy"/>{staged&&<span aria-hidden="true" className="scene-metal" style={{'--motif-aspect':(row.panelWidthMm*row.panels+(row.panels-1)*30)/row.panelHeightMm,maskImage:`url("${motifImage(row)}")`,WebkitMaskImage:`url("${motifImage(row)}")`} as CSSProperties}/>}</div>}
  const [selected,setSelected]=useState<Motif|null>(null);
  const title=useRef<HTMLHeadingElement>(null);
  useEffect(()=>{title.current?.focus({preventScroll:true});},[]);
  const detailTitle=useRef<HTMLHeadingElement>(null), detailPanel=useRef<HTMLElement>(null), selectionReturn=useRef<HTMLElement|null>(null);
  function selectMotif(row:Motif){selectionReturn.current=document.activeElement instanceof HTMLElement?document.activeElement:null;setSelected(row)}
  function closeDetail(){setSelected(null);selectionReturn.current?.focus()}
  useEffect(()=>{
    if(!selected)return;
    detailTitle.current?.focus({preventScroll:true});
    detailPanel.current?.scrollIntoView({block:'nearest'});
    function onKey(event:KeyboardEvent){
      if(event.key!=='Escape'||event.altKey||event.ctrlKey||event.metaKey)return;
      const target=event.target;
      if(target instanceof Element&&target.closest('dialog,[role="dialog"]'))return;
      event.preventDefault();
      event.stopPropagation();
      closeDetail();
    }
    window.addEventListener('keydown',onKey,true);
    return()=>window.removeEventListener('keydown',onKey,true);
  },[selected]);
  const entries=motifCatalog.entries.filter(row=>inCollection(row)&&(family==='all'||row.family===family));
  const availableFamilies=[...new Set(motifCatalog.entries.filter(row=>inCollection(row)).map(row=>row.family))];
  return <main className="motif-library">
    <header className="library-heading"><div><p className="library-kicker">LA BIBLIOTHÈQUE</p><h1 ref={title} tabIndex={-1}>Un motif pour commencer.</h1><p>Explorez les découpes, puis ouvrez votre propre copie dans l’atelier.</p></div>
      <div className="library-actions">{native&&drafts.length>0&&<a href="#local-projects-title">Vos projets ({drafts.length})</a>}{onClose&&<button onClick={onClose}>Retour à l’atelier</button>}<button disabled={!native||busy} onClick={onImport}>Importer mon fichier…</button></div>
    </header>
    {!native&&<p className="library-browser-note">Aperçu navigateur : explorez les motifs ici ; créez et conservez vos projets dans l’application installée.</p>}
    {(!native||onRamuresDemo)&&<details className="library-examples"><summary>Explorer les démonstrations et résultats 3D</summary><div>{!native&&<><button onClick={onDemo}>Voir un projet de démonstration</button>{onVariantDemo&&<button onClick={onVariantDemo}>Comparer des épaisseurs · démo</button>}</>}{onRamuresDemo&&<button onClick={onRamuresDemo}>Ramures · étude et vue 3D</button>}</div><p>Résultats conservés en lecture seule, indépendants de votre projet.</p></details>}
    <div className="library-toolbar"><div role="group" aria-label="Collection">{[['atelier','Collection atelier'],['examples','Exemples historiques'],['technical','Tests techniques']].map(([id,label])=><button key={id} aria-pressed={collection===id} onClick={()=>{setCollection(id);setFamily('all');setSelected(null)}}>{label}</button>)}</div><label>Famille <select value={family} onChange={e=>{setFamily(e.target.value);setSelected(null)}}><option value="all">Toutes les familles</option>{availableFamilies.map(key=><option key={key} value={key}>{families[key]}</option>)}</select></label><span aria-live="polite">{entries.length} motifs</span></div>
    <div className="library-preview-options" role="group" aria-label="Présentation des motifs"><button aria-pressed={!ambience} onClick={()=>setAmbience(false)}>Silhouettes</button><button aria-pressed={ambience} onClick={()=>setAmbience(true)}>En situation</button><span>{ambience?'Ambiance schématique, silhouette issue du SVG exact.':'Noir : métal conservé · clair : ajourage.'}</span></div>
    <fieldset className="library-material"><legend>Épaisseur et masse des motifs</legend><label>Épaisseur (mm)<input aria-label="Épaisseur dans la bibliothèque" type="number" min="0.000001" step="any" value={Number.isFinite(thickness)?thickness:''} onChange={event=>setThickness(event.target.valueAsNumber)}/></label><label>Masse volumique (kg/m³)<input aria-label="Masse volumique dans la bibliothèque" type="number" min="0.000000000001" step="any" value={Number.isFinite(density)?density:''} onChange={event=>setDensity(event.target.valueAsNumber)}/></label><button onClick={()=>{setThickness(3);setDensity(7850)}}>Réinitialiser</button><details><summary>Acier expérimental · comprendre la masse affichée</summary><p>7 850 kg/m³ par défaut. Modifier la densité ne sélectionne pas une nuance ni sa résistance. Ces valeurs seront conservées dans votre nouvelle copie.</p></details>{!valid&&<p role="alert">Saisissez une épaisseur et une masse volumique positives et finies. La création est indisponible tant que ces valeurs sont invalides.</p>}</fieldset>
    {technical&&<p className="library-notice">Cas de référence et défauts volontaires pour tester les contrôles. Ces exemples ne constituent pas des modèles prêts à fabriquer.</p>}
    <div className={'library-content'+(selected?' has-selection':'')}>
      <ul className="motif-grid">{entries.map(row=><li key={row.id}><article className={'motif-card'+(selected?.id===row.id?' is-selected':'')}>
        <button className="motif-image-button" aria-label={'Voir '+row.title} aria-pressed={selected?.id===row.id} onClick={()=>selectMotif(row)}>{picture(row)}<span>{row.panels>1?row.panels+' panneaux':'1 panneau'}</span></button>
        <div className="motif-caption"><p>{families[row.family]}</p><h2>{row.title}</h2><span>{row.panelWidthMm} × {row.panelHeightMm} mm / panneau</span>{row.reference&&<span className="motif-properties">{fmt(row.reference.openAreaPercent)} % ajouré · {mass(row)}{row.panels>1?' au total':''}<small>{valid?`À ${parameter(thickness)} mm · ${parameter(density)} kg/m³`:'Paramètres à corriger'}</small></span>}<button disabled={busy||(native&&!valid)} onClick={()=>native?onPick(row.id,options):selectMotif(row)}>{native?'Utiliser ce motif':'Voir le motif'} <span aria-hidden="true">↗</span></button></div>
      </article></li>)}</ul>
      {selected&&<aside ref={detailPanel} className="motif-detail" aria-label={'Aperçu de '+selected.title}><div className="detail-heading"><h2 ref={detailTitle} tabIndex={-1}>{selected.title}</h2><button onClick={closeDetail} aria-label="Fermer l’aperçu">×</button></div><div className="detail-body">{picture(selected,true)}{selected.reference&&<dl><dt>Ajourage</dt><dd>{fmt(selected.reference.openAreaPercent)} %</dd><dt>Masse du métal{selected.panels>1?' · ensemble':''}</dt><dd>{mass(selected)}</dd><dt>Épaisseur choisie</dt><dd>{valid?parameter(thickness):'—'} mm</dd><dt>Masse volumique</dt><dd>{valid?parameter(density):'—'} kg/m³</dd><dt>Géométrie de référence</dt><dd>{selected.reference.geometryStatus==='checked_in_supported_scope'?'Contrôles passés':'À examiner'}</dd><dt>DXF relu</dt><dd>{selected.reference.dxfRoundtrip?'Concordant':'Non vérifié'}</dd></dl>}<div className="detail-scroll"><p>{selected.summary}</p>{selected.reference&&<p className="detail-note">Masse estimée par surface de métal × épaisseur × densité, hors cadre et fixations. La surface et l’ajourage proviennent de la géométrie de référence aux dimensions indiquées ; ils sont à recalculer après modification du dessin ou des dimensions. La découpe reste à confirmer avec l’atelier.</p>}<p className="detail-note">Motif original du projet, sans validation mécanique. La vue d’ambiance ne représente ni un cadre calculé ni un montage qualifié.</p></div></div>{native?<button className="primary" disabled={busy||!valid} onClick={()=>onPick(selected.id,options)}>Utiliser ce motif</button>:<p className="detail-note detail-action">Création de projet disponible dans l’application installée.</p>}</aside>}
    </div>
    <p className="library-footnote">Collection de démonstration · motifs originaux du projet · aucun calcul lancé à l’ouverture.</p>
    {native&&<LocalProjects drafts={drafts} busy={busy} onOpen={onOpenDraft} onRefresh={onRefreshDrafts} perform={perform}/>}
  </main>;
}
