import { Activity, useId, useState } from 'react';
import type { ProtectedZone } from '../protectedZones';
import { lazy, Suspense } from 'react';
import type { Data, Setter, CorrectionPoints } from '../workbench/types';
import type { ProportionNotice } from '../configurationForm';
import type { CuttingReadiness } from '../cuttingReadiness';
import { openReport } from '../services/desktopService';
import { onDemand } from '../onDemand';
import { CONFIGURATION_GROUPS } from '../configurationForm';
import { cuttingFindingTitle, cuttingEvidence } from '../cuttingFindings';
import { findingMessage, findingSummary } from '../journeyMessages';
import { ActionIcon } from '../ActionIcon';
import { analysedMaskRepairNotice } from '../maskRepair';
import { IMAGE_READINGS } from '../imageReading';
import { decimals, number } from '../workbench/display';
import Field from '../workbench/Field';
import PanelFormatSelect from '../workbench/PanelFormatSelect';
import CuttingReview from '../CuttingReview';
import DxfChecks from '../DxfChecks';
import { retraceLoss } from '../correctionGesture';
import { verdictBadge, verdictRows, type Verdict } from '../verdictDisplay';

/** Cutting findings a change of the drawing can lift (finding_repair.TITLES without the island). */
const REPAIRABLE_FINDINGS = new Set([
  'CLOSE_CUTS',
  'CLOSE_CUTS_MORE',
  'SMALL_CUTOUT',
  'CUTOUT_NECK',
  'CUTOUT_TIP',
  'THIN_METAL',
  'EROSION_DISCONNECTION',
  'EROSION_COLLAPSE',
  'CUT_DENSITY',
  'LONG_BRIDGE',
  'OPEN_AREA',
  'CANTILEVER',
]);

