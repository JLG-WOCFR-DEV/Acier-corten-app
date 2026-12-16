import { GeometryInspection } from '../views/GeometryView';
import { ResultsInspection } from '../views/ResultsView';
import type { Workbench } from './workbench';

/** Right pane: findings of the displayed panel, or the calculated results and their history. */
export function InspectionPanel({ workbench }: { workbench: Workbench }) {
  const {
    data,
    native,
    busy,
    unsaved,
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
  } = workbench;
  return (
    <aside id="workbench-inspection" className="inspection">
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
          setView={setView}
          prepareBridge={actions.prepareBridge}
          prepareThicken={actions.prepareThicken}
          prepareRepair={actions.prepareRepair}
          setError={setError}
        />
      )}
    </aside>
  );
}
