export type Rect = [number, number, number, number];

/** X, Y, width and height of a rectangle in drawing millimetres (origin top left, Y down). */
export default function RectInputs({
  label,
  value,
  onChange,
}: {
  label: string;
  value: Rect;
  onChange: (index: number, n: number) => void;
}) {
  return (
    <fieldset className="junction-rect">
      <legend>{label} (mm)</legend>
      <div className="form-pair">
        {(['X', 'Y', 'Largeur', 'Hauteur'] as const).map((fieldLabel, i) => (
          <label className="field" key={fieldLabel}>
            <span>{fieldLabel}</span>
            <input
              type="number"
              step="any"
              min={i < 2 ? 0 : 0.1}
              value={Number.isFinite(value[i]) ? value[i] : ''}
              onChange={(e) => onChange(i, e.target.valueAsNumber)}
            />
          </label>
        ))}
      </div>
    </fieldset>
  );
}
