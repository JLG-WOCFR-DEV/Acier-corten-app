import {
  dxfDirections,
  workshopFinishes,
  workshopProcesses,
  type DxfDirection,
  type MaterialBasis,
  type PricingRate,
  type SheetFormat,
  type WorkshopFinish,
  type WorkshopMeasurement,
  type WorkshopPricing,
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
  'pricing',
];
const number = (value: string) => (value === '' ? null : Number(value));
const factorLabels = { bridges: 'Ponts', holes: 'Trous', borders: 'Bords' } as const;

const emptyRate = (): PricingRate => ({
  thickness_mm: null,
  material_basis: null,
  material_price: null,
  cut_per_m: null,
  piercing: null,
});
const priceLabels = { cut_per_m: 'Coupe (€/m)', piercing: 'Amorçage (€/unité)' } as const;

/** Rates of schema 5, entered one thickness per row; no figure is ever proposed. */
function PricingInput({
  measurement,
  onChange,
}: {
  measurement: WorkshopPricing | null;
  onChange: (measurement: WorkshopPricing | null) => void;
}) {
  const value: WorkshopPricing = measurement ?? { currency: 'EUR', taxes: 'HT', setup_fee: null, rates: [] };
  const change = (next: Partial<WorkshopPricing>) => {
    const merged = { ...value, ...next };
    onChange(merged.rates.length === 0 && merged.setup_fee === null ? null : merged);
  };
  const changeRate = (i: number, rate: Partial<PricingRate>) =>
    change({ rates: value.rates.map((row, j) => (j === i ? { ...row, ...rate } : row)) });
  return (
    <fieldset className="pricing-rates">
      <legend>Tarifs déclarés par l’atelier (euros)</legend>
      <p className="helper">
        Aucun tarif par défaut. Un prix vide reste à préciser dans l’estimation, qui n’est jamais une offre.
      </p>
      <div className="form-pair">
        <label className="field">
          <span>Prix exprimés</span>
          <select value={value.taxes} onChange={(e) => change({ taxes: e.target.value as WorkshopPricing['taxes'] })}>
            <option value="HT">Hors taxes (HT)</option>
            <option value="TTC">Toutes taxes comprises (TTC)</option>
          </select>
        </label>
        <label className="field">
          <span>Forfait de préparation (€)</span>
          <input
            type="number"
            step="any"
            min="0"
            value={value.setup_fee ?? ''}
            onChange={(e) => change({ setup_fee: number(e.target.value) })}
          />
        </label>
      </div>
      {value.rates.map((rate, i) => (
        <fieldset key={i} className="pricing-rate">
          <legend>Épaisseur {i + 1}</legend>
          <div className="form-pair">
            <label className="field">
              <span>Épaisseur (mm) — ligne {i + 1}</span>
              <input
                type="number"
                step="any"
                min="0"
                value={rate.thickness_mm ?? ''}
                onChange={(e) => changeRate(i, { thickness_mm: number(e.target.value) })}
              />
            </label>
            <label className="field">
              <span>Matière facturée — ligne {i + 1}</span>
              <select
                value={rate.material_basis ?? ''}
                onChange={(e) =>
                  changeRate(i, {
                    material_basis: (e.target.value || null) as MaterialBasis | null,
                    ...(e.target.value ? {} : { material_price: null }),
                  })
                }
              >
                <option value="">Non renseignée</option>
                <option value="kg">Au kilogramme</option>
                <option value="m2">Au mètre carré</option>
              </select>
            </label>
          </div>
          <div className="form-pair">
            <label className="field">
              <span>
                Matière ({rate.material_basis === 'm2' ? '€/m²' : '€/kg'}) — ligne {i + 1}
              </span>
              <input
                type="number"
                step="any"
                min="0"
                disabled={rate.material_basis === null}
                value={rate.material_price ?? ''}
                onChange={(e) => changeRate(i, { material_price: number(e.target.value) })}
              />
            </label>
            {(Object.keys(priceLabels) as (keyof typeof priceLabels)[]).map((key) => (
              <label className="field" key={key}>
                <span>
                  {priceLabels[key]} — ligne {i + 1}
                </span>
                <input
                  type="number"
                  step="any"
                  min="0"
                  value={rate[key] ?? ''}
                  onChange={(e) => changeRate(i, { [key]: number(e.target.value) })}
                />
              </label>
            ))}
          </div>
          <button type="button" onClick={() => change({ rates: value.rates.filter((_, j) => j !== i) })}>
            Retirer l’épaisseur {i + 1}
          </button>
        </fieldset>
      ))}
      {value.rates.length < 12 && (
        <button type="button" onClick={() => change({ rates: [...value.rates, emptyRate()] })}>
          Ajouter une épaisseur
        </button>
      )}
    </fieldset>
  );
}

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
  if (field === 'pricing')
    return <PricingInput measurement={measurement as WorkshopPricing | null} onChange={onChange} />;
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
