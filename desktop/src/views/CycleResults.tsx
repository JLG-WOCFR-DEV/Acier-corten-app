import { useState } from 'react';
import type { CycleReportData } from '../services/contracts/mechanics';
import type { Data } from '../workbench/types';

const mm = new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 4 });

const small = new Intl.NumberFormat('fr-FR', { notation: 'scientific', maximumSignificantDigits: 3 });

function formatValue(value: number) {
  return (value !== 0 && Math.abs(value) < 0.0001 ? small : mm).format(value);
}

export function supportedCycle(mechanics: Data | undefined) {
  const g = mechanics?.loads?.gravity_m_s2;
  return (
    mechanics?.loads?.pressure_MPa === 0 &&
    mechanics.loads.application !== 'repeated' &&
    g?.[0] === 0 &&
    ((mechanics.support === 'clamped_bottom' && g[1] === -9.80665 && g[2] === 0) ||
      (mechanics.support === 'simply_supported_perimeter' && g[1] === 0 && g[2] === -9.80665))
  );
}

export function eligibleCycle(run: Data | undefined | null) {
  return (
    run?.study &&
    run.current &&
    run.data?.execution_status === 'completed' &&
    run.data?.numerical_status === 'satisfactory' &&
    supportedCycle(run.data.case)
  );
}

