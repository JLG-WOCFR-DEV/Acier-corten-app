import { weightSettingsError } from '../selfWeight';
import { Button } from '../components/ui/button';
import { openDialog } from '../services/desktopService';
import { errorMessage } from '../actionableError';
import { lazy, Suspense, useState, type ReactNode } from 'react';
import type { StabilityResult } from '../services/contracts/responses';
import { cuttingReviewSelection } from '../cuttingReviewSelection';
import { UNSAVED_MESSAGE } from '../sessionState';
import { GeometryParameters } from '../views/GeometryView';
import { MechanicsParameters } from '../views/MechanicsView';
import { ResultsParameters } from '../views/ResultsView';
import type { Workbench } from './workbench';

const ProjectComparisonDialog = lazy(() => import('../ProjectComparisonDialog'));
/** Left pane: the composition, mechanical case or calculated revision, with Enregistrer and Abandonner. */
export function ParametersPanel({
  workbench,
  issue,
  calculating = false,
  stability,
  launchStability,
  onWeightPreview,
}: {
  calculating?: boolean;
  stability?: StabilityResult;
  launchStability: () => void;
  onWeightPreview: () => void;
  workbench: Workbench;
  issue: ReactNode;
}) {
  const [other, setOther] = useState('');
  const [comparisonError, setComparisonError] = useState('');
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
      {native && (
        <Button
          variant="outline"
          disabled={busy}
          onClick={async () => {
            setComparisonError('');
            try {
              const selected = await openDialog({
                directory: true,
                multiple: false,
                title: 'Comparer avec un autre projet',
              });
              if (typeof selected === 'string') {
                if (selected === data.path) setComparisonError('Choisissez un autre projet.');
                else setOther(selected);
              }
            } catch (e) {
              setComparisonError(errorMessage(e));
            }
          }}
        >
          Comparer avec un projet…
        </Button>
      )}
      {comparisonError && <p role="alert">{comparisonError}</p>}
      {other && (
        <Suspense fallback={<p role="status">Ouverture du comparateur…</p>}>
          <ProjectComparisonDialog
            paths={[data.path, other]}
            busy={busy}
            perform={perform}
            onClose={() => setOther('')}
          />
        </Suspense>
      )}
      {native && mode !== 'results' && (
        <div className="form-group">
          <Button
            variant="outline"
            disabled={
              busy ||
              !!(
                model.catalogueSource &&
                weightSettingsError({
                  thickness: settings.thickness_mm,
                  density: mechanics.material.density_kg_m3,
                  inclination: 0,
                  support: 'clamped_bottom',
                })
              )
            }
            onClick={onWeightPreview}
          >
            Aperçu rapide poids propre
          </Button>
          <p className="helper">
            {model.catalogueSource
              ? 'Modèle précalculé du motif original du catalogue, à son format de référence (0,5 à 12 mm, 1 000 à 12 000 kg/m³).'
              : 'Pour ce dessin, choisissez la pose couchée ou dressée dans les préréglages CalculiX.'}
          </p>
        </div>
      )}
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
            const selection = cuttingReviewSelection(
              { path: data.path, project: { active_revision: data.project.active_revision }, panels: data.panels },
              index,
              // Passed whole: a grouped finding is told apart by its extent.
              selectedFinding,
            );
            setFindingSelection(selection && { ...selection, reveal: true });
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
