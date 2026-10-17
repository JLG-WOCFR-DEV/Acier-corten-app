import { journalMutationRequest } from './projectSession';
import { cuttingReviewSelection } from './cuttingReviewSelection';
import { projectRecoveryOffers } from './projectRecovery';
import type { CreationPreparation, UnreadableCreation } from './CreationPreparations';
import { loadDemoProject } from './services/demoResources';
import { preferencesStorage } from './services/preferencesStore';
import type { ProjectContext } from './projectSession';
import type { MotifOptions } from './motifProperties';
import type { CuttingSpec } from './cuttingPrompt';
import type { Command } from './commands';
import {
  useCallback,
  useEffect,
  useState,
  useRef,
  lazy,
  Suspense,
  type CSSProperties,
  type SetStateAction,
} from 'react';
import { ActionIcon } from './ActionIcon';
import {
  isNativeDesktop as isTauri,
  openDialog as open,
  saveDialog,
  runtimeIdentity,
  initialProject,
  documentsDir,
} from './services/desktopService';
import { defaultProjectsPath, loadProjectsFolder, newProjectPath, saveProjectsFolder } from './projectsFolder';
import { useWorker } from './hooks/useWorker';
import { useProject } from './hooks/useProject';
import { useDossierQuantity } from './hooks/useDossierQuantity';
import { useDisplayScale } from './hooks/useDisplayScale';
import { DISPLAY_SCALES, displayViewport } from './displayScale';

import './theme/atelier.css';
import './style.css';
import './view3d.css';
import './workbench.css';
import {
  calculationJournal,
  cancellationMessage,
  displayedCalculationChoice,
  outcomeView,
} from './cancellationDisplay';
import { projectSceneKey } from './view3dChrome';
import {
  loadThemePreference,
  readThemePreference,
  resolveTheme,
  saveThemePreference,
  sceneReadOperation,
  targetInsideDialog,
  themeTracksSystem,
  type MetalView,
  type ThemePreference,
} from './shellContract';
import { isShortWindow, saveStatusLabel, shellPrimary, toolEntries } from './shellFrame';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet';
import type { ViewData } from './plateGeometry';

import VariantsView from './views/VariantsView';
import DossierView from './views/DossierView';
import { JOURNEY_STEPS, journeyPrimary, journeyState, type JourneyStep } from './journeyContract';

import { proposalMatches } from './correctionGesture';

import CommandPalette from './CommandPalette';
import LibraryView, { type Draft, type LibrarySession, initialLibrarySession } from './views/LibraryView';

import { motifCatalog, motifImage } from './motifLibrary';
import DebugPanel from './DebugPanel';
import { recordDebug } from './debugLog';
import { PANEL_BREAKPOINT, clampPanelWidth, fitPanelWidths, isTypingTarget, readPanelWidths } from './commands';
import {
  UNSAVED_MESSAGE,
  acceptSceneResponse,
  configurationReady,
  displayedScene,
  explicitSaveBlock,
  geometryViewMessage,
} from './sessionState';

import { presentCalculation } from './resultPresentation';

import { libraryOpenRequest, motifDraftRequest, reopenDraftRequest } from './motifLibraryQuery';
import { recoveryActions } from './recoveryActions';
import { parseError, operationIssue, errorMessage } from './actionableError';
import {
  formIssuePlace,
  isProportionRefusal,
  launchSummary,
  proportionNotice,
  referencePanelSize,
  restoredDraft,
  restoredProportions,
} from './configurationForm';
import IssueNotice from './IssueNotice';
import { journeyStatus, projectNeedsVerification } from './journeyMessages';
import SettingsRecovery from './SettingsRecovery';
import MachineCapabilities from './MachineCapabilities';

import ProjectVariantDialog from './ProjectVariantDialog';
import ImportFramingDialog from './ImportFramingDialog';
import ImportPreviewDialog from './ImportPreviewDialog';
import { framingInput, type FramingOptions, type FrameDimensions } from './importFraming';
import { overviewMotif, type PlatesConfig } from './platesPreview';
import { svgImage } from './workbench/display';
import WorkshopProfile from './WorkshopProfile';
const WorkshopBending = lazy(() => import('./WorkshopBending'));
import CuttingPromptWorkflow from './CuttingPromptWorkflow';

import { cuttingReadiness } from './cuttingReadiness';
import { createDiagnosticRefresh, emptyDiagnostic, runtimeDiagnostic } from './machineCapabilities';

