import {
  dxfDirections,
  workshopFinishes,
  workshopProcesses,
  type DxfDirection,
  type SheetFormat,
  type WorkshopFinish,
  type WorkshopMeasurement,
  type WorkshopProcess,
} from './workshopForm';

/** Rubrics of schemas 4 and 5 entered here rather than as a recommended length or a thickness range. */
export const v4MeasurementKeys = [
  'process',
  'sheet_formats',
  'inner_radius',
  'lead_in',
  'thickness_factors',
  'cut_density',
  'dxf',
  'finish',
  'cuttable_bridges',
  'cuttable_holes',
  'cuttable_borders',
  'cuttable_factors',
  'long_bridges',
];
const lengthKeys = ['inner_radius', 'lead_in', 'cuttable_bridges', 'cuttable_holes', 'cuttable_borders'];
const number = (value: string) => (value === '' ? null : Number(value));
const factorLabels = { bridges: 'Ponts', holes: 'Trous', borders: 'Bords' } as const;

/** Typed entry of one schema 4 or 5 measurement; an empty entry clears it (null). */
export default function WorkshopMeasurementInput({
  field,
  label,
  measurement,
  onChange,
}: {
  field: string;
  label: string;
  measurement: WorkshopMeasurement | null;
  onChange: (measurement: WorkshopMeasurement | null) => void;
}) {
  const m = (measurement ?? {}) as Record<string, any>;
  if (field === 'process' || field === 'finish') {
    const options = field === 'process' ? workshopProcesses : workshopFinishes;
    return (
      <label className="field">
        <span>{label} — choix déclaré</span>
        <select
          value={m[field] ?? ''}
          onChange={(e) =>
            onChange(
              e.target.value === ''
                ? null
                : field === 'process'
                  ? { process: e.target.value as WorkshopProcess }
                  : { finish: e.target.value as WorkshopFinish },
            )
          }
        >
          <option value="">Non renseigné</option>
          {options.map(([id, text]) => (
            <option key={id} value={id}>
              {text}
            </option>
          ))}
        </select>
      </label>
    );
  }
  if (lengthKeys.includes(field) || field === 'cut_density') {
    const unit = field === 'cut_density' ? 'm/m²' : 'mm';
    return (
      <label className="field">
        <span>
          {label} ({unit})
        </span>
        <input
          type="number"
          step="any"
          min="0"
          value={m.value ?? ''}
          onChange={(e) => {
            const value = number(e.target.value);
            onChange(
              value === null
                ? null
                : field === 'cut_density'
                  ? { unit: 'm/m2', value }
                  : ({ unit: 'mm', value } as WorkshopMeasurement),
            );
          }}
        />
      </label>
    );
  }
  if (field === 'long_bridges') {
    const value = { length: m.length ?? null, factor: m.factor ?? null };
    const change = (next: typeof value) =>
      onChange(next.length === null && next.factor === null ? null : { unit: 'mm', ...next });
    return (
      <fieldset className="form-pair">
        <legend>Au-delà de cette longueur, le pont demande k × le pont recommandé</legend>
        <label className="field">
          <span>Longueur d’un pont long (mm)</span>
          <input
            type="number"
            step="any"
            min="0"
            value={value.length ?? ''}
            onChange={(e) => change({ ...value, length: number(e.target.value) })}
          />
        </label>
        <label className="field">
          <span>Facteur k</span>
          <input
            type="number"
            step="any"
            min="0"
            max="10"
            value={value.factor ?? ''}
            onChange={(e) => change({ ...value, factor: number(e.target.value) })}
          />
        </label>
      </fieldset>
    );
  }
  if (field === 'thickness_factors' || field === 'cuttable_factors') {
    const factors = { bridges: m.bridges ?? null, holes: m.holes ?? null, borders: m.borders ?? null };
    return (
      <fieldset className="form-pair">
        <legend>
          {field === 'cuttable_factors' ? 'Coupable' : 'Recommandé'} = max(minimum déclaré, k × épaisseur)
        </legend>
        {(Object.keys(factorLabels) as (keyof typeof factorLabels)[]).map((key) => (
          <label className="field" key={key}>
            <span>k {factorLabels[key]}</span>
            <input
              type="number"
              step="any"
              min="0"
              max="10"
              value={factors[key] ?? ''}
              onChange={(e) => {
                const next = { ...factors, [key]: number(e.target.value) };
                onChange(Object.values(next).every((v) => v === null) ? null : next);
              }}
            />
          </label>
        ))}
      </fieldset>
    );
  }
  if (field === 'sheet_formats') {
    const formats: SheetFormat[] = m.formats ?? [];
    const change = (next: SheetFormat[]) => onChange(next.length ? { unit: 'mm', formats: next } : null);
    return (
      <fieldset className="sheet-formats">
        <legend>Formats largeur × hauteur (mm)</legend>
        {formats.map((format, i) => (
          <div className="form-pair" key={i}>
            {(['width_mm', 'height_mm'] as const).map((side) => (
              <label className="field" key={side}>
                <span>
                  {side === 'width_mm' ? 'Largeur' : 'Hauteur'} du format {i + 1}
                </span>
                <input
                  type="number"
                  step="any"
                  min="0"
                  value={format[side] ?? ''}
                  onChange={(e) =>
                    change(formats.map((f, j) => (j === i ? { ...f, [side]: number(e.target.value) } : f)))
                  }
                />
              </label>
            ))}
            <button type="button" onClick={() => change(formats.filter((_, j) => j !== i))}>
              Retirer le format {i + 1}
            </button>
          </div>
        ))}
        {formats.length < 12 && (
          <button type="button" onClick={() => change([...formats, { width_mm: null, height_mm: null }])}>
            Ajouter un format
          </button>
        )}
      </fieldset>
    );
  }
  if (field === 'dxf') {
    const value = {
      outer_layer: m.outer_layer ?? '',
      inner_layer: m.inner_layer ?? '',
      direction: (m.direction ?? 'any') as DxfDirection,
    };
    const change = (next: typeof value) => onChange(next.outer_layer === '' && next.inner_layer === '' ? null : next);
    return (
      <fieldset>
        <legend>Couches et sens des contours</legend>
        <div className="form-pair">
          <label className="field">
            <span>Couche des contours extérieurs</span>
            <input
              maxLength={31}
              value={value.outer_layer}
              placeholder="DECOUPE_EXTERIEURE"
              onChange={(e) => change({ ...value, outer_layer: e.target.value })}
            />
          </label>
          <label className="field">
            <span>Couche des contours intérieurs</span>
            <input
              maxLength={31}
              value={value.inner_layer}
              placeholder="DECOUPE_INTERIEURE"
              onChange={(e) => change({ ...value, inner_layer: e.target.value })}
            />
          </label>
        </div>
        <label className="field">
          <span>Sens des contours</span>
          <select
            value={value.direction}
            onChange={(e) => change({ ...value, direction: e.target.value as DxfDirection })}
          >
            {dxfDirections.map(([id, text]) => (
              <option key={id} value={id}>
                {text}
              </option>
            ))}
          </select>
        </label>
      </fieldset>
    );
  }
  return null;
}
