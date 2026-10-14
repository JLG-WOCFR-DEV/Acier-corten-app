import type { CuttingReviewData } from './services/contracts/cuttingReview';
import type { DossierReviewData } from './services/contracts/dossierReview';

export function ReviewStateNotice({ review }: { review: CuttingReviewData | DossierReviewData }) {
  if (!['blocked', 'invalid'].includes(review.status)) return null;
  const journal = review.diagnostics?.journal;
  const message =
    journal?.state === 'busy'
      ? 'Action en cours. Actualisez après sa fin.'
      : journal && journal.state !== 'current'
        ? 'Enregistrement à reprendre.'
        : review.status === 'invalid'
          ? 'Historique de revue à vérifier.'
          : review.context
            ? 'Complétez les points manquants avant la revue.'
            : 'Fichiers du projet à vérifier.';
  return (
    <div className="review-state-notice">
      <p role="status">{message}</p>
      <details>
        <summary>Détails de la revue</summary>
        {review.reason && <p>{review.reason}</p>}
        {journal && journal.head_sha256 !== null && (
          <p>
            Publication n° {journal.sequence}. {review.epoch !== null && <>Version de revue : {review.epoch}.</>}
          </p>
        )}
      </details>
    </div>
  );
}
