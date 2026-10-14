import { dimensionMessage, readConfigurationNumber } from '../configurationForm';
import { useId } from 'react';
export default function Field({
  label,
  value,
  onChange,
  unit,
  min,
  max,
  step = 'any',
  required = false,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  unit?: string;
  min?: number;
  max?: number;
  step?: string;
  required?: boolean;
}) {
  const id = useId();
  const message = dimensionMessage(value, required, min, max);
  const described = message ? `champ-${id}` : undefined;
  return (
    <label className="field">
      <span>{label}</span>
      <div>
        <input
          type="number"
          aria-label={unit ? `${label} ${unit}` : label}
          aria-invalid={message ? true : undefined}
          aria-describedby={described}
          value={Number.isFinite(value) ? value : ''}
          min={min}
          max={max}
          step={step}
          onChange={(event) => {
            const read = readConfigurationNumber(event.target.valueAsNumber);
            onChange(read === null ? Number.NaN : read);
          }}
        />
        {unit && <small>{unit}</small>}
      </div>
      {message && (
        <p className="field-error" id={described} role="alert">
          {message}
        </p>
      )}
    </label>
  );
}
