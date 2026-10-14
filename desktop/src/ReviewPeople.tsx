import { useEffect, useRef, useState } from 'react';
import { ActionIcon } from './ActionIcon';
import type { ReviewPeopleData } from './services/contracts/reviewPeople';
import type { Data } from './workbench/types';
import './reviewPeople.css';

type Props = {
  data: Data;
  native: boolean;
  busy: boolean;
  unsaved: boolean;
  perform: (request: Data) => Promise<Data | undefined>;
};
export function ReviewPeople({ data, native, busy, unsaved, perform, policy = false }: Props & { policy?: boolean }) {
  const state = data.review_people as ReviewPeopleData | undefined;
  const active = state?.value.people.find((person) => person.id === state.value.active_id);
  const [base, setBase] = useState(state?.etag);
  const [name, setName] = useState(active?.name ?? '');
  const [newName, setNewName] = useState('');
  const [pending, setPending] = useState(false),
    [issue, setIssue] = useState('');
  if (!state) return null;
  const conflicted = base !== state.etag;
  const locked = !native || busy || unsaved || pending || conflicted;
  async function send(change: Data) {
    if (locked) return;
    setPending(true);
    setIssue('');
    try {
      const result = await perform({
        operation: 'update_review_people',
        path: data.path,
        expected_identity_sha256: base,
        change,
      });
      if (result?.review_people) {
        const next = result.review_people as ReviewPeopleData;
        setBase(next.etag);
        setName(next.value.people.find((p) => p.id === next.value.active_id)?.name ?? '');
        setNewName('');
      } else setIssue('Nom non enregistré. Votre saisie reste affichée.');
    } catch {
      setIssue('Nom non enregistré. Votre saisie reste affichée.');
    } finally {
      setPending(false);
    }
  }
  return (
    <details className="review-people" open={!active || undefined}>
      <summary>Identité et relecture{active ? ` · ${active.name}` : ''}</summary>
      {active && (
        <label className="field">
          <span>Je suis</span>
          <select
            value={state.value.active_id!}
            disabled={locked}
            onChange={(event) => void send({ action: 'select', id: event.target.value })}
          >
            {state.value.people.map((person) => (
              <option key={person.id} value={person.id}>
                {person.name}
              </option>
            ))}
          </select>
        </label>
      )}
      <label className="field">
        <span>{active ? 'Nom affiché' : 'Votre nom'}</span>
        <input maxLength={120} value={name} disabled={locked} onChange={(event) => setName(event.target.value)} />
      </label>
      <button
        type="button"
        disabled={locked || !name.trim() || (!!active && name.trim() === active.name)}
        onClick={() =>
          void send(
            active ? { action: 'rename', id: active.id, name: name.trim() } : { action: 'create', name: name.trim() },
          )
        }
      >
        <ActionIcon name="save" /> Enregistrer le nom
      </button>
      {active && (
        <details>
          <summary>Autre personne</summary>
          <label className="field">
            <span>Nom de la personne</span>
            <input
              maxLength={120}
              value={newName}
              disabled={locked}
              onChange={(event) => setNewName(event.target.value)}
            />
          </label>
          <button
            type="button"
            disabled={locked || !newName.trim() || state.value.people.length >= 32}
            onClick={() => void send({ action: 'create', name: newName.trim() })}
          >
            <ActionIcon name="create" /> Ajouter cette personne
          </button>
        </details>
      )}
      {policy && (
        <label className="review-policy">
          <input
            type="checkbox"
            checked={state.value.require_second_reviewer}
            disabled={locked}
            onChange={(event) => void send({ action: 'policy', required: event.target.checked })}
          />
          Demander une seconde relecture du dossier
        </label>
      )}
      {conflicted && (
        <p role="alert">Les noms ont changé. Votre saisie reste affichée ; rechargez avant d’enregistrer.</p>
      )}
      {issue && <p role="alert">{issue}</p>}
      <small>Identités locales déclarées. Renommer conserve l’identité.</small>
    </details>
  );
}

