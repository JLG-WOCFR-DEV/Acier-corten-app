import IssueNotice from '../IssueNotice';
import { operationIssue } from '../actionableError';
import type { ReactNode } from 'react';
import type { Data, Setter, CorrectionPoints } from '../workbench/types';
import type { ResultPresentation } from '../resultPresentation';
import type { ViewData } from '../plateGeometry';
import type { Motif } from '../motifCatalog';
import { Suspense } from 'react';
import { historyReason } from '../cancellationDisplay';
import CorrectionOverlay from '../CorrectionOverlay';
import DrawingCanvas, { type PlanView } from '../DrawingCanvas';
import { DEFAULT_LAYERS, LAYERS_KEY, drawableZones, readLayers, type PlanLayers } from '../planLayers';
import type { ReadonlyZone } from '../protectedZones';
import type { DrawingActions } from '../DrawingToolbar';
import type { LocateRequest } from '../shell/workbenchModel';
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
import { useRef, useState } from 'react';
import { useKeptScroll, type WorkspaceMemory } from '../workspaceMemory';
import { situatedProject } from '../situatedProject';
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
function storedLayers() {
  try {
    return readLayers(preferencesStorage.getItem(LAYERS_KEY));
  } catch {
    return DEFAULT_LAYERS;
  }
}
type WorkbenchPreviewProps = {
  memory?: WorkspaceMemory;
  mode: string;
  data: Data;
  unsaved: boolean;
  settings: Data;
  panel: number;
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
  setShowDifferences: Setter<boolean>;
  differences: Data | null | undefined;
  finding: Data | null | undefined;
  locateRequest: LocateRequest | null;
  correctionsOpen: boolean;
  drawingActions?: DrawingActions;
  onLeaveCorrection: () => void;
  correction: string;
  points: CorrectionPoints;
  protectedZones?: readonly ReadonlyZone[];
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
/** Under its plan when the window is narrow or the text large, the 3D view the user asked for would open off screen. */
function detailedViewTop(area: HTMLElement) {
  const [plan, detail] = [...area.querySelectorAll('.is-detailed > div')].map((node) => node.getBoundingClientRect());
  return detail && detail.top >= plan.bottom ? area.scrollTop + detail.top - area.getBoundingClientRect().top : 0;
}

export function WorkbenchPreview({
  memory,
  mode,
  data,
  unsaved,
  settings,
  panel,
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
  setShowDifferences,
  differences,
  finding,
  locateRequest,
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
  const area = useRef<HTMLElement>(null);
  useKeptScroll(
    area,
    JSON.stringify(['drawing', data.path, mode, view, panel]),
    memory?.scrolls,
    true,
    detailedViewTop,
  );
  const flatness = flatnessRows(selected?.metrics);
  const occlusion = occlusionText(selected?.metrics);
  const occlusionBands = heightBandRows(selected?.metrics);
  const [privacyKept] = useState(() => {
    const kept = memory?.privacy.get(data.path) ?? { open: false };
    memory?.privacy.set(data.path, kept);
    return kept;
  });
  const [privacyOpen, setPrivacyOpen] = useState(privacyKept.open);
  const showOverview = (visible: boolean) => {
    setOverview(visible);
    try {
      preferencesStorage.setItem(OVERVIEW_KEY, visible ? 'shown' : 'hidden');
    } catch {
      // The choice still applies to this session.
    }
  };
  const [layers, setLayers] = useState(storedLayers);
  const showLayer = (key: keyof PlanLayers, shown: boolean) => {
    const next = { ...layers, [key]: shown };
    setLayers(next);
    try {
      preferencesStorage.setItem(LAYERS_KEY, JSON.stringify(next));
    } catch {
      // The choice still applies to this session.
    }
  };
  const reserves: Data | undefined = data.solid_reserves;
  const located = (selected?.findings ?? []).some((row: Data) => row.position_mm);
  const layer = (id: keyof PlanLayers, label: string, reason = '') => ({
    id,
    label,
    reason,
    checked: layers[id],
    toggle: (shown: boolean) => showLayer(id, shown),
  });
  const analysed = selected ? '' : 'après l’analyse';
  const plan: PlanView | undefined =
    mode === 'geometry'
      ? {
          layers,
          onHideLoupe: () => showLayer('loupe', false),
          content: {
            metalSvg: selected?.preview_svg,
            reserves: reserves ? { border_mm: reserves.border_mm, zones: reserves.zones } : null,
            protections: protectedZones,
            change: showDifferences ? differences : null,
            findings: selected?.findings,
          },
          choices: [
            layer('mono', 'Noir et blanc'),
            layer('cuts', 'Traits de coupe', analysed),
            layer(
              'reserves',
              'Réserves pleines',
              reserves && (reserves.border_mm > 0 || drawableZones(reserves.zones).length > 0)
                ? ''
                : 'aucune dans le brief',
            ),
            layer('protections', 'Zones protégées', drawableZones(protectedZones).length ? '' : 'aucune tracée'),
            {
              id: 'changes',
              label: 'Ajouts et retraits',
              reason: differences ? '' : 'aucune correction en cours',
              checked: showDifferences,
              toggle: setShowDifferences,
            },
            layer('risk', 'Risque local', analysed || (located ? '' : 'aucun constat localisé')),
            layer('loupe', 'Loupe du constat choisi', analysed),
          ],
        }
      : undefined;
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
      findings={finding?.code === 'LASER_ZONE' ? [...(selected?.findings ?? []), finding] : (selected?.findings ?? [])}
      onFinding={setFinding}
      selectedFinding={finding}
      locateRequest={locateRequest}
      actions={drawingActions}
      plan={plan}
      drawings={memory?.drawings}
      place={JSON.stringify([data.path, panel, drawn.panel_width_mm, drawn.panel_height_mm])}
      correctionsActive={correctionsOpen && correction !== 'retrace'}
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
          'retrace',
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
          <img
            src={svgImage(selected.preview_svg, plan && layers.mono ? '#000000' : undefined)}
            alt={`Métal conservé du panneau ${panel}`}
          />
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
      {!plan && finding?.position_mm && (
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
    <section className="canvas-area" ref={area} aria-label="Tôle">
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
        <>
          <div className="quiet-state" role="status" data-cancellation="f08">
            <div>
              Ce calcul n’a pas de résultat complet : aucune déformée à montrer, seulement le modèle ci-dessous.
              Choisissez un calcul terminé dans l’historique.
              <details>
                <summary>Détails</summary>
                <p>{historyReason(latest) || runStatus(latest!)}</p>
              </details>
            </div>
          </div>
          <div className="unfinished-model">{drawing2D}</div>
        </>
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
                    situated={situatedProject({
                      path: data.path,
                      project: data.project,
                      report: data.report,
                      privacy_measurement: data.privacy_measurement,
                    })}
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
          <div className={'drawing-and-overview is-plan' + (overview && platesConfig ? ' has-overview' : '')}>
            <div className="drawing-column" role="group" aria-label="Plan 2D avec les découpes">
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
            <details
              className="flatness-indicators"
              open={privacyOpen}
              onToggle={(e) => {
                privacyKept.open = e.currentTarget.open;
                setPrivacyOpen(e.currentTarget.open);
              }}
            >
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
                    key={data.path}
                    path={data.path}
                    native={native}
                    busy={busy}
                    unsaved={unsaved}
                    dirty={!!data.project.dirty}
                    gapMm={settings.panels > 1 ? (settings.gap_mm ?? 0) : 0}
                    project={data.project}
                    recorded={data.privacy_measurement}
                    kept={privacyKept}
                    panel={panel}
                    protectedZones={protectedZones}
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
