import { useRef, useState, type SetStateAction } from 'react';
import { openDialog as open, saveDialog, documentsDir } from '../services/desktopService';
import { loadDemoProject } from '../services/demoResources';
import { preferencesStorage } from '../services/preferencesStore';
import { defaultProjectsPath, loadProjectsFolder, newProjectPath, saveProjectsFolder } from '../projectsFolder';
import type { CreationPreparation, UnreadableCreation } from '../CreationPreparations';
import type { ProjectContext } from '../projectSession';
import type { MotifOptions } from '../motifProperties';
import type { CuttingSpec, ImageMaskImport } from '../cuttingPrompt';
import type { JourneyStep } from '../journeyContract';
import type { Draft } from '../views/LibraryView';
import type { FramingOptions, FrameDimensions } from '../importFraming';
import type { Corners } from '../straighten';
import type { parseError } from '../actionableError';
import type { ReadonlyZone } from '../protectedZones';
import { libraryOpenRequest, motifDraftRequest, reopenDraftRequest } from '../motifLibraryQuery';
import { explicitSaveBlock } from '../sessionState';
import { copyOf, editingKey } from '../settingsRecoveryModel';
import { outcomeView } from '../cancellationDisplay';
import { cuttingReadiness } from '../cuttingReadiness';
import { isProportionRefusal, restoredDraft, restoredProportions, type ProportionNotice } from '../configurationForm';
import type { CorrectionPoints, Data, Setter, VariantDialog } from '../workbench/types';

export type ProjectActionDeps = {
  native: boolean;
  busy: boolean;
  data: Data | null;
  config: Data | null;
  unsaved: boolean;
  unconfirmedProject: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
  /** Ends with the recovery copy being written, if any. */
  settled: () => Promise<unknown>;
  beginSelection: () => ProjectContext;
  selectionMatches: (context: ProjectContext) => boolean;
  adopt: (value: Data, context?: ProjectContext) => boolean;
  goStep: (step: JourneyStep) => void;
  // Displayed workbench state the actions read.
  mode: string;
  view: string;
  runChoice: string;
  panel: number;
  panelRuns: Data[];
  solver: string;
  study: boolean;
  correction: string;
  points: CorrectionPoints;
  contourTolerance: number;
  /** Protected zones of the open project and panel: a one-click repair must leave them intact. */
  protectedZones: readonly ReadonlyZone[];
  proposal: Data | null;
  livePreview: Data | null;
  quantityDraft: { path: string; dirty: boolean; invalid?: boolean } | null;
  proportions: ProportionNotice | null;
  parsedIssue: ReturnType<typeof parseError> | null;
  // Setters the actions drive.
  setConfig: (value: SetStateAction<Data | null>) => void;
  setUnsaved: (value: boolean) => void;
  /** The person gave up the entry: its recovery copy has no reason to come back. */
  onAbandon: () => void;
  setError: Setter<string>;
  setMessages: Setter<string[]>;
  setRecoveryPath: Setter<string>;
  setMode: Setter<string>;
  setView: Setter<string>;
  setRunChoice: Setter<string>;
  setCorrection: Setter<string>;
  setPoints: Setter<CorrectionPoints>;
  setProposal: Setter<Data | null>;
  setShowProposal: Setter<boolean>;
  setLivePreview: Setter<Data | null>;
  setFinding: (value: SetStateAction<Data | null>) => void;
  setCorrectionsOpen: Setter<boolean>;
  setMotifsOpen: Setter<boolean>;
  showProjectsSection: () => void;
  setFramingOpen: Setter<boolean>;
  setImportPreviewOpen: Setter<boolean>;
  setVariantDialog: Setter<VariantDialog>;
};

type PendingImport = { mask?: ImageMaskImport; source: string };
type ActionState = {
  projectsFolder: string;
  setProjectsFolder: Setter<string>;
  drafts: Draft[];
  setDrafts: Setter<Draft[]>;
  preparations: CreationPreparation[];
  setPreparations: Setter<CreationPreparation[]>;
  unreadableCreations: UnreadableCreation[];
  setUnreadableCreations: Setter<UnreadableCreation[]>;
  pendingImport?: { current: PendingImport | null };
};
const actionServices = { open, saveDialog, documentsDir, loadDemoProject, preferencesStorage };

