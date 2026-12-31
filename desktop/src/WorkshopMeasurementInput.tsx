import {
  dxfDirections,
  workshopFinishes,
  workshopProcesses,
  type DxfDirection,
  type SheetFormat,
  type SheetPlacement,
  type WorkshopFinish,
  type WorkshopMeasurement,
  type WorkshopProcess,
} from './workshopForm';

/** Rubrics of schema 4 whose measurement is not a plain length or thickness range. */
export const v4MeasurementKeys = [
  'process',
  'sheet_formats',
  'inner_radius',
  'lead_in',
  'thickness_factors',
  'cut_density',
  'dxf',
  'finish',
];
/** Rubrics of schema 6: long bridges, global open area and handling mass. */
export const v6MeasurementKeys = ['long_bridges', 'open_area', 'handling'];
/** Rubrics of schema 7: slots, kerf, warp and the use of a sheet. */
export const v7MeasurementKeys = ['slots', 'kerf', 'warp', 'placement'];
const number = (value: string) => (value === '' ? null : Number(value));
const factorLabels = { bridges: 'Ponts', holes: 'Trous', borders: 'Bords' } as const;

/** Typed entry of one schema 4 measurement; an empty entry clears it (null). */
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
  if (field === 'cut_density' && measurement && 'unit' in measurement && measurement.unit === 'm/m2') {
    const domain = measurement.domain;
    return (
      <fieldset>
        <legend>{label}</legend>
        <label>
          Limite (m/m²)
          <input
            type="number"
            value={measurement.value}
            onChange={(e) => onChange(e.target.value ? { ...measurement, value: e.target.valueAsNumber } : null)}
          />
        </label>
        <label>
          <input
            type="checkbox"
            checked={!!domain}
            onChange={(e) =>
              onChange(
                e.target.checked
                  ? {
                      ...measurement,
                      domain: { grade: '', process: 'laser_fibre', thickness_mm: null, window_mm: null },
                    }
                  : { unit: 'm/m2', value: measurement.value },
              )
            }
          />
          Domaine de calibration atelier
        </label>
        {domain && (
          <>
            <label>
              Nuance
              <input
                value={domain.grade}
                onChange={(e) => onChange({ ...measurement, domain: { ...domain, grade: e.target.value } })}
              />
            </label>
            <label>
              Procédé
              <select
                value={domain.process}
                onChange={(e) =>
                  onChange({ ...measurement, domain: { ...domain, process: e.target.value as WorkshopProcess } })
                }
              >
                {workshopProcesses
                  .filter(([id]) => id !== 'to_confirm')
                  .map(([id, name]) => (
                    <option key={id} value={id}>
                      {name}
                    </option>
                  ))}
              </select>
            </label>
            {(['thickness_mm', 'window_mm'] as const).map((k) => (
              <label key={k}>
                {k === 'thickness_mm' ? 'Épaisseur de tôle (mm)' : 'Côté de la fenêtre (mm)'}
                <input
                  type="number"
                  value={domain[k] ?? ''}
                  onChange={(e) => onChange({ ...measurement, domain: { ...domain, [k]: number(e.target.value) } })}
                />
              </label>
            ))}
          </>
        )}
      </fieldset>
    );
  }
  if (field === 'inner_radius' || field === 'lead_in' || field === 'cut_density') {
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
  if (field === 'slots' || field === 'kerf' || field === 'warp') {
    const unit = field === 'warp' ? 'mm/m' : 'mm';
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
            onChange(value === null ? null : ({ unit, value } as WorkshopMeasurement));
          }}
        />
      </label>
    );
  }
  if (field === 'placement') {
    const placement: SheetPlacement = {
      unit: 'mm',
      edge_mm: m.edge_mm ?? null,
      spacing_mm: m.spacing_mm ?? null,
      edges_deducted: m.edges_deducted ?? null,
      spacing_covers_cut: m.spacing_covers_cut ?? null,
      rotations: m.rotations ?? null,
      face: m.face ?? null,
    };
    // Every answer is asked: an unanswered question stays empty instead of taking a default.
    const set = (change: Partial<SheetPlacement>) => {
      const next = { ...placement, ...change };
      onChange(Object.entries(next).every(([k, v]) => k === 'unit' || v === null) ? null : next);
    };
    const choice = (name: keyof SheetPlacement, title: string, options: [string, string][]) => (
      <label className="field">
        <span>{title}</span>
        <select
          value={placement[name] === null ? '' : String(placement[name])}
          onChange={(e) => {
            const v = e.target.value;
            set({ [name]: v === '' ? null : v === 'true' ? true : v === 'false' ? false : v });
          }}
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
    const length = (name: 'edge_mm' | 'spacing_mm', title: string) => (
      <label className="field">
        <span>{title}</span>
        <input
          type="number"
          step="any"
          min="0"
          value={placement[name] ?? ''}
          onChange={(e) => set({ [name]: number(e.target.value) })}
        />
      </label>
    );
    return (
      <fieldset className="form-pair">
        <legend>Les six réponses sont nécessaires pour enregistrer cette règle</legend>
        {length('edge_mm', 'Rive au bord de la tôle (mm)')}
        {choice('edges_deducted', 'Formats de tôle déclarés', [
          ['false', 'Bruts : la rive reste à déduire'],
          ['true', 'Utiles : la rive est déjà déduite'],
        ])}
        {length('spacing_mm', 'Espacement entre pièces (mm)')}
        {choice('spacing_covers_cut', 'Trait et entrées de coupe', [
          ['true', 'Compris dans l’espacement'],
          ['false', 'À ajouter à l’espacement'],
        ])}
        {choice('rotations', 'Rotations admises', [
          ['none', 'Aucune'],
          ['half_turn', 'Demi-tour seulement'],
          ['quarter_turns', 'Quarts de tour'],
          ['free', 'Libre'],
        ])}
        {choice('face', 'Sens de face', [
          ['free', 'Indifférent'],
          ['fixed', 'Imposé'],
        ])}
      </fieldset>
    );
  }
  if (field === 'long_bridges') {
    const width = m.value ?? null,
      length = m.length_mm ?? null;
    const set = (next: { value: number | null; length_mm: number | null }) =>
      onChange(
        next.value === null && next.length_mm === null
          ? null
          : // A half-filled rule stays visible; workshopMeasurementValid refuses it until both are set.
            ({ unit: 'mm', ...next } as unknown as WorkshopMeasurement),
      );
    return (
      <fieldset className="form-pair">
        <legend>Un pont plus long que la longueur indiquée demande la largeur indiquée</legend>
        <label className="field">
          <span>Largeur minimale (mm)</span>
          <input
            type="number"
            step="any"
            min="0"
            value={width ?? ''}
            onChange={(e) => set({ value: number(e.target.value), length_mm: length })}
          />
        </label>
        <label className="field">
          <span>Au-delà d’une longueur de (mm)</span>
          <input
            type="number"
            step="any"
            min="0"
            value={length ?? ''}
            onChange={(e) => set({ value: width, length_mm: number(e.target.value) })}
          />
        </label>
      </fieldset>
    );
  }
  if (field === 'open_area' || field === 'handling') {
    const unit = field === 'open_area' ? '%' : 'kg';
    return (
      <label className="field">
        <span>{field === 'open_area' ? `${label} (%)` : 'Masse maximale par personne (kg)'}</span>
        <input
          type="number"
          step="any"
          min="0"
          max={field === 'open_area' ? 99.9 : 200}
          value={m.value ?? ''}
          onChange={(e) => {
            const value = number(e.target.value);
            onChange(value === null ? null : ({ unit, value } as WorkshopMeasurement));
          }}
        />
      </label>
    );
  }
  if (field === 'thickness_factors') {
    const factors = { bridges: m.bridges ?? null, holes: m.holes ?? null, borders: m.borders ?? null };
    return (
      <fieldset className="form-pair">
        <legend>Seuil = max(minimum déclaré, k × épaisseur)</legend>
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
