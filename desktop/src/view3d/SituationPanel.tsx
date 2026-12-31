import { useRef, useState, type Dispatch, type SetStateAction } from 'react';
import { errorMessage } from '../actionableError';
import {
  fromMeasurement,
  fromPreset,
  GROUNDS,
  inRange,
  photoScale,
  SIGHTLINE_PRESETS,
  SITUATION_RANGES,
  TARGET_KINDS,
  type SitePhoto,
  type SituationNote,
  type SituationNumber,
  type SituationSetting,
} from '../situation';
import { PhotoMarks } from './PhotoMarks';
import { readSitePhoto } from './sitePhoto';
import { SunFields } from './SunFields';
import type { SunSetting } from './sun';

type Props = {
  setting: SituationSetting;
  setSetting: Dispatch<SetStateAction<SituationSetting>>;
  photo?: SitePhoto;
  setPhoto: Dispatch<SetStateAction<SitePhoto | undefined>>;
  notes: SituationNote[];
  /** Scene of the project's recorded sightline measurement. */
  measured?: Record<string, unknown>;
  /** A planted panel stands at its own depth: the ground clearance does not apply. */
  planted: boolean;
  standing: boolean;
  onStand: () => void;
  onCapture: () => void;
  sun: SunSetting;
  setSun: Dispatch<SetStateAction<SunSetting>>;
  disabled: boolean;
};

/** A number kept as typed; only a value inside its bounds reaches the view. */
function NumberField({
  name,
  label,
  value,
  disabled,
  onChange,
}: {
  name: SituationNumber;
  label: string;
  value: number;
  disabled: boolean;
  onChange: (value: number) => void;
}) {
  const [typed, setTyped] = useState<string>(),
    { min, max, step } = SITUATION_RANGES[name],
    refused = typed !== undefined && !inRange(name, typed === '' ? NaN : Number(typed));
  return (
    <label>
      {label}
      <input
        type="number"
        min={min}
        max={max}
        step={step}
        value={typed ?? String(value)}
        disabled={disabled}
        aria-invalid={refused}
        onChange={(event) => {
          setTyped(event.target.value);
          const next = event.target.valueAsNumber;
          if (inRange(name, next)) onChange(next);
        }}
        onBlur={() => setTyped(undefined)}
      />
      {refused && (
        <small>
          De {min} à {max}
        </small>
      )}
    </label>
  );
}

