import { useId } from 'react';
import { IMAGE_READINGS } from './imageReading';
import Field from './workbench/Field';

type Values = Record<string, any>;
function SliderField({
  label,
  value,
  min,
  max,
  step,
  unit,
  edit,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  unit?: string;
  edit: (v: number) => void;
}) {
  const id = useId();
  const valid = Number.isFinite(value) && value >= min && value <= max;
  return (
    <div className="raster-slider-field">
      <Field required label={label} value={value} min={min} max={max} step={String(step)} unit={unit} onChange={edit} />
      <input
        id={id}
        type="range"
        aria-label={`${label} · curseur${unit ? ` ${unit}` : ''}`}
        min={min}
        max={max}
        step={step}
        value={valid ? value : min}
        disabled={!valid}
        aria-valuetext={valid ? `${value}${unit ? ` ${unit}` : ''}` : 'Valeur à compléter'}
        onChange={(e) => edit(Number(e.target.value))}
      />
    </div>
  );
}
export default function RasterPreviewControls({
  raster,
  tolerance,
  edit,
}: {
  raster: Values;
  tolerance: number;
  edit: (key: string, value: number | boolean | string) => void;
}) {
  return (
    <>
      <label className="field">
        <span>Lecture de l’image</span>
        <select value={raster.reading ?? 'light'} onChange={(e) => edit('reading', e.target.value)}>
          {IMAGE_READINGS.map((reading) => (
            <option key={reading.value} value={reading.value}>
              {reading.label}
            </option>
          ))}
        </select>
      </label>
      <SliderField
        label="Seuil noir / blanc"
        value={raster.threshold}
        min={1}
        max={254}
        step={1}
        edit={(v) => edit('threshold', v)}
      />
      <label className="check">
        <input type="checkbox" checked={raster.invert} onChange={(e) => edit('invert', e.target.checked)} />
        Inverser métal et vide
      </label>
      <SliderField
        label="Petits îlots à retirer"
        unit="mm²"
        value={raster.dust_area_mm2 === undefined ? 0 : raster.dust_area_mm2}
        min={0}
        max={100}
        step={0.1}
        edit={(v) => edit('dust_area_mm2', v)}
      />
      <details className="raster-contour-controls">
        <summary>Affiner les contours</summary>
        {(['smoothing_mm', 'simplify_mm'] as const).map((key, i) => (
          <Field
            key={key}
            required
            label={i ? 'Simplification' : 'Lissage'}
            value={raster[key] === undefined ? 0 : raster[key]}
            min={0}
            max={Math.min(0.15, tolerance)}
            step="0.01"
            unit="mm"
            onChange={(v) => edit(key, v)}
          />
        ))}
        <p className="helper">0 désactive le réglage. Les petits trous sont conservés.</p>
      </details>
    </>
  );
}