const date = (value: string) => {
  const d = new Date(value);
  return Number.isFinite(d.valueOf()) ? d.toLocaleString('fr-FR') : value;
};
export function ReviewControls({
  data,
  native,
  busy,
  unsaved,
  perform,
  scope,
}: Props & { scope: 'cutting' | 'dossier' }) {
  const review = data[scope + '_review'];
  const [pending, setPending] = useState(false),
    [issue, setIssue] = useState('');
  const [history, setHistory] = useState<{ value: Data; head: string } | null>(null);
  const [historyOpen, setHistoryOpen] = useState(false);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  if (!data.review_people || !review) return null;
  const locked = !native || busy || unsaved || pending;
  async function act(operation: string) {
    if (locked) return;
    setPending(true);
    setIssue('');
    try {
      const result = await perform({
        operation,
        path: data.path,
        scope,
        review_context_sha256: review.context.context_sha256,
        review_epoch: review.epoch,
        journal_id: review.journal_id,
        record_sha256: review.record_sha256,
        expected_identity_sha256: data.review_people.etag,
      });
      if (!result) setIssue('Action non enregistrée. Rouvrez la revue pour vérifier son état.');
    } catch {
      setIssue('Action non enregistrée. Rouvrez la revue pour vérifier son état.');
    } finally {
      setPending(false);
    }
  }
  async function loadHistory() {
    if (!native || busy || pending) return;
    setPending(true);
    setIssue('');
    const head = data.journal_context_sha256;
    try {
      const result = await perform({ operation: 'inspect_review_history', path: data.path, scope });
      if (alive.current && result?.scope === scope) setHistory({ value: result, head });
      else if (alive.current) setIssue('Historique non chargé.');
    } catch {
      if (alive.current) setIssue('Historique non chargé.');
    } finally {
      if (alive.current) setPending(false);
    }
  }
  return (
    <section
      className="review-controls"
      aria-label={scope === 'cutting' ? 'Auteurs de la découpe' : 'Auteurs du dossier'}
    >
      {review.author && (
        <small>
          {['accepted', 'awaiting_reviewer'].includes(review.status) ? 'Revu par' : 'Ancienne revue de'}{' '}
          {review.author.declared_name} · {date(review.author.created_utc)}
        </small>
      )}
      {review.second_review && (
        <small>
          {['accepted', 'awaiting_reviewer'].includes(review.status) ? 'Relu par' : 'Ancienne relecture de'}{' '}
          {review.second_review.declared_name} · {date(review.second_review.created_utc)}
        </small>
      )}
      {review.status === 'awaiting_reviewer' && <p role="status">Seconde relecture attendue.</p>}
      {review.status === 'revoked' && (
        <span className="badge warning" role="status">
          Revue retirée
        </span>
      )}
      <div className="review-controls-actions">
        {review.can_second_review && (
          <button type="button" disabled={locked} onClick={() => void act('second_review')}>
            <ActionIcon name="check" /> Confirmer ma relecture
          </button>
        )}
        {review.can_revoke && (
          <button type="button" disabled={locked} onClick={() => void act('revoke_review')}>
            <ActionIcon name="reset" /> Retirer la revue
          </button>
        )}
      </div>
      <details
        open={historyOpen}
        onToggle={(event) => {
          const open = event.currentTarget.open;
          setHistoryOpen(open);
          if (open && !history && !pending) void loadHistory();
        }}
      >
        <summary>Historique des revues</summary>
        {history?.head !== data.journal_context_sha256 && history && (
          <p role="status">Une modification est survenue depuis le chargement.</p>
        )}
        <button type="button" disabled={!native || busy || pending} onClick={() => void loadHistory()}>
          <ActionIcon name="reset" /> Actualiser l’historique
        </button>
        {history &&
          (history.value.records.length ? (
            <ol className="review-history">
              {history.value.records.map((record: Data, index: number) => (
                <li key={record.record_sha256}>
                  <strong>
                    Revue {index + 1} ·{' '}
                    {
                      {
                        current: 'Contexte courant',
                        historical: 'Ancien contexte',
                        revoked: 'Retirée',
                        invalid: 'À vérifier',
                      }[record.state as string]
                    }
                  </strong>
                  <span>
                    {record.author?.declared_name ?? 'Identité non déclarée'} ·{' '}
                    {date(record.author?.created_utc ?? record.decision.created_utc)}
                  </span>
                  {record.second_review && (
                    <span>
                      Relue par {record.second_review.declared_name} · {date(record.second_review.created_utc)}
                    </span>
                  )}
                  {record.revocation && (
                    <span>
                      Retirée par {record.revocation.declared_name} · {date(record.revocation.created_utc)}
                    </span>
                  )}
                  {!record.publication_verified && <small>Ancienne publication à vérifier.</small>}
                </li>
              ))}
            </ol>
          ) : (
            <p>Aucune décision enregistrée.</p>
          ))}
      </details>
      {issue && <p role="alert">{issue}</p>}
    </section>
  );
}