/** State-free action closures, shared by the React hook and local regression tests. */
export function createProjectActions(deps: ProjectActionDeps, state: ActionState, services = actionServices) {
  const {
    native,
    busy,
    data,
    config,
    unsaved,
    unconfirmedProject,
    perform,
    adopt,
    goStep,
    mode,
    view,
    runChoice,
    panel,
    panelRuns,
    solver,
    study,
    correction,
    points,
    contourTolerance,
    protectedZones,
    proposal,
    livePreview,
    quantityDraft,
    proportions,
    parsedIssue,
    setConfig,
    setUnsaved,
    onAbandon,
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
    showProjectsSection,
    setFramingOpen,
    setImportPreviewOpen,
    setVariantDialog,
  } = deps;
  const {
    projectsFolder,
    setProjectsFolder,
    drafts,
    setDrafts,
    preparations,
    setPreparations,
    unreadableCreations,
    setUnreadableCreations,
    pendingImport = { current: null },
  } = state;
  const { open, saveDialog, documentsDir, loadDemoProject, preferencesStorage } = services;
  const defaultProjectsFolder = async () => defaultProjectsPath(await documentsDir());
  // Imports are saved in the projects folder: the library lists it too. Without a Documents folder the
  // managed library is listed alone; the import itself explains the missing folder.
  async function libraryRequest() {
    let folder: string | null = projectsFolder;
    if (!folder) folder = await defaultProjectsFolder().catch(() => null);
    return libraryOpenRequest(folder);
  }
  function adoptLibrary(library: Data) {
    setDrafts(library.drafts);
    setPreparations(library.pending_creations ?? []);
    setUnreadableCreations(library.unreadable_creations ?? []);
  }
  function requireSaved() {
    const block = explicitSaveBlock(unsaved);
    if (block) setError(block);
    return !block;
  }
  async function create(mask?: ImageMaskImport, suppliedPath?: string, explicitFolder?: string) {
    if (!requireSaved()) return false;
    const source =
      suppliedPath ??
      (await open({
        multiple: false,
        filters: mask
          ? [{ name: 'Masque PNG', extensions: ['png'] }]
          : [{ name: 'Motif', extensions: ['svg', 'dxf', 'png', 'jpg', 'jpeg', 'webp'] }],
      }));
    if (typeof source !== 'string') return false;
    let parent: string;
    try {
      parent = explicitFolder || projectsFolder || (await defaultProjectsFolder());
    } catch (e) {
      pendingImport.current = { mask, source };
      setError(String(e));
      return false;
    }
    pendingImport.current = null;
    const response = await perform({
      operation: 'new_project',
      source,
      path: newProjectPath(parent, source),
      ...(mask ? { image_brief: mask } : {}),
    });
    if (!response) return false;
    goStep('motif');
    if (!mask && ['svg', 'raster'].includes(response.input_metadata?.format) && response.original_image) {
      setError('');
      setFramingOpen(true);
    }
    return true;
  }
  async function chooseProjectsFolder(retryPending = false) {
    const folder = await open({ directory: true, multiple: false, title: 'Dossier où ranger les nouveaux projets' });
    if (typeof folder !== 'string') return;
    setProjectsFolder(folder);
    saveProjectsFolder(preferencesStorage, folder);
    if (retryPending && pendingImport.current) {
      const pending = pendingImport.current;
      setError('');
      await create(pending.mask, pending.source, folder);
    }
  }
  function resetProjectsFolder() {
    setProjectsFolder('');
    saveProjectsFolder(preferencesStorage, '');
  }
  async function showLibrary() {
    setMotifsOpen(true);
    if (native) {
      const response = await perform(await libraryRequest());
      if (response) adoptLibrary(response);
    }
  }
  function showProjects() {
    if (data) {
      setMotifsOpen(false);
      return;
    }
    showProjectsSection();
    void showLibrary();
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
    const context = deps.beginSelection();
    try {
      const value = await loadDemoProject(kind === 'limits' ? 'project' : kind);
      if (!adopt(value, context)) return;
      if (kind === 'variants') setMode('variants');
      else goStep('motif');
    } catch (e) {
      if (deps.selectionMatches(context)) setError(String(e));
    }
  }
  async function createGenerated(
    svg: string,
    spec: CuttingSpec,
    prompt: string,
    repairDisconnected = false,
    description = '',
    workshop?: import('../workshopForm').WorkshopProfile,
    generation?: import('../cuttingPrompt').LocalDesign,
    arbitration?: import('../cuttingPrompt').BriefArbitration,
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
      ...(workshop ? { workshop } : {}),
      ...(generation ? { generation } : {}),
      ...(arbitration ? { arbitration } : {}),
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
    const draft = copyOf(preferencesStorage.getItem(editingKey(data.path)), config);
    return perform({
      operation: 'configure',
      path: data.path,
      settings: config.settings,
      mechanical: config.mechanical,
      raster: config.raster,
      ...(draft ? { draft } : {}),
    });
  }
  function abandon() {
    if (!data) return;
    const restored = restoredDraft(data.project);
    setConfig(restored.values);
    setUnsaved(restored.unsaved);
    onAbandon();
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
  async function straightenPhoto(
    base: { path: string; updated_utc: string; source_sha256: string },
    corners: Corners,
    dimensions: FrameDimensions,
  ) {
    const response = await perform({
      operation: 'straighten_photo',
      path: base.path,
      expected_updated_utc: base.updated_utc,
      expected_source_sha256: base.source_sha256,
      corners,
      dimensions,
    });
    if (!response) return false;
    setFramingOpen(false);
    await perform({ operation: 'analyze', path: base.path });
    return true;
  }
  async function calculate(reuse = true) {
    if (!requireSaved()) return;
    const before = panelRuns;
    const previous = { mode, view, runChoice };
    const response = await perform({
      operation: 'calculate',
      path: data!.path,
      panel,
      solver,
      study,
      ...(reuse ? {} : { reuse: false }),
    });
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
  async function exportPanel(format: 'svg' | 'dxf' | 'step') {
    if (!data || !requireSaved() || proposal || livePreview) return;
    const path = data.path,
      expected_revision = data.project.active_revision,
      chosenPanel = panel;
    // Same rule as the disabled menu item: a reread revision and a checked DXF, never the UI alone.
    const readiness = cuttingReadiness({
      native,
      unconfirmed: unconfirmedProject,
      busy,
      unsaved,
      dirty: !!data.project.dirty,
      hasRevision: !!expected_revision,
      pendingPreview: false,
      panel: data.panels.find((x: Data) => x.index === chosenPanel),
    });
    if (!readiness.canExport) {
      setError(`${readiness.title} : ${readiness.next}`);
      return;
    }
    try {
      const label = format.toUpperCase();
      const destination = await saveDialog({
        title: `Exporter le ${label} du panneau appliqué`,
        defaultPath: `Panneau-${String(chosenPanel).padStart(2, '0')}.${format}`,
        filters: [{ name: label + (format === 'step' ? ' pour assemblage' : ' de découpe'), extensions: [format] }],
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
          `${label} du panneau ${response.panel} exporté et relu : ${response.file}. ${response.findings.length ? 'Observations géométriques à examiner. ' : ''}${format === 'step' ? 'Tôle plate pour assemblage 3D ; découper avec le DXF.' : 'Revue atelier à confirmer.'}`,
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
      ...(protectedZones.length ? { preserved_zones: protectedZones } : {}),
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
      ...(protectedZones.length ? { preserved_zones: protectedZones } : {}),
    });
    if (!response) return;
    setCorrection('bridge_group');
    const { bridges, specks } = response.parameters;
    if (bridges.length) setPoints((current) => ({ ...current, width: bridges[0].width_mm }));
    setLivePreview(null);
    setFinding(null);
    setProposal(response);
    setShowProposal(true);
    setCorrectionsOpen(true);
    goStep('cutting');
    setMessages([
      `${bridges.length} pont(s) préparé(s)${specks ? `, ${specks.count} miette(s) détachée(s) à retirer` : ''}. Examinez chaque liaison et les observations avant d’appliquer le groupe.`,
    ]);
  }
  async function prepareThicken(findingItem: Data) {
    if (!data || !requireSaved()) return;
    const position = findingItem?.position_mm;
    if (!Array.isArray(position) || position.length !== 2) return;
    const center = [Number(position[0]), Number(position[1])];
    if (!center.every(Number.isFinite)) return;
    const evidence = (findingItem.evidence ?? {}) as Record<string, unknown>;
    const threshold =
      typeof evidence.threshold_mm === 'number'
        ? evidence.threshold_mm
        : typeof evidence.provisional_threshold_mm === 'number'
          ? evidence.provisional_threshold_mm
          : Number(data.project.settings.ligament_alert_mm ?? 3);
    const measured =
      typeof evidence.measured_width_mm === 'number'
        ? evidence.measured_width_mm
        : typeof evidence.measured_gap_mm === 'number'
          ? evidence.measured_gap_mm
          : 0;
    const amount = Math.max(0.5, Math.min(5, Math.ceil(((threshold - measured) / 2 + 0.5) * 2) / 2));
    const radius = Math.max(15, Math.min(60, Math.round(threshold * 4)));
    setCorrection('thicken');
    setPoints((current) => ({ ...current, x: center[0], y: center[1], radius, amount }));
    const response = await perform({
      operation: 'propose_correction',
      path: data.path,
      panel,
      correction: 'thicken',
      parameters: { center, radius_mm: radius, amount_mm: amount },
      ...(protectedZones.length ? { preserved_zones: protectedZones } : {}),
    });
    if (!response) return;
    setLivePreview(null);
    setFinding(findingItem);
    setProposal(response);
    setShowProposal(true);
    setCorrectionsOpen(true);
    setView('2d');
    goStep('cutting');
    setMessages([
      `Épaississement local préparé (+${amount} mm sur rayon ${radius} mm). Examinez le métal ajouté et retiré avant d’appliquer.`,
    ]);
  }
  async function prepareRepair(findingItem: Data) {
    if (!data || !requireSaved()) return;
    const position = findingItem?.position_mm;
    const response = await perform({
      operation: 'repair_finding',
      path: data.path,
      panel,
      code: findingItem.code,
      ...(Array.isArray(position) && position.length === 2 && position.every(Number.isFinite)
        ? { position_mm: [Number(position[0]), Number(position[1])] }
        : {}),
      // Recette of 20 December 2026: without them, the repair bridged a protected leaf (50.48 mm² changed).
      ...(protectedZones.length ? { preserved_zones: protectedZones } : {}),
    });
    if (!response) return;
    const report = response.finding_repair;
    setLivePreview(null);
    setFinding(findingItem);
    setProposal(response);
    setShowProposal(true);
    // The repair is decided in the proposal bar: no correction tool describes it.
    setCorrectionsOpen(false);
    setView('2d');
    goStep('cutting');
    setMessages([
      `${report.chosen} préparé : ${report.lifted ? 'le constat est levé' : 'le constat est réduit sans être levé'}, sans nouveau constat de découpe. Flèche non recalculée ; examinez le métal ajouté avant d’appliquer.`,
    ]);
  }
  /** Trace the kept image again; the corrections made since then leave the drawing, which the bar says. */
  async function prepareRetrace() {
    if (!requireSaved()) return;
    setCorrection('retrace');
    setCorrectionsOpen(true);
    goStep('cutting');
    await previewCorrection('retrace');
  }
  async function previewCorrection(tool = correction) {
    if (!data || !requireSaved()) return;
    if (tool === 'bridge_group') {
      await prepareBridges(points.width);
      return;
    }
    const value = await perform({
      operation: 'propose_correction',
      path: data.path,
      panel,
      correction: tool,
      parameters:
        tool === 'retrace'
          ? {}
          : tool === 'simplify_contours'
            ? { tolerance_mm: contourTolerance }
            : {
                start: [points.x, points.y],
                end: [points.x2, points.y2],
                center: [points.x, points.y],
                width_mm: points.width,
                radius_mm: points.radius,
                amount_mm: points.amount,
              },
      ...(protectedZones.length ? { preserved_zones: protectedZones } : {}),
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
  function adaptFormat(window: 'format' | 'series' = 'format') {
    if (!data || !native || busy || !requireSaved()) return;
    setError('');
    setVariantDialog(window);
  }
  async function duplicateProject(name: string, adaptation?: Data) {
    if (!data || busy || !requireSaved()) return;
    const response = await perform({
      operation: 'duplicate_project',
      path: data.path,
      expected_updated_utc: data.project.updated_utc,
      name,
      ...(adaptation ? { adaptation } : {}),
    });
    if (response) {
      setVariantDialog(false);
      goStep('motif');
      setRunChoice('');
      setMessages([
        adaptation
          ? 'Copie adaptée créée et analysée dans la bibliothèque locale. Le projet d’origine est inchangé.'
          : 'Variante indépendante créée dans la bibliothèque locale. Les calculs copiés restent liés à leurs anciens réglages ; toute modification doit être réanalysée ou recalculée.',
      ]);
    }
  }
  /** A kept composition becomes a project of its own; the open one keeps its drawing. */
  async function createFromComposition(entry: { id: string; title: string }) {
    if (!native || busy || !requireSaved()) return;
    let parent: string;
    try {
      parent = projectsFolder || (await defaultProjectsFolder());
    } catch (e) {
      setError(String(e));
      return;
    }
    const response = await perform({
      operation: 'create_project_from_composition',
      entry_id: entry.id,
      destination: newProjectPath(parent, `${entry.title}.svg`),
      title: entry.title,
    });
    if (!response) return;
    goStep('motif');
    setRunChoice('');
    setMessages([`Projet créé et analysé depuis « ${entry.title} ». Le projet précédent est inchangé.`]);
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
  return {
    projectsFolder,
    drafts,
    preparations,
    unreadableCreations,
    adoptLibrary,
    libraryRequest,
    requireSaved,
    create,
    chooseProjectsFolder,
    resetProjectsFolder,
    showLibrary,
    showProjects,
    startMotif,
    resumeDraft,
    demo,
    createGenerated,
    openProject,
    save,
    abandon,
    restoreProportions,
    inspectImport,
    frameImport,
    adaptFormat,
    analyze,
    applyFraming,
    straightenPhoto,
    calculate,
    exportReview,
    exportPanel,
    exportCuttingPackage,
    prepareBridge,
    prepareBridges,
    prepareThicken,
    prepareRepair,
    prepareRetrace,
    previewCorrection,
    backupProject,
    duplicateProject,
    createFromComposition,
    restoreProject,
  };
}

/** Project actions and the library lists they refresh. */
/** Saving asked while the entry is being copied: it follows the copy, with what the entry holds by then. */
export async function saveOnceCopied(settled: () => Promise<unknown>, entry: () => SaveEntry) {
  const { path } = entry();
  await settled();
  const now = entry();
  // Abandoned or left meanwhile: nothing to save any more.
  if (now.unsaved && now.path === path) return now.save();
}
type SaveEntry = { path?: string; unsaved: boolean; save: () => Promise<Data | undefined> };

export function useProjectActions(deps: ProjectActionDeps) {
  const [projectsFolder, setProjectsFolder] = useState(() => loadProjectsFolder(preferencesStorage));
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [preparations, setPreparations] = useState<CreationPreparation[]>([]);
  const [unreadableCreations, setUnreadableCreations] = useState<UnreadableCreation[]>([]);
  const pendingImport = useRef<PendingImport | null>(null);
  const actions = createProjectActions(deps, {
    projectsFolder,
    setProjectsFolder,
    drafts,
    setDrafts,
    preparations,
    setPreparations,
    unreadableCreations,
    setUnreadableCreations,
    pendingImport,
  });
  const entry = useRef<SaveEntry>(null!);
  entry.current = { path: deps.data?.path, unsaved: deps.unsaved, save: actions.save };
  return { ...actions, save: () => saveOnceCopied(deps.settled, () => entry.current) };
}

export type ProjectActions = ReturnType<typeof useProjectActions>;