export default function CycleResults({
  path,
  panel,
  run,
  perform,
  onResult,
  busy,
}: {
  path: string;
  panel: number;
  run: Data | undefined | null;
  perform: (request: Data) => Promise<Data | undefined>;
  onResult?: (result: Data) => void;
  busy: boolean;
}) {
  const [amplitude, setAmplitude] = useState('0.4');
  const [shape, setShape] = useState('global_quadratic_bow');
  const [result, setResult] = useState<CycleReportData | null>(null);
  const [reason, setReason] = useState('');
  function reset() {
    setResult(null);
    setReason('');
  }
  const signedAmplitude = Number(amplitude);
  const canStart = eligibleCycle(run) && !busy && Number.isFinite(signedAmplitude) && signedAmplitude !== 0;
  async function start() {
    if (!canStart || !run) return;
    reset();
    const response = await perform({
      operation: 'stability_cycle',
      path,
      panel,
      run_id: run.id,
      shape,
      imperfection_mm: signedAmplitude,
    });
    if (response?.status === 'unavailable') setReason(response.reason);
    if (
      response?.status === 'completed' &&
      response.run_id === run.id &&
      response.revision_id === run.revision &&
      response.panel === panel
    ) {
      setResult(response as CycleReportData);
      onResult?.(response);
    }
  }
  return (
    <section>
      <h3>Cycle de charge-décharge</h3>
      {eligibleCycle(run) ? (
        <>
          <label>
            Défaut initial signé (mm)
            <input
              type="number"
              disabled={busy}
              step="any"
              value={amplitude}
              onChange={(e) => {
                setAmplitude(e.target.value);
                reset();
              }}
            />
          </label>
          {run?.data.case.support === 'clamped_bottom' && (
            <label>
              Forme initiale
              <select
                disabled={busy}
                value={shape}
                onChange={(e) => {
                  setShape(e.target.value);
                  reset();
                }}
              >
                <option value="global_quadratic_bow">Courbure globale</option>
                <option value="mode_1">Premier mode du maillage initial</option>
              </select>
            </label>
          )}
          <button disabled={!canStart} onClick={start}>
            Calculer le cycle sur les maillages
          </button>
        </>
      ) : (
        <p>Activez « Étude de convergence » et terminez un calcul statique satisfaisant sous poids propre.</p>
      )}
      {reason && <p role="status">{reason}</p>}
      {result && (
        <>
          <p role="status">
            <strong>
              {result.convergence === 'converged'
                ? 'Convergence des déplacements observée'
                : 'Convergence des déplacements non démontrée'}
            </strong>{' '}
            en comparant la pleine charge et la décharge entre les deux derniers maillages.
          </p>
          <table>
            <caption>Déplacements depuis la forme initiale, en mm</caption>
            <thead>
              <tr>
                {[
                  'Pas global / local (mm)',
                  'Phase',
                  'Déplacement maximal',
                  'Pic hors plan signé',
                  'Écart vectoriel',
                  'Écart hors plan',
                ].map((label) => (
                  <th key={label} scope="col">
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {result.levels.flatMap((level) =>
                (['loaded', 'unloaded'] as const).map((phase) => {
                  const values = level.phases[phase],
                    delta = level.comparisons?.[phase];
                  return (
                    <tr key={level.size_mm + phase}>
                      <th scope="row">
                        {mm.format(level.size_mm)}
                        {level.local_size_mm && ' / ' + mm.format(level.local_size_mm)}
                      </th>
                      <td>{phase === 'loaded' ? 'Poids propre' : 'Déchargé'}</td>
                      <td>{formatValue(values.peak_resultant_mm)}</td>
                      <td>{formatValue(values.peak_normal_mm)}</td>
                      <td>
                        {delta ? formatValue(delta.vector_error_mm) : level.comparisons === null ? 'Indéterminé' : '—'}
                      </td>
                      <td>
                        {delta ? formatValue(delta.normal_error_mm) : level.comparisons === null ? 'Indéterminé' : '—'}
                      </td>
                    </tr>
                  );
                }),
              )}
            </tbody>
          </table>
          <p>
            Réactions équilibrées aux deux phases sur chaque maillage. Tolérance en charge :{' '}
            {mm.format(result.relative_tolerance * 100)} %, avec un plancher de{' '}
            {mm.format(result.absolute_tolerance_mm)} mm. Tolérance de décharge :{' '}
            {mm.format(result.absolute_tolerance_mm)} mm.
          </p>
          <h4>Contraintes de von Mises</h4>
          <p>
            {result.stress_convergence === 'converged'
              ? 'Convergence observée'
              : result.stress_convergence === 'not_converged'
                ? 'Convergence non atteinte'
                : 'Convergence indéterminée'}{' '}
            pour le pic et la répartition des contraintes aux deux états.
          </p>
          {result.levels.some((row) => row.stress_peaks) && (
            <table>
              <caption>Contraintes aux points de Gauss (MPa)</caption>
              <thead>
                <tr>
                  {['Pas global (mm)', 'Phase', 'Pic', 'Écart du pic', 'Écart quadratique du champ', 'Critères'].map(
                    (label) => (
                      <th key={label} scope="col">
                        {label}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {result.levels.flatMap((row) =>
                  (['loaded', 'unloaded'] as const).map((phase) => {
                    const peak = row.stress_peaks?.[phase],
                      check = row.stress_checks?.[phase];
                    return (
                      <tr key={row.size_mm + phase}>
                        <th scope="row">{mm.format(row.size_mm)}</th>
                        <td>{phase === 'loaded' ? 'Poids propre' : 'Déchargé'}</td>
                        <td
                          title={
                            peak &&
                            `Centre de l’élément du pic (x, y) en mm : ${peak.element_center_mm.map((v) => mm.format(v)).join(' ; ')}`
                          }
                        >
                          {peak ? formatValue(peak.peak_MPa) : 'Indéterminé'}
                        </td>
                        <td>{check ? formatValue(check.peak_change_MPa) : '—'}</td>
                        <td>{check ? formatValue(check.field_rms_error_MPa) : '—'}</td>
                        <td>{check ? (check.passed ? 'Atteints' : 'Non atteints') : '—'}</td>
                      </tr>
                    );
                  }),
                )}
              </tbody>
            </table>
          )}
          <p>
            Critères numériques entre les deux derniers maillages : 5 % en charge et 0,1 MPa après décharge. Les valeurs
            sont prises dans l’épaisseur, sans extrapolation aux faces.
          </p>
          <p>
            Cycle élastique en grands déplacements. La déformation permanente reste à déterminer sur pièce ou avec une
            loi de plasticité.
          </p>
        </>
      )}
    </section>
  );
}
