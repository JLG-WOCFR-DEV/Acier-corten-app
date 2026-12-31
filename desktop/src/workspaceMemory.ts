import { useLayoutEffect, type RefObject } from 'react';
import type { DrawingViewport } from './drawingTools';
import type { Need } from './privacyNeed';

/** A drawing view kept apart from the size of the plate on screen: the pan is a share of that size. */
export type KeptDrawing = {
  zoom: number;
  shiftX: number;
  shiftY: number;
  /** The finding this view already shows: coming back to the drawing must not centre on it again. */
  located: unknown;
  /** The last request from a list that this view answered. */
  answered?: unknown;
};

/** What the workshop finds again when the user comes back to a screen. Kept for the session, never written to disk. */
export type WorkspaceMemory = {
  drawings: Map<string, KeptDrawing>;
  scrolls: Map<string, number>;
  criteria: Map<string, string | null>;
  /** By project: the privacy block left open, and the situations typed there but not measured yet. */
  privacy: Map<string, { open: boolean; need?: Need }>;
};
export const createWorkspaceMemory = (): WorkspaceMemory => ({
  drawings: new Map(),
  scrolls: new Map(),
  criteria: new Map(),
  privacy: new Map(),
});

type Size = { width: number; height: number };

export function keepDrawing(viewport: DrawingViewport, plate: Size, located: unknown, answered?: unknown): KeptDrawing {
  return {
    zoom: viewport.zoom,
    shiftX: viewport.panX / plate.width,
    shiftY: viewport.panY / plate.height,
    located,
    answered,
  };
}
export function restoreDrawing(kept: KeptDrawing, plate: Size): DrawingViewport {
  return { zoom: kept.zoom, panX: kept.shiftX * plate.width, panY: kept.shiftY * plate.height };
}
/** The same drawing point stays at the centre when the plate changes size, as when a pane opens beside it. */
export function resizeDrawing(viewport: DrawingViewport, before: Size, after: Size): DrawingViewport {
  return restoreDrawing(keepDrawing(viewport, before, null), after);
}

/**
 * Restores the scroll position of `ref` for `key`, then records it. `shown` false: the element has no box.
 * `first` gives the position of a screen that was never scrolled.
 */
export function useKeptScroll(
  ref: RefObject<HTMLElement | null>,
  key: string,
  scrolls: Map<string, number> | undefined,
  shown = true,
  first?: (node: HTMLElement) => number,
) {
  useLayoutEffect(() => {
    const node = ref.current;
    if (!node || !shown || !scrolls) return;
    node.scrollTop = scrolls.get(key) ?? first?.(node) ?? 0;
    const record = () => {
      if (node.clientHeight) scrolls.set(key, node.scrollTop);
    };
    node.addEventListener('scroll', record, { passive: true });
    return () => node.removeEventListener('scroll', record);
  }, [ref, key, scrolls, shown, first]);
}
