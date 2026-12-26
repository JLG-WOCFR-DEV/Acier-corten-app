import { useEffect, useMemo, useState } from 'react';
import { ActionIcon } from './ActionIcon';
import { loadQuantity, quantityKey } from './dossierDraft';
import { preferencesStorage } from './services/preferencesStore';
import type { DossierInputData } from './services/contracts/dossierInputs';
import type { Data } from './workbench/types';

export default function DossierQuantities({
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
  perform: (payload: Data) => Promise<Data | undefined>;
  onDraftChange: (dirty: boolean, invalid: boolean) => void;
}) {
  const state = data.dossier_inputs as DossierInputData;
  const count = data.project.settings.panels as number;
  const saved = state.inputs.quantities?.values;
  const [values, setValues] = useState<number[]>(() =>
    state.quantity_state === 'current' && saved ? [...saved] : Array(count).fill(1),
  );
  const [base, setBase] = useState(state.etag),
    [pending, setPending] = useState(false),
    [issue, setIssue] = useState('');
  const local = useMemo(() => loadQuantity(data.path, preferencesStorage), [data.path]);
  const conflicted = state.etag !== base;
  const dirty = conflicted || state.quantity_state !== 'current' || JSON.stringify(values) !== JSON.stringify(saved);
  const valid = values.length === count && values.every((q) => Number.isInteger(q) && q >= 1 && q <= 10000);
  useEffect(() => {
    onDraftChange(dirty, !valid);
  }, [dirty, valid, onDraftChange]);
  const locked = busy || pending || unsaved || !native || conflicted;
  const localValid =
    local.raw !== null &&
    !local.unreadable &&
    Number.isInteger(local.value) &&
    local.value >= 1 &&
    local.value <= 10000;
  const save = async (chosen: number[], migrate = false) => {
    if (locked) return;
    setPending(true);
    setIssue('');
    try {
      if (migrate && preferencesStorage.getItem(quantityKey(data.path)) !== local.raw) {
        setIssue('La copie locale a changé. Rechargez le dossier ; les deux saisies restent conservées.');
        return;
      }
      const inputs = {
        ...structuredClone(state.inputs),
        quantities: { panel_count: count, values: chosen, unit: 'piece' },
      };
      const result = await perform({
        operation: 'save_dossier_inputs',
        path: data.path,
        expected_dossier_sha256: base,
        inputs,
        ...(migrate ? { local_copy: { kind: 'quantity', key: quantityKey(data.path), raw: local.raw } } : {}),
      });
      if (!result) setIssue('Quantités non enregistrées. Votre saisie reste affichée.');
      else {
        setValues([...chosen]);
        setBase(result.etag);
      }
    } catch {
      setIssue('Quantités non enregistrées. Votre saisie reste affichée.');
    } finally {
      setPending(false);
    }
  };
  return (
    <section id="dossier-quantities" className="dossier-quantities" aria-label="Quantités du projet">
      {values.map((value, index) => (
        <label className="field" key={index}>
          <span>Quantité — panneau {index + 1}</span>
          <input
            type="number"
            min={1}
            max={10000}
            step={1}
            value={Number.isFinite(value) ? value : ''}
            disabled={locked}
            onChange={(event) =>
              setValues((current) => current.map((q, i) => (i === index ? event.target.valueAsNumber : q)))
            }
          />
        </label>
      ))}
      {!valid && <p role="alert">Saisissez un entier de 1 à 10 000 par panneau.</p>}
      {conflicted && (
        <p role="alert">Le dossier a changé. Votre saisie reste affichée ; rechargez avant d’enregistrer.</p>
      )}
      {state.quantity_state === 'stale' && (
        <p role="status">Le nombre de panneaux a changé. Les anciennes quantités sont conservées.</p>
      )}
      {dirty && valid && !conflicted && <p role="status">Quantités à enregistrer avant l’export.</p>}
      <button type="button" disabled={locked || !valid} onClick={() => void save(values)}>
        <ActionIcon name="save" /> Enregistrer les quantités
      </button>
      {localValid && (
        <details>
          <summary>Ancienne copie locale</summary>
          <p>
            {local.value} pièce{local.value > 1 ? 's' : ''} par panneau. La copie locale sera conservée.
          </p>
          <button type="button" disabled={locked} onClick={() => void save(Array(count).fill(local.value), true)}>
            <ActionIcon name="copy" /> Reprendre cette quantité
          </button>
        </details>
      )}
      {local.issue && <p role="status">{local.issue}</p>}
      {issue && <p role="alert">{issue}</p>}
    </section>
  );
}
