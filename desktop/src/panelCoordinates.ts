export type PanelFrame = {
  left: number;
  top: number;
  width: number;
  height: number;
  panelWidthMm: number;
  panelHeightMm: number;
  zoom: number;
  panX: number;
  panY: number;
};

/** The panel as it stands on screen after its zoom and pan, for a plan that is not cut at the resting plate. */
export function viewedFrame(frame: PanelFrame): PanelFrame {
  const width = frame.width * frame.zoom,
    height = frame.height * frame.zoom;
  return {
    ...frame,
    left: frame.left + frame.width / 2 + frame.panX - width / 2,
    top: frame.top + frame.height / 2 + frame.panY - height / 2,
    width,
    height,
    zoom: 1,
    panX: 0,
    panY: 0,
  };
}

/** Map a screen point to SVG millimetres, Y downward, for one selected panel. */
export function screenToPanel(clientX: number, clientY: number, frame: PanelFrame, panelIndex: number) {
  if (!(frame.width > 0) || !(frame.height > 0) || !(frame.zoom > 0) || panelIndex < 1) return null;
  const dx = clientX - frame.left,
    dy = clientY - frame.top;
  if (dx < -1e-9 || dy < -1e-9 || dx > frame.width + 1e-9 || dy > frame.height + 1e-9) return null;
  const localX = (dx - frame.width / 2 - frame.panX) / frame.zoom + frame.width / 2;
  const localY = (dy - frame.height / 2 - frame.panY) / frame.zoom + frame.height / 2;
  if (localX < -1e-9 || localY < -1e-9 || localX > frame.width + 1e-9 || localY > frame.height + 1e-9) return null;
  return {
    panel: panelIndex,
    x: (localX / frame.width) * frame.panelWidthMm,
    y: (localY / frame.height) * frame.panelHeightMm,
    mechanicalY: frame.panelHeightMm - (localY / frame.height) * frame.panelHeightMm,
  };
}

/** Normalize a dragged pair of corners to the brief's [X, Y, width, height] in millimetres. */
export function panelRectangle(
  start: { x: number; y: number },
  end: { x: number; y: number },
  width: number,
  height: number,
): [number, number, number, number] {
  const corner = (value: number, limit: number) => Math.min(limit, Math.max(0, Math.round(value * 100) / 100));
  const x = corner(Math.min(start.x, end.x), width),
    y = corner(Math.min(start.y, end.y), height);
  const right = corner(Math.max(start.x, end.x), width),
    bottom = corner(Math.max(start.y, end.y), height);
  return [
    x,
    y,
    Math.min(width - x, Math.round((right - x) * 100) / 100),
    Math.min(height - y, Math.round((bottom - y) * 100) / 100),
  ];
}
