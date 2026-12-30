import { proposalMatches } from '../correctionGesture';
import { motifCatalog, motifImage } from '../motifLibrary';
import { parseError } from '../actionableError';
import {
  formIssuePlace,
  isProportionRefusal,
  launchSummary,
  proportionNotice,
  referencePanelSize,
} from '../configurationForm';
import { framingInput } from '../importFraming';
import { overviewMotif, type PlatesConfig } from '../platesPreview';
import { svgImage } from '../workbench/display';
import { configurationReady } from '../sessionState';
import { cuttingReadiness } from '../cuttingReadiness';
import { displayedCalculationChoice } from '../cancellationDisplay';
import { presentCalculation } from '../resultPresentation';
import type { CorrectionPoints, Data } from '../workbench/types';

/** Chosen finding, a new object at each choice. `reveal`: asked from the list, so the drawing must come into view. */
export type FindingSelection = { context: string; value: Data; reveal?: boolean };

export type WorkbenchModelInput = {
  data: Data | null;
  config: Data | null;
  unsaved: boolean;
  native: boolean;
  busy: boolean;
  error: string;
  motifsOpen: boolean;
  unconfirmedProject: boolean;
  quantityDraft: { path: string; dirty: boolean } | null;
  mode: string;
  panel: number;
  runChoice: string;
  solver: string;
  study: boolean;
  correction: string;
  points: CorrectionPoints;
  contourTolerance: number;
  proposal: Data | null;
  showProposal: boolean;
  livePreview: Data | null;
  findingSelection: FindingSelection | null;
};

/** Values the workbench displays, derived from the project copy and the selections. Display only: no worker operation. */
export function workbenchModel({
  data,
  config,
  unsaved,
  native,
  busy,
  error,
  motifsOpen,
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
  proposal,
  showProposal,
  livePreview,
  findingSelection,
}: WorkbenchModelInput) {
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
  const panelRuns: Data[] = data?.runs.filter((r: Data) => r.panel === panel) ?? [];
  const shownChoice = displayedCalculationChoice(panelRuns, runChoice);
  const chosen = shownChoice === 'geometry' ? undefined : panelRuns.find((r: Data) => r.id === shownChoice);
  const latest = chosen ?? null;
  const unfinished = !!latest && (latest.data?.execution_status ?? latest.execution_status) !== 'completed';
  const newestStatus = panelRuns[0]?.data?.execution_status ?? panelRuns[0]?.execution_status;
  const summary = presentCalculation(latest, unsaved),
    results = summary.usable ? latest?.results : null;
  const sceneRun = mode === 'results' ? latest : null;
  return {
    catalogueSource,
    original,
    proposalCurrent,
    differences,
    selected,
    findingContext,
    finding,
    settings,
    mechanics,
    parsedIssue,
    issueInParameters,
    framingSource,
    framingAvailable,
    activeFraming,
    proportions,
    platesConfig,
    platesMotif,
    calculSummary,
    drawn,
    usable,
    packagePanelsReady,
    packageQuantityReady,
    exportState,
    panelRuns,
    chosen,
    latest,
    unfinished,
    newestStatus,
    summary,
    results,
    sceneRun,
  };
}

export type WorkbenchModel = ReturnType<typeof workbenchModel>;
