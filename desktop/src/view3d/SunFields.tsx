import type { Dispatch, SetStateAction } from 'react';
import {
  backlitFacing,
  facings,
  hourLabel,
  HOURS,
  LATITUDES,
  months,
  sunPosition,
  sunState,
  type Facing,
  type SunSetting,
} from './sun';

/** The indicative sun: month, solar hour, orientation of the front face and latitude. */
export function SunFields({
  sun,
  setSun,
  disabled,
}: {
  sun: SunSetting;
  setSun: Dispatch<SetStateAction<SunSetting>>;
  disabled: boolean;
}) {
  const position = sunPosition(sun);
  return (
    <fieldset className="material-sun">
      <legend>Soleil indicatif</legend>
      <label>
        Mois
        <select
          aria-label="Mois"
          value={sun.month}
          disabled={disabled}
          onChange={(e) => setSun((s) => ({ ...s, month: Number(e.target.value) }))}
        >
          {months.map((name, index) => (
            <option key={name} value={index + 1}>
              21 {name}
            </option>
          ))}
        </select>
      </label>
      <label className="material-exposure">
        <span>
          Heure solaire : <output htmlFor="sun-hour">{hourLabel(sun.hour)}</output>
        </span>
        <input
          id="sun-hour"
          type="range"
          min={HOURS.min}
          max={HOURS.max}
          step={HOURS.step}
          value={sun.hour}
          aria-label="Heure solaire"
          aria-valuetext={hourLabel(sun.hour)}
          disabled={disabled}
          onChange={(e) => setSun((s) => ({ ...s, hour: Number(e.target.value) }))}
        />
      </label>
      <label>
        Face avant vers
        <select
          aria-label="Orientation de la face avant"
          value={sun.facing}
          disabled={disabled}
          onChange={(e) => setSun((s) => ({ ...s, facing: e.target.value as Facing }))}
        >
          {facings.map((f) => (
            <option key={f.id} value={f.id}>
              {f.label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Latitude (° N)
        <input
          type="number"
          aria-label="Latitude"
          min={LATITUDES.min}
          max={LATITUDES.max}
          step={0.5}
          value={sun.latitude}
          disabled={disabled}
          onChange={(e) => {
            const latitude = Number(e.target.value);
            if (latitude >= LATITUDES.min && latitude <= LATITUDES.max) setSun((s) => ({ ...s, latitude }));
          }}
        />
      </label>
      <button
        type="button"
        disabled={disabled || position.elevation <= 0}
        title="Tourne la face avant à l’opposé du soleil, sans changer l’heure"
        onClick={() => setSun((s) => ({ ...s, facing: backlitFacing(position.azimuth) }))}
      >
        Placer à contre-jour
      </button>
      <p role="status">Soleil : {sunState(sun)}.</p>
    </fieldset>
  );
}
