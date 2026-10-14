import { useEffect, useRef, useState } from 'react';
import { ActionIcon, IconButton } from './ActionIcon';
import type { DossierReviewData } from './services/contracts/dossierReview';
import type { Data } from './workbench/types';
import './cuttingReview.css';
import './dossierReview.css';
import { ReviewPeople, ReviewControls } from './ReviewPeople';
import { ReviewStateNotice } from './ReviewStateNotice';

export type DossierItem = DossierReviewData['items'][number];
const identity = (review: DossierReviewData) =>
  `${review.journal_id}:${review.epoch}:${review.context?.context_sha256}`;
const states = {
  complete: 'Prêt',
  missing: 'À compléter',
  stale: 'À actualiser',
  warning: 'À confirmer',
  not_required: 'Facultatif',
  invalid: 'À corriger',
};

export function DossierChecklist({
  review,
  disabled,
  onLocate,
}: {
  review: DossierReviewData;
  disabled: boolean;
  onLocate: (item: DossierItem) => void;
}) {
  return (
    <ul className="dossier-checklist" aria-label="Checklist du dossier">
      {review.items.map((item) => (
        <li key={item.id} data-state={item.state}>
          <ActionIcon name={item.blocking ? 'tools' : item.state === 'complete' ? 'check' : 'measure'} />
          <span>
            <strong>{item.label}</strong>
            <small>{item.message}</small>
          </span>
          <span className={'badge ' + (item.blocking || item.state === 'warning' ? 'warning' : 'neutral')}>
            {states[item.state]}
          </span>
          {item.action && (
            <button type="button" disabled={disabled} onClick={() => onLocate(item)}>
              <ActionIcon name="next" /> {item.blocking ? 'Compléter' : 'Voir'}
              <span className="sr-only"> — {item.label}</span>
            </button>
          )}
        </li>
      ))}
    </ul>
  );
}

function ReviewDialog({
  data,
  review,
  busy,
  unsaved,
  perform,
  onLocate,
  onClose,
}: {
  data: Data;
  review: DossierReviewData;
  busy: boolean;
  unsaved: boolean;
  perform: (request: Data) => Promise<Data | undefined>;
  onLocate: (item: DossierItem) => void;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [captured] = useState(() => ({
    path: data.path,
    identity: identity(review),
    person: data.review_people?.etag,
  }));
  const [pending, setPending] = useState(false),
    [issue, setIssue] = useState('');
  const changed =
    data.path !== captured.path ||
    identity(review) !== captured.identity ||
    captured.person !== data.review_people?.etag ||
    unsaved;
  const locked = busy || pending;
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null;
    const element = dialog.current;
    element?.showModal();
    return () => {
      element?.close();
      requestAnimationFrame(() => {
        if (opener?.isConnected) opener.focus();
      });
    };
  }, []);
  async function send(operation: string, fields: Data = {}) {
    if (locked || changed || !review.context || !review.journal_id || review.epoch === null) return;
    setPending(true);
    setIssue('');
    try {
      const result = await perform({
        operation,
        path: captured.path,
        journal_id: review.journal_id,
        review_context_sha256: review.context.context_sha256,
        review_epoch: review.epoch,
        ...(operation === 'accept_dossier_review' && captured.person
          ? { expected_identity_sha256: captured.person }
          : {}),
        ...fields,
      });
      if (!result) setIssue('Revue non enregistrée. Rouvrez le dossier pour vérifier son état.');
    } catch {
      setIssue('Revue non enregistrée. Rouvrez le dossier pour vérifier son état.');
    } finally {
      setPending(false);
    }
  }
  return (
    <dialog
      ref={dialog}
      className="cutting-review-dialog dossier-review-dialog"
      aria-labelledby="dossier-review-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!locked) onClose();
      }}
    >
      <header>
        <h2 id="dossier-review-title">Revoir le dossier</h2>
        <IconButton icon="close" label="Fermer la revue du dossier" disabled={locked} onClick={onClose} />
      </header>
      {changed && <p role="alert">Le projet ou l’identité choisie a changé. Fermez puis rouvrez la revue.</p>}
      {issue && <p role="alert">{issue}</p>}
      {review.reason && <p role="status">{review.reason}</p>}
      <div className="cutting-review-panels">
        {review.items.map((item) => (
          <div className="cutting-review-item" key={item.id}>
            <label>
              {item.requires_examination && (
                <input
                  type="checkbox"
                  checked={item.examined}
                  disabled={locked || changed || review.status === 'accepted' || review.status === 'invalid'}
                  onChange={(event) =>
                    void send('examine_dossier_item', { item_id: item.id, examined: event.target.checked })
                  }
                />
              )}
              <span>
                {item.label}
                <small>{item.message}</small>
              </span>
            </label>
            <span className={'badge ' + (item.blocking || item.state === 'warning' ? 'warning' : 'neutral')}>
              {states[item.state]}
            </span>
            {item.action && (
              <button
                type="button"
                disabled={locked || changed}
                onClick={() => {
                  onClose();
                  onLocate(item);
                }}
              >
                <ActionIcon name="next" /> {item.blocking ? 'Compléter' : 'Voir'}
                <span className="sr-only"> — {item.label}</span>
              </button>
            )}
          </div>
        ))}
      </div>
      <footer>
        <span role="status">
          {review.status === 'accepted'
            ? 'Dossier revu'
            : `${review.remaining} point${review.remaining > 1 ? 's' : ''} à examiner`}
        </span>
        <button
          type="button"
          className="primary"
          disabled={locked || changed || !review.can_accept}
          onClick={() => void send('accept_dossier_review')}
        >
          <ActionIcon name="check" /> Confirmer ma revue
        </button>
      </footer>
      <details className="scope-note">
        <summary>Portée de la revue</summary>
        <p>Revue locale pour le devis. La fabrication reste à confirmer avec l’atelier.</p>
      </details>
    </dialog>
  );
}

export default function DossierReview({
  data,
  native,
  busy,
  unsaved,
  perform,
  onLocate,
}: {
  data: Data;
  native: boolean;
  busy: boolean;
  unsaved: boolean;
  perform: (request: Data) => Promise<Data | undefined>;
  onLocate: (item: DossierItem) => void;
}) {
  const [open, setOpen] = useState(false);
  const review = data.dossier_review as DossierReviewData | undefined;
  if (!review) return null;
  return (
    <section aria-label="Revue du dossier">
      <ReviewPeople
        key={`people:${data.path}`}
        data={data}
        native={native}
        busy={busy}
        unsaved={unsaved}
        perform={perform}
        policy
      />
      <DossierChecklist review={review} disabled={!native || busy} onLocate={onLocate} />
      <button type="button" disabled={!native || busy || unsaved || !review.context} onClick={() => setOpen(true)}>
        <ActionIcon name="check" /> Revoir le dossier
      </button>
      {review.status === 'accepted' && !unsaved && <span className="badge good">Dossier revu</span>}
      {unsaved && <p role="status">Enregistrez vos saisies avant la revue.</p>}
      <ReviewStateNotice review={review} />
      <ReviewControls
        key={`controls:${data.path}`}
        scope="dossier"
        data={data}
        native={native}
        busy={busy}
        unsaved={unsaved}
        perform={perform}
      />
      {open && (
        <ReviewDialog
          data={data}
          review={review}
          busy={busy}
          unsaved={unsaved}
          perform={perform}
          onLocate={onLocate}
          onClose={() => setOpen(false)}
        />
      )}
    </section>
  );
}
