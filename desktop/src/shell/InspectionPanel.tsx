import { GeometryInspection } from '../views/GeometryView';
import { ResultsInspection } from '../views/ResultsView';
import type { Workbench } from './workbench';
import { lazy, Suspense, useRef } from 'react';
import { useKeptScroll } from '../workspaceMemory';

const ThresholdOrigins = lazy(() => import('../ThresholdOrigins'));

/** Right pane: findings of the displayed panel, or the calculated results and their history. */
export function InspectionPanel({ workbench, onLocated }: { workbench: Workbench; onLocated: () => void }) {
  const pane = useRef<HTMLElement>(null);
  const {
    data,
    native,
    busy,
    unsaved,
    perform,
    model,
    actions,
    mode,
    panel,
    view,
    setView,
    setRunChoice,
    proposal,
    livePreview,
    setFinding,
    setError,
    historyOpen,
    setHistoryOpen,
    memory,
    openedPanes,
  } = workbench;
  const place = JSON.stringify([mode, data.path, panel]);
  useKeptScroll(pane, 'inspection' + place, memory.scrolls, openedPanes.inspection);
  return (
    <aside
      id="workbench-inspection"
      className="inspection"
      aria-label={mode === 'results' ? 'Résultats' : 'Constats'}
      tabIndex={-1}
      ref={pane}
    >
      {mode === 'results' ? (
        <ResultsInspection
          panel={panel}
          latest={model.latest}
          unsaved={unsaved}
          summary={model.summary}
          view={view}
          results={model.results}
          native={native}
          setError={setError}
          historyOpen={historyOpen}
          setHistoryOpen={setHistoryOpen}
          data={data}
          sceneRun={model.sceneRun}
          busy={busy}
          setRunChoice={setRunChoice}
          setView={setView}
        />
      ) : (
        <>
          <GeometryInspection
            key={JSON.stringify([data.path, panel, model.selected?.report_path])}
            selected={model.selected}
            original={model.original}
            native={native}
            busy={busy}
            usable={model.usable}
            proposal={proposal}
            livePreview={livePreview}
            prepareBridges={actions.prepareBridges}
            mode={mode}
            finding={model.finding}
            setFinding={setFinding}
            setView={(next) => {
              setView(next);
              onLocated();
            }}
            criteria={memory.criteria}
            place={place}
            prepareBridge={actions.prepareBridge}
            prepareThicken={actions.prepareThicken}
            prepareRepair={actions.prepareRepair}
            prepareRetrace={data?.image_retrace && actions.prepareRetrace}
            setError={setError}
          />
          {native && data.project.active_revision && (
            <Suspense fallback={null}>
              <ThresholdOrigins
                key={data.path}
                path={data.path}
                state={[data.project.active_revision, data.project.updated_utc].join('|')}
                disabled={busy || unsaved || !!proposal || !!livePreview}
                perform={perform}
              />
            </Suspense>
          )}
        </>
      )}
    </aside>
  );
}
