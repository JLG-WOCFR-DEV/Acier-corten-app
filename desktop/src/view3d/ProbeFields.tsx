import { useState } from 'react';
import { deformedBounds, formatProbe, probeMesh } from '../inspection';
import type { ViewData } from '../plateGeometry';

/** The probe by its coordinates: the same reading as a click on the plate. */
export function ProbeFields({
  data,
  disabled,
  onProbe,
}: {
  data: ViewData;
  disabled: boolean;
  onProbe: (reading: string) => void;
}) {
  const { min, max } = deformedBounds(data, 0);
  const [place, setPlace] = useState(() => [0, 1].map((axis) => Math.round((min[axis] + max[axis]) / 2)));
  const [face, setFace] = useState<1 | -1>(1);
  const valid = place.every((value, axis) => value >= min[axis] && value <= max[axis]);
  return (
    <div role="group" aria-label="Sonder un point par ses coordonnées" className="probe-fields">
      {['X', 'Y'].map((name, axis) => (
        <label key={name}>
          {name} (mm){' '}
          <input
            type="number"
            step="any"
            min={min[axis]}
            max={max[axis]}
            disabled={disabled}
            value={Number.isFinite(place[axis]) ? place[axis] : ''}
            onChange={(event) => {
              const value = event.target.valueAsNumber;
              setPlace((current) => current.map((old, i) => (i === axis ? value : old)));
            }}
          />
        </label>
      ))}
      <label>
        Face{' '}
        <select
          aria-label="Face sondée"
          disabled={disabled}
          value={face}
          onChange={(event) => setFace(event.target.value === '1' ? 1 : -1)}
        >
          <option value={1}>Avant (+Z)</option>
          <option value={-1}>Arrière (−Z)</option>
        </select>
      </label>
      <button
        type="button"
        disabled={disabled || !valid}
        onClick={() => onProbe(formatProbe(probeMesh(data, [place[0], place[1]], face)))}
      >
        Sonder ce point
      </button>
    </div>
  );
}
