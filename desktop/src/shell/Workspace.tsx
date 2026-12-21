import {
  lazy,
  Suspense,
  useState,
  type CSSProperties,
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
} from 'react';
import type { ViewData } from '../plateGeometry';
import DossierView from '../views/DossierView';
import { WorkbenchPreview } from '../views/WorkbenchPreview';
import type { Data } from '../workbench/types';
import { InspectionPanel } from './InspectionPanel';
import type { Workbench } from './workbench';
// The thickness study is opened on purpose from its own mode: kept out of the main bundle.
const VariantsView = lazy(() => import('../views/VariantsView'));

type PaneRole = 'parameters' | 'inspection';

type WorkspaceProps = {
  workbench: Workbench;
  parameters: ReactNode;
  resizablePanels: boolean;
  panelWidths: Record<PaneRole, number>;
  displayScale: number;
  wideLayout: boolean;
  shortWindow: boolean;
  resizeWithKey: (role: PaneRole, event: KeyboardEvent<HTMLDivElement>) => void;
  beginDrag: (role: PaneRole, event: PointerEvent<HTMLDivElement>) => void;
  scene: {
    sceneKey: string;
    visibleScene: { key: string; data: ViewData } | null;
    sceneError: string;
    retrySceneButton: ReactNode;
  };
  dossier: {
    onQuantityDraftChange: (dirty: boolean) => void;
    packageQuantity: number;
    packageQuantityIssue: string;
    setPackageQuantity: (value: number) => void;
    onWorkshop: (field?: 'material' | 'workshop') => void;
    onBending: (path: string, view: ViewData) => void;
  };
};

