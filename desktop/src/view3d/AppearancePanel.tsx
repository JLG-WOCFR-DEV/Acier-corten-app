import type { Dispatch, SetStateAction } from 'react';
import { cortenExposures, materialPreset, materialPresets, type MaterialAppearance } from '../materialAppearance';
import { facings, HOURS, hourLabel, LATITUDES, months, sunPosition, type Facing, type SunSetting } from './sun';

type Props = {
  appearance: MaterialAppearance;
  setAppearance: Dispatch<SetStateAction<MaterialAppearance>>;
  disabled: boolean;
  /** The metal is shown, rather than a field map: finishes can be compared. */
  metalVisible: boolean;
  /** Present for a geometry view, where the preview can be exported. */
  onCapture?: () => void;
  /** Sun of the garden scene; its controls show in that scene only. */
  sun?: SunSetting;
  setSun?: Dispatch<SetStateAction<SunSetting>>;
};

/** Indicative finish, brushing direction and ambience; independent of the project's material and calculations. */
export function AppearancePanel({ appearance, setAppearance, disabled, metalVisible, onCapture, sun, setSun }: Props) {
  const garden = metalVisible && appearance.scene === 'garden',
    position = sun && sunPosition(sun);
  const weathering = materialPreset(appearance.preset).finish === 'weathering',
    stage = Math.max(
      0,
      cortenExposures.findIndex((s) => s.id === appearance.exposure),
    );
  return (
    <details className="material-appearance">
      <summary>Apparence du matériau</summary>
      <div className="material-appearance-controls">
        <label>
          Finition de l’aperçu
          <select
            aria-label="Finition de l’aperçu"
            disabled={disabled || !metalVisible}
            value={appearance.preset}
            onChange={(e) => setAppearance((a) => ({ ...a, preset: e.target.value }))}
          >
            {materialPresets.map((p) => (
              <option key={p.id} value={p.id}>
                {p.label}
              </option>
            ))}
          </select>
        </label>
        {weathering && (
          <label className="material-exposure">
            <span>
              Exposition du Corten : <output htmlFor="corten-exposure">{cortenExposures[stage].label}</output>
            </span>
            <input
              id="corten-exposure"
              type="range"
              min={0}
              max={cortenExposures.length - 1}
              step={1}
              value={stage}
              aria-label="Exposition du Corten"
              aria-valuetext={cortenExposures[stage].label}
              disabled={disabled || !metalVisible}
              onChange={(e) => setAppearance((a) => ({ ...a, exposure: cortenExposures[Number(e.target.value)].id }))}
            />
          </label>
        )}
        <label>
          Sens du brossage
          <select
            aria-label="Sens du brossage"
            value={appearance.grain}
            disabled={disabled || !metalVisible || materialPreset(appearance.preset).finish !== 'brushed'}
            onChange={(e) => setAppearance((a) => ({ ...a, grain: e.target.value as MaterialAppearance['grain'] }))}
          >
            <option value="vertical">Vertical</option>
            <option value="horizontal">Horizontal</option>
          </select>
        </label>
        <label>
          Ambiance
          <select
            aria-label="Ambiance 3D"
            value={metalVisible ? appearance.scene : 'studio'}
            disabled={disabled || !metalVisible}
            onChange={(e) => setAppearance((a) => ({ ...a, scene: e.target.value as MaterialAppearance['scene'] }))}
          >
            <option value="studio">Studio</option>
            <option value="garden">Jardin</option>
          </select>
        </label>
        {garden && sun && setSun && position && (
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
            <p role="status">
              {position.elevation > 0
                ? `Hauteur ${Math.round(position.elevation)}°, azimut ${Math.round(position.azimuth)}°.`
                : 'Soleil sous l’horizon à cette heure : éclairage du ciel seul.'}
            </p>
          </fieldset>
        )}
        {onCapture && (
          <button type="button" disabled={disabled} onClick={onCapture}>
            Exporter l’aperçu PNG
          </button>
        )}
      </div>
      <p>
        Apparence indicative, indépendante de la matière, de la masse et des calculs du projet. Les finitions sont à
        confirmer avec l’atelier.{!metalVisible ? ' Sélectionnez l’affichage Métal pour comparer les finitions.' : ''}
        {metalVisible && weathering
          ? ' Stades typiques en extérieur, avec alternance de pluie et de séchage ; la patine se forme mal sous abri, en humidité permanente ou en ambiance chlorurée (bord de mer, sels de déneigement).'
          : ''}
        {metalVisible && appearance.scene === 'garden'
          ? ' Ambiance illustrative : silhouette de 1,75 m et deux poteaux pour l’échelle ; cadre et fixations non représentés. Heure solaire vraie (midi : soleil au sud), sans relief ni obstacle alentour ; en été, l’heure légale a environ deux heures d’avance.'
          : ''}
      </p>
    </details>
  );
}
