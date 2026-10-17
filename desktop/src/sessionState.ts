/** Decisions shared by the native window and the read-only browser preview. */

export const UNSAVED_MESSAGE =
  'Enregistrez ou abandonnez les réglages affichés avant cette opération. La saisie n’est pas envoyée.';

export function explicitSaveBlock(unsaved: boolean): string | null {
  return unsaved ? UNSAVED_MESSAGE : null;
}

export function configurationReady(dirty: boolean, unsaved: boolean, analyzed: boolean, panelCount: number): boolean {
  return !dirty && !unsaved && analyzed && panelCount > 0;
}

export function studiesForPanel<T extends { panel?: number }>(studies: T[], panel: number): T[] {
  return studies.filter((study) => study.panel === panel);
}

export function displayedScene<T extends { key: string }>(scene: T | null, activeKey: string): T | null {
  return scene && scene.key === activeKey ? scene : null;
}

export function acceptSceneResponse(requestKey: string, activeKey: string): boolean {
  return requestKey === activeKey;
}

export function resultContext(matchesActive: boolean, unsaved: boolean): { long: string; short: string } {
  if (matchesActive && !unsaved) return { long: 'Configuration courante', short: 'courant' };
  return { long: 'Ancienne configuration', short: 'ancien' };
}

export function geometryViewMessage(hasRevision: boolean): string | null {
  return hasRevision ? null : 'Analysez le motif pour afficher la tôle en 3D.';
}

export const WEBGL_UNAVAILABLE = 'La vue 3D nécessite WebGL 2. Les valeurs et le rapport restent disponibles.';
export const WEBGL_LOST = 'Contexte graphique perdu. Revenez à la vue 2D puis ouvrez à nouveau la 3D.';
