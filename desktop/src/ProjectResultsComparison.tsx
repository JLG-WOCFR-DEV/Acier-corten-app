import { Select, SelectTrigger, SelectValue, SelectContent, SelectItem } from './components/ui/select';
import { errorMessage } from './actionableError';
import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { isNativeDesktop as isTauri } from './services/desktopService';
import { openDialog as open } from './services/desktopService';
import type { SharedCamera, SharedView } from './Plate3D';
import View3DBoundary from './View3DBoundary';
import type { ViewData } from './plateGeometry';
import { formatFindingsDelta, projectExportSelection } from './comparisonDisplay';
import { conflictText, refusalText, rulesRefusal, type Conflict } from './comparisonConflicts';
import ComparedValues from './ComparedValues';
import DrawingComparison from './DrawingComparison';
import type { ComparedRow } from './signedDelta';
import { LiveNotice } from './LiveNotice';
const Plate3D = lazy(() => import('./Plate3D'));
type Data = Record<string, any>;
const labels: Record<string, string> = {
  completed: 'Terminé',
  failed: 'Échoué',
  cancelled: 'Annulé',
  not_evaluated: 'Non évaluée',
  satisfactory: 'Satisfaisante',
  insufficient: 'Insuffisante',
  not_converged: 'Non convergée',
  timed_out: 'Délai dépassé',
};
const fmt = (value: unknown) =>
  typeof value === 'number' && Number.isFinite(value)
    ? new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 6 }).format(value)
    : '—';
const SUPPORTS: Record<string, string> = {
  clamped_bottom: 'Bord inférieur encastré',
  clamped_perimeter: 'Pourtour encastré',
  simply_supported_perimeter: 'Pourtour simplement appuyé',
};
const normalPeak = (r: Data) => Math.max(Math.abs(r.metrics.min_uz_mm), Math.abs(r.metrics.max_uz_mm));

/** Measures of the two calculations. The engine alone decides whether their difference may be read. */
export function calculationRows(comparison: Data): ComparedRow[] {
  const [a, b] = comparison.results;
  const refusal = comparison.compatible
    ? undefined
    : refusalText(comparison.conflicts ?? [], comparison.differences ?? []);
  const field = 'Champ calculé par éléments finis';
  const row = (label: string, unit: string, key: string, origin: string): ComparedRow => ({
    label,
    unit,
    a: a.metrics[key] ?? null,
    b: b.metrics[key] ?? null,
    origin,
    refusal,
  });
  return [
    row('Masse', 'kg', 'mass_kg', 'Maillage du calcul × masse volumique'),
    row('Poids de référence', 'N', 'weight_N', 'Masse × 9,80665 m/s²'),
    {
      label: 'Flèche normale maximale |Uz|',
      unit: 'mm',
      a: normalPeak(a),
      b: normalPeak(b),
      origin: field,
      // Another cut or other supports under the same loads still give two comparable peaks.
      refusal: typeof comparison.normal_peak_delta_mm === 'number' ? undefined : refusal,
    },
    row('Déplacement maximal', 'mm', 'max_displacement_mm', field),
    row('Uz minimal', 'mm', 'min_uz_mm', field),
    row('Uz maximal', 'mm', 'max_uz_mm', field),
    row('Contrainte de von Mises maximale', 'MPa', 'max_von_mises_MPa', 'Contraintes reconstruites aux deux faces'),
  ];
}

