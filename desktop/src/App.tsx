import type { ProjectWeightPanel } from './selfWeight';
import type { StudyName } from './services/demoResources';
import type { ProjectContext } from './projectSession';
import { Activity, lazy, Suspense, useCallback, useEffect, useRef, useState, type SetStateAction } from 'react';
import type { Motif } from './motifCatalog';
import type { MotifOptions } from './motifProperties';

import { isNativeDesktop as isTauri, listenDroppedFiles, initialProject } from './services/desktopService';

import { useProject } from './hooks/useProject';

import { useProjectWorker } from './hooks/useProjectWorker';

import { useDossierQuantity } from './hooks/useDossierQuantity';

import { useDisplayScale } from './hooks/useDisplayScale';

import { usePanelLayout } from './hooks/usePanelLayout';
import { useFocusKept } from './hooks/useFocusKept';

import { useThemePreference } from './hooks/useThemePreference';

import { useProjectScene } from './hooks/useProjectScene';

import { useMachineDiagnostic } from './hooks/useMachineDiagnostic';

import { useRecoveryOffers } from './hooks/useRecoveryOffers';

import { useProjectActions } from './hooks/useProjectActions';

import { useShellCommands } from './hooks/useShellCommands';

import './theme/atelier.css';
import './style.css';
import './view3d.css';
import './workbench.css';
import './workspace.css';
import './theme/preferences.css';
import type { ViewData } from './plateGeometry';

import { journeyState, type JourneyStep } from './journeyContract';

import { proposalMatches } from './correctionGesture';

import { inSection } from './motifLibraryQuery';
import LibraryView, { type LibrarySession, initialLibrarySession } from './views/LibraryView';

import { workbenchModel, type LocateRequest } from './shell/workbenchModel';
import { shellModel } from './shell/shellModel';
import type { Workbench } from './shell/workbench';
import { AppHeader } from './shell/AppHeader';
import { StepBar } from './shell/StepBar';
import { IssueBlock } from './shell/IssueBlock';
import { ShellNotices } from './shell/ShellNotices';
import { ProjectDialogs } from './shell/ProjectDialogs';
import { ParametersPanel } from './shell/ParametersPanel';
import { type ProtectedZone, type ProtectedZones, protectedZonesKey, zonesFor } from './protectedZones';
import { issueInParametersColumn } from './configurationForm';
import { Workspace } from './shell/Workspace';
import ScreenBoundary from './ScreenBoundary';
import { INITIAL_PANES, openPanes, paneContext, withPane } from './workspacePanes';
import { createWorkspaceMemory } from './workspaceMemory';
import { DialogHost } from './shell/DialogHost';
import { StatusBar } from './shell/StatusBar';
import { startDesktop } from './shell/startup';

