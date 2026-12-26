import ProtectedZoneDrawing from './ProtectedZoneDrawing';
import RectInputs, { type Rect } from './RectInputs';
import { isPolygonZone, MAX_POLYGON_VERTICES, type PaintedZone, type ProtectedZone } from './protectedZones';

const MAX_ZONES = 16;

function defaultPaintedZone(widthMm: number, heightMm: number): PaintedZone {
  const cx = Math.round(widthMm * 5) / 10;
  const cy = Math.round(heightMm * 5) / 10;
  const rx = Math.max(2, Math.round(widthMm * 1.2) / 10);
  const ry = Math.max(2, Math.round(heightMm * 1.2) / 10);
  const clamp = (v: number, max: number) => Math.round(Math.max(0, Math.min(max, v)) * 10) / 10;
  return [
    [clamp(cx, widthMm), clamp(cy - ry, heightMm)],
    [clamp(cx + rx, widthMm), clamp(cy, heightMm)],
    [clamp(cx, widthMm), clamp(cy + ry, heightMm)],
    [clamp(cx - rx, widthMm), clamp(cy, heightMm)],
  ];
}

/** « Protéger le dessin » : rectangles or painted polygons over the panel, frozen under `check_preserved`. */
export default function ProtectedZonesEditor({
  zones,
  widthMm,
  heightMm,
  previewSvg,
  disabled = false,
  help,
  onChange,
}: {
  zones: ProtectedZone[];
  widthMm: number;
  heightMm: number;
  previewSvg?: string;
  disabled?: boolean;
  help: string;
  onChange: (zones: ProtectedZone[]) => void;
}) {
  const updatePolygonVertex = (zoneIdx: number, vertexIdx: number, axis: 0 | 1, raw: number) => {
    const limit = axis === 0 ? widthMm : heightMm;
    const nextVal = Number.isFinite(raw) ? Math.max(0, Math.min(limit, raw)) : 0;
    onChange(
      zones.map((row, n) => {
        if (n !== zoneIdx || !isPolygonZone(row)) return row;
        return row.map((pt, k) =>
          k === vertexIdx ? ([axis === 0 ? nextVal : pt[0], axis === 1 ? nextVal : pt[1]] as [number, number]) : pt,
        );
      }),
    );
  };

  const addPolygonVertex = (zoneIdx: number) => {
    onChange(
      zones.map((row, n) => {
        if (n !== zoneIdx || !isPolygonZone(row) || row.length >= MAX_POLYGON_VERTICES) return row;
        const first = row[0];
        const last = row[row.length - 1];
        const mid: [number, number] = [
          Math.round(((first[0] + last[0]) / 2) * 10) / 10,
          Math.round(((first[1] + last[1]) / 2) * 10) / 10,
        ];
        return [...row, mid];
      }),
    );
  };

  const removePolygonVertex = (zoneIdx: number, vertexIdx: number) => {
    onChange(
      zones.map((row, n) => {
        if (n !== zoneIdx || !isPolygonZone(row) || row.length <= 3) return row;
        return row.filter((_, k) => k !== vertexIdx);
      }),
    );
  };

  return (
    <details>
      <summary>
        Protéger le dessin ({zones.length} zone{zones.length > 1 ? 's' : ''})
      </summary>
      <p className="helper">{help}</p>
      <ProtectedZoneDrawing
        width={widthMm}
        height={heightMm}
        zones={zones}
        backdropSvg={previewSvg}
        disabled={disabled}
        allowPainted
        onAdd={(zone) => onChange([...zones, zone])}
      />
      {zones.map((zone, idx) => (
        <div key={idx}>
          {isPolygonZone(zone) ? (
            <fieldset className="junction-rect">
              <legend>
                Contour peint {idx + 1} ({zone.length} sommets, mm)
              </legend>
              {zone.map((pt, vIdx) => (
                <div className="painted-zone-vertex" key={vIdx}>
                  <label className="field">
                    <span>Sommet {vIdx + 1} X</span>
                    <input
                      type="number"
                      step="any"
                      min={0}
                      max={widthMm}
                      disabled={disabled}
                      value={Number.isFinite(pt[0]) ? pt[0] : ''}
                      onChange={(e) => updatePolygonVertex(idx, vIdx, 0, e.target.valueAsNumber)}
                    />
                  </label>
                  <label className="field">
                    <span>Sommet {vIdx + 1} Y</span>
                    <input
                      type="number"
                      step="any"
                      min={0}
                      max={heightMm}
                      disabled={disabled}
                      value={Number.isFinite(pt[1]) ? pt[1] : ''}
                      onChange={(e) => updatePolygonVertex(idx, vIdx, 1, e.target.valueAsNumber)}
                    />
                  </label>
                  <button
                    type="button"
                    disabled={disabled || zone.length <= 3}
                    onClick={() => removePolygonVertex(idx, vIdx)}
                  >
                    Retirer le sommet {vIdx + 1}
                  </button>
                </div>
              ))}
              <button
                type="button"
                disabled={disabled || zone.length >= MAX_POLYGON_VERTICES}
                onClick={() => addPolygonVertex(idx)}
              >
                Ajouter un sommet au contour {idx + 1}
              </button>
            </fieldset>
          ) : (
            <RectInputs
              label={`Zone protégée ${idx + 1}`}
              value={zone}
              onChange={(i, v) =>
                onChange(
                  zones.map((row, n) =>
                    n === idx && !isPolygonZone(row)
                      ? (row.map((val, j) => (j === i ? (Number.isFinite(v) ? v : 0) : val)) as Rect)
                      : row,
                  ),
                )
              }
            />
          )}
          <button type="button" disabled={disabled} onClick={() => onChange(zones.filter((_, n) => n !== idx))}>
            Retirer la protection {idx + 1}
          </button>
        </div>
      ))}
      <div className="painted-zone-actions">
        <button
          type="button"
          disabled={disabled || zones.length >= MAX_ZONES}
          onClick={() => {
            const w = Math.max(1, Math.round(widthMm * 0.4));
            const h = Math.max(1, Math.round(heightMm * 0.4));
            onChange([...zones, [Math.min(20, widthMm - w), Math.min(20, heightMm - h), w, h]]);
          }}
        >
          Ajouter une zone de dessin protégée
        </button>
        <button
          type="button"
          disabled={disabled || zones.length >= MAX_ZONES}
          onClick={() => onChange([...zones, defaultPaintedZone(widthMm, heightMm)])}
        >
          Ajouter un contour peint
        </button>
      </div>
    </details>
  );
}
