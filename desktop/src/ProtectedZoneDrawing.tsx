import { useState, type PointerEvent } from 'react';
import type { DrawingPoint } from './drawingTools';
import PanelDrawing from './PanelDrawing';
import { panelRectangle, screenToPanel } from './panelCoordinates';
import type { Rect } from './RectInputs';
import { paintedPolygonFromStroke } from './paintedStroke';
import { isPolygonZone, isValidZone, zoneSvgPoints, type ProtectedZone, type ReadonlyZone } from './protectedZones';
import { number, svgImage } from './workbench/display';
import './protectedZones.css';

type Props = {
  width: number;
  height: number;
  zones: readonly ReadonlyZone[];
  /** The analysed panel drawn under the zones, so leaves can be framed where they are. */
  backdropSvg?: string;
  disabled: boolean;
} & (
  | { allowPainted?: false; onAdd: (zone: Rect) => void }
  | { allowPainted: true; onAdd: (zone: ProtectedZone) => void }
);

export default function ProtectedZoneDrawing({ width, height, zones, backdropSvg, disabled, ...rest }: Props) {
  const allowPainted = Boolean(rest.allowPainted);
  const [drawMode, setDrawMode] = useState<'rect' | 'paint'>('rect');
  const [drag, setDrag] = useState<{ id: number; start: DrawingPoint; end: DrawingPoint } | null>(null);
  const [stroke, setStroke] = useState<{ id: number; points: DrawingPoint[] } | null>(null);
  if (!(Number.isFinite(width) && width > 0 && Number.isFinite(height) && height > 0)) return null;
  const full = zones.length >= 16;
  const mode = allowPainted ? drawMode : 'rect';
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
  const draftStroke = stroke ? stroke.points.map((p) => `${p.x},${p.y}`).join(' ') : '';
  return (
    <div className="zone-plan">
      {allowPainted && (
        <div className="zone-mode-bar" role="group" aria-label="Outil de tracé des zones protégées">
          <button
            type="button"
            className={mode === 'rect' ? 'is-active' : undefined}
            aria-pressed={mode === 'rect'}
            disabled={disabled}
            onClick={() => {
              setDrag(null);
              setStroke(null);
              setDrawMode('rect');
            }}
          >
            Rectangle
          </button>
          <button
            type="button"
            className={mode === 'paint' ? 'is-active' : undefined}
            aria-pressed={mode === 'paint'}
            disabled={disabled}
            onClick={() => {
              setDrag(null);
              setStroke(null);
              setDrawMode('paint');
            }}
          >
            Contour peint
          </button>
        </div>
      )}
      <PanelDrawing width={width} height={height} tool="zone">
        {backdropSvg && <img className="zone-backdrop" src={svgImage(backdropSvg)} alt="" />}
        <svg
          viewBox={`0 0 ${width} ${height}`}
          preserveAspectRatio="none"
          tabIndex={-1}
          role="group"
          aria-label="Plan des zones à conserver"
          onPointerDown={(event) => {
            if (disabled || full || drag || stroke || event.button !== 0 || !event.isPrimary) return;
            const point = locate(event);
            if (!point) return;
            event.currentTarget.focus({ preventScroll: true });
            event.currentTarget.setPointerCapture(event.pointerId);
            if (mode === 'paint') setStroke({ id: event.pointerId, points: [point] });
            else setDrag({ id: event.pointerId, start: point, end: point });
          }}
          onPointerMove={(event) => {
            if (drag && drag.id === event.pointerId) {
              const point = locate(event);
              if (point) setDrag({ ...drag, end: point });
            } else if (stroke && stroke.id === event.pointerId) {
              const point = locate(event);
              if (point) setStroke({ ...stroke, points: [...stroke.points, point] });
            }
          }}
          onPointerUp={(event) => {
            if (drag && drag.id === event.pointerId) {
              setDrag(null);
              const point = locate(event);
              if (!point || disabled || full) return;
              const zone = panelRectangle(drag.start, point, width, height);
              if (zone[2] > 0 && zone[3] > 0) rest.onAdd(zone);
            } else if (stroke && stroke.id === event.pointerId) {
              const collected = stroke.points;
              setStroke(null);
              const point = locate(event);
              if (!rest.allowPainted || disabled || full) return;
              const polygon = paintedPolygonFromStroke(point ? [...collected, point] : collected, width, height);
              if (polygon) rest.onAdd(polygon);
            }
          }}
          onPointerCancel={(event) => {
            if (drag?.id === event.pointerId) setDrag(null);
            if (stroke?.id === event.pointerId) setStroke(null);
          }}
          onLostPointerCapture={(event) => {
            if (drag?.id === event.pointerId) setDrag(null);
            if (stroke?.id === event.pointerId) setStroke(null);
          }}
          onKeyDown={(event) => {
            if ((drag || stroke) && event.key === 'Escape') {
              event.preventDefault();
              event.stopPropagation();
              setDrag(null);
              setStroke(null);
            }
          }}
        >
          {zones.map((zone, i) => {
            if (!isValidZone(zone)) return null;
            if (isPolygonZone(zone)) {
              return (
                <polygon key={i} points={zoneSvgPoints(zone)}>
                  <title>{`Contour peint ${i + 1}`}</title>
                </polygon>
              );
            }
            const [x, y, w, h] = zone;
            return (
              <rect key={i} x={x} y={y} width={w} height={h}>
                <title>{`Zone ${i + 1}`}</title>
              </rect>
            );
          })}
          {draft && <rect className="zone-draft" x={draft[0]} y={draft[1]} width={draft[2]} height={draft[3]} />}
          {draftStroke && <polyline className="zone-draft" points={draftStroke} />}
        </svg>
      </PanelDrawing>
      <p>
        {draft
          ? `${number(draft[2])} × ${number(draft[3])} mm`
          : stroke
            ? `Contour peint (${stroke.points.length} points) — relâchez pour fermer, Échap pour annuler.`
            : full
              ? 'Les 16 zones sont utilisées.'
              : mode === 'paint'
                ? 'Peignez un contour fermé autour du détail à garder, ou saisissez ses sommets au clavier ci-dessous.'
                : 'Glissez entre deux coins ou saisissez un rectangle ci-dessous. Origine en haut à gauche, dimensions en mm.'}
      </p>
    </div>
  );
}
