import { bridgeContours } from './bridgeSnap.ts';
import type { DrawingPoint } from './drawingTools';

export type DrawingChange = { added_svg?: string; removed_svg?: string };

/** The one window both drawings are seen through: its centre in millimetres, and how much it is enlarged. */
export type SharedWindow = { x: number; y: number; zoom: number };
export type Frame = { width: number; height: number };
export const MAX_ZOOM = 40;

/** The smallest sheet holding both drawings, laid from the same corner. */
export const commonFrame = (a: Frame, b: Frame): Frame => ({
  width: Math.max(a.width, b.width),
  height: Math.max(a.height, b.height),
});
export const wholeFrame = ({ width, height }: Frame): SharedWindow => ({ x: width / 2, y: height / 2, zoom: 1 });

const between = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value));
/** Zoom and centre that keep some of the drawing in sight. */
export const boundedWindow = (window: SharedWindow, frame: Frame): SharedWindow => ({
  x: between(window.x, 0, frame.width),
  y: between(window.y, 0, frame.height),
  zoom: between(window.zoom, 1, MAX_ZOOM),
});
/** The viewBox of that window, with a margin around the whole sheet. */
export function windowBox(window: SharedWindow, frame: Frame) {
  const width = (frame.width * 1.04) / window.zoom,
    height = (frame.height * 1.04) / window.zoom;
  return { x: window.x - width / 2, y: window.y - height / 2, width, height };
}

export type ChangeStep = DrawingPoint & { kind: 'added' | 'removed'; width: number; height: number };
/** Every separate piece of metal added or removed, the largest first. */
export function changeSteps(change: DrawingChange | null | undefined): ChangeStep[] {
  return (['added', 'removed'] as const)
    .flatMap((kind) =>
      bridgeContours(change?.[`${kind}_svg`] ?? '').map((ring) => {
        const x = ring.map((point) => point.x),
          y = ring.map((point) => point.y);
        const [left, right, top, bottom] = [Math.min(...x), Math.max(...x), Math.min(...y), Math.max(...y)];
        return { kind, x: (left + right) / 2, y: (top + bottom) / 2, width: right - left, height: bottom - top };
      }),
    )
    .sort((a, b) => b.width * b.height - a.width * a.height);
}
/** The window that shows one change with its surroundings. */
export const windowOn = (step: ChangeStep, frame: Frame): SharedWindow =>
  boundedWindow(
    {
      x: step.x,
      y: step.y,
      zoom: Math.max(
        2,
        Math.min(frame.width / Math.max(4 * step.width, 60), frame.height / Math.max(4 * step.height, 60)),
      ),
    },
    frame,
  );
