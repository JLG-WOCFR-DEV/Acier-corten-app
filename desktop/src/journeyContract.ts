import type { ShellAction } from './shellFrame';

export type JourneyStep = 'motif' | 'cutting' | 'dossier';
export const JOURNEY_STEPS = [
  { id: 'motif', label: 'Motif', icon: 'library', shortcut: 'Alt+1' },
  { id: 'cutting', label: 'Découpe', icon: 'check', shortcut: 'Alt+2' },
  { id: 'dossier', label: 'Dossier atelier', icon: 'download', shortcut: 'Alt+3' },
] as const;

export type JourneyContext = {
  hasProject: boolean;
  native: boolean;
  busy: boolean;
  unsaved: boolean;
  dirty: boolean;
  hasRevision: boolean;
  pendingPreview: boolean;
  canExport: boolean;
  packagePanelsReady: boolean;
  packageQuantityReady: boolean;
  /** Not ready because the entry is wrong, rather than only waiting to be saved. */
  packageQuantityInvalid?: boolean;
  error: boolean;
  unconfirmed?: boolean;
};
export type JourneyState = 'empty' | 'loading' | 'error' | 'stale' | 'preview' | 'ready';

/** Presentation state only. Navigation never records a review or changes a project. */
export function journeyState(context: JourneyContext): JourneyState {
  if (context.busy) return 'loading';
  if (context.error) return 'error';
  if (!context.hasProject) return 'empty';
  if (context.unconfirmed || context.unsaved || context.dirty || !context.hasRevision) return 'stale';
  if (context.pendingPreview) return 'preview';
  return 'ready';
}

export function journeyPrimary(step: JourneyStep, context: JourneyContext): ShellAction {
  const gate = !context.native ? 'Aperçu en lecture seule.' : context.busy ? 'Opération en cours.' : '';
  if (!context.hasProject)
    return {
      id: 'create-project',
      label: 'Choisir un motif',
      enabled: !context.busy,
      reason: context.busy ? gate : '',
    };
  if (context.unsaved) return { id: 'save-config', label: 'Enregistrer', enabled: !gate, reason: gate };
  if (step === 'motif') return { id: 'go-cutting', label: 'Voir la découpe', enabled: true, reason: '' };
  if (step === 'cutting' && context.canExport)
    return { id: 'go-dossier', label: 'Préparer le dossier', enabled: true, reason: '' };
  if (step === 'cutting')
    return {
      id: 'analyze',
      label: 'Analyser',
      enabled: !gate && !context.pendingPreview,
      reason: gate || (context.pendingPreview ? 'Appliquez ou quittez l’aperçu.' : ''),
    };
  const enabled = !gate && context.canExport && context.packagePanelsReady && context.packageQuantityReady;
  return {
    id: 'export-cutting-package',
    label: 'Exporter le dossier',
    enabled,
    reason:
      gate ||
      (!context.canExport
        ? 'Vérifiez la découpe.'
        : !context.packagePanelsReady
          ? 'Vérifiez tous les panneaux.'
          : !context.packageQuantityReady
            ? context.packageQuantityInvalid
              ? 'Corrigez la quantité.'
              : 'Enregistrez les quantités.'
            : ''),
  };
}
