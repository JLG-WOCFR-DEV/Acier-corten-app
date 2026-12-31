import { lazy, Suspense, useState } from 'react';
import { ActionIcon } from './ActionIcon';
import type { CuttingReviewData } from './services/contracts/cuttingReview';
import type { Data } from './workbench/types';
import './cuttingReview.css';
import { ReviewPeople, ReviewControls } from './ReviewPeople';
import { ReviewStateNotice } from './ReviewStateNotice';

const CuttingReviewDialog = lazy(() => import('./CuttingReviewDialog'));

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
        <Suspense fallback={null}>
          <CuttingReviewDialog
            data={data}
            review={review}
            busy={busy}
            unsaved={unsaved}
            perform={perform}
            onLocate={onLocate}
            onClose={() => setOpen(false)}
          />
        </Suspense>
      )}
    </section>
  );
}
