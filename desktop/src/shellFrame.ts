/** Shell decisions for the atelier frame. Display only: no worker operation. */

export const SHORT_WINDOW_HEIGHT = 800;

export type ShellAction = {
  id: string;
  label: string;
  enabled: boolean;
  reason: string;
};

export type ShellPrimaryInput = {
  mode: string;
  native: boolean;
  busy: boolean;
  hasProject: boolean;
  unsaved: boolean;
  usable: boolean;
  solverAvailable: boolean;
  /** The newest attempt on this panel was cancelled. The label changes; the command stays calculate. */
  interrupted?: boolean;
};

const READ_ONLY = 'Aperçu en lecture seule.';
const BUSY = 'Opération en cours.';
const NEED_PROJECT = 'Ouvrez un projet.';
const NEED_ANALYSIS = 'Enregistrez et analysez la géométrie.';
const SOLVER = 'Solveur indisponible sur cette machine.';

function blocked(native: boolean, busy: boolean): string {
  if (!native) return READ_ONLY;
  if (busy) return BUSY;
  return '';
}

/** The header action. An unsaved copy stays the copy: this chooses a label, it does not clear it. */
export function shellPrimary(input: ShellPrimaryInput): ShellAction {
  const gate = blocked(input.native, input.busy);
  if (!input.hasProject)
    return {
      id: 'open-project',
      label: 'Ouvrir un projet',
      enabled: input.native && !input.busy,
      reason: gate || NEED_PROJECT,
    };
  if (input.unsaved)
    return { id: 'save-config', label: 'Enregistrer', enabled: input.native && !input.busy, reason: gate };
  if (input.mode === 'geometry')
    return { id: 'analyze', label: 'Analyser la géométrie', enabled: input.native && !input.busy, reason: gate };
  if (input.mode === 'mechanics' || input.mode === 'results') {
    const enabled = input.native && !input.busy && input.usable && input.solverAvailable;
    return {
      id: 'calculate',
      label: input.interrupted ? 'Relancer' : 'Lancer le calcul',
      enabled,
      reason: gate || (!input.usable ? NEED_ANALYSIS : !input.solverAvailable ? SOLVER : ''),
    };
  }
  return {
    id: 'variants-view',
    label: 'Comparer les épaisseurs',
    enabled: false,
    reason: 'Le comparatif se règle dans la vue. L’en-tête ne lance pas de calcul.',
  };
}

export function saveStatusLabel(hasProject: boolean, unsaved: boolean): string {
  if (!hasProject) return 'Aucun projet ouvert';
  return unsaved ? 'Modifications non enregistrées' : 'Enregistré';
}

export function isShortWindow(height: number): boolean {
  return height < SHORT_WINDOW_HEIGHT;
}

export type ToolEntry = ShellAction & { group: 'diagnostic' | 'atelier' };

/** Outils groups the machine diagnostic and the journals. Disabled entries keep a reason. */
export function toolEntries(input: {
  native: boolean;
  busy: boolean;
  hasProject: boolean;
  usable: boolean;
}): ToolEntry[] {
  const gate = blocked(input.native, input.busy);
  return [
    { group: 'diagnostic', id: 'machine-capabilities', label: 'Capacités de la machine', enabled: true, reason: '' },
    { group: 'diagnostic', id: 'debug-log', label: 'Journal de débogage', enabled: true, reason: '' },
    { group: 'atelier', id: 'commands', label: 'Toutes les commandes', enabled: true, reason: '' },
    {
      group: 'atelier',
      id: 'cutting-prompt',
      label: 'Décrire une idée',
      enabled: !input.busy,
      reason: input.busy ? BUSY : '',
    },
    {
      group: 'atelier',
      id: 'open-project',
      label: 'Ouvrir un projet',
      enabled: input.native && !input.busy,
      reason: gate,
    },
    {
      group: 'atelier',
      id: 'workshop-profile',
      label: 'Profil atelier',
      enabled: input.native && !input.busy && input.hasProject,
      reason: gate || (!input.hasProject ? NEED_PROJECT : ''),
    },
    {
      group: 'atelier',
      id: 'site-mounting',
      label: 'Site et pose',
      enabled: !input.busy && input.hasProject,
      reason: input.busy ? BUSY : !input.hasProject ? NEED_PROJECT : '',
    },
    {
      group: 'atelier',
      id: 'export-review',
      label: 'Exporter la revue',
      enabled: input.native && !input.busy && input.usable,
      reason: gate || (!input.usable ? NEED_ANALYSIS : ''),
    },
  ];
}
