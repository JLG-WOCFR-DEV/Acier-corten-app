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

/** Enough of Storage for the preference. A thrown method is a storage error, not a crash. */
export type ThemeStorage = {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
};

export function loadThemePreference(storage: ThemeStorage | null | undefined): ThemePreference {
  if (!storage) return 'system';
  try {
    return readThemePreference(storage.getItem(THEME_STORAGE_KEY));
  } catch {
    return 'system';
  }
}

/** Writes only oxypanel.theme. Returns false when storage refuses the write. */
export function saveThemePreference(storage: ThemeStorage | null | undefined, preference: ThemePreference): boolean {
  if (!storage) return false;
  try {
    storage.setItem(THEME_STORAGE_KEY, preference);
    return true;
  } catch {
    return false;
  }
}

/**
 * Absent key: leave storage alone.
 * Any other value that is not exactly light, dark, or system: write system.
 * A thrown read or write does not crash.
 */
export function repairedThemeWrite(storage: ThemeStorage | null | undefined): 'unchanged' | 'repaired' | 'unavailable' {
  if (!storage) return 'unavailable';
  let stored: string | null;
  try {
    stored = storage.getItem(THEME_STORAGE_KEY);
  } catch {
    return 'unavailable';
  }
  if (stored === null || stored === 'light' || stored === 'dark' || stored === 'system') return 'unchanged';
  try {
    storage.setItem(THEME_STORAGE_KEY, 'system');
    return 'repaired';
  } catch {
    return 'unavailable';
  }
}

export function resolveTheme(preference: ThemePreference, systemIsDark: boolean): 'light' | 'dark' {
  if (preference === 'system') return systemIsDark ? 'dark' : 'light';
  return preference;
}

/** Light and dark stay put when the system preference changes. */
export function themeTracksSystem(preference: ThemePreference): boolean {
  return preference === 'system';
}

export type WorkspaceMode = 'geometry' | 'mechanics' | 'results' | 'variants';
export type MetalView = '2d' | '3d' | 'sheet' | 'modal';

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
  return { ...input, qualification: 'Non évaluée' };
}

export type KeptState = {
  operations: readonly [];
  draft: unknown;
  unsaved: boolean;
  sceneKey: string;
};

/** A theme change emits no worker operation and keeps the editing copy and the scene key. */
export function themeChangeKeepsState(state: EditingState & { sceneKey: string }): KeptState {
  return { operations: [], draft: state.draft, unsaved: state.unsaved, sceneKey: state.sceneKey };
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
  /** False when the selected calculation has no completed stress map. Omitted for geometry. */
  stressMap?: boolean;
};

/**
 * Same gate as the view_3d effect in main.tsx.
 * Theme is not an input. calculate, analyze, and configure are not outputs.
 */
export function sceneReadOperation(input: SceneReadInput): 'view_3d' | null {
  if (input.view === 'modal' || (input.hasSceneRun && input.stressMap === false)) return null;
  const wantsScene = input.view === '3d' || input.view === 'sheet' || (input.mode === 'results' && input.hasSceneRun);
  if (!wantsScene || (input.mode !== 'geometry' && input.mode !== 'results') || !input.hasData || !input.sceneKey)
    return null;
  if (input.busy || input.alreadyAttempted) return null;
  return 'view_3d';
}

/**
 * F08 keeps the last valid view. The worker cancel command is unchanged.
 */
export const cancellationDisplay = {
  required: 'keep-last-valid-view',
  current: 'keep-last-valid-view',
  history: 'show-cancelled-attempt',
  relaunch: 'new-execution-id',
  fictitiousDisplacement: false,
} as const;

/**
 * MotifGallery closes its preview on Escape unless the target is inside a dialog.
 * The same decision guards the probe preview, so a portaled dialog keeps the preview open.
 */
export function motifPreviewStaysOpen(
  key: string,
  alt: boolean,
  ctrl: boolean,
  meta: boolean,
  targetInsideDialog: boolean,
): boolean {
  if (key !== 'Escape' || alt || ctrl || meta) return true;
  return targetInsideDialog;
}

/** True when Escape belongs to a dialog or an element with role=dialog, including a portal. */
export function targetInsideDialog(target: EventTarget | null): boolean {
  return (
    typeof Element !== 'undefined' && target instanceof Element && target.closest('dialog,[role="dialog"]') !== null
  );
}
