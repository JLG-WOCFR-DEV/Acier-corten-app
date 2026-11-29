import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuRadioItem,
  DropdownMenuRadioGroup,
} from './components/ui/dropdown-menu';
import { svgImage } from './workbench/display';
import { errorMessage } from './actionableError';
import { lazy, Suspense, useState } from 'react';
import { isNativeDesktop as isTauri } from './services/desktopService';
import { openDialog as open } from './services/desktopService';
import type { SharedCamera } from './Plate3D';
import View3DBoundary from './View3DBoundary';
import type { ViewData } from './plateGeometry';
import { projectExportSelection } from './comparisonDisplay';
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
const metrics = [
  ['mass_kg', 'Masse (kg)'],
  ['weight_N', 'Poids de référence (N)'],
  ['max_displacement_mm', 'Déplacement maximal (mm)'],
  ['min_uz_mm', 'Uz minimal (mm)'],
  ['max_uz_mm', 'Uz maximal (mm)'],
  ['max_von_mises_MPa', 'Contrainte de von Mises maximale (MPa)'],
];
const fmt = (value: unknown) =>
  typeof value === 'number' && Number.isFinite(value)
    ? new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 6 }).format(value)
    : '—';
const panelMetrics = [
  ['mass_kg', 'Masse (kg)'],
  ['occultation_percent', 'Occultation (%)'],
  ['deflection_mm', 'Flèche maximale estimée au vent (mm)'],
  ['laser_count', 'Constats de découpe laser'],
] as const;
function ComparedPanels({ projects }: { projects: Data[] }) {
  const [indices, setIndices] = useState([1, 1]);
  const panels = projects.map((project, i) => project.panels?.find((p: Data) => p.index === indices[i]));
  return (
    <section aria-label="Comparateur de panneaux">
      <h4>Panneaux analysés</h4>
      <div className="project-result-selectors">
        {projects.map((project, i) => (
          <div key={project.path}>
            <strong>
              {i === 0 ? 'A' : 'B'} · {project.name}
            </strong>
            {panels[i] ? (
              <>
                <DropdownMenu>
                  <DropdownMenuTrigger aria-label={'Panneau ' + (i === 0 ? 'A' : 'B')}>
                    Panneau {indices[i]}
                  </DropdownMenuTrigger>
                  <DropdownMenuContent>
                    <DropdownMenuRadioGroup
                      value={String(indices[i])}
                      onValueChange={(value) => setIndices(indices.map((v, n) => (i === n ? Number(value) : v)))}
                    >
                      {project.panels.map((panel: Data) => (
                        <DropdownMenuRadioItem key={panel.index} value={String(panel.index)}>
                          Panneau {panel.index}
                        </DropdownMenuRadioItem>
                      ))}
                    </DropdownMenuRadioGroup>
                  </DropdownMenuContent>
                </DropdownMenu>
                <img
                  className="comparison-outline"
                  src={svgImage(panels[i].preview_svg)}
                  alt={'Métal conservé · ' + project.name}
                />
                <small>{panels[i].support ?? 'Appui non renseigné'}</small>
              </>
            ) : (
              <p>{project.panel_reason ?? 'Analyse indisponible.'}</p>
            )}
          </div>
        ))}
      </div>
      <table>
        <thead>
          <tr>
            <th>Indicateur</th>
            <th>A</th>
            <th>B</th>
            <th>B − A</th>
          </tr>
        </thead>
        <tbody>
          {panelMetrics.map(([key, label]) => {
            const a = panels[0]?.[key],
              b = panels[1]?.[key];
            return (
              <tr key={key}>
                <th scope="row">{label}</th>
                <td>{fmt(a)}</td>
                <td>{fmt(b)}</td>
                <td>{fmt(typeof a === 'number' && typeof b === 'number' ? b - a : null)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p>
        Écarts descriptifs entre les deux analyses. La flèche est une estimation pour le vent et les appuis propres à
        chaque panneau.
      </p>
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
  const ready = choices?.every((project, i) => project.runs.some((row: Data) => row.id === ids[i] && row.usable));
  return (
    <section className="project-results-comparison" aria-labelledby="project-results-title" data-comparison="f10">
      <h3 id="project-results-title">Comparer les résultats enregistrés</h3>
      <p>
        Choisissez un calcul dans chaque historique. Les paramètres ci-dessus peuvent différer de ceux du calcul
        sélectionné.
      </p>
      <button disabled={busy} onClick={() => void load()}>
        {choices ? 'Actualiser les résultats' : 'Comparer les panneaux et les résultats enregistrés'}
      </button>
      {busy && <p role="status">Lecture et vérification des fichiers…</p>}
      {error && <p role="alert">{error}</p>}
      {choices && (
        <>
          <ComparedPanels projects={choices} />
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
          {exportNotice && <p role="status">{exportNotice}</p>}
          <div
            className="project-comparison-scroll"
            tabIndex={0}
            role="region"
            aria-label="Tableau des résultats comparés"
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
                  {comparison.compatible && <th scope="col">B − A</th>}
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
                    {comparison.compatible && <td>—</td>}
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
                            ? ((
                                {
                                  clamped_bottom: 'Bord inférieur encastré',
                                  clamped_perimeter: 'Pourtour encastré',
                                  simply_supported_perimeter: 'Pourtour simplement appuyé',
                                } as Record<string, string>
                              )[row.case.support] ?? row.case.support)
                            : key === 'pressure'
                              ? fmt(row.case.loads.pressure_MPa)
                              : row.case.loads.gravity_m_s2.map(fmt).join(' ; ')}
                      </td>
                    ))}
                    {comparison.compatible && <td>—</td>}
                  </tr>
                ))}
                {metrics.map(([key, label]) => (
                  <tr key={key}>
                    <th scope="row">{label}</th>
                    {comparison.results.map((row: Data, i: number) => (
                      <td key={i}>{fmt(row.metrics[key])}</td>
                    ))}
                    {comparison.compatible && <td>{fmt(comparison.delta_b_minus_a[key])}</td>}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            Poids de référence à 9,80665 m/s². Un calcul isolé ne prouve pas la convergence. La qualification physique
            reste non évaluée ; les maxima de contraintes ne sont pas un verdict de résistance.
          </p>
          {!comparison.compatible && (
            <div role="status" data-refusal="rules">
              <strong>Comparaison commune refusée : écarts automatiques et vues communes indisponibles.</strong>
              <ul>
                {comparison.differences.map((reason: string) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
            </div>
          )}
          {comparison.view_reasons.length > 0 && (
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
                    Échelle de contraintes commune · déplacements réellement calculés · amplification identique dans les
                    deux vues.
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
