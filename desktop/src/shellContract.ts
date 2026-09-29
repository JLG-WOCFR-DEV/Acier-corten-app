/** Boundaries for the theme migration. main.tsx stays the atelier shell. */

export type ThemePreference = 'light' | 'dark' | 'system';

/** Product display preference. The probe page must not write this key. */
export const THEME_STORAGE_KEY = 'oxypanel.theme';

/** Compatibility page only, so a probe cannot seed the product preference. */
export const PROBE_THEME_STORAGE_KEY = 'oxypanel.theme.probe';

/** Panel widths already persist here. A theme value does not belong in this JSON. */
export const PANEL_WIDTH_STORAGE_KEY = 'oxypanel.panels';

export function readThemePreference(stored: string | null | undefined): ThemePreference {
  if (stored === 'light' || stored === 'dark' || stored === 'system') return stored;
  return 'system';
}

export type WorkspaceMode = 'geometry' | 'mechanics' | 'results' | 'variants';
export type MetalView = '2d' | '3d';

/** One selection, shared by the view, the figures, the history, and the export. */
export type SharedSelection = {
  projectPath: string | null;
  panel: number;
  revision: string | null;
  calculationId: string | null;
};

/** Editing copy owned by App state. Navigation and theme leave it in place. */
export type EditingState = {
  draft: unknown;
  unsaved: boolean;
};

export type ViewState = {
  mode: WorkspaceMode;
  view: MetalView;
  /** Plate3D remount key. A theme change keeps this string. */
  sceneKey: string;
};

/** F04 shell. F01 does not render it. Theme is not a field of the project file. */
export type AppShellState = {
  selection: SharedSelection;
  editing: EditingState;
  view: ViewState;
  theme: ThemePreference;
};

/** Atelier tabs, or the motif library. Opening the library is not an atelier tab. */
export type NavigationTarget = WorkspaceMode | 'library';

/** Observations for the panel already selected. */
export type InspectorContext = {
  panel: number;
  mode: WorkspaceMode;
  unsaved: boolean;
};

/**
 * Figures come from summarizeRun and numericalVerdict on the selected run.
 * Qualification stays its own state.
 */
export type ResultContext = {
  calculationId: string | null;
  revision: string | null;
  executionStatus: string | null;
  numerical: string;
  qualification: 'Non évaluée';
};

export function presentResult(input: Omit<ResultContext, 'qualification'>): ResultContext {
  return {...input, qualification: 'Non évaluée'};
}

export type KeptState = {
  operations: readonly [];
  draft: unknown;
  unsaved: boolean;
  sceneKey: string;
};

/** A theme change emits no worker operation and keeps the editing copy and the scene key. */
export function themeChangeKeepsState(state: EditingState & {sceneKey: string}): KeptState {
  return {operations: [], draft: state.draft, unsaved: state.unsaved, sceneKey: state.sceneKey};
}

/** Alt+1–4 and the tab buttons only change mode and view. The editing copy stays. */
export function navigationKeepsEditing<T extends EditingState>(state: T): T {
  return state;
}

/** The tab click itself emits no worker operation. */
export function tabChangeOperations(): readonly [] {
  return [];
}

export type SceneReadInput = {
  mode: WorkspaceMode;
  view: MetalView;
  hasData: boolean;
  sceneKey: string;
  busy: boolean;
  alreadyAttempted: boolean;
  hasSceneRun: boolean;
};

/**
 * Same gate as the view_3d effect in main.tsx.
 * Theme is not an input. calculate, analyze, and configure are not outputs.
 */
export function sceneReadOperation(input: SceneReadInput): 'view_3d' | null {
  const wantsScene = input.view === '3d' || (input.mode === 'results' && input.hasSceneRun);
  if (!wantsScene || (input.mode !== 'geometry' && input.mode !== 'results') || !input.hasData || !input.sceneKey) return null;
  if (input.busy || input.alreadyAttempted) return null;
  return 'view_3d';
}

/**
 * Display required from F08, and the behavior calculate() has today.
 * F01 records both. It does not change the window or the worker.
 */
export const cancellationDisplay = {
  required: 'keep-last-valid-view',
  current: 'opens-3d-and-reports-interruption',
  history: 'show-cancelled-attempt',
  relaunch: 'new-execution-id',
  fictitiousDisplacement: false,
} as const;
