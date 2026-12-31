import { harmonizedCancellationReason } from './cancellationDisplay.ts';
import { recoveryActions } from './recoveryActions.ts';

export type Issue = {
  title: string;
  consequence: string;
  next: string;
  detail: string;
  code?: string;
  operation?: string;
  recordedAction?: string;
};
export function parseError(value: unknown): { message: string; code?: string; operation?: string } {
  const raw = value instanceof Error ? value.message : String(value);
  const envelope = (data: unknown) => {
    if (
      typeof data !== 'object' ||
      data === null ||
      !('kind' in data) ||
      data.kind !== 'worker_error' ||
      !('message' in data) ||
      typeof data.message !== 'string'
    )
      return null;
    return {
      message: data.message,
      code: 'code' in data && typeof data.code === 'string' ? data.code : undefined,
      operation: 'operation' in data && typeof data.operation === 'string' ? data.operation : undefined,
    };
  };
  const direct = envelope(value);
  if (direct) {
    // Some typed errors supply their default code through the public envelope.
    if (!direct.code && value instanceof Error) {
      try {
        return envelope(JSON.parse(String(value))) ?? direct;
      } catch {
        return direct;
      }
    }
    return direct;
  }
  try {
    const parsed = envelope(JSON.parse(raw));
    if (parsed) return parsed;
  } catch {
    /* Legacy plain errors. */
  }
  return { message: raw };
}
export const errorMessage = (value: unknown) => parseError(value).message;
type Guidance = Pick<Issue, 'title' | 'consequence' | 'next'>;
const guidance: Record<string, Guidance> = {
  review_identity: {
    title: 'Identité à vérifier',
    consequence: 'La revue n’a pas été confirmée.',
    next: 'Renseignez votre nom ; pour une seconde relecture, choisissez une autre identité.',
  },
  review_identity_conflict: {
    title: 'Le nom choisi a changé',
    consequence: 'Votre saisie reste conservée.',
    next: 'Rouvrez la revue avant de confirmer.',
  },
  dossier_inputs: {
    title: 'Dossier à vérifier',
    consequence: 'La saisie n’a pas été enregistrée.',
    next: 'Vérifiez les valeurs et leurs unités avant de réessayer.',
  },
  dossier_conflict: {
    title: 'Le dossier a changé',
    consequence: 'Votre saisie reste conservée.',
    next: 'Rechargez le dossier avant d’enregistrer votre copie.',
  },
  review_context_conflict: {
    title: 'Revue à reprendre',
    consequence: 'Le projet a changé depuis l’ouverture de la revue.',
    next: 'Rouvrez le projet, puis examinez la nouvelle version.',
  },
  review_incomplete: {
    title: 'Examen incomplet',
    consequence: 'La revue n’a pas été confirmée.',
    next: 'Examinez chaque point de la revue.',
  },
  project_creation_pending: {
    title: 'Création à terminer',
    consequence: 'La préparation du projet est conservée.',
    next: 'Terminez la copie vérifiée ou conservez la préparation sans la relancer.',
  },
  review_journal: {
    title: 'Enregistrement à vérifier',
    consequence: 'L’historique ne permet pas de confirmer le dernier état.',
    next: 'Conservez les copies et examinez la reprise proposée dans Détails.',
  },
  review_journal_pending: {
    title: 'Enregistrement à terminer',
    consequence: 'Une écriture a été interrompue.',
    next: 'Reprenez l’enregistrement avant de modifier le projet.',
  },
  review_journal_conflict: {
    title: 'Le projet a changé',
    consequence: 'Cette écriture ne peut pas utiliser l’ancien état.',
    next: 'Rouvrez le projet, puis examinez les copies conservées.',
  },
  calculation_obsolete: {
    title: 'Calcul devenu périmé',
    consequence: 'Le dessin ou les conditions de pose ont changé pendant la résolution.',
    next: 'Relancez le calcul sur la révision actuelle.',
  },
  ai_response: {
    title: 'Réponse IA locale illisible',
    consequence: 'Le lecteur ne peut pas exploiter cette proposition.',
    next: 'Examinez les autres variantes ou reprenez le brief.',
  },
  review_request_conflict: {
    title: 'Action à vérifier',
    consequence: 'La demande a déjà été traitée ou ses données ont changé.',
    next: 'Rouvrez le projet avant de préparer une nouvelle action.',
  },
  review_context: {
    title: 'Revue à préparer',
    consequence: 'Les données de la revue sont incomplètes ou ont changé.',
    next: 'Vérifiez les réglages et les quantités, puis contrôlez les panneaux.',
  },
  dxf_check: {
    title: 'DXF non relu',
    consequence: 'Le fichier écrit ne correspond pas au dessin. Il n’est pas proposé à l’atelier.',
    next: 'Corrigez la zone indiquée, puis relancez l’analyse.',
  },
  svg_normalization_limit: {
    title: 'SVG trop volumineux',
    consequence: 'La normalisation est arrêtée.',
    next: 'Réduisez la complexité du dessin dans votre éditeur.',
  },
  import_candidate_changed: {
    title: 'Comparaison à refaire',
    consequence: 'Les fichiers préparés ont changé.',
    next: 'Contrôlez à nouveau tous les panneaux.',
  },
  import_candidate_conflict: {
    title: 'Le projet a changé',
    consequence: 'Cette comparaison ne peut plus être appliquée.',
    next: 'Rouvrez le projet et contrôlez à nouveau les panneaux.',
  },
  import_candidate_limit: {
    title: 'Comparaison trop volumineuse',
    consequence: 'Aucun nouveau motif accepté.',
    next: 'Réduisez la complexité du dessin.',
  },
  svg_thick_stroke: {
    title: 'Traits épais dans le SVG',
    consequence: 'Le motif n’est pas lu : un trait plus large que la tolérance changerait la découpe.',
    next: 'Ouvrez « Inspecter le motif », cochez « Normaliser le SVG » et choisissez de convertir les traits en métal ou de les ignorer.',
  },
  svg_normalization_units: {
    title: 'Dimensions du SVG inconnues',
    consequence: 'La normalisation est arrêtée.',
    next: 'Enregistrez le SVG avec une largeur et une hauteur en mm ou cm.',
  },
  svg_normalization_ratio: {
    title: 'Format à adapter',
    consequence: 'La normalisation est arrêtée.',
    next: 'Gardez les proportions physiques du SVG.',
  },
  svg_normalization_unsupported: {
    title: 'SVG à préparer',
    consequence: 'La normalisation est arrêtée.',
    next: 'Convertissez les objets en contours simples dans votre éditeur.',
  },
  import_preview_conflict: {
    title: 'Le projet a changé',
    consequence: 'La comparaison précédente est masquée.',
    next: 'Fermez la comparaison et actualisez le projet.',
  },
  import_preview_limit: {
    title: 'Comparaison trop volumineuse',
    consequence: 'Aucun nouveau motif enregistré.',
    next: 'Réduisez la complexité du motif, puis réessayez.',
  },
  import_framing_conflict: {
    title: 'Le projet a changé',
    consequence: 'Le cadrage n’a pas été appliqué.',
    next: 'Rouvrez le projet, puis préparez le cadrage.',
  },
  format_opening_too_large: {
    title: 'Un ajour ne tient pas dans ce format',
    consequence: 'Le projet n’a pas changé.',
    next: 'Choisissez « Recadrer », ou un format plus grand.',
  },
  format_contact: {
    title: 'Des ajours se toucheraient',
    consequence: 'Le projet n’a pas changé.',
    next: 'Choisissez l’autre façon d’adapter le dessin, ou un autre format.',
  },
  format_no_room: {
    title: 'Format trop petit',
    consequence: 'Le cadre garde ses cotes et ne laisse aucune place au dessin. Le projet n’a pas changé.',
    next: 'Choisissez un format plus grand.',
  },
  straighten_corners: {
    title: 'Coins à replacer',
    consequence: 'La photo n’a pas été redressée.',
    next: 'Placez chaque coin sur celui du panneau. Si le panneau est trop petit, reprenez la photo de plus près.',
  },
  straighten_source: {
    title: 'Dessin déjà corrigé',
    consequence: 'La photo n’a pas été redressée.',
    next: 'Annulez les corrections du dessin, puis redressez la photo.',
  },
  import_framing_ratio: {
    title: 'Format à adapter',
    consequence: 'Le dessin n’a pas été étiré.',
    next: 'Rouvrez le placement et choisissez Placer, Recadrer, Marges vides ou Adapter le format.',
  },
  import_framing_outside: {
    title: 'Motif hors de la plaque',
    consequence: 'Le placement n’a pas été appliqué.',
    next: 'Ramenez le motif sur la plaque, ou cliquez sur Ajuster.',
  },
  raster_invalid: {
    title: 'Image illisible',
    consequence: 'Aucun nouveau dessin accepté.',
    next: 'Réenregistrez l’image en PNG fixe, puis importez-la.',
  },
  raster_limit: {
    title: 'Image trop grande',
    consequence: 'Aucun nouveau dessin accepté.',
    next: 'Réduisez la taille de l’image, ou importez un SVG.',
  },
  vectorization_timeout: {
    title: 'Conversion trop longue',
    consequence: 'Aucun nouveau dessin accepté.',
    next: 'Réduisez la taille de l’image, ou importez un SVG.',
  },
  vectorization_version: {
    title: 'Conversion indisponible',
    consequence: 'Aucun nouveau dessin accepté.',
    next: 'Vérifiez l’installation de l’application, ou importez un SVG.',
  },
  vectorization_output: {
    title: 'Dessin converti refusé',
    consequence: 'Aucun nouveau dessin accepté.',
    next: 'Prenez une image plus nette ou plus contrastée, sans feuillage ni ombre derrière le panneau, ou importez un SVG aux contours fermés.',
  },
  vectorization_protocol: {
    title: 'Conversion non vérifiée',
    consequence: 'Aucun nouveau dessin accepté.',
    next: 'Consultez Détails, ou importez un SVG.',
  },
  vectorization_failed: {
    title: 'Conversion interrompue',
    consequence: 'Aucun nouveau dessin accepté.',
    next: 'Réduisez la taille de l’image, ou importez un SVG.',
  },
  worker_cancel: {
    title: 'Annulation non confirmée',
    consequence: 'L’opération peut continuer.',
    next: 'Attendez sa fin, puis rouvrez le projet pour vérifier son état.',
  },
  cancel_mismatch: {
    title: 'Annulation non confirmée',
    consequence: 'L’opération peut continuer.',
    next: 'Attendez sa fin, puis rouvrez le projet pour vérifier son état.',
  },
  internal: {
    title: 'Action interrompue',
    consequence: 'Le résultat n’est pas confirmé.',
    next: 'Rouvrez le projet pour vérifier son état. Consultez le journal si le problème persiste.',
  },
  worker_io: {
    title: 'Connexion interrompue',
    consequence: 'Le résultat n’est pas confirmé.',
    next: 'Rouvrez le projet pour vérifier son état, puis consultez le diagnostic.',
  },
  worker_terminated: {
    title: 'Moteur arrêté',
    consequence: 'Le résultat n’est pas confirmé.',
    next: 'Rouvrez le projet pour vérifier son état, puis consultez le diagnostic.',
  },
  worker_protocol: {
    title: 'Réponse incompatible',
    consequence: 'Le résultat n’est pas confirmé.',
    next: 'Rouvrez le projet pour vérifier son état, puis consultez le diagnostic.',
  },
  worker_busy: {
    title: 'Action déjà en cours',
    consequence: 'La nouvelle demande n’a pas démarré.',
    next: 'Attendez la fin de l’action, puis réessayez.',
  },
  project_busy: {
    title: 'Projet occupé',
    consequence: 'Une écriture est déjà en cours. La nouvelle demande n’a pas démarré.',
    next: 'Attendez sa fin, puis actualisez le projet.',
  },
  worker_unavailable: { title: 'Action indisponible ici', consequence: '', next: 'Ouvrez l’application installée.' },
  service_closed: {
    title: 'Le contexte a changé',
    consequence: 'La réponse n’est plus affichée.',
    next: 'Rouvrez le projet pour vérifier son état.',
  },
  preview_timeout: {
    title: 'Aperçu trop long',
    consequence: 'La correction n’est pas appliquée.',
    next: 'Attendez la fin de l’action, puis redemandez un aperçu.',
  },
  file_missing: {
    title: 'Fichier introuvable',
    consequence: '',
    next: 'Retrouvez le fichier indiqué dans Détails, ou restaurez sa sauvegarde.',
  },
  permission_denied: {
    title: 'Accès au fichier refusé',
    consequence: '',
    next: 'Choisissez un dossier accessible ou vérifiez ses droits.',
  },
  future_schema: {
    title: 'Version du projet plus récente',
    consequence: '',
    next: 'Ouvrez une copie avec une version compatible de l’application.',
  },
  raster_cleanup_topology: {
    title: 'Nettoyage trop fort',
    consequence: 'Le motif précédent est conservé.',
    next: 'Réduisez le lissage ou la simplification, puis réessayez.',
  },
  raster_cleanup_bounds: {
    title: 'Les bords changeraient',
    consequence: 'Le motif précédent est conservé.',
    next: 'Réduisez le lissage ou la simplification, puis réessayez.',
  },
  raster_cleanup_deviation: {
    title: 'Écart de contour trop grand',
    consequence: 'Le motif précédent est conservé.',
    next: 'Réduisez le lissage ou la simplification, puis réessayez.',
  },
  raster_cleanup_area: {
    title: 'Nettoyage trop fort',
    consequence: 'Le motif précédent est conservé.',
    next: 'Réduisez le lissage ou la simplification, puis réessayez.',
  },
  recovery: {
    title: 'Récupération du projet nécessaire',
    consequence: 'L’ouverture normale est interrompue.',
    next: 'Choisissez la reprise proposée, si une copie valide existe. La cause est dans Détails.',
  },
  draft_conflict: {
    title: 'Le projet enregistré a changé',
    consequence: 'La copie n’a pas été appliquée.',
    next: 'Rouvrez le projet, puis examinez la saisie conservée.',
  },
  identity_conflict: {
    title: 'Le projet a changé',
    consequence: 'Cette action ne peut pas utiliser l’ancien état.',
    next: 'Rouvrez le projet avant de reprendre cette action.',
  },
  variant_conflict: {
    title: 'Le projet a changé',
    consequence: 'La variante n’a pas été créée.',
    next: 'Rouvrez le projet avant de créer la variante.',
  },
  workshop_conflict: {
    title: 'Le profil atelier a changé',
    consequence: 'Votre saisie reste à examiner.',
    next: 'Rechargez le profil avant de réappliquer votre saisie.',
  },
  workshop_profile: {
    title: 'Valeurs atelier à vérifier',
    consequence: 'Le profil enregistré reste conservé.',
    next: 'Renseignez des valeurs positives en mm, puis leur source avant confirmation.',
  },
  supplier_response: {
    title: 'Réponse d’Oxymax à compléter',
    consequence: 'Rien n’a été enregistré ; le projet reste inchangé.',
    next: 'Vérifiez la date, la référence, la quantité et la mesure de chaque règle confirmée.',
  },
  comparison_conflict: {
    title: 'La comparaison doit être actualisée',
    consequence: '',
    next: 'Actualisez les résultats sélectionnés, puis recommencez.',
  },
  comparison_export: {
    title: 'Export non confirmé',
    consequence: 'Des fichiers peuvent avoir été conservés.',
    next: 'Vérifiez leur emplacement dans Détails avant de réexporter.',
  },
  draft_creation: {
    title: 'Création non confirmée',
    consequence: 'Une copie peut avoir été conservée.',
    next: 'Rouvrez la bibliothèque pour vérifier la copie avant de recommencer.',
  },
  variant_creation: {
    title: 'Création non confirmée',
    consequence: 'Une copie peut avoir été conservée.',
    next: 'Rouvrez la bibliothèque pour vérifier la copie avant de recommencer.',
  },
  draft_access: {
    title: 'Bibliothèque inaccessible',
    consequence: '',
    next: 'Vérifiez les droits du dossier indiqué dans Détails, puis réessayez.',
  },
  storage_quota: {
    title: 'Espace local insuffisant',
    consequence: 'Votre saisie reste affichée.',
    next: 'Libérez de l’espace puis réessayez l’enregistrement.',
  },
  storage_unavailable: {
    title: 'Copie locale non enregistrée',
    consequence: 'Votre saisie reste affichée.',
    next: 'Gardez cette fenêtre ouverte et réessayez l’enregistrement.',
  },
  storage_contract: {
    title: 'Copie locale incompatible',
    consequence: 'Votre saisie reste affichée.',
    next: 'Examinez la copie dans Détails avant de la remplacer.',
  },
  resource_contract: {
    title: 'Exemple incompatible',
    consequence: 'Le projet ouvert est conservé.',
    next: 'Choisissez un autre exemple ou importez votre fichier.',
  },
  resource_unavailable: {
    title: 'Exemple indisponible',
    consequence: '',
    next: 'Réessayez ou choisissez un autre motif.',
  },
  native_contract: {
    title: 'Réponse incompatible',
    consequence: 'L’action n’est pas confirmée.',
    next: 'Rouvrez le projet avant de recommencer.',
  },
  native_shell: {
    title: 'Action non confirmée',
    consequence: '',
    next: 'Consultez Détails, puis réessayez depuis le projet affiché.',
  },
  file_contract: { title: 'Fichier incompatible', consequence: '', next: 'Vérifiez le contenu et le nom du fichier.' },
  file_read: {
    title: 'Lecture impossible',
    consequence: 'Votre saisie reste affichée.',
    next: 'Vérifiez le fichier ou choisissez-en un autre.',
  },
  clipboard_copy: { title: 'Copie non confirmée', consequence: '', next: 'Utilisez le téléchargement.' },
  file_download: {
    title: 'Téléchargement non confirmé',
    consequence: '',
    next: 'Vérifiez le dossier des téléchargements avant de réessayer.',
  },
  file_cleanup: { title: 'Nettoyage non confirmé', consequence: '', next: 'Vérifiez le téléchargement dans Détails.' },
  ai_retouch_inverted: {
    title: 'Image retouchée inversée',
    consequence: 'Le dessin est inchangé.',
    next: 'Inversez l’option « Noir = métal » dans Retouche IA puis relancez la réinsertion.',
  },
  ai_retouch_aspect: {
    title: 'Proportions de l’image incompatibles',
    consequence: 'Le dessin est inchangé.',
    next: 'Utilisez une image au même rapport largeur/hauteur que le gabarit (voir l’échelle indiquée) puis réimportez.',
  },
  ai_retouch_tangent_seam: {
    title: 'Couture tangente au bord du masque',
    consequence: 'Le dessin est inchangé.',
    next: 'Décalez légèrement la zone autorisée de quelques millimètres ou ajustez la retouche, puis réessayez.',
  },
  ai_retouch_empty: {
    title: 'Retouche sans effet dans la zone',
    consequence: 'Le dessin est inchangé.',
    next: 'Vérifiez que l’image modifie bien la zone autorisée, ajustez le seuil ou la polarité, puis réessayez.',
  },
};
const PROPOSAL_OPERATIONS = new Set([
  'propose_correction',
  'propose_composition_variants',
  'derive_composition_variant',
  'propose_junction_variants',
  'prepare_ai_retouch_handoff',
  'search_reinforcements',
  'reinsert_ai_retouch',
]);
export const KNOWN_ISSUE_CODES = [
  ...Object.keys(guidance),
  'schema',
  'input',
  'cancelled',
  'finding_repair',
  'search_memory',
  'coupon_photo',
];
/** Title of a refusal that wrote nothing (a one-click repair or a proposal), for the status bar; null otherwise. */
export function unchangedRefusal(value: unknown): string | null {
  if (!value) return null;
  const issue = operationIssue(value);
  return issue.consequence === 'Le dessin est inchangé.' ? issue.title : null;
}
export function isMissingProjectsFolderError(error: unknown): boolean {
  const parsed = parseError(error);
  return parsed.operation === 'documents_dir' || /Dossier Documents introuvable/i.test(parsed.message);
}
export function operationIssue(value: unknown): Issue {
  const { message, code, operation } = parseError(value);
  const wrap = (issue: Guidance): Issue => ({ ...issue, detail: message, code, operation });
  const comparing = operation === 'preview_import' || operation === 'prepare_import_candidate';
  if (code === 'schema' && (operation === 'configure' || comparing))
    return wrap({
      title: 'Réglages à compléter',
      consequence: 'Votre saisie reste affichée.',
      next: comparing ? 'Corrigez les champs signalés.' : 'Corrigez les champs signalés, puis appliquez les réglages.',
    });
  if (code === 'finding_repair')
    // The reason is the answer (which candidates were tried, why none fits). Only the worker's own French
    // sentences are shown; anything else stays in Détails, like every other raw message.
    return wrap({
      title: 'Aucune correction automatique',
      consequence: 'Le dessin est inchangé.',
      next: /^(Aucune correction automatique|Ce constat|Un îlot)/.test(message)
        ? message
        : 'Consultez Détails, puis corrigez le constat à la main.',
    });
  if (code === 'coupon_photo')
    // The reason is the answer. Only the worker's own French sentences are shown, as for a repair.
    return wrap({
      title: 'Photo du coupon',
      consequence: '',
      next: /^(Photo|Cette photo|Ce coupon|Date de la photo|Autorisation|Légende)/.test(message)
        ? message
        : 'Consultez Détails, puis vérifiez le fichier et sa fiche.',
    });
  if (code === 'search_memory')
    // The worker's sentence carries the figures: what one run needs and what is free.
    return wrap({
      title: 'Mémoire libre insuffisante',
      consequence: 'Le dessin est inchangé.',
      next: message.startsWith('Mémoire libre insuffisante')
        ? message
        : 'Fermez des applications ou choisissez une maille plus large.',
    });
  if ((!code || code === 'input') && operation && PROPOSAL_OPERATIONS.has(operation))
    // A refused proposal writes nothing (these operations are not journaled): the worker's sentence is the answer.
    // Its code is absent in the worker envelope and `input` once the typed transport has supplied its default.
    return wrap({ title: 'Aucune proposition', consequence: 'Le dessin est inchangé.', next: message });
  if (code && Object.hasOwn(guidance, code) && code !== 'native_shell') return wrap(guidance[code]);
  if (recoveryActions(message).length) return wrap(guidance.recovery);
  if (code === 'cancelled') {
    if (message === 'Opération annulée avant démarrage.')
      return wrap({
        title: 'Action annulée',
        consequence: 'Elle n’a pas démarré.',
        next: 'Relancez-la lorsque vous êtes prêt.',
      });
    if (operation === 'calculate')
      return { ...runIssue({ execution_status: 'cancelled', reason: message })!, code, operation };
    if (operation === 'search_reinforcements')
      return wrap({
        title: 'Recherche arrêtée',
        consequence: 'Le dessin est inchangé.',
        next: 'Les calculs déjà terminés seront repris si vous relancez la recherche sur ce dessin.',
      });
    if (operation === 'reinsert_ai_retouch' || operation === 'prepare_ai_retouch_handoff')
      return wrap({
        title: 'Retouche IA interrompue',
        consequence: 'Le dessin est inchangé.',
        next: 'Vos paramètres et l’image choisie restent conservés : ajustez-les ou relancez la réinsertion.',
      });
    return wrap({
      title: 'Action interrompue',
      consequence: 'Son résultat n’est pas confirmé.',
      next: 'Rouvrez le projet pour vérifier son état avant de réessayer.',
    });
  }
  if (message.startsWith('Source du projet modifiée'))
    return wrap({
      title: 'Source à vérifier',
      consequence: 'Le fichier du motif est absent ou a changé.',
      next: 'Rétablissez le fichier d’origine puis vérifiez le projet, ou importez le nouveau motif dans une copie.',
    });
  if (message.includes('Rapport largeur/hauteur'))
    return wrap({
      title: 'Proportions refusées',
      consequence: 'Le dessin ne peut pas garder ces dimensions.',
      next: 'Placez le motif sur la plaque, ou corrigez Largeur et Hauteur.',
    });
  if (/sans viewBox|viewBox invalide|dimensions.*nécessaires/i.test(message))
    return wrap({
      title: 'Dimensions du dessin manquantes',
      consequence: '',
      next: 'Renseignez les dimensions du dessin, puis réimportez-le.',
    });
  if (/contour ouvert|Chemin SVG ouvert/i.test(message))
    return wrap({
      title: 'Contour ouvert',
      consequence: '',
      next: 'Fermez les contours du dessin, puis réimportez-le.',
    });
  if (/unités millimètres|INSUNITS|unité.*inconnue/i.test(message))
    return wrap({
      title: 'Unité du dessin à préciser',
      consequence: '',
      next: 'Enregistrez le dessin en millimètres, puis réimportez-le.',
    });
  if (operation === 'documents_dir' || /Dossier Documents introuvable/i.test(message))
    return wrap({
      title: 'Dossier Documents introuvable',
      consequence: 'Le dossier par défaut des projets n’est pas disponible sur ce poste.',
      next: 'Cliquez sur « Choisir un dossier » pour enregistrer le projet importé sans ressaisir votre fichier.',
    });
  if (operation === 'report_open')
    return wrap({
      title: 'Rapport non ouvert',
      consequence: '',
      next: 'Vérifiez son fichier dans Détails, puis rouvrez-le.',
    });
  if (operation === 'dialog_open' || operation === 'dialog_save')
    return wrap({
      title: 'Sélection interrompue',
      consequence: '',
      next: 'Réessayez et choisissez un emplacement accessible.',
    });
  if (operation === 'new_project' || operation === 'analyze' || operation === 'check_generated_svg')
    return wrap({
      title: operation === 'analyze' ? 'Analyse interrompue' : 'Dessin refusé',
      consequence: '',
      next: 'Vérifiez les contours et les dimensions indiqués dans Détails, puis recommencez.',
    });
  if (code === 'schema')
    return wrap({
      title: 'Format refusé',
      consequence: 'Ces données ne peuvent pas être utilisées.',
      next: 'Rouvrez le projet. Si le refus persiste, examinez Détails.',
    });
  if (code && Object.hasOwn(guidance, code)) return wrap(guidance[code]);
  return wrap({
    title: 'Opération interrompue',
    consequence: 'La réussite de l’action n’est pas confirmée.',
    next: 'Consultez Détails et rouvrez le projet avant de réessayer.',
  });
}

