import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import type { Data } from '../workbench/types';
import type { ModalSurfaceData } from '../services/contracts/mechanics';
import './stability.css';
import View3DBoundary from '../View3DBoundary';
const ModalSurface3D = lazy(() => import('./ModalSurface3D'));

export function compressiveWeight(mechanics: Data | undefined) {
  const load = mechanics?.loads;
  const g = load?.gravity_m_s2;
  return (
    mechanics?.support === 'clamped_bottom' &&
    load?.pressure_MPa === 0 &&
    load.application !== 'repeated' &&
    g?.[0] === 0 &&
    g[1] === -9.80665 &&
    g[2] === 0
  );
}
export function eligibleStabilityRun(run: Data | null | undefined) {
  return (
    run?.current &&
    run.data?.execution_status === 'completed' &&
    run.data.numerical_status === 'satisfactory' &&
    compressiveWeight(run.data.case)
  );
}
const fmt = new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 5 });
function ModeDialog({ surface, close }: { surface: ModalSurfaceData; close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [mode, setMode] = useState(0);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog ref={ref} aria-labelledby="modal-study-title" onCancel={close} className="stability-dialog">
      <h2 id="modal-study-title">Modes de flambement</h2>
      <p>
        Panneau {surface.panel} · {surface.revision_id} · {surface.run_id}
      </p>
      <p>Chaque facteur multiplie le poids propre appliqué. Choisissez un mode pour voir la forme associée.</p>
      <fieldset>
        <legend>Facteur critique par mode</legend>
        {surface.factors.map((factor, i) => (
          <label key={i}>
            <input type="radio" name="buckling-mode" checked={mode === i} onChange={() => setMode(i)} /> Mode {i + 1} ·
            × {fmt.format(factor)}
          </label>
        ))}
      </fieldset>
      {surface.levels && (
        <>
          <p>
            <strong>
              {surface.convergence === 'converged'
                ? 'Convergence numérique observée'
                : 'Convergence numérique non démontrée'}
            </strong>{' '}
            pour les trois premiers modes au dernier raffinement. La vue 3D utilise le maillage le plus fin.
          </p>
          <table>
            <caption>Mode {mode + 1} par maillage</caption>
            <thead>
              <tr>
                {['Pas global / local (mm)', 'Triangles', 'Facteur', 'Écart', 'MAC hors plan'].map((h) => (
                  <th key={h} scope="col">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {surface.levels.map((row) => {
                const diff = row.comparisons?.[mode];
                return (
                  <tr key={row.size_mm}>
                    <th scope="row">
                      {fmt.format(row.size_mm)}
                      {row.local_size_mm && ' / ' + fmt.format(row.local_size_mm)}
                    </th>
                    <td>{row.triangles}</td>
                    <td>{fmt.format(row.factors[mode])}</td>
                    <td>{diff ? fmt.format(100 * diff.change) + ' %' : '—'}</td>
                    <td>{diff?.mac != null ? fmt.format(diff.mac) : diff ? 'Indéterminé' : '—'}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p>
            Entre les deux derniers maillages, chaque facteur doit varier de{' '}
            {fmt.format(surface.factor_tolerance! * 100)} % au plus. Les formes de même rang doivent se correspondre
            sans ambiguïté, avec un coefficient de corrélation modale (MAC) d’au moins{' '}
            {fmt.format(surface.minimum_mac!)}.
          </p>
        </>
      )}
      <View3DBoundary>
        <Suspense fallback={<p role="status">Chargement de la vue 3D…</p>}>
          <ModalSurface3D mode={mode} surface={surface} />
        </Suspense>
      </View3DBoundary>
      <p>
        Composante hors plan normalisée de −1 (bleu) à +1 (orange). Le relief est amplifié pour la lecture. Faites
        glisser la plaque pour la tourner.
      </p>
      <p>
        Étude linéaire expérimentale.{' '}
        {surface.convergence === 'single_mesh' &&
          'Un seul maillage. Pour comparer plusieurs maillages, activez « Étude de convergence » dans Mécanique et relancez le calcul statique.'}{' '}
        L’amplitude et le signe de chaque mode sont conventionnels. La flèche réelle, la résistance ultime et les
        imperfections de fabrication restent à vérifier.
      </p>
      <button type="button" onClick={close}>
        Fermer
      </button>
    </dialog>
  );
}
export function StabilityResults({
  path,
  panel,
  run,
  perform,
  showResults,
  onResult,
  busy,
}: {
  path: string;
  panel: number;
  run: Data | null | undefined;
  perform: (request: Data) => Promise<Data | undefined>;
  showResults: () => void;
  onResult?: (result: Data) => void;
  busy: boolean;
}) {
  const [surface, setSurface] = useState<ModalSurfaceData | null>(null);
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('');
  const active = useRef(false);
  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
    };
  }, []);
  async function start() {
    if (!eligibleStabilityRun(run) || !run || busy) return;
    if (surface) {
      setOpen(true);
      return;
    }
    setReason('');
    const response = await perform({ operation: 'stability_modes', path, panel, run_id: run.id });
    if (!active.current) return;
    if (response?.status === 'unavailable') setReason(response.reason);
    if (
      response?.status === 'completed' &&
      response.run_id === run.id &&
      response.revision_id === run.revision &&
      response.panel === panel
    ) {
      showResults();
      setSurface(response as ModalSurfaceData);
      onResult?.(response);
      setOpen(true);
    }
  }
  return (
    <section>
      <h3>Étude de stabilité</h3>
      <button type="button" disabled={busy || !eligibleStabilityRun(run)} onClick={start}>
        {surface ? 'Revoir les modes de flambement' : 'Calculer les modes de flambement'}
      </button>
      {!eligibleStabilityRun(run) && (
        <p className="helper">
          Lancez un calcul statique avec le préréglage « Plaque dressée ». Un résultat actuel et numériquement
          satisfaisant est requis.
        </p>
      )}
      {reason && <p role="status">{reason}</p>}
      {open && surface && <ModeDialog surface={surface} close={() => setOpen(false)} />}
    </section>
  );
}
