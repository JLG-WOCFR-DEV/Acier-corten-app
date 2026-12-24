import type { Motif } from '../motifCatalog';
import type { MotifOptions } from '../motifProperties';
import type { ProjectWeightPanel } from '../selfWeight';
import { weightSettingsError } from '../weightSettings';
import { Activity, lazy, type ReactNode, Suspense, useEffect, useRef, useState } from 'react';
import { cuttingReviewSelection, findingContext } from '../cuttingReviewSelection';
import { UNSAVED_MESSAGE } from '../sessionState';
import { GeometryParameters } from '../views/GeometryView';
import { MechanicsParameters } from '../views/MechanicsView';
import CycleResults, { eligibleCycle, supportedCycle } from '../views/CycleResults';
import { compressiveWeight, eligibleStabilityRun, StabilityResults } from '../views/StabilityResults';
import { ResultsParameters } from '../views/ResultsView';
import type { Workbench } from './workbench';
import type { Data } from '../workbench/types';
import { paneContext } from '../workspacePanes';
import { useKeptScroll } from '../workspaceMemory';
import { proposedGradeNotice } from '../configurationForm';

const ValidityReport = lazy(() => import('../ValidityReport'));

/** Left pane: the composition, mechanical case or calculated revision, with Enregistrer and Abandonner. */
export function ParametersPanel({
  workbench,
  onWeightPreview,
  issue,
  issueKey = '',
  calculating = false,
  onLocated,
  onSite,
}: {
  onWeightPreview?: (motif: Motif, options: MotifOptions, projectPanel: ProjectWeightPanel) => void;
  calculating?: boolean;
  workbench: Workbench;
  issue: ReactNode;
  /** Opens « Site et pose »; absent while the project cannot take it. */
  onSite?: () => void;
  /** A finding was brought to the drawing: a pane laid over it gives way. */
  onLocated: () => void;
  /** The error text behind `issue`: a new one scrolls into view, a re-render does not. */
  issueKey?: string;
}) {
  const issueRef = useRef<HTMLDivElement>(null);
  const pane = useRef<HTMLElement>(null);
  // Read beside the run they name: a study of another calculation is ignored there.
  const [studies, setStudies] = useState<{ stability?: Data; cycle?: Data }>({});
  // The refused action may sit far down the column: bring its reason into view.
  useEffect(() => {
    issueRef.current?.scrollIntoView?.({ block: 'nearest' });
  }, [issueKey]);
  const {
    data,
    config,
    native,
    busy,
    saving,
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
    selectFinding,
    memory,
    openedPanes,
    edit,
    mechanical,
    nested,
  } = workbench;
  // Copying the entry for recovery takes nothing away from it: typing, saving and abandoning go on.
  const held = busy && !saving;
  useKeptScroll(
    pane,
    JSON.stringify(['parameters', data.path, paneContext(mode, journeyStep)]),
    memory.scrolls,
    openedPanes.parameters,
  );
  const { settings, mechanics, sceneRun, panelRuns, summary, latest, results, chosen, usable, exportState } = model;
  const cycleRun = mode === 'results' ? sceneRun : panelRuns.find(eligibleCycle);
  const stabilityRun = mode === 'results' ? sceneRun : panelRuns.find(eligibleStabilityRun);
  const motif = model.catalogueSource;
  const hash = model.selected?.geometry_sha256;
  const options = { thickness_mm: settings?.thickness_mm, density_kg_m3: mechanics?.material.density_kg_m3 };
  const stiffeners = data.project.site?.horizontal_stiffeners;
  const drawnMetrics = model.selected?.metrics;
  const caseWeight = settings &&
    mechanics && {
      input: {
        areaMm2: drawnMetrics?.metal_area_mm2,
        thicknessMm: settings.thickness_mm,
        densityKgM3: mechanics.material.density_kg_m3,
        loads: mechanics.loads,
        widthMm: settings.panel_width_mm,
        stiffeners,
      },
      material: mechanics.material.name,
      proposed: !!proposedGradeNotice(mechanics.material),
      source: usable ? 'dessin analysé' : 'dernier dessin analysé, réglages modifiés depuis',
    };
  // A past run keeps its own drawing, thickness and grade: the traverses declared today are not its own.
  const runCase = summary.usable ? latest?.data?.case : null;
  const runWeight = runCase?.loads &&
    runCase.material && {
      input: {
        massKg: summary.massKg,
        thicknessMm: runCase.thickness_mm,
        densityKgM3: runCase.material.density_kg_m3,
        loads: runCase.loads,
        widthMm: settings?.panel_width_mm,
        stiffeners: summary.current ? stiffeners : null,
      },
      material: runCase.material.name,
      proposed: !!proposedGradeNotice(runCase.material),
      source: 'maillage du calcul affiché',
    };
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
    <aside
      id="workbench-parameters"
      className="parameters"
      data-form="f06"
      aria-label="Réglages"
      tabIndex={-1}
      ref={pane}
      inert={held || undefined}
    >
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
      {/* A step left aside keeps its unfinished input: its form is hidden, not removed. */}
      <Activity mode={mode === 'geometry' ? 'visible' : 'hidden'}>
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
          perform={perform}
          onCompare={actions.inspectImport}
          importBlocked={unconfirmedProject}
          onReviewLocate={(index, selectedFinding) => {
            const revision = data.project.active_revision;
            // Passed whole: a grouped finding is told apart by its extent.
            const selection = cuttingReviewSelection(
              { path: data.path, project: { active_revision: revision }, panels: data.panels },
              index,
              selectedFinding,
            );
            const zone = selectedFinding?.code === 'LASER_ZONE' ? selectedFinding : null;
            selectFinding(findingContext(data.path, revision, index), selection?.value ?? zone);
            setPanel(index);
            setView('2d');
            onLocated();
          }}
          onFrame={model.framingAvailable ? actions.frameImport : undefined}
          onAdapt={() => actions.adaptFormat()}
          onSeries={() => actions.adaptFormat('series')}
        />
      </Activity>
      <Activity mode={mode === 'mechanics' ? 'visible' : 'hidden'}>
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
          weight={caseWeight || null}
          caseCards={{
            site: data.project.site,
            metrics: drawnMetrics,
            runs: panelRuns,
            onShowRun: (id) => {
              setRunChoice(id);
              setMode('results');
            },
          }}
          onSite={onSite}
        />
      </Activity>
      {mode === 'results' && (
        <ResultsParameters
          weight={runWeight || null}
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
            onResult={(stability) => setStudies((kept) => ({ ...kept, stability }))}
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
            onResult={(cycle) => setStudies((kept) => ({ ...kept, cycle }))}
            busy={busy || calculating}
            perform={perform}
          />
        )}
      {mode === 'results' && latest && (
        <Suspense fallback={null}>
          <ValidityReport run={latest} {...studies} metrics={summary.current ? drawnMetrics : null} />
        </Suspense>
      )}
      {mode !== 'results' && (
        <div className={'form-pair action-pair' + (unsaved ? ' is-pending' : '')}>
          <button disabled={!native || held || !unsaved} onClick={actions.save}>
            Enregistrer
          </button>
          <button disabled={held || !unsaved} onClick={actions.abandon}>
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
