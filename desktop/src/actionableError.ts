import {harmonizedCancellationReason} from './cancellationDisplay.ts';
import {recoveryActions} from './recoveryActions.ts';

export type Issue = {title:string; consequence:string; next:string; detail:string};
export function parseError(value:unknown):{message:string; code?:string; operation?:string} {
  const raw=value instanceof Error?value.message:String(value);
  try {
    const data=typeof value==='object'&&value!==null?value:JSON.parse(raw);
    if(data.kind==='worker_error'&&typeof data.message==='string')return {
      message:data.message, code:typeof data.code==='string'?data.code:undefined,
      operation:typeof data.operation==='string'?data.operation:undefined};
  } catch {/* Plain errors from the shell and older workers remain readable. */}
  return {message:raw};
}
export const errorMessage=(value:unknown)=>parseError(value).message;

export function operationIssue(value:unknown):Issue {
  const {message,code,operation}=parseError(value);
  const detail=message;
  if(code==='internal')return {title:'Erreur interne de l’application',consequence:'Cette opération ne fournit pas de nouvelle réponse vérifiée.',next:'Consultez le journal de débogage. Rouvrez le projet pour vérifier son état avant de réessayer.',detail};
  if(code==='worker_terminated'||code==='worker_io'||code==='worker_protocol')return {title:'Communication avec le worker interrompue',consequence:'La réussite de l’opération n’est pas confirmée.',next:'Rouvrez le projet pour vérifier son état enregistré, puis consultez le diagnostic de la machine avant de réessayer.',detail};
  if(code==='file_missing')return {title:'Fichier introuvable',consequence:'Un fichier nécessaire à cette opération est absent.',next:'Vérifiez le chemin indiqué et restaurez le fichier depuis sa source ou une sauvegarde, puis recommencez.',detail};
  if(code==='permission_denied')return {title:'Accès au fichier refusé',consequence:'L’opération ne peut pas lire ou écrire à cet emplacement.',next:'Vérifiez les droits du dossier indiqué ou choisissez un emplacement accessible.',detail};
  if(code==='future_schema')return {title:'Version du projet plus récente',consequence:'Ce format ne peut pas être ouvert par cette version.',next:'Ouvrez une copie avec une version compatible de l’application.',detail};
  if(code==='recovery'||recoveryActions(message).length)return {title:'Récupération du projet nécessaire',consequence:'L’ouverture normale est interrompue.',next:'Choisissez la reprise proposée après lecture du détail. Elle n’est pas appliquée automatiquement.',detail};
  if(code==='draft_conflict')return {title:'Le projet enregistré a changé',consequence:'Cette copie de saisie ne peut pas remplacer le nouvel état.',next:'Rouvrez le projet puis examinez les copies de saisie conservées.',detail};
  if(code==='cancelled')return runIssue({execution_status:'cancelled',reason:message})!;
  if((operation==='new_project'||operation==='analyze')&&message.includes('Rapport largeur/hauteur'))return {title:'Proportions refusées',consequence:'La largeur et la hauteur demandées ne reprennent pas le rapport du dessin.',next:'Les dimensions concernées et la correction disponible sont indiquées à côté des champs Largeur et Hauteur. Aucune déformation n’est appliquée.',detail};
  if(operation==='new_project'||operation==='analyze')return {title:operation==='new_project'?'Import interrompu':'Analyse interrompue',consequence:'Cette opération ne fournit pas de nouvelle géométrie contrôlée.',next:'Consultez le motif exact du refus. Vérifiez les contours et unités du SVG/DXF, ou les réglages de vectorisation de l’image, puis recommencez.',detail};
  return {title:'Opération interrompue',consequence:'La réussite de cette opération n’est pas confirmée.',next:'Consultez le détail, corrigez la cause indiquée puis réessayez. Le journal peut aider au diagnostic.',detail};
}

export function capabilityIssue(reason:unknown,detail:unknown):Issue|null {
  const text=typeof detail==='string'?detail:'';
  if(reason==='docker_unavailable')return {title:'Docker inaccessible',consequence:'Le solveur ne peut pas démarrer localement.',next:'Vérifiez que Docker est installé, démarré et accessible à votre compte, puis actualisez le diagnostic.',detail:text};
  if(reason==='image_missing')return {title:'Image du solveur indisponible',consequence:'Docker répond mais l’image requise n’a pas pu être inspectée.',next:'Installez ou reconstruisez l’image indiquée dans le diagnostic, puis actualisez. Aucun téléchargement automatique.',detail:text};
  if(reason==='native_linux_x86_required')return {title:'Code_Aster nécessite Linux x86',consequence:'Ce parcours local n’est pas disponible sur le moteur Docker détecté.',next:'Utilisez la machine Linux x86 configurée pour Code_Aster, ou sélectionnez explicitement un autre solveur disponible.',detail:text};
  return null;
}

export function runIssue(run:Record<string,any>|null|undefined):Issue|null {
  if(!run)return null;
  if(run.read_error)return {title:'Preuve de calcul refusée',consequence:'Ces fichiers ne peuvent pas servir de résultat vérifié.',next:'Consultez la cause avant de rouvrir une sauvegarde ou de lancer un nouveau calcul.',detail:String(run.read_error)};
  const status=run.data?.execution_status??run.execution_status;
  const detail=String(run.data?.reason??run.reason??'Aucun détail supplémentaire enregistré.');
  if(status==='timed_out')return {title:'Délai de calcul dépassé',consequence:'Cette tentative ne fournit pas de résultat complet accepté.',next:'Examinez le rapport et les limites configurées. Réduisez le coût du cas ou ajustez explicitement une limite avant un nouveau calcul.',detail};
  if(status==='cancelled')return {title:'Calcul annulé',consequence:'Cette tentative ne constitue pas un calcul terminé.',next:'Consultez le rapport s’il est disponible. Relancez explicitement le calcul lorsque vous êtes prêt.',detail:harmonizedCancellationReason(run.reason, run.data?.reason)};
  const diagnostic=run.data?.failure_diagnostic??run.failure_diagnostic;
  const titles:Record<string,string>={mesh_resource_limit:'Maillage trop volumineux',mesh_quality_refused:'Qualité du maillage insuffisante',mesh_process_failed:'Maillage interrompu',solver_feature_unavailable:'Méthode indisponible dans le solveur',solver_precision_refused:'Précision du solveur insuffisante',solver_killed:'Processus solveur arrêté',solver_output_refused:'Sorties du solveur refusées'};
  if(status==='failed'&&diagnostic?.schema_version===1&&Object.hasOwn(titles,diagnostic.code)&&typeof diagnostic.message==='string'&&typeof diagnostic.action==='string')return {
    title:titles[diagnostic.code],consequence:'Cette tentative ne fournit pas de résultat mécanique accepté.',
    next:diagnostic.action+' Les preuves sont accessibles dans le rapport détaillé.',detail:diagnostic.message};
  if(status==='failed')return {title:'Calcul échoué',consequence:'Cette tentative ne fournit pas de résultat mécanique accepté.',next:'Consultez le rapport : maillage, appuis, sorties du solveur et ressources. Vérifiez aussi les capacités de la machine avant de relancer.',detail};
  return null;
}
