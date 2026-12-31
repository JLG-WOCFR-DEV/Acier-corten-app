import { useEffect, useRef, useState } from 'react';
import { ActionIcon, IconButton } from './ActionIcon';
import { cuttingFindingTitle } from './cuttingFindings';
import { millimetres, reviewGroups, type ReviewGroup } from './cuttingReviewGroups';
import { findingMessage } from './journeyMessages';
import type { CuttingReviewData } from './services/contracts/cuttingReview';
import type { Data } from './workbench/types';

const identity = (review: CuttingReviewData) =>
  `${review.journal_id}:${review.epoch}:${review.context?.context_sha256}`;

type Item = CuttingReviewData['items'][number];
type RowProps = {
  locked: boolean;
  frozen: boolean;
  examine: (items: readonly Item[], examined: boolean) => void;
  locate?: (item: Item) => void;
};

type Point = { label: string; note: string };

function ReviewRow({ item, point, locked, frozen, examine, locate }: RowProps & { item: Item; point?: Point }) {
  return (
    <div className="cutting-review-item">
      <label>
        <input
          type="checkbox"
          checked={item.examined}
          disabled={locked || frozen}
          onChange={(event) => examine([item], event.target.checked)}
        />
        <span>
          {point?.label ?? (item.finding ? cuttingFindingTitle(item.finding.code) : 'Contours du panneau examinés')}
          {point?.note && <small>{point.note}</small>}
          {item.finding && !point && <small>{findingMessage(item.finding.code).explanation}</small>}
        </span>
      </label>
      {locate && (
        <button
          type="button"
          aria-label={point ? `Voir : ${point.label}` : undefined}
          disabled={locked}
          onClick={() => locate(item)}
        >
          <ActionIcon name="frame" /> Voir
        </button>
      )}
      {item.finding && !point && (
        <details>
          <summary>Détails</summary>
          <p>{item.finding.message}</p>
        </details>
      )}
    </div>
  );
}

/** Findings of one kind read together: one answer for all, each point still reachable and answered on its own. */
function ReviewGroupRow({ group, ...row }: RowProps & { group: ReviewGroup }) {
  const { points, examined } = group;
  const items = points.map(({ item }) => item);
  const { locked, frozen, examine, locate } = row;
  const partial = examined > 0 && examined < items.length;
  const first = points[0].width === null ? 'Voir le premier' : 'Voir le plus étroit';
  const messages = new Set(items.map((item) => item.finding!.message));
  return (
    <div className="cutting-review-item">
      <label>
        <input
          type="checkbox"
          ref={(element) => {
            if (element) element.indeterminate = partial;
          }}
          checked={examined === items.length}
          disabled={locked || frozen}
          onChange={() => {
            const wanted = examined < items.length;
            examine(
              items.filter((item) => item.examined !== wanted),
              wanted,
            );
          }}
        />
        <span>
          {cuttingFindingTitle(group.code)} · {items.length} points
          <small>{findingMessage(group.code).explanation}</small>
          {group.reach && <small>Mesures : {group.reach}.</small>}
          {partial && (
            <small>
              {examined} examiné{examined > 1 ? 's' : ''} sur {items.length}
            </small>
          )}
        </span>
      </label>
      {locate && (
        <button
          type="button"
          aria-label={`${first} : ${cuttingFindingTitle(group.code)}`}
          disabled={locked}
          onClick={() => locate(items[0])}
        >
          <ActionIcon name="frame" /> {first}
        </button>
      )}
      <details>
        <summary>Examiner un par un</summary>
        {messages.size === 1 && <p>{[...messages][0]}</p>}
        {points.map(({ item, number, width }) => (
          <ReviewRow
            key={item.id}
            item={item}
            point={{
              label: `N° ${number}${width === null ? '' : ` · ${millimetres(width)}`}`,
              note: messages.size > 1 ? item.finding!.message : '',
            }}
            {...row}
          />
        ))}
      </details>
    </div>
  );
}

export default function CuttingReviewDialog({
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
  const row: RowProps = {
    locked: locked || changed,
    frozen: review.status === 'accepted' || review.status === 'invalid',
    examine: (items, examined) => {
      void send('examine_cutting_item', { item_ids: items.map((item) => item.id), examined });
    },
    locate: onLocate
      ? (item) => {
          onLocate(item.panel, item.finding);
          onClose();
        }
      : undefined,
  };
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
              .filter((item) => item.panel === panel && !item.finding)
              .map((item) => (
                <ReviewRow key={item.id} item={item} {...row} />
              ))}
            {reviewGroups(review.items, panel).map((group) =>
              group.points.length > 1 ? (
                <ReviewGroupRow key={group.key} group={group} {...row} />
              ) : (
                <ReviewRow key={group.key} item={group.points[0].item} {...row} />
              ),
            )}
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
