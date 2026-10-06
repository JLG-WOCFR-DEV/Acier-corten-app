type Panel={geometry_status:string; findings:{code:string;severity:string}[]; dxf_roundtrip?:{passed:boolean}};
type Context={native:boolean;busy:boolean;unsaved:boolean;dirty:boolean;hasRevision:boolean;pendingPreview:boolean;panel?:Panel};
export type CuttingReadiness={canExport:boolean;title:string;next:string;tone:'neutral'|'warning'|'danger'};

export function cuttingReadiness(context:Context):CuttingReadiness {
  const {native,busy,unsaved,dirty,hasRevision,pendingPreview,panel}=context;
  const blocked=(title:string,next:string,tone:CuttingReadiness['tone']='neutral')=>({canExport:false,title,next,tone});
  if(!native)return blocked('Aperçu en lecture seule','Ouvrez l’application installée pour corriger et exporter ce panneau.');
  if(busy)return blocked('Opération en cours','Attendez la fin de l’opération avant l’export.');
  if(unsaved)return blocked('Réglages à enregistrer','Enregistrez les réglages, puis analysez à nouveau le panneau.','warning');
  if(dirty||!hasRevision||!panel)return blocked('Analyse à effectuer','Analysez la géométrie pour préparer les fichiers du panneau.','warning');
  if(pendingPreview)return blocked('Aperçu de correction','Appliquez et réanalysez la correction, ou quittez son aperçu pour exporter la révision conservée.','warning');
  if(panel.geometry_status==='rejected'){
    const detached=panel.findings.some(f=>f.code==='DISCONNECTED_METAL'&&f.severity==='error');
    return blocked('Géométrie à corriger',detached?'Reliez les îlots au métal, puis appliquez les ponts et réanalysez.':'Corrigez les erreurs du panneau, puis relancez l’analyse.','danger');
  }
  if(!panel.dxf_roundtrip?.passed)return blocked('Fichiers à vérifier','Relancez l’analyse : la relecture des contours exportés n’est pas confirmée.','warning');
  const observations=panel.findings.length;
  return {canExport:true,title:observations?'Export disponible avec observations':'Fichiers prêts pour revue',
    next:observations?`${observations} observation(s) restent à examiner dans le rapport avant la revue atelier.`:'La révision appliquée peut être exportée en SVG ou DXF. La revue atelier reste à confirmer.',
    tone:observations?'warning':'neutral'};
}