import { GeometryParameters, GeometryInspection } from './views/GeometryView';
import { MechanicsParameters } from './views/MechanicsView';
import { ResultsParameters, ResultsInspection } from './views/ResultsView';
import { WorkbenchPreview } from './views/WorkbenchPreview';
import type { Data } from './workbench/types';
export default function App({ onRamuresStudy, active }: { onRamuresStudy: () => void; active: boolean }) {
  const projectState = useProject();
  const { data, config, unsaved, setConfig, setUnsaved } = projectState;
  const { scale: displayScale, chooseScale, issue: displayScaleIssue } = useDisplayScale();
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
  const [workshopField, setWorkshopField] = useState<'material' | 'workshop'>('workshop');
  const [dossierBending, setDossierBending] = useState<{ path: string; view: ViewData } | null>(null);
  const [cuttingOpen, setCuttingOpen] = useState(false);
  const [librarySession, setLibrarySession] = useState<LibrarySession>(initialLibrarySession);
  const [error, setError] = useState(''),
    [messages, setMessages] = useState<string[]>([]),
    [currentOperation, setCurrentOperation] = useState(''),
    [unconfirmedProject, setUnconfirmedProject] = useState(false),
    [solver, setSolver] = useState('aster'),
    [study, setStudy] = useState(true),
    [recoveryPath, setRecoveryPath] = useState('');
  const [findingSelection, setFindingSelection] = useState<{ context: string; value: Data } | null>(null),
    [capOpen, setCapOpen] = useState(false);
  const [proposal, setProposal] = useState<Data | null>(null),
    [showProposal, setShowProposal] = useState(true),
    [livePreview, setLivePreview] = useState<Data | null>(null);
  const [showDifferences, setShowDifferences] = useState(false);
  const {
    quantity: packageQuantity,
    setQuantity: setPackageQuantity,
    issue: packageQuantityIssue,
  } = useDossierQuantity(data?.path);
  const [quantityDraft, setQuantityDraft] = useState<{ path: string; dirty: boolean } | null>(null);
  const onQuantityDraftChange = useCallback(
    (dirty: boolean) => {
      if (data?.path) setQuantityDraft({ path: data.path, dirty });
    },
    [data?.path],
  );
  const [correctionsOpen, setCorrectionsOpen] = useState(false);
  const [projectsFolder, setProjectsFolder] = useState(() => loadProjectsFolder(preferencesStorage));
  const defaultProjectsFolder = async () => defaultProjectsPath(await documentsDir());
  const [contourTolerance, setContourTolerance] = useState(0.05);
  const [correction, setCorrection] = useState('bridge'),
    [points, setPoints] = useState({ x: 40, y: 80, x2: 70, y2: 80, width: 8, radius: 30, amount: 3 });
  const [view, setView] = useState('3d'),
    [runChoice, setRunChoice] = useState(''),
    [palette, setPalette] = useState(false),
    [debugOpen, setDebugOpen] = useState(false),
    [motifsOpen, setMotifsOpen] = useState(true);
  const [themePreference, setThemePreference] = useState<ThemePreference>(() =>
    loadThemePreference(preferencesStorage),
  );
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [preparations, setPreparations] = useState<CreationPreparation[]>([]);
  const [unreadableCreations, setUnreadableCreations] = useState<UnreadableCreation[]>([]);
  const [managedCreationInterrupted, setManagedCreationInterrupted] = useState(false);
  const [variantDialog, setVariantDialog] = useState(false);
  const [framingOpen, setFramingOpen] = useState(false);
  const [importPreviewOpen, setImportPreviewOpen] = useState(false);
  const paletteReturn = useRef<HTMLElement | null>(null),
    paletteOpen = useRef(false);
  const resizeCleanup = useRef<(() => void) | null>(null);
  useEffect(() => () => resizeCleanup.current?.(), []);
  const [panelWidths, setPanelWidths] = useState(() => {
    let stored: string | null = null;
    try {
      stored = preferencesStorage.getItem('oxypanel.panels');
    } catch {
      stored = null;
    }
    return readPanelWidths(stored, typeof window === 'undefined' ? 1400 : window.innerWidth / displayScale);
  });
  const [wideLayout, setWideLayout] = useState(
    () => typeof window !== 'undefined' && window.innerWidth / displayScale >= PANEL_BREAKPOINT,
  );
  const [stackedLayout, setStackedLayout] = useState(
    () => typeof window !== 'undefined' && window.innerWidth / displayScale < 900,
  );
  const [shortWindow, setShortWindow] = useState(
    () => typeof window !== 'undefined' && isShortWindow(window.innerHeight / displayScale),
  );
  const resizablePanels =
    wideLayout && !shortWindow && mode !== 'variants' && !(mode === 'geometry' && journeyStep === 'dossier');
  const [settingsOpen, setSettingsOpen] = useState(false),
    [historyOpen, setHistoryOpen] = useState(true);
  const [scene, setScene] = useState<{ key: string; data: ViewData } | null>(null),
    [sceneError, setSceneError] = useState('');
  const [sceneRetry, setSceneRetry] = useState(0),
    [failedSceneKey, setFailedSceneKey] = useState('');
  const attempted = useRef('');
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
  const { busy, perform, background, cancel } = useWorker(native, {
    prepare: (payload) => journalMutationRequest(data, payload),
    capture: projectState.capture,
    current: projectState.matches,
    start: (payload) => {
      setCurrentOperation(String(payload.operation ?? ''));
      setError('');
      setMessages([]);
      recordDebug('info', `${String(payload.operation ?? 'opération')} demandé`);
    },
    result: (response, payload, context) => {
      const operation = String(payload.operation ?? 'opération');
      if (
        (['save_workshop_profile', 'save_dossier_inputs'].includes(operation) && response.project_snapshot) ||
        (operation === 'repair_journal' && payload.project_copy !== 'previous' && data?.path === response.path)
      ) {
        if (!projectState.refreshMetadata(response.project_snapshot ?? response, context)) {
          setUnconfirmedProject(true);
          setError(
            operation === 'repair_journal'
              ? 'Le projet est récupéré. Votre saisie reste conservée ; rouvrez le projet pour vérifier ses données.'
              : 'Les données sont enregistrées. Votre saisie reste conservée ; rouvrez le projet pour vérifier ses données.',
          );
        } else {
          if (operation === 'repair_journal') setUnconfirmedProject(false);
          setProposal(null);
          setLivePreview(null);
        }
      }
      if (
        response.project &&
        (operation !== 'repair_journal' || payload.project_copy === 'previous' || data?.path !== response.path) &&
        !adopt(response, context)
      ) {
        setError(
          'Le projet reçu n’a pas remplacé votre saisie modifiée pendant le chargement. Enregistrez ou abandonnez cette copie, puis rouvrez le projet.',
        );
        return false;
      }
      if (operation === 'calculate') {
        const run = Array.isArray(response?.runs)
          ? response.runs.find((item: Data) => item.panel === payload.panel)
          : undefined;
        const line = calculationJournal(run);
        recordDebug(line.level, line.text);
        if (line.level === 'error') setMessages((current) => [...current, line.text]);
      } else recordDebug('info', `${operation} terminé`);
      return true;
    },
    error: (error, payload) => {
      const parsed = parseError(error);
      setManagedCreationInterrupted(
        String(payload.operation) === 'resolve_project_creation_repair' ||
          (['create_motif_draft', 'create_generated_svg_draft', 'duplicate_project'].includes(
            String(payload.operation),
          ) &&
            !['review_journal_pending', 'review_journal_conflict'].includes(parsed.code ?? '')),
      );
      if (projectNeedsVerification(String(payload.operation ?? ''), parsed.code, parsed.message))
        setUnconfirmedProject(true);
      recordDebug('error', `${String(payload.operation ?? 'opération')} : ${errorMessage(error)}`);
      setRecoveryPath(
        String(payload.operation) === 'resolve_project_creation_repair'
          ? ''
          : typeof payload.path === 'string'
            ? payload.path
            : typeof payload.destination === 'string'
              ? payload.destination
              : '',
      );
      setError(String(error));
    },
    progress: (data) => setMessages((messages) => [...messages.slice(-30), String(data.message ?? data.stage)]),
  });
  const [repairOffer, setRepairOffer] = useState<Data | null>(null);
  const [creationOffer, setCreationOffer] = useState<Data | null>(null);
  useEffect(() => {
    if (
      !native ||
      !error ||
      !recoveryPath ||
      managedCreationInterrupted ||
      (data?.path === recoveryPath && data?.journal_recovery)
    ) {
      setRepairOffer(null);
      setCreationOffer(null);
      return;
    }
    let current = true;
    setRepairOffer(null);
    setCreationOffer(null);
    projectRecoveryOffers(recoveryPath, background, () => current).then(({ repair, creation }) => {
      if (!current) return;
      setRepairOffer(repair);
      setCreationOffer(creation);
    });
    return () => {
      current = false;
    };
  }, [native, error, recoveryPath, managedCreationInterrupted, data?.path, data?.journal_recovery, background]);
  const [diagnosticState, setDiagnosticState] = useState(emptyDiagnostic);
  const capabilities = diagnosticState.diagnostic,
    diagnosing = diagnosticState.phase === 'loading';
  const diagnosisProbe = useRef<() => Promise<Data | undefined>>(() => perform({ operation: 'doctor' }));
  diagnosisProbe.current = () =>
    runtimeDiagnostic(
      () => perform({ operation: 'doctor' }),
      () => runtimeIdentity(),
    );
  const [refreshCapabilities] = useState(() =>
    createDiagnosticRefresh(() => diagnosisProbe.current(), setDiagnosticState),
  );
  useEffect(() => {
    let current = true;
    if (native) {
      void refreshCapabilities()
        .then(async () => {
          if (!current) return;
          const library = await perform(libraryOpenRequest());
          if (!current) return;
          if (library) {
            setDrafts(library.drafts);
            setPreparations(library.pending_creations ?? []);
            setUnreadableCreations(library.unreadable_creations ?? []);
          }
          const path = await initialProject();
          if (current && path) await perform({ operation: 'open_project', path });
        })
        .catch((error) => {
          if (current) setError(String(error));
        });
    }
    return () => {
      current = false;
    };
  }, []);
  useEffect(() => {
    setProposal((current) => (proposalMatches(current, panel, correction, points, contourTolerance) ? current : null));
  }, [points, correction, panel, contourTolerance]);
  useEffect(() => {
    const onResize = () => {
      const viewport = displayViewport(window.innerWidth, window.innerHeight, displayScale);
      const short = isShortWindow(viewport.height);
      setWideLayout(viewport.width >= PANEL_BREAKPOINT);
      setStackedLayout(viewport.width < 900);
      setShortWindow(short);
      if (!short) setSettingsOpen(false);
      setPanelWidths((current) => fitPanelWidths(current, viewport.width));
    };
    onResize();
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, [displayScale]);
  useEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: dark)');
    const apply = () => {
      const resolved = resolveTheme(themePreference, media.matches);
      const root = document.documentElement;
      root.classList.remove('light', 'dark');
      root.classList.add(resolved);
      root.dataset.theme = themePreference;
      root.style.colorScheme = resolved;
    };
    apply();
    if (!themeTracksSystem(themePreference)) return;
    media.addEventListener('change', apply);
    return () => media.removeEventListener('change', apply);
  }, [themePreference]);
  useEffect(() => {
    if (!active || variantDialog || framingOpen || importPreviewOpen || workshopOpen || cuttingOpen) return;
    function onKey(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setPalette((open) => {
          if (!open) paletteReturn.current = document.activeElement as HTMLElement;
          return !open;
        });
        return;
      }
      if (event.key === 'Escape' && !paletteOpen.current && motifsOpen && data) {
        event.preventDefault();
        setMotifsOpen(false);
        return;
      }
      if (event.key === 'Escape' && paletteOpen.current) {
        event.preventDefault();
        setPalette(false);
        paletteReturn.current?.focus();
        return;
      }
      if (paletteOpen.current) return;
      if (isTypingTarget(event.target)) return;
      if (targetInsideDialog(event.target)) return;
      if (event.altKey && !event.ctrlKey && !event.metaKey) {
        if (event.key.toLowerCase() === 'd') {
          event.preventDefault();
          setDebugOpen((open) => !open);
          return;
        }
        const go = (next: string) => {
          event.preventDefault();
          setMode(next);
          setView(next === 'results' ? '3d' : '2d');
        };
        if (!data) return;
        if (event.key === '1') {
          event.preventDefault();
          goStep('motif');
        }
        if (event.key === '2') {
          event.preventDefault();
          goStep('cutting');
        }
        if (event.key === '3') {
          event.preventDefault();
          goStep('dossier');
        }
        if (event.key === '4') go('variants');
      }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [active, variantDialog, framingOpen, importPreviewOpen, workshopOpen, cuttingOpen, motifsOpen, !!data]);
  function closePalette() {
    setPalette(false);
    paletteReturn.current?.focus();
  }
  paletteOpen.current = palette;
  function runCommand(id: string) {
    if (data && ['go-mechanics', 'go-results', 'go-variants'].includes(id)) setMotifsOpen(false);
    if (id === 'go-motif') goStep('motif');
    if (id === 'go-geometry' || id === 'go-cutting') goStep('cutting');
    if (id === 'go-dossier') goStep('dossier');
    if (id === 'export-cutting-package') void exportCuttingPackage();
    if (id === 'go-mechanics') {
      setMode('mechanics');
      setView('2d');
    }
    if (id === 'go-results') {
      setMode('results');
      setView('3d');
    }
    if (id === 'go-variants') setMode('variants');
    if (id === 'view-2d') setView('2d');
    if (id === 'view-3d') setView('3d');
    if (id === 'create-project' || id === 'try-privacy') void showLibrary();
    if (id === 'import-file') void create();
    if (id === 'open-project') void openProject();
    if (id === 'export-review') void exportReview();
    if (id === 'backup-project') void backupProject();
    if (id === 'duplicate-project' && data && !busy && requireSaved()) {
      setError('');
      setVariantDialog(true);
    }
    if (id === 'restore-project') void restoreProject();
    if (id === 'debug-log') setDebugOpen(true);
    if (id === 'machine-capabilities') setCapOpen(true);
    if (id === 'commands') {
      paletteReturn.current = document.activeElement as HTMLElement;
      setPalette(true);
    }
    if (id === 'workshop-profile' && data && !busy && native) setWorkshopOpen(true);
    if (id === 'cutting-prompt' && !busy) {
      setError('');
      setCuttingOpen(true);
    }
    if (id === 'analyze') void analyze();
    if (id === 'save-config') void save();
    if (id === 'calculate') void calculate();
  }
  function resizeWithKey(role: 'parameters' | 'inspection', event: React.KeyboardEvent) {
    if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
    event.preventDefault();
    const delta = (event.key === 'ArrowRight' ? 16 : -16) * (role === 'inspection' ? -1 : 1);
    setPanelWidths((current) => {
      const next = fitPanelWidths(
        { ...current, [role]: clampPanelWidth(current[role] + delta, window.innerWidth / displayScale, role) },
        window.innerWidth / displayScale,
      );
      try {
        preferencesStorage.setItem('oxypanel.panels', JSON.stringify(next));
      } catch {}
      return next;
    });
  }
  function beginDrag(role: 'parameters' | 'inspection', event: React.PointerEvent) {
    resizeCleanup.current?.();
    event.preventDefault();
    const start = event.clientX,
      initial = panelWidths[role];
    function move(pointer: PointerEvent) {
      if (pointer.pointerId !== event.pointerId) return;
      const delta = role === 'parameters' ? pointer.clientX - start : start - pointer.clientX;
      setPanelWidths((current) => {
        const next = fitPanelWidths(
          {
            ...current,
            [role]: clampPanelWidth(initial + delta / displayScale, window.innerWidth / displayScale, role),
          },
          window.innerWidth / displayScale,
        );
        try {
          preferencesStorage.setItem('oxypanel.panels', JSON.stringify(next));
        } catch {
          /* navigation privée */
        }
        return next;
      });
    }
    function up(pointer?: PointerEvent) {
      if (pointer && pointer.pointerId !== event.pointerId) return;
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      window.removeEventListener('pointercancel', up);
      window.removeEventListener('blur', blur);
      resizeCleanup.current = null;
    }
    function blur() {
      up();
    }
    resizeCleanup.current = () => up();
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    window.addEventListener('pointercancel', up);
    window.addEventListener('blur', blur);
  }
  const edit = (section: string, key: string, value: any) => {
    setConfig((c) => (c ? { ...c, [section]: { ...c[section], [key]: value } } : null));
    setUnsaved(true);
  };
  function chooseTheme(value: string) {
    const next = readThemePreference(value);
    if (next !== value) return;
    setThemePreference(next);
    saveThemePreference(preferencesStorage, next);
  }
  const mechanical = (key: string, value: any) => edit('mechanical', key, value);
  const nested = (section: string, key: string, value: any) =>
    mechanical(section, { ...config!.mechanical[section], [key]: value });
  async function create() {
    if (!requireSaved()) return;
    const source = await open({
      multiple: false,
      filters: [{ name: 'Motif', extensions: ['svg', 'dxf', 'png', 'jpg', 'jpeg'] }],
    });
    if (typeof source !== 'string') return;
    let parent: string;
    try {
      parent = projectsFolder || (await defaultProjectsFolder());
    } catch (e) {
      setError(String(e));
      return;
    }
    const response = await perform({ operation: 'new_project', source, path: newProjectPath(parent, source) });
    if (!response) return;
    goStep('motif');
    if (['svg', 'raster'].includes(response.input_metadata?.format) && response.original_image) {
      setError('');
      setFramingOpen(true);
    }
  }
  async function chooseProjectsFolder() {
    const folder = await open({ directory: true, multiple: false, title: 'Dossier où ranger les nouveaux projets' });
    if (typeof folder !== 'string') return;
    setProjectsFolder(folder);
    saveProjectsFolder(preferencesStorage, folder);
  }
  function resetProjectsFolder() {
    setProjectsFolder('');
    saveProjectsFolder(preferencesStorage, '');
  }
  async function showLibrary() {
    setMotifsOpen(true);
    if (native) {
      const response = await perform(libraryOpenRequest());
      if (response) {
        setDrafts(response.drafts);
        setPreparations(response.pending_creations ?? []);
        setUnreadableCreations(response.unreadable_creations ?? []);
      }
    }
  }
  function showProjects() {
    if (data) {
      setMotifsOpen(false);
      return;
    }
    void showLibrary();
    requestAnimationFrame(() => document.getElementById('local-projects-title')?.focus());
  }
  async function startMotif(id: string, options: MotifOptions) {
    if (!requireSaved()) return;
    const response = await perform(motifDraftRequest(id, options));
    if (response) {
      goStep('motif');
      setMessages(['Copie enregistrée localement. Vous pouvez régler les dimensions puis analyser le motif.']);
    }
  }
  async function resumeDraft(path: string) {
    if (!requireSaved()) return;
    const response = await perform(reopenDraftRequest(path));
    if (response) {
      goStep('motif');
    }
  }
  async function demo(kind: 'workshop' | 'limits' | 'variants' = 'workshop') {
    const context = projectState.beginSelection();
    try {
      const value = await loadDemoProject(kind === 'limits' ? 'project' : kind);
      if (!adopt(value, context)) return;
      if (kind === 'variants') setMode('variants');
      else goStep('motif');
    } catch (e) {
      if (projectState.matches(context)) setError(String(e));
    }
  }
  function addMotif() {
    void create();
  }
  async function createGenerated(
    svg: string,
    spec: CuttingSpec,
    prompt: string,
    repairDisconnected = false,
    description = '',
  ) {
    if (!requireSaved()) return false;
    setView('2d');
    const response = await perform({
      operation: 'create_generated_svg_draft',
      svg,
      spec,
      prompt,
      description,
      repair_disconnected: repairDisconnected,
    });
    if (!response) return false;
    goStep(repairDisconnected ? 'cutting' : 'motif');
    setFinding(null);
    if (repairDisconnected) setCorrectionsOpen(true);
    setMessages([
      repairDisconnected
        ? 'SVG original conservé. Reliez les îlots puis appliquez les ponts avant l’export DXF.'
        : 'SVG conservé dans un nouveau projet local. Analyse géométrique effectuée ; examinez les observations avant la revue atelier.',
    ]);
    return true;
  }
  async function openProject() {
    if (!requireSaved()) return;
    const path = await open({ directory: true, multiple: false, title: 'Ouvrir un dossier de projet Acier Corten' });
    if (typeof path !== 'string') return;
    const response = await perform({ operation: 'open_project', path });
    if (response) setRecoveryPath('');
    else setRecoveryPath(path);
  }
  async function save() {
    if (!data || !config) return;
    return perform({
      operation: 'configure',
      path: data.path,
      settings: config.settings,
      mechanical: config.mechanical,
      raster: config.raster,
    });
  }
  function abandon() {
    if (!data) return;
    const restored = restoredDraft(data.project);
    setConfig(restored.values);
    setUnsaved(restored.unsaved);
    setError('');
  }
  function restoreProportions() {
    if (!config || !proportions?.accepted) return;
    const next = restoredProportions(
      {
        widthMm: config.settings.panel_width_mm,
        heightMm: config.settings.panel_height_mm,
        thicknessMm: config.settings.thickness_mm,
      },
      proportions.accepted,
    );
    setConfig((current) =>
      current
        ? {
            ...current,
            settings: { ...current.settings, panel_width_mm: next.widthMm, panel_height_mm: next.heightMm },
          }
        : null,
    );
    setUnsaved(true);
    if (parsedIssue && isProportionRefusal(parsedIssue.message)) setError('');
  }
  function inspectImport() {
    if (!data || !native || busy || unconfirmedProject || proposal || livePreview) return;
    setError('');
    setCorrectionsOpen(false);
    setImportPreviewOpen(true);
  }
  function frameImport() {
    if (!data || !native || busy || unconfirmedProject || proposal || livePreview || !requireSaved()) return;
    setError('');
    setImportPreviewOpen(false);
    setFramingOpen(true);
  }
  function requireSaved() {
    const block = explicitSaveBlock(unsaved);
    if (block) setError(block);
    return !block;
  }
  async function analyze() {
    if (!requireSaved()) return;
    await perform({ operation: 'analyze', path: data!.path });
  }
  async function applyFraming(
    base: { path: string; updated_utc: string; source_sha256: string },
    options: FramingOptions,
    dimensions: FrameDimensions,
  ) {
    const response = await perform({
      operation: 'set_import_framing',
      path: base.path,
      expected_updated_utc: base.updated_utc,
      expected_source_sha256: base.source_sha256,
      options,
      dimensions,
    });
    if (!response) return false;
    setFramingOpen(false);
    await perform({ operation: 'analyze', path: base.path });
    return true;
  }
  async function calculate() {
    if (!requireSaved()) return;
    const before = panelRuns;
    const previous = { mode, view, runChoice };
    const response = await perform({ operation: 'calculate', path: data!.path, panel, solver, study });
    if (!response) return;
    const after = (response.runs ?? []).filter((run: Data) => run.panel === panel);
    const next = outcomeView(previous, before, after);
    setMode(next.mode);
    setView(next.view);
    setRunChoice(next.runChoice);
  }
  async function exportReview() {
    const parent = await open({ directory: true, multiple: false, title: 'Dossier parent de l’export de revue' });
    if (typeof parent !== 'string') return;
    const response = await perform({
      operation: 'export_review',
      path: data!.path,
      destination: parent + '/Revue-Acier-' + Date.now(),
    });
    if (response) setMessages(['Dossier de revue créé : ' + response.directory]);
  }
  async function exportPanel(format: 'svg' | 'dxf') {
    if (!data || !requireSaved() || proposal || livePreview) return;
    const path = data.path,
      expected_revision = data.project.active_revision,
      chosenPanel = panel;
    try {
      const label = format.toUpperCase();
      const destination = await saveDialog({
        title: `Exporter le ${label} du panneau appliqué`,
        defaultPath: `Panneau-${String(chosenPanel).padStart(2, '0')}.${format}`,
        filters: [{ name: label + ' de découpe', extensions: [format] }],
      });
      if (!destination) return;
      const response = await perform({
        operation: 'export_panel_' + format,
        path,
        panel: chosenPanel,
        destination,
        expected_revision,
      });
      if (response)
        setMessages([
          `${label} du panneau ${response.panel} exporté et relu : ${response.file}. ${response.findings.length ? 'Observations géométriques à examiner. ' : ''}Revue atelier à confirmer.`,
        ]);
    } catch (e) {
      setError(String(e));
    }
  }
  async function exportCuttingPackage() {
    if (!data || !requireSaved() || proposal || livePreview) return;
    if (
      data.dossier_inputs?.quantity_state !== 'current' ||
      (quantityDraft?.path === data.path && quantityDraft?.dirty)
    ) {
      setError('Enregistrez les quantités de chaque panneau avant l’export.');
      return;
    }
    const path = data.path,
      expected_revision = data.project.active_revision,
      quantities = [...data.dossier_inputs.inputs.quantities.values];
    try {
      const destination = await saveDialog({
        title: 'Exporter le dossier atelier pour revue et devis',
        defaultPath: 'Dossier-atelier-' + Date.now() + '.zip',
        filters: [{ name: 'Archive atelier', extensions: ['zip'] }],
      });
      if (!destination) return;
      const response = await perform({
        operation: 'export_cutting_package',
        path,
        destination,
        expected_revision,
        quantities,
      });
      if (response)
        setMessages([
          `Dossier exporté : ${response.file}. Quantités : ${response.quantities_by_panel.join(', ')}. Revue fournisseur à confirmer.`,
        ]);
    } catch (e) {
      setError(String(e));
    }
  }
  async function prepareBridge(center?: number[]) {
    if (!data || !requireSaved()) return;
    const response = await perform({
      operation: 'suggest_bridge',
      path: data.path,
      panel,
      center,
      expected_revision: data.project.active_revision,
    });
    if (!response) return;
    const p = response.parameters;
    setCorrection('bridge');
    setPoints((current) => ({
      ...current,
      x: p.start[0],
      y: p.start[1],
      x2: p.end[0],
      y2: p.end[1],
      width: p.width_mm,
    }));
    setLivePreview(null);
    setFinding(null);
    setProposal(response);
    setShowProposal(true);
    setCorrectionsOpen(true);
    goStep('cutting');
    setMessages([
      'Pont vers la pièce la plus proche préparé. Examinez sa position et sa largeur, puis appliquez-le pour réanalyser.',
    ]);
  }
  async function prepareBridges(width_mm?: number) {
    if (!data || !requireSaved()) return;
    const response = await perform({
      operation: 'suggest_bridges',
      path: data.path,
      panel,
      width_mm,
      expected_revision: data.project.active_revision,
    });
    if (!response) return;
    setCorrection('bridge_group');
    setPoints((current) => ({ ...current, width: response.parameters.bridges[0].width_mm }));
    setLivePreview(null);
    setFinding(null);
    setProposal(response);
    setShowProposal(true);
    setCorrectionsOpen(true);
    goStep('cutting');
    setMessages([
      `${response.parameters.bridges.length} pont(s) préparé(s). Examinez chaque liaison et les observations avant d’appliquer le groupe.`,
    ]);
  }
  async function previewCorrection() {
    if (correction === 'bridge_group') {
      await prepareBridges(points.width);
      return;
    }
    const value = await perform({
      operation: 'propose_correction',
      path: data!.path,
      panel,
      correction,
      parameters:
        correction === 'simplify_contours'
          ? { tolerance_mm: contourTolerance }
          : {
              start: [points.x, points.y],
              end: [points.x2, points.y2],
              center: [points.x, points.y],
              width_mm: points.width,
              radius_mm: points.radius,
              amount_mm: points.amount,
            },
    });
    if (value) {
      setProposal(value);
      setShowProposal(true);
      setView('2d');
    }
  }
  async function backupProject() {
    if (!data || !requireSaved()) return;
    try {
      const destination = await saveDialog({
        title: 'Sauvegarder le projet complet',
        defaultPath: 'Acier-Corten-' + Date.now() + '.acier.zip',
        filters: [{ name: 'Sauvegarde Acier Corten', extensions: ['zip'] }],
      });
      if (!destination) return;
      const response = await perform({ operation: 'backup_project', path: data.path, destination });
      if (response)
        setMessages([
          `Sauvegarde vérifiée : ${response.archive} · ${response.files} fichiers. Les états mécaniques sont conservés.`,
        ]);
    } catch (e) {
      setError(String(e));
    }
  }
  async function duplicateProject(name: string) {
    if (!data || busy || !requireSaved()) return;
    const response = await perform({
      operation: 'duplicate_project',
      path: data.path,
      expected_updated_utc: data.project.updated_utc,
      name,
    });
    if (response) {
      setVariantDialog(false);
      goStep('motif');
      setRunChoice('');
      setMessages([
        'Variante indépendante créée dans la bibliothèque locale. Les calculs copiés restent liés à leurs anciens réglages ; toute modification doit être réanalysée ou recalculée.',
      ]);
    }
  }
  async function restoreProject() {
    if (!requireSaved()) return;
    try {
      const archive = await open({
        title: 'Choisir une sauvegarde complète',
        multiple: false,
        filters: [{ name: 'Sauvegarde Acier Corten', extensions: ['zip'] }],
      });
      if (typeof archive !== 'string') return;
      const parent = await open({ directory: true, multiple: false, title: 'Dossier parent du projet restauré' });
      if (typeof parent !== 'string') return;
      const response = await perform({
        operation: 'restore_project',
        archive,
        destination: parent + '/Acier-restaure-' + Date.now(),
      });
      if (response?.directory) {
        await perform({ operation: 'open_project', path: response.directory });
        setMessages([
          `Copie restaurée : ${response.directory}. Les contrôles mécaniques restent ceux des calculs conservés.`,
        ]);
      }
    } catch (e) {
      setError(String(e));
    }
  }
  const catalogueSource = motifCatalog.entries.find(
    (row) => row.id === data?.project.source.catalog?.id && row.sourceSha256 === data?.project.source.sha256,
  );
  const original = data?.panels.find((x: Data) => x.index === panel);
  const proposalCurrent = proposalMatches(proposal, panel, correction, points, contourTolerance);
  const differences = mode === 'geometry' ? (livePreview ?? (proposalCurrent ? proposal : null)) : null;
  const selected =
    mode === 'geometry' && livePreview?.preview_svg
      ? { ...original, ...livePreview.after, preview_svg: livePreview.preview_svg }
      : mode === 'geometry' && proposal && showProposal && proposalCurrent
        ? { ...original, ...proposal.after, preview_svg: proposal.preview_svg }
        : original;
  const findingContext = JSON.stringify([data?.path, data?.project.active_revision, panel]);
  // A selection belongs to an actual finding in this project's current report.
  // A new revision, preview or snapshot must not retain an old marker.
  const finding =
    findingSelection?.context === findingContext && selected?.findings?.includes(findingSelection.value)
      ? findingSelection.value
      : null;
  useEffect(() => {
    setFindingSelection((current) =>
      current?.context === findingContext && selected?.findings?.includes(current.value) ? current : null,
    );
  }, [findingContext, selected?.findings]);
  function setFinding(value: SetStateAction<Data | null>) {
    const next = typeof value === 'function' ? value(finding) : value;
    setFindingSelection(next ? { context: findingContext, value: next } : null);
  }
  const settings = config?.settings,
    mechanics = config?.mechanical;
  const parsedIssue = error ? parseError(error) : null;
  const issueInParameters =
    !!parsedIssue && !!data && !motifsOpen && formIssuePlace(parsedIssue.operation) === 'parameters';
  const proportionReference = referencePanelSize(
    data?.project.revisions,
    catalogueSource ? { widthMm: catalogueSource.panelWidthMm, heightMm: catalogueSource.panelHeightMm } : null,
  );
  const framingSource = framingInput(data);
  const framingAvailable = !!framingSource;
  const activeFraming =
    data?.project.import_framing?.source_sha256 === data?.project.source.sha256 ? data?.project.import_framing : null;
  const proportions =
    settings && !(activeFraming && activeFraming.options.mode !== 'adapt')
      ? proportionNotice(
          Number.isFinite(settings.panel_width_mm) ? settings.panel_width_mm : null,
          Number.isFinite(settings.panel_height_mm) ? settings.panel_height_mm : null,
          proportionReference,
          parsedIssue && isProportionRefusal(parsedIssue.message) ? parsedIssue.message : null,
        )
      : null;
  const platesConfig: PlatesConfig | null = settings
    ? {
        panels: settings.panels,
        panel_width_mm: settings.panel_width_mm,
        panel_height_mm: settings.panel_height_mm,
        gap_mm: settings.gap_mm,
        thickness_mm: settings.thickness_mm,
      }
    : null;
  const platesMotif = platesConfig
    ? overviewMotif(
        platesConfig,
        unsaved ? { ...data, project: { ...data?.project, dirty: true } } : data,
        activeFraming?.options,
        svgImage,
        catalogueSource ? motifImage(catalogueSource) : undefined,
      )
    : null;
  const savedProject = data?.project;
  const calculSummary = savedProject
    ? launchSummary({
        panel,
        panels: savedProject.settings.panels,
        widthMm: savedProject.settings.panel_width_mm,
        heightMm: savedProject.settings.panel_height_mm,
        thicknessMm: savedProject.settings.thickness_mm,
        material: savedProject.mechanical.material.name,
        support: savedProject.mechanical.support,
        pressureMPa: savedProject.mechanical.loads.pressure_MPa,
        gravity: savedProject.mechanical.loads.gravity_m_s2,
        solver,
        study,
        unsaved,
      })
    : '';
  const issueBlock =
    error && !cuttingOpen ? (
      <IssueNotice alert issue={operationIssue(error)}>
        {native && managedCreationInterrupted && (
          <button disabled={busy} onClick={() => void showLibrary()}>
            <ActionIcon name="library" />
            Voir les préparations
          </button>
        )}
        {creationOffer?.creation && (
          <>
            {creationOffer.creation.can_finish && (
              <button
                disabled={busy || unsaved}
                onClick={() =>
                  perform({
                    operation: 'resolve_project_creation',
                    path: creationOffer.path,
                    expected_creation_context: creationOffer.creation.context_sha256,
                    mode: 'finish',
                  })
                }
              >
                <ActionIcon name="reset" /> Terminer la création
              </button>
            )}
            {creationOffer.creation.can_abandon && (
              <button
                disabled={busy}
                onClick={() =>
                  perform({
                    operation: 'resolve_project_creation',
                    path: creationOffer.path,
                    expected_creation_context: creationOffer.creation.context_sha256,
                    mode: 'abandon',
                  })
                }
              >
                <ActionIcon name="pause" /> Conserver la préparation et arrêter
              </button>
            )}
            {creationOffer.creation.state === 'published' && (
              <button
                disabled={busy || unsaved}
                onClick={() => perform({ operation: 'open_project', path: creationOffer.path })}
              >
                <ActionIcon name="open" /> Ouvrir le projet créé
              </button>
            )}
          </>
        )}
        {repairOffer?.recovery && (
          <>
            {(repairOffer.recovery.state === 'interrupted' || repairOffer.recovery.can_current) && (
              <button
                disabled={busy || unsaved}
                onClick={() =>
                  perform({
                    operation: 'repair_journal',
                    path: repairOffer.path,
                    expected_repair_context: repairOffer.recovery.context_sha256,
                    project_copy: 'current',
                  })
                }
              >
                <ActionIcon name="reset" /> Récupérer le projet
              </button>
            )}
            {repairOffer.recovery.can_previous && (
              <button
                disabled={busy || unsaved}
                onClick={() =>
                  perform({
                    operation: 'repair_journal',
                    path: repairOffer.path,
                    expected_repair_context: repairOffer.recovery.context_sha256,
                    project_copy: 'previous',
                  })
                }
              >
                <ActionIcon name="reset" /> Récupérer la copie précédente
              </button>
            )}
          </>
        )}
        {recoveryPath &&
          !repairOffer &&
          !creationOffer &&
          !managedCreationInterrupted &&
          recoveryActions(errorMessage(error)).map((action) => (
            <button key={action} onClick={() => perform({ operation: action, path: recoveryPath })}>
              {action === 'recover_project' ? 'Restaurer la copie validée' : 'Reprendre l’écriture en attente'}
            </button>
          ))}
        {native && data && unconfirmedProject && (
          <button
            disabled={busy || unsaved}
            onClick={() => void perform({ operation: 'open_project', path: data.path })}
          >
            Vérifier le projet
          </button>
        )}
        <button onClick={() => setDebugOpen(true)}>Consulter le journal</button>
        <button onClick={() => setError('')}>Fermer</button>
      </IssueNotice>
    ) : null;
  const drawn = data?.project.revisions.find((r: Data) => r.id === data?.project.active_revision)?.settings ?? settings;
  const usable =
    configurationReady(!!data?.project.dirty, unsaved, !!data?.project.active_revision, data?.panels.length ?? 0) &&
    !unconfirmedProject;
  const packagePanelsReady =
    !!data?.panels?.length &&
    data.panels.every((p: Data) => p.geometry_status !== 'rejected' && p.dxf_roundtrip?.passed);
  const packageQuantityReady =
    data?.dossier_inputs?.quantity_state === 'current' && !(quantityDraft?.path === data?.path && quantityDraft?.dirty);
  const exportState = cuttingReadiness({
    native,
    unconfirmed: unconfirmedProject,
    busy,
    unsaved,
    dirty: !!data?.project.dirty,
    hasRevision: !!data?.project.active_revision,
    pendingPreview: !!proposal || !!livePreview,
    panel: original,
  });
  const panelRuns = data?.runs.filter((r: Data) => r.panel === panel) ?? [];
  const shownChoice = displayedCalculationChoice(panelRuns, runChoice);
  const chosen = shownChoice === 'geometry' ? undefined : panelRuns.find((r: Data) => r.id === shownChoice);
  const latest = chosen ?? null;
  const unfinished = !!latest && (latest.data?.execution_status ?? latest.execution_status) !== 'completed';
  const newestStatus = panelRuns[0]?.data?.execution_status ?? panelRuns[0]?.execution_status;
  const summary = presentCalculation(latest, unsaved),
    results = summary.usable ? latest?.results : null;
  const sceneRun = mode === 'results' ? latest : null;
  const sceneKey = data ? projectSceneKey(data.path, data.project, panel, sceneRun?.id ?? 'geometry') : '';
  const sceneRequest = useRef('');
  const visibleScene = displayedScene(scene, sceneKey);
  useEffect(() => {
    const stressMap = !sceneRun || (sceneRun.data?.execution_status ?? sceneRun.execution_status) === 'completed';
    const wantsScene = sceneReadOperation({
      mode: mode as 'geometry' | 'mechanics' | 'results' | 'variants',
      view: view as MetalView,
      hasData: !!data,
      sceneKey,
      busy: false,
      alreadyAttempted: false,
      hasSceneRun: !!sceneRun,
      stressMap,
    });
    if (!wantsScene || !data) return;
    // The key is recorded before the busy return so a late response cannot attach to a newer selection.
    sceneRequest.current = sceneKey;
    if (busy || attempted.current === sceneKey) return;
    const requestKey = sceneKey;
    attempted.current = requestKey;
    setSceneError('');
    setFailedSceneKey('');
    const waiting = geometryViewMessage(!!data.project.active_revision || !!sceneRun);
    if (waiting) {
      setSceneError(waiting);
      return;
    }
    if (sceneRun?.read_error) {
      setSceneError(String(sceneRun.read_error));
      return;
    }
    if (native) {
      perform({ operation: 'view_3d', path: data.path, panel, run_id: sceneRun?.id ?? null }).then((value) => {
        if (!acceptSceneResponse(requestKey, sceneRequest.current)) return;
        if (value) setScene({ key: requestKey, data: value as ViewData });
        else {
          setSceneError('Vue 3D indisponible pour cette sélection. Le détail figure dans le message d’erreur.');
          setFailedSceneKey(requestKey);
        }
      });
    } else {
      const preview = data.preview_3d?.[sceneRun?.id ?? `geometry-${panel}`];
      if (!acceptSceneResponse(requestKey, sceneRequest.current)) return;
      if (preview) setScene({ key: requestKey, data: preview });
      else setSceneError('Cette démonstration ne contient pas les données 3D de cette sélection.');
    }
  }, [view, data, busy, sceneKey, mode, sceneRetry]);
  const retrySceneButton =
    native && failedSceneKey === sceneKey ? (
      <button
        disabled={busy}
        onClick={() => {
          if (busy) return;
          attempted.current = '';
          setFailedSceneKey('');
          setSceneRetry((retry) => retry + 1);
        }}
      >
        Réessayer le chargement
      </button>
    ) : null;
  const unavailable = !native ? 'Aperçu en lecture seule.' : busy ? 'Opération en cours.' : '';
  const solverAvailable = capabilities?.solvers?.[solver]?.available !== false;
  const journeyContext = {
    hasProject: !!data,
    native,
    busy,
    unsaved,
    dirty: !!data?.project.dirty,
    hasRevision: !!data?.project.active_revision,
    pendingPreview: !!proposal || !!livePreview,
    canExport: exportState.canExport,
    packagePanelsReady,
    packageQuantityReady,
    error: !!error,
    unconfirmed: unconfirmedProject,
  };
  const footerStatus = journeyStatus({
    ...journeyContext,
    step: journeyStep,
    mode,
    operation: currentOperation,
    observations:
      journeyStep === 'dossier'
        ? (data?.panels?.reduce((sum: number, p: Data) => sum + (p.findings?.length ?? 0), 0) ?? 0)
        : (selected?.findings?.length ?? 0),
  });
  const primary =
    mode === 'geometry' || !data
      ? journeyPrimary(journeyStep, journeyContext)
      : shellPrimary({
          mode,
          native,
          busy,
          hasProject: !!data,
          unsaved,
          usable,
          solverAvailable,
          interrupted: newestStatus === 'cancelled',
        });
  const tools = toolEntries({ native, busy, hasProject: !!data, usable });
  const diagnosticTools = tools.filter((entry) => entry.group === 'diagnostic');
  const atelierTools = tools.filter((entry) => entry.group === 'atelier');
  const commandList: Command[] = [
    { id: 'go-motif', label: 'Motif', shortcut: 'Alt+1', enabled: !!data, reason: data ? '' : 'Ouvrez un projet.' },
    {
      id: 'go-dossier',
      label: 'Dossier atelier',
      shortcut: 'Alt+3',
      enabled: !!data,
      reason: data ? '' : 'Ouvrez un projet.',
    },
    {
      id: 'go-geometry',
      label: 'Découpe',
      shortcut: 'Alt+2',
      enabled: !!data,
      reason: data ? '' : 'Ouvrez un projet.',
    },
    {
      id: 'go-mechanics',
      label: 'Configuration mécanique',
      enabled: !!data,
      reason: data ? '' : 'Ouvrez un projet.',
    },
    {
      id: 'go-results',
      label: 'Résultats et historique',
      enabled: !!data,
      reason: data ? '' : 'Ouvrez un projet.',
    },
    {
      id: 'go-variants',
      label: 'Épaisseurs',
      shortcut: 'Alt+4',
      enabled: !!data,
      reason: data ? '' : 'Ouvrez un projet.',
    },
    { id: 'view-2d', label: 'Dessin 2D', enabled: !!data, reason: data ? '' : 'Ouvrez un projet.' },
    { id: 'view-3d', label: 'Vue 3D', enabled: !!data, reason: data ? '' : 'Ouvrez un projet.' },
    { id: 'create-project', label: 'Choisir un motif', enabled: !busy, reason: busy ? 'Opération en cours.' : '' },
    { id: 'import-file', label: 'Importer mon fichier…', enabled: native && !busy, reason: unavailable },
    {
      id: 'cutting-prompt',
      label: 'Décrire une idée',
      enabled: !busy,
      reason: busy ? 'Opération en cours.' : '',
    },
    { id: 'open-project', label: 'Ouvrir un projet', enabled: native && !busy, reason: unavailable },
    {
      id: 'analyze',
      label: 'Analyser la géométrie',
      enabled: native && !busy && !!data && !unsaved,
      reason: unavailable || (!data ? 'Ouvrez un projet.' : unsaved ? UNSAVED_MESSAGE : ''),
    },
    {
      id: 'save-config',
      label: 'Enregistrer la configuration',
      enabled: native && !busy && !!unsaved,
      reason: unavailable || (!unsaved ? 'Aucun réglage à enregistrer.' : ''),
    },
    {
      id: 'calculate',
      label: newestStatus === 'cancelled' ? 'Relancer' : 'Lancer le calcul',
      enabled: native && !busy && usable && capabilities?.solvers?.[solver]?.available !== false,
      reason: !native
        ? 'Aperçu en lecture seule.'
        : busy
          ? 'Opération en cours.'
          : !usable
            ? 'Enregistrez et analysez la géométrie.'
            : capabilities?.solvers?.[solver]?.available === false
              ? 'Solveur indisponible sur cette machine.'
              : '',
    },
    {
      id: 'export-review',
      label: 'Exporter la revue',
      enabled: native && !busy && usable,
      reason: !native
        ? 'Aperçu en lecture seule.'
        : busy
          ? 'Opération en cours.'
          : !usable
            ? 'Enregistrez et analysez la géométrie.'
            : '',
    },
    {
      id: 'backup-project',
      label: 'Sauvegarder le projet complet…',
      enabled: native && !busy && !!data && !unsaved,
      reason: unavailable || (!data ? 'Ouvrez un projet.' : unsaved ? UNSAVED_MESSAGE : ''),
    },
    {
      id: 'duplicate-project',
      label: 'Créer une variante indépendante du projet',
      enabled: native && !busy && !!data && !unsaved,
      reason: unavailable || (!data ? 'Ouvrez un projet.' : unsaved ? UNSAVED_MESSAGE : ''),
    },
    {
      id: 'restore-project',
      label: 'Restaurer une sauvegarde complète…',
      enabled: native && !busy && !unsaved,
      reason: unavailable || (unsaved ? UNSAVED_MESSAGE : ''),
    },
    { id: 'machine-capabilities', label: 'Capacités de la machine', enabled: true, reason: '' },
    { id: 'debug-log', label: 'Journal de débogage', shortcut: 'Alt+D', enabled: true, reason: '' },
  ];
  const parametersColumn =
    data && config && settings ? (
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
        {issueInParameters && issueBlock}
        {mode === 'results' ? (
          <ResultsParameters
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
        ) : mode === 'geometry' ? (
          <GeometryParameters
            stage={journeyStep === 'motif' ? 'motif' : 'cutting'}
            settings={settings}
            edit={edit}
            proportions={proportions}
            restoreProportions={restoreProportions}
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
            previewCorrection={previewCorrection}
            proposal={proposal}
            livePreview={livePreview}
            setFinding={setFinding}
            showDifferences={showDifferences}
            setShowDifferences={setShowDifferences}
            showProposal={showProposal}
            setShowProposal={setShowProposal}
            proposalCurrent={proposalCurrent}
            perform={perform}
            onCompare={inspectImport}
            importBlocked={unconfirmedProject}
            onReviewLocate={(index, selectedFinding) => {
              setFindingSelection(
                cuttingReviewSelection(
                  { path: data.path, project: { active_revision: data.project.active_revision }, panels: data.panels },
                  index,
                  selectedFinding
                    ? {
                        code: selectedFinding.code,
                        message: selectedFinding.message,
                        severity: selectedFinding.severity,
                        position_mm: selectedFinding.position_mm,
                      }
                    : null,
                ),
              );
              setPanel(index);
              setView('2d');
            }}
            onFrame={framingAvailable ? frameImport : undefined}
          />
        ) : (
          <MechanicsParameters
            mechanics={mechanics}
            mechanical={mechanical}
            nested={nested}
            panel={panel}
            calculSummary={calculSummary}
            solver={solver}
            setSolver={setSolver}
            study={study}
            setStudy={setStudy}
            chosen={chosen}
            native={native}
            busy={busy}
            usable={usable}
            capabilities={capabilities}
            calculate={calculate}
          />
        )}
        {mode !== 'results' && (
          <div className="form-pair action-pair">
            <button disabled={!native || busy || !unsaved} onClick={save}>
              Enregistrer
            </button>
            <button disabled={busy || !unsaved} onClick={abandon}>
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
    ) : null;
  return (
    <div
      className={
        'app ' +
        (!motifsOpen && data ? 'is-workbench' : 'is-library') +
        (stackedLayout ? ' layout-stacked' : '') +
        (shortWindow ? ' layout-short' : '')
      }
      data-scene-key={sceneKey}
      data-thickness={config?.settings?.thickness_mm ?? ''}
      data-journey-step={mode === 'geometry' ? journeyStep : 'advanced'}
      data-journey-state={journeyState(journeyContext)}
    >
      <header
        className="topbar"
        data-shell="f04"
        data-save-state={data ? (unsaved ? 'unsaved' : 'saved') : 'empty'}
        data-primary={primary.id}
      >
        <div className="brand">
          <span className="brand-mark">AC</span>
          <div>
            ACIER CORTEN<small>ATELIER</small>
          </div>
        </div>
        <div className="project-title">
          {data?.project.name ?? 'Votre prochain panneau'}
          <small className="project-save">{saveStatusLabel(!!data, unsaved)}</small>
        </div>
        <button
          className="primary shell-primary"
          disabled={!primary.enabled}
          aria-describedby={primary.reason ? 'shell-primary-reason' : undefined}
          onClick={() => runCommand(primary.id)}
        >
          <ActionIcon
            name={
              primary.id === 'export-cutting-package'
                ? 'download'
                : primary.id === 'go-cutting' || primary.id === 'go-dossier'
                  ? 'next'
                  : primary.id === 'create-project'
                    ? 'library'
                    : primary.id === 'open-project'
                      ? 'open'
                      : primary.id === 'save-config'
                        ? 'save'
                        : primary.id === 'calculate'
                          ? 'play'
                          : 'check'
            }
          />
          {primary.label}
        </button>
        {primary.reason && (
          <span id="shell-primary-reason" className="shell-reason" role="note">
            {primary.reason}
          </span>
        )}
        <label className="theme-choice">
          Thème
          <select aria-label="Thème" value={themePreference} onChange={(event) => chooseTheme(event.target.value)}>
            <option value="system">Système</option>
            <option value="light">Clair</option>
            <option value="dark">Sombre</option>
          </select>
        </label>
        <label className="display-choice">
          HDPI
          <select
            aria-label="Taille de l’interface (HDPI)"
            value={String(displayScale)}
            onChange={(event) => chooseScale(event.target.value)}
          >
            {DISPLAY_SCALES.map((scale) => (
              <option key={scale} value={String(scale)}>
                {Math.round(scale * 100)} %
              </option>
            ))}
          </select>
        </label>
      </header>
      {displayScaleIssue && (
        <p className="display-scale-notice" role="status">
          {displayScaleIssue}
        </p>
      )}
      {!native && !motifsOpen && (
        <div className="preview-banner">
          Mode découverte · explorez les motifs et le projet de démonstration. Le calcul et l’enregistrement nécessitent
          l’application installée.
        </div>
      )}
      <nav className="tabs shell-nav" aria-label="Navigation de l’atelier">
        <div className="shell-place" role="group" aria-label="Lieux">
          <button aria-pressed={!!data && !motifsOpen} onClick={showProjects}>
            <ActionIcon name="open" />
            Projets
          </button>
          <button aria-pressed={motifsOpen} disabled={busy} onClick={() => void showLibrary()}>
            <ActionIcon name="library" />
            Bibliothèque
          </button>
        </div>
        {!motifsOpen && data && (
          <>
            <div className="shell-context" role="group" aria-label="Étapes du projet">
              {JOURNEY_STEPS.map((step) => (
                <button
                  key={step.id}
                  aria-pressed={mode === 'geometry' && journeyStep === step.id}
                  aria-current={mode === 'geometry' && journeyStep === step.id ? 'step' : undefined}
                  onClick={() => goStep(step.id)}
                >
                  <ActionIcon name={step.icon} />
                  {step.label}
                </button>
              ))}
            </div>
            <DropdownMenu>
              <DropdownMenuTrigger aria-pressed={mode !== 'geometry'}>
                <ActionIcon name="tools" />
                Avancé
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-auto min-w-72 max-w-sm">
                <DropdownMenuGroup>
                  <DropdownMenuLabel>Études facultatives</DropdownMenuLabel>
                  {[
                    ['go-mechanics', 'Mécanique'],
                    ['go-results', 'Résultats'],
                    ['go-variants', 'Épaisseurs'],
                  ].map(([id, label]) => (
                    <DropdownMenuItem key={id} onClick={() => runCommand(id)}>
                      {label}
                    </DropdownMenuItem>
                  ))}
                  <DropdownMenuItem disabled={!native || busy} onClick={() => runCommand('workshop-profile')}>
                    Profil atelier et pliage
                  </DropdownMenuItem>
                </DropdownMenuGroup>
              </DropdownMenuContent>
            </DropdownMenu>
          </>
        )}
        {shortWindow &&
          !motifsOpen &&
          data &&
          mode !== 'variants' &&
          !(mode === 'geometry' && journeyStep === 'dossier') && (
            <Sheet open={settingsOpen} onOpenChange={setSettingsOpen}>
              <SheetTrigger>Paramètres</SheetTrigger>
              <SheetContent side="left" className="sm:max-w-md">
                <SheetHeader>
                  <SheetTitle>Paramètres</SheetTitle>
                  <SheetDescription>Réglages du contexte affiché. Fermer ce volet conserve la saisie.</SheetDescription>
                </SheetHeader>
                <div className="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto px-4 pb-6">{parametersColumn}</div>
              </SheetContent>
            </Sheet>
          )}
        <DropdownMenu>
          <DropdownMenuTrigger>
            <ActionIcon name="tools" />
            Outils
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-auto min-w-72 max-w-sm">
            <DropdownMenuGroup>
              <DropdownMenuLabel>Diagnostic</DropdownMenuLabel>
              {diagnosticTools.map((entry) => (
                <DropdownMenuItem key={entry.id} disabled={!entry.enabled} onClick={() => runCommand(entry.id)}>
                  <span>{entry.label}</span>
                </DropdownMenuItem>
              ))}
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            <DropdownMenuGroup>
              <DropdownMenuLabel>Nouveaux projets</DropdownMenuLabel>
              <DropdownMenuItem disabled={!native || busy} onClick={() => void chooseProjectsFolder()}>
                <div className="flex min-w-0 flex-col">
                  <span>Choisir le dossier des projets…</span>
                  <span className="text-xs text-muted-foreground">
                    {projectsFolder || 'Documents/Acier Corten (par défaut)'}
                  </span>
                </div>
              </DropdownMenuItem>
              {projectsFolder && (
                <DropdownMenuItem disabled={busy} onClick={resetProjectsFolder}>
                  <span>Revenir au dossier par défaut</span>
                </DropdownMenuItem>
              )}
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            <DropdownMenuGroup>
              <DropdownMenuLabel>Atelier</DropdownMenuLabel>
              {atelierTools.map((entry) => (
                <DropdownMenuItem key={entry.id} disabled={!entry.enabled} onClick={() => runCommand(entry.id)}>
                  <div className="flex min-w-0 flex-col">
                    <span>{entry.label}</span>
                    {!entry.enabled && entry.reason ? (
                      <span className="text-xs text-muted-foreground">{entry.reason}</span>
                    ) : null}
                  </div>
                </DropdownMenuItem>
              ))}
            </DropdownMenuGroup>
          </DropdownMenuContent>
        </DropdownMenu>
      </nav>
      {capOpen && !shortWindow && (
        <MachineCapabilities
          diagnostic={capabilities}
          native={native}
          diagnosing={diagnosing}
          busy={busy}
          onRefresh={() => void refreshCapabilities()}
        />
      )}
      {capOpen && shortWindow && (
        <Sheet open={capOpen} onOpenChange={setCapOpen}>
          <SheetContent side="right" className="sm:max-w-md">
            <SheetHeader>
              <SheetTitle>Capacités de la machine</SheetTitle>
              <SheetDescription>Diagnostic local. Aucun calcul n’est lancé.</SheetDescription>
            </SheetHeader>
            <div className="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto px-4 pb-6">
              <MachineCapabilities
                diagnostic={capabilities}
                native={native}
                diagnosing={diagnosing}
                busy={busy}
                onRefresh={() => void refreshCapabilities()}
              />
            </div>
          </SheetContent>
        </Sheet>
      )}
      {!issueInParameters && issueBlock}
      {data?.journal_recovery && (
        <div role="status" className="error">
          <strong>
            {data.journal_recovery.state === 'interrupted' ? 'Récupération à terminer' : 'Historique à récupérer'}
          </strong>
          <p>Les fichiers d’origine seront conservés. Une nouvelle revue sera nécessaire.</p>
          {(data.journal_recovery.state === 'interrupted' || data.journal_recovery.can_current) && (
            <button
              disabled={busy}
              onClick={() =>
                perform({
                  operation: 'repair_journal',
                  path: data.path,
                  expected_repair_context: data.journal_recovery.context_sha256,
                  project_copy: 'current',
                })
              }
            >
              <ActionIcon name="reset" />{' '}
              {data.journal_recovery.state === 'interrupted'
                ? 'Terminer la récupération'
                : 'Récupérer le projet affiché'}
            </button>
          )}
          {data.journal_recovery.can_previous && (
            <button
              disabled={busy || unsaved}
              onClick={() =>
                perform({
                  operation: 'repair_journal',
                  path: data.path,
                  expected_repair_context: data.journal_recovery.context_sha256,
                  project_copy: 'previous',
                })
              }
            >
              <ActionIcon name="reset" /> Récupérer la copie précédente
            </button>
          )}
        </div>
      )}
      {data?.pending_command && !data.journal_recovery && (
        <div role="status" className="error">
          <strong>Action interrompue</strong>
          <p>La demande reste conservée. Vérifiez le projet avant de continuer.</p>
          {data.pending_command.can_finish && (
            <button
              onClick={() =>
                perform({
                  operation: 'resolve_command',
                  path: data.path,
                  command_id: data.pending_command.request_id,
                  mode: 'finish',
                })
              }
            >
              Terminer l’enregistrement
            </button>
          )}
          <button
            disabled={data.pending_command.publication_pending}
            onClick={() =>
              perform({
                operation: 'resolve_command',
                path: data.path,
                command_id: data.pending_command.request_id,
                mode: 'abandon',
              })
            }
          >
            Conserver l’état et arrêter la demande
          </button>
        </div>
      )}
      {data?.pending_save &&
        !data.journal_recovery &&
        (!data.pending_command || data.pending_command.publication_pending) && (
          <div role="status" className="error">
            <strong>Écriture en attente</strong>
            <details>
              <summary>Détails</summary>
              <span>{data.pending_save}</span>
            </details>
            <button onClick={() => perform({ operation: 'resume_pending_project', path: data.path })}>
              Reprendre explicitement
            </button>
          </div>
        )}
      {data && workshopOpen && (
        <WorkshopProfile
          key={data.path}
          path={data.path}
          perform={perform}
          error={error}
          initialField={workshopField}
          onClose={() => setWorkshopOpen(false)}
        />
      )}
      {data && dossierBending && dossierBending.path === data.path && (
        <Suspense fallback={<p role="status">Chargement du pliage…</p>}>
          <WorkshopBending
            data={dossierBending.view}
            project={{ snapshot: data, native, busy, unsaved, perform }}
            materialName={data.project.mechanical.material.name}
            onClose={() => setDossierBending(null)}
          />
        </Suspense>
      )}
      <CuttingPromptWorkflow
        open={cuttingOpen}
        onClose={() => setCuttingOpen(false)}
        native={native}
        busy={busy}
        error={error}
        settings={config?.settings}
        path={data?.path}
        perform={perform}
        onCreate={createGenerated}
      />
      {data && config && (
        <SettingsRecovery
          key={data.path}
          data={data}
          config={config}
          unsaved={unsaved}
          native={native}
          busy={busy}
          request={background}
          onRestore={(values) => {
            setConfig({ ...structuredClone(data.project), ...values });
            setUnsaved(true);
            setProposal(null);
            setLivePreview(null);
            goStep('motif');
            setMotifsOpen(false);
          }}
        />
      )}
      {motifsOpen || !data || !config ? (
        <LibraryView
          session={librarySession}
          onSessionChange={setLibrarySession}
          native={native}
          busy={busy}
          onPick={(id, options) => void startMotif(id, options)}
          onImport={addMotif}
          onPrompt={() => runCommand('cutting-prompt')}
          onClose={data ? () => setMotifsOpen(false) : undefined}
          drafts={drafts}
          preparations={preparations}
          unreadableCreations={unreadableCreations}
          unsaved={unsaved}
          perform={perform}
          onRefreshDrafts={() => void showLibrary()}
          onOpenDraft={(path) => void resumeDraft(path)}
          onDemo={() => void demo()}
          onVariantDemo={() => void demo('variants')}
          onLimitsDemo={() => void demo('limits')}
          onRamuresDemo={onRamuresStudy}
        />
      ) : (
        <main
          className={'workspace mode-' + mode + (resizablePanels ? ' has-panel-widths' : '')}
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
              onQuantityDraftChange={onQuantityDraftChange}
              data={data}
              settings={settings!}
              exportState={exportState}
              packagePanelsReady={packagePanelsReady}
              packageQuantity={packageQuantity}
              packageQuantityReady={packageQuantityReady}
              quantityIssue={packageQuantityIssue}
              setPackageQuantity={setPackageQuantity}
              unsaved={unsaved}
              perform={perform}
              onCutting={(index) => {
                goStep('cutting');
                if (index) setPanel(index);
              }}
              onWorkshop={(field = 'workshop') => {
                setWorkshopField(field);
                setWorkshopOpen(true);
              }}
              onBending={(index) => {
                void perform({ operation: 'view_3d', path: data.path, panel: index }).then((result) => {
                  if (result) setDossierBending({ path: data.path, view: result as ViewData });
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
          ) : (
            <>
              {!shortWindow && parametersColumn}

              {wideLayout && !shortWindow && (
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
                                    (!config.source_versions ||
                                      config.source_cursor >= config.source_versions.length - 1)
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
                          void perform({ operation: 'undo', path: data.path });
                        },
                        onRedo: () => {
                          void perform({ operation: 'redo', path: data.path });
                        },
                        exportState,
                        exportPanel,
                        onDossier: () => goStep('dossier'),
                        onInspect: inspectImport,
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
                latest={latest}
                summary={summary}
                unfinished={unfinished}
                visibleScene={visibleScene}
                sceneError={sceneError}
                retrySceneButton={retrySceneButton}
                sceneKey={sceneKey}
                mechanics={mechanics}
                drawn={drawn}
                selected={selected}
                catalogueSource={catalogueSource}
                showDifferences={showDifferences}
                differences={differences}
                finding={finding}
                correctionsOpen={mode === 'geometry' && journeyStep === 'cutting' && correctionsOpen}
                correction={correction}
                points={points}
                native={native}
                busy={busy}
                setLivePreview={setLivePreview}
                setPoints={setPoints}
                perform={perform}
                setProposal={setProposal}
                setShowProposal={setShowProposal}
                platesConfig={platesConfig}
                platesMotif={platesMotif}
              />
              {wideLayout && !shortWindow && (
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
              <aside className="inspection">
                {mode === 'results' ? (
                  <ResultsInspection
                    panel={panel}
                    latest={latest}
                    unsaved={unsaved}
                    summary={summary}
                    view={view}
                    results={results}
                    native={native}
                    setError={setError}
                    historyOpen={historyOpen}
                    setHistoryOpen={setHistoryOpen}
                    data={data}
                    sceneRun={sceneRun}
                    busy={busy}
                    setRunChoice={setRunChoice}
                    setView={setView}
                  />
                ) : (
                  <GeometryInspection
                    selected={selected}
                    original={original}
                    native={native}
                    busy={busy}
                    usable={usable}
                    proposal={proposal}
                    livePreview={livePreview}
                    prepareBridges={prepareBridges}
                    mode={mode}
                    finding={finding}
                    setFinding={setFinding}
                    setView={setView}
                    prepareBridge={prepareBridge}
                    setError={setError}
                  />
                )}
              </aside>
            </>
          )}
        </main>
      )}
      {palette && <CommandPalette commands={commandList} onRun={runCommand} onClose={closePalette} />}
      {importPreviewOpen && data && config && (
        <ImportPreviewDialog
          data={data}
          config={config}
          panel={panel}
          setPanel={setPanel}
          edit={edit}
          busy={busy}
          perform={perform}
          error={error}
          returnTo={journeyStep === 'cutting' ? 'cutting' : 'motif'}
          onFrame={framingAvailable ? frameImport : undefined}
          frameDisabled={unsaved || unconfirmedProject}
          onApplied={() => {
            setImportPreviewOpen(false);
            goStep('cutting');
          }}
          onClose={() => setImportPreviewOpen(false)}
        />
      )}
      {variantDialog && data && (
        <ProjectVariantDialog
          name={data.project.name}
          busy={busy}
          error={error}
          onCreate={(name) => void duplicateProject(name)}
          onClose={() => setVariantDialog(false)}
        />
      )}
      {framingOpen && data && framingAvailable && framingSource && (
        <ImportFramingDialog
          key={`${data.path}:${data.project.source.sha256}`}
          input={framingSource}
          thickness={data.project.settings.thickness_mm}
          base={{ path: data.path, updated_utc: data.project.updated_utc, source_sha256: data.project.source.sha256 }}
          dimensions={{
            panel_width_mm: data.project.settings.panel_width_mm,
            panel_height_mm: data.project.settings.panel_height_mm,
            panels: data.project.settings.panels,
            gap_mm: data.project.settings.gap_mm,
          }}
          saved={activeFraming?.options}
          busy={busy}
          error={error}
          onClose={() => setFramingOpen(false)}
          onApply={applyFraming}
        />
      )}
      {debugOpen && <DebugPanel onClose={() => setDebugOpen(false)} />}
      <footer className="statusbar">
        <div role="status" aria-live="polite" data-journey-status={footerStatus.tone}>
          <span className={busy ? 'pulse' : ''}>●</span>
          {footerStatus.text}
        </div>
        {busy && (
          <button
            onClick={() =>
              cancel()
                .then((ack) => {
                  const message = cancellationMessage(ack);
                  if (message) setMessages((m) => [...m, message]);
                })
                .catch((e) => setError(String(e)))
            }
          >
            Annuler
          </button>
        )}
        <span>Pour revue et devis</span>
        <details className="status-details">
          <summary>Détails</summary>
          {messages.length > 0 && (
            <ul>
              {messages.map((message, index) => (
                <li key={index}>{message}</li>
              ))}
            </ul>
          )}
          <p>Application expérimentale. Qualification physique non évaluée.</p>
          <button onClick={() => setDebugOpen(true)}>Ouvrir le journal</button>
        </details>
      </footer>
    </div>
  );
}
