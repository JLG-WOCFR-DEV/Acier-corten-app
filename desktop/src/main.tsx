import React, { useEffect, useState, useRef, lazy, Suspense } from 'react';
import { ActionIcon } from './ActionIcon';
import { createRoot } from 'react-dom/client';
import { invoke, isTauri } from '@tauri-apps/api/core';
import { useWorker } from './hooks/useWorker';
import { useProject } from './hooks/useProject';
import type { ProjectContext } from './projectSession';
import { open, save as saveDialog } from '@tauri-apps/plugin-dialog';
import './theme/atelier.css';
import './style.css';
import './view3d.css';
import './workbench.css';
import { calculationJournal, displayedCalculationChoice, historyReason, outcomeView } from './cancellationDisplay';
import { viewSceneKey } from './view3dChrome';
import {
  loadThemePreference,
  readThemePreference,
  resolveTheme,
  saveThemePreference,
  sceneReadOperation,
  targetInsideDialog,
  themeTracksSystem,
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
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from '@/components/ui/sheet';
import type { ViewData } from './plateGeometry';
import AssessmentCard, { assessmentTitle } from './ModelAssessment';
import NumericalStatus from './NumericalStatus';
import VariantStudyPanel from './VariantStudyPanel';
import CorrectionOverlay from './CorrectionOverlay';
import { proposalMatches } from './correctionGesture';
import RecipePanel from './RecipePanel';
import CommandPalette from './CommandPalette';
import MotifGallery, { type Draft } from './MotifGallery';
import StudyPreview from './StudyPreview';
import { motifCatalog, motifImage } from './motifLibrary';
import DebugPanel from './DebugPanel';
import { recordDebug } from './debugLog';
import {
  type Command,
  PANEL_BREAKPOINT,
  clampPanelWidth,
  fitPanelWidths,
  isTypingTarget,
  readPanelWidths,
} from './commands';
import {
  UNSAVED_MESSAGE,
  acceptSceneResponse,
  configurationReady,
  displayedScene,
  explicitSaveBlock,
  geometryViewMessage,
  resultContext,
} from './sessionState';
import ResultDrawing from './ResultDrawing';
import { presentCalculation } from './resultPresentation';
import type { MotifOptions } from './motifProperties';
import { libraryOpenRequest, motifDraftRequest, reopenDraftRequest } from './motifLibraryQuery';
import { recoveryActions } from './recoveryActions';
import { parseError, operationIssue, runIssue, errorMessage } from './actionableError';
import {
  ADVANCED_CALCUL_LABEL,
  CONFIGURATION_GROUPS,
  dimensionMessage,
  formIssuePlace,
  isProportionRefusal,
  launchSummary,
  proportionNotice,
  readConfigurationNumber,
  referencePanelSize,
  resourceLimitText,
  restoredDraft,
  restoredProportions,
} from './configurationForm';
import IssueNotice from './IssueNotice';
import SettingsRecovery from './SettingsRecovery';
import MachineCapabilities from './MachineCapabilities';
import View3DBoundary from './View3DBoundary';
import ProjectVariantDialog from './ProjectVariantDialog';
import WorkshopProfile from './WorkshopProfile';
import CuttingPromptWorkflow from './CuttingPromptWorkflow';
import type { CuttingSpec } from './cuttingPrompt';
import { cuttingFindingTitle } from './cuttingPrompt';
import { cuttingReadiness } from './cuttingReadiness';
import { createDiagnosticRefresh, emptyDiagnostic, runtimeDiagnostic } from './machineCapabilities';
const Plate3D = lazy(() => import('./Plate3D'));

type Data = Record<string, any>;
const number = (v: unknown, digits = 4) =>
  typeof v === 'number' && Number.isFinite(v)
    ? new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: digits }).format(v)
    : '—';
const status: Record<string, string> = {
  completed: 'Terminé',
  failed: 'Échoué',
  cancelled: 'Annulé',
  timed_out: 'Délai dépassé',
  running: 'En cours',
  not_evaluated: 'Non évalué',
  satisfactory: 'Satisfaisant',
  insufficient: 'Insuffisant',
  not_converged: 'Non convergé',
};
const runStatus = (run: Data) =>
  run.read_error ? 'Preuve refusée' : (status[run.execution_status] ?? run.execution_status);
const svgImage = (svg: string) =>
  'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg.replaceAll('fill="black"', 'fill="#8e5338"'));
