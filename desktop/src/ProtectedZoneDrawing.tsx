import { useState, type PointerEvent } from 'react';
import type { DrawingPoint } from './drawingTools';
import PanelDrawing from './PanelDrawing';
import { panelRectangle, screenToPanel } from './panelCoordinates';
import type { CuttingSpec } from './cuttingPrompt';
import { number, svgImage } from './workbench/display';
import './protectedZones.css';

type Zone = NonNullable<CuttingSpec['protected_zones']>[number];

export default function ProtectedZoneDrawing({
  width,
  height,
  zones,
  backdropSvg,
  disabled,
  onAdd,
}: {
  width: number;
  height: number;
  zones: Zone[];
  /** The analysed panel drawn under the zones, so leaves can be framed where they are. */
  backdropSvg?: string;
  disabled: boolean;
  onAdd: (zone: Zone) => void;
}) {
  const [drag, setDrag] = useState<{ id: number; start: DrawingPoint; end: DrawingPoint } | null>(null);
  if (!(Number.isFinite(width) && width > 0 && Number.isFinite(height) && height > 0)) return null;
  const full = zones.length >= 16;
  function locate(event: PointerEvent<SVGSVGElement>) {
    const bounds = event.currentTarget.getBoundingClientRect();
    return screenToPanel(
      event.clientX,
      event.clientY,
      {
        left: bounds.left,
        top: bounds.top,
        width: bounds.width,
        height: bounds.height,
        panelWidthMm: width,
        panelHeightMm: height,
        zoom: 1,
        panX: 0,
        panY: 0,
      },
      1,
    );
  }
  const draft = drag && panelRectangle(drag.start, drag.end, width, height);
  return (
    <div className="zone-plan">
      <PanelDrawing width={width} height={height} tool="zone">
        {backdropSvg && <img className="zone-backdrop" src={svgImage(backdropSvg)} alt="" />}
        <svg
          viewBox={`0 0 ${width} ${height}`}
          preserveAspectRatio="none"
          tabIndex={-1}
          role="group"
          aria-label="Plan des zones à conserver"
          onPointerDown={(event) => {
            if (disabled || full || drag || event.button !== 0 || !event.isPrimary) return;
            const point = locate(event);
            if (!point) return;
            event.currentTarget.focus({ preventScroll: true });
            event.currentTarget.setPointerCapture(event.pointerId);
            setDrag({ id: event.pointerId, start: point, end: point });
          }}
          onPointerMove={(event) => {
            if (!drag || drag.id !== event.pointerId) return;
            const point = locate(event);
            if (point) setDrag({ ...drag, end: point });
          }}
          onPointerUp={(event) => {
            if (!drag || drag.id !== event.pointerId) return;
            setDrag(null);
            const point = locate(event);
            if (!point || disabled || full) return;
            const zone = panelRectangle(drag.start, point, width, height);
            if (zone[2] > 0 && zone[3] > 0) onAdd(zone);
          }}
          onPointerCancel={(event) => {
            if (drag?.id === event.pointerId) setDrag(null);
          }}
          onLostPointerCapture={(event) => {
            if (drag?.id === event.pointerId) setDrag(null);
          }}
          onKeyDown={(event) => {
            if (drag && event.key === 'Escape') {
              event.preventDefault();
              event.stopPropagation();
              setDrag(null);
            }
          }}
        >
          {zones.map(
            ([x, y, w, h], i) =>
              [x, y, w, h].every(Number.isFinite) &&
              w > 0 &&
              h > 0 && (
                <rect key={i} x={x} y={y} width={w} height={h}>
                  <title>Zone {i + 1}</title>
                </rect>
              ),
          )}
          {draft && <rect className="zone-draft" x={draft[0]} y={draft[1]} width={draft[2]} height={draft[3]} />}
        </svg>
      </PanelDrawing>
      <p>
        {draft
          ? `${number(draft[2])} × ${number(draft[3])} mm`
          : full
            ? 'Les 16 zones sont utilisées.'
            : 'Glissez entre deux coins ou saisissez un rectangle ci-dessous. Origine en haut à gauche, dimensions en mm.'}
      </p>
    </div>
  );
}
