import ProtectedZoneDrawing from './ProtectedZoneDrawing';
import RectInputs, { type Rect } from './RectInputs';

const MAX_ZONES = 16;

/** « Protéger le dessin » : rectangles drawn over the panel or typed, frozen exactly (metal and voids). */
export default function ProtectedZonesEditor({
  zones,
  widthMm,
  heightMm,
  previewSvg,
  disabled = false,
  help,
  onChange,
}: {
  zones: Rect[];
  widthMm: number;
  heightMm: number;
  previewSvg?: string;
  disabled?: boolean;
  help: string;
  onChange: (zones: Rect[]) => void;
}) {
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
        onAdd={(zone) => onChange([...zones, zone])}
      />
      {zones.map((rect, idx) => (
        <div key={idx}>
          <RectInputs
            label={`Zone protégée ${idx + 1}`}
            value={rect}
            onChange={(i, v) =>
              onChange(
                zones.map((row, n) =>
                  n === idx ? (row.map((val, j) => (j === i ? (Number.isFinite(v) ? v : 0) : val)) as Rect) : row,
                ),
              )
            }
          />
          <button type="button" disabled={disabled} onClick={() => onChange(zones.filter((_, n) => n !== idx))}>
            Retirer la protection {idx + 1}
          </button>
        </div>
      ))}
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
    </details>
  );
}