function Field({
  label,
  value,
  onChange,
  unit,
  min,
  step = 'any',
  required = false,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  unit?: string;
  min?: number;
  step?: string;
  required?: boolean;
}) {
  const message = dimensionMessage(value, required, min);
  const described = message ? `champ-${label.replace(/[^\p{L}\p{N}]+/gu, '-')}` : undefined;
  return (
    <label className="field">
      <span>{label}</span>
      <div>
        <input
          type="number"
          aria-invalid={message ? true : undefined}
          aria-describedby={described}
          value={Number.isFinite(value) ? value : ''}
          min={min}
          step={step}
          onChange={(event) => {
            const read = readConfigurationNumber(event.target.valueAsNumber);
            onChange(read === null ? Number.NaN : read);
          }}
        />
        {unit && <small>{unit}</small>}
      </div>
      {message && (
        <p className="field-error" id={described} role="alert">
          {message}
        </p>
      )}
    </label>
  );
}
function App({ onRamuresStudy, active }: { onRamuresStudy: () => void; active: boolean }) {
  const projectState = useProject();
  const { data, config, unsaved, setConfig, setUnsaved } = projectState;
  const [mode, setMode] = useState('geometry'),
    [panel, setPanel] = useState(1);
  const [workshopOpen, setWorkshopOpen] = useState(false);
  const [cuttingOpen, setCuttingOpen] = useState(false);
  const [error, setError] = useState(''),
    [messages, setMessages] = useState<string[]>([]),
    [solver, setSolver] = useState('aster'),
    [study, setStudy] = useState(true),
    [recoveryPath, setRecoveryPath] = useState('');
  const [finding, setFinding] = useState<Data | null>(null),
    [capOpen, setCapOpen] = useState(false);
  const [proposal, setProposal] = useState<Data | null>(null),
    [showProposal, setShowProposal] = useState(true),
    [livePreview, setLivePreview] = useState<Data | null>(null);
  const [showDifferences, setShowDifferences] = useState(false),
    [packageQuantity, setPackageQuantity] = useState(1);
  const [correctionsOpen, setCorrectionsOpen] = useState(false);
  const [contourTolerance, setContourTolerance] = useState(0.05);
  const [correction, setCorrection] = useState('bridge'),
    [points, setPoints] = useState({ x: 40, y: 80, x2: 70, y2: 80, width: 8, radius: 30, amount: 3 });
  const [view, setView] = useState('3d'),
    [runChoice, setRunChoice] = useState(''),
    [palette, setPalette] = useState(false),
    [debugOpen, setDebugOpen] = useState(false),
    [motifsOpen, setMotifsOpen] = useState(true);
  const [themePreference, setThemePreference] = useState<ThemePreference>(() =>
    loadThemePreference(typeof localStorage === 'undefined' ? null : localStorage),
  );
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [variantDialog, setVariantDialog] = useState(false);
  const paletteReturn = useRef<HTMLElement | null>(null),
    paletteOpen = useRef(false);
  const [panelWidths, setPanelWidths] = useState(() => {
    let stored: string | null = null;
    try {
      stored = localStorage.getItem('oxypanel.panels');
    } catch {
      stored = null;
    }
    return readPanelWidths(stored, typeof window === 'undefined' ? 1400 : window.innerWidth);
  });
  const [wideLayout, setWideLayout] = useState(
    () => typeof window !== 'undefined' && window.innerWidth >= PANEL_BREAKPOINT,
  );
  const [shortWindow, setShortWindow] = useState(
    () => typeof window !== 'undefined' && isShortWindow(window.innerHeight),
  );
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
    setMotifsOpen(false);
    if (!data) setMode(value.runs.length ? 'results' : 'geometry');
    setProposal(null);
    setLivePreview(null);
    setPanel((p) => Math.min(p, value.project.settings.panels));
    return true;
  }
  const { busy, perform, background, cancel } = useWorker(native, {
    capture: projectState.capture,
    current: projectState.matches,
    start: (payload) => {
      setError('');
      setMessages([]);
      recordDebug('info', `${String(payload.operation ?? 'opération')} demandé`);
    },
    result: (response, payload, context) => {
      const operation = String(payload.operation ?? 'opération');
      if (response.project && !adopt(response, context)) {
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
      recordDebug('error', `${String(payload.operation ?? 'opération')} : ${errorMessage(error)}`);
      setRecoveryPath(typeof payload.path === 'string' ? payload.path : '');
      setError(String(error));
    },
    progress: (data) => setMessages((messages) => [...messages.slice(-30), String(data.message ?? data.stage)]),
  });
  const [diagnosticState, setDiagnosticState] = useState(emptyDiagnostic);
  const capabilities = diagnosticState.diagnostic,
    diagnosing = diagnosticState.phase === 'loading';
  const diagnosisProbe = useRef<() => Promise<Data | undefined>>(() => perform({ operation: 'doctor' }));
  diagnosisProbe.current = () =>
    runtimeDiagnostic(
      () => perform({ operation: 'doctor' }),
      () => invoke('runtime_identity'),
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
          if (library) setDrafts(library.drafts);
          const path = await invoke<string | null>('initial_project');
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
      const short = isShortWindow(window.innerHeight);
      setWideLayout(window.innerWidth >= PANEL_BREAKPOINT);
      setShortWindow(short);
      if (!short) setSettingsOpen(false);
      setPanelWidths((current) => fitPanelWidths(current, window.innerWidth));
    };
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);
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
    if (!active || variantDialog || workshopOpen || cuttingOpen) return;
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
        if (event.key === '1') go('geometry');
        if (event.key === '2') go('mechanics');
        if (event.key === '3') go('results');
        if (event.key === '4') go('variants');
      }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [active, variantDialog, workshopOpen, cuttingOpen, motifsOpen, !!data]);
  function closePalette() {
    setPalette(false);
    paletteReturn.current?.focus();
  }
  paletteOpen.current = palette;
  function runCommand(id: string) {
    if (id === 'go-geometry') {
      setMode('geometry');
      setView('2d');
    }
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
        { ...current, [role]: clampPanelWidth(current[role] + delta, window.innerWidth, role) },
        window.innerWidth,
      );
      try {
        localStorage.setItem('oxypanel.panels', JSON.stringify(next));
      } catch {}
      return next;
    });
  }
  function beginDrag(role: 'parameters' | 'inspection', event: React.PointerEvent) {
    event.preventDefault();
    const start = event.clientX,
      initial = panelWidths[role];
    function move(pointer: PointerEvent) {
      const delta = role === 'parameters' ? pointer.clientX - start : start - pointer.clientX;
      setPanelWidths((current) => {
        const next = fitPanelWidths(
          { ...current, [role]: clampPanelWidth(initial + delta, window.innerWidth, role) },
          window.innerWidth,
        );
        try {
          localStorage.setItem('oxypanel.panels', JSON.stringify(next));
        } catch {
          /* navigation privée */
        }
        return next;
      });
    }
    function up() {
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
    }
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
  }
  const edit = (section: string, key: string, value: any) => {
    setConfig((c) => (c ? { ...c, [section]: { ...c[section], [key]: value } } : null));
    setUnsaved(true);
  };
  function chooseTheme(value: string) {
    const next = readThemePreference(value);
    if (next !== value) return;
    setThemePreference(next);
    saveThemePreference(typeof localStorage === 'undefined' ? null : localStorage, next);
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
    const parent = await open({
      directory: true,
      multiple: false,
      title: 'Choisir le dossier parent du nouveau projet',
    });
    if (typeof parent !== 'string') return;
    const name = 'Acier-Corten-' + new Date().toISOString().replace(/[:.]/g, '-');
    await perform({ operation: 'new_project', source, path: parent + '/' + name });
    setMode('geometry');
    setView('2d');
  }
  async function showLibrary() {
    setMotifsOpen(true);
    if (native) {
      const response = await perform(libraryOpenRequest());
      if (response) setDrafts(response.drafts);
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
      setMode('geometry');
      setView('2d');
      setMessages(['Copie enregistrée localement. Vous pouvez régler les dimensions puis analyser le motif.']);
    }
  }
  async function resumeDraft(path: string) {
    if (!requireSaved()) return;
    const response = await perform(reopenDraftRequest(path));
    if (response) {
      setMode('geometry');
      setView('2d');
    }
  }
  async function demo(kind: 'limits' | 'variants' = 'limits') {
    const context = projectState.beginSelection();
    try {
      const response = await fetch(kind === 'variants' ? '/preview-variants.json' : '/preview-project.json');
      if (!response.ok) throw new Error('Projet de démonstration indisponible.');
      const value = await response.json();
      if (!adopt(value, context)) return;
      setMode(kind === 'variants' ? 'variants' : value.runs.length ? 'results' : 'geometry');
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
    setMode('geometry');
    setView('2d');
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
  function requireSaved() {
    const block = explicitSaveBlock(unsaved);
    if (block) setError(block);
    return !block;
  }
  async function analyze() {
    if (!requireSaved()) return;
    await perform({ operation: 'analyze', path: data!.path });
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
    const path = data.path,
      expected_revision = data.project.active_revision,
      quantity = packageQuantity;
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
        quantity,
      });
      if (response)
        setMessages([
          `Dossier atelier exporté et archive vérifiée : ${response.file}. ${response.panels} panneau(x), quantité ${response.quantity_per_panel} par panneau. Revue fournisseur à confirmer.`,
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
    setView('2d');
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
    setView('2d');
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
      setMode('geometry');
      setView('2d');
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
      ? { ...original, preview_svg: livePreview.preview_svg }
      : mode === 'geometry' && proposal && showProposal && proposalCurrent
        ? { ...original, ...proposal.after, preview_svg: proposal.preview_svg }
        : original;
  const settings = config?.settings,
    mechanics = config?.mechanical;
  const parsedIssue = error ? parseError(error) : null;
  const issueInParameters =
    !!parsedIssue && !!data && !motifsOpen && formIssuePlace(parsedIssue.operation) === 'parameters';
  const proportionReference = referencePanelSize(
    data?.project.revisions,
    catalogueSource ? { widthMm: catalogueSource.panelWidthMm, heightMm: catalogueSource.panelHeightMm } : null,
  );
  const proportions = settings
    ? proportionNotice(
        Number.isFinite(settings.panel_width_mm) ? settings.panel_width_mm : null,
        Number.isFinite(settings.panel_height_mm) ? settings.panel_height_mm : null,
        proportionReference,
        parsedIssue && isProportionRefusal(parsedIssue.message) ? parsedIssue.message : null,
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
  const issueBlock = error ? (
    <IssueNotice alert issue={operationIssue(error)}>
      {recoveryPath &&
        recoveryActions(errorMessage(error)).map((action) => (
          <button key={action} onClick={() => perform({ operation: action, path: recoveryPath })}>
            {action === 'recover_project' ? 'Restaurer la copie validée' : 'Reprendre l’écriture en attente'}
          </button>
        ))}
      <button onClick={() => setDebugOpen(true)}>Consulter le journal</button>
      <button onClick={() => setError('')}>Fermer</button>
    </IssueNotice>
  ) : null;
  const drawn = data?.project.revisions.find((r: Data) => r.id === data?.project.active_revision)?.settings ?? settings;
  const usable = configurationReady(
    !!data?.project.dirty,
    unsaved,
    !!data?.project.active_revision,
    data?.panels.length ?? 0,
  );
  const packagePanelsReady =
    !!data?.panels?.length &&
    data.panels.every((p: Data) => p.geometry_status !== 'rejected' && p.dxf_roundtrip?.passed);
  const packageQuantityReady = Number.isInteger(packageQuantity) && packageQuantity >= 1 && packageQuantity <= 999;
  const exportState = cuttingReadiness({
    native,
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
  const sceneKey = data
    ? viewSceneKey(String(data.path ?? ''), String(data.project.updated_utc ?? ''), panel, sceneRun?.id ?? 'geometry')
    : '';
  const sceneRequest = useRef('');
  const visibleScene = displayedScene(scene, sceneKey);
  useEffect(() => {
    const stressMap = !sceneRun || (sceneRun.data?.execution_status ?? sceneRun.execution_status) === 'completed';
    const wantsScene = sceneReadOperation({
      mode: mode as 'geometry' | 'mechanics' | 'results' | 'variants',
      view: view as '2d' | '3d',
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
  const primary = shellPrimary({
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
    {
      id: 'go-geometry',
      label: 'Motif et géométrie',
      shortcut: 'Alt+1',
      enabled: !!data,
      reason: data ? '' : 'Ouvrez un projet.',
    },
    {
      id: 'go-mechanics',
      label: 'Configuration mécanique',
      shortcut: 'Alt+2',
      enabled: !!data,
      reason: data ? '' : 'Ouvrez un projet.',
    },
    {
      id: 'go-results',
      label: 'Résultats et historique',
      shortcut: 'Alt+3',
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
      label: 'Créer un motif avec ChatGPT',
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
          <span>{mode === 'results' ? 'mm · N · MPa' : 'mm · MPa · m/s² · kg/m³'}</span>
        </div>
        {unsaved && mode !== 'results' && (
          <p className="form-unsaved" role="status">
            Valeurs affichées non enregistrées. Enregistrer les conserve. Abandonner revient au projet enregistré.
          </p>
        )}
        {issueInParameters && issueBlock}
        {mode === 'results' ? (
          <>
            <h2>Le calcul affiché</h2>
            <p className="helper">Les valeurs appartiennent à la révision sélectionnée.</p>{' '}
            {mode === 'results' && (
              <select
                className="view3d-source"
                aria-label="Calcul affiché"
                value={sceneRun?.id ?? 'geometry'}
                onChange={(e) => setRunChoice(e.target.value)}
              >
                <option value="geometry">Géométrie analysée · sans contraintes</option>
                {panelRuns.map((r: Data) => (
                  <option value={r.id} key={r.id}>
                    {r.solver} · t {number(r.data?.case?.thickness_mm)} mm ·{' '}
                    {new Date(r.created_utc).toLocaleString('fr-FR')} · {resultContext(!!r.current, unsaved).short} ·{' '}
                    {runStatus(r)}
                  </option>
                ))}
              </select>
            )}
            <dl>
              <dt>Épaisseur calculée</dt>
              <dd>{number(summary.thicknessMm)} mm</dd>
              <dt>Masse du métal</dt>
              <dd>{number(summary.massKg)} kg</dd>
              <dt>Poids de référence</dt>
              <dd>{number(summary.weightN)} N</dd>
              <dt>Solveur</dt>
              <dd>{latest?.solver ?? '—'}</dd>
            </dl>
            <p className="helper">
              Poids de référence à 9,80665 m/s², hors cadre et fixations. Il n’ajoute aucune charge au calcul.
            </p>
            {latest && (
              <details>
                <summary>Identité et poids propre appliqué</summary>
                <dl>
                  <dt>Calcul</dt>
                  <dd className="result-identifier">{summary.id}</dd>
                  <dt>Révision calculée</dt>
                  <dd className="result-identifier">{summary.revision ?? 'Non renseignée'}</dd>
                  <dt>Poids propre [X, Y, Z]</dt>
                  <dd>
                    {summary.gravityForceN
                      ? summary.gravityForceN.map((v) => number(v)).join(' ; ') + ' N'
                      : 'Non disponible'}
                  </dd>
                </dl>
              </details>
            )}
            <button
              className="full"
              onClick={() => {
                setMode('mechanics');
                setView('2d');
              }}
            >
              Modifier le cas mécanique
            </button>
            <details>
              <summary>Hypothèses et limites</summary>
              <AssessmentCard value={results?.model_assessment} />
            </details>
          </>
        ) : mode === 'geometry' ? (
          <>
            <section className="form-group" data-form-group="dimensions" aria-labelledby="group-dimensions">
              <h2 id="group-dimensions">{CONFIGURATION_GROUPS[0]}</h2>
              <div className="form-pair">
                <Field
                  required
                  label="Largeur / panneau"
                  value={settings.panel_width_mm}
                  unit="mm"
                  min={1}
                  onChange={(v) => edit('settings', 'panel_width_mm', v)}
                />
                <Field
                  required
                  label="Hauteur"
                  value={settings.panel_height_mm}
                  unit="mm"
                  min={1}
                  onChange={(v) => edit('settings', 'panel_height_mm', v)}
                />
              </div>
              {proportions && (
                <div className="proportion-notice" role="alert">
                  <p>{proportions.text}</p>
                  {proportions.restore && (
                    <button type="button" onClick={restoreProportions}>
                      Rétablir les proportions
                    </button>
                  )}
                </div>
              )}
              <div className="form-pair">
                <label className="field">
                  <span>Panneaux</span>
                  <select value={settings.panels} onChange={(e) => edit('settings', 'panels', Number(e.target.value))}>
                    {[1, 2, 3].map((n) => (
                      <option key={n}>{n}</option>
                    ))}
                  </select>
                </label>
                <Field
                  required
                  label="Intervalle"
                  value={settings.gap_mm}
                  unit="mm"
                  min={0}
                  onChange={(v) => edit('settings', 'gap_mm', v)}
                />
              </div>
              <Field
                required
                label="Épaisseur"
                value={settings.thickness_mm}
                unit="mm"
                min={0.1}
                onChange={(v) => edit('settings', 'thickness_mm', v)}
              />
            </section>
            {/\.(png|jpe?g)$/i.test(data.project.source.original_name) && (
              <>
                {' '}
                <div className="divider" />
                <h2>Lecture du motif</h2>
                <p className="helper">
                  Les zones remplies représentent le métal conservé. Les réglages ci-dessous concernent les images
                  PNG/JPEG.
                </p>
                <Field
                  required
                  label="Seuil de vectorisation"
                  value={config.raster.threshold}
                  min={1}
                  step="1"
                  onChange={(v) => edit('raster', 'threshold', v)}
                />
                <label className="check">
                  <input
                    type="checkbox"
                    checked={config.raster.invert}
                    onChange={(e) => edit('raster', 'invert', e.target.checked)}
                  />
                  Inverser métal et vide
                </label>
              </>
            )}
            {data.original_image && (
              <details>
                <summary>Comparer à l’image maîtresse originale</summary>
                <img
                  src={data.original_image}
                  alt="Image importée avant vectorisation, composition complète"
                  style={{ width: '100%', marginTop: 12 }}
                />
                <p className="helper">
                  L’aperçu central montre le panneau vectorisé. Cette image est la composition originale complète.
                </p>
              </details>
            )}
            <button className="primary full" disabled={busy || !native || unsaved} onClick={analyze}>
              Analyser la géométrie →
            </button>
            <p className="helper">Une analyse crée une nouvelle révision. Les dessins précédents restent conservés.</p>
            <section className="export-readiness" aria-label="Préparation de l’export" role="status" aria-live="polite">
              <span className={'badge ' + exportState.tone}>{exportState.title}</span>
              <p className="helper">{exportState.next}</p>
              <div className="export-actions">
                <button className="full" disabled={!exportState.canExport} onClick={() => void exportPanel('dxf')}>
                  Exporter le DXF du panneau {panel}…
                </button>
                <button className="full" disabled={!exportState.canExport} onClick={() => void exportPanel('svg')}>
                  Exporter le SVG corrigé…
                </button>
              </div>
              <Field
                label="Quantité par panneau"
                value={packageQuantity}
                min={1}
                step="1"
                onChange={setPackageQuantity}
              />
              {!packageQuantityReady && <p className="helper">Saisissez un entier de 1 à 999.</p>}
              <button
                className="full"
                disabled={!exportState.canExport || !packagePanelsReady || !packageQuantityReady}
                onClick={() => void exportCuttingPackage()}
              >
                Exporter le dossier atelier ZIP…
              </button>
              {!packagePanelsReady && exportState.canExport && (
                <p className="helper">Le dossier ZIP exige le contrôle et la relecture DXF de tous les panneaux.</p>
              )}
              <p className="helper">
                Tous les panneaux, fichiers relus, quantités, brief et profil atelier pour revue et devis.
              </p>
            </section>
            <p className="helper">
              DXF en mm, contours fermés sur le calque CUT. Appliquez les propositions avant l’export ; les observations
              et règles atelier restent à examiner.
            </p>
            <details open={correctionsOpen} onToggle={(event) => setCorrectionsOpen(event.currentTarget.open)}>
              <summary>Corrections réversibles</summary>
              <label className="field">
                <span>Proposition</span>
                <select
                  value={correction}
                  onChange={(e) => {
                    setCorrection(e.target.value);
                    setProposal(null);
                    setLivePreview(null);
                  }}
                >
                  <option value="bridge">Ajouter un pont</option>
                  <option value="bridge_group">Relier tous les îlots</option>
                  <option value="thicken">Épaissir le métal dans le plan</option>
                  <option value="remove_hole">Supprimer un évidement</option>
                  <option value="simplify_contours">Simplifier les petits segments du contour</option>
                </select>
              </label>
              <p className="helper">
                Positions dans le dessin : X vers la droite, Y vers le bas. Une proposition reste un aperçu jusqu’à son
                application.
              </p>
              {correction === 'bridge_group' ? (
                <>
                  <Field
                    label="Largeur des ponts"
                    value={points.width}
                    unit="mm"
                    onChange={(v) => setPoints((p) => ({ ...p, width: v }))}
                  />
                  <p className="helper">
                    Jusqu’à 64 ponts, préparés ensemble. Vérifiez chaque liaison ; une application crée une seule
                    révision et peut être annulée.
                  </p>
                </>
              ) : correction === 'simplify_contours' ? (
                <>
                  <Field
                    label="Tolérance du contour"
                    value={contourTolerance}
                    unit="mm"
                    min={0.001}
                    step="0.001"
                    onChange={(v) => {
                      setContourTolerance(v);
                      setProposal(null);
                      setLivePreview(null);
                    }}
                  />
                  <p className="helper">
                    Sur le panneau entier, entre 0,001 et 0,15 mm. Les régions, évidements et dimensions doivent être
                    conservés. Examinez le métal ajouté et retiré avant application ; aucun résultat mécanique n’est
                    transféré.
                  </p>
                </>
              ) : (
                <div className="form-pair">
                  <Field
                    label="Point X"
                    value={points.x}
                    unit="mm"
                    onChange={(v) => setPoints((p) => ({ ...p, x: v }))}
                  />
                  <Field
                    label="Point Y"
                    value={points.y}
                    unit="mm"
                    onChange={(v) => setPoints((p) => ({ ...p, y: v }))}
                  />
                </div>
              )}
              {correction === 'bridge' && (
                <>
                  <div className="form-pair">
                    <Field
                      label="Arrivée X"
                      value={points.x2}
                      unit="mm"
                      onChange={(v) => setPoints((p) => ({ ...p, x2: v }))}
                    />
                    <Field
                      label="Arrivée Y"
                      value={points.y2}
                      unit="mm"
                      onChange={(v) => setPoints((p) => ({ ...p, y2: v }))}
                    />
                  </div>
                  <Field
                    label="Largeur du pont"
                    value={points.width}
                    unit="mm"
                    onChange={(v) => setPoints((p) => ({ ...p, width: v }))}
                  />
                </>
              )}
              {correction === 'thicken' && (
                <>
                  <Field
                    label="Rayon de la zone"
                    value={points.radius}
                    unit="mm"
                    onChange={(v) => setPoints((p) => ({ ...p, radius: v }))}
                  />
                  <Field
                    label="Ajout dans le plan"
                    value={points.amount}
                    unit="mm"
                    onChange={(v) => setPoints((p) => ({ ...p, amount: v }))}
                  />
                </>
              )}
              <button className="full" disabled={!native || busy || !usable} onClick={() => void previewCorrection()}>
                Prévisualiser la proposition
              </button>
              {proposal && (
                <>
                  {proposal.operation === 'bridge_group' && (
                    <ol className="bridge-plan" aria-label="Ponts proposés">
                      {proposal.parameters.bridges.map((bridge: Data, i: number) => (
                        <li key={i}>
                          Pont {i + 1} · {number(bridge.width_mm)} mm · (
                          {bridge.start.map((v: number) => number(v)).join(' ; ')}) → (
                          {bridge.end.map((v: number) => number(v)).join(' ; ')})
                        </li>
                      ))}
                    </ol>
                  )}
                  <button
                    className="full"
                    disabled={busy}
                    onClick={() => {
                      setProposal(null);
                      setLivePreview(null);
                      setFinding(null);
                    }}
                  >
                    Abandonner la proposition
                  </button>
                  <p className="helper">
                    Métal ajouté : {number(proposal.added_metal_mm2)} mm² ; retiré :{' '}
                    {number(proposal.removed_metal_mm2)} mm². Régions : {proposal.before.metrics.metal_components} →{' '}
                    {proposal.after.metrics.metal_components}.
                  </p>
                  {proposal.change_metrics && (
                    <p className="helper">
                      Écart mesuré du contour : {number(proposal.change_metrics.boundary_deviation_mm, 5)} mm. Sommets :{' '}
                      {proposal.change_metrics.vertices_before} → {proposal.change_metrics.vertices_after}.
                    </p>
                  )}
                  <label className="check">
                    <input
                      type="checkbox"
                      checked={showDifferences}
                      onChange={(e) => setShowDifferences(e.target.checked)}
                    />
                    Montrer le métal ajouté et retiré
                  </label>
                  <label className="check">
                    <input type="checkbox" checked={showProposal} onChange={(e) => setShowProposal(e.target.checked)} />
                    Afficher après correction
                  </label>
                  <button
                    className="primary full"
                    disabled={!native || busy || !usable || !proposalCurrent}
                    onClick={() => perform({ operation: 'apply_correction', path: data.path, proposal: proposal.id })}
                  >
                    Appliquer et réanalyser
                  </button>
                </>
              )}
              <div className="form-pair action-pair">
                <button
                  disabled={!native || busy || unsaved || !(config.source_cursor > 0)}
                  onClick={() => perform({ operation: 'undo', path: data.path })}
                >
                  Annuler
                </button>
                <button
                  disabled={
                    !native ||
                    busy ||
                    unsaved ||
                    !config.source_versions ||
                    config.source_cursor >= config.source_versions.length - 1
                  }
                  onClick={() => perform({ operation: 'redo', path: data.path })}
                >
                  Rétablir
                </button>
              </div>
              {correction !== 'bridge_group' && (
                <RecipePanel
                  key={data.path}
                  usable={usable}
                  recipe={data.recipe ?? null}
                  path={data.path}
                  panel={panel}
                  correction={correction}
                  points={points}
                  native={native}
                  busy={busy}
                  perform={perform}
                  onPreview={(svg) => setLivePreview(svg ? { preview_svg: svg } : null)}
                />
              )}
            </details>
          </>
        ) : (
          <>
            <section className="form-group" data-form-group="appuis" aria-labelledby="group-appuis">
              <h2 id="group-appuis">{CONFIGURATION_GROUPS[2]}</h2>
              <label className="field">
                <span>Maintien du panneau</span>
                <select value={mechanics.support} onChange={(e) => mechanical('support', e.target.value)}>
                  <option value="clamped_perimeter">Pourtour encastré</option>
                  <option value="clamped_bottom">Bord inférieur encastré</option>
                  <option value="simply_supported_perimeter">Pourtour simplement appuyé</option>
                </select>
              </label>
              <p className="helper">Le cadre, les soudures et les fixations réels ne sont pas représentés.</p>
            </section>
            <section className="form-group" data-form-group="charges" aria-labelledby="group-charges">
              <h2 id="group-charges">{CONFIGURATION_GROUPS[3]}</h2>
              <Field
                required
                label="Pression uniforme (+Z)"
                value={mechanics.loads.pressure_MPa}
                unit="MPa"
                onChange={(v) => nested('loads', 'pressure_MPa', v)}
              />
              <p className="helper">
                Appliquée au métal restant. Valeur expérimentale, sans calcul de vent réglementaire.
              </p>
              <div className="gravity">
                {['X', 'Y', 'Z'].map((axis, i) => (
                  <Field
                    required
                    key={axis}
                    label={'Gravité ' + axis}
                    value={mechanics.loads.gravity_m_s2[i]}
                    unit="m/s²"
                    onChange={(v) =>
                      nested(
                        'loads',
                        'gravity_m_s2',
                        mechanics.loads.gravity_m_s2.map((x: number, j: number) => (j === i ? v : x)),
                      )
                    }
                  />
                ))}
              </div>
              <details>
                <summary>Répétitions du chargement</summary>
                <label className="field">
                  <span>Usage de la charge saisie</span>
                  <select
                    value={mechanics.loads.application ?? 'unspecified'}
                    onChange={(e) =>
                      mechanical('loads', {
                        ...mechanics.loads,
                        application: e.target.value,
                        cycles: e.target.value === 'repeated' ? (mechanics.loads.cycles ?? null) : null,
                      })
                    }
                  >
                    <option value="unspecified">Non renseigné</option>
                    <option value="single_static">Charge statique isolée</option>
                    <option value="repeated">Charge répétée / cyclique</option>
                  </select>
                </label>
                {mechanics.loads.application === 'repeated' && (
                  <Field
                    label="Nombre de cycles connu (facultatif)"
                    value={mechanics.loads.cycles ?? NaN}
                    min={1}
                    step="1"
                    onChange={(v) => nested('loads', 'cycles', Number.isFinite(v) ? v : null)}
                  />
                )}
                <p className="helper">
                  Le calcul reste statique, à la charge saisie. Des répétitions peuvent causer une fatigue même sous la
                  limite élastique ; aucune durée de vie n’est déduite du nombre de cycles seul.
                </p>
              </details>
            </section>
            <section className="form-group" data-form-group="matiere" aria-labelledby="group-matiere">
              <h2 id="group-matiere">{CONFIGURATION_GROUPS[1]}</h2>
              <label className="field">
                <span>Nom / nuance renseignée</span>
                <input value={mechanics.material.name} onChange={(e) => nested('material', 'name', e.target.value)} />
              </label>
              <Field
                required
                label="Module d’Young"
                value={mechanics.material.E_MPa}
                unit="MPa"
                onChange={(v) => nested('material', 'E_MPa', v)}
              />
              <Field
                required
                label="Coefficient de Poisson"
                value={mechanics.material.poisson}
                onChange={(v) => nested('material', 'poisson', v)}
              />
              <Field
                required
                label="Masse volumique"
                value={mechanics.material.density_kg_m3}
                unit="kg/m³"
                onChange={(v) => nested('material', 'density_kg_m3', v)}
              />
              <details>
                <summary>Limite élastique</summary>
                <Field
                  label="Limite élastique (facultative)"
                  value={mechanics.material.yield_strength_MPa ?? NaN}
                  unit="MPa"
                  min={0.001}
                  onChange={(v) => nested('material', 'yield_strength_MPa', Number.isFinite(v) ? v : null)}
                />
                <label className="field">
                  <span>Source de la limite (fiche, certificat…)</span>
                  <input
                    maxLength={2000}
                    value={mechanics.material.yield_strength_source ?? ''}
                    onChange={(e) => nested('material', 'yield_strength_source', e.target.value || null)}
                  />
                </label>
                <div className="form-pair">
                  <Field
                    label="Épaisseur mini couverte"
                    value={mechanics.material.yield_thickness_min_mm ?? NaN}
                    unit="mm"
                    min={0.001}
                    onChange={(v) => nested('material', 'yield_thickness_min_mm', Number.isFinite(v) ? v : null)}
                  />
                  <Field
                    label="Épaisseur maxi couverte"
                    value={mechanics.material.yield_thickness_max_mm ?? NaN}
                    unit="mm"
                    min={0.001}
                    onChange={(v) => nested('material', 'yield_thickness_max_mm', Number.isFinite(v) ? v : null)}
                  />
                </div>
                <p className="helper">
                  Renseigner les quatre champs de résistance ensemble, uniquement avec une donnée applicable à cette
                  tôle. Le nom d’un acier ne remplit aucune valeur automatiquement. Hors plage d’épaisseur, la limite ne
                  sera pas appliquée.
                </p>
                <button
                  className="full"
                  onClick={() =>
                    mechanical('material', {
                      ...mechanics.material,
                      yield_strength_MPa: null,
                      yield_strength_source: null,
                      yield_thickness_min_mm: null,
                      yield_thickness_max_mm: null,
                    })
                  }
                >
                  Effacer les données de résistance
                </button>
              </details>
            </section>
            <section className="form-group" data-form-group="calcul" aria-labelledby="group-calcul">
              <h2 id="group-calcul">{CONFIGURATION_GROUPS[4]}</h2>
              <p className="launch-summary" role="status" data-launch-panel={panel}>
                {calculSummary}
              </p>
              <label className="field">
                <span>Solveur explicite</span>
                <select value={solver} onChange={(e) => setSolver(e.target.value)}>
                  <option value="aster">Code_Aster · Linux x86</option>
                  <option value="calculix">CalculiX</option>
                </select>
              </label>
              <label className="check">
                <input type="checkbox" checked={study} onChange={(e) => setStudy(e.target.checked)} />
                Étude de convergence (3 à 4 niveaux)
              </label>
              <p className="helper">
                {resourceLimitText(
                  mechanics.resources.cpus,
                  mechanics.resources.memory_mb,
                  mechanics.resources.timeout_seconds,
                )}
              </p>
              <IssueNotice issue={runIssue(chosen)} />
              <details>
                <summary>{ADVANCED_CALCUL_LABEL}</summary>
                <Field
                  required
                  label="Taille de maille initiale"
                  value={mechanics.mesh.size_mm}
                  unit="mm"
                  min={0.01}
                  onChange={(v) => nested('mesh', 'size_mm', v)}
                />
                <label className="field">
                  <span>Préparation des contours</span>
                  <select
                    aria-describedby="contour-order-help"
                    value={mechanics.mesh.contour_order ?? 'source'}
                    onChange={(e) => nested('mesh', 'contour_order', e.target.value)}
                  >
                    <option value="source">Ordre du dessin</option>
                    <option value="canonical_v1">Reproductible · essai</option>
                  </select>
                </label>
                <p id="contour-order-help" className="helper">
                  Le mode reproductible est expérimental : forme et dimensions conservées. Enregistrez puis recalculez ;
                  les résultats précédents restent consultables. La convergence reste à vérifier.
                </p>
                <label className="field">
                  <span>Raffinement Code_Aster</span>
                  <select
                    aria-label="Raffinement Code_Aster"
                    value={mechanics.aster_postprocessing ?? 'auto'}
                    onChange={(e) => mechanical('aster_postprocessing', e.target.value)}
                  >
                    <option value="auto">Standard</option>
                    <option value="force">Renforcé · expérimental</option>
                  </select>
                </label>
                <p className="helper">
                  Le mode renforcé affine la résolution, sans changer la tolérance ni le maillage. Il peut augmenter le
                  temps de calcul et ne garantit pas la convergence.
                  {solver === 'calculix' && mechanics.aster_postprocessing === 'force'
                    ? ' Sélectionnez Standard pour utiliser CalculiX.'
                    : ''}
                </p>
              </details>
              <button
                disabled={!native || busy || !usable || capabilities?.solvers?.[solver]?.available === false}
                onClick={calculate}
                className="primary full"
              >
                Lancer sur le panneau {panel} →
              </button>
              {!usable && (
                <p className="helper">Enregistrez puis analysez la configuration courante avant le calcul.</p>
              )}
            </section>
          </>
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
          <small>{data.path}</small>
        </div>
      </aside>
    ) : null;
  return (
    <div
      className={'app ' + (!motifsOpen && data ? 'is-workbench' : 'is-library')}
      data-scene-key={sceneKey}
      data-thickness={config?.settings?.thickness_mm ?? ''}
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
              primary.id === 'open-project'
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
      </header>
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
          <div className="shell-context" role="group" aria-label="Contexte de travail">
            {[
              ['geometry', 'Géométrie'],
              ['mechanics', 'Mécanique'],
              ['results', 'Résultats'],
              ['variants', 'Variantes'],
            ].map(([id, label]) => (
              <button
                className={mode === id ? 'active' : ''}
                aria-pressed={mode === id}
                key={id}
                onClick={() => {
                  setMode(id);
                  setView(id === 'results' ? '3d' : '2d');
                }}
              >
                {label}
              </button>
            ))}
          </div>
        )}
        {shortWindow && !motifsOpen && data && mode !== 'variants' && (
          <Sheet open={settingsOpen} onOpenChange={setSettingsOpen}>
            <SheetTrigger className="shell-settings">Paramètres</SheetTrigger>
            <SheetContent side="left" className="shell-drawer">
              <SheetTitle>Paramètres</SheetTitle>
              <SheetDescription>Réglages du contexte affiché. Fermer ce volet conserve la saisie.</SheetDescription>
              {parametersColumn}
            </SheetContent>
          </Sheet>
        )}
        <DropdownMenu>
          <DropdownMenuTrigger className="shell-tools">
            <ActionIcon name="tools" />
            Outils
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="shell-menu">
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
              <DropdownMenuLabel>Atelier</DropdownMenuLabel>
              {atelierTools.map((entry) => (
                <DropdownMenuItem key={entry.id} disabled={!entry.enabled} onClick={() => runCommand(entry.id)}>
                  <span>{entry.label}</span>
                  {!entry.enabled && entry.reason ? <span className="shell-reason">{entry.reason}</span> : null}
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
          <SheetContent side="right" className="shell-drawer shell-diagnostic">
            <SheetTitle>Capacités de la machine</SheetTitle>
            <SheetDescription>Diagnostic local. Aucun calcul n’est lancé.</SheetDescription>
            <MachineCapabilities
              diagnostic={capabilities}
              native={native}
              diagnosing={diagnosing}
              busy={busy}
              onRefresh={() => void refreshCapabilities()}
            />
          </SheetContent>
        </Sheet>
      )}
      {!issueInParameters && issueBlock}
      {data?.pending_save && (
        <div role="status" className="error">
          <strong>Écriture en attente</strong>
          <span>{data.pending_save}</span>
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
          onClose={() => setWorkshopOpen(false)}
        />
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
            setMode('geometry');
            setView('2d');
            setMotifsOpen(false);
          }}
        />
      )}
      {motifsOpen || !data || !config ? (
        <MotifGallery
          native={native}
          busy={busy}
          onPick={(id, options) => void startMotif(id, options)}
          onImport={addMotif}
          onPrompt={() => runCommand('cutting-prompt')}
          onClose={data ? () => setMotifsOpen(false) : undefined}
          drafts={drafts}
          perform={perform}
          onRefreshDrafts={() => void showLibrary()}
          onOpenDraft={(path) => void resumeDraft(path)}
          onDemo={() => void demo()}
          onVariantDemo={() => void demo('variants')}
          onRamuresDemo={onRamuresStudy}
        />
      ) : (
        <main
          className={'workspace mode-' + mode}
          style={
            wideLayout && !shortWindow && mode !== 'variants'
              ? {
                  gridTemplateColumns: `${panelWidths.parameters}px 8px minmax(340px,1fr) 8px ${panelWidths.inspection}px`,
                }
              : undefined
          }
        >
          {mode === 'variants' ? (
            <VariantStudyPanel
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
              <section className="canvas-area">
                <div className="canvas-toolbar">
                  <div>
                    <span className="eyebrow">
                      {mode === 'results'
                        ? 'EXAMEN DES RÉSULTATS'
                        : mode === 'geometry' && proposal && showProposal
                          ? 'PROPOSITION NON APPLIQUÉE'
                          : 'APERÇU DU MÉTAL'}
                    </span>
                    <h2>{data.project.name}</h2>
                  </div>
                  <span className={'badge ' + (data.project.dirty || unsaved ? 'warning' : 'neutral')}>
                    {unsaved
                      ? 'Réglages non enregistrés'
                      : data.project.dirty
                        ? 'Analyse à refaire'
                        : 'Révision conservée'}
                  </span>
                </div>
                <div className="scene-tools">
                  <div className="panel-tabs" role="group" aria-label="Panneau affiché">
                    {Array.from({ length: settings.panels }, (_, i) => (
                      <button
                        className={panel === i + 1 ? 'selected' : ''}
                        aria-pressed={panel === i + 1}
                        key={i}
                        onClick={() => {
                          setPanel(i + 1);
                          setFinding(null);
                        }}
                      >
                        Panneau {String(i + 1).padStart(2, '0')}
                      </button>
                    ))}
                  </div>
                  <div className="view-switch" role="group" aria-label="Type de vue">
                    <button
                      aria-pressed={view === '2d'}
                      className={view === '2d' ? 'selected' : ''}
                      onClick={() => setView('2d')}
                    >
                      Dessin 2D
                    </button>
                    <button
                      aria-pressed={view === '3d'}
                      className={view === '3d' ? 'selected' : ''}
                      onClick={() => setView('3d')}
                    >
                      3D · masse & contraintes
                    </button>
                  </div>
                </div>

                {mode === 'results' && latest && (
                  <p
                    className={'result-context ' + (summary.current ? '' : 'is-old')}
                    role="status"
                    data-result="f07"
                    data-calculation={summary.id ?? ''}
                    data-freshness={summary.freshness}
                    data-displacement={summary.displacementMm ?? ''}
                    data-thickness={summary.thicknessMm ?? ''}
                  >
                    Calcul {summary.id} · révision {summary.revision ?? 'non renseignée'} ·{' '}
                    {resultContext(!!latest.current, unsaved).long}.
                    {!summary.current && ' Les valeurs conservées ne décrivent pas les réglages actuels.'}
                  </p>
                )}
                {unfinished ? (
                  <div className="quiet-state" role="status" data-cancellation="f08">
                    <p>
                      Cette tentative n’a pas de carte de contraintes. {historyReason(latest) || runStatus(latest)}.
                      Choisissez un calcul terminé dans l’historique pour retrouver sa carte.
                    </p>
                  </div>
                ) : view === '2d' && mode === 'results' && latest ? (
                  visibleScene ? (
                    <ResultDrawing data={visibleScene.data} />
                  ) : (
                    <div className="view3d-loading" role="status">
                      {sceneError || 'Chargement du contour du calcul sélectionné…'}
                      {retrySceneButton}
                    </div>
                  )
                ) : view === '3d' ? (
                  visibleScene ? (
                    <View3DBoundary key={sceneKey} onExit={() => setView('2d')}>
                      <Suspense fallback={<div className="view3d-loading">Chargement du rendu 3D…</div>}>
                        <Plate3D
                          key={sceneKey}
                          data={visibleScene.data}
                          unsaved={unsaved}
                          materialName={mechanics.material?.name ?? ''}
                          showContextWarning={!(mode === 'results' && latest)}
                          onExit={() => setView('2d')}
                        />
                      </Suspense>
                    </View3DBoundary>
                  ) : (
                    <div className="view3d-loading" role="status">
                      {sceneError || 'Préparation de la tôle 3D…'}
                      {retrySceneButton}
                      <button onClick={() => setView('2d')}>Revenir au dessin 2D</button>
                    </div>
                  )
                ) : (
                  <>
                    <div className="drawing">
                      <div className="dimension horizontal">{number(drawn.panel_width_mm)} mm</div>
                      <div className="plate" style={{ aspectRatio: drawn.panel_width_mm / drawn.panel_height_mm }}>
                        {selected ? (
                          <div className="metal-preview">
                            <img src={svgImage(selected.preview_svg)} alt={`Métal conservé du panneau ${panel}`} />
                          </div>
                        ) : catalogueSource ? (
                          <div className="metal-preview">
                            <img
                              src={motifImage(catalogueSource)}
                              alt="Source du catalogue, avant analyse géométrique"
                            />
                            <span className="source-preview-note">Source du catalogue · analyse à effectuer</span>
                          </div>
                        ) : (
                          <div className="empty-preview">
                            Analyser le motif
                            <br />
                            pour afficher le métal
                          </div>
                        )}
                        {showDifferences && differences && (
                          <div className="correction-differences" aria-label="Surfaces modifiées par la correction">
                            {[
                              ['added_svg', 'added'],
                              ['removed_svg', 'removed'],
                            ].map(
                              ([key, kind]) =>
                                differences[key] && (
                                  <div
                                    key={key}
                                    className={'correction-delta ' + kind}
                                    style={{ maskImage: `url("${svgImage(differences[key])}")` }}
                                  />
                                ),
                            )}
                          </div>
                        )}
                        {mode === 'mechanics' && (
                          <svg className="overlay" viewBox={`0 0 ${drawn.panel_width_mm} ${drawn.panel_height_mm}`}>
                            <path
                              d={
                                mechanics.support === 'clamped_bottom'
                                  ? `M0 ${drawn.panel_height_mm}H${drawn.panel_width_mm}`
                                  : `M0 0H${drawn.panel_width_mm}V${drawn.panel_height_mm}H0Z`
                              }
                              stroke="#346b8f"
                              fill="none"
                              strokeDasharray="12 8"
                              strokeWidth={drawn.panel_width_mm / 80}
                            />
                          </svg>
                        )}
                        {finding?.position_mm && (
                          <svg className="overlay" viewBox={`0 0 ${drawn.panel_width_mm} ${drawn.panel_height_mm}`}>
                            <circle
                              cx={finding.position_mm[0]}
                              cy={finding.position_mm[1]}
                              r={drawn.panel_width_mm / 30}
                              fill="#f4b04e88"
                              stroke="#f5a623"
                              strokeWidth={drawn.panel_width_mm / 150}
                            />
                          </svg>
                        )}
                        {mode === 'geometry' &&
                          correctionsOpen &&
                          !['simplify_contours', 'bridge_group'].includes(correction) &&
                          selected && (
                            <CorrectionOverlay
                              width={drawn.panel_width_mm}
                              height={drawn.panel_height_mm}
                              panel={panel}
                              path={data.path}
                              correction={correction}
                              points={points}
                              bridgeWidth={points.width}
                              radius={points.radius}
                              amount={points.amount}
                              native={native}
                              busy={busy}
                              onPreview={setLivePreview}
                              onPoints={(next) => setPoints((current) => ({ ...current, ...next }))}
                              onCommit={(parameters) => {
                                setLivePreview(null);
                                void perform({
                                  operation: 'propose_correction',
                                  path: data.path,
                                  panel,
                                  correction,
                                  parameters,
                                }).then((value) => {
                                  if (value) {
                                    setProposal(value);
                                    setShowProposal(true);
                                    setView('2d');
                                  }
                                });
                              }}
                            />
                          )}
                      </div>
                      <div className="dimension vertical">{number(drawn.panel_height_mm)} mm</div>
                      <div className="axis">
                        Y ↑<br />
                        └── X →<br />
                        <small>Z ⊙</small>
                      </div>
                    </div>
                    {showDifferences && differences && (
                      <p className="difference-legend">
                        <span>Bleu : métal ajouté</span>
                        <span>Rouge : métal retiré</span> · calques d’aperçu uniquement
                      </p>
                    )}
                    {mode === 'mechanics' && (
                      <div className="load-caption">
                        <span>▬ Appui idéal en bleu</span>
                        <span>
                          {mechanics.loads.pressure_MPa >= 0 ? '⊙ +Z' : '⊗ −Z'} · {number(mechanics.loads.pressure_MPa)}{' '}
                          MPa
                        </span>
                      </div>
                    )}
                    <div className="metrics">
                      <div>
                        <strong>{number(selected?.metrics.mass_kg)}</strong>
                        <span>kg · métal seul</span>
                      </div>
                      <div>
                        <strong>
                          {number(selected?.metrics.open_area_percent, 3)}
                          <small> %</small>
                        </strong>
                        <span>surface ajourée</span>
                      </div>
                      <div>
                        <strong>{number(selected?.metrics.holes)}</strong>
                        <span>évidements</span>
                      </div>
                      <div>
                        <strong>{number((selected?.metrics.cut_length_mm ?? NaN) / 1000, 3)}</strong>
                        <span>m · contour de coupe</span>
                      </div>
                    </div>
                  </>
                )}
              </section>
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
                  <>
                    <span className="eyebrow">MÉCANIQUE EXPÉRIMENTALE</span>
                    <h2>Résultats du panneau {panel}</h2>
                    {latest ? (
                      <>
                        <span
                          className={
                            'badge ' +
                            (resultContext(!!latest.current, unsaved).short === 'courant' ? 'neutral' : 'warning')
                          }
                        >
                          {resultContext(!!latest.current, unsaved).long}
                        </span>
                        <div className="result-main">
                          <strong>{number(summary.displacementMm, 5)}</strong>
                          <span>mm · déplacement maximal</span>
                        </div>
                        <dl>
                          <dt>Exécution</dt>
                          <dd>{runStatus(latest)}</dd>
                          <dt>Vérification numérique</dt>
                          <dd>{summary.numerical}</dd>
                          <dt>Qualification physique</dt>
                          <dd>{summary.qualification}</dd>
                          <dt>Hypothèses du modèle</dt>
                          <dd>{assessmentTitle[summary.modelStatus ?? ''] ?? 'Non évaluées'}</dd>
                          <dt>Contraintes maximales</dt>
                          <dd>{number(summary.stressMPa)} MPa</dd>
                        </dl>
                        <NumericalStatus run={latest} />
                        <IssueNotice issue={runIssue(latest)} />
                        {view === '2d' && <AssessmentCard value={results?.model_assessment} />}
                        <p className="helper">
                          Les contraintes dépendent de la méthode d’extraction. Elles ne constituent pas un verdict de
                          résistance.
                        </p>
                        <button
                          className="full"
                          disabled={!native || !latest.report_path || !!latest.read_error}
                          onClick={() =>
                            invoke('open_report', { path: latest.report_path }).catch((e) => setError(String(e)))
                          }
                        >
                          Ouvrir le rapport détaillé ↗
                        </button>
                      </>
                    ) : (
                      <p className="helper">
                        Sélectionnez un calcul dans la liste 3D ou lancez-en un depuis la configuration mécanique.
                      </p>
                    )}
                    <div className="divider" />
                    <button
                      type="button"
                      className="history-toggle"
                      aria-expanded={historyOpen}
                      aria-controls="run-history"
                      onClick={() => setHistoryOpen((open) => !open)}
                    >
                      Historique conservé
                    </button>
                    {historyOpen && (
                      <div id="run-history">
                        {data.runs
                          .filter((r: Data) => r.panel === panel)
                          .map((r: Data) => {
                            const row = presentCalculation(r, unsaved);
                            const reason = historyReason(r);
                            return (
                              <button
                                className={'history-row ' + (sceneRun?.id === r.id ? 'selected' : '')}
                                aria-pressed={sceneRun?.id === r.id}
                                data-execution={r.execution_status}
                                key={r.id}
                                disabled={busy}
                                onClick={() => {
                                  setRunChoice(r.id);
                                  if (
                                    (r.data?.execution_status ?? r.execution_status) === 'completed' &&
                                    !r.read_error &&
                                    r.results
                                  )
                                    setView('3d');
                                }}
                              >
                                <span>
                                  {r.solver} · t {number(row.caseThicknessMm)} mm ·{' '}
                                  {new Date(r.created_utc).toLocaleDateString('fr-FR')}
                                </span>
                                <strong>{number(row.displacementMm, 5)} mm</strong>
                                <small>
                                  {number(row.massKg)} kg · {resultContext(!!r.current, unsaved).long} · {runStatus(r)}
                                  {reason ? ` · ${reason}` : ''}
                                  {r.read_error ? ` · ${r.read_error}` : ''}
                                </small>
                              </button>
                            );
                          })}
                      </div>
                    )}
                  </>
                ) : (
                  <>
                    <span className="eyebrow">CONTRÔLE GÉOMÉTRIQUE</span>
                    <h2>Points à examiner</h2>
                    {selected ? (
                      <>
                        <span
                          className={
                            'badge ' +
                            (selected.geometry_status === 'rejected'
                              ? 'danger'
                              : selected.findings.length
                                ? 'warning'
                                : 'neutral')
                          }
                        >
                          {selected.geometry_status === 'rejected'
                            ? 'Géométrie refusée'
                            : selected.findings.length
                              ? selected.findings.length + ' observation(s)'
                              : 'Contrôles géométriques passés'}
                        </span>
                        {original?.metrics?.metal_components > 2 && (
                          <button
                            className="full"
                            disabled={!native || busy || !usable || !!proposal || !!livePreview}
                            onClick={() => void prepareBridges()}
                          >
                            Préparer les ponts pour tous les îlots
                          </button>
                        )}
                        {mode === 'geometry' && (!!proposal || !!livePreview) && (
                          <p className="helper">
                            Observations de l’aperçu. Appliquez et réanalysez pour les enregistrer dans une révision.
                          </p>
                        )}
                        <div className="finding-list">
                          {selected.findings.map((f: Data, i: number) => (
                            <div key={i}>
                              <button
                                className={'finding ' + (finding === f ? 'focused' : '')}
                                onClick={() => {
                                  setFinding(f);
                                  setView('2d');
                                }}
                              >
                                <span>
                                  {f.severity === 'error' ? '●' : '◐'} {cuttingFindingTitle(f.code)}
                                </span>
                                <p>{f.message}</p>
                                <small>{f.position_mm ? 'Localiser sur le panneau ↗' : 'Observation globale'}</small>
                                <small>{f.code}</small>
                              </button>
                              {f.code === 'DISCONNECTED_METAL' && (
                                <button
                                  className="full"
                                  disabled={!native || busy || !usable || !!proposal || !!livePreview}
                                  onClick={() => void prepareBridge(f.position_mm)}
                                >
                                  Préparer un pont pour cet îlot
                                </button>
                              )}
                            </div>
                          ))}
                        </div>
                        {selected.findings.length === 0 && (
                          <div className="quiet-state">
                            <span>✓</span>
                            <p>Métal continu et contours contrôlés dans le périmètre pris en charge.</p>
                          </div>
                        )}
                        <button
                          className="full"
                          disabled={!native || busy || !!proposal || !!livePreview}
                          onClick={() =>
                            invoke('open_report', { path: selected.report_path }).catch((e) => setError(String(e)))
                          }
                        >
                          Rapport géométrique ↗
                        </button>
                      </>
                    ) : (
                      <p className="helper">Les observations apparaîtront après l’analyse du motif.</p>
                    )}
                    <div className="scope-note">
                      <strong>Un dossier de revue</strong>
                      <p>
                        Les règles atelier restent provisoires. Le maillage et la géométrie ne suffisent pas à vérifier
                        la résistance d’un montage réel.
                      </p>
                    </div>
                  </>
                )}
              </aside>
            </>
          )}
        </main>
      )}
      {palette && <CommandPalette commands={commandList} onRun={runCommand} onClose={closePalette} />}
      {variantDialog && data && (
        <ProjectVariantDialog
          name={data.project.name}
          busy={busy}
          error={error ? errorMessage(error) : ''}
          onCreate={(name) => void duplicateProject(name)}
          onClose={() => setVariantDialog(false)}
        />
      )}
      {debugOpen && <DebugPanel onClose={() => setDebugOpen(false)} />}
      <footer className="statusbar">
        <div>
          <span className={busy ? 'pulse' : ''}>●</span>
          {busy
            ? (messages.at(-1) ?? 'Opération en cours…')
            : (messages.at(-1) ?? 'Prêt · fichiers conservés localement')}
        </div>
        {busy && (
          <button
            onClick={() =>
              cancel()
                .then(() => setMessages((m) => [...m, 'Annulation demandée ; nettoyage du calcul en cours…']))
                .catch((e) => setError(String(e)))
            }
          >
            Annuler
          </button>
        )}
        <span>Expérimental · qualification physique non évaluée</span>
      </footer>
    </div>
  );
}
function Root() {
  const [study, setStudy] = useState(false),
    studyReturn = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (!study && studyReturn.current?.isConnected) studyReturn.current.focus();
  }, [study]);
  function openStudy() {
    studyReturn.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setStudy(true);
  }
  return (
    <>
      <div hidden={study} inert={study || undefined}>
        <App onRamuresStudy={openStudy} active={!study} />
      </div>
      {study && <StudyPreview onClose={() => setStudy(false)} />}
    </>
  );
}
createRoot(document.getElementById('root')!).render(<Root />);
