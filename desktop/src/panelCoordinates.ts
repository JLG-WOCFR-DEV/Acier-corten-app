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

/** Pixels per millimetre: the drawing keeps its proportions, centred in a box that may be wider or taller. */
export function drawingScale(boxWidth: number, boxHeight: number, panelWidthMm: number, panelHeightMm: number) {
  return Math.min(boxWidth / panelWidthMm, boxHeight / panelHeightMm);
}

/** Map a screen point to SVG millimetres, Y downward, for one selected panel. */
export function screenToPanel(clientX: number, clientY: number, frame: PanelFrame, panelIndex: number) {
  if (!(frame.width > 0) || !(frame.height > 0) || !(frame.zoom > 0) || panelIndex < 1) return null;
  const dx = clientX - frame.left,
    dy = clientY - frame.top;
  if (dx < -1e-9 || dy < -1e-9 || dx > frame.width + 1e-9 || dy > frame.height + 1e-9) return null;
  const scale = drawingScale(frame.width, frame.height, frame.panelWidthMm, frame.panelHeightMm) * frame.zoom;
  const x = (dx - frame.width / 2 - frame.panX) / scale + frame.panelWidthMm / 2;
  const y = (dy - frame.height / 2 - frame.panY) / scale + frame.panelHeightMm / 2;
  if (x < -1e-9 || y < -1e-9 || x > frame.panelWidthMm + 1e-9 || y > frame.panelHeightMm + 1e-9) return null;
  return { panel: panelIndex, x, y, mechanicalY: frame.panelHeightMm - y };
}
