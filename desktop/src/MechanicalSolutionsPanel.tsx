import { useState } from 'react';
import {
  HANDLING_LABELS,
  STIFFENER_STATUS_LABELS,
  THICKNESS_PRESETS,
  formatMm,
  formatMpa,
  formatReduction,
  formatYieldPercent,
  methodBadge,
  type HandlingClass,
} from './mechanicalComparisonDisplay';

type Data = Record<string, any>;

export default function MechanicalSolutionsPanel({
  path,
  panel,
  native,
  busy,
  perform,
}: {
  path: string;
  panel: number;
  native: boolean;
  busy: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
}) {
  const [preset, setPreset] = useState('4-5');
  const [pressurePa, setPressurePa] = useState(600);
  const [result, setResult] = useState<Data | null>(null);
  const [running, setRunning] = useState(false);

  const selectedValues = THICKNESS_PRESETS.find((item) => item.id === preset)?.values ?? [4, 5];

  async function runComparison() {
    if (!native || busy || running) return;
    setRunning(true);
    try {
      const response = await perform({
        operation: 'compare_mechanical_solutions',
        path,
        panel,
        thicknesses_mm: [...selectedValues],
        benchmark_pressure_Pa: Number.isFinite(pressurePa) ? pressurePa : 600,
      });
      if (response?.purpose === 'mechanical_solutions_comparison') setResult(response);
    } finally {
      setRunning(false);
    }
  }

  return (
    <details className="mechanics-solutions" data-solutions-comparator="p1-4">
      <summary>Comparer montages et épaisseurs (poteaux, traverse, 600 Pa)</summary>
      <p className="helper">
        Compare sur le même dessin les poteaux seuls, les poteaux avec traverse médiane et le cadre 4 bords. Sépare
        poids propre en manutention, poids propre en pose, scénario de comparaison du banc (600 Pa) et vent du site.
      </p>
      <div className="view3d-options">
        <label className="field">
          <span>Épaisseurs</span>
          <select value={preset} onChange={(e) => setPreset(e.target.value)}>
            {THICKNESS_PRESETS.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Pression de comparaison (Pa)</span>
          <input
            type="number"
            min={50}
            max={5000}
            step={50}
            value={pressurePa}
            onChange={(e) => setPressurePa(e.target.valueAsNumber)}
          />
        </label>
        <button type="button" disabled={!native || busy || running} onClick={() => void runComparison()}>
          {running ? 'Comparaison…' : 'Comparer les solutions'}
        </button>
      </div>
      {result && (
        <div className="solutions-result">
          <p className="helper" role="note">
            <strong>{result.benchmark_note}</strong> Matière : {result.material.name}. Traverse évaluée :{' '}
            {result.stiffener.count} × {result.stiffener.profile}. Mesure physique : absente.
          </p>
          <h4>Couverture éléments finis avant comparaison</h4>
          <ul>
            {result.mountings.map((m: Data) => (
              <li key={m.id}>
                <strong>{m.label}</strong> — {m.fea_covered ? 'Couvert en EF' : 'Estimation rapide uniquement'} :{' '}
                {m.fea_coverage_note}
              </li>
            ))}
          </ul>
          <h4>Gain de la traverse médiane à {result.benchmark_pressure_Pa} Pa</h4>
          <table className="variant-table">
            <thead>
              <tr>
                <th>Épaisseur</th>
                <th>Poteaux seuls</th>
                <th>Avec traverse</th>
                <th>Réduction flèche</th>
                <th>Statut traverse</th>
              </tr>
            </thead>
            <tbody>
              {result.traverse_gain.map((g: Data) => (
                <tr key={g.thickness_mm}>
                  <td>{g.thickness_mm} mm</td>
                  <td>
                    {formatMm(g.deflection_without_traverse_mm)} · {formatMpa(g.stress_without_traverse_MPa)}
                  </td>
                  <td>
                    {formatMm(g.deflection_with_traverse_mm)} · {formatMpa(g.stress_with_traverse_MPa)}
                  </td>
                  <td>{formatReduction(g.deflection_reduction_percent)}</td>
                  <td>{STIFFENER_STATUS_LABELS[g.stiffener_status] ?? g.stiffener_status}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <h4>Tableau complet (manutention, pose, {result.benchmark_pressure_Pa} Pa, vent du site)</h4>
          <table className="variant-table">
            <thead>
              <tr>
                <th>Montage · ép.</th>
                <th>Méthode</th>
                <th>Poids propre (manutention)</th>
                <th>Banc {result.benchmark_pressure_Pa} Pa</th>
                <th>Vent du site</th>
              </tr>
            </thead>
            <tbody>
              {result.rows.map((row: Data) => (
                <tr key={`${row.mounting_id}-${row.thickness_mm}`}>
                  <td>
                    <strong>{row.mounting_label}</strong> · {row.thickness_mm} mm
                    {row.is_active_thickness ? ' (active)' : ''}
                  </td>
                  <td>
                    {methodBadge({
                      method: row.method,
                      fea_covered: row.fea_covered,
                      fea_match: row.fea_match,
                    })}
                    {row.fea_match && (
                      <div className="helper">
                        EF : hors plan {formatMm(row.fea_match.out_of_plane_mm)} · total{' '}
                        {formatMm(row.fea_match.total_displacement_mm)} · {formatMpa(row.fea_match.max_von_mises_MPa)}
                        {row.fea_match.stale_reason ? ` — ${row.fea_match.stale_reason}` : ''}
                      </div>
                    )}
                  </td>
                  <td>
                    {row.handling_self_weight.mass_kg.toFixed(1)} kg (
                    {HANDLING_LABELS[row.handling_self_weight.handling_class as HandlingClass]}) · à plat{' '}
                    {formatMm(row.handling_self_weight.flat_out_of_plane_mm)}
                    <div className="helper">{row.installed_self_weight.note}</div>
                  </td>
                  <td>
                    {formatMm(row.benchmark_normal.out_of_plane_mm)} (lim.{' '}
                    {formatMm(row.benchmark_normal.deflection_limit_mm, 1)}) ·{' '}
                    {formatMpa(row.benchmark_normal.max_stress_MPa)} (
                    {formatYieldPercent(row.benchmark_normal.yield_ratio)})
                  </td>
                  <td>
                    {formatMm(row.site_wind.out_of_plane_mm)} · {formatMpa(row.site_wind.max_stress_MPa)} (
                    {formatYieldPercent(row.site_wind.yield_ratio)} ·{' '}
                    {row.site_wind.site_declared ? 'site déclaré' : 'site provisoire'})
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <ul>
            {result.validity_guards.map((guard: string) => (
              <li key={guard} className="helper">
                {guard}
              </li>
            ))}
          </ul>
        </div>
      )}
    </details>
  );
}