export function capabilityIssue(reason: unknown, detail: unknown): Issue | null {
  const text = typeof detail === 'string' ? detail : '';
  if (reason === 'docker_unavailable')
    return {
      title: 'Docker inaccessible',
      consequence: 'Le solveur ne peut pas démarrer localement.',
      next: 'Vérifiez que Docker est installé, démarré et accessible à votre compte, puis actualisez le diagnostic.',
      detail: text,
    };
  if (reason === 'image_missing')
    return {
      title: 'Image du solveur indisponible',
      consequence: 'Docker répond mais l’image requise n’a pas pu être inspectée.',
      next: 'Installez ou reconstruisez l’image indiquée dans le diagnostic, puis actualisez. Aucun téléchargement automatique.',
      detail: text,
    };
  if (reason === 'native_linux_x86_required')
    return {
      title: 'Code_Aster nécessite Linux x86',
      consequence: 'Ce parcours local n’est pas disponible sur le moteur Docker détecté.',
      next: 'Utilisez la machine Linux x86 configurée pour Code_Aster, ou sélectionnez explicitement un autre solveur disponible.',
      detail: text,
    };
  return null;
}

export function runIssue(run: Record<string, any> | null | undefined): Issue | null {
  if (!run) return null;
  if (run.read_error)
    return {
      title: 'Preuve de calcul refusée',
      consequence: 'Ces fichiers ne peuvent pas servir de résultat vérifié.',
      next: 'Consultez la cause avant de rouvrir une sauvegarde ou de lancer un nouveau calcul.',
      detail: String(run.read_error),
    };
  const status = run.data?.execution_status ?? run.execution_status;
  const detail = String(run.data?.reason ?? run.reason ?? 'Aucun détail supplémentaire enregistré.');
  if (status === 'timed_out')
    return {
      title: 'Délai de calcul dépassé',
      consequence: 'Cette tentative ne fournit pas de résultat complet accepté.',
      next: 'Examinez le rapport et les limites configurées. Réduisez le coût du cas ou ajustez explicitement une limite avant un nouveau calcul.',
      detail,
    };
  if (status === 'cancelled')
    return {
      title: 'Calcul annulé',
      consequence: 'Cette tentative ne constitue pas un calcul terminé.',
      next: 'Consultez le rapport s’il est disponible. Relancez explicitement le calcul lorsque vous êtes prêt.',
      detail: harmonizedCancellationReason(run.reason, run.data?.reason),
    };
  const diagnostic = run.data?.failure_diagnostic ?? run.failure_diagnostic;
  const titles: Record<string, string> = {
    mesh_resource_limit: 'Maillage trop volumineux',
    mesh_quality_refused: 'Qualité du maillage insuffisante',
    mesh_process_failed: 'Maillage interrompu',
    solver_feature_unavailable: 'Méthode indisponible dans le solveur',
    solver_precision_refused: 'Précision du solveur insuffisante',
    solver_matrix_singular: 'Système de calcul presque singulier',
    solver_not_converged: 'Résolution sans convergence',
    supports_insufficient: 'Appuis insuffisants',
    panel_in_pieces: 'Panneau en plusieurs morceaux',
    solver_killed: 'Processus solveur arrêté',
    solver_output_refused: 'Sorties du solveur refusées',
  };
  if (
    status === 'failed' &&
    diagnostic?.schema_version === 1 &&
    Object.hasOwn(titles, diagnostic.code) &&
    typeof diagnostic.message === 'string' &&
    typeof diagnostic.action === 'string'
  )
    return {
      title: titles[diagnostic.code],
      consequence: 'Cette tentative ne fournit pas de résultat mécanique accepté.',
      next:
        diagnostic.code === 'mesh_resource_limit'
          ? 'Réduisez la densité du maillage, puis relancez le calcul.'
          : diagnostic.code === 'mesh_quality_refused'
            ? 'Corrigez le motif ou le maillage avant de relancer.'
            : diagnostic.code === 'solver_feature_unavailable'
              ? 'Vérifiez la méthode et le solveur choisis dans le rapport.'
              : ['solver_matrix_singular', 'solver_not_converged'].includes(diagnostic.code)
                ? 'Vérifiez les appuis, puis comparez avec un autre maillage ou avec CalculiX.'
                : diagnostic.code === 'supports_insufficient'
                  ? 'Corrigez les appuis avant de relancer.'
                  : diagnostic.code === 'panel_in_pieces'
                    ? 'Reliez les morceaux de métal avant de relancer.'
                    : 'Consultez le rapport détaillé avant de relancer le calcul.',
      recordedAction: diagnostic.action,
      detail: diagnostic.message,
    };
  if (status === 'failed')
    return {
      title: 'Calcul échoué',
      consequence: 'Cette tentative ne fournit pas de résultat mécanique accepté.',
      next: 'Consultez le rapport : maillage, appuis, sorties du solveur et ressources. Vérifiez aussi les capacités de la machine avant de relancer.',
      detail,
    };
  return null;
}