/** Measures of the two cut drawings, from their last analysis. */
export function cuttingRows({ sides: [a, b], limits, same_rules }: Data): ComparedRow[] {
  const analysis = 'Analyse géométrique enregistrée';
  const sheets =
    a.thickness_mm === b.thickness_mm && a.density_kg_m3 === b.density_kg_m3
      ? ''
      : ` · A ${fmt(a.thickness_mm)} mm à ${fmt(a.density_kg_m3)} kg/m³, B ${fmt(b.thickness_mm)} mm à ${fmt(b.density_kg_m3)} kg/m³`;
  return [
    {
      label: 'Masse',
      unit: 'kg',
      a: a.mass_kg,
      b: b.mass_kg,
      origin: `Surface × épaisseur × masse volumique${sheets}`,
    },
    {
      label: 'Métal de face',
      unit: '%',
      deltaUnit: 'point',
      a: a.occlusion_percent,
      b: b.occlusion_percent,
      origin: analysis,
    },
    { label: 'Longueur de coupe', unit: 'm', a: a.cut_length_mm / 1000, b: b.cut_length_mm / 1000, origin: analysis },
    { label: 'Contours de coupe fermés', a: a.closed_cut_contours, b: b.closed_cut_contours, origin: analysis },
    {
      label: 'Constats de découpe',
      a: a.cutting_findings,
      b: b.cutting_findings,
      words: formatFindingsDelta,
      origin: `${analysis}, seuils de chaque projet`,
      refusal: rulesRefusal(limits, same_rules),
    },
  ];
}