// Behind « Corrections réversibles », closed when a project opens: fetched with the project, drawn when unfolded.
const RecipePanel = onDemand(() => import('../RecipePanel'));
const JunctionReinforcePanel = lazy(() => import('../JunctionReinforcePanel'));
const LaserZones = lazy(() => import('../LaserZones'));
const AiRetouchPanel = lazy(() => import('../AiRetouchPanel'));
const ReinforcementSearchPanel = lazy(() => import('../ReinforcementSearchPanel'));
const CompositionVariantsPanel = lazy(() => import('../CompositionVariantsPanel'));
type GeometryParametersProps = {
  stage: 'motif' | 'cutting';
  settings: Data;
  edit: (section: string, key: string, value: any) => void;
  proportions: ProportionNotice | null;
  restoreProportions: () => void;
  data: Data;
  config: Data;
  busy: boolean;
  native: boolean;
  unsaved: boolean;
  exportState: CuttingReadiness;
  panel: number;
  correctionsOpen: boolean;
  setCorrectionsOpen: Setter<boolean>;
  correction: string;
  setCorrection: Setter<string>;
  setProposal: Setter<Data | null>;
  setLivePreview: Setter<Data | null>;
  points: CorrectionPoints;
  setPoints: Setter<CorrectionPoints>;
  contourTolerance: number;
  setContourTolerance: Setter<number>;
  protectedZones: ProtectedZone[];
  setProtectedZones: (zones: ProtectedZone[]) => void;
  usable: boolean;
  previewCorrection: () => Promise<void>;
  proposal: Data | null | undefined;
  livePreview?: Data | null;
  setFinding: Setter<Data | null>;
  showDifferences: boolean;
  setShowDifferences: Setter<boolean>;
  showProposal: boolean;
  setShowProposal: Setter<boolean>;
  perform: (payload: Data) => Promise<Data | undefined>;
  onFrame?: () => void;
  onAdapt?: () => void;
  onSeries?: () => void;
  onCreateFromComposition: (entry: { id: string; title: string }) => void;
  onCompare?: () => void;
  importBlocked?: boolean;
  onReviewLocate?: (panel: number, finding: Data | null) => void;
};
export function GeometryParameters({
  stage,
  settings,
  edit,
  proportions,
  restoreProportions,
  data,
  config,
  busy,
  native,
  unsaved,
  exportState,
  panel,
  correctionsOpen,
  setCorrectionsOpen,
  correction,
  setCorrection,
  setProposal,
  setLivePreview,
  points,
  setPoints,
  contourTolerance,
  setContourTolerance,
  protectedZones,
  setProtectedZones,
  usable,
  previewCorrection,
  proposal,
  livePreview,
  setFinding,
  showDifferences,
  setShowDifferences,
  showProposal,
  setShowProposal,
  perform,
  onFrame,
  onAdapt,
  onSeries,
  onCreateFromComposition,
  onCompare,
  importBlocked,
  onReviewLocate,
}: GeometryParametersProps) {
  const repairNotice = analysedMaskRepairNotice(data.source_import);
  return (
    <>
      <Activity mode={stage === 'cutting' ? 'visible' : 'hidden'}>
        <CuttingReview
          data={data}
          busy={busy}
          unsaved={unsaved}
          native={native}
          disabled={importBlocked || !!proposal || !!livePreview}
          perform={perform}
          onLocate={onReviewLocate}
        />
        {native && data.project.active_revision && !data.project.dirty && onReviewLocate && (
          <Suspense fallback={null}>
            <LaserZones
              key={data.path}
              path={data.path}
              revision={data.project.active_revision}
              panel={panel}
              disabled={busy || unsaved || !!proposal || !!livePreview}
              perform={perform}
              onLocate={onReviewLocate}
            />
          </Suspense>
        )}
      </Activity>
      <Activity mode={stage === 'motif' ? 'visible' : 'hidden'}>
        <section className="form-group" data-form-group="dimensions" aria-labelledby="group-dimensions">
          <h2 id="group-dimensions">{CONFIGURATION_GROUPS[0]}</h2>
          {onCompare && (
            <button
              type="button"
              className="full"
              disabled={busy || !native || importBlocked}
              onClick={(event) => {
                event.currentTarget.focus();
                onCompare();
              }}
            >
              <ActionIcon name="check" />
              Comparer le motif
            </button>
          )}
          {onFrame && (
            <button
              type="button"
              className="full"
              disabled={busy || unsaved || !native || importBlocked}
              onClick={(event) => {
                event.currentTarget.focus();
                onFrame();
              }}
            >
              <ActionIcon name="crop" /> Cadrer l’image
            </button>
          )}
          {onAdapt && (
            <button
              type="button"
              className="full"
              disabled={busy || unsaved || !native || importBlocked || data.project.dirty}
              onClick={(event) => {
                event.currentTarget.focus();
                onAdapt();
              }}
            >
              <ActionIcon name="crop" /> Adapter à un autre format…
            </button>
          )}
          {onSeries && (
            <button
              type="button"
              className="full"
              disabled={busy || unsaved || !native || importBlocked || data.project.dirty}
              onClick={(event) => {
                event.currentTarget.focus();
                onSeries();
              }}
            >
              <ActionIcon name="copy" /> Composer une série…
            </button>
          )}
          <PanelFormatSelect
            widthMm={settings.panel_width_mm}
            heightMm={settings.panel_height_mm}
            onChange={([width, height]) => {
              edit('settings', 'panel_width_mm', width);
              edit('settings', 'panel_height_mm', height);
            }}
          />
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
        {(data.input_metadata
          ? data.input_metadata.format === 'raster'
          : /\.(png|jpe?g|webp)$/i.test(data.project.source.original_name)) && (
          <>
            {' '}
            <div className="divider" />
            <h2>Lecture du motif</h2>
            <label className="field">
              <span>Lecture de l’image</span>
              <select
                value={config.raster.reading ?? 'light'}
                onChange={(e) => edit('raster', 'reading', e.target.value)}
              >
                {IMAGE_READINGS.map((reading) => (
                  <option key={reading.value} value={reading.value}>
                    {reading.label}
                  </option>
                ))}
              </select>
            </label>
            <Field
              required
              label="Seuil noir / blanc"
              value={config.raster.threshold}
              min={1}
              max={254}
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
            {repairNotice && (
              <p className="helper" role="note">
                {repairNotice}
              </p>
            )}
            <details>
              <summary>Nettoyer le motif</summary>
              <p className="helper">0 désactive le réglage. Les petits trous sont conservés.</p>
              <Field
                required
                label="Petits îlots à retirer"
                unit="mm²"
                step="0.1"
                min={0}
                max={100}
                value={config.raster.dust_area_mm2 === undefined ? 0 : config.raster.dust_area_mm2}
                onChange={(v) => edit('raster', 'dust_area_mm2', v)}
              />
              <Field
                required
                label="Lissage"
                unit="mm"
                step="0.01"
                min={0}
                max={Math.min(0.15, settings.tolerance_mm)}
                value={config.raster.smoothing_mm === undefined ? 0 : config.raster.smoothing_mm}
                onChange={(v) => edit('raster', 'smoothing_mm', v)}
              />
              <Field
                required
                label="Simplification"
                unit="mm"
                step="0.01"
                min={0}
                max={Math.min(0.15, settings.tolerance_mm)}
                value={config.raster.simplify_mm === undefined ? 0 : config.raster.simplify_mm}
                onChange={(v) => edit('raster', 'simplify_mm', v)}
              />
            </details>
          </>
        )}
        {data.original_image && (
          <details>
            <summary>Comparer à l’image maîtresse originale</summary>
            <img
              src={data.original_image}
              alt="Image importée avant vectorisation, composition complète"
              className="geometry-original"
            />
            <p className="helper">
              L’aperçu central montre le panneau vectorisé. Cette image est la composition originale complète.
            </p>
          </details>
        )}
      </Activity>
      <Activity mode={stage === 'cutting' ? 'visible' : 'hidden'}>
        {onCompare && (
          <button
            className="full"
            disabled={!native || busy || importBlocked || !!proposal || !!livePreview}
            onClick={(e) => {
              e.currentTarget.focus();
              onCompare();
            }}
          >
            <ActionIcon name="search" />
            Inspecter le motif
          </button>
        )}
        {onFrame && (
          <button
            className="full"
            disabled={!native || busy || importBlocked || unsaved || !!proposal || !!livePreview}
            onClick={(e) => {
              e.currentTarget.focus();
              onFrame();
            }}
          >
            <ActionIcon name="crop" />
            Cadrer l’image
          </button>
        )}
        <section className="export-readiness" aria-label="Préparation de l’export" role="status" aria-live="polite">
          <span className={'badge ' + exportState.tone}>{exportState.title}</span>
          <p className="helper">{exportState.next}</p>
        </section>
        <details>
          <summary>Détails de l’export</summary>
          <p className="helper">
            DXF en mm, contours fermés sur les calques DECOUPE_INTERIEURE et DECOUPE_EXTERIEURE. Appliquez les
            propositions avant l’export ; les observations et règles atelier restent à examiner.
          </p>
          <DxfChecks checks={data.panels?.[panel - 1]?.dxf_roundtrip?.checks} />
        </details>
        {proposal && (
          <>
            {proposal.operation === 'bridge_group' && proposal.parameters.specks && (
              <p className="helper">
                {number(proposal.parameters.specks.count)} miette(s) de métal détachée(s) de moins de{' '}
                {number(proposal.parameters.specks.area_mm2)} mm² : trop petites pour un pont, elles seront retirées.
              </p>
            )}
            {proposal.operation === 'bridge_group' && proposal.parameters.bridges.length > 0 && (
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
            {proposal.finding_repair && (
              <section className="finding-repair" aria-label="Correction d’un constat">
                <h3>Correction du constat · {cuttingFindingTitle(proposal.finding_repair.code)}</h3>
                <p className="helper">
                  {proposal.finding_repair.chosen} ·{' '}
                  {proposal.finding_repair.lifted ? 'constat levé' : 'constat réduit, pas encore levé'}
                </p>
                <p className="helper">{proposal.finding_repair.notice}</p>
              </section>
            )}
            <details className="proposal-details">
              <summary>Détails de la correction</summary>
              <p className="helper">
                Métal ajouté : {number(proposal.added_metal_mm2)} mm² ; retiré : {number(proposal.removed_metal_mm2)}{' '}
                mm². Régions : {proposal.before.metrics.metal_components} → {proposal.after.metrics.metal_components}.
              </p>
              {Array.from(
                new Set<string>([...proposal.before.findings, ...proposal.after.findings].map((f) => f.code)),
              ).map((code) => {
                const count = (list: { code: string }[]) => list.filter((f) => f.code === code).length;
                const before = count(proposal.before.findings),
                  after = count(proposal.after.findings);
                return (
                  <p key={code}>
                    {cuttingFindingTitle(code)} · {before} → {after}
                  </p>
                );
              })}
              {proposal.junction_summary && (
                <p className="helper">
                  Surpoids : {proposal.junction_summary.mass_delta_g >= 0 ? '+' : ''}
                  {decimals(proposal.junction_summary.mass_delta_g, 2)} g · coupe :{' '}
                  {proposal.junction_summary.cut_length_delta_mm >= 0 ? '+' : ''}
                  {decimals(proposal.junction_summary.cut_length_delta_mm, 1)} mm · zones protégées :{' '}
                  {proposal.junction_summary.preserved_zones_intact ? 'intactes' : 'modifiées'}.
                </p>
              )}
              {proposal.change_metrics && (
                <p className="helper">
                  Écart mesuré du contour : {number(proposal.change_metrics.boundary_deviation_mm, 5)} mm. Sommets :{' '}
                  {proposal.change_metrics.vertices_before} → {proposal.change_metrics.vertices_after}.
                </p>
              )}
            </details>
            <label className="check">
              <input type="checkbox" checked={showDifferences} onChange={(e) => setShowDifferences(e.target.checked)} />
              Montrer le métal ajouté et retiré
            </label>
            <label className="check">
              <input type="checkbox" checked={showProposal} onChange={(e) => setShowProposal(e.target.checked)} />
              Afficher après correction
            </label>
          </>
        )}
        <details open={correctionsOpen} onToggle={(event) => setCorrectionsOpen(event.currentTarget.open)}>
          <summary>Corrections réversibles</summary>
          {/* A one-click finding repair chose its own correction: the tool form would describe another one. */}
          {!proposal?.finding_repair && (
            <>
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
                  <option value="reinforce_junction">Renforcer un raccord (congé protégé)</option>
                  <option value="ai_retouch">Réinsérer une retouche image IA (hors masque protégé)</option>
                  <option value="reinforcement_search">Chercher des renforts (calcul mécanique)</option>
                  <option value="composition_variants">Comparer des compositions (bambou B3)</option>
                  <option value="thicken">Épaissir le métal dans le plan</option>
                  <option value="remove_hole">Supprimer un évidement</option>
                  <option value="simplify_contours">Simplifier les petits segments du contour</option>
                  {/* Kept as the shown choice when another project, without an image, opens meanwhile. */}
                  {(data.image_retrace || correction === 'retrace') && (
                    <option value="retrace">Retracer depuis l’image d’origine</option>
                  )}
                </select>
              </label>
              {correction !== 'retrace' && (
                <p className="helper">
                  Positions dans le dessin : X vers la droite, Y vers le bas. Une proposition reste un aperçu jusqu’à
                  son application.
                </p>
              )}
              {correction === 'reinforce_junction' ? (
                <Suspense fallback={null}>
                  <JunctionReinforcePanel
                    key={`${data.path}:${panel}`}
                    path={data.path}
                    panel={panel}
                    previewSvg={data.panels?.find((piece: Data) => piece.index === panel)?.preview_svg}
                    widthMm={settings.panel_width_mm}
                    heightMm={settings.panel_height_mm}
                    native={native}
                    busy={busy}
                    usable={usable}
                    perform={perform}
                    preserved={protectedZones}
                    onPreservedChange={setProtectedZones}
                    onSelectProposal={(value) => {
                      setLivePreview(null);
                      setProposal(value);
                      setShowProposal(true);
                      setShowDifferences(true);
                    }}
                    onKeepOriginal={() => {
                      setProposal(null);
                      setLivePreview(null);
                      setFinding(null);
                    }}
                  />
                </Suspense>
              ) : correction === 'ai_retouch' ? (
                <Suspense fallback={null}>
                  <AiRetouchPanel
                    key={`${data.path}:${panel}`}
                    path={data.path}
                    panel={panel}
                    widthMm={settings.panel_width_mm}
                    heightMm={settings.panel_height_mm}
                    native={native}
                    busy={busy}
                    usable={usable}
                    archives={data.ai_retouch_archives}
                    perform={perform}
                    preserved={protectedZones}
                    onPreservedChange={setProtectedZones}
                    onSelectProposal={(value) => {
                      setLivePreview(null);
                      setProposal(value);
                      setShowProposal(true);
                      setShowDifferences(true);
                    }}
                    onKeepOriginal={() => {
                      setProposal(null);
                      setLivePreview(null);
                      setFinding(null);
                    }}
                  />
                </Suspense>
              ) : correction === 'reinforcement_search' ? (
                <Suspense fallback={null}>
                  <ReinforcementSearchPanel
                    key={`${data.path}:${panel}`}
                    path={data.path}
                    panel={panel}
                    revision={data.project.active_revision ?? ''}
                    widthMm={settings.panel_width_mm}
                    heightMm={settings.panel_height_mm}
                    previewSvg={data.panels?.find((piece: Data) => piece.index === panel)?.preview_svg}
                    mechanics={config?.mechanical}
                    thicknessMm={settings.thickness_mm}
                    unsaved={unsaved}
                    native={native}
                    busy={busy}
                    usable={usable}
                    perform={perform}
                    preserved={protectedZones}
                    onPreservedChange={setProtectedZones}
                    onSelectProposal={(value) => {
                      setLivePreview(null);
                      setProposal(value);
                      setShowProposal(true);
                      setShowDifferences(true);
                    }}
                    onKeepOriginal={() => {
                      setProposal(null);
                      setLivePreview(null);
                      setFinding(null);
                    }}
                  />
                </Suspense>
              ) : correction === 'composition_variants' ? (
                <Suspense fallback={null}>
                  <CompositionVariantsPanel
                    key={`${data.path}:${panel}`}
                    path={data.path}
                    panel={panel}
                    revision={data.project.active_revision ?? ''}
                    hasRecipe={Boolean(data.recipe)}
                    widthMm={settings.panel_width_mm}
                    heightMm={settings.panel_height_mm}
                    previewSvg={data.panels?.find((piece: Data) => piece.index === panel)?.preview_svg}
                    native={native}
                    busy={busy}
                    usable={usable}
                    preserved={protectedZones}
                    onPreservedChange={setProtectedZones}
                    perform={perform}
                    unsaved={unsaved}
                    onCreateProject={onCreateFromComposition}
                    onKeepOriginal={() => {
                      setProposal(null);
                      setLivePreview(null);
                      setFinding(null);
                    }}
                  />
                </Suspense>
              ) : correction === 'bridge_group' ? (
                <>
                  <Field
                    label="Largeur des ponts"
                    value={points.width}
                    unit="mm"
                    onChange={(v) => setPoints((p) => ({ ...p, width: v }))}
                  />
                  <p className="helper">
                    Jusqu’à 64 ponts, préparés ensemble. Les miettes détachées de moins de 1,5 mm² sont retirées.
                    Vérifiez chaque liaison ; une application crée une seule révision et peut être annulée.
                  </p>
                </>
              ) : correction === 'retrace' ? (
                <p className="helper">
                  {!data.image_retrace
                    ? 'Ce projet ne garde pas d’image de départ à retracer.'
                    : `Le contour est tracé de nouveau depuis l’image importée. ${retraceLoss(data.image_retrace.corrections)} Comparez avant d’appliquer ; « Annuler » rend le dessin actuel.`}
                </p>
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
              {correction !== 'reinforce_junction' &&
                correction !== 'ai_retouch' &&
                correction !== 'reinforcement_search' && (
                  <button
                    className="full"
                    disabled={!native || busy || !usable || (correction === 'retrace' && !data.image_retrace)}
                    onClick={() => void previewCorrection()}
                  >
                    Prévisualiser la proposition
                  </button>
                )}
            </>
          )}
          {!proposal?.finding_repair &&
            correction !== 'bridge_group' &&
            correction !== 'reinforce_junction' &&
            correction !== 'ai_retouch' &&
            correction !== 'reinforcement_search' &&
            correction !== 'composition_variants' &&
            correction !== 'retrace' && (
              <Suspense fallback={<p role="status">Chargement de la recette…</p>}>
                <RecipePanel
                  key={data.path}
                  usable={usable}
                  recipe={data.recipe ?? null}
                  path={data.path}
                  panel={panel}
                  correction={correction}
                  points={points}
                  protectedZones={protectedZones}
                  native={native}
                  busy={busy}
                  perform={perform}
                  onPreview={(svg) => setLivePreview(svg ? { preview_svg: svg } : null)}
                />
              </Suspense>
            )}
        </details>
      </Activity>
    </>
  );
}

type GeometryInspectionProps = {
  selected: Data | null | undefined;
  original: Data | null | undefined;
  native: boolean;
  busy: boolean;
  usable: boolean;
  proposal: Data | null | undefined;
  livePreview: Data | null | undefined;
  prepareBridges: (widthMm?: number) => Promise<void>;
  mode: string;
  finding: Data | null | undefined;
  setFinding: Setter<Data | null>;
  setView: Setter<string>;
  prepareBridge: (center?: number[]) => Promise<void>;
  prepareThicken?: (finding: Data) => Promise<void>;
  prepareRepair?: (finding: Data) => Promise<void>;
  /** Absent when the project keeps no image to trace again. */
  prepareRetrace?: () => Promise<void>;
  setError: Setter<string>;
  /** The criterion opened by hand on each report, found again when the panel comes back. */
  criteria?: Map<string, string | null>;
  place?: string;
};
export function GeometryInspection({
  selected,
  original,
  native,
  busy,
  usable,
  proposal,
  livePreview,
  prepareBridges,
  mode,
  finding,
  setFinding,
  setView,
  prepareBridge,
  prepareThicken,
  prepareRepair,
  prepareRetrace,
  setError,
  criteria,
  place = '',
}: GeometryInspectionProps) {
  const rows = selected ? verdictRows<Data>(selected.verdict as Verdict | undefined, selected.findings) : null;
  const badge = selected?.verdict && rows ? verdictBadge(selected.verdict as Verdict) : null;
  const detailId = useId();
  const [filter, setFilterState] = useState<{ criterion: string | null; finding: typeof finding } | undefined>(() => {
    const criterion = finding ? undefined : criteria?.get(place);
    return criterion === undefined ? undefined : { criterion, finding };
  });
  const setFilter = (next: { criterion: string | null; finding: typeof finding }) => {
    setFilterState(next);
    criteria?.set(place, next.criterion);
  };
  // A selection opens its criterion; one that goes away, as when a proposal is tried, leaves the list open.
  const active =
    finding && filter?.finding !== finding
      ? rows?.find((row) => row.findings.includes(finding))
      : rows?.find((row) => row.criterion === filter?.criterion);
  const findingItem = (f: Data, i: number) => (
    <div key={i} className="finding-item" data-finding-severity={f.severity}>
      <button
        className={'finding ' + (finding === f ? 'focused' : '')}
        onClick={() => {
          if (active) setFilter({ criterion: active.criterion, finding: f });
          setFinding(f);
          setView('2d');
        }}
      >
        <span>
          {f.severity === 'error' ? '●' : '◐'} {cuttingFindingTitle(f.code)}
        </span>
        <p>{findingSummary(f)}</p>
        <small>
          {f.position_mm ? (f.cluster_bounds_mm ? 'Localiser le plus serré ↗' : 'Localiser ↗') : 'Observation globale'}
        </small>
      </button>
      {!f.evidence?.source_mm_per_pixel && <p className="finding-next">{findingMessage(f.code).next}</p>}
      <details>
        <summary>Détails</summary>
        <p>{f.message}</p>
        <dl>
          <dt>Code</dt>
          <dd>{f.code}</dd>
        </dl>
        {f.evidence && (
          <>
            <p>{cuttingEvidence(f.evidence)}</p>
            <pre>{JSON.stringify(f.evidence, null, 2)}</pre>
          </>
        )}
      </details>
      {f.code === 'DISCONNECTED_METAL' && (
        <button
          className="full"
          disabled={!native || busy || !usable || !!proposal || !!livePreview}
          onClick={() => void prepareBridge(f.position_mm)}
        >
          <ActionIcon name="bridge" />
          Relier l’îlot
        </button>
      )}
      {(f.code === 'THIN_METAL' || f.code === 'CLOSE_CUTS') && f.position_mm && prepareThicken && (
        <button
          className="full"
          disabled={!native || busy || !usable || !!proposal || !!livePreview}
          onClick={() => void prepareThicken(f)}
        >
          <ActionIcon name="tools" />
          Épaissir cette zone
        </button>
      )}
      {f.code === 'STEPPED_CONTOUR' && prepareRetrace && (
        <button
          className="full"
          disabled={!native || busy || !usable || !!proposal || !!livePreview}
          onClick={() => void prepareRetrace()}
        >
          <ActionIcon name="reset" />
          Retracer depuis l’image d’origine
        </button>
      )}
      {REPAIRABLE_FINDINGS.has(f.code) && (f.severity === 'warning' || f.severity === 'error') && prepareRepair && (
        <button
          className="full"
          disabled={!native || busy || !usable || !!proposal || !!livePreview}
          title="Essaie les corrections de la recherche de renforts, jugées par l’analyse de découpe seule"
          onClick={() => void prepareRepair(f)}
        >
          <ActionIcon name="tools" />
          Corriger ce constat
        </button>
      )}
    </div>
  );
  return (
    <>
      <span className="eyebrow">CONTRÔLE GÉOMÉTRIQUE</span>
      <h2>{rows ? 'Verdict par critère' : 'Points à examiner'}</h2>
      {selected ? (
        <>
          {badge ? (
            <span className={'badge ' + badge.tone} data-verdict-status={selected.verdict.status}>
              {badge.label}
            </span>
          ) : (
            <span
              className={
                'badge ' +
                (selected.geometry_status === 'rejected' ? 'danger' : selected.findings.length ? 'warning' : 'neutral')
              }
            >
              {selected.geometry_status === 'rejected'
                ? 'Découpe à corriger'
                : selected.findings.length
                  ? selected.findings.length + (selected.findings.length === 1 ? ' observation' : ' observations')
                  : 'Aucune observation'}
            </span>
          )}
          {rows && (
            <div className="verdict-pills" role="group" aria-label="Verdict par critère">
              {rows.map((row) => (
                <button
                  key={row.criterion}
                  type="button"
                  data-verdict-criterion={row.criterion}
                  data-verdict-status={row.status}
                  aria-pressed={row === active}
                  aria-controls={row === active ? detailId : undefined}
                  title={row.statusLabel}
                  onClick={() => setFilter({ criterion: row === active ? null : row.criterion, finding })}
                >
                  <span className={'verdict-icon ' + row.tone} aria-hidden="true">
                    {row.icon}
                  </span>
                  {row.label}
                  {row.findings.length > 0 && <small> {row.findings.length}</small>}
                  <span className="sr-only"> · {row.statusLabel}</span>
                </button>
              ))}
            </div>
          )}
          {original?.metrics?.metal_components > 2 && (
            <button
              className="full"
              disabled={!native || busy || !usable || !!proposal || !!livePreview}
              onClick={() => void prepareBridges()}
            >
              <ActionIcon name="bridge" />
              Relier les îlots
            </button>
          )}
          {mode === 'geometry' && (!!proposal || !!livePreview) && (
            <p className="helper">
              {livePreview?.purpose === 'screening_not_verified'
                ? 'Calcul en cours : meilleure piste provisoire, pas encore vérifiée. Elle ne peut pas être appliquée.'
                : 'Aperçu non appliqué. Appliquez la correction pour la conserver.'}
            </p>
          )}
          {active && (
            <section id={detailId} className="verdict-detail" aria-label={active.label}>
              <strong>
                {active.label} · {active.statusLabel}
              </strong>
              <p className="helper">{active.source}</p>
              <p>{active.detail}</p>
              {active.findings.length > 0 && (
                <div className="finding-list">
                  {active.findings.map((f) => findingItem(f, selected.findings.indexOf(f)))}
                </div>
              )}
            </section>
          )}
          {!rows && <div className="finding-list">{selected.findings.map(findingItem)}</div>}
          {!rows && selected.findings.length === 0 && (
            <div className="quiet-state">
              <span>✓</span>
              <p>Aucune observation géométrique.</p>
            </div>
          )}
          <button
            className="full"
            disabled={!native || busy || !!proposal || !!livePreview}
            onClick={() => openReport(selected.report_path).catch((e) => setError(String(e)))}
          >
            <ActionIcon name="open" />
            Rapport géométrique
          </button>
        </>
      ) : (
        <p className="helper">Les observations apparaîtront après l’analyse du motif.</p>
      )}
      <details className="scope-note">
        <summary>Détails de la revue</summary>
        <p>
          Chaque critère indique la source de ses seuils. Le maillage et la géométrie ne suffisent pas à vérifier la
          résistance d’un montage réel.
        </p>
      </details>
    </>
  );
}
