import type { Motif } from '../motifCatalog';
import type { MotifOptions } from '../motifProperties';
import type { ProjectWeightPanel } from '../selfWeight';
import { weightSettingsError } from '../weightSettings';
import { type ReactNode, useEffect, useRef } from 'react';
import { cuttingReviewSelection } from '../cuttingReviewSelection';
import { UNSAVED_MESSAGE } from '../sessionState';
import { GeometryParameters } from '../views/GeometryView';
import { MechanicsParameters } from '../views/MechanicsView';
import CycleResults, { eligibleCycle, supportedCycle } from '../views/CycleResults';
import { compressiveWeight, eligibleStabilityRun, StabilityResults } from '../views/StabilityResults';
import { ResultsParameters } from '../views/ResultsView';
import type { Workbench } from './workbench';

/** Left pane: the composition, mechanical case or calculated revision, with Enregistrer and Abandonner. */
export function ParametersPanel({
  workbench,
  onWeightPreview,
  issue,
  issueKey = '',
  calculating = false,
}: {
  onWeightPreview?: (motif: Motif, options: MotifOptions, projectPanel: ProjectWeightPanel) => void;
  calculating?: boolean;
  workbench: Workbench;
  issue: ReactNode;
  /** The error text behind `issue`: a new one scrolls into view, a re-render does not. */
  issueKey?: string;
}) {
  const issueRef = useRef<HTMLDivElement>(null);
  // The refused action may sit far down the column: bring its reason into view.
  useEffect(() => {
    issueRef.current?.scrollIntoView?.({ block: 'nearest' });
  }, [issueKey]);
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
    protectedZones,
    setProtectedZones,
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
  const cycleRun = mode === 'results' ? sceneRun : panelRuns.find(eligibleCycle);
  const stabilityRun = mode === 'results' ? sceneRun : panelRuns.find(eligibleStabilityRun);
  const motif = model.catalogueSource;
  const hash = model.selected?.geometry_sha256;
  const options = { thickness_mm: settings?.thickness_mm, density_kg_m3: mechanics?.material.density_kg_m3 };
  const canPreview =
    motif &&
    hash &&
    !data.project.dirty &&
    !unsaved &&
    !unconfirmedProject &&
    motif.panelWidthMm === settings?.panel_width_mm &&
    motif.panelHeightMm === settings?.panel_height_mm &&
    motif.panels === settings?.panels &&
    !weightSettingsError({
      thickness: options.thickness_mm,
      density: options.density_kg_m3,
      inclination: 0,
      support: 'clamped_bottom',
    });
  return (
    <aside id="workbench-parameters" className="parameters" data-form="f06" inert={busy || undefined}>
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
      {issue && (
        <div ref={issueRef} className="parameters-issue">
          {issue}
        </div>
      )}
      {mode === 'results' ? (
        <ResultsParameters
          mode={mode}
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
          protectedZones={protectedZones}
          setProtectedZones={setProtectedZones}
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
          onWeightPreview={
            canPreview && onWeightPreview ? () => onWeightPreview(motif, options, { index: panel, hash }) : undefined
          }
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
          calculate={actions.calculate}
        />
      )}
      {native &&
        !unsaved &&
        !unconfirmedProject &&
        (mode === 'mechanics'
          ? compressiveWeight(mechanics)
          : mode === 'results' && compressiveWeight(sceneRun?.data?.case)) && (
          <StabilityResults
            key={JSON.stringify([
              data.path,
              panel,
              stabilityRun?.id,
              data.project.active_revision,
              !!stabilityRun?.current,
            ])}
            path={data.path}
            panel={panel}
            run={stabilityRun}
            showResults={() => {
              if (stabilityRun) {
                setRunChoice(stabilityRun.id);
                setMode('results');
              }
            }}
            busy={busy || calculating}
            perform={perform}
          />
        )}
      {native &&
        !unsaved &&
        !unconfirmedProject &&
        (mode === 'mechanics'
          ? supportedCycle(mechanics)
          : mode === 'results' && supportedCycle(sceneRun?.data?.case)) && (
          <CycleResults
            key={JSON.stringify([data.path, panel, cycleRun?.id, data.project.active_revision, !!cycleRun?.current])}
            path={data.path}
            panel={panel}
            run={cycleRun}
            busy={busy || calculating}
            perform={perform}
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
