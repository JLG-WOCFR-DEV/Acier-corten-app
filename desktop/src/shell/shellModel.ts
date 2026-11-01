import type { Command } from '../commands';
import { journeyPrimary, type JourneyStep } from '../journeyContract';
import { journeyStatus } from '../journeyMessages';
import type { MachineDiagnostic } from '../machineCapabilities';
import { UNSAVED_MESSAGE } from '../sessionState';
import { shellPrimary, toolEntries } from '../shellFrame';
import type { Data } from '../workbench/types';
import type { WorkbenchModel } from './workbenchModel';

export type ShellModelInput = {
  data: Data | null;
  native: boolean;
  busy: boolean;
  unsaved: boolean;
  error: string;
  unconfirmedProject: boolean;
  proposal: Data | null;
  livePreview: Data | null;
  journeyStep: JourneyStep;
  mode: string;
  currentOperation: string;
  solver: string;
  capabilities: MachineDiagnostic | null;
  model: WorkbenchModel;
};

/** Journey status, primary action, tool menu and command palette entries. Display only: no worker operation. */
export function shellModel({
  data,
  native,
  busy,
  unsaved,
  error,
  unconfirmedProject,
  proposal,
  livePreview,
  journeyStep,
  mode,
  currentOperation,
  solver,
  capabilities,
  model,
}: ShellModelInput) {
  const { exportState, packagePanelsReady, packageQuantityReady, selected, usable, newestStatus } = model;
  const unavailable = !native ? 'Aperçu en lecture seule.' : busy ? 'Opération en cours.' : '';
  const solverAvailable = capabilities?.solvers?.[solver]?.available !== false;
  const journeyContext = {
    hasProject: !!data,
    native,
    busy,
    unsaved,
    dirty: !!data?.project.dirty,
    hasRevision: !!data?.project.active_revision,
    pendingPreview: !!proposal || !!livePreview,
    canExport: exportState.canExport,
    packagePanelsReady,
    packageQuantityReady,
    error: !!error,
    unconfirmed: unconfirmedProject,
  };
  const footerStatus = journeyStatus({
    ...journeyContext,
    step: journeyStep,
    mode,
    operation: currentOperation,
    observations:
      journeyStep === 'dossier'
        ? (data?.panels?.reduce((sum: number, p: Data) => sum + (p.findings?.length ?? 0), 0) ?? 0)
        : (selected?.findings?.length ?? 0),
  });
  const primary =
    mode === 'geometry' || !data
      ? journeyPrimary(journeyStep, journeyContext)
      : shellPrimary({
          mode,
          native,
          busy,
          hasProject: !!data,
          unsaved,
          usable,
          solverAvailable,
          interrupted: newestStatus === 'cancelled',
        });
  const tools = toolEntries({ native, busy, hasProject: !!data, usable });
  const commandList: Command[] = [
    { id: 'go-motif', label: 'Motif', shortcut: 'Alt+1', enabled: !!data, reason: data ? '' : 'Ouvrez un projet.' },
    {
      id: 'go-dossier',
      label: 'Dossier atelier',
      shortcut: 'Alt+3',
      enabled: !!data,
      reason: data ? '' : 'Ouvrez un projet.',
    },
    {
      id: 'go-geometry',
      label: 'Découpe',
      shortcut: 'Alt+2',
      enabled: !!data,
      reason: data ? '' : 'Ouvrez un projet.',
    },
    {
      id: 'go-mechanics',
      label: 'Configuration mécanique',
      enabled: !!data,
      reason: data ? '' : 'Ouvrez un projet.',
    },
    {
      id: 'go-results',
      label: 'Résultats et historique',
      enabled: !!data,
      reason: data ? '' : 'Ouvrez un projet.',
    },
    {
      id: 'go-variants',
      label: 'Épaisseurs',
      shortcut: 'Alt+4',
      enabled: !!data,
      reason: data ? '' : 'Ouvrez un projet.',
    },
    { id: 'view-2d', label: 'Dessin 2D', enabled: !!data, reason: data ? '' : 'Ouvrez un projet.' },
    { id: 'view-3d', label: 'Vue 3D', enabled: !!data, reason: data ? '' : 'Ouvrez un projet.' },
    { id: 'create-project', label: 'Choisir un motif', enabled: !busy, reason: busy ? 'Opération en cours.' : '' },
    { id: 'import-file', label: 'Importer mon fichier…', enabled: native && !busy, reason: unavailable },
    {
      id: 'cutting-prompt',
      label: 'Décrire une idée',
      enabled: !busy,
      reason: busy ? 'Opération en cours.' : '',
    },
    { id: 'open-project', label: 'Ouvrir un projet', enabled: native && !busy, reason: unavailable },
    {
      id: 'analyze',
      label: 'Analyser la géométrie',
      enabled: native && !busy && !!data && !unsaved,
      reason: unavailable || (!data ? 'Ouvrez un projet.' : unsaved ? UNSAVED_MESSAGE : ''),
    },
    {
      id: 'save-config',
      label: 'Enregistrer la configuration',
      enabled: native && !busy && !!unsaved,
      reason: unavailable || (!unsaved ? 'Aucun réglage à enregistrer.' : ''),
    },
    {
      id: 'calculate',
      label: newestStatus === 'cancelled' ? 'Relancer' : 'Lancer le calcul',
      enabled: native && !busy && usable && capabilities?.solvers?.[solver]?.available !== false,
      reason: !native
        ? 'Aperçu en lecture seule.'
        : busy
          ? 'Opération en cours.'
          : !usable
            ? 'Enregistrez et analysez la géométrie.'
            : capabilities?.solvers?.[solver]?.available === false
              ? 'Solveur indisponible sur cette machine.'
              : '',
    },
    // The workshop rules and the site live in the Tools menu; the palette reaches them too.
    ...tools
      .filter((tool) => tool.id === 'workshop-profile' || tool.id === 'site-mounting')
      .map(({ id, label, enabled, reason }) => ({ id, label, enabled, reason })),
    {
      id: 'export-review',
      label: 'Exporter la revue',
      enabled: native && !busy && usable,
      reason: !native
        ? 'Aperçu en lecture seule.'
        : busy
          ? 'Opération en cours.'
          : !usable
            ? 'Enregistrez et analysez la géométrie.'
            : '',
    },
    {
      id: 'backup-project',
      label: 'Sauvegarder le projet complet…',
      enabled: native && !busy && !!data && !unsaved,
      reason: unavailable || (!data ? 'Ouvrez un projet.' : unsaved ? UNSAVED_MESSAGE : ''),
    },
    {
      id: 'duplicate-project',
      label: 'Créer une variante indépendante du projet',
      enabled: native && !busy && !!data && !unsaved,
      reason: unavailable || (!data ? 'Ouvrez un projet.' : unsaved ? UNSAVED_MESSAGE : ''),
    },
    {
      id: 'restore-project',
      label: 'Restaurer une sauvegarde complète…',
      enabled: native && !busy && !unsaved,
      reason: unavailable || (unsaved ? UNSAVED_MESSAGE : ''),
    },
    { id: 'machine-capabilities', label: 'Capacités de la machine', enabled: true, reason: '' },
    { id: 'debug-log', label: 'Journal de débogage', shortcut: 'Alt+D', enabled: true, reason: '' },
  ];
  return { journeyContext, footerStatus, primary, tools, commandList };
}
