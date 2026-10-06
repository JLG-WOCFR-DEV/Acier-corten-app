import { dimensionMessage, readConfigurationNumber } from '../configurationForm';
export default function Field({
  label,
  value,
  onChange,
  unit,
  min,
  step = 'any',
  required = false,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  unit?: string;
  min?: number;
  step?: string;
  required?: boolean;
}) {
  const message = dimensionMessage(value, required, min);
  const described = message ? `champ-${label.replace(/[^\p{L}\p{N}]+/gu, '-')}` : undefined;
  return (
    <label className="field">
      <span>{label}</span>
      <div>
        <input
          type="number"
          aria-invalid={message ? true : undefined}
          aria-describedby={described}
          value={Number.isFinite(value) ? value : ''}
          min={min}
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
