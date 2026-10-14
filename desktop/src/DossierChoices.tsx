import { useEffect, useState } from 'react';
import { ActionIcon } from './ActionIcon';
import type { DossierChoicesData } from './services/contracts/dossierReview';
import type { Data } from './workbench/types';
type ChoicesDraft = {
  schema_version: 1;
  kind: 'DossierReviewChoices';
  panel_count: number;
  pieces: { panel: number; bending_required: boolean; selected_report_id: string | null }[];
};

export default function DossierChoices({
  data,
  busy,
  unsaved,
  native,
  perform,
  onDraftChange,
}: {
  data: Data;
  busy: boolean;
  unsaved: boolean;
  native: boolean;
  perform: (request: Data) => Promise<Data | undefined>;
  onDraftChange: (dirty: boolean) => void;
}) {
  const state = data.dossier_choices as DossierChoicesData;
  const count = data.project.settings.panels;
  const [choices, setChoices] = useState<ChoicesDraft>(() =>
    state.state !== 'stale'
      ? {
          ...state.choices,
          pieces: state.choices.pieces.map((piece) => ({ ...piece })),
        }
      : {
          ...state.choices,
          panel_count: count,
          pieces: Array.from({ length: count }, (_, i) => ({
            panel: i + 1,
            bending_required: false,
            selected_report_id: null,
          })),
        },
  );
  const [base, setBase] = useState(state.etag);
  const [pending, setPending] = useState(false);
  const [issue, setIssue] = useState('');
  const conflicted = base !== state.etag || choices.panel_count !== count;
  const dirty = conflicted || state.state !== 'current' || JSON.stringify(choices) !== JSON.stringify(state.choices);
  useEffect(() => {
    onDraftChange(dirty);
  }, [dirty, onDraftChange]);
  const locked = !native || busy || pending || unsaved || conflicted;
  const edit = (panel: number, fields: Data) =>
    setChoices((current) => ({
      ...current,
      pieces: current.pieces.map((p) => (p.panel === panel ? { ...p, ...fields } : p)),
    }));
  async function save() {
    if (locked) return;
    setPending(true);
    setIssue('');
    try {
      const result = await perform({
        operation: 'save_dossier_choices',
        path: data.path,
        expected_choices_sha256: base,
        choices,
      });
      if (result?.dossier_choices) setBase(result.dossier_choices.etag);
      else setIssue('Choix non enregistrés. Votre saisie reste affichée.');
    } catch {
      setIssue('Choix non enregistrés. Votre saisie reste affichée.');
    } finally {
      setPending(false);
    }
  }
  return (
    <section id="dossier-choices" className="dossier-choices" aria-labelledby="dossier-choices-title">
      <h2 id="dossier-choices-title">Plis et rapports</h2>
      {choices.pieces.map((piece) => (
        <fieldset key={piece.panel} disabled={locked}>
          <legend>Panneau {piece.panel}</legend>
          <label className="dossier-fold-choice">
            <input
              type="checkbox"
              checked={piece.bending_required}
              onChange={(event) => edit(piece.panel, { bending_required: event.target.checked })}
            />{' '}
            Prévoir un pli
          </label>
          <label className="field">
            <span>Rapport mécanique</span>
            <select
              value={piece.selected_report_id ?? ''}
              onChange={(event) => edit(piece.panel, { selected_report_id: event.target.value || null })}
            >
              <option value="">Aucun — facultatif</option>
              {(data.runs ?? [])
                .filter((run: Data) => run.panel === piece.panel)
                .map((run: Data, index: number) => (
                  <option key={run.id} value={run.id}>
                    {run.study ? 'Étude' : 'Calcul'} {index + 1} · {run.created_utc.slice(0, 10)}
                    {run.current ? '' : ' · ancien'}
                    {run.execution_status !== 'completed' ? ' · incomplet' : ''}
                  </option>
                ))}
            </select>
          </label>
        </fieldset>
      ))}
      {conflicted && (
        <p role="alert">Le dossier a changé. Votre saisie reste affichée ; rechargez avant d’enregistrer.</p>
      )}
      {dirty && !conflicted && <p role="status">Choix à enregistrer avant la revue.</p>}
      <button type="button" disabled={locked || !dirty} onClick={() => void save()}>
        <ActionIcon name="save" /> Enregistrer les choix
      </button>
      {issue && <p role="alert">{issue}</p>}
    </section>
  );
}
