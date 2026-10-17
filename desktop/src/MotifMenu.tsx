import { presets } from './motifLibrary';
import { TrialList } from './PrivacyTrials';

export function PresetList({ disabled, onPick }: { disabled: boolean; onPick: (id: string) => void }) {
  return (
    <ul>
      {presets.map((preset) => (
        <li key={preset.id}>
          <button type="button" disabled={disabled} onClick={() => onPick(preset.id)}>
            <strong>{preset.title}</strong>
            <span>{preset.summary}</span>
            <em>Preset</em>
          </button>
        </li>
      ))}
    </ul>
  );
}

export function MotifMenu({
  disabled,
  onPreset,
  onTrial,
  onAdd,
  onClose,
}: {
  disabled: boolean;
  onPreset: (id: string) => void;
  onTrial: (id: string) => void;
  onAdd: () => void;
  onClose: () => void;
}) {
  return (
    <div className="palette-backdrop" onMouseDown={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Motifs"
        className="palette trials-dialog"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <h2>Motifs</h2>
        <p>
          Un preset ouvre un projet tout prêt. Ajouter un motif prend votre fichier SVG, DXF ou image. Aucun calcul
          n’est lancé.
        </p>
        <button className="primary" type="button" disabled={disabled} onClick={onAdd}>
          Ajouter un motif…
        </button>
        <div className="trials">
          <h3>Presets par défaut</h3>
          <PresetList disabled={disabled} onPick={onPreset} />
        </div>
        <div className="trials">
          <h3>Brise-vue</h3>
          <TrialList disabled={disabled} onPick={onTrial} />
        </div>
        <button type="button" onClick={onClose}>
          Fermer
        </button>
      </div>
    </div>
  );
}
