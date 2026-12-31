import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react';
import type { Motif } from './motifCatalog';
import type { MotifOptions } from './motifProperties';
import {
  calculateSelfWeight,
  matchesProjectPanel,
  type ProjectWeightPanel,
  weightSettingsError,
  type WeightModel,
  type WeightSupport,
} from './selfWeight';
import { loadWeightModel } from './services/selfWeightResources';
import { nonlinearSettingsError, type NonlinearSettings, type NonlinearResult } from './nonlinearWeight';
import { runNonlinearWeight } from './services/nonlinearWeightService';
import { supportNames } from './loadOverlay';
import View3DBoundary from './View3DBoundary';
import './studyPreview.css';
import './browserMechanics.css';

const Plate3D = lazy(() => import('./Plate3D'));
const SoftwarePlate3D = lazy(() => import('./SoftwarePlate3D'));
const fmt = (value: number | undefined) =>
  value === undefined ? '—' : new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 5 }).format(value);
type SimulationSettings = NonlinearSettings & { mode: 'linear' | 'nonlinear' };

export default function BrowserMechanics({
  motif,
  options,
  projectPanel,
  onPrepareFEM,
  onClose,
}: {
  motif: Motif;
  options: MotifOptions;
  projectPanel?: ProjectWeightPanel;
  onPrepareFEM?: () => void;
  onClose: () => void;
}) {
  const backLabel = projectPanel ? 'Retour à la mécanique' : 'Retour à la bibliothèque';
  const initial: SimulationSettings = {
    thickness: options.thickness_mm,
    density: options.density_kg_m3,
    inclination: projectPanel ? 90 : 0,
    support: projectPanel ? 'simply_supported_perimeter' : 'clamped_bottom',
    mode: projectPanel ? 'linear' : 'nonlinear',
    yieldMPa: 355,
    hardeningMPa: 1000,
    imperfectionMm: Math.min(10, motif.panelHeightMm / 1000),
  };
  const [draft, setDraft] = useState(initial),
    [applied, setApplied] = useState(initial);
  const [model, setModel] = useState<WeightModel | null>(null),
    [error, setError] = useState('');
  const [panel, setPanel] = useState(projectPanel ? projectPanel.index - 1 : 0),
    [retry, setRetry] = useState(0),
    [light, setLight] = useState(false);
  const [amplification, setAmplification] = useState(1),
    [field, setField] = useState('metal'),
    [showShape, setShowShape] = useState(false),
    [revision, setRevision] = useState(0);
  const [cycle, setCycle] = useState<{ key: string; value: NonlinearResult } | null>(null);
  const [compute, setCompute] = useState({ key: '', busy: false, message: '', error: '' });
  const [phase, setPhase] = useState<'loaded' | 'unloaded'>('loaded');
  const calculation = useRef<AbortController | null>(null);
  const calculationKey = JSON.stringify([motif.id, panel, applied, revision]);
  useEffect(() => {
    const controller = new AbortController();
    setModel(null);
    setError('');
    loadWeightModel(motif, controller.signal)
      .then((value) => {
        if (controller.signal.aborted) return;
        if (projectPanel && !matchesProjectPanel(value, projectPanel)) {
          setError(
            'La géométrie analysée diffère de la base catalogue. Revenez en Mécanique pour calculer ce panneau avec ses propres appuis.',
          );
          return;
        }
        setModel(value);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError('Le modèle n’a pas pu être chargé. Réessayez.');
      });
    return () => controller.abort();
  }, [motif, retry, projectPanel]);
  useEffect(() => {
    setCycle(null);
    setPhase('loaded');
    if (!model || applied.mode !== 'nonlinear' || model.panels[panel]?.status !== 'available') return;
    const controller = new AbortController();
    calculation.current = controller;
    setCompute({ key: calculationKey, busy: true, error: '', message: 'Préparation du calcul non linéaire…' });
    runNonlinearWeight(
      model,
      panel,
      applied,
      (stage, load) => {
        if (!controller.signal.aborted)
          setCompute({
            key: calculationKey,
            busy: true,
            error: '',
            message: `${stage === 'loading' ? 'Mise en poids' : 'Retrait du poids'} · ${Math.round(load * 100)} %`,
          });
      },
      controller.signal,
    )
      .then((value) => {
        if (!controller.signal.aborted) {
          setCycle({ key: calculationKey, value });
          setCompute({ key: calculationKey, busy: false, error: '', message: '' });
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted)
          setCompute({
            key: calculationKey,
            busy: false,
            message: '',
            error: error instanceof Error ? error.message : 'Calcul non linéaire indisponible.',
          });
      });
    return () => controller.abort();
  }, [model, panel, applied, calculationKey]);
  const nonlinear = cycle?.key === calculationKey ? cycle.value : null;
  const currentCompute = compute.key === calculationKey ? compute : null;
  const busy = !!currentCompute?.busy;
  const linearScene = useMemo(
    () => (model ? calculateSelfWeight(model, panel, applied) : null),
    [model, panel, applied],
  );
  const scene =
    applied.mode === 'linear' || model?.panels[panel]?.status !== 'available'
      ? linearScene
      : nonlinear
        ? ((phase === 'unloaded' ? nonlinear.unloaded : (nonlinear.loaded ?? nonlinear.last)) ?? nonlinear.initial)
        : model
          ? {
              ...model.panels[panel].geometry,
              thickness_mm: applied.thickness,
              mass_kg: linearScene!.mass_kg,
              weight_N: linearScene!.weight_N,
            }
          : null;
  const p = model?.panels[panel],
    validation = draft.mode === 'nonlinear' ? nonlinearSettingsError(draft) : weightSettingsError(draft),
    pending = JSON.stringify(draft) !== JSON.stringify(applied);
  const maxNormal = scene?.displacements_mm?.reduce((m, u) => Math.max(m, Math.abs(u[2])), 0);
  const visible =
    showShape && p && scene
      ? (nonlinear?.initial ?? {
          ...p.geometry,
          thickness_mm: applied.thickness,
          mass_kg: scene.mass_kg,
          weight_N: scene.weight_N,
        })
      : scene;
  return (
    <div className="app study-preview browser-mechanics">
      <header className="topbar">
        <strong>Motifs · 3D et poids propre</strong>
        <button onClick={onClose}>{backLabel}</button>
      </header>
      <main className="study-preview-layout">
        <section className="study-preview-info" aria-label="Réglages du poids propre">
          <h1>{motif.title}</h1>
          <p>
            {fmt(motif.panelWidthMm)} × {fmt(motif.panelHeightMm)} mm · {motif.panels} panneau
            {motif.panels > 1 ? 'x' : ''}
          </p>
          {projectPanel && (
            <p>
              Panneau {projectPanel.index} · Aperçu sur la base catalogue. Les appuis et les propriétés de cet aperçu se
              règlent ici. Le calcul du projet reste accessible en Mécanique.
            </p>
          )}
          {projectPanel && onPrepareFEM && (error || (p && p.status !== 'available')) && (
            <button type="button" onClick={onPrepareFEM}>
              Préparer le calcul avec CalculiX
            </button>
          )}
          {!projectPanel && motif.panels > 1 && (
            <label className="field">
              Panneau{' '}
              <select aria-label="Panneau du motif" value={panel} onChange={(e) => setPanel(Number(e.target.value))}>
                {Array.from({ length: motif.panels }, (_, i) => (
                  <option key={i} value={i}>
                    Panneau {i + 1}
                  </option>
                ))}
              </select>
            </label>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!validation) {
                setApplied({ ...draft });
                setShowShape(false);
                setRevision((v) => v + 1);
              }
            }}
          >
            <label className="field">
              Modèle de calcul
              <select
                aria-label="Modèle de calcul"
                value={draft.mode}
                onChange={(e) => setDraft({ ...draft, mode: e.target.value as SimulationSettings['mode'] })}
              >
                <option value="nonlinear">Non linéaire · flambement et plasticité</option>
                <option value="linear">Élastique linéaire · comparaison</option>
              </select>
            </label>
            {draft.mode === 'nonlinear' && (
              <p className="helper">
                Approximation à un mode de flexion global. Le cycle augmente le poids jusqu’à 100 %, puis le retire pour
                mesurer la forme permanente.
              </p>
            )}
            <label className="field">
              Épaisseur (mm)
              <input
                aria-label="Épaisseur pour le poids propre"
                type="number"
                step="any"
                min="0.5"
                max="12"
                value={Number.isFinite(draft.thickness) ? draft.thickness : ''}
                onChange={(e) => setDraft({ ...draft, thickness: e.target.valueAsNumber })}
              />
            </label>
            <label className="field">
              Appuis
              <select
                aria-label="Appuis du poids propre"
                value={draft.support}
                onChange={(e) => setDraft({ ...draft, support: e.target.value as WeightSupport })}
              >
                {Object.entries(supportNames).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            {draft.support === 'simply_supported_perimeter' && (
              <p className="helper">
                Appui simple : pourtour maintenu hors du plan, poids dans le plan repris sur tout le bord inférieur.
              </p>
            )}
            <label className="field">
              Inclinaison (°)
              <input
                aria-label="Inclinaison du panneau"
                type="number"
                min="0"
                max="90"
                step="any"
                value={Number.isFinite(draft.inclination) ? draft.inclination : ''}
                onChange={(e) => setDraft({ ...draft, inclination: e.target.valueAsNumber })}
              />
            </label>
            <div className="weight-view-controls">
              <button type="button" onClick={() => setDraft({ ...draft, inclination: 0 })}>
                Verticale · 0°
              </button>
              <button type="button" onClick={() => setDraft({ ...draft, inclination: 90 })}>
                Couchée · 90°
              </button>
            </div>
            <p className="helper">
              À la verticale, le poids comprime le panneau dans son plan. Couchée, la tôle fléchit sous son poids.
            </p>
            <details>
              <summary>Matière</summary>
              <label className="field">
                Masse volumique (kg/m³)
                <input
                  type="number"
                  min="1000"
                  max="12000"
                  step="any"
                  value={Number.isFinite(draft.density) ? draft.density : ''}
                  onChange={(e) => setDraft({ ...draft, density: e.target.valueAsNumber })}
                />
              </label>
              <p>Acier : E = 210 000 MPa, ν = 0,3.</p>
            </details>
            {draft.mode === 'nonlinear' && (
              <fieldset className="weight-material">
                <legend>Plasticité et défaut de planéité</legend>
                <label className="field">
                  Limite élastique (MPa)
                  <input
                    aria-label="Limite élastique"
                    type="number"
                    min="50"
                    max="1200"
                    step="any"
                    value={Number.isFinite(draft.yieldMPa) ? draft.yieldMPa : ''}
                    onChange={(e) => setDraft({ ...draft, yieldMPa: e.target.valueAsNumber })}
                  />
                </label>
                <label className="field">
                  Écrouissage H (MPa)
                  <input
                    aria-label="Écrouissage plastique"
                    type="number"
                    min="0"
                    max="21000"
                    step="any"
                    value={Number.isFinite(draft.hardeningMPa) ? draft.hardeningMPa : ''}
                    onChange={(e) => setDraft({ ...draft, hardeningMPa: e.target.valueAsNumber })}
                  />
                </label>
                <label className="field">
                  Défaut initial hors du plan (mm)
                  <input
                    aria-label="Défaut initial"
                    type="number"
                    min="-10"
                    max="10"
                    step="any"
                    value={Number.isFinite(draft.imperfectionMm) ? draft.imperfectionMm : ''}
                    onChange={(e) => setDraft({ ...draft, imperfectionMm: e.target.valueAsNumber })}
                  />
                </label>
                <p className="helper">
                  Hypothèses modifiables : limite 355 MPa, H = 1 000 MPa et défaut hauteur / 1 000 par défaut. À adapter
                  à la nuance et aux mesures. Le signe du défaut choisit son côté.
                </p>
              </fieldset>
            )}
            {validation && <p role="alert">{validation}</p>}
            <button type="submit" className="primary full" disabled={!!validation || !model}>
              {p?.status === 'available' ? 'Recalculer le poids propre' : 'Mettre à jour la 3D'}
            </button>
          </form>
          {busy && (
            <div role="status" className="view3d-warning">
              {currentCompute?.message}
              <button
                onClick={() => {
                  calculation.current?.abort();
                  setCompute({
                    key: calculationKey,
                    busy: false,
                    message: '',
                    error: 'Calcul annulé. Cliquez sur Recalculer pour relancer.',
                  });
                }}
              >
                Annuler le calcul
              </button>
            </div>
          )}
          {currentCompute?.error && <p role="alert">{currentCompute.error}</p>}
          {nonlinear && (
            <div className="weight-nonlinear-result" data-nonlinear-status={nonlinear.status}>
              <strong>
                {nonlinear.status === 'complete' ? 'Cycle poids propre → décharge terminé' : 'Calcul interrompu'}
              </strong>
              {nonlinear.message && <p role="alert">{nonlinear.message}</p>}
              {nonlinear.status === 'limit' && (
                <p>
                  Dernier palier convergé : {fmt(nonlinear.reachedLoad * 100)} % du poids.
                  {nonlinear.loaded
                    ? ' La vue sous charge a atteint 100 % ; la décharge reste incomplète.'
                    : ' La forme affichée correspond à ce palier partiel.'}
                </p>
              )}
              <dl className="study-preview-values">
                <dt>Seuil du mode global</dt>
                <dd data-buckling-factor>
                  {nonlinear.bucklingFactor === null
                    ? 'Pas de seuil dans ce mode'
                    : `${fmt(nonlinear.bucklingFactor)} × poids propre`}
                </dd>
                <dt>Volume ayant plastifié</dt>
                <dd>{fmt(nonlinear.plasticVolumeFraction * 100)} %</dd>
                <dt>Déplacement permanent</dt>
                <dd data-permanent-displacement>
                  {nonlinear.residualMm === null ? 'Non déterminé' : `${fmt(nonlinear.residualMm)} mm`}
                </dd>
              </dl>
              <p className="helper">
                Le seuil global est une borne supérieure du modèle élastique idéal. Un flambement local peut survenir
                plus tôt ; une valeur supérieure à 1 ne garantit pas la stabilité.
              </p>
              {nonlinear.status === 'complete' && (
                <p className="helper">
                  Déformation mesurée après retrait fictif de la gravité, appuis conservés. Le défaut initial est exclu
                  de cette mesure.
                </p>
              )}
              {nonlinear.status === 'complete' &&
                nonlinear.maxPlasticStrain === 0 &&
                (nonlinear.residualMm ?? 0) > 1e-5 && (
                  <p className="view3d-warning">
                    Forme résiduelle sans plastification : le modèle a rejoint un autre équilibre élastique. Ce n’est
                    pas un pli plastique.
                  </p>
                )}
              {nonlinear.history.length > 1 &&
                (() => {
                  const maximum = nonlinear.history.reduce((m, p) => Math.max(m, p.displacementMm), 1e-6);
                  const point = (p: { displacementMm: number; load: number }) =>
                    `${30 + (230 * p.displacementMm) / maximum},${125 - 100 * p.load}`;
                  const loading = nonlinear.history.filter((p) => p.stage === 'loading');
                  const unloading = nonlinear.history.filter((p) => p.stage === 'unloading');
                  const peak = loading.at(-1);
                  const unloadingPoints = unloading.length ? [...(peak ? [peak] : []), ...unloading] : [];
                  return (
                    <figure className="weight-cycle">
                      <svg
                        className="weight-cycle-chart"
                        viewBox="0 0 290 155"
                        role="img"
                        aria-label="Cycle charge-décharge : déplacement maximal selon la fraction du poids"
                      >
                        <path d="M30 25V125H270" fill="none" stroke="currentColor" strokeOpacity="0.4" />
                        <text x="0" y="29">
                          100%
                        </text>
                        <text x="8" y="129">
                          0%
                        </text>
                        <polyline
                          points={`30,125 ${loading.map(point).join(' ')}`}
                          fill="none"
                          stroke="var(--corten)"
                          strokeWidth="2"
                        />
                        {unloadingPoints.length > 1 && (
                          <polyline
                            points={unloadingPoints.map(point).join(' ')}
                            fill="none"
                            stroke="currentColor"
                            strokeDasharray="5 3"
                            strokeWidth="2"
                          />
                        )}
                        <text x="30" y="145">
                          0
                        </text>
                        <text x="260" y="145" textAnchor="end">
                          {fmt(maximum)} mm
                        </text>
                      </svg>
                      <figcaption className="helper">
                        Le trait plein indique la mise en charge, les tirets la décharge.
                      </figcaption>
                    </figure>
                  );
                })()}
            </div>
          )}
          {pending && (
            <p role="status" className="view3d-warning">
              Réglages modifiés : cliquez sur Recalculer. La vue conserve le dernier résultat.
            </p>
          )}
          {scene && (
            <>
              <p role="status" data-weight-revision={revision}>
                {scene.kind === 'result'
                  ? applied.mode === 'nonlinear'
                    ? phase === 'unloaded'
                      ? 'Après décharge'
                      : nonlinear?.loaded
                        ? 'Sous poids propre · modèle réduit'
                        : 'Dernier palier partiel'
                    : 'Résultat linéaire'
                  : 'Géométrie 3D'}{' '}
                · {fmt(applied.thickness)} mm · {fmt(applied.inclination)}°
              </p>
              <dl className="study-preview-values">
                <dt>Masse du panneau</dt>
                <dd>{fmt(scene.mass_kg)} kg</dd>
                <dt>Poids appliqué</dt>
                <dd>{fmt(scene.weight_N)} N</dd>
                <dt>Déplacement maximal</dt>
                <dd data-weight-displacement>{fmt(scene.max_displacement_mm)} mm</dd>
                <dt>Flèche hors du plan</dt>
                <dd>{fmt(maxNormal)} mm</dd>
              </dl>
              {scene.kind === 'result' && (
                <>
                  <label className="field">
                    Amplification visuelle
                    <input
                      aria-label="Amplification du poids propre"
                      type="number"
                      min="0"
                      max="1000"
                      value={amplification}
                      onChange={(e) => setAmplification(Math.min(1000, Math.max(0, Number(e.target.value) || 0)))}
                    />
                  </label>
                  <div className="weight-view-controls">
                    <button onClick={() => setAmplification(1)}>Échelle réelle ×1</button>
                    <button
                      onClick={() =>
                        setAmplification(
                          Math.min(
                            1000,
                            Math.max(1, Math.round((0.1 * motif.panelHeightMm) / (scene.max_displacement_mm || 1))),
                          ),
                        )
                      }
                    >
                      Amplifier
                    </button>
                  </div>
                  <p className="helper">L’amplification change l’affichage, pas le résultat calculé.</p>
                  {applied.mode === 'linear' && (maxNormal ?? 0) > 0.2 * applied.thickness && (
                    <p role="alert" className="view3d-warning">
                      Flèche importante : la réponse linéaire dépasse l’hypothèse indicative de petits déplacements.
                    </p>
                  )}
                </>
              )}
            </>
          )}
          {p && p.status !== 'available' && <p role="alert">{p.reason ?? 'Calcul de ce motif indisponible.'}</p>}
          <details>
            <summary>Modèle et précision</summary>
            <p>
              Recalcul paramétrique du modèle Code_Aster DKT : poids réel = masse × 9,80665 m/s². Aucune pression
              ajoutée.
            </p>
            <p>
              Mode linéaire : recombinaison des champs Code_Aster. Mode non linéaire : un mode de flexion DKT, deux
              champs dans le plan, déformations de von Kármán et plasticité J2 à écrouissage isotrope, intégrée dans
              l’épaisseur. Calcul incrémental dans le navigateur.
            </p>
            <p>
              Modèle réduit expérimental : flambement global et déformation résiduelle estimés, sans qualification de
              fabrication. Flambements locaux, contact, rupture, fatigue et fixations exclus. Arrêt si les rotations
              deviennent trop grandes ou si l’équilibre stable n’est pas trouvé.
            </p>
            <p>
              Le panneau reste dans son repère ; la flèche blanche indique la gravité. La forme initiale inclut le
              défaut renseigné. L’amplification porte uniquement sur le déplacement calculé.
            </p>
            {p?.mesh_quality && (
              <p>
                Maillage : {fmt(p.triangles?.length)} triangles. Convergence à examiner pour une décision de
                fabrication.
              </p>
            )}
          </details>
        </section>
        <div className="weight-scene">
          <div className="weight-view-controls">
            <button
              disabled={p?.status !== 'available' || (applied.mode === 'nonlinear' && !nonlinear)}
              aria-pressed={!showShape && phase === 'loaded'}
              onClick={() => {
                setShowShape(false);
                setPhase('loaded');
              }}
            >
              Déformation sous poids propre
            </button>
            {applied.mode === 'nonlinear' && (
              <button
                disabled={!nonlinear?.unloaded}
                aria-pressed={!showShape && phase === 'unloaded'}
                onClick={() => {
                  setShowShape(false);
                  setPhase('unloaded');
                }}
              >
                Après décharge · permanente
              </button>
            )}
            <button aria-pressed={showShape} onClick={() => setShowShape(true)}>
              Forme {applied.mode === 'nonlinear' ? 'initiale' : 'd’origine'}
            </button>
            <button aria-pressed={light} onClick={() => setLight((v) => !v)}>
              {light ? 'Rendu WebGL' : 'Vue légère sans WebGL'}
            </button>
          </div>
          {error ? (
            <p role="alert">
              {error} <button onClick={() => setRetry((v) => v + 1)}>Réessayer</button>
            </p>
          ) : !visible ? (
            <p role="status">Chargement du motif 3D…</p>
          ) : (
            <div className="study-preview-scene">
              <View3DBoundary onExit={onClose} exitLabel={backLabel}>
                <Suspense fallback={<p>Préparation de la vue 3D…</p>}>
                  {light ? (
                    <SoftwarePlate3D data={visible} amplification={showShape ? 0 : amplification} />
                  ) : (
                    <Plate3D
                      data={visible}
                      unsaved={false}
                      showContextWarning={false}
                      initialView="iso"
                      amplification={showShape ? 0 : amplification}
                      onAmplification={setAmplification}
                      fieldValue={field}
                      onField={setField}
                      onWebglUnavailable={() => setLight(true)}
                    />
                  )}
                </Suspense>
              </View3DBoundary>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
