import { journalMutationOperations } from './projectSession.ts';
import type { JourneyContext, JourneyStep } from './journeyContract';
export type FindingMessage = { title: string; explanation: string; next: string };
const findingMessages: Record<string, FindingMessage> = {
  STOCK_TO_CONFIRM: {
    title: 'Disponibilité de tôle à confirmer',
    explanation: 'La référence sélectionnée doit être confirmée pour cette commande.',
    next: 'Vérifiez la nuance, le format utile et le devis atelier.',
  },
  WORKSHOP_CONFLICT: {
    title: 'Atelier ou procédé incompatible',
    explanation: 'Les conditions du profil et du brief divergent.',
    next: 'Alignez le fournisseur et le procédé avant le devis.',
  },
  IMAGE_READING: {
    title: 'Lecture de l’image incertaine',
    explanation: 'Le métal et le fond se distinguent mal sur cette photo : le dessin lu peut être faux.',
    next: 'Ouvrez « Inspecter le motif », comparez les contours à l’image et essayez une autre lecture.',
  },
  STEPPED_CONTOUR: {
    title: 'Contour en marches d’escalier',
    explanation: 'Le tracé suit les pixels d’une image : la découpe suivrait chaque petite marche.',
    next: 'Retracez ou réimportez l’image d’origine, ou lissez le contour dans votre logiciel de dessin.',
  },
  EMPTY: {
    title: 'Aucun métal',
    explanation: 'Le motif ne conserve aucune pièce.',
    next: 'Modifiez le motif ou le seuil de l’image.',
  },
  INVALID: {
    title: 'Contour invalide',
    explanation: 'Un contour ne peut pas être utilisé.',
    next: 'Corrigez le dessin, puis réanalysez.',
  },
  DISCONNECTED_METAL: {
    title: 'Métal détaché',
    explanation: 'Ce morceau doit être relié à la pièce.',
    next: 'Ajoutez un pont, puis appliquez-le.',
  },
  CLOSE_CUTS: {
    title: 'Découpes trop proches',
    explanation: 'L’espace entre deux découpes est réduit.',
    next: 'Vérifiez cet écart avec l’atelier.',
  },
  CLOSE_CUTS_MORE: {
    title: 'Autres découpes proches',
    explanation: 'D’autres zones, moins serrées, ont des écarts sous le seuil.',
    next: 'Traitez d’abord les zones listées, puis réanalysez.',
  },
  SMALL_CUTOUT: {
    title: 'Ouverture étroite',
    explanation: 'Cette ouverture peut être trop petite.',
    next: 'Élargissez ou supprimez l’ouverture.',
  },
  CUTOUT_NECK: {
    title: 'Col d’ouverture étroit',
    explanation: 'L’ouverture se resserre sous la largeur minimale.',
    next: 'Élargissez le col ou séparez l’ouverture.',
  },
  CUTOUT_TIP: {
    title: 'Pointe d’ouverture fine',
    explanation: 'La pointe est plus fine que la largeur minimale.',
    next: 'Émoussez la pointe ou vérifiez-la avec l’atelier.',
  },
  THIN_METAL: {
    title: 'Métal fin',
    explanation: 'Une languette, une pointe ou un porte-à-faux peut plier.',
    next: 'Élargissez la zone ou reliez-la à la pièce.',
  },
  THICKNESS_OUTSIDE_PROFILE: {
    title: 'Épaisseur hors profil',
    explanation: 'Le profil atelier ne couvre pas cette épaisseur.',
    next: 'Choisissez une épaisseur du profil ou faites-le compléter.',
  },
  LASER_TABLE_EXCEEDED: {
    title: 'Panneau plus grand que la table laser',
    explanation: 'Ce panneau dépasse la plus grande table laser publiée par Oxymax.',
    next: 'Réduisez le panneau ou découpez-le en plusieurs pièces, ou demandez une autre technique à l’atelier.',
  },
  THICKNESS_OUTSIDE_PUBLISHED_RANGE: {
    title: 'Épaisseur hors plage laser publiée',
    explanation: 'L’épaisseur sort de la plage de découpe laser de l’acier publiée par Oxymax.',
    next: 'Choisissez une épaisseur dans cette plage, ou demandez confirmation à l’atelier.',
  },
  MATERIAL_THICKNESS_OUTSIDE_SOURCE: {
    title: 'Épaisseur hors source matière',
    explanation: 'La limite élastique de la matière n’est donnée que pour une autre plage d’épaisseurs.',
    next: 'Choisissez une épaisseur couverte ou complétez la matière avec sa source.',
  },
  EROSION_DISCONNECTION: {
    title: 'Pont à vérifier',
    explanation: 'Une liaison peut être trop étroite.',
    next: 'Épaississez la liaison ou vérifiez la règle atelier.',
  },
  EROSION_COLLAPSE: {
    title: 'Métal trop fin',
    explanation: 'Une zone est trop fine pour le contrôle actuel.',
    next: 'Épaississez le métal ou adaptez le motif.',
  },
  STIFFENER_UNVERIFIED: {
    title: 'Traverse non vérifiée',
    explanation: 'La traverse n’a pas de section déclarée : elle n’est pas comptée comme appui.',
    next: 'Renseignez sa section dans Site et pose.',
  },
  STIFFENER_INSUFFICIENT: {
    title: 'Traverse insuffisante',
    explanation: 'Sous le vent de calcul, la traverse fléchit ou travaille trop pour servir d’appui.',
    next: 'Choisissez une section plus forte ou rapprochez ses fixations.',
  },
  WIND_YIELD: {
    title: 'Pliage au vent',
    explanation: 'Entre deux poteaux, le vent de référence plierait durablement le panneau.',
    next: 'Réduisez l’ajour de la bande signalée, épaississez ou ajoutez des appuis.',
  },
  NO_LOAD_PATH: {
    title: 'Panneau non porté',
    explanation: 'Une bande sans métal continu coupe le chemin vers les appuis.',
    next: 'Reliez le métal à cet endroit. Au bord d’une image, recadrez-la au ras du métal.',
  },
  EDGE_GAP: {
    title: 'Métal absent au bord d’appui',
    explanation: 'Le métal s’arrête à quelques millimètres du bord : rien n’atteint l’appui à cet endroit.',
    next: 'Fermez le bord du motif, ou recadrez l’image au ras du métal.',
  },
  CORNER_PLACEMENT: {
    title: 'Tenue au vent incertaine',
    explanation: 'Selon le placement des coins de la photo, à 0,1 % près, le panneau tient ou plie sous le vent.',
    next: 'Gardez une marge : tôle plus épaisse, motif plus plein ou appuis plus proches. Une photo plus grande aide aussi.',
  },
  CANTILEVER: {
    title: 'Porte-à-faux fragile',
    explanation: 'Cette partie tenue d’un seul côté plierait sous une poussée de la main.',
    next: 'Élargissez sa base, raccourcissez-la ou reliez-la au reste de la pièce.',
  },
  CUT_DENSITY: {
    title: 'Découpes très denses',
    explanation: 'La chaleur de découpe peut voiler une tôle de cette épaisseur.',
    next: 'Vérifiez avec l’atelier le seuil applicable, la fenêtre de mesure et la séquence de coupe.',
  },
  LONG_BRIDGE: {
    title: 'Pont long à élargir',
    explanation: 'Ce pont dépasse 100 mm : à la largeur minimale, il peut vibrer ou se voiler à la découpe.',
    next: 'Élargissez-le à 1,5 fois le pont minimal ou coupez-le par une liaison.',
  },
  LEAD_IN_CLEARANCE: {
    title: 'Ajour trop petit pour l’amorçage',
    explanation: 'Le dégagement demandé par l’atelier ne tient pas dans cet ajour.',
    next: 'Agrandissez l’ajour, supprimez-le ou demandez à l’atelier comment il l’amorce.',
  },
  NARROW_SLOT: {
    title: 'Fente trop étroite',
    explanation: 'Cette fente est plus étroite que la largeur déclarée par l’atelier.',
    next: 'Élargissez la fente ou faites confirmer sa largeur par l’atelier.',
  },
  LASER_ZONE: {
    title: 'Zone inspectée',
    explanation: 'Position relevée par l’inspection laser.',
    next: 'Examinez cette zone sur le dessin.',
  },
  CUT_DENSITY_OUTSIDE_DOMAIN: {
    title: 'Limite de densité sans valeur pour cette tôle',
    explanation: 'La limite de l’atelier ne couvre pas cette nuance, cette épaisseur ou ce procédé.',
    next: 'Demandez à l’atelier la limite applicable à cette tôle.',
  },
  SHEET_FORMAT: {
    title: 'Panneau plus grand que la tôle',
    explanation: 'Le panneau ne tient dans aucun format de tôle connu, marges comprises.',
    next: 'Réduisez le panneau, partagez-le en plusieurs, ou ajoutez le format disponible au profil de l’atelier.',
  },
  OPEN_AREA: {
    title: 'Panneau très ajouré',
    explanation: 'Plus de la moitié de la tôle part en chutes : le risque de voilage à la découpe augmente nettement.',
    next: 'Réduisez l’ajour sous 50 % ou faites découper un essai par l’atelier.',
  },
  BORDER_INTERRUPTED: {
    title: 'Bordure incomplète',
    explanation: 'La bordure demandée contient une interruption.',
    next: 'Rétablissez le métal sur la bordure.',
  },
  PROTECTED_ZONE_CUT: {
    title: 'Zone réservée entamée',
    explanation: 'Une découpe traverse un rectangle réservé au métal plein.',
    next: 'Rétablissez le métal dans la zone réservée, puis réanalysez.',
  },
  MASK_OCCLUSION: {
    title: 'Occultation hors cible',
    explanation: 'La part de métal du masque sort de la tolérance du brief.',
    next: 'Ajustez le motif ou la cible d’occultation, puis réanalysez.',
  },
  BRIEF_SETTINGS_CHANGED: {
    title: 'Brief à actualiser',
    explanation: 'Les dimensions ou les règles ont changé.',
    next: 'Vérifiez le brief, puis réanalysez.',
  },
};
const mm = (value: number) => value.toLocaleString('fr-FR', { maximumFractionDigits: 1 });
/** Grouped gaps read as one zone: "128 écarts entre 2,9 et 3,8 mm dans cette zone". */
export function findingSummary(finding: { code?: unknown; evidence?: unknown }): string {
  const evidence = (finding.evidence ?? {}) as Record<string, unknown>;
  const { count, min_gap_mm: low, max_gap_mm: high, zones } = evidence;
  const code = String(finding.code);
  if (typeof evidence.source_mm_per_pixel === 'number') {
    const measured = evidence.measured_metal_px;
    if (typeof measured === 'number') {
      const width = Number(evidence.measured_width_mm ?? evidence.measured_gap_mm);
      return `Métal restant sur le tracé : ${mm(width)} mm (environ ${mm(measured)} px). Vérifiez le raccord sur la photo ou le DXF avant retouche.`;
    }
    return `Le seuil de pont représente ${mm(Number(evidence.bridge_threshold_px))} px sur la photo. Vérifiez la continuité sur l’original ou le DXF.`;
  }
  if (code === 'THIN_METAL' && typeof evidence.measured_width_mm === 'number')
    return `Métal restant au col localisé : ${mm(evidence.measured_width_mm)} mm.`;
  if (code === 'CUT_DENSITY' && evidence.rule_status === 'provisional')
    return 'La densité dépasse le repère provisoire. Faites examiner cette zone par l’atelier en conservant le motif.';
  if (typeof count !== 'number' || count < 2 || typeof low !== 'number' || typeof high !== 'number')
    return findingMessage(code).explanation;
  const range = mm(low) === mm(high) ? `de ${mm(low)} mm` : `entre ${mm(low)} et ${mm(high)} mm`;
  if (code === 'CLOSE_CUTS_MORE' && typeof zones === 'number')
    return `${count} autres écarts ${range}, dans ${zones} ${zones === 1 ? 'zone' : 'zones'} moins serrées.`;
  return `${count} écarts ${range} dans cette zone.`;
}
export function findingMessage(code: string): FindingMessage {
  return Object.hasOwn(findingMessages, code)
    ? findingMessages[code]
    : {
        title: 'Observation à examiner',
        explanation: 'Un contrôle demande votre attention.',
        next: 'Consultez Détails ou le rapport pour traiter cette observation.',
      };
}
/** Finding codes as the reader sees them: "Col d’ouverture étroit × 5 · Ouverture étroite", or "aucun". */
export function findingCodesText(codes: readonly string[]): string {
  if (!codes.length) return 'aucun';
  const counts = new Map<string, number>();
  for (const code of codes) counts.set(code, (counts.get(code) ?? 0) + 1);
  return [...counts].map(([code, count]) => findingMessage(code).title + (count > 1 ? ` × ${count}` : '')).join(' · ');
}
const operations: Record<string, string> = {
  analyze: 'Analyse en cours…',
  configure: 'Enregistrement…',
  examine_cutting_item: 'Enregistrement de l’examen…',
  accept_cutting_review: 'Validation de la découpe…',
  save_dossier_choices: 'Enregistrement des choix…',
  examine_dossier_item: 'Enregistrement de l’examen…',
  accept_dossier_review: 'Enregistrement de la revue…',
  update_review_people: 'Enregistrement du nom…',
  second_review: 'Enregistrement de la relecture…',
  revoke_review: 'Retrait de la revue…',
  freeze_workshop_pieces: 'Préparation des pièces…',
  export_frozen_plan: 'Préparation du plan…',
  export_frozen_package: 'Préparation du dossier…',
  prepare_workshop_export: 'Préparation du dossier…',
  publish_workshop_export: 'Enregistrement du dossier…',
  cancel_workshop_export: 'Préparation arrêtée…',
  inspect_workshop_exports: 'Vérification des préparations…',
  resume_workshop_export: 'Reprise du dossier…',
  declare_workshop_sent: 'Enregistrement de votre déclaration…',
  record_supplier_response: 'Enregistrement de la réponse d’Oxymax…',
  apply_supplier_rules: 'Report des règles au profil atelier…',
  measure_privacy: 'Mesure du vis-à-vis…',
  preview_format: 'Préparation du format…',
  propose_privacy_variants: 'Recherche de la moindre densification…',
  apply_privacy_variant: 'Densification, analyse et mesure…',
  repair_finding: 'Recherche d’une correction…',
  describe_sheet_lot: 'Compte des tôles…',
  record_supplier_quote: 'Enregistrement du devis…',
  prepare_trial_coupon: 'Préparation du coupon d’essai…',
  export_trial_coupon: 'Enregistrement du coupon d’essai…',
  record_coupon_reading: 'Enregistrement du relevé…',
  add_coupon_photo: 'Copie de la photo…',
  withdraw_coupon_photo: 'Retrait de la photo…',
  view_coupon_photos: 'Vérification des photos…',
  inspect_laser_zones: 'Mesure du métal par zone…',
  threshold_origins: 'Lecture de l’origine des seuils…',
  restore_workshop_rule: 'Rétablissement de la règle…',
  supplier_questions: 'Préparation des questions…',
  workshop_delivery_summary: 'Préparation du résumé…',
  inspect_workshop_package: 'Vérification du dossier…',
  calculate: 'Calcul en cours…',
  doctor: 'Vérification de la machine…',
  open_project: 'Ouverture du projet…',
  stability_cycle: 'Calcul du cycle de charge-décharge…',
  stability_modes: 'Calcul des modes de flambement…',
  view_3d: 'Préparation de la vue…',
  preview_correction: 'Préparation de l’aperçu…',
  propose_correction: 'Préparation de la correction…',
  propose_composition_variants: 'Génération des variantes de composition…',
  apply_correction: 'Application et analyse…',
  suggest_bridge: 'Préparation du pont…',
  suggest_bridges: 'Préparation des ponts…',
  undo: 'Restauration et analyse…',
  redo: 'Restauration et analyse…',
  recover_project: 'Récupération du projet…',
  resume_pending_project: 'Reprise du projet…',
  resolve_project_creation: 'Récupération de la copie…',
  resolve_project_creation_repair: 'Récupération de la copie…',
};
export function operationLabel(operation: string) {
  if (Object.hasOwn(operations, operation)) return operations[operation];
  if (operation.startsWith('export_')) return 'Préparation des fichiers…';
  if (operation.startsWith('new_project') || operation.startsWith('create_') || operation.startsWith('duplicate_'))
    return 'Création de la copie…';
  if (operation.startsWith('save_') || operation.startsWith('update_') || operation.startsWith('rename_'))
    return 'Enregistrement…';
  return 'Action en cours…';
}
export function journeyStatus(
  context: JourneyContext & {
    step: JourneyStep;
    operation: string;
    observations: number;
    mode?: string;
    refusal?: string | null;
  },
) {
  if (context.busy) return { text: operationLabel(context.operation), tone: 'neutral' };
  // A refused proposal or repair wrote nothing: saying the action was interrupted would contradict its notice.
  if (context.error && context.refusal) return { text: `${context.refusal} · dessin inchangé`, tone: 'warning' };
  if (context.error) return { text: 'Action interrompue', tone: 'danger' };
  if (!context.hasProject) return { text: 'Choisissez un motif', tone: 'neutral' };
  if (context.unsaved) return { text: 'Saisie à enregistrer', tone: 'warning' };
  if (!context.native) return { text: 'Aperçu en lecture seule', tone: 'neutral' };
  if (context.unconfirmed) return { text: 'Projet à vérifier', tone: 'warning' };
  if (context.dirty || !context.hasRevision) return { text: 'Analyse à refaire', tone: 'warning' };
  if (context.mode && context.mode !== 'geometry')
    return {
      text:
        context.mode === 'results'
          ? 'Résultats à examiner'
          : context.mode === 'variants'
            ? 'Études d’épaisseur'
            : 'Réglages mécaniques',
      tone: 'neutral',
    };
  if (context.pendingPreview) return { text: 'Aperçu non appliqué', tone: 'warning' };
  if (!context.canExport) return { text: 'Découpe à vérifier', tone: 'warning' };
  if (context.step === 'dossier') {
    if (!context.packagePanelsReady) return { text: 'Panneaux à vérifier', tone: 'warning' };
    if (!context.packageQuantityReady)
      return {
        text: context.packageQuantityInvalid ? 'Quantité à corriger' : 'Quantités à enregistrer',
        tone: 'warning',
      };
    return {
      text:
        'Dossier prêt pour revue' +
        (context.observations ? ` · ${context.observations} observation${context.observations > 1 ? 's' : ''}` : ''),
      tone: context.observations ? 'warning' : 'neutral',
    };
  }
  return context.observations
    ? { text: `${context.observations} observation${context.observations > 1 ? 's' : ''} à examiner`, tone: 'warning' }
    : { text: 'Découpe prête pour revue', tone: 'neutral' };
}