/** The open project: dossier, thickness study, or parameters | drawing and 3D | inspection with resizable panes. */
export function Workspace({
  workbench,
  parameters,
  resizablePanels,
  panelWidths,
  displayScale,
  wideLayout,
  shortWindow,
  resizeWithKey,
  beginDrag,
  scene,
  dossier,
}: WorkspaceProps) {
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
    mode,
    setMode,
    journeyStep,
    goStep,
    panel,
    setPanel,
    view,
    setView,
    setRunChoice,
    solver,
    setSolver,
    correction,
    setCorrection,
    points,
    setPoints,
    proposal,
    setProposal,
    showProposal,
    setShowProposal,
    livePreview,
    setLivePreview,
    showDifferences,
    correctionsOpen,
    setCorrectionsOpen,
    protectedZones,
    setFinding,
    setHistoryOpen,
  } = workbench;
  const { settings, mechanics, selected, usable, exportState } = model;
  const [parametersOpen, setParametersOpen] = useState(true);
  const [inspectionOpen, setInspectionOpen] = useState(true);
  const hasCanvas = mode !== 'variants' && !(mode === 'geometry' && journeyStep === 'dossier');
  const hideParameters = hasCanvas && !shortWindow && !parametersOpen;
  const hideInspection = hasCanvas && !inspectionOpen;
  return (
    <main
      className={'workspace mode-' + mode + (resizablePanels ? ' has-panel-widths' : '')}
      data-hide-parameters={hideParameters || undefined}
      data-hide-inspection={hideInspection || undefined}
      style={
        resizablePanels
          ? ({
              '--parameters-width': `${panelWidths.parameters * displayScale}px`,
              '--inspection-width': `${panelWidths.inspection * displayScale}px`,
            } as CSSProperties)
          : undefined
      }
    >
      {mode === 'geometry' && journeyStep === 'dossier' ? (
        <DossierView
          onQuantityDraftChange={dossier.onQuantityDraftChange}
          data={data}
          settings={settings!}
          exportState={exportState}
          packagePanelsReady={model.packagePanelsReady}
          packageQuantity={dossier.packageQuantity}
          packageQuantityReady={model.packageQuantityReady}
          quantityIssue={dossier.packageQuantityIssue}
          setPackageQuantity={dossier.setPackageQuantity}
          unsaved={unsaved}
          perform={perform}
          onCutting={(index) => {
            goStep('cutting');
            if (index) setPanel(index);
          }}
          onWorkshop={dossier.onWorkshop}
          onBending={(index) => {
            void perform({ operation: 'view_3d', path: data.path, panel: index }).then((result) => {
              if (result) dossier.onBending(data.path, result as ViewData);
            });
          }}
          onMechanics={(index) => {
            setPanel(index);
            setMode('results');
            setView('2d');
            const choice = data.dossier_choices?.choices.pieces.find(
              (p: Data) => p.panel === index,
            )?.selected_report_id;
            if (choice) setRunChoice(choice);
            setHistoryOpen(true);
          }}
          native={native}
          busy={busy}
        />
      ) : mode === 'variants' ? (
        <Suspense fallback={<p role="status">Chargement de l’étude des épaisseurs…</p>}>
          <VariantsView
            key={data.path}
            configurationReady={usable}
            unsaved={unsaved}
            path={data.path}
            panel={panel}
            solver={solver}
            setSolver={setSolver}
            mechanical={mechanics}
            studies={data.variant_studies ?? []}
            previewComparisons={data.preview_variant_comparisons}
            previewViews={data.preview_variant_views}
            native={native}
            busy={busy}
            perform={perform}
          />
        </Suspense>
      ) : (
        <>
          {!shortWindow && parameters}

          {wideLayout && !shortWindow && parametersOpen && (
            <div
              className="panel-resize"
              role="separator"
              aria-orientation="vertical"
              aria-label="Largeur des paramètres"
              tabIndex={0}
              aria-valuemin={220}
              aria-valuemax={420}
              aria-valuenow={panelWidths.parameters}
              onKeyDown={(event) => resizeWithKey('parameters', event)}
              onPointerDown={(event) => beginDrag('parameters', event)}
            />
          )}
          <WorkbenchPreview
            paneControls={
              <div className="pane-toggles" role="group" aria-label="Volets de l’atelier">
                {!shortWindow && (
                  <button
                    type="button"
                    aria-controls="workbench-parameters"
                    aria-expanded={parametersOpen}
                    onClick={() => setParametersOpen(!parametersOpen)}
                  >
                    Paramètres
                  </button>
                )}
                <button
                  type="button"
                  aria-controls="workbench-inspection"
                  aria-expanded={inspectionOpen}
                  onClick={() => setInspectionOpen(!inspectionOpen)}
                >
                  Inspection
                </button>
              </div>
            }
            mode={mode}
            drawingActions={
              mode === 'geometry'
                ? {
                    bridgeActive: correctionsOpen && correction === 'bridge' && journeyStep === 'cutting',
                    bridgeReason: unconfirmedProject
                      ? 'Vérifiez le projet avant de corriger.'
                      : busy
                        ? 'Une tâche est en cours.'
                        : !usable || !selected
                          ? 'Enregistrez et analysez le panneau.'
                          : '',
                    undoReason: unconfirmedProject
                      ? 'Vérifiez le projet avant de restaurer une source.'
                      : !native
                        ? 'Disponible dans l’application installée.'
                        : busy
                          ? 'Une tâche est en cours.'
                          : unsaved
                            ? 'Enregistrez ou abandonnez votre saisie.'
                            : !data.import_history_state?.can_undo && !(config.source_cursor > 0)
                              ? 'Aucune correction à annuler.'
                              : '',
                    redoReason: unconfirmedProject
                      ? 'Vérifiez le projet avant de restaurer une source.'
                      : !native
                        ? 'Disponible dans l’application installée.'
                        : busy
                          ? 'Une tâche est en cours.'
                          : unsaved
                            ? 'Enregistrez ou abandonnez votre saisie.'
                            : !data.import_history_state?.can_redo &&
                                (!config.source_versions || config.source_cursor >= config.source_versions.length - 1)
                              ? 'Aucune correction à rétablir.'
                              : '',
                    onBridge: () => {
                      goStep('cutting');
                      setCorrection('bridge');
                      setCorrectionsOpen(true);
                      setProposal(null);
                      setLivePreview(null);
                    },
                    onUndo: () => {
                      void perform({
                        operation: 'undo',
                        path: data.path,
                        ...(protectedZones.length ? { panel, preserved_zones: protectedZones } : {}),
                      });
                    },
                    onRedo: () => {
                      void perform({
                        operation: 'redo',
                        path: data.path,
                        ...(protectedZones.length ? { panel, preserved_zones: protectedZones } : {}),
                      });
                    },
                    exportState,
                    exportPanel: actions.exportPanel,
                    onDossier: () => goStep('dossier'),
                    onInspect: actions.inspectImport,
                    inspectReason: unconfirmedProject
                      ? 'Vérifiez le projet.'
                      : !native
                        ? 'Disponible dans l’application installée.'
                        : busy
                          ? 'Une tâche est en cours.'
                          : proposal || livePreview
                            ? 'Appliquez ou quittez la proposition.'
                            : '',
                  }
                : undefined
            }
            onLeaveCorrection={() => {
              setCorrectionsOpen(false);
              setLivePreview(null);
            }}
            proposal={proposal}
            showProposal={showProposal}
            data={data}
            unsaved={unsaved}
            settings={settings}
            panel={panel}
            setPanel={setPanel}
            setFinding={setFinding}
            view={view}
            setView={setView}
            latest={model.latest}
            summary={model.summary}
            unfinished={model.unfinished}
            visibleScene={scene.visibleScene}
            sceneError={scene.sceneError}
            retrySceneButton={scene.retrySceneButton}
            sceneKey={scene.sceneKey}
            mechanics={mechanics}
            drawn={model.drawn}
            selected={selected}
            catalogueSource={model.catalogueSource}
            showDifferences={showDifferences}
            differences={model.differences}
            finding={model.finding}
            correctionsOpen={mode === 'geometry' && journeyStep === 'cutting' && correctionsOpen}
            correction={correction}
            points={points}
            protectedZones={protectedZones}
            native={native}
            busy={busy}
            setLivePreview={setLivePreview}
            setPoints={setPoints}
            perform={perform}
            setProposal={setProposal}
            setShowProposal={setShowProposal}
            platesConfig={model.platesConfig}
            platesMotif={model.platesMotif}
          />
          {wideLayout && !shortWindow && inspectionOpen && (
            <div
              className="panel-resize"
              role="separator"
              aria-orientation="vertical"
              aria-label="Largeur des résultats"
              tabIndex={0}
              aria-valuemin={200}
              aria-valuemax={420}
              aria-valuenow={panelWidths.inspection}
              onKeyDown={(event) => resizeWithKey('inspection', event)}
              onPointerDown={(event) => beginDrag('inspection', event)}
            />
          )}
          <InspectionPanel workbench={workbench} />
        </>
      )}
    </main>
  );
}
