import { errorMessage } from './actionableError';
import { loadStudyPreview } from './services/demoResources';
import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import './studyPreview.css';
import View3DBoundary from './View3DBoundary';
const Plate3D = lazy(() => import('./Plate3D'));
const fmt = (n: number) => new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 5 }).format(n);
export default function StudyPreview({ onClose }: { onClose: () => void }) {
  const closeButton = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    closeButton.current?.focus({ preventScroll: true });
  }, []);
  const [data, setData] = useState<any>(null),
    [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    loadStudyPreview(controller.signal)
      .then(setData)
      .catch((e) => {
        if (!controller.signal.aborted) setError(errorMessage(e));
      });
    return () => controller.abort();
  }, []);
  return (
    <div className="app study-preview">
      <header className="topbar">
        <strong>Ramures · étude conservée en lecture seule</strong>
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
                {data.case.support === 'clamped_perimeter' ? 'Pourtour encastré idéal' : data.case.support}. Pression{' '}
                {fmt(data.case.loads.pressure_MPa * 1e6)} Pa sur le métal restant. Gravité [
                {data.case.loads.gravity_m_s2.map(fmt).join(' ; ')}] m/s².
              </p>
              <p>
                Convergence du déplacement vérifiée sur {data.scene.study_level} maillages ; contraintes et montage réel
                non qualifiés. Aucun pli permanent calculé.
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
            </section>
            <div className="study-preview-scene">
              <View3DBoundary onExit={onClose} exitLabel="Retour à l’atelier">
                <Suspense fallback={<p role="status">Chargement du rendu 3D…</p>}>
                  <Plate3D data={data.scene} unsaved={false} showContextWarning={false} onExit={onClose} />
                </Suspense>
              </View3DBoundary>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
