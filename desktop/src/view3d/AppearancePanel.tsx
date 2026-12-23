import { useEffect, useState, type Dispatch, type SetStateAction } from 'react';
import {
  cortenExposures,
  exposes,
  familyLabel,
  familyPresets,
  materialFamilies,
  materialPreset,
  presetForGrade,
  type MaterialAppearance,
  type MaterialFamily,
} from '../materialAppearance';
import {
  backlitFacing,
  facings,
  HOURS,
  hourLabel,
  LATITUDES,
  months,
  sunPosition,
  sunState,
  type Facing,
  type SunSetting,
} from './sun';

type Props = {
  /** As shown: the project's material when it follows the project. */
  appearance: MaterialAppearance;
  /** Grade of the project, which proposes the material. */
  grade?: string | null;
  setAppearance: Dispatch<SetStateAction<MaterialAppearance>>;
  disabled: boolean;
  /** The metal is shown, rather than a field map: finishes can be compared. */
  metalVisible: boolean;
  /** The stage asked for is not on the plate yet. */
  composing?: boolean;
  /** Present for a geometry view, where the preview can be exported. */
  onCapture?: () => void;
  /** Sun of the garden scene; its controls show in that scene only. */
  sun?: SunSetting;
  setSun?: Dispatch<SetStateAction<SunSetting>>;
};

/** The year an evolution plays: from delivery to the stage called one year. */
const YEAR = cortenExposures.findIndex((stage) => stage.id === '1y');
/** Time each stage stays on screen, counted from when the plate shows it. */
const STAGE_MS = 1300;

/** Indicative material, finish, grain and ambience. The project's grade proposes the material; none of this reaches
 * the mass or the calculations. */
export function AppearancePanel({
  appearance,
  grade,
  setAppearance,
  disabled,
  metalVisible,
  composing = false,
  onCapture,
  sun,
  setSun,
}: Props) {
  const garden = metalVisible && appearance.scene === 'garden',
    position = sun && sunPosition(sun);
  const preset = materialPreset(appearance.preset),
    finishes = familyPresets(preset.family),
    proposed = presetForGrade(grade),
    following = appearance.followProject && !!proposed,
    weathers = exposes(preset),
    exposed = preset.finish === 'zinc' ? 'Exposition du zinc' : 'Exposition du Corten',
    stage = Math.max(
      0,
      cortenExposures.findIndex((s) => s.id === appearance.exposure),
    );
  const playable = weathers && metalVisible && !disabled,
    [playing, setPlaying] = useState(false);
  useEffect(() => {
    if (!playing) return;
    if (!playable || stage >= YEAR) return setPlaying(false);
    if (composing) return;
    const timer = setTimeout(() => setAppearance((a) => ({ ...a, exposure: cortenExposures[stage + 1].id })), STAGE_MS);
    return () => clearTimeout(timer);
  }, [playing, playable, composing, stage, setAppearance]);
  return (
    <details className="material-appearance">
      <summary>Apparence du matériau</summary>
      <div className="material-appearance-controls">
        <label>
          Matière de l’aperçu
          <select
            aria-label="Matière de l’aperçu"
            disabled={disabled || !metalVisible}
            value={following ? 'project' : preset.family}
            onChange={(e) => {
              const family = e.target.value;
              setAppearance((a) =>
                family === 'project'
                  ? { ...a, followProject: true }
                  : { ...a, followProject: false, preset: familyPresets(family as MaterialFamily)[0].id },
              );
            }}
          >
            {proposed && (
              <option value="project">
                Selon le projet : {familyLabel(materialPreset(proposed).family)} ({grade})
              </option>
            )}
            {materialFamilies.map((f) => (
              <option key={f.id} value={f.id}>
                {f.label}
              </option>
            ))}
          </select>
        </label>
        {finishes.length > 1 && (
          <label>
            Finition de l’aperçu
            <select
              aria-label="Finition de l’aperçu"
              disabled={disabled || !metalVisible}
              value={preset.id}
              onChange={(e) => setAppearance((a) => ({ ...a, followProject: false, preset: e.target.value }))}
            >
              {finishes.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.label}
                </option>
              ))}
            </select>
          </label>
        )}
        {weathers && (
          <label className="material-exposure">
            <span>
              {exposed} : <output htmlFor="corten-exposure">{cortenExposures[stage].label}</output>
            </span>
            <input
              id="corten-exposure"
              type="range"
              min={0}
              max={cortenExposures.length - 1}
              step={1}
              value={stage}
              aria-label={exposed}
              aria-valuetext={cortenExposures[stage].label}
              disabled={disabled || !metalVisible}
              onChange={(e) => {
                setPlaying(false);
                setAppearance((a) => ({ ...a, exposure: cortenExposures[Number(e.target.value)].id }));
              }}
            />
          </label>
        )}
        {weathers && (
          <button
            type="button"
            disabled={!playable}
            aria-pressed={playing}
            onClick={() => {
              if (!playing) setAppearance((a) => ({ ...a, exposure: cortenExposures[0].id }));
              setPlaying(!playing);
            }}
          >
            {playing ? 'Arrêter l’évolution' : 'Voir un an d’évolution'}
          </button>
        )}
        <label>
          Sens du grain
          <select
            aria-label="Sens du grain"
            value={appearance.grain}
            disabled={disabled || !metalVisible || preset.finish !== 'brushed'}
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
            <option value="studio">Studio neutre</option>
            <option value="raking">Studio, lumière rasante</option>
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
        )}
        {onCapture && (
          <button type="button" disabled={disabled} onClick={onCapture}>
            Exporter l’aperçu PNG
          </button>
        )}
      </div>
      <p>
        Aspect indicatif : il ne change ni la nuance, ni la masse, ni le DXF, ni les calculs du projet. Le grain est à
        l’échelle réelle, quels que soient le format et le zoom. Les finitions sont à confirmer avec l’atelier.
        {!metalVisible ? ' Sélectionnez l’affichage Métal pour comparer les finitions.' : ''}
        {metalVisible && preset.finish === 'weathering'
          ? ' Stades typiques en extérieur, avec alternance de pluie et de séchage ; la patine se forme mal sous abri, en humidité permanente ou en ambiance chlorurée (bord de mer, sels de déneigement).'
          : ''}
        {metalVisible && preset.finish === 'zinc'
          ? ' Stades typiques en extérieur : les fleurs de zinc se ternissent en un gris mat, à un rythme qui dépend de l’ambiance.'
          : ''}
        {metalVisible && appearance.scene === 'garden'
          ? ' Ambiance illustrative : silhouette de 1,75 m et deux poteaux pour l’échelle ; cadre et fixations non représentés. Heure solaire vraie (midi : soleil au sud), sans relief ni obstacle alentour ; en été, l’heure légale a environ deux heures d’avance.'
          : ''}
      </p>
    </details>
  );
}
