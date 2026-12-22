import IssueNotice from '../IssueNotice';
import { operationIssue } from '../actionableError';
import type { CSSProperties, ReactNode } from 'react';
import type { Data, Setter, CorrectionPoints } from '../workbench/types';
import type { ResultPresentation } from '../resultPresentation';
import type { ViewData } from '../plateGeometry';
import type { Motif } from '../motifCatalog';
import { Suspense } from 'react';
import { historyReason } from '../cancellationDisplay';
import CorrectionOverlay from '../CorrectionOverlay';
import DrawingCanvas from '../DrawingCanvas';
import type { DrawingActions } from '../DrawingToolbar';
import { motifImage } from '../motifLibrary';
import { resultContext } from '../sessionState';
import ResultDrawing from '../ResultDrawing';
import View3DBoundary from '../View3DBoundary';
import { number, runStatus, svgImage } from '../workbench/display';
import { flatnessRows } from '../flatnessDisplay';
import { occlusionText, heightBandRows } from '../occlusionDisplay';
import '../flatnessDisplay.css';
import { lazy } from 'react';
import type { PlatesConfig, PlatesMotif } from '../platesPreview';
import { useState } from 'react';
import { preferencesStorage } from '../services/preferencesStore';
const Plate3D = lazy(() => import('../Plate3D'));
const PrivacySightlinePanel = lazy(() => import('../PrivacySightlinePanel'));
const PlatesPreview3D = lazy(() => import('../PlatesPreview3D'));
const ViewSheet = lazy(() => import('../ViewSheet'));
const OVERVIEW_KEY = 'oxypanel.platesOverview';
function readOverview() {
  try {
    return preferencesStorage.getItem(OVERVIEW_KEY) !== 'hidden';
  } catch {
    return true;
  }
}
type WorkbenchPreviewProps = {
  paneControls?: ReactNode;
  mode: string;
  proposal: Data | null | undefined;
  showProposal: boolean;
  data: Data;
  unsaved: boolean;
  settings: Data;
  panel: number;
  setPanel: Setter<number>;
  setFinding: Setter<Data | null>;
  view: string;
  setView: Setter<string>;
  latest: Data | null | undefined;
  summary: ResultPresentation;
  unfinished: boolean;
  visibleScene: { key: string; data: ViewData } | null;
  sceneError: string;
  retrySceneButton: ReactNode;
  sceneKey: string;
  mechanics: Data;
  drawn: Data;
  selected: Data | null | undefined;
  catalogueSource: Motif | undefined;
  showDifferences: boolean;
  differences: Data | null | undefined;
  finding: Data | null | undefined;
  correctionsOpen: boolean;
  drawingActions?: DrawingActions;
  onLeaveCorrection: () => void;
  correction: string;
  points: CorrectionPoints;
  protectedZones?: readonly (readonly number[])[];
  native: boolean;
  busy: boolean;
  setLivePreview: Setter<Data | null>;
  setPoints: Setter<CorrectionPoints>;
  perform: (payload: Data) => Promise<Data | undefined>;
  setProposal: Setter<Data | null>;
  setShowProposal: Setter<boolean>;
  platesConfig: PlatesConfig | null;
  platesMotif: PlatesMotif;
};
export function WorkbenchPreview({
  paneControls,
  mode,
  proposal,
  showProposal,
  data,
  unsaved,
  settings,
  panel,
  setPanel,
  setFinding,
  view,
  setView,
  latest,
  summary,
  unfinished,
  visibleScene,
  sceneError,
  retrySceneButton,
  sceneKey,
  mechanics,
  drawn,
  selected,
  catalogueSource,
  showDifferences,
  differences,
  finding,
  correctionsOpen,
  drawingActions,
  onLeaveCorrection,
  correction,
  points,
  protectedZones,
  native,
  busy,
  setLivePreview,
  setPoints,
  perform,
  setProposal,
  setShowProposal,
  platesConfig,
  platesMotif,
}: WorkbenchPreviewProps) {
  const [overview, setOverview] = useState(readOverview);
  const flatness = flatnessRows(selected?.metrics);
  const occlusion = occlusionText(selected?.metrics);
  const occlusionBands = heightBandRows(selected?.metrics);
  const [privacyOpen, setPrivacyOpen] = useState(false);
  const showOverview = (visible: boolean) => {
    setOverview(visible);
    try {
      preferencesStorage.setItem(OVERVIEW_KEY, visible ? 'shown' : 'hidden');
    } catch {
      // The choice still applies to this session.
    }
  };
  const drawing2D = (
    <DrawingCanvas
      key={JSON.stringify([
        data.path,
        panel,
        data.project.active_revision,
        drawn.panel_width_mm,
        drawn.panel_height_mm,
      ])}
      width={drawn.panel_width_mm}
      height={drawn.panel_height_mm}
      panel={panel}
      findings={selected?.findings ?? []}
      onFinding={setFinding}
      selectedFinding={finding}
      actions={drawingActions}
      correctionsActive={correctionsOpen}
      onLeaveCorrection={onLeaveCorrection}
      correctionOverlay={(viewport) =>
        mode === 'geometry' &&
        correctionsOpen &&
        ![
          'simplify_contours',
          'bridge_group',
          'reinforce_junction',
          'ai_retouch',
          'reinforcement_search',
          'composition_variants',
        ].includes(correction) &&
        selected ? (
          <CorrectionOverlay
            baseSvg={data.panels?.find((piece: Data) => piece.index === panel)?.preview_svg}
            viewport={viewport}
            width={drawn.panel_width_mm}
            height={drawn.panel_height_mm}
            panel={panel}
            path={data.path}
            revision={data.project.active_revision ?? ''}
            previewIdentity={JSON.stringify([data.project.source, data.project.settings, data.settings_base_sha256])}
            correction={correction}
            points={points}
            protectedZones={protectedZones}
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
                ...(protectedZones?.length ? { preserved_zones: protectedZones } : {}),
              }).then((value) => {
                if (value) {
                  setProposal(value);
                  setShowProposal(true);
                  setView('2d');
                }
              });
            }}
          />
        ) : null
      }
    >
      {selected ? (
        <div className="metal-preview">
          <img src={svgImage(selected.preview_svg)} alt={`Métal conservé du panneau ${panel}`} />
        </div>
      ) : catalogueSource ? (
        <div className="metal-preview">
          <img src={motifImage(catalogueSource)} alt="Source du catalogue, avant analyse géométrique" />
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
                  style={{ '--delta-mask': `url("${svgImage(differences[key])}")` } as CSSProperties}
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
            className="support-outline"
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
            // A halo around the numbered marker (radius max / 45), which would otherwise cover it.
            r={Math.max(drawn.panel_width_mm, drawn.panel_height_mm) / 22}
            className="finding-spot"
            strokeWidth={drawn.panel_width_mm / 150}
          />
        </svg>
      )}
    </DrawingCanvas>
  );
  return (
    <section className="canvas-area">
      <div className="canvas-toolbar">
        <div>
          <span className="eyebrow">
            {mode === 'results'
              ? 'EXAMEN DES RÉSULTATS'
              : mode === 'geometry' && differences?.purpose === 'screening_not_verified'
                ? 'CALCUL EN COURS · PISTE NON VÉRIFIÉE'
                : mode === 'geometry' && proposal && showProposal
                  ? 'PROPOSITION NON APPLIQUÉE'
                  : 'APERÇU DU MÉTAL'}
          </span>
          <h2>{data.project.name}</h2>
        </div>
        <span className={'badge ' + (data.project.dirty || unsaved ? 'warning' : 'neutral')}>
          {unsaved ? 'Réglages non enregistrés' : data.project.dirty ? 'Analyse à refaire' : 'Révision conservée'}
        </span>
        {paneControls}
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
          <button
            aria-pressed={view === 'sheet'}
            className={view === 'sheet' ? 'selected' : ''}
            onClick={() => setView('sheet')}
          >
            Planche cotée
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
          {summary.current ? 'Résultat du projet enregistré' : 'Résultat à actualiser'}
          {!summary.current && ' · Relancez le calcul pour ces réglages.'}
        </p>
      )}
      {mode === 'results' && latest && (
        <details className="result-context-details">
          <summary>Détails du calcul</summary>
          <p>
            Calcul {summary.id} · révision {summary.revision ?? 'non renseignée'} ·{' '}
            {resultContext(!!latest.current, unsaved).long}.
          </p>
        </details>
      )}
      {unfinished ? (
        <div className="quiet-state" role="status" data-cancellation="f08">
          <div>
            Ce calcul n’a pas de résultat complet. Choisissez un calcul terminé dans l’historique.
            <details>
              <summary>Détails</summary>
              <p>{historyReason(latest) || runStatus(latest!)}</p>
            </details>
          </div>
        </div>
      ) : view === '2d' && mode === 'results' && latest ? (
        visibleScene ? (
          <ResultDrawing data={visibleScene.data} />
        ) : (
          <div className="view3d-loading" role="status">
            {sceneError ? <IssueNotice alert issue={operationIssue(sceneError)} /> : 'Chargement du dessin…'}
            {retrySceneButton}
          </div>
        )
      ) : view === 'sheet' ? (
        visibleScene ? (
          <Suspense fallback={<div className="view3d-loading">Préparation de la planche…</div>}>
            <ViewSheet key={sceneKey} data={visibleScene.data} findings={selected?.findings} project={data} />
          </Suspense>
        ) : (
          <div className="view3d-loading" role="status">
            {sceneError ? <IssueNotice alert issue={operationIssue(sceneError)} /> : 'Préparation de la planche…'}
            {retrySceneButton}
            <button onClick={() => setView('2d')}>Revenir au dessin 2D</button>
          </div>
        )
      ) : view === '3d' ? (
        <div className="drawing-and-overview has-overview is-detailed">
          <div className="drawing-column" aria-label="Plan 2D avec les découpes">
            <span className="eyebrow">PLAN 2D · DÉCOUPE</span>
            {mode === 'results' && latest ? (
              visibleScene ? (
                <ResultDrawing data={visibleScene.data} />
              ) : (
                <p role="status">
                  {sceneError
                    ? 'Plan du calcul sélectionné indisponible.'
                    : 'Chargement du plan du calcul sélectionné…'}
                </p>
              )
            ) : (
              drawing2D
            )}
          </div>
          <div className="drawing-column" aria-label="Vue 3D détaillée">
            <span className="eyebrow">VUE 3D</span>
            {visibleScene ? (
              <View3DBoundary key={sceneKey} onExit={() => setView('2d')}>
                <Suspense fallback={<div className="view3d-loading">Chargement du rendu 3D…</div>}>
                  <Plate3D
                    initialView={mode === 'results' ? undefined : 'front'}
                    bendingProject={{ snapshot: data, native, busy, unsaved, perform }}
                    key={sceneKey}
                    data={visibleScene.data}
                    unsaved={unsaved}
                    materialName={mechanics.material?.name ?? ''}
                    materialGrade={mechanics.material?.grade}
                    showContextWarning={!(mode === 'results' && latest)}
                    onExit={() => setView('2d')}
                    findings={selected?.findings}
                    selectedFinding={finding}
                    onSelectFinding={setFinding}
                  />
                </Suspense>
              </View3DBoundary>
            ) : (
              <div className="view3d-loading" role="status">
                {sceneError ? <IssueNotice alert issue={operationIssue(sceneError)} /> : 'Préparation de l’aperçu 3D…'}
                {retrySceneButton}
                <button onClick={() => setView('2d')}>Revenir au dessin 2D</button>
              </div>
            )}
          </div>
        </div>
      ) : (
        <>
          <div className={'drawing-and-overview' + (overview && platesConfig ? ' has-overview' : '')}>
            <div className="drawing-column" aria-label="Plan 2D avec les découpes">
              <span className="eyebrow">PLAN 2D · DÉCOUPE</span>
              {drawing2D}
            </div>
            {platesConfig &&
              (overview ? (
                <aside className="plates-overview" aria-label="Aperçu 3D de l’assemblage">
                  <div className="plates-overview-header">
                    <span className="eyebrow">APERÇU 3D</span>
                    <button type="button" onClick={() => showOverview(false)}>
                      Masquer
                    </button>
                  </div>
                  <Suspense fallback={<div className="plates-preview" />}>
                    <PlatesPreview3D config={platesConfig} motif={platesMotif} />
                  </Suspense>
                </aside>
              ) : (
                <button type="button" className="plates-overview-show" onClick={() => showOverview(true)}>
                  Afficher l’aperçu 3D
                </button>
              ))}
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
                {mechanics.loads.pressure_MPa >= 0 ? '⊙ +Z' : '⊗ −Z'} · {number(mechanics.loads.pressure_MPa)} MPa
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
          {occlusion && (
            <p className="occlusion-line">
              <strong>{occlusion.summary}</strong>
              <span>{occlusion.detail}</span>
            </p>
          )}
          {occlusionBands.length > 0 && (
            <details className="flatness-indicators" onToggle={(e) => setPrivacyOpen(e.currentTarget.open)}>
              <summary>Intimité par hauteur et ligne de vue voisin</summary>
              <dl>
                {occlusionBands.map((band) => (
                  <div key={band.range}>
                    <dt>{band.range}</dt>
                    <dd>
                      <strong>{band.occluded0} de face</strong>
                      <span>{band.occluded45} à 45°</span>
                    </dd>
                  </div>
                ))}
              </dl>
              {privacyOpen && (
                <Suspense fallback={null}>
                  <PrivacySightlinePanel
                    key={`${data.path}:${data.project.active_revision}`}
                    path={data.path}
                    native={native}
                    busy={busy}
                    unsaved={unsaved}
                    dirty={!!data.project.dirty}
                    gapMm={settings.gap_mm ?? 0}
                    recorded={data.privacy_measurement}
                    perform={perform}
                  />
                </Suspense>
              )}
            </details>
          )}
          {flatness && (
            <details className="flatness-indicators" open={flatness.some((row) => row.alert)}>
              <summary>
                Tenue et planéité
                {flatness.some((row) => row.alert) ? ' · à examiner' : ' · indicateurs rapides'}
              </summary>
              <dl>
                {flatness.map((row) => (
                  <div key={row.label} className={row.alert ? 'is-alert' : ''}>
                    <dt>{row.label}</dt>
                    <dd>
                      <strong>{row.value}</strong>
                      <span>{row.detail}</span>
                    </dd>
                  </div>
                ))}
              </dl>
              <p>Ordres de grandeur provisoires, à confirmer avec l’atelier et un calcul pour le site.</p>
            </details>
          )}
        </>
      )}
    </section>
  );
}
