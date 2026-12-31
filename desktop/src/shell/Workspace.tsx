import {
  lazy,
  Suspense,
  Activity,
  useEffect,
  useRef,
  type FocusEvent,
  type CSSProperties,
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
} from 'react';
import type { ViewData } from '../plateGeometry';
import { onDemand } from '../onDemand';
import { WorkbenchPreview } from '../views/WorkbenchPreview';
import type { Data } from '../workbench/types';
import { InspectionPanel } from './InspectionPanel';
import type { Workbench } from './workbench';
import { ProposalBar } from './ProposalBar';
import { WorkspaceBar } from './WorkspaceBar';
import type { Pane, PaneLayout } from '../workspacePanes';
// The thickness study is opened on purpose from its own mode: kept out of the main bundle.
const VariantsView = lazy(() => import('../views/VariantsView'));
// Every project ends there, none starts there: fetched once the project is on screen.
const DossierView = onDemand(() => import('../views/DossierView'));

type WorkspaceProps = {
  workbench: Workbench;
  parameters: ReactNode;
  /** False behind the library: the forms are kept, the drawing and the 3D view are not. */
  shown: boolean;
  /** Settings, drawing and findings, as opposed to the dossier or the thickness study. */
  hasCanvas: boolean;
  paneLayout: PaneLayout;
  onPane: (pane: Pane, open: boolean) => void;
  onLocated: () => void;
  panelWidths: Record<Pane, number>;
  displayScale: number;
  resizeWithKey: (role: Pane, event: KeyboardEvent<HTMLDivElement>) => void;
  beginDrag: (role: Pane, event: PointerEvent<HTMLDivElement>) => void;
  scene: {
    sceneKey: string;
    visibleScene: { key: string; data: ViewData } | null;
    sceneError: string;
    retrySceneButton: ReactNode;
  };
  dossier: {
    onQuantityDraftChange: (dirty: boolean, invalid: boolean) => void;
    packageQuantity: number;
    packageQuantityIssue: string;
    setPackageQuantity: (value: number) => void;
    onWorkshop: (field?: 'material' | 'workshop') => void;
    onBending: (path: string, view: ViewData) => void;
  };
};

/** Focus on the command last used in a pane, or on the pane when that command is gone or unavailable. */
function returnTo(node: HTMLElement, last: HTMLElement | null, options?: FocusOptions) {
  const reachable = last && node.contains(last) && last.getClientRects().length > 0 && !last.matches(':disabled');
  (reachable ? last : node).focus(options);
}

