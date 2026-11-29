import { useState, type PointerEvent } from 'react';
import DrawingCanvas from './DrawingCanvas';
type Zone = [number, number, number, number];
type Point = { x: number; y: number };
function rectangle(a: Point, b: Point): Zone {
  return [Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(a.x - b.x), Math.abs(a.y - b.y)];
}
export default function ProtectedZoneDrawing({
  width,
  height,
  zones,
  disabled,
  add,
}: {
  width: number;
  height: number;
  zones: Zone[];
  disabled: boolean;
  add: (z: Zone) => void;
}) {
  const [drag, setDrag] = useState<{ start: Point; end: Point; id: number } | null>(null);
  if (!(Number.isFinite(width) && width > 0 && Number.isFinite(height) && height > 0)) return null;
  const point = (event: PointerEvent<SVGSVGElement>) => {
    const matrix = event.currentTarget.getScreenCTM();
    if (!matrix) return null;
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    return { x: Math.max(0, Math.min(width, p.x)), y: Math.max(0, Math.min(height, p.y)) };
  };
  return (
    <DrawingCanvas
      width={width}
      height={height}
      panel={1}
      findings={[]}
      onFinding={() => {}}
      correctionsActive={false}
      onLeaveCorrection={() => {}}
      correctionOverlay={() => null}
    >
      <svg
        className="zone-drawing"
        aria-label="Tracer une zone de métal plein"
        viewBox={`0 0 ${width} ${height}`}
        onPointerDown={(e) => {
          const p = point(e);
          if (!p || disabled || zones.length >= 16 || e.button !== 0 || !e.isPrimary) return;
          e.currentTarget.setPointerCapture(e.pointerId);
          setDrag({ start: p, end: p, id: e.pointerId });
        }}
        onPointerMove={(e) => {
          const p = point(e);
          if (drag?.id === e.pointerId && p) setDrag({ ...drag, end: p });
        }}
        onPointerCancel={() => setDrag(null)}
        onLostPointerCapture={() => setDrag(null)}
        onPointerUp={(e) => {
          const p = point(e);
          if (drag?.id === e.pointerId && p && !disabled && zones.length < 16) {
            const r = rectangle(drag.start, p);
            if (r[2] > 0 && r[3] > 0) add(r);
          }
          setDrag(null);
        }}
      >
        {[...zones, ...(drag ? [rectangle(drag.start, drag.end)] : [])].map(([x, y, w, h], i) =>
          [x, y, w, h].every(Number.isFinite) && w > 0 && h > 0 ? (
            <rect key={i} x={x} y={y} width={w} height={h} />
          ) : null,
        )}
      </svg>
    </DrawingCanvas>
  );
}
