import { useEffect, useRef, useState } from 'react';
import type { JourneyStep } from '../journeyContract';
import { targetInsideDialog } from '../shellContract';
import type { Data, Setter, VariantDialog } from '../workbench/types';
import type { ProjectActions } from './useProjectActions';

type Input = {
  /** The atelier is the displayed screen. */
  active: boolean;
  /** A modal workflow owns the keyboard. */
  dialogOpen: boolean;
  data: Data | null;
  native: boolean;
  busy: boolean;
  motifsOpen: boolean;
  actions: ProjectActions;
  goStep: (step: JourneyStep) => void;
  setMotifsOpen: Setter<boolean>;
  setMode: Setter<string>;
  setView: Setter<string>;
  setError: Setter<string>;
  setDebugOpen: Setter<boolean>;
  setCapOpen: Setter<boolean>;
  setWorkshopOpen: Setter<boolean>;
  setSiteOpen: Setter<boolean>;
  setCuttingOpen: Setter<boolean>;
  setVariantDialog: Setter<VariantDialog>;
};

type ShortcutEvent = Pick<KeyboardEvent, 'key' | 'altKey' | 'ctrlKey' | 'metaKey' | 'target'>;

function targetInsideOpenPopup(target: EventTarget | null) {
  if (!target || typeof target !== 'object') return false;
  const element = target as {
    getAttribute?: (name: string) => string | null;
    closest?: (selector: string) => unknown;
  };
  if (element.getAttribute?.('aria-expanded') === 'true') return true;
  if (typeof element.closest === 'function') {
    return Boolean(
      element.closest('[role="listbox"], [role="menu"], [aria-expanded="true"], [data-open], [data-state="open"]'),
    );
  }
  return false;
}

function isTextInputTarget(target: EventTarget | null) {
  if (!target || typeof target !== 'object') return false;
  const candidate = target as { tagName?: string; isContentEditable?: boolean };
  return candidate.tagName === 'INPUT' || candidate.tagName === 'TEXTAREA' || candidate.isContentEditable === true;
}

export function shellShortcut(
  event: ShortcutEvent,
  context: {
    active: boolean;
    dialogOpen: boolean;
    palette: boolean;
    motifsOpen: boolean;
    hasProject: boolean;
  },
) {
  if (!context.active || context.dialogOpen) return null;
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') return 'toggle-palette';
  if (event.key === 'Escape' && !context.palette && context.motifsOpen && context.hasProject) return 'close-gallery';
  if (event.key === 'Escape' && context.palette) return 'close-palette';
  if (context.palette || targetInsideDialog(event.target) || targetInsideOpenPopup(event.target)) return null;
  if (!event.altKey || event.ctrlKey || event.metaKey) return null;
  // A closed <select> keeps predictable Alt+1..4 step navigation; text inputs still own the keyboard.
  if (isTextInputTarget(event.target)) return null;
  if (event.key.toLowerCase() === 'd') return 'toggle-debug';
  if (!context.hasProject) return null;
  const steps: Record<string, JourneyStep | 'variants'> = {
    '1': 'motif',
    '2': 'cutting',
    '3': 'dossier',
    '4': 'variants',
  };
  return steps[event.key] ?? null;
}

export function runShellCommand(id: string, input: Input, openPalette: () => void) {
  const {
    data,
    native,
    busy,
    actions,
    goStep,
    setMotifsOpen,
    setMode,
    setView,
    setError,
    setDebugOpen,
    setCapOpen,
    setWorkshopOpen,
    setSiteOpen,
    setCuttingOpen,
    setVariantDialog,
  } = input;
  if (data && ['go-mechanics', 'go-results', 'go-variants'].includes(id)) setMotifsOpen(false);
  if (id === 'go-motif') goStep('motif');
  if (id === 'go-geometry' || id === 'go-cutting') goStep('cutting');
  if (id === 'go-dossier') goStep('dossier');
  if (id === 'export-cutting-package') void actions.exportCuttingPackage();
  if (id === 'go-mechanics') {
    setMode('mechanics');
    setView('2d');
  }
  if (id === 'go-results') {
    setMode('results');
    setView('3d');
  }
  if (id === 'go-variants') setMode('variants');
  if (id === 'view-2d') setView('2d');
  if (id === 'view-3d') setView('3d');
  if (id === 'create-project' || id === 'try-privacy') void actions.showLibrary();
  if (id === 'import-file') void actions.create();
  if (id === 'open-project') void actions.openProject();
  if (id === 'export-review') void actions.exportReview();
  if (id === 'backup-project') void actions.backupProject();
  if (id === 'duplicate-project' && data && !busy && actions.requireSaved()) {
    setError('');
    setVariantDialog(true);
  }
  if (id === 'adapt-format') actions.adaptFormat();
  if (id === 'compose-series') actions.adaptFormat('series');
  if (id === 'restore-project') void actions.restoreProject();
  if (id === 'debug-log') setDebugOpen(true);
  if (id === 'machine-capabilities') setCapOpen(true);
  if (id === 'commands') openPalette();
  if (id === 'workshop-profile' && data && !busy && native) setWorkshopOpen(true);
  // Readable in the browser preview too; saving needs the installed application.
  if (id === 'site-mounting' && data && !busy) setSiteOpen(true);
  if (id === 'cutting-prompt' && !busy) {
    setError('');
    setCuttingOpen(true);
  }
  if (id === 'analyze') void actions.analyze();
  if (id === 'save-config') void actions.save();
  if (id === 'calculate') void actions.calculate();
}

/** Shared shell dispatch, palette focus and keyboard listener. */
export function useShellCommands(input: Input) {
  const { active, dialogOpen, data, motifsOpen, goStep, setMotifsOpen, setMode, setView, setDebugOpen } = input;
  const [palette, setPalette] = useState(false);
  const paletteReturn = useRef<HTMLElement | null>(null),
    paletteOpen = useRef(false);
  useEffect(() => {
    if (!active || dialogOpen) return;
    function onKey(event: KeyboardEvent) {
      const action = shellShortcut(event, {
        active,
        dialogOpen,
        palette: paletteOpen.current,
        motifsOpen,
        hasProject: !!data,
      });
      if (!action) return;
      event.preventDefault();
      if (action === 'toggle-palette')
        setPalette((open) => {
          if (!open) paletteReturn.current = document.activeElement as HTMLElement;
          return !open;
        });
      if (action === 'close-gallery') setMotifsOpen(false);
      if (action === 'close-palette') {
        setPalette(false);
        paletteReturn.current?.focus();
      }
      if (action === 'toggle-debug') setDebugOpen((open) => !open);
      if (action === 'variants') {
        setMode('variants');
        setView('2d');
      }
      if (action === 'motif' || action === 'cutting' || action === 'dossier') goStep(action);
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [active, dialogOpen, motifsOpen, !!data]);
  function closePalette() {
    setPalette(false);
    paletteReturn.current?.focus();
  }
  paletteOpen.current = palette;
  const runCommand = (id: string) =>
    runShellCommand(id, input, () => {
      paletteReturn.current = document.activeElement as HTMLElement;
      setPalette(true);
    });
  return { palette, closePalette, runCommand };
}
