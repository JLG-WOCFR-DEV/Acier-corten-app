import type { Command } from '../commands';
import { journeyPrimary, type JourneyStep } from '../journeyContract';
import { journeyStatus } from '../journeyMessages';
import { unchangedRefusal } from '../actionableError';
import type { MachineDiagnostic } from '../machineCapabilitiesModel';
import { UNSAVED_MESSAGE } from '../sessionState';
import { shellPrimary, toolEntries } from '../shellFrame';
import type { Data } from '../workbench/types';
import type { WorkbenchModel } from './workbenchModel';

export type ShellModelInput = {
  data: Data | null;
  native: boolean;
  busy: boolean;
  calculating?: boolean;
  /** The running task only copies the entry in progress. */
  saving?: boolean;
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
  calculating = false,
  saving = false,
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
  const {
    exportState,
    packagePanelsReady,
    packageQuantityReady,
    packageQuantityInvalid,
    selected,
    usable,
    newestStatus,
  } = model;
  // The recovery copy follows every pause in the typing: the entry still waits, and saving it stays open.
  const held = busy && !saving;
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
    packageQuantityInvalid,
    error: !!error,
    unconfirmed: unconfirmedProject,
  };
  const footerStatus = journeyStatus({
    ...journeyContext,
    busy: held,
    refusal: unchangedRefusal(error),
    step: journeyStep,
    mode,
    operation: currentOperation,
    observations:
      journeyStep === 'dossier'
        ? (data?.panels?.reduce((sum: number, p: Data) => sum + (p.findings?.length ?? 0), 0) ?? 0)
        : (selected?.findings?.length ?? 0),
  });
  // With an entry waiting, the primary action is always to save it.
  const primaryBusy = unsaved ? held : busy;
  const primary =
    mode === 'geometry' || !data
      ? journeyPrimary(journeyStep, { ...journeyContext, busy: primaryBusy })
      : shellPrimary({
          mode,
          native,
          busy: primaryBusy || calculating,
          hasProject: !!data,
          unsaved,
          usable,
          solverAvailable,
          interrupted: newestStatus === 'cancelled',
        });
  const tools = toolEntries({ native, busy, hasProject: !!data, usable });
  // Every Tools menu entry is a palette command too, with the same label and conditions.
  const tool = (id: string, shortcut?: string): Command => {
    const { label, enabled, reason } = tools.find((entry) => entry.id === id)!;
    return shortcut ? { id, label, shortcut, enabled, reason } : { id, label, enabled, reason };
  };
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
    tool('cutting-prompt'),
    tool('open-project'),
    {
      id: 'analyze',
      label: 'Analyser la géométrie',
      enabled: native && !busy && !!data && !unsaved,
      reason: unavailable || (!data ? 'Ouvrez un projet.' : unsaved ? UNSAVED_MESSAGE : ''),
    },
    {
      id: 'save-config',
      label: 'Enregistrer la configuration',
      enabled: native && !held && !!unsaved,
      reason: (held || !native ? unavailable : '') || (!unsaved ? 'Aucun réglage à enregistrer.' : ''),
    },
    {
      id: 'calculate',
      label: newestStatus === 'cancelled' ? 'Relancer' : 'Lancer le calcul',
      enabled: native && !busy && !calculating && usable && capabilities?.solvers?.[solver]?.available !== false,
      reason: !native
        ? 'Aperçu en lecture seule.'
        : busy
          ? 'Opération en cours.'
          : calculating
            ? 'Calcul mécanique en cours.'
            : !usable
              ? 'Enregistrez et analysez la géométrie.'
              : capabilities?.solvers?.[solver]?.available === false
                ? 'Solveur indisponible sur cette machine.'
                : '',
    },
    tool('workshop-profile'),
    tool('site-mounting'),
    tool('export-review'),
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
      id: 'adapt-format',
      label: 'Adapter le dessin à un autre format…',
      enabled: native && !busy && !!data && !unsaved && !data.project.dirty,
      reason:
        unavailable ||
        (!data ? 'Ouvrez un projet.' : unsaved ? UNSAVED_MESSAGE : data.project.dirty ? 'Analysez le dessin.' : ''),
    },
    {
      id: 'compose-series',
      label: 'Composer une série de panneaux…',
      enabled: native && !busy && !!data && !unsaved && !data.project.dirty,
      reason:
        unavailable ||
        (!data ? 'Ouvrez un projet.' : unsaved ? UNSAVED_MESSAGE : data.project.dirty ? 'Analysez le dessin.' : ''),
    },
    {
      id: 'restore-project',
      label: 'Restaurer une sauvegarde complète…',
      enabled: native && !busy && !unsaved,
      reason: unavailable || (unsaved ? UNSAVED_MESSAGE : ''),
    },
    tool('machine-capabilities'),
    tool('debug-log', 'Alt+D'),
  ];
  return { journeyContext, footerStatus, primary, tools, commandList };
}