import type { Data, VariantDialog } from './workbench/types';
const ComparisonDialog = lazy(() => import('./ComparisonDialog'));
const BrowserMechanics = lazy(() => import('./BrowserMechanics'));
export default function App({
  onStudy,
  onGuide,
  active,
}: {
  onStudy: (name: StudyName) => void;
  onGuide: () => void;
  active: boolean;
}) {
  const [browserMotif, setBrowserMotif] = useState<{
    motif: Motif;
    options: MotifOptions;
    projectPanel?: ProjectWeightPanel;
  } | null>(null);
  const projectState = useProject();
  const { data, config, unsaved, setConfig, setUnsaved } = projectState;
  const { scale: displayScale, chooseScale, issue: displayScaleIssue } = useDisplayScale();
  const { themePreference, chooseTheme } = useThemePreference();
  const [mode, setMode] = useState('geometry'),
    [panel, setPanel] = useState(1);
  const [journeyStep, setJourneyStep] = useState<JourneyStep>('motif');
  function goStep(step: JourneyStep) {
    setJourneyStep(step);
    setMode('geometry');
    setView('2d');
    setMotifsOpen(false);
  }
  const [workshopOpen, setWorkshopOpen] = useState(false);
  const [siteOpen, setSiteOpen] = useState(false);
  const [workshopField, setWorkshopField] = useState<'material' | 'workshop'>('workshop');
  const [dossierBending, setDossierBending] = useState<{ path: string; view: ViewData } | null>(null);
  const [cuttingOpen, setCuttingOpen] = useState(false);
  const [librarySession, setLibrarySession] = useState<LibrarySession>(initialLibrarySession);
  const [projectsRequest, setProjectsRequest] = useState(0);
  const [error, setError] = useState(''),
    [messages, setMessages] = useState<string[]>([]),
    [unconfirmedProject, setUnconfirmedProject] = useState(false),
    [solver, setSolver] = useState('aster'),
    [study, setStudy] = useState(true),
    [recoveryPath, setRecoveryPath] = useState('');
  const [findingSelections, setFindingSelections] = useState<Record<string, Data>>({}),
    [locateRequest, setLocateRequest] = useState<LocateRequest | null>(null),
    [capOpen, setCapOpen] = useState(false);
  const [proposal, setProposal] = useState<Data | null>(null),
    [showProposal, setShowProposal] = useState(true),
    [livePreview, setLivePreview] = useState<Data | null>(null);
  const [showDifferences, setShowDifferences] = useState(true);
  const {
    quantity: packageQuantity,
    setQuantity: setPackageQuantity,
    issue: packageQuantityIssue,
  } = useDossierQuantity(data?.path);
  const [quantityDraft, setQuantityDraft] = useState<{ path: string; dirty: boolean; invalid?: boolean } | null>(null);
  const onQuantityDraftChange = useCallback(
    (dirty: boolean, invalid: boolean) => {
      if (data?.path) setQuantityDraft({ path: data.path, dirty, invalid });
    },
    [data?.path],
  );
  const [correctionsOpen, setCorrectionsOpen] = useState(false);
  const [contourTolerance, setContourTolerance] = useState(0.05);
  // One list for the three tools that protect drawing zones: switching tool keeps what was drawn.
  const [zoneState, setZoneState] = useState<ProtectedZones>({ key: '', zones: [] });
  const zonesKey = protectedZonesKey(data?.path, panel);
  const protectedZones = zonesFor(zoneState, zonesKey);
  const setProtectedZones = useCallback((zones: ProtectedZone[]) => setZoneState({ key: zonesKey, zones }), [zonesKey]);
  const [correction, setCorrection] = useState('bridge'),
    [points, setPoints] = useState({ x: 40, y: 80, x2: 70, y2: 80, width: 8, radius: 30, amount: 3 });
  const [view, setView] = useState('3d'),
    [runChoice, setRunChoice] = useState(''),
    [debugOpen, setDebugOpen] = useState(false),
    [motifsOpen, setMotifsOpen] = useState(true);
  const [variantDialog, setVariantDialog] = useState<VariantDialog>(false);
  const [framingOpen, setFramingOpen] = useState(false);
  const [importPreviewOpen, setImportPreviewOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(true);
  const {
    panelWidths,
    panes: paneLayout,
    stackedLayout,
    shortWindow,
    resizeWithKey,
    beginDrag,
  } = usePanelLayout(displayScale);
  const [memory] = useState(createWorkspaceMemory);
  const [paneState, setPaneState] = useState(INITIAL_PANES);
  const panesOf = paneContext(mode, journeyStep);
  const openedPanes = openPanes(paneState, paneLayout, panesOf);
  // Settings, drawing and findings; the dossier and the thickness study fill the window instead.
  const hasCanvas = mode !== 'variants' && !(mode === 'geometry' && journeyStep === 'dossier');
  const native = isTauri();
  function adopt(value: Data, context?: ProjectContext) {
    if (!projectState.adopt(value, context)) return false;
    setUnconfirmedProject(false);
    setMotifsOpen(false);
    if (!data) goStep('motif');
    setProposal(null);
    setLivePreview(null);
    setPanel((p) => Math.min(p, value.project.settings.panels));
    return true;
  }
  const {
    busy,
    saving,
    calculating,
    calculationProgress,
    cancelCalculation,
    perform,
    background,
    settled,
    cancel,
    currentOperation,
    progressLine,
    managedCreationInterrupted,
  } = useProjectWorker({
    native,
    project: projectState,
    adopt,
    setError,
    setMessages,
    setUnconfirmedProject,
    setProposal,
    setLivePreview,
    setRecoveryPath,
  });
  const { repairOffer, creationOffer } = useRecoveryOffers({
    native,
    error,
    recoveryPath,
    managedCreationInterrupted,
    data,
    background,
  });
  useFocusKept(busy);
  const { capabilities, diagnosing, refreshCapabilities } = useMachineDiagnostic(perform);
  const model = workbenchModel({
    data,
    config,
    unsaved,
    native,
    busy,
    error,
    unconfirmedProject,
    quantityDraft,
    mode,
    panel,
    runChoice,
    solver,
    study,
    correction,
    points,
    contourTolerance,
    protectedZones,
    proposal,
    showProposal,
    livePreview,
    findingSelections,
  });
  function setFinding(value: SetStateAction<Data | null>) {
    const next = typeof value === 'function' ? value(model.finding) : value;
    selectFinding(model.findingContext, next);
  }
  function selectFinding(context: string, value: Data | null) {
    setFindingSelections((current) => {
      const next = { ...current };
      if (value) next[context] = value;
      else delete next[context];
      return next;
    });
  }
  function locateFinding(finding: Data | null, context = model.findingContext) {
    selectFinding(context, finding);
    setLocateRequest(finding && { value: finding });
    setView('2d');
  }
  const [abandoned, setAbandoned] = useState(0);
  const actions = useProjectActions({
    native,
    busy,
    data,
    config,
    unsaved,
    unconfirmedProject,
    perform,
    settled,
    beginSelection: projectState.beginSelection,
    selectionMatches: projectState.matches,
    adopt,
    goStep,
    mode,
    view,
    runChoice,
    panel,
    panelRuns: model.panelRuns,
    solver,
    study,
    correction,
    points,
    contourTolerance,
    protectedZones,
    proposal,
    livePreview,
    quantityDraft,
    proportions: model.proportions,
    parsedIssue: model.parsedIssue,
    setConfig,
    setUnsaved,
    onAbandon: () => setAbandoned((current) => current + 1),
    setError,
    setMessages,
    setRecoveryPath,
    setMode,
    setView,
    setRunChoice,
    setCorrection,
    setPoints,
    setProposal,
    setShowProposal,
    setLivePreview,
    setFinding,
    setCorrectionsOpen,
    setMotifsOpen,
    showProjectsSection: () => {
      setLibrarySession((current) => ({ ...current, query: inSection(current.query, 'projects') }));
      setProjectsRequest((current) => current + 1);
    },
    setFramingOpen,
    setImportPreviewOpen,
    setVariantDialog,
  });
  useEffect(() => {
    let current = true;
    if (native) {
      startDesktop({
        perform,
        libraryRequest: actions.libraryRequest,
        adoptLibrary: actions.adoptLibrary,
        initialProject,
        refreshCapabilities,
        current: () => current,
      }).catch((error) => {
        if (current) setError(String(error));
      });
    }
    return () => {
      current = false;
    };
  }, []);
  useEffect(() => {
    setProposal((current) =>
      proposalMatches(current, panel, correction, points, contourTolerance, protectedZones) ? current : null,
    );
  }, [points, correction, panel, contourTolerance, protectedZones]);
  const [comparisonOpen, setComparisonOpen] = useState(false);
  const importing = useRef(false);
  const dropHandler = useRef<(paths: string[]) => Promise<void>>(async () => {});
  dropHandler.current = async (paths) => {
    if (
      !active ||
      busy ||
      calculating ||
      importing.current ||
      comparisonOpen ||
      browserMotif ||
      document.querySelector('dialog[open], [aria-modal="true"]')
    )
      return;
    if (paths.length !== 1 || !/\.(svg|dxf|png|jpe?g|webp)$/i.test(paths[0])) {
      setError('Déposez un seul fichier SVG, DXF, PNG, JPEG ou WebP.');
      return;
    }
    importing.current = true;
    try {
      await actions.create(undefined, paths[0]);
    } catch (e) {
      setError(String(e));
    } finally {
      importing.current = false;
    }
  };
  useEffect(() => {
    if (!native) return;
    let active = true;
    const subscription = listenDroppedFiles((paths) => {
      if (active) void dropHandler.current(paths);
    }).catch((e) => {
      if (active) setError(String(e));
    });
    return () => {
      active = false;
      void subscription.then((dispose) => dispose?.());
    };
  }, [native]);
  const { palette, closePalette, runCommand } = useShellCommands({
    active: active && !browserMotif,
    dialogOpen:
      comparisonOpen || !!variantDialog || framingOpen || importPreviewOpen || workshopOpen || siteOpen || cuttingOpen,
    data,
    native,
    busy,
    motifsOpen,
    actions,
    goStep,
    setMotifsOpen,
    setMode,
    setView,
    setError,
    setDebugOpen,
    setCapOpen,
    setWorkshopOpen,
    setSiteOpen,
    setCuttingOpen,
    setVariantDialog,
  });
  const edit = (section: string, key: string, value: any) => {
    setConfig((c) => (c ? { ...c, [section]: { ...c[section], [key]: value } } : null));
    setUnsaved(true);
  };
  const mechanical = (key: string, value: any) => edit('mechanical', key, value);
  const nested = (section: string, key: string, value: any) =>
    mechanical(section, { ...config!.mechanical[section], [key]: value });
  const { findingContext, selected } = model;
  useEffect(() => {
    // Left on another panel or step, a selection waits there. Gone from this report, it is dropped.
    setFindingSelections((current) => {
      const { [findingContext]: kept, ...others } = current;
      return !kept || kept.code === 'LASER_ZONE' || selected?.findings?.includes(kept) ? current : others;
    });
  }, [findingContext, selected?.findings]);
  const {
    sceneKey,
    visibleScene,
    sceneError,
    canRetry,
    retry: retryScene,
  } = useProjectScene({
    native,
    data,
    mode,
    view,
    panel,
    sceneRun: model.sceneRun,
    busy,
    perform,
  });
  const retrySceneButton = canRetry ? (
    <button disabled={busy} onClick={retryScene}>
      Réessayer le chargement
    </button>
  ) : null;
  const { journeyContext, footerStatus, primary, tools, commandList } = shellModel({
    data,
    native,
    busy,
    calculating,
    saving,
    unsaved,
    error,
    unconfirmedProject,
    proposal,
    livePreview,
    journeyStep,
    mode,
    currentOperation,
    solver,
    capabilities,
    model,
  });
  const issueBlock =
    error && !cuttingOpen ? (
      <IssueBlock
        error={error}
        native={native}
        busy={busy}
        unsaved={unsaved}
        data={data}
        unconfirmedProject={unconfirmedProject}
        managedCreationInterrupted={managedCreationInterrupted}
        creationOffer={creationOffer}
        repairOffer={repairOffer}
        recoveryPath={recoveryPath}
        perform={perform}
        onShowLibrary={actions.showLibrary}
        onChooseProjectsFolder={() => actions.chooseProjectsFolder(true)}
        onDebug={() => setDebugOpen(true)}
        onDismiss={() => setError('')}
      />
    ) : null;
  const workbench: Workbench | null =
    data && config
      ? {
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
          goStep,
          panel,
          setPanel,
          view,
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
          locateFinding,
          locateRequest,
          memory,
          openedPanes,
          setError,
          historyOpen,
          setHistoryOpen,
          edit,
          mechanical,
          nested,
        }
      : null;
  const inWorkshop = !motifsOpen && !!workbench && hasCanvas;
  const issueInParameters =
    !!model.settings &&
    issueInParametersColumn({
      shown: inWorkshop && openedPanes.parameters,
      operation: model.parsedIssue?.operation,
    });
  // Over the drawing, the pane gives way to what was asked to be seen.
  const onLocated = () => {
    if (paneLayout === 'cover')
      setPaneState((state) =>
        withPane(state, paneLayout, panesOf, openedPanes.parameters ? 'parameters' : 'inspection', false),
      );
  };
  const parametersColumn =
    workbench && model.settings ? (
      <ParametersPanel
        onWeightPreview={(motif, options, projectPanel) => setBrowserMotif({ motif, options, projectPanel })}
        calculating={calculating}
        workbench={workbench}
        issue={issueInParameters && issueBlock}
        onLocated={onLocated}
        onSite={native && !busy ? () => setSiteOpen(true) : undefined}
        issueKey={issueInParameters ? error : ''}
      />
    ) : null;
  if (browserMotif)
    return (
      <Suspense fallback={<p role="status">Ouverture du motif 3D…</p>}>
        <BrowserMechanics
          key={browserMotif.motif.id}
          {...browserMotif}
          onPrepareFEM={() => {
            setSolver('calculix');
            setBrowserMotif(null);
          }}
          onClose={() => setBrowserMotif(null)}
        />
      </Suspense>
    );
  return (
    <div
      className={
        'app ' +
        (!motifsOpen && data ? 'is-workbench' : 'is-library') +
        (inWorkshop ? ' is-workshop panes-' + paneLayout : '') +
        (stackedLayout ? ' layout-stacked' : '')
      }
      data-scene-key={sceneKey}
      data-thickness={config?.settings?.thickness_mm ?? ''}
      data-journey-step={mode === 'geometry' ? journeyStep : 'advanced'}
      data-journey-state={journeyState(journeyContext)}
    >
      <AppHeader
        projectName={data?.project.name}
        hasProject={!!data}
        heading={!motifsOpen && !!workbench}
        unsaved={unsaved}
        primary={primary}
        onCommand={runCommand}
        themePreference={themePreference}
        chooseTheme={chooseTheme}
        displayScale={displayScale}
        chooseScale={chooseScale}
        displayScaleIssue={displayScaleIssue}
        previewBanner={!native && !motifsOpen}
      />
      {comparisonOpen && (
        <Suspense fallback={<p role="status">Ouverture du comparateur…</p>}>
          <ComparisonDialog
            initial={motifsOpen ? undefined : data?.path}
            busy={busy}
            perform={perform}
            onClose={() => setComparisonOpen(false)}
          />
        </Suspense>
      )}
      <StepBar
        onCompare={() => setComparisonOpen(true)}
        hasProject={!!data}
        motifsOpen={motifsOpen}
        native={native}
        busy={busy}
        mode={mode}
        journeyStep={journeyStep}
        onStep={goStep}
        onGuide={onGuide}
        onCommand={runCommand}
        onProjects={actions.showProjects}
        onLibrary={actions.showLibrary}
        tools={tools}
        projectsFolder={actions.projectsFolder}
        onChooseProjectsFolder={actions.chooseProjectsFolder}
        onResetProjectsFolder={actions.resetProjectsFolder}
      />
      <ShellNotices
        capOpen={capOpen}
        setCapOpen={setCapOpen}
        shortWindow={shortWindow}
        capabilities={capabilities}
        diagnosing={diagnosing}
        refreshCapabilities={refreshCapabilities}
        issue={!issueInParameters && issueBlock}
        data={data}
        native={native}
        busy={busy}
        unsaved={unsaved}
        perform={perform}
      />
      <ProjectDialogs
        cancel={cancel}
        data={data}
        config={config}
        native={native}
        busy={busy}
        unsaved={unsaved}
        abandoned={abandoned}
        error={error}
        perform={perform}
        background={background}
        workshopOpen={workshopOpen}
        workshopField={workshopField}
        onWorkshopClose={() => setWorkshopOpen(false)}
        siteOpen={siteOpen}
        onSiteClose={() => setSiteOpen(false)}
        dossierBending={dossierBending}
        onBendingClose={() => setDossierBending(null)}
        cuttingOpen={cuttingOpen}
        onCuttingClose={() => setCuttingOpen(false)}
        onCreateGenerated={actions.createGenerated}
        onImportMask={actions.create}
        onSettingsRestore={(restored) => {
          setConfig(restored);
          setUnsaved(true);
          setProposal(null);
          setLivePreview(null);
          goStep('motif');
          setMotifsOpen(false);
        }}
      />
      {(motifsOpen || !workbench) && (
        <ScreenBoundary shows={String(projectsRequest)}>
          <LibraryView
            session={librarySession}
            onSessionChange={setLibrarySession}
            projectsRequest={projectsRequest}
            native={native}
            busy={busy}
            onPick={(id, options) => void actions.startMotif(id, options)}
            onOpen3D={(motif, options) => setBrowserMotif({ motif, options })}
            onImport={() => void actions.create()}
            onPrompt={() => runCommand('cutting-prompt')}
            onClose={data ? () => setMotifsOpen(false) : undefined}
            drafts={actions.drafts}
            preparations={actions.preparations}
            unreadableCreations={actions.unreadableCreations}
            unsaved={unsaved}
            perform={perform}
            onRefreshDrafts={() => void actions.showLibrary()}
            onOpenDraft={(path) => void actions.resumeDraft(path)}
            onDemo={() => void actions.demo()}
            onVariantDemo={() => void actions.demo('variants')}
            onLimitsDemo={() => void actions.demo('limits')}
            onStudy={onStudy}
          />
        </ScreenBoundary>
      )}
      {workbench && (
        // Behind the library, the workshop keeps what is typed in its forms.
        <Activity mode={motifsOpen ? 'hidden' : 'visible'}>
          <ScreenBoundary shows={[data?.path, mode, journeyStep, view, panel].join()}>
            <Workspace
              workbench={workbench}
              parameters={parametersColumn}
              shown={!motifsOpen}
              hasCanvas={hasCanvas}
              paneLayout={paneLayout}
              onLocated={onLocated}
              onPane={(pane, open) => setPaneState((state) => withPane(state, paneLayout, panesOf, pane, open))}
              panelWidths={panelWidths}
              displayScale={displayScale}
              resizeWithKey={resizeWithKey}
              beginDrag={beginDrag}
              scene={{ sceneKey, visibleScene, sceneError, retrySceneButton }}
              dossier={{
                onQuantityDraftChange,
                packageQuantity,
                packageQuantityIssue,
                setPackageQuantity,
                onWorkshop: (field = 'workshop') => {
                  setWorkshopField(field);
                  setWorkshopOpen(true);
                },
                onBending: (path, view) => setDossierBending({ path, view }),
              }}
            />
          </ScreenBoundary>
        </Activity>
      )}
      <DialogHost
        data={data}
        config={config}
        busy={busy}
        unsaved={unsaved}
        unconfirmedProject={unconfirmedProject}
        error={error}
        perform={perform}
        model={model}
        actions={actions}
        panel={panel}
        setPanel={setPanel}
        edit={edit}
        journeyStep={journeyStep}
        goStep={goStep}
        palette={palette}
        commandList={commandList}
        onCommand={runCommand}
        closePalette={closePalette}
        importPreviewOpen={importPreviewOpen}
        setImportPreviewOpen={setImportPreviewOpen}
        variantDialog={variantDialog}
        setVariantDialog={setVariantDialog}
        framingOpen={framingOpen}
        setFramingOpen={setFramingOpen}
        debugOpen={debugOpen}
        setDebugOpen={setDebugOpen}
      />
      <StatusBar
        progress={calculationProgress}
        status={calculating && !busy ? { tone: 'busy', text: 'Calcul mécanique en cours' } : footerStatus}
        busy={busy}
        cancelCalculation={calculating ? cancelCalculation : undefined}
        cancel={cancel}
        messages={messages}
        step={progressLine}
        setMessages={setMessages}
        setError={setError}
        onDebug={() => setDebugOpen(true)}
      />
    </div>
  );
}
