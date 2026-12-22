import { useEffect, useRef, useState } from 'react';
import { ActionIcon, IconButton } from './ActionIcon';
import { cuttingFindingTitle } from './cuttingFindings';
import { findingMessage } from './journeyMessages';
import type { CuttingReviewData } from './services/contracts/cuttingReview';
import type { Data } from './workbench/types';
import './cuttingReview.css';
import { ReviewPeople, ReviewControls } from './ReviewPeople';
import { ReviewStateNotice } from './ReviewStateNotice';

const identity = (review: CuttingReviewData) =>
  `${review.journal_id}:${review.epoch}:${review.context?.context_sha256}`;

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
  review: CuttingReviewData;
  busy: boolean;
  unsaved: boolean;
  perform: (request: Data) => Promise<Data | undefined>;
  onLocate?: (panel: number, finding: Data | null) => void;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [captured] = useState(() => ({
    path: data.path,
    identity: identity(review),
    person: data.review_people?.etag,
  }));
  const [pending, setPending] = useState(false);
  const [issue, setIssue] = useState('');
  const changed =
    captured.path !== data.path ||
    captured.identity !== identity(review) ||
    captured.person !== data.review_people?.etag ||
    unsaved;
  const locked = busy || pending;
  useEffect(() => {
    const element = dialog.current;
    const opener = document.activeElement as HTMLElement | null;
    element?.showModal();
    return () => {
      element?.close();
      requestAnimationFrame(() => {
        if (opener?.isConnected) opener.focus();
      });
    };
  }, []);
  const send = async (operation: string, fields: Data = {}) => {
    if (locked || changed || !review.context || review.epoch === null || !review.journal_id) return;
    setPending(true);
    setIssue('');
    try {
      const result = await perform({
        operation,
        path: captured.path,
        review_context_sha256: review.context.context_sha256,
        review_epoch: review.epoch,
        journal_id: review.journal_id,
        ...(operation === 'accept_cutting_review' && captured.person
          ? { expected_identity_sha256: captured.person }
          : {}),
        ...fields,
      });
      if (!result) setIssue('La revue n’a pas été enregistrée. Vérifiez le projet avant de réessayer.');
    } catch {
      setIssue('La revue n’a pas été enregistrée. Rouvrez le projet pour vérifier son état.');
    } finally {
      setPending(false);
    }
  };
  const panels = [...new Set(review.items.map((item) => item.panel))];
  return (
    <dialog
      ref={dialog}
      className="cutting-review-dialog"
      aria-labelledby="cutting-review-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!locked) onClose();
      }}
    >
      <header>
        <h2 id="cutting-review-title">Revoir la découpe</h2>
        <IconButton icon="close" label="Fermer la revue" disabled={locked} onClick={onClose} />
      </header>
      {changed && <p role="alert">Le projet ou l’identité choisie a changé. Fermez puis rouvrez la revue.</p>}
      {issue && <p role="alert">{issue}</p>}
      {review.reason && <p role="status">{review.reason}</p>}
      <div className="cutting-review-panels">
        {panels.map((panel) => (
          <section key={panel} aria-labelledby={`review-panel-${panel}`}>
            <h3 id={`review-panel-${panel}`}>Panneau {panel}</h3>
            {review.items
              .filter((item) => item.panel === panel)
              .map((item) => (
                <div key={item.id} className="cutting-review-item">
                  <label>
                    <input
                      type="checkbox"
                      checked={item.examined}
                      disabled={locked || changed || review.status === 'accepted' || review.status === 'invalid'}
                      onChange={(event) => {
                        void send('examine_cutting_item', { item_id: item.id, examined: event.target.checked });
                      }}
                    />
                    <span>
                      {item.kind === 'panel' ? 'Contours du panneau examinés' : cuttingFindingTitle(item.finding!.code)}
                      {item.finding && <small>{findingMessage(item.finding.code).explanation}</small>}
                    </span>
                  </label>
                  {onLocate && (
                    <button
                      type="button"
                      disabled={locked || changed}
                      onClick={() => {
                        onLocate(panel, item.finding);
                        onClose();
                      }}
                    >
                      <ActionIcon name="frame" /> Voir
                    </button>
                  )}
                  {item.finding && (
                    <details>
                      <summary>Détails</summary>
                      <p>{item.finding.message}</p>
                    </details>
                  )}
                </div>
              ))}
          </section>
        ))}
      </div>
      <footer>
        <span role="status">
          {review.status === 'accepted'
            ? 'Découpe revue'
            : `${review.remaining} point${review.remaining > 1 ? 's' : ''} à examiner`}
        </span>
        <button
          type="button"
          className="primary"
          disabled={locked || changed || !review.can_accept}
          onClick={() => {
            void send('accept_cutting_review');
          }}
        >
          <ActionIcon name="check" /> Valider la découpe
        </button>
      </footer>
      <details className="scope-note">
        <summary>Portée de la validation</summary>
        <p>
          Cette revue concerne le dessin de découpe. Le dossier atelier et sa transmission restent à valider séparément.
        </p>
      </details>
    </dialog>
  );
}

export default function CuttingReview({
  data,
  busy,
  unsaved,
  disabled,
  native,
  perform,
  onLocate,
}: {
  data: Data;
  busy: boolean;
  unsaved: boolean;
  disabled?: boolean;
  native: boolean;
  perform: (request: Data) => Promise<Data | undefined>;
  onLocate?: (panel: number, finding: Data | null) => void;
}) {
  const [open, setOpen] = useState(false);
  const review = data.cutting_review as CuttingReviewData | undefined;
  if (!review) return null;
  return (
    <section className="cutting-review-entry" aria-label="Revue de découpe">
      <ReviewPeople
        key={`people:${data.path}`}
        data={data}
        native={native}
        busy={busy}
        unsaved={unsaved}
        perform={perform}
      />
      <button
        type="button"
        className="full"
        disabled={!native || busy || unsaved || disabled || !review.context}
        onClick={() => setOpen(true)}
      >
        <ActionIcon name="check" /> Revoir la découpe
      </button>
      {review.status === 'accepted' && !unsaved && <span className="badge good">Découpe revue</span>}
      {review.status === 'stale' && <span className="helper">Découpe à revoir</span>}
      <ReviewStateNotice review={review} />
      <ReviewControls
        key={`controls:${data.path}`}
        scope="cutting"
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
