import { findingContext } from '../cuttingReviewSelection';
import { proposalMatches } from '../correctionGesture';
import { motifCatalog, motifImage } from '../motifLibrary';
import { parseError } from '../actionableError';
import { isProportionRefusal, launchSummary, proportionNotice, referencePanelSize } from '../configurationForm';
import { framingInput, photoInput, revisionsOfPicture } from '../importFraming';
import { overviewMotif, type PlatesConfig } from '../platesPreview';
import { svgImage } from '../workbench/display';
import { configurationReady } from '../sessionState';
import { cuttingReadiness } from '../cuttingReadiness';
import { displayedCalculationChoice } from '../cancellationDisplay';
import { presentCalculation } from '../resultPresentation';
import type { ReadonlyZone } from '../protectedZones.ts';
import type { CorrectionPoints, Data } from '../workbench/types';

/** A finding asked for from a list, a new object at each request: the drawing must bring it into view. */
export type LocateRequest = { value: Data };

export type WorkbenchModelInput = {
  data: Data | null;
  config: Data | null;
  unsaved: boolean;
  native: boolean;
  busy: boolean;
  error: string;
  unconfirmedProject: boolean;
  quantityDraft: { path: string; dirty: boolean; invalid?: boolean } | null;
  mode: string;
  panel: number;
  runChoice: string;
  solver: string;
  study: boolean;
  correction: string;
  points: CorrectionPoints;
  contourTolerance: number;
  protectedZones: readonly ReadonlyZone[];
  proposal: Data | null;
  showProposal: boolean;
  livePreview: Data | null;
  /** The selected finding of each project revision and panel. */
  findingSelections: Readonly<Record<string, Data>>;
};

/** Values the workbench displays, derived from the project copy and the selections. Display only: no worker operation. */
export function workbenchModel({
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
  livePreview: anyPreview,
  findingSelections,
}: WorkbenchModelInput) {
  // A running search keeps sending previews of its own panel while another one is displayed.
  const searching = anyPreview?.purpose === 'screening_not_verified';
  const livePreview = searching && anyPreview?.panel !== panel ? null : anyPreview;
  const catalogueSource = motifCatalog.entries.find(
    (row) => row.id === data?.project.source.catalog?.id && row.sourceSha256 === data?.project.source.sha256,
  );
  const original = data?.panels.find((x: Data) => x.index === panel);
  const proposalCurrent = proposalMatches(proposal, panel, correction, points, contourTolerance, protectedZones);
  const differences = mode === 'geometry' ? (livePreview ?? (proposalCurrent ? proposal : null)) : null;
  const selected =
    mode === 'geometry' && livePreview?.preview_svg
      ? { ...original, ...livePreview.after, preview_svg: livePreview.preview_svg }
      : mode === 'geometry' && proposal && showProposal && proposalCurrent
        ? { ...original, ...proposal.after, preview_svg: proposal.preview_svg }
        : original;
  const context = findingContext(data?.path, data?.project.active_revision, panel);
  // A selection belongs to an actual finding in this project's current report.
  // A new revision, preview or snapshot must not retain an old marker.
  const kept = findingSelections[context];
  // A place read by the laser inspection belongs to the analysed drawing, not to its findings.
  const finding =
    kept && (selected?.findings?.includes(kept) || (kept.code === 'LASER_ZONE' && selected === original)) ? kept : null;
  const settings = config?.settings,
    mechanics = config?.mechanical;
  const parsedIssue = error ? parseError(error) : null;
  const proportionReference = referencePanelSize(
    data && revisionsOfPicture(data.project),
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
  // A quantity left at its proposed value is only waiting to be saved: it is not a mistake to correct.
  const packageQuantityInvalid = quantityDraft?.path === data?.path && !!quantityDraft?.invalid;
  const exportState = cuttingReadiness({
    native,
    unconfirmed: unconfirmedProject,
    busy,
    unsaved,
    dirty: !!data?.project.dirty,
    hasRevision: !!data?.project.active_revision,
    pendingPreview: !!proposal || !!anyPreview,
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
    findingContext: context,
    finding,
    settings,
    mechanics,
    parsedIssue,
    framingSource,
    photoSource: photoInput(data),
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
    packageQuantityInvalid,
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