/** The open project: dossier, thickness study, or parameters | drawing and 3D | inspection with resizable panes. */
export function Workspace({
  workbench,
  parameters,
  shown,
  hasCanvas,
  paneLayout,
  onPane,
  onLocated,
  panelWidths,
  displayScale,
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
    setShowProposal,
    livePreview,
    setLivePreview,
    showDifferences,
    setShowDifferences,
    correctionsOpen,
    setCorrectionsOpen,
    protectedZones,
    setFinding,
    locateRequest,
    setHistoryOpen,
    openedPanes,
  } = workbench;
  const { settings, mechanics, selected, usable, exportState } = model;
  const root = useRef<HTMLElement>(null);
  useEffect(DossierView.preload, []);
  const lastFocus = useRef<Record<Pane, HTMLElement | null>>({ parameters: null, inspection: null });
  const entering = useRef<Pane | null>(null);
  // One pane at a time: opening it is going to it. The keyboard returns to the command it left there.
  useEffect(() => {
    const pane = entering.current;
    if (!pane || !openedPanes[pane]) return;
    entering.current = null;
    const node = root.current?.querySelector<HTMLElement>('#workbench-' + pane);
    if (!node) return;
    returnTo(node, lastFocus.current[pane]);
  }, [openedPanes.parameters, openedPanes.inspection]);
  // The command that asked for a proposal waits disabled beside it: the focus goes to the decision, then back.
  const deciding = useRef(false);
  useEffect(() => {
    if (document.activeElement !== document.body) {
      deciding.current = !!proposal || (deciding.current && busy);
      return;
    }
    if (proposal) {
      deciding.current = true;
      root.current?.querySelector<HTMLElement>('.proposal-bar')?.focus({ preventScroll: true });
    } else if (deciding.current && !busy) {
      deciding.current = false;
      const node = root.current?.querySelector<HTMLElement>('#workbench-inspection');
      if (node && openedPanes.inspection) returnTo(node, lastFocus.current.inspection, { preventScroll: true });
    }
  }, [!!proposal, busy]);
  const single = paneLayout !== 'wide';
  const toggle = (pane: Pane) => {
    if (single && !openedPanes[pane]) entering.current = pane;
    onPane(pane, !openedPanes[pane]);
  };
  const paneEvents = (pane: Pane) => ({
    onFocus: (event: FocusEvent<HTMLElement>) => {
      if (event.currentTarget.contains(event.target) && event.target !== event.currentTarget.firstElementChild)
        lastFocus.current[pane] = event.target as HTMLElement;
    },
    onKeyDown: (event: KeyboardEvent<HTMLElement>) => {
      const target = event.target as HTMLElement;
      if (!single || event.key !== 'Escape' || event.defaultPrevented || !event.currentTarget.contains(target)) return;
      // Escape first belongs to an open list, a drawing gesture or a dialog.
      if (target.closest('select, dialog, [role="dialog"], [aria-expanded="true"]:not(summary)')) return;
      event.preventDefault();
      onPane(pane, false);
      root.current?.querySelector<HTMLElement>(`.pane-toggle[data-pane="${pane}"]`)?.focus();
    },
  });
  const separator = (pane: Pane) =>
    paneLayout === 'wide' &&
    openedPanes[pane] && (
      <div
        className="panel-resize"
        role="separator"
        aria-orientation="vertical"
        aria-label={pane === 'parameters' ? 'Largeur des réglages' : 'Largeur des constats'}
        tabIndex={0}
        aria-valuemin={pane === 'parameters' ? 220 : 200}
        aria-valuemax={420}
        aria-valuenow={panelWidths[pane]}
        onKeyDown={(event) => resizeWithKey(pane, event)}
        onPointerDown={(event) => beginDrag(pane, event)}
      />
    );
  return (
    <main
      ref={root}
      className={'workspace mode-' + mode}
      data-panes={
        [openedPanes.parameters && 'parameters', openedPanes.inspection && 'inspection'].filter(Boolean).join(' ') ||
        'none'
      }
      style={
        {
          '--parameters-width': `${panelWidths.parameters * displayScale}px`,
          '--inspection-width': `${panelWidths.inspection * displayScale}px`,
        } as CSSProperties
      }
    >
      {mode === 'geometry' && journeyStep === 'dossier' ? (
        <Suspense fallback={<p role="status">Chargement du dossier…</p>}>
          <DossierView
            onQuantityDraftChange={dossier.onQuantityDraftChange}
            data={data}
            settings={settings!}
            exportState={exportState}
            packagePanelsReady={model.packagePanelsReady}
            packageQuantity={dossier.packageQuantity}
            packageQuantityReady={model.packageQuantityReady}
            packageQuantityInvalid={model.packageQuantityInvalid}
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
        </Suspense>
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
      ) : null}
      {hasCanvas && (
        <div className="workspace-head">
          <WorkspaceBar
            title={data.project.name}
            status={{
              text: unsaved
                ? 'Réglages non enregistrés'
                : data.project.dirty
                  ? 'Analyse à refaire'
                  : 'Révision conservée',
              warning: !!data.project.dirty || unsaved,
            }}
            panels={settings.panels}
            panel={panel}
            setPanel={setPanel}
            view={view}
            setView={setView}
            panes={{
              open: openedPanes,
              inspectionLabel: mode === 'results' ? 'Résultats' : 'Constats',
              findings: mode === 'results' ? 0 : (selected?.findings?.length ?? 0),
              onToggle: toggle,
            }}
          />
          <ProposalBar workbench={workbench} />
        </div>
      )}
      <Activity mode={hasCanvas ? 'visible' : 'hidden'}>
        <div className="workspace-pane" {...paneEvents('parameters')}>
          {parameters}
        </div>
        {separator('parameters')}
      </Activity>
      {hasCanvas && (
        <>
          {shown && (
            <WorkbenchPreview
              memory={workbench.memory}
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
              data={data}
              unsaved={unsaved}
              settings={settings}
              panel={panel}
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
              setShowDifferences={setShowDifferences}
              differences={model.differences}
              finding={model.finding}
              locateRequest={locateRequest}
              // A one-click repair chose its own shapes: the handles of the selected tool would show another one.
              correctionsOpen={
                mode === 'geometry' && journeyStep === 'cutting' && correctionsOpen && !proposal?.finding_repair
              }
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
          )}
          {separator('inspection')}
          <div className="workspace-pane" {...paneEvents('inspection')}>
            <InspectionPanel workbench={workbench} onLocated={onLocated} />
          </div>
        </>
      )}
    </main>
  );
}
