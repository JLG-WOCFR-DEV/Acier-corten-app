import { downloadText } from './services/browserFiles';
import { errorMessage } from './actionableError';
import { ActionIcon } from './ActionIcon';
import { useEffect, useMemo, useRef, useState } from 'react';
import type { MaterialCurve } from './materialCurve';
import SectionCouponPreview from './SectionCouponPreview';
import SectionUnloadComparison from './SectionUnloadComparison';
import { sectionUnloadComparison } from './sectionComparison';
import {
  defaultSection,
  sectionResponse,
  sectionUnloadPath,
  sectionUnloadState,
  sectionScope,
  type SectionSpec,
} from './sectionBending';
const fmt = (v: number) =>
  new Intl.NumberFormat('fr-FR', {
    maximumSignificantDigits: 5,
    notation: v !== 0 && (Math.abs(v) < 0.0001 || Math.abs(v) >= 1e6) ? 'scientific' : 'standard',
  }).format(v);
export default function SectionBendingBench({
  curve,
  panelThicknessMm,
  repeat,
}: {
  curve: MaterialCurve;
  panelThicknessMm: number;
  repeat: boolean;
}) {
  const [downloadError, setDownloadError] = useState('');
  const [spec, setSpec] = useState(() => defaultSection(curve, panelThicknessMm));
  const [unloadProgress, setUnloadProgress] = useState(1);
  const [remembered, setRemembered] = useState<{
    curve: MaterialCurve;
    spec: SectionSpec;
    panelThicknessMm: number;
    fraction: number;
  } | null>(null);
  const source = useRef({ curve, panelThicknessMm });
  useEffect(() => {
    if (source.current.curve === curve && source.current.panelThicknessMm === panelThicknessMm) return;
    source.current = { curve, panelThicknessMm };
    setSpec(defaultSection(curve, panelThicknessMm));
    setRemembered(null);
  }, [curve, panelThicknessMm]);
  useEffect(() => {
    setUnloadProgress(1);
  }, [curve, spec]);
  const calculation = useMemo(() => {
    try {
      return { result: sectionResponse(curve, spec), path: sectionUnloadPath(curve, spec), error: '' };
    } catch (e) {
      return { result: null, path: null, error: e instanceof Error ? e.message : 'Calcul du banc indisponible.' };
    }
  }, [curve, spec]);
  const r = calculation.result;
  const current = useMemo(() => {
    try {
      return {
        state: r ? sectionUnloadState(curve, spec, unloadProgress * r.unloading.maximumElasticUnloadFraction) : null,
        error: '',
      };
    } catch (e) {
      return { state: null, error: e instanceof Error ? e.message : 'État de décharge indisponible.' };
    }
  }, [curve, spec, r, unloadProgress]);
  const selected = current.state,
    stressScale = r
      ? Math.max(r.peakSurfaceStressMPa, ...(selected?.profile.map((p) => Math.abs(p.stressMPa)) ?? []), 1)
      : 1;
  // Identity guards suppress stale comparisons immediately, before effect cleanup.
  const reference =
    remembered?.curve === curve && remembered.spec === spec && remembered.panelThicknessMm === panelThicknessMm
      ? remembered
      : null;
  const comparison = useMemo(() => {
    try {
      return {
        result:
          reference && selected
            ? sectionUnloadComparison(curve, spec, reference.fraction, selected.unloadFraction)
            : null,
        error: '',
      };
    } catch (e) {
      return { result: null, error: e instanceof Error ? e.message : 'Comparaison indisponible.' };
    }
  }, [curve, spec, reference, selected]);
  const x = (s: number) => 300 + (s / stressScale) * 200,
    y = (z: number) => 40 + ((spec.thicknessMm / 2 - z) / spec.thicknessMm) * 180;
  const number = (key: keyof SectionSpec, label: string, unit: string) => (
    <label>
      {label} ({unit})
      <input
        aria-label={label}
        type="number"
        step="any"
        value={Number.isFinite(spec[key]) ? spec[key] : ''}
        onChange={(e) => setSpec((s) => ({ ...s, [key]: e.target.value === '' ? NaN : e.target.valueAsNumber }))}
      />
    </label>
  );
  async function download() {
    if (!r || !selected || comparison.error) return;
    try {
      const report = {
        schema_version: 3,
        kind: 'SectionBendingLabReport',
        units: { length: 'mm', moment: 'N.mm', stress: 'MPa', curvature: 'mm^-1', rotation: 'rad', strain: '1' },
        curve,
        result: r,
        unloadingPath: calculation.path,
        selectedUnloadState: selected,
        unloadComparison: comparison.result,
      };
      await downloadText(JSON.stringify(report, null, 2) + '\n', 'banc-section-flexion-experimental.json');
      setDownloadError('');
    } catch (error) {
      setDownloadError(errorMessage(error));
    }
  }
  return (
    <details className="section-bench">
      <summary>Banc mécanique expérimental · section pleine indépendante</summary>
      <p className="bend-scope">{sectionScope}</p>
      {downloadError && <p role="alert">{downloadError}</p>}
      <p>
        La courbe jointe est utilisée ici pour un coupon rectangulaire. Les ajours, le pli prescrit et l’outillage du
        projet ne sont pas représentés. L’épaisseur initiale reprend celle du panneau ; largeur et longueur sont des
        dimensions de recette, pas un plan d’éprouvette recommandé.
      </p>
      <p>
        <strong>
          {curve.provenance === 'synthetic' ? 'Matière synthétique' : 'Source externe déclarée, non vérifiée'}
        </strong>{' '}
        · {curve.grade} · {curve.delivery_state} · {curve.source}
      </p>
      <p>
        Chaque réglage repart d’un état vierge. Approximation ε ≈ εp + σ/E, traction/compression symétriques et
        écrouissage isotrope supposés. Domaine du banc : déformation de surface ≤ 1 %, rotation ≤ 0,1 rad, longueur ≥ 10
        épaisseurs. Ces limites de modèle ne sont pas des limites atelier.
      </p>
      {repeat && (
        <p className="bench-cycle-note">
          Le mode pli-dépli-repli de l’aperçu ne lance pas un cycle mécanique dans ce banc. Un seul chargement monotone
          puis déchargement est calculé.
        </p>
      )}
      <div className="bench-fields">
        {number('thicknessMm', 'Épaisseur du coupon', 'mm')}
        {number('widthMm', 'Largeur du coupon', 'mm')}
        {number('lengthMm', 'Longueur de référence du coupon', 'mm')}
        {number('curvaturePerMm', 'Courbure imposée au coupon', 'mm⁻¹')}
      </div>
      <div className="bend-actions">
        <button type="button" onClick={() => setSpec(defaultSection(curve, panelThicknessMm))}>
          <ActionIcon name="reset" />
          Rétablir le coupon de départ
        </button>
        <button type="button" disabled={!r || !selected || !!comparison.error} onClick={download}>
          <ActionIcon name="download" />
          Exporter le rapport du banc
        </button>
      </div>
      {calculation.error ? (
        <p role="alert" className="bend-errors">
          {calculation.error} Aucun ancien résultat n’est affiché.
        </p>
      ) : (
        r && (
          <>
            <label>
              Parcourir la courbure du coupon
              <input
                aria-label="Parcourir la courbure du coupon"
                type="range"
                min={-r.limits.maxCurvaturePerMm}
                max={r.limits.maxCurvaturePerMm}
                step={r.limits.maxCurvaturePerMm / 500}
                value={spec.curvaturePerMm}
                onChange={(e) => setSpec((s) => ({ ...s, curvaturePerMm: Number(e.target.value) }))}
              />
            </label>
            <p className="bench-state" role="status">
              {r.yielded
                ? 'Plastification d’une partie de l’épaisseur dans ce modèle.'
                : 'Section dans le domaine élastique de ce modèle.'}{' '}
              Courbure de première plastification : {fmt(r.limits.yieldCurvaturePerMm)} mm⁻¹.
            </p>
            <dl className="bench-results">
              <div>
                <dt>Moment de section sous charge</dt>
                <dd>{fmt(r.momentNmm)} N·mm</dd>
              </div>
              <div>
                <dt>Rotation sous charge</dt>
                <dd>{fmt(r.loadedRotationRad)} rad</dd>
              </div>
              <div>
                <dt>Épaisseur plastifiée sous charge</dt>
                <dd>{fmt(r.surfacePlasticFraction * 100)} %</dd>
              </div>
              <div>
                <dt>Courbure résiduelle du coupon</dt>
                <dd>
                  {r.unloading.residualCurvaturePerMm === null
                    ? 'Non calculée'
                    : `${fmt(r.unloading.residualCurvaturePerMm)} mm⁻¹`}
                </dd>
              </div>
              <div>
                <dt>Rotation résiduelle du coupon</dt>
                <dd>
                  {r.unloading.residualRotationRad === null
                    ? 'Non calculée'
                    : `${fmt(r.unloading.residualRotationRad)} rad`}
                </dd>
              </div>
              <div>
                <dt>Moment résiduel d’équilibre</dt>
                <dd>
                  {r.unloading.residualMomentNmm === null
                    ? 'Non calculé'
                    : `${r.unloading.residualMomentNmm === 0 ? '0' : '≈ 0'} N·mm`}
                </dd>
              </div>
            </dl>
            {r.unloading.status === 'reverse_yield_not_modelled' && (
              <p role="alert" className="bend-errors">
                La décharge élastique candidate dépasse le seuil inverse supposé dans certaines fibres. Le banc refuse
                de prédire une courbure ou des contraintes résiduelles : un historique plastique adapté est nécessaire.
              </p>
            )}
            <section className="bench-unload" aria-labelledby="bench-unload-title">
              <h4 id="bench-unload-title">Parcourir la décharge du coupon</h4>
              <p>
                Le curseur retire progressivement le moment appliqué au même état sous charge. Les déformations
                plastiques acquises restent conservées. Revenir avec le curseur consulte ce parcours ; cela ne calcule
                pas un rechargement.
              </p>
              {r.unloading.maximumElasticUnloadFraction < 1 && (
                <p className="bench-cycle-note">
                  Parcours arrêté à {fmt(r.unloading.maximumElasticUnloadFraction * 100)} % du moment initial retiré :
                  seuil inverse atteint dans ce modèle. La décharge complète reste non calculée.
                </p>
              )}
              <label>
                Avancement du déchargement admis
                <input
                  aria-label="Avancement du déchargement admis"
                  type="range"
                  min="0"
                  max="1"
                  step="0.001"
                  value={unloadProgress}
                  aria-valuetext={
                    selected ? `${fmt(selected.unloadFraction * 100)} % du moment initial retiré` : undefined
                  }
                  onChange={(e) => setUnloadProgress(Number(e.target.value))}
                />
              </label>
              <div className="bend-actions">
                <button type="button" onClick={() => setUnloadProgress(0)}>
                  Sous charge
                </button>
                <button type="button" onClick={() => setUnloadProgress(1)}>
                  {r.unloading.maximumElasticUnloadFraction === 1
                    ? 'Décharge complète'
                    : 'Limite de décharge élastique'}
                </button>
              </div>
              {current.error && (
                <p role="alert" className="bend-errors">
                  {current.error}
                </p>
              )}
              {selected && (
                <>
                  <p className="bench-unload-state" role="status">
                    Moment initial retiré : {fmt(selected.unloadFraction * 100)} %.{' '}
                    {selected.completeUnloading
                      ? 'État libre après décharge complète.'
                      : selected.unloadFraction === 0
                        ? 'État sous charge initiale.'
                        : 'État intermédiaire : un moment extérieur reste appliqué.'}
                  </p>
                  <dl className="bench-results bench-current-results">
                    <div>
                      <dt>Moment encore appliqué</dt>
                      <dd>{fmt(selected.appliedMomentNmm)} N·mm</dd>
                    </div>
                    <div>
                      <dt>Courbure à cette étape</dt>
                      <dd>{fmt(selected.curvaturePerMm)} mm⁻¹</dd>
                    </div>
                    <div>
                      <dt>Rotation à cette étape</dt>
                      <dd>{fmt(selected.rotationRad)} rad</dd>
                    </div>
                    <div>
                      <dt>Déformation totale en surface</dt>
                      <dd>{fmt(selected.surfaceTotalStrain * 100)} %</dd>
                    </div>
                  </dl>
                </>
              )}
              <details className="bench-path-table">
                <summary>Voir les étapes numériques de la décharge</summary>
                <div className="curve-table">
                  <table>
                    <caption>Un parcours de décharge élastique ; aucune répétition de pliage</caption>
                    <thead>
                      <tr>
                        <th>Moment retiré (%)</th>
                        <th>Moment appliqué (N·mm)</th>
                        <th>Courbure (mm⁻¹)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {calculation.path?.states.map((s, i) => (
                        <tr key={i}>
                          <td>{fmt(s.unloadFraction * 100)}</td>
                          <td>{fmt(s.appliedMomentNmm)}</td>
                          <td>{fmt(s.curvaturePerMm)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            </section>
            <section className="bench-comparison" aria-labelledby="bench-comparison-title">
              <h4 id="bench-comparison-title">Comparer deux étapes de décharge</h4>
              <p>
                Mémorisez l’étape affichée, puis déplacez le curseur pour lire les écarts. Un changement de matière ou
                de réglage du coupon efface cette référence ; elle reste locale à cette ouverture du banc.
              </p>
              <div className="bend-actions">
                <button
                  type="button"
                  disabled={!selected}
                  onClick={() =>
                    selected && setRemembered({ curve, spec, panelThicknessMm, fraction: selected.unloadFraction })
                  }
                >
                  <ActionIcon name="pin" />
                  {reference ? 'Remplacer l’étape mémorisée' : 'Mémoriser cette étape'}
                </button>
                <button type="button" disabled={!reference} onClick={() => setRemembered(null)}>
                  <ActionIcon name="unpin" />
                  Effacer l’étape mémorisée
                </button>
              </div>
              {comparison.error && (
                <p role="alert" className="bend-errors">
                  {comparison.error} Aucun ancien écart n’est affiché.
                </p>
              )}
              {comparison.result ? (
                <SectionUnloadComparison comparison={comparison.result} />
              ) : (
                !comparison.error && <p className="bench-comparison-empty">Aucune étape mémorisée.</p>
              )}
            </section>
            {selected && (
              <SectionCouponPreview
                lengthMm={spec.lengthMm}
                loadedCurvaturePerMm={r.loadedCurvaturePerMm}
                currentCurvaturePerMm={selected.curvaturePerMm}
                completeUnloading={selected.completeUnloading}
              />
            )}
            <svg
              className="curve-chart bench-chart"
              viewBox="0 0 560 310"
              role="img"
              aria-label="Contraintes dans l’épaisseur du coupon : trait plein sous charge initiale, pointillés à l’étape de décharge sélectionnée."
            >
              <text x="100" y="24">
                Position dans l’épaisseur (mm)
              </text>
              {[-0.5, 0, 0.5].map((f) => (
                <g key={f}>
                  <line
                    className="curve-grid"
                    x1="100"
                    x2="500"
                    y1={y(f * spec.thicknessMm)}
                    y2={y(f * spec.thicknessMm)}
                  />
                  <text x="92" y={y(f * spec.thicknessMm) + 4} textAnchor="end">
                    {fmt(f * spec.thicknessMm)}
                  </text>
                </g>
              ))}
              <line className="curve-axis" x1="300" x2="300" y1="40" y2="220" />
              {[-1, 0, 1].map((f) => (
                <text key={f} x={x(f * stressScale)} y="260" textAnchor="middle">
                  {fmt(f * stressScale)}
                </text>
              ))}
              <text x="300" y="295" textAnchor="middle">
                Contrainte axiale du modèle (MPa)
              </text>
              <polyline
                className="curve-line"
                points={r.profile.map((p) => `${x(p.peakStressMPa)},${y(p.zMm)}`).join(' ')}
              />
              {selected && (
                <polyline
                  className={selected.completeUnloading ? 'bench-unloaded' : 'bench-current'}
                  points={selected.profile.map((p) => `${x(p.stressMPa)},${y(p.zMm)}`).join(' ')}
                />
              )}
            </svg>
            <p>
              Trait plein : sous charge initiale. Pointillés : étape sélectionnée sur le parcours de décharge. Une
              décharge partielle n’est pas un état résiduel libre. Après décharge complète, un moment nul n’implique pas
              l’absence de contraintes internes.
            </p>
          </>
        )
      )}
      <p>
        Ce résultat de section ne valide aucun pli de presse ni aucun panneau ajouré. Retour élastique atelier, capacité
        de repliage et fissuration : non évalués. Aucun résultat n’est transmis aux fichiers SVG/DXF ou au solveur du
        panneau.
      </p>
    </details>
  );
}
