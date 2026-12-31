import { recoveryActions } from './recoveryActions.ts';

/** What « Mes projets » says of a project it cannot read, and the button that leads to its recovery.
 * Opening it writes nothing: the refusal then offers the copies that are really valid. */
export function projectDamage(error: string) {
  if (/version (de projet )?future/i.test(error))
    return {
      state: 'Projet plus récent que l’application',
      next: 'Mettez l’application à jour pour l’ouvrir. Ses fichiers ne changent pas.',
      action: 'Examiner',
    };
  if (recoveryActions(error).length)
    return {
      state: 'Fichier du projet abîmé · fichiers conservés',
      next: 'Choisissez Récupérer pour voir si une copie valide existe. Rien n’est remplacé sans votre accord.',
      action: 'Récupérer',
    };
  return {
    state: 'Projet à vérifier · fichiers conservés',
    next: 'Choisissez Examiner pour voir la cause.',
    action: 'Examiner',
  };
}
