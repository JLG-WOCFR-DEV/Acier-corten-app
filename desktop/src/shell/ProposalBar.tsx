import { cuttingFindingTitle } from '../cuttingFindings';
import type { Workbench } from './workbench';

/** Where the plate differs from the project: what is shown, with Appliquer and Abandonner whatever pane is open. */
export function ProposalBar({ workbench }: { workbench: Workbench }) {
  const {
    data,
    native,
    busy,
    perform,
    model,
    mode,
    proposal,
    setProposal,
    showProposal,
    setLivePreview,
    setFinding,
    protectedZones,
  } = workbench;
  if (mode !== 'geometry') return null;
  if (model.differences?.purpose === 'screening_not_verified')
    return (
      <div className="proposal-bar" role="status">
        <strong>Calcul en cours</strong>
        <span>Piste provisoire, pas encore vérifiée. Elle ne peut pas être appliquée.</span>
      </div>
    );
  if (!proposal) return null;
  const repair = proposal.finding_repair;
  return (
    <section className="proposal-bar" aria-label="Proposition à décider" tabIndex={-1}>
      <p role="status">
        <strong>Proposition non appliquée</strong>
        <span>
          {repair
            ? `${cuttingFindingTitle(repair.code)} · ${repair.lifted ? 'constat levé' : 'constat réduit, pas encore levé'}`
            : !model.proposalCurrent
              ? 'Les réglages ont changé : préparez-la de nouveau.'
              : showProposal
                ? 'Le dessin la montre.'
                : 'Le dessin montre le motif actuel.'}
        </span>
      </p>
      <button
        disabled={busy}
        onClick={() => {
          setProposal(null);
          setLivePreview(null);
          setFinding(null);
        }}
      >
        Abandonner la proposition
      </button>
      <button
        className="primary"
        disabled={!native || busy || !model.usable || !model.proposalCurrent}
        onClick={() =>
          perform({
            operation: 'apply_correction',
            path: data.path,
            proposal: proposal.id,
            ...(protectedZones.length ? { preserved_zones: protectedZones } : {}),
          })
        }
      >
        Appliquer et réanalyser
      </button>
    </section>
  );
}