/** Where the panel is looked at from, and what stands around it. A view: nothing here reaches the project. */
export function SituationPanel({
  setting,
  setSetting,
  photo,
  setPhoto,
  notes,
  measured,
  planted,
  standing,
  onStand,
  onCapture,
  sun,
  setSun,
  disabled,
}: Props) {
  const file = useRef<HTMLInputElement>(null),
    [problem, setProblem] = useState(''),
    [reading, setReading] = useState(false);
  const change = (next: Partial<SituationSetting>) => setSetting((current) => ({ ...current, ...next })),
    scale = photo && photoScale(photo),
    // Distances mean something once the photo has a size reference, or without a photo.
    sized = !scale || scale.scaled,
    recorded = fromMeasurement(measured);
  const number = (name: SituationNumber, label: string, off = false) => (
    <NumberField
      name={name}
      label={label}
      value={setting[name]}
      disabled={disabled || off}
      onChange={(value) => change({ [name]: value })}
    />
  );
  async function choose(picked: File | undefined) {
    if (!picked) return;
    setReading(true);
    try {
      setPhoto(await readSitePhoto(picked));
      // Turned by its own field from there on, not by the last place the observer stood.
      change({ angle_deg: 0 });
      setProblem('');
    } catch (error) {
      setProblem(errorMessage(error));
    } finally {
      setReading(false);
    }
  }
  return (
    <section className="situation-panel" aria-label="Mise en situation">
      <ul aria-label="Ce que montre la vue">
        {notes.map(({ id, text }) => (
          <li key={text} data-note={id}>
            {text}
          </li>
        ))}
      </ul>
      <div className="situation-actions">
        <button type="button" disabled={disabled || standing} onClick={onStand}>
          Revenir au point de vue
        </button>
        <button type="button" disabled={disabled} onClick={onCapture}>
          Exporter la vue PNG
        </button>
      </div>
      <fieldset>
        <legend>Point de vue</legend>
        <div className="situation-actions">
          {SIGHTLINE_PRESETS.filter((preset) => !preset.walkMm).map((preset) => (
            <button
              key={preset.id}
              type="button"
              disabled={disabled || !!photo}
              onClick={() => change(fromPreset(preset))}
            >
              {preset.label}
            </button>
          ))}
          {recorded && (
            <button type="button" disabled={disabled || !!photo} onClick={() => change(recorded)}>
              Reprendre la mesure d’intimité
            </button>
          )}
        </div>
        {number('distance_mm', photo ? 'Distance de prise de vue (mm)' : 'Distance des yeux au panneau (mm)', !sized)}
        {scale ? (
          <label>
            Hauteur des yeux (mm)
            <input
              type="text"
              disabled
              value={scale.scaled ? `${Math.round(scale.eye_mm / 10) * 10}, d’après la photo` : 'inconnue'}
            />
          </label>
        ) : (
          number('eye_mm', 'Hauteur des yeux (mm)')
        )}
        {number('angle_deg', photo ? 'Orientation du panneau (°)' : 'Décalage de côté (°)')}
        <label>
          Face regardée
          <select
            value={setting.side}
            disabled={disabled}
            onChange={(event) => change({ side: event.target.value as SituationSetting['side'] })}
          >
            <option value="front">Face avant</option>
            <option value="back">Face arrière</option>
          </select>
        </label>
      </fieldset>
      <fieldset>
        <legend>Autour du panneau</legend>
        {!photo && (
          <label>
            Sol
            <select
              value={setting.ground}
              disabled={disabled}
              onChange={(event) => change({ ground: event.target.value as SituationSetting['ground'] })}
            >
              {GROUNDS.map(({ id, label }) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        )}
        {number('clearance_mm', 'Garde au sol (mm)', planted || !sized)}
        <label>
          Cible
          <select
            value={setting.target}
            disabled={disabled || !sized}
            onChange={(event) => change({ target: event.target.value as SituationSetting['target'] })}
          >
            {TARGET_KINDS.map(({ id, label }) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
        </label>
        {setting.target !== 'none' && (
          <>
            <label>
              Place de la cible
              <select
                value={setting.target_side}
                disabled={disabled || !sized}
                onChange={(event) => change({ target_side: event.target.value as SituationSetting['target_side'] })}
              >
                <option value="behind">Derrière le panneau</option>
                <option value="before">Devant le panneau</option>
              </select>
            </label>
            {number('target_distance_mm', 'Distance de la cible au panneau (mm)', !sized)}
          </>
        )}
        <label className="situation-check">
          <input
            type="checkbox"
            checked={setting.shadow}
            disabled={disabled || !sized}
            onChange={(event) => change({ shadow: event.target.checked })}
          />{' '}
          Je connais l’orientation du site : projeter l’ombre
        </label>
        {setting.shadow && sized && <SunFields sun={sun} setSun={setSun} disabled={disabled} />}
      </fieldset>
      <fieldset>
        <legend>Photo du site</legend>
        <p>
          La photo reste sur cette machine, le temps de la session : elle n’est ni copiée dans le projet, ni envoyée.
        </p>
        <div className="situation-actions">
          <button type="button" disabled={disabled || reading} onClick={() => file.current?.click()}>
            {photo ? 'Changer de photo' : 'Choisir une photo'}
          </button>
          {photo && (
            <button type="button" disabled={disabled} onClick={() => setPhoto(undefined)}>
              Retirer la photo
            </button>
          )}
          <input
            ref={file}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            hidden
            aria-label="Photo du site"
            onChange={(event) => {
              void choose(event.target.files?.[0]);
              event.target.value = '';
            }}
          />
        </div>
        {reading && <p role="status">Lecture de la photo…</p>}
        {problem && <p role="alert">{problem}</p>}
        {photo && (
          <PhotoMarks
            key={photo.id}
            photo={photo}
            disabled={disabled}
            onChange={(next) => setPhoto((current) => current && { ...current, ...next })}
          />
        )}
      </fieldset>
    </section>
  );
}
