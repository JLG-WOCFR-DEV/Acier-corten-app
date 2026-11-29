import type { ReactNode } from 'react';
import type { StabilityResult } from '../services/contracts/responses';
import { cuttingReviewSelection } from '../cuttingReviewSelection';
import { UNSAVED_MESSAGE } from '../sessionState';
import { GeometryParameters } from '../views/GeometryView';
import { MechanicsParameters } from '../views/MechanicsView';
import { ResultsParameters } from '../views/ResultsView';
import type { Workbench } from './workbench';

/** Left pane: the composition, mechanical case or calculated revision, with Enregistrer and Abandonner. */
export function ParametersPanel({
  workbench,
  issue,
  calculating = false,
  stability,
  launchStability,
}: {
  calculating?: boolean;
  stability?: StabilityResult;
  launchStability: () => void;
  workbench: Workbench;
  issue: ReactNode;
}) {
  const {
    data,
    config,
    native,
    busy,
    unsaved,
    unconfirmedProject,
    perform,
    model,
    actions,
    capabilities,
    mode,
    setMode,
    journeyStep,
    panel,
    setPanel,
    setView,
    setRunChoice,
    solver,
    setSolver,
    study,
    setStudy,
    correction,
    setCorrection,
    points,
    setPoints,
    contourTolerance,
    setContourTolerance,
    proposal,
    setProposal,
    showProposal,
    setShowProposal,
    livePreview,
    setLivePreview,
    showDifferences,
    setShowDifferences,
    correctionsOpen,
    setCorrectionsOpen,
    setFinding,
    setFindingSelection,
    edit,
    mechanical,
    nested,
  } = workbench;
  const { settings, mechanics, sceneRun, panelRuns, summary, latest, results, chosen, usable, exportState } = model;
  return (
    <aside className="parameters" data-form="f06" inert={busy || undefined}>
      <div className="section-heading">
        <span>
          {mode === 'mechanics' ? 'LE CAS MÉCANIQUE' : mode === 'results' ? 'RÉVISION CALCULÉE' : 'VOTRE COMPOSITION'}
        </span>
        <span>{mode === 'geometry' ? 'mm' : mode === 'results' ? 'mm · N · MPa' : 'mm · MPa · m/s² · kg/m³'}</span>
      </div>
      {unsaved && mode !== 'results' && (
        <p className="form-unsaved" role="status">
          Valeurs affichées non enregistrées. Enregistrer les conserve. Abandonner revient au projet enregistré.
        </p>
      )}
      {issue}
      {mode === 'results' ? (
        <ResultsParameters
          mode={mode}
          stability={stability}
          sceneRun={sceneRun}
          setRunChoice={setRunChoice}
          panelRuns={panelRuns}
          unsaved={unsaved}
          summary={summary}
          latest={latest}
          setMode={setMode}
          setView={setView}
          results={results}
        />
      ) : mode === 'geometry' ? (
        <GeometryParameters
          stage={journeyStep === 'motif' ? 'motif' : 'cutting'}
          settings={settings}
          edit={edit}
          proportions={model.proportions}
          restoreProportions={actions.restoreProportions}
          data={data}
          config={config}
          busy={busy}
          native={native}
          unsaved={unsaved}
          exportState={exportState}
          panel={panel}
          correctionsOpen={correctionsOpen}
          setCorrectionsOpen={setCorrectionsOpen}
          correction={correction}
          setCorrection={setCorrection}
          setProposal={setProposal}
          setLivePreview={setLivePreview}
          points={points}
          setPoints={setPoints}
          contourTolerance={contourTolerance}
          setContourTolerance={setContourTolerance}
          usable={usable}
          previewCorrection={actions.previewCorrection}
          proposal={proposal}
          livePreview={livePreview}
          setFinding={setFinding}
          showDifferences={showDifferences}
          setShowDifferences={setShowDifferences}
          showProposal={showProposal}
          setShowProposal={setShowProposal}
          proposalCurrent={model.proposalCurrent}
          perform={perform}
          onCompare={actions.inspectImport}
          importBlocked={unconfirmedProject}
          onReviewLocate={(index, selectedFinding) => {
            setFindingSelection(
              cuttingReviewSelection(
                { path: data.path, project: { active_revision: data.project.active_revision }, panels: data.panels },
                index,
                // Passed whole: a grouped finding is told apart by its extent.
                selectedFinding,
              ),
            );
            setPanel(index);
            setView('2d');
          }}
          onFrame={model.framingAvailable ? actions.frameImport : undefined}
        />
      ) : (
        <MechanicsParameters
          mechanics={mechanics}
          mechanical={mechanical}
          nested={nested}
          panel={panel}
          calculSummary={model.calculSummary}
          solver={solver}
          setSolver={setSolver}
          study={study}
          setStudy={setStudy}
          chosen={chosen}
          native={native}
          busy={busy || calculating}
          usable={usable}
          capabilities={capabilities}
          onStability={launchStability}
          calculate={actions.calculate}
        />
      )}
      {mode !== 'results' && (
        <div className="form-pair action-pair">
          <button disabled={!native || busy || !unsaved} onClick={actions.save}>
            Enregistrer
          </button>
          <button disabled={busy || !unsaved} onClick={actions.abandon}>
            Abandonner
          </button>
        </div>
      )}
      {unsaved && (
        <p className="helper" role="status">
          {UNSAVED_MESSAGE}
        </p>
      )}
      <div className="project-location">
        <span>SOURCE CONSERVÉE</span>
        <strong>{data.project.source.original_name}</strong>
        <details>
          <summary>Détails du projet</summary>
          <small>{data.path}</small>
        </details>
      </div>
    </aside>
  );
}
