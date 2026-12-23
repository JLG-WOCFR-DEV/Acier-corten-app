import { StrictMode, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { WorkbenchPreview } from '../src/views/WorkbenchPreview';
import type { DrawingActions } from '../src/DrawingToolbar';
import type { Data } from '../src/workbench/types';
import type { ResultPresentation } from '../src/resultPresentation';
import type { Rect } from '../src/RectInputs';
import plan from './planLayers.fixture.json';
import { captureBrowserErrors } from './browserHarness.mjs';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';
import '../src/workspace.css';

export const fixtureControl = { errors: captureBrowserErrors(), select: (_index: number) => {} };
const noop = () => {};
const actions = {
  bridgeActive: false,
  bridgeReason: 'Hors de la recette.',
  undoReason: 'Hors de la recette.',
  redoReason: 'Hors de la recette.',
  onBridge: noop,
  onUndo: noop,
  onRedo: noop,
  exportState: { canExport: false, next: '' },
  exportPanel: async () => {},
  onDossier: noop,
} as unknown as DrawingActions;
const project = { name: 'Calques', active_revision: 'revision-1', mechanical: {}, settings: plan.settings };
const data = { path: '/recette', project, panels: [plan.panel], solid_reserves: plan.reserves } as unknown as Data;

/** Geometry and findings of the real engine; the correction is a drawn difference, applied to nothing. */
function Fixture() {
  const [finding, setFinding] = useState<Data | null>(null);
  const [showDifferences, setShowDifferences] = useState(true);
  fixtureControl.select = (index) => setFinding(plan.panel.findings[index] as Data);
  return (
    <main className="app is-workshop">
      <div style={{ display: 'grid', gridTemplateRows: 'minmax(0, 1fr)', height: '100vh' }}>
        <WorkbenchPreview
          mode="geometry"
          data={data}
          unsaved={false}
          settings={plan.settings}
          panel={1}
          setFinding={setFinding}
          view="2d"
          setView={noop}
          latest={null}
          summary={{} as ResultPresentation}
          unfinished={false}
          visibleScene={null}
          sceneError=""
          retrySceneButton={null}
          sceneKey=""
          mechanics={{}}
          drawn={plan.settings}
          selected={plan.panel}
          catalogueSource={undefined}
          showDifferences={showDifferences}
          setShowDifferences={setShowDifferences}
          differences={plan.differences}
          finding={finding}
          correctionsOpen={false}
          drawingActions={actions}
          onLeaveCorrection={noop}
          correction="bridge"
          points={{ x: 0, y: 0, x2: 0, y2: 0, width: 8, radius: 5, amount: 1 }}
          protectedZones={plan.protections as Rect[]}
          native={false}
          busy={false}
          setLivePreview={noop}
          setPoints={noop}
          perform={async () => undefined}
          setProposal={noop}
          setShowProposal={noop}
          platesConfig={null}
          platesMotif={null as never}
        />
      </div>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Fixture />
  </StrictMode>,
);
