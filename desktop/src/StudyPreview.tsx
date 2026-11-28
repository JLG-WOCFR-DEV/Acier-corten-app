import { errorMessage } from './actionableError';
import {
  loadStudyPreview,
  loadTrellisView,
  loadWeightView,
  type StudyName,
  type WeightMotif,
} from './services/demoResources';
import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import './studyPreview.css';
import View3DBoundary from './View3DBoundary';
const Plate3D = lazy(() => import('./Plate3D'));
const fmt = (n: number) => new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 5 }).format(n);
export default function StudyPreview({ name, onClose }: { name: StudyName; onClose: () => void }) {
  const closeButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    closeButton.current?.focus({ preventScroll: true });
  }, []);
  const reinforcement = name === 'bambou-renforce';
  const paired = reinforcement || name === 'poids-bambou-ramures';
  const second = reinforcement ? 'bambou-renforce' : 'ramures';
  const secondLabel = reinforcement ? 'Bambou renforcé' : 'Ramures';
  const title = reinforcement
    ? 'Bambou renforcé'
    : paired
      ? 'Bambou et ramures'
      : name === 'treillis'
        ? 'Treillis'
        : 'Ramures';
  const weight = paired || name === 'treillis';
  const [motif, setMotif] = useState<WeightMotif>(reinforcement ? second : 'bambou');
  const [amplification, setAmplification] = useState(paired ? 100 : 1);
  const [data, setData] = useState<any>(null),
    [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    const study = paired
      ? Promise.all([loadWeightView('bambou', controller.signal), loadWeightView(second, controller.signal)]).then(
          ([bambou, variant]) => ({ bambou, [second]: variant }),
        )
      : name === 'treillis'
        ? loadTrellisView(controller.signal).then((scene) => ({ scene }))
        : loadStudyPreview(controller.signal);
    study.then(setData).catch((e) => {
      if (!controller.signal.aborted) setError(errorMessage(e));
    });
    return () => controller.abort();
  }, [name, paired, second]);
  const scene = paired ? data?.[motif] : data?.scene;
  const commonMaximum =
    paired && data
      ? Math.ceil(
          100 * Math.max(Math.abs(data.bambou.peak_normal.signed_mm), Math.abs(data[second].peak_normal.signed_mm)),
        ) / 100
      : undefined;
  return (
    <div className="app study-preview">
      <header className="topbar">
        <strong>{title} · étude conservée en lecture seule</strong>
        <button ref={closeButton} onClick={onClose}>
          Retour à l’atelier
        </button>
      </header>
      <main className="study-preview-layout">
        {error ? (
          <p role="alert">{error}</p>
        ) : !data ? (
          <p role="status">Chargement de l’étude 3D…</p>
        ) : (
          <>
            <section className="study-preview-info" aria-label="Résultats et hypothèses de l’étude" tabIndex={0}>
              {paired ? (
                <>
                  <h1>{title}</h1>
                  <p>
                    400 × 400 × 3 mm. Plaques à plat sur quatre appuis périphériques continus, sous leur seul poids.
                  </p>
                  <div role="group" aria-label="Motif affiché">
                    {(['bambou', second] as const).map((key) => (
                      <button key={key} aria-pressed={motif === key} onClick={() => setMotif(key)}>
                        {key === 'bambou' ? 'Bambou initial' : secondLabel}
                      </button>
                    ))}
                  </div>
                  {reinforcement && (
                    <p>
                      Une courte nervure relie le feuillage inférieur droit à la grappe située au-dessus. En mode Debug
                      mécanique, choisissez la flèche ou les contraintes de von Mises. « Appuis et charges » superpose
                      les forces appliquées au champ affiché.
                    </p>
                  )}
                  <h2>Descente maximale</h2>
                  <dl className="study-preview-values">
                    <dt>Bambou</dt>
                    <dd>{fmt(Math.abs(data.bambou.peak_normal.signed_mm))} mm</dd>
                    <dt>{secondLabel}</dt>
                    <dd>{fmt(Math.abs(data[second].peak_normal.signed_mm))} mm</dd>
                  </dl>
                  <p>
                    En debug, le point rose situe le maximum du motif affiché, à X ={' '}
                    {fmt(scene.peak_normal.position_mm[0])} mm et Y = {fmt(scene.peak_normal.position_mm[1])} mm.
                    L’origine se trouve en bas à gauche du panneau vu de face.
                  </p>
                  <p>
                    La carte de flèche utilise les mêmes couleurs pour les deux motifs. L’amplification choisie est
                    conservée en changeant de motif.
                  </p>
                  <p>
                    CalculiX, coques élastiques linéaires. Appuis bilatéraux idéaux. Le voile de découpe et les
                    fixations réelles restent à mesurer.
                  </p>
                </>
              ) : name === 'treillis' ? (
                <>
                  <h1>Treillis</h1>
                  <p className="study-preview-dimensions">
                    {fmt(data.scene.width_mm)} × {fmt(data.scene.height_mm)} × {fmt(data.scene.thickness_mm)} mm
                  </p>
                  <h2>Flexion sous le poids propre</h2>
                  <p>
                    La plaque repose à plat sur ses quatre côtés. Les appuis bleus bloquent le déplacement normal dans
                    les deux sens. La flèche noire représente les {fmt(data.scene.weight_N)} N de gravité appliqués à
                    tout le métal.
                  </p>
                  <p>
                    Le point rose situe la descente maximale, {fmt(Math.abs(data.scene.peak_normal.signed_mm))} mm.
                    Utilisez « Amplifier pour examiner » pour voir la courbure.
                  </p>
                  <h2>Portée du résultat</h2>
                  <p>
                    CalculiX, coque élastique linéaire. Entre les maillages de 6 et 3 mm, la flèche maximale varie de
                    0,19 %. L’essai sur pièce et la mesure du voile de découpe restent à réaliser.
                  </p>
                </>
              ) : (
                <>
                  <h1>Ramures</h1>
                  <p className="study-preview-dimensions">
                    {fmt(data.case.width_mm)} × {fmt(data.case.height_mm)} mm
                    <br />
                    Épaisseur {fmt(data.case.thickness_mm)} mm
                  </p>
                  <dl className="study-preview-values">
                    <dt>Masse du métal</dt>
                    <dd>{fmt(data.scene.mass_kg)} kg</dd>
                    <dt>Poids de référence</dt>
                    <dd>{fmt(data.scene.weight_N)} N</dd>
                    <dt>Déplacement maximal</dt>
                    <dd>{fmt(data.scene.max_displacement_mm)} mm</dd>
                    <dt>Contrainte extraite maximale</dt>
                    <dd>{fmt(data.scene.stress.max_MPa)} MPa</dd>
                  </dl>
                  <p>{data.scope}</p>
                  <h2>Conditions du calcul</h2>
                  <p>
                    {data.case.support === 'clamped_perimeter' ? 'Pourtour encastré idéal' : data.case.support}.
                    Pression {fmt(data.case.loads.pressure_MPa * 1e6)} Pa sur le métal restant. Gravité [
                    {data.case.loads.gravity_m_s2.map(fmt).join(' ; ')}] m/s².
                  </p>
                  <p>
                    Convergence du déplacement vérifiée sur {data.scene.study_level} maillages ; contraintes et montage
                    réel non qualifiés. Aucun pli permanent calculé.
                  </p>
                  <details>
                    <summary>Provenance et convergence</summary>
                    <p>
                      Écart final du champ : {fmt(100 * data.convergence.at(-1).field_relative_change)} %. Grille de{' '}
                      {data.sample_count} positions, couverture limitée des ramifications fines.
                    </p>
                    <p>Empreinte de l’étude : {data.study_sha256}</p>
                    <p>Empreinte du dessin calculé : {data.case.source_sha256}</p>
                  </details>
                </>
              )}
            </section>
            <div className="study-preview-scene">
              <View3DBoundary onExit={onClose} exitLabel="Retour à l’atelier">
                <Suspense fallback={<p role="status">Chargement du rendu 3D…</p>}>
                  <Plate3D
                    startTextured={reinforcement}
                    materialGrade={weight ? 'S355J2WP' : undefined}
                    colorMaximum={
                      reinforcement ? Math.max(data.bambou.stress.max_MPa, data[second].stress.max_MPa) : undefined
                    }
                    deflectionMaximum={commonMaximum}
                    amplification={weight ? amplification : undefined}
                    onAmplification={weight ? setAmplification : undefined}
                    initialField={reinforcement ? 'stress' : weight ? 'deflection' : 'stress'}
                    initialView={reinforcement ? 'iso' : weight ? 'flat' : undefined}
                    data={scene}
                    unsaved={false}
                    showContextWarning={false}
                    onExit={onClose}
                  />
                </Suspense>
              </View3DBoundary>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
