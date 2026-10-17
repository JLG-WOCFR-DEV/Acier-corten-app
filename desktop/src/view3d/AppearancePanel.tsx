import type { Dispatch, SetStateAction } from 'react';
import { materialPreset, materialPresets, type MaterialAppearance } from '../materialAppearance';

type Props = {
  appearance: MaterialAppearance;
  setAppearance: Dispatch<SetStateAction<MaterialAppearance>>;
  disabled: boolean;
  /** The metal is shown, rather than a field map: finishes can be compared. */
  metalVisible: boolean;
  /** Present for a geometry view, where the preview can be exported. */
  onCapture?: () => void;
};

/** Indicative finish, brushing direction and ambience; independent of the project's material and calculations. */
export function AppearancePanel({ appearance, setAppearance, disabled, metalVisible, onCapture }: Props) {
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
        {onCapture && (
          <button type="button" disabled={disabled} onClick={onCapture}>
            Exporter l’aperçu PNG
          </button>
        )}
      </div>
      <p>
        Apparence indicative, indépendante de la matière, de la masse et des calculs du projet. Les finitions sont à
        confirmer avec l’atelier.{!metalVisible ? ' Sélectionnez l’affichage Métal pour comparer les finitions.' : ''}
        {metalVisible && appearance.scene === 'garden'
          ? ' Ambiance illustrative ; cadre et fixations non représentés.'
          : ''}
      </p>
    </details>
  );
}
