import { drawingScale } from './panelCoordinates.ts';

export type DrawingViewport = { zoom: number; panX: number; panY: number };
export type DrawingPoint = { x: number; y: number };
export type DrawingTool = 'select' | 'pan' | 'measure' | 'correction';
export const INITIAL_VIEWPORT: DrawingViewport = { zoom: 1, panX: 0, panY: 0 };

export function zoomDrawing(viewport: DrawingViewport, factor: number): DrawingViewport {
  const zoom = Math.min(6, Math.max(0.5, viewport.zoom * factor));
  // Keep the same drawing point under the viewport centre.
  const ratio = zoom / viewport.zoom;
  return { zoom, panX: viewport.panX * ratio, panY: viewport.panY * ratio };
}
/** Zoom in on a panel point (mm) and bring it to the viewport centre; the drawing area is `plateWidth` × `plateHeight` px. */
export function centreOn(
  point: DrawingPoint,
  panelWidth: number,
  panelHeight: number,
  plateWidth: number,
  plateHeight: number,
  zoom: number,
): DrawingViewport {
  const scale = drawingScale(plateWidth, plateHeight, panelWidth, panelHeight) * zoom;
  return { zoom, panX: (panelWidth / 2 - point.x) * scale, panY: (panelHeight / 2 - point.y) * scale };
}
export function measuredDistance(start: DrawingPoint, end: DrawingPoint) {
  return Math.hypot(end.x - start.x, end.y - start.y);
}
export function nearestFinding<T extends { position_mm?: number[] | null }>(
  findings: readonly T[],
  point: DrawingPoint,
  width: number,
  height: number,
): T | null {
  let nearest: T | null = null;
  let distance = 0.06;
  for (const finding of findings) {
    const position = finding.position_mm;
    if (!position || position.length < 2) continue;
    const next = Math.hypot((position[0] - point.x) / width, (position[1] - point.y) / height);
    if (Number.isFinite(next) && next <= distance) {
      nearest = finding;
      distance = next;
    }
  }
  return nearest;
}
