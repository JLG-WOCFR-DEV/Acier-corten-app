import { useEffect, useRef, useState } from 'react';
import { isTypingTarget } from '../commands';
import type { JourneyStep } from '../journeyContract';
import { targetInsideDialog } from '../shellContract';
import type { Data, Setter } from '../workbench/types';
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
  setVariantDialog: Setter<boolean>;
};

/** Command dispatch shared by the primary action, menus and palette, with the palette and the keyboard shortcuts. */
export function useShellCommands({
  active,
  dialogOpen,
  data,
  native,
  busy,
  motifsOpen,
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
}: Input) {
  const [palette, setPalette] = useState(false);
  const paletteReturn = useRef<HTMLElement | null>(null),
    paletteOpen = useRef(false);
  useEffect(() => {
    if (!active || dialogOpen) return;
    function onKey(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setPalette((open) => {
          if (!open) paletteReturn.current = document.activeElement as HTMLElement;
          return !open;
        });
        return;
      }
      if (event.key === 'Escape' && !paletteOpen.current && motifsOpen && data) {
        event.preventDefault();
        setMotifsOpen(false);
        return;
      }
      if (event.key === 'Escape' && paletteOpen.current) {
        event.preventDefault();
        setPalette(false);
        paletteReturn.current?.focus();
        return;
      }
      if (paletteOpen.current) return;
      if (isTypingTarget(event.target)) return;
      if (targetInsideDialog(event.target)) return;
      if (event.altKey && !event.ctrlKey && !event.metaKey) {
        if (event.key.toLowerCase() === 'd') {
          event.preventDefault();
          setDebugOpen((open) => !open);
          return;
        }
        const go = (next: string) => {
          event.preventDefault();
          setMode(next);
          setView(next === 'results' ? '3d' : '2d');
        };
        if (!data) return;
        if (event.key === '1') {
          event.preventDefault();
          goStep('motif');
        }
        if (event.key === '2') {
          event.preventDefault();
          goStep('cutting');
        }
        if (event.key === '3') {
          event.preventDefault();
          goStep('dossier');
        }
        if (event.key === '4') go('variants');
      }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [active, dialogOpen, motifsOpen, !!data]);
  function closePalette() {
    setPalette(false);
    paletteReturn.current?.focus();
  }
  paletteOpen.current = palette;
  function runCommand(id: string) {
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
    if (id === 'restore-project') void actions.restoreProject();
    if (id === 'debug-log') setDebugOpen(true);
    if (id === 'machine-capabilities') setCapOpen(true);
    if (id === 'commands') {
      paletteReturn.current = document.activeElement as HTMLElement;
      setPalette(true);
    }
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
  return { palette, closePalette, runCommand };
}
