import { StrictMode, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { WorkbenchPreview } from '../src/views/WorkbenchPreview';
import { WorkspaceBar } from '../src/shell/WorkspaceBar';
import { overviewMotif } from '../src/platesPreview';
import { svgImage } from '../src/workbench/display';
import type { Data } from '../src/workbench/types';
import type { ResultPresentation } from '../src/resultPresentation';
import type { ViewData } from '../src/plateGeometry';
import fixture from './pairedViews.fixture.json';
import { exercisePairedViews } from './pairedViews.browser.mjs';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';

function Fixture() {
  const [panel, setPanel] = useState(1);
  const [view, setView] = useState('2d');
  const [checks, setChecks] = useState('Contrôle local non lancé.');
  const data = fixture.snapshot as Data;
  const settings = data.project.settings;
  const noop = () => {};
  return (
    <main className="app">
      <h1>Plans 2D et vues 3D · panneaux découpés</h1>
      <p>Géométrie du vrai moteur, copie d’exercice. Aucun calcul mécanique ni modification de projet.</p>
      <button
        onClick={async () => {
          setChecks('Contrôle en cours…');
          try {
            setChecks(JSON.stringify(await exercisePairedViews()));
          } catch (error) {
            setChecks(String(error));
          }
        }}
      >
        Vérifier les vues côte à côte
      </button>
      <output aria-label="Résultat du contrôle des vues">{checks}</output>
      <label>
        Thème{' '}
        <select
          defaultValue="light"
          onChange={(e) => {
            document.documentElement.dataset.theme = e.target.value;
            document.documentElement.classList.toggle('dark', e.target.value === 'dark');
          }}
        >
          <option value="light">Clair</option>
          <option value="dark">Sombre</option>
        </select>
      </label>
      <WorkspaceBar
        title={data.project.name}
        status={{ text: 'Révision conservée', warning: false }}
        panels={settings.panels}
        panel={panel}
        setPanel={setPanel}
        view={view}
        setView={setView}
      />
      <WorkbenchPreview
        mode="geometry"
        data={data}
        unsaved={false}
        settings={settings}
        panel={panel}
        setFinding={noop}
        view={view}
        setView={setView}
        latest={null}
        summary={{} as ResultPresentation}
        unfinished={false}
        visibleScene={{ key: `panel-${panel}`, data: fixture.scenes[panel - 1] as ViewData }}
        sceneError=""
        retrySceneButton={null}
        sceneKey={`panel-${panel}`}
        mechanics={data.project.mechanical}
        drawn={settings}
        selected={data.panels[panel - 1]}
        catalogueSource={undefined}
        showDifferences={false}
        setShowDifferences={noop}
        differences={null}
        finding={null}
        correctionsOpen={false}
        onLeaveCorrection={noop}
        correction="bridge"
        points={{ x: 0, y: 0, x2: 0, y2: 0, width: 8, radius: 5, amount: 1 }}
        native={false}
        busy={false}
        setLivePreview={noop}
        setPoints={noop}
        perform={async () => undefined}
        setProposal={noop}
        setShowProposal={noop}
        platesConfig={settings}
        platesMotif={overviewMotif(settings, data, null, svgImage)}
      />
    </main>
  );
}
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Fixture />
  </StrictMode>,
);
