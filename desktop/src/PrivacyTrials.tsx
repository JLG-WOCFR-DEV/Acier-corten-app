import { trials } from './motifLibrary';
import { trialBadge } from './privacyTrialsModel';

export function TrialList({ disabled, onPick }: { disabled: boolean; onPick: (id: string) => void }) {
  return (
    <ul>
      {trials.map((trial) => (
        <li key={trial.id}>
          <button type="button" disabled={disabled} onClick={() => onPick(trial.id)}>
            <strong>{trial.title}</strong>
            <span>{trial.summary}</span>
            <em>
              {trialBadge(trial.expectedGeometry)} · {trial.lookFor}
            </em>
          </button>
        </li>
      ))}
    </ul>
  );
}

export function TrialDialog({
  disabled,
  onPick,
  onClose,
}: {
  disabled: boolean;
  onPick: (id: string) => void;
  onClose: () => void;
}) {
  return (
    <div className="palette-backdrop" onMouseDown={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Brise-vue d’essai"
        className="palette trials-dialog"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <h2>Essayer un brise-vue</h2>
        <p>
          Motifs originaux, du plus simple au plus découpé. Ce choix crée un projet et ne lance aucun calcul. Analyser
          dit si la découpe tient. Le calcul, ensuite, montre où la plaque fléchit.
        </p>
        <div className="trials">
          <TrialList disabled={disabled} onPick={onPick} />
        </div>
        <button type="button" onClick={onClose}>
          Fermer
        </button>
      </div>
    </div>
  );
}