export function dossierReadiness(
  state: { canExport: boolean; title: string; next: string; tone: string },
  panelsReady: boolean,
  quantityReady: boolean,
  observations: number,
  quantityInvalid = false,
) {
  if (!state.canExport) return state;
  if (!panelsReady)
    return {
      canExport: false,
      title: 'Panneaux à vérifier',
      next: 'Terminez les contrôles de tous les panneaux.',
      tone: 'warning',
    };
  if (!quantityReady)
    return {
      canExport: false,
      title: quantityInvalid ? 'Quantité à corriger' : 'Quantités à enregistrer',
      next: quantityInvalid
        ? 'Saisissez un entier de 1 à 10 000 par panneau.'
        : 'Enregistrez les quantités de chaque panneau.',
      tone: 'warning',
    };
  return {
    canExport: true,
    title: 'Dossier prêt pour revue',
    next: observations
      ? `${observations} observation${observations > 1 ? 's' : ''} ${observations > 1 ? 'restent' : 'reste'} à examiner avec l’atelier.`
      : 'Fichiers pour revue et devis. L’atelier reste à consulter.',
    tone: observations ? 'warning' : 'neutral',
  };
}

/** Refuse to present the old project snapshot as confirmed after a failed refresh/write. */
export function projectNeedsVerification(operation: string, code: string | undefined, message: string) {
  if (
    code === 'worker_busy' ||
    code === 'project_busy' ||
    (code === 'cancelled' && message === 'Opération annulée avant démarrage.')
  )
    return false;
  if (operation === 'analyze' || operation === 'open_project' || operation === 'evaluate_recipe') return true;
  return (
    [
      ...journalMutationOperations,
      'restore_project',
      'recover_project',
      'resume_pending_project',
      'resolve_command',
      'repair_journal',
      'resolve_project_creation',
    ].includes(operation) &&
    [
      'worker_io',
      'worker_terminated',
      'worker_protocol',
      'internal',
      'cancelled',
      'service_closed',
      'review_journal',
      'review_journal_pending',
      'review_journal_conflict',
      'review_request_conflict',
      'review_context',
      'review_context_conflict',
    ].includes(code ?? '')
  );
}
