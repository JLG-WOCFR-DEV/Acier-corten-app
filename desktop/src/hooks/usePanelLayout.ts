import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react';
import { PANEL_BREAKPOINT, clampPanelWidth, fitPanelWidths, readPanelWidths } from '../commands';
import { displayViewport, type DisplayScale } from '../displayScale';
import { preferencesStorage } from '../services/preferencesStore';
import { isShortWindow } from '../shellFrame';

type Role = 'parameters' | 'inspection';
const STORAGE_KEY = 'oxypanel.panels';

export function savePanelWidths(widths: unknown, storage = preferencesStorage) {
  try {
    storage.setItem(STORAGE_KEY, JSON.stringify(widths));
  } catch {
    /* navigation privée */
  }
}

export function loadPanelWidths(viewport: number, storage = preferencesStorage) {
  let stored: string | null = null;
  try {
    stored = storage.getItem(STORAGE_KEY);
  } catch {
    stored = null;
  }
  return readPanelWidths(stored, viewport);
}

export function panelLayoutViewport(width: number, height: number, displayScale: DisplayScale) {
  const viewport = displayViewport(width, height, displayScale);
  return {
    ...viewport,
    wideLayout: viewport.width >= PANEL_BREAKPOINT,
    stackedLayout: viewport.width < 900,
    shortWindow: isShortWindow(viewport.height),
  };
}

export function panelWidthKey(
  widths: { parameters: number; inspection: number },
  role: Role,
  key: string,
  viewport: number,
) {
  if (!['ArrowLeft', 'ArrowRight'].includes(key)) return null;
  const delta = (key === 'ArrowRight' ? 16 : -16) * (role === 'inspection' ? -1 : 1);
  return fitPanelWidths({ ...widths, [role]: clampPanelWidth(widths[role] + delta, viewport, role) }, viewport);
}

/**
 * Side panel widths and the layout class of the window, in CSS pixels divided by
 * the display scale. `onTallWindow` runs when the window is tall enough again
 * for the settings to leave their sheet.
 */
export function usePanelLayout(displayScale: DisplayScale, onTallWindow: () => void) {
  const [panelWidths, setPanelWidths] = useState(() =>
    loadPanelWidths(typeof window === 'undefined' ? 1400 : window.innerWidth / displayScale),
  );
  const [wideLayout, setWideLayout] = useState(
    () => typeof window !== 'undefined' && window.innerWidth / displayScale >= PANEL_BREAKPOINT,
  );
  const [stackedLayout, setStackedLayout] = useState(
    () => typeof window !== 'undefined' && window.innerWidth / displayScale < 900,
  );
  const [shortWindow, setShortWindow] = useState(
    () => typeof window !== 'undefined' && isShortWindow(window.innerHeight / displayScale),
  );
  const resizeCleanup = useRef<(() => void) | null>(null);
  const tallSink = useRef(onTallWindow);
  tallSink.current = onTallWindow;
  useEffect(() => () => resizeCleanup.current?.(), []);
  useEffect(() => {
    const onResize = () => {
      const viewport = panelLayoutViewport(window.innerWidth, window.innerHeight, displayScale);
      setWideLayout(viewport.wideLayout);
      setStackedLayout(viewport.stackedLayout);
      setShortWindow(viewport.shortWindow);
      if (!viewport.shortWindow) tallSink.current();
      setPanelWidths((current) => fitPanelWidths(current, viewport.width));
    };
    onResize();
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, [displayScale]);

  function resizeWithKey(role: Role, event: KeyboardEvent) {
    if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
    event.preventDefault();
    setPanelWidths((current) => {
      const next = panelWidthKey(current, role, event.key, window.innerWidth / displayScale)!;
      savePanelWidths(next);
      return next;
    });
  }

  function beginDrag(role: Role, event: PointerEvent) {
    resizeCleanup.current?.();
    event.preventDefault();
    const start = event.clientX,
      initial = panelWidths[role];
    function move(pointer: globalThis.PointerEvent) {
      if (pointer.pointerId !== event.pointerId) return;
      const delta = role === 'parameters' ? pointer.clientX - start : start - pointer.clientX;
      setPanelWidths((current) => {
        const next = fitPanelWidths(
          {
            ...current,
            [role]: clampPanelWidth(initial + delta / displayScale, window.innerWidth / displayScale, role),
          },
          window.innerWidth / displayScale,
        );
        savePanelWidths(next);
        return next;
      });
    }
    function up(pointer?: globalThis.PointerEvent) {
      if (pointer && pointer.pointerId !== event.pointerId) return;
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      window.removeEventListener('pointercancel', up);
      window.removeEventListener('blur', blur);
      resizeCleanup.current = null;
    }
    function blur() {
      up();
    }
    resizeCleanup.current = () => up();
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    window.addEventListener('pointercancel', up);
    window.addEventListener('blur', blur);
  }

  return { panelWidths, wideLayout, stackedLayout, shortWindow, resizeWithKey, beginDrag };
}