function CutComparison({
  projects,
  busy,
  perform,
}: {
  projects: Data[];
  busy: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
}) {
  const [indices, setIndices] = useState([0, 0]);
  const [compared, setCompared] = useState<Data | null>(null);
  const [error, setError] = useState('');
  const panels = projects.map((p, i) => p.geometry?.panels[indices[i]]);
  async function compare(next: number[]) {
    setIndices(next);
    setCompared(null);
    setError('');
    const [left, right] = projects.map((project, i) => ({
      path: project.path,
      panel: project.geometry?.panels[next[i]]?.panel,
      revision: project.geometry?.revision,
    }));
    try {
      const result = await perform({ operation: 'compare_cuttings', left, right });
      if (result) setCompared(result);
      else setError('Découpes indisponibles : actualisez les résultats avant de réessayer.');
    } catch (e) {
      setError(errorMessage(e));
    }
  }
  const ready = panels.every(Boolean);
  const first = useRef(true);
  useEffect(() => {
    if (ready && first.current) void compare(indices);
    first.current = false;
  }, []);
  const [a, b] = compared?.sides ?? [];
  const size = (side: Data) => `${fmt(side.panel_width_mm)} × ${fmt(side.panel_height_mm)} mm`;
  const drawing = (side: Data, letter: string) => ({
    name: `${letter} · ${side.name}`,
    svg: side.svg,
    width: side.panel_width_mm,
    height: side.panel_height_mm,
  });
  return (
    <section>
      <h4>Découpes analysées</h4>
      <div className="project-result-selectors">
        {projects.map((project, i) => (
          <div key={project.path}>
            <strong>
              {i === 0 ? 'A' : 'B'} · {project.name}
            </strong>
            {panels[i] ? (
              project.geometry.panels.length > 1 && (
                <Select
                  value={indices[i]}
                  disabled={busy}
                  onValueChange={(index) => {
                    if (index !== null) void compare(indices.map((v, j) => (i === j ? index : v)));
                  }}
                >
                  <SelectTrigger aria-label={'Panneau ' + (i === 0 ? 'A' : 'B')}>
                    <SelectValue>Panneau {panels[i].panel}</SelectValue>
                  </SelectTrigger>
                  <SelectContent>
                    {project.geometry.panels.map((p: Data, j: number) => (
                      <SelectItem value={j} key={p.panel}>
                        Panneau {p.panel}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )
            ) : (
              <p>{project.geometry?.reason ?? 'Découpe indisponible.'}</p>
            )}
          </div>
        ))}
      </div>
      {error && <p role="alert">{error}</p>}
      {compared && (
        <>
          <DrawingComparison
            key={indices.join()}
            before={drawing(a, 'A')}
            after={drawing(b, 'B')}
            change={compared.difference}
            refusal={
              compared.difference
                ? undefined
                : `Formats différents : A ${size(a)}, B ${size(b)}. Même échelle, même coin haut gauche.`
            }
          />
          <ComparedValues caption="Mesures des découpes" names={['A', 'B']} rows={cuttingRows(compared)} />
          <p className="helper">
            {[a, b].map((side: Data, i: number) => (
              <span key={i}>
                {i ? 'B' : 'A'} : révision {side.revision}, panneau {side.panel}.{' '}
              </span>
            ))}
          </p>
        </>
      )}
    </section>
  );
}
export default function ProjectResultsComparison({
  paths,
  busy,
  perform,
}: {
  paths: string[];
  busy: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
}) {
  const [choices, setChoices] = useState<Data[] | null>(null),
    [ids, setIds] = useState(['', '']),
    [comparison, setComparison] = useState<Data | null>(null),
    [error, setError] = useState(''),
    [exportNotice, setExportNotice] = useState('');
  const [amplification, setAmplification] = useState(1),
    [field, setField] = useState('stress'),
    [camera, setCamera] = useState<SharedCamera | null>(null),
    [sharedView, setSharedView] = useState<SharedView>({}),
    [viewsOpen, setViewsOpen] = useState(false);
  async function load() {
    setComparison(null);
    setChoices(null);
    setIds(['', '']);
    setError('');
    setExportNotice('');
    setViewsOpen(false);
    try {
      const result = await perform({ operation: 'project_result_choices', paths });
      if (!result) {
        setError('Lecture impossible. Consultez le diagnostic puis actualisez.');
        return;
      }
      setChoices(result.projects);
    } catch (e) {
      setError(errorMessage(e));
    }
  }
  async function compare() {
    if (!choices) return;
    setComparison(null);
    setError('');
    setViewsOpen(false);
    setExportNotice('');
    setCamera(null);
    setSharedView({});
    setAmplification(1);
    const selections = choices.map((project, i) => ({
      path: project.path,
      run_id: ids[i],
      signature: project.runs.find((row: Data) => row.id === ids[i])?.signature,
    }));
    try {
      const result = await perform({ operation: 'compare_project_results', left: selections[0], right: selections[1] });
      if (result) setComparison(result);
      else setError('Comparaison indisponible : actualisez les résultats avant de réessayer.');
    } catch (e) {
      setError(errorMessage(e));
    }
  }
  async function exportComparison() {
    if (!comparison || busy) return;
    const selection = projectExportSelection(comparison);
    if (!selection) return;
    setError('');
    setExportNotice('');
    try {
      const folder = await open({
        directory: true,
        multiple: false,
        title: 'Dossier parent de la comparaison exportée',
      });
      if (typeof folder !== 'string') return;
      const result = await perform({
        operation: 'export_project_comparison',
        left: selection.left,
        right: selection.right,
        destination: folder + '/Comparaison-' + Date.now(),
      });
      if (result) setExportNotice('Dossier autonome vérifié : ' + result.package + ' · ouvrir index.html.');
      else {
        setComparison(null);
        setError('Export interrompu : consultez le diagnostic, puis actualisez les résultats.');
      }
    } catch (e) {
      setError(errorMessage(e));
    }
  }
  const yieldAllowed = comparison?.views?.every(
    (view: ViewData) =>
      typeof view.model_assessment?.yield.ratio === 'number' && Number.isFinite(view.model_assessment.yield.ratio),
  );
  const conflicts: Conflict[] = comparison?.conflicts ?? [];
  const reasons: string[] = conflicts.length ? conflicts.map(conflictText) : (comparison?.differences ?? []);
  // One scale for both deflection fields, as for the stresses.
  const peaks = (comparison?.views ?? []).map((view: ViewData) => Math.abs(view.peak_normal?.signed_mm ?? NaN));
  const sharedDeflection = peaks.length === 2 && peaks.every(Number.isFinite) ? Math.max(...peaks) : undefined;
  const ready = choices?.every((project, i) => project.runs.some((row: Data) => row.id === ids[i] && row.usable));
  return (
    <section className="project-results-comparison" aria-labelledby="project-results-title" data-comparison="f10">
      <h3 id="project-results-title">Comparer les résultats enregistrés</h3>
      <p>
        Comparez les découpes de la dernière révision enregistrée et analysée. Pour comparer les flèches, choisissez
        aussi un calcul dans chaque historique.
      </p>
      <button disabled={busy} onClick={() => void load()}>
        {choices ? 'Actualiser les résultats' : 'Charger les découpes et les résultats'}
      </button>
      {busy && <p role="status">Lecture et vérification des fichiers…</p>}
      {error && <p role="alert">{error}</p>}
      {choices && (
        <>
          <CutComparison projects={choices} busy={busy} perform={perform} />
          <div className="project-result-selectors">
            {choices.map((project, i) => (
              <div key={project.path}>
                <label>
                  {i === 0 ? 'A' : 'B'} · {project.name}
                  <select
                    aria-label={`Calcul ${i === 0 ? 'A' : 'B'}`}
                    disabled={busy}
                    value={ids[i]}
                    onChange={(event) => {
                      setIds(ids.map((id, j) => (i === j ? event.target.value : id)));
                      setComparison(null);
                      setViewsOpen(false);
                      setError('');
                    }}
                  >
                    <option value="">Choisir un calcul…</option>
                    {project.runs.map((row: Data) => (
                      <option key={row.id} value={row.id} disabled={!row.usable}>
                        {row.id} · panneau {row.panel} · {row.solver} · {row.study ? 'étude' : 'isolé'} ·{' '}
                        {row.usable
                          ? `${fmt(row.thickness_mm)} mm · ${row.current ? 'configuration actuelle' : 'historique'}`
                          : row.reason}
                      </option>
                    ))}
                  </select>
                </label>
                {project.runs.length === 0 && <p>Aucun calcul enregistré dans ce projet.</p>}
                {project.runs.some((row: Data) => !row.usable) && (
                  <details>
                    <summary>Calculs indisponibles</summary>
                    <ul>
                      {project.runs
                        .filter((row: Data) => !row.usable)
                        .map((row: Data) => (
                          <li key={row.id}>
                            {row.id} : {row.reason}
                          </li>
                        ))}
                    </ul>
                  </details>
                )}
              </div>
            ))}
          </div>
          <button disabled={busy || !ready} onClick={() => void compare()}>
            Comparer les calculs sélectionnés
          </button>
        </>
      )}
      {comparison && (
        <>
          <p>{comparison.policy}</p>
          <button disabled={busy || !isTauri()} onClick={() => void exportComparison()}>
            Exporter cette comparaison
          </button>
          {!isTauri() && <p>Export disponible dans l’application installée.</p>}
          <LiveNotice>{exportNotice}</LiveNotice>
          {!comparison.compatible && (
            <div role="status" data-refusal="rules">
              <strong>
                Les conditions des deux calculs diffèrent. Les écarts concernés sont désactivés et les champs 3D ne
                peuvent pas être superposés.
              </strong>
              <ul>
                {reasons.map((reason: string) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
            </div>
          )}
          <ComparedValues caption="Mesures des deux calculs" names={['A', 'B']} rows={calculationRows(comparison)} />
          <p className="helper">
            {comparison.results.map((row: Data, i: number) => (
              <span key={i}>
                {i ? 'B' : 'A'} : {row.name}, calcul {row.id}, {row.solver === 'aster' ? 'Code_Aster' : 'CalculiX'},
                révision {row.revision}.{' '}
              </span>
            ))}
          </p>
          <details>
            <summary>Conditions des deux calculs</summary>
            <div
              className="project-comparison-scroll"
              tabIndex={0}
              role="region"
              aria-label="Conditions des deux calculs"
            >
              <table>
                <thead>
                  <tr>
                    <th scope="col">Grandeur</th>
                    {comparison.results.map((row: Data, i: number) => (
                      <th scope="col" key={i}>
                        {i === 0 ? 'A' : 'B'} · {row.name}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {['id', 'revision', 'solver', 'thickness_mm', 'current', 'numerical_status'].map((key) => (
                    <tr key={key}>
                      <th scope="row">
                        {
                          {
                            id: 'Calcul',
                            revision: 'Révision',
                            solver: 'Solveur',
                            thickness_mm: 'Épaisseur calculée (mm)',
                            current: 'Configuration du projet',
                            numerical_status: 'Vérification numérique',
                          }[key]
                        }
                      </th>
                      {comparison.results.map((row: Data, i: number) => (
                        <td key={i}>
                          {key === 'current'
                            ? row.current
                              ? 'Actuelle'
                              : 'Historique · réglages modifiés'
                            : key === 'numerical_status'
                              ? `${labels[row[key]] ?? row[key]} · ${row.study ? 'étude' : 'contrôles isolés'}`
                              : row[key]}
                        </td>
                      ))}
                    </tr>
                  ))}
                  {[
                    ['material', 'Matériau calculé'],
                    ['support', 'Appui calculé'],
                    ['pressure', 'Pression calculée (MPa)'],
                    ['gravity', 'Gravité X, Y, Z (m/s²)'],
                  ].map(([key, label]) => (
                    <tr key={key}>
                      <th scope="row">{label}</th>
                      {comparison.results.map((row: Data, i: number) => (
                        <td key={i}>
                          {key === 'material'
                            ? `${row.case.material.name} · E ${fmt(row.case.material.E_MPa)} MPa`
                            : key === 'support'
                              ? (SUPPORTS[row.case.support] ?? row.case.support)
                              : key === 'pressure'
                                ? fmt(row.case.loads.pressure_MPa)
                                : row.case.loads.gravity_m_s2.map(fmt).join(' ; ')}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
          <p>
            Poids de référence à 9,80665 m/s². Un calcul isolé ne prouve pas la convergence. La qualification physique
            reste non évaluée ; les maxima de contraintes ne sont pas un verdict de résistance.
          </p>
          {comparison.compatible && comparison.view_reasons.length > 0 && (
            <details>
              <summary>Pourquoi la comparaison 3D est indisponible</summary>
              <ul>
                {comparison.view_reasons.map((reason: string) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
            </details>
          )}
          {comparison.views && (
            <>
              <button onClick={() => setViewsOpen(!viewsOpen)} aria-expanded={viewsOpen}>
                {viewsOpen ? 'Masquer les vues 3D' : 'Afficher les deux vues 3D'}
              </button>
              {viewsOpen && (
                <>
                  <p>
                    Cadrage, coupe, lumière, finition, champ, échelle de couleurs et amplification sont communs aux deux
                    vues. Déplacements réellement calculés.
                  </p>
                  <div className="view3d-options">
                    <button onClick={() => setAmplification(0)}>Non déformées</button>
                    <button onClick={() => setAmplification(1)}>Déformées réelles ×1</button>
                  </div>
                  <div className="project-result-views">
                    {comparison.views.map((view: ViewData, i: number) => (
                      <View3DBoundary
                        key={i}
                        onExit={() => setViewsOpen(false)}
                        exitLabel="Revenir au tableau des résultats"
                      >
                        <Suspense fallback={<p>Chargement de la 3D…</p>}>
                          <section>
                            <h4>
                              {i === 0 ? 'A' : 'B'} · {comparison.results[i].name}
                            </h4>
                            <Plate3D
                              data={view}
                              unsaved={false}
                              materialGrade={comparison.results[i].case.material.grade}
                              yieldComparison={!!yieldAllowed}
                              viewId={`project-${i}`}
                              colorMaximum={comparison.shared_stress_max_MPa}
                              deflectionMaximum={sharedDeflection}
                              shared={sharedView}
                              onShared={(change) => setSharedView((current) => ({ ...current, ...change }))}
                              amplification={amplification}
                              onAmplification={setAmplification}
                              fieldValue={field}
                              onField={setField}
                              camera={camera}
                              onCamera={(pose) =>
                                setCamera((previous) => ({
                                  ...pose,
                                  owner: `project-${i}`,
                                  revision: (previous?.revision ?? 0) + 1,
                                }))
                              }
                            />
                          </section>
                        </Suspense>
                      </View3DBoundary>
                    ))}
                  </div>
                </>
              )}
            </>
          )}
        </>
      )}
    </section>
  );
}
