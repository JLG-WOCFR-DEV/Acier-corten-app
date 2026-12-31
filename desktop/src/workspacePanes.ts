/** Which side panes of the workshop are open. Display only: no worker operation. */
import { PANEL_BREAKPOINT } from './commands';

export type Pane = 'parameters' | 'inspection';
/** `wide`: settings, drawing and findings together. `docked`: one pane beside the drawing. `cover`: one pane over it. */
export type PaneLayout = 'wide' | 'docked' | 'cover';

/** Under this width (CSS pixels at the display scale), a pane beside the drawing would leave no room for it. */
export const COVER_BREAKPOINT = 700;

export function paneLayout(width: number): PaneLayout {
  return width >= PANEL_BREAKPOINT ? 'wide' : width >= COVER_BREAKPOINT ? 'docked' : 'cover';
}

export type PaneState = {
  wide: Record<Pane, boolean>;
  /** One choice per layout and screen of the workshop: leaving a step and coming back finds the same pane. */
  single: Record<string, Pane | null>;
};
export const INITIAL_PANES: PaneState = { wide: { parameters: true, inspection: true }, single: {} };

/** The screen a single pane belongs to: the project step, or the optional study. */
export function paneContext(mode: string, step: string): string {
  return mode === 'geometry' ? step : mode;
}

const choiceKey = (layout: PaneLayout, context: string) => `${layout}:${context}`;

function singlePane(state: PaneState, layout: PaneLayout, context: string): Pane | null {
  const chosen = state.single[choiceKey(layout, context)];
  if (chosen !== undefined) return chosen;
  // Beside the drawing, a first visit shows what the step is about. Over it, the drawing comes first.
  if (layout === 'cover') return null;
  return context === 'cutting' || context === 'results' ? 'inspection' : 'parameters';
}

export function openPanes(state: PaneState, layout: PaneLayout, context: string): Record<Pane, boolean> {
  if (layout === 'wide') return state.wide;
  const pane = singlePane(state, layout, context);
  return { parameters: pane === 'parameters', inspection: pane === 'inspection' };
}

/** Opens or closes one pane. Outside the wide layout, opening one closes the other. */
export function withPane(state: PaneState, layout: PaneLayout, context: string, pane: Pane, open: boolean): PaneState {
  if (openPanes(state, layout, context)[pane] === open) return state;
  if (layout === 'wide') return { ...state, wide: { ...state.wide, [pane]: open } };
  return { ...state, single: { ...state.single, [choiceKey(layout, context)]: open ? pane : null } };
}
