import { StrictMode, useEffect, useMemo, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import ImportPreviewDialog from '../src/ImportPreviewDialog';
import ImportFramingDialog from '../src/ImportFramingDialog';
import { GeometryParameters, GeometryInspection } from '../src/views/GeometryView';
import DrawingCanvas from '../src/DrawingCanvas';
import { useProject } from '../src/hooks/useProject';
import { useWorker } from '../src/hooks/useWorker';
import { createEffectWorkerTransport } from '../src/services/workerService';
import { createScheduledWorkerDriver } from '../src/services/workerScheduler';
import { exactPreviewJson } from '../src/services/importPreview';
import { WorkerBusinessError } from '../src/services/workerErrors';
import { svgImage } from '../src/workbench/display';
import fixture from './importInspector.fixture.json';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';

function Fixture() {
  const project = useProject();
  const [open, setOpen] = useState(false),
    [framing, setFraming] = useState(false),
    [error, setError] = useState('');
  const [finding, setFinding] = useState<any>(null),
    [requests, setRequests] = useState(0),
    [applied, setApplied] = useState(false);
  const [corrections, setCorrections] = useState(false),
    [correction, setCorrection] = useState('bridge'),
    [points, setPoints] = useState({ x: 80, y: 80, x2: 100, y2: 80, width: 8, radius: 15, amount: 2 });
  const [contourTolerance, setContourTolerance] = useState(0.05),
    [showDifferences, setShowDifferences] = useState(true),
    [showProposal, setShowProposal] = useState(true);
  const backendUtc = useRef(fixture.snapshot.project.updated_utc);
  const driver = useMemo(
    () =>
      createScheduledWorkerDriver({
        request: async (payload) => {
          setRequests((n) => n + 1);
          const row = fixture.records.find(
            (r) =>
              exactPreviewJson(r.request) === exactPreviewJson(payload) && r.context_updated_utc === backendUtc.current,
          );
          await new Promise((r) =>
            setTimeout(r, payload.operation === 'preview_import' && payload.raster?.threshold === 140 ? 700 : 100),
          );
          if (!row)
            throw new WorkerBusinessError({
              operation: String(payload.operation),
              code: 'input',
              message: 'Valeur hors scénario de recette.',
            });
          if ('project' in row.response) backendUtc.current = (row.response as any).project.updated_utc;
          return structuredClone(row.response);
        },
        cancel: async () => ({ status: 'interrupt_requested' }),
        listen: async () => () => {},
      }),
    [],
  );
  const parentTransport = useMemo(() => createEffectWorkerTransport(driver), [driver]);
  const previewTransport = useMemo(() => createEffectWorkerTransport(driver), [driver]);
  const worker = useWorker(
    true,
    {
      capture: project.capture,
      current: project.matches,
      start: () => setError(''),
      progress: () => {},
      error: (e) => setError(String(e)),
      result: (v, _p, c) => (v.project ? project.adopt(v, c) : true),
    },
    parentTransport,
  );
  useEffect(() => {
    project.adopt(structuredClone(fixture.snapshot));
  }, []);
  if (!project.data || !project.config) return <div role="status">Chargement…</div>;
  const data = project.data,
    config = project.config,
    selected = data.panels[0],
    busy = worker.busy;
  const exportState = {
    canExport: false,
    title: 'Revue atelier à préparer',
    next: 'Recette sans export.',
    tone: 'warning' as const,
  };
  function inspect() {
    setError('');
    setCorrections(false);
    setOpen(true);
  }
  function frame() {
    if (project.unsaved || busy) return;
    setOpen(false);
    setError('');
    setFraming(true);
  }
  function edit(section: string, key: string, value: any) {
    project.setConfig((p: any) => ({ ...p, [section]: { ...p[section], [key]: value } }));
    project.setUnsaved(true);
  }
  return (
    <main className="inspector-fixture" style={{ padding: '1.5rem' }}>
      <h1>Découpe · recette de l’inspecteur</h1>
      <p>Composants et réponses du vrai moteur ; transport, application, cadrage et préférences simulés.</p>
      <label>
        Taille du texte{' '}
        <select
          defaultValue="100"
          onChange={(e) => (document.documentElement.style.fontSize = `${0.8125 * Number(e.target.value)}%`)}
        >
          {[100, 150, 200].map((n) => (
            <option key={n}>{n}</option>
          ))}
        </select>
      </label>
      <output aria-label="Demandes au moteur">{requests}</output>
      <output aria-label="Réglages courants">
        {config.raster.threshold} · {config.raster.dust_area_mm2} mm²
      </output>
      <output aria-label="Version enregistrée">{applied ? 'Réglages appliqués' : 'Version initiale'}</output>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) minmax(12rem,20rem)', gap: '1rem' }}>
        <section style={{ minWidth: 0 }}>
          <DrawingCanvas
            width={config.settings.panel_width_mm}
            height={config.settings.panel_height_mm}
            panel={1}
            findings={selected.findings}
            selectedFinding={finding}
            onFinding={setFinding}
            correctionsActive={false}
            onLeaveCorrection={() => setCorrections(false)}
            correctionOverlay={() => null}
            actions={{
              bridgeActive: false,
              bridgeReason: 'Pont hors scénario.',
              undoReason: 'Historique hors scénario.',
              redoReason: 'Historique hors scénario.',
              onBridge: () => {},
              onUndo: () => {},
              onRedo: () => {},
              exportState,
              exportPanel: async () => {},
              onDossier: () => {},
              onInspect: inspect,
              inspectReason: busy ? 'Une tâche est en cours.' : '',
            }}
          >
            <div className="metal-preview">
              <img src={svgImage(selected.preview_svg)} alt="Métal conservé du panneau 1" />
            </div>
          </DrawingCanvas>
          <GeometryInspection
            selected={selected}
            original={selected}
            native={false}
            busy={busy}
            usable={true}
            proposal={null}
            livePreview={null}
            prepareBridges={async () => {}}
            mode="geometry"
            finding={finding}
            setFinding={setFinding}
            setView={() => {}}
            prepareBridge={async () => {}}
            setError={setError}
          />
        </section>
        <aside>
          <GeometryParameters
            stage="cutting"
            settings={config.settings}
            config={config}
            data={data}
            edit={edit}
            native={true}
            busy={busy}
            unsaved={project.unsaved}
            proportions={null}
            restoreProportions={() => {}}
            exportState={exportState}
            panel={1}
            correctionsOpen={corrections}
            setCorrectionsOpen={setCorrections}
            correction={correction}
            setCorrection={setCorrection}
            setProposal={() => {}}
            setLivePreview={() => {}}
            points={points}
            setPoints={setPoints}
            contourTolerance={contourTolerance}
            setContourTolerance={setContourTolerance}
            usable={true}
            previewCorrection={async () => {}}
            proposal={null}
            livePreview={null}
            setFinding={setFinding}
            showDifferences={showDifferences}
            setShowDifferences={setShowDifferences}
            showProposal={showProposal}
            setShowProposal={setShowProposal}
            proposalCurrent={false}
            perform={worker.perform}
            onCompare={inspect}
            onFrame={frame}
          />
        </aside>
      </div>
      {open && (
        <ImportPreviewDialog
          data={data}
          config={config}
          panel={1}
          setPanel={() => {}}
          edit={edit}
          busy={busy}
          perform={worker.perform}
          previewTransport={previewTransport}
          error={error}
          returnTo="cutting"
          onFrame={frame}
          frameDisabled={project.unsaved}
          onClose={() => setOpen(false)}
          onApplied={() => {
            setApplied(true);
            setFinding(null);
            setOpen(false);
          }}
        />
      )}
      {framing && (
        <ImportFramingDialog
          input={{ width: 640, height: 320, image: data.original_image, invert: config.raster.invert }}
          base={{ path: data.path, updated_utc: data.project.updated_utc, source_sha256: data.project.source.sha256 }}
          dimensions={{ panel_width_mm: 320, panel_height_mm: 160, panels: 1, gap_mm: 30 }}
          busy={busy}
          error={error}
          onClose={() => setFraming(false)}
          onApply={async (base, options, dimensions) => {
            const response = await worker.perform({
              operation: 'set_import_framing',
              path: base.path,
              expected_updated_utc: base.updated_utc,
              expected_source_sha256: base.source_sha256,
              options,
              dimensions,
            });
            if (!response) return false;
            setFraming(false);
            await worker.perform({ operation: 'analyze', path: base.path });
            return true;
          }}
        />
      )}
    </main>
  );
}
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Fixture />
  </StrictMode>,
);
