import type { ViewData } from '../plateGeometry';
import { lazy, Suspense, useState } from 'react';
import { openDialog as open } from '../services/desktopService';

import type { SharedCamera, SharedView } from '../Plate3D';
import { defaultThicknesses, variantMetric, thicknessErrors, comparisonMatches } from '../variantForm';
import {
  curveSeries,
  sortVariantRows,
  variantDisplayName,
  variantExportRequest,
  variantIdentity,
  variantValueHeaders,
  type SortDirection,
  type SortKey,
  type ValueSortKey,
} from '../comparisonDisplay';
import VariantNames from '../VariantNames';
import View3DBoundary from '../View3DBoundary';
import { studiesForPanel } from '../sessionState';

const Plate3D = lazy(() => import('../Plate3D'));
const MechanicalSolutionsPanel = lazy(() => import('../MechanicalSolutionsPanel'));
type Data = Record<string, any>;
const number = (v: unknown, digits = 4) =>
  typeof v === 'number' && Number.isFinite(v)
    ? new Intl.NumberFormat('fr-FR', {
        maximumSignificantDigits: digits,
        notation: v !== 0 && Math.abs(v as number) < 0.001 ? 'scientific' : 'standard',
      }).format(v)
    : '—';
const labels: Record<string, string> = {
  created: 'Préparé',
  running: 'En cours',
  completed: 'Terminé',
  partial: 'Partiel',
  failed: 'Échoué',
  cancelled: 'Annulé',
  interrupted: 'Interrompu',
  unreadable: 'Illisible',
  not_started: 'Non démarrée',
  pending: 'En attente',
  timed_out: 'Délai dépassé',
  satisfactory: 'Satisfaisant',
  insufficient: 'Insuffisant',
  not_converged: 'Non convergé',
  not_evaluated: 'Non évalué',
};
const supports: Record<string, string> = {
  clamped_perimeter: 'Pourtour encastré',
  clamped_bottom: 'Bord inférieur encastré',
  simply_supported_perimeter: 'Pourtour simplement appuyé',
};
const valueHeader = (key: ValueSortKey) => variantValueHeaders.find((column) => column.key === key)!;

function Curve({ title, rows, metric, digits }: { title: string; rows: Data[]; metric: string; digits: number }) {
  const series = curveSeries(rows, metric);
  if (!series.measured.length)
    return (
      <p className="helper">
        {title} : aucun point calculé.{' '}
        {series.absent
          .map(
            (row) =>
              `${row.thickness_mm ?? '—'} mm — ${row.missing_reason || row.reason || labels[row.status ?? ''] || row.status || 'indisponible'}`,
          )
          .join(' · ')}
      </p>
    );
  const points = series.measured;
  const width = 280,
    height = 150,
    minT = Math.min(...points.map((point) => point.thickness)),
    maxT = Math.max(...points.map((point) => point.thickness));
  const minV = Math.min(0, ...points.map((point) => point.value)),
    maxV = Math.max(...points.map((point) => point.value));
  const x = (value: number) => 45 + (width - 60) * (maxT === minT ? 0.5 : (value - minT) / (maxT - minT));
  const y = (value: number) => height - 30 - (height - 50) * (maxV === minV ? 0.5 : (value - minV) / (maxV - minV));
  const line = points.map((point) => `${x(point.thickness)},${y(point.value)}`).join(' ');
  return (
    <figure className="variant-curve" data-curve={metric}>
      <figcaption>{title}</figcaption>
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={title}>
        <text x="42" y="16" textAnchor="end" fontSize="10">
          {number(maxV, 3)}
        </text>
        <text x="42" y={height - 30} textAnchor="end" fontSize="10">
          {number(minV, 3)}
        </text>
        <text x="45" y={height - 10} fontSize="10">
          {number(minT)} mm
        </text>
        {minT !== maxT && (
          <text x={width - 15} y={height - 10} textAnchor="end" fontSize="10">
            {number(maxT)} mm
          </text>
        )}
        <polyline className="variant-curve-line" points={line} strokeWidth="2" />
        {points.map((point) => (
          <circle className="variant-curve-point" key={point.index} cx={x(point.thickness)} cy={y(point.value)} r="3.5">
            <title>
              {point.name} · {point.thickness} mm : {point.value}
            </title>
          </circle>
        ))}
      </svg>
      <ul className="variant-legend">
        {series.measured.map((point) => (
          <li key={point.index}>
            <span className="variant-legend-mark" aria-hidden="true" />
            {point.name} · {number(point.thickness)} mm · {number(point.value, digits)}
          </li>
        ))}
        {series.absent.map((row) => (
          <li className="is-absent" key={`absent-${row.index}`}>
            <span className="variant-legend-mark" aria-hidden="true" />
            Absent · {row.name}
            {row.thickness_mm != null ? ` · ${number(row.thickness_mm)} mm` : ''} ·{' '}
            {row.missing_reason || row.reason || labels[row.status ?? ''] || row.status || 'indisponible'}
          </li>
        ))}
      </ul>
      <p>Points calculés seulement. Le segment est visuel et n’indique aucun optimum.</p>
    </figure>
  );
}

function Identity({ study }: { study: Data }) {
  const id = variantIdentity(study);
  const gravity = id.gravity_m_s2?.map((value) => number(value)).join(' ; ');
  return (
    <dl className="variant-identity" data-identity="f10">
      <div>
        <dt>Épaisseurs</dt>
        <dd data-field="thickness">
          {id.thicknesses_mm.length ? `${id.thicknesses_mm.map((value) => number(value)).join(' / ')} mm` : '—'}
        </dd>
      </div>
      <div>
        <dt>Matière</dt>
        <dd data-field="material">
          {id.material ?? 'non renseignée'}
          {id.density_kg_m3 != null ? ` · ${number(id.density_kg_m3)} kg/m³` : ''}
        </dd>
      </div>
      <div>
        <dt>Charges</dt>
        <dd data-field="loads">{`Pression ${id.pressure_MPa == null ? '—' : `${number(id.pressure_MPa)} MPa`} · gravité ${gravity ? `${gravity} m/s²` : '—'}`}</dd>
      </div>
      <div>
        <dt>Appuis</dt>
        <dd data-field="support">{id.support ? (supports[id.support] ?? id.support) : 'non renseigné'}</dd>
      </div>
      <div>
        <dt>Révision</dt>
        <dd data-field="revision">{id.revision_id ?? 'non renseignée'}</dd>
      </div>
    </dl>
  );
}

function SortHead({
  column,
  sortKey,
  direction,
  onSort,
}: {
  column: SortKey;
  sortKey: SortKey;
  direction: SortDirection;
  onSort: (key: SortKey) => void;
}) {
  const active = sortKey === column;
  const header = column === 'name' ? null : valueHeader(column as ValueSortKey);
  return (
    <th scope="col" aria-sort={active ? (direction === 'asc' ? 'ascending' : 'descending') : 'none'}>
      <button type="button" onClick={() => onSort(column)}>
        {header ? (
          <>
            <span>{header.label}</span>
            <span className="variant-unit">{header.unit}</span>
          </>
        ) : (
          'Variante'
        )}
      </button>
    </th>
  );
}

export default function VariantsView({
  path,
  panel,
  solver,
  setSolver,
  mechanical,
  studies,
  native,
  busy,
  configurationReady,
  unsaved,
  perform,
  previewComparisons = [],
  previewViews = {},
}: {
  path: string;
  panel: number;
  solver: string;
  setSolver: (value: string) => void;
  mechanical: Data;
  studies: Data[];
  native: boolean;
  busy: boolean;
  configurationReady: boolean;
  unsaved: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
  previewComparisons?: Data[];
  previewViews?: Record<string, ViewData>;
}) {
  const [thicknesses, setThicknesses] = useState<number[]>(defaultThicknesses),
    [mode, setMode] = useState<'study' | 'run'>('study');
  const [chosen, setChosen] = useState(''),
    [indexA, setIndexA] = useState(1),
    [indexB, setIndexB] = useState(2),
    [comparisonResult, setComparison] = useState<Data | null>(null);
  const [localScale, setLocalScale] = useState(false),
    [amplification, setAmplification] = useState(0),
    [field, setField] = useState('stress'),
    [camera, setCamera] = useState<SharedCamera | null>(null),
    [sharedView, setSharedView] = useState<SharedView>({}),
    [notice, setNotice] = useState(''),
    [contents, setContents] = useState<'light' | 'complete'>('light');
  const [sortKey, setSortKey] = useState<SortKey>('stored'),
    [sortDirection, setSortDirection] = useState<SortDirection>('asc');
  const errors = thicknessErrors(thicknesses);
  const panelStudies = studiesForPanel(studies, panel);
  const study =
    panelStudies.find((item) => item.id === (chosen || panelStudies.at(-1)?.id)) ?? panelStudies.at(-1) ?? null;
  const active = study?.id ?? '';
  const comparison = comparisonMatches(comparisonResult, active, indexA, indexB, study?.result_signature_sha256)
    ? comparisonResult
    : null;
  const previewPair = previewComparisons.find((item) =>
    comparisonMatches(item, active, indexA, indexB, study?.result_signature_sha256),
  );
  const contextCurrent = study?.configuration_matches_active === true && !unsaved;
  const blocked = busy || unsaved;
  const levels = mode === 'study' ? (mechanical.mesh.max_levels ?? 4) : 1;
  const previewCost = { variants: thicknesses.length, levels, maximum: thicknesses.length * levels };
  function onSort(key: SortKey) {
    if (key === 'stored') {
      setSortKey('stored');
      return;
    }
    if (sortKey === key) setSortDirection((direction) => (direction === 'asc' ? 'desc' : 'asc'));
    else {
      setSortKey(key);
      setSortDirection('asc');
    }
  }
  async function prepare() {
    if (errors.length || !configurationReady) return;
    const response = await perform({ operation: 'create_variant_study', path, panel, solver, mode, thicknesses });
    if (response?.variant_study_id) {
      setChosen(response.variant_study_id);
      setComparison(null);
      setNotice('Lot figé. Aucun calcul n’a encore été lancé.');
    }
  }
  async function launch() {
    if (!active) return;
    setComparison(null);
    setNotice('');
    const response = await perform({ operation: 'launch_variant_study', path, study: active });
    if (response?.variant_study_id) setChosen(response.variant_study_id);
  }
  async function resume() {
    if (!active) return;
    setComparison(null);
    const response = await perform({ operation: 'resume_variant_study', path, study: active });
    if (response?.variant_study_id) setChosen(response.variant_study_id);
  }
  async function compare() {
    if (!active) return;
    setComparison(null);
    setNotice('');
    const response = native
      ? await perform({ operation: 'variant_comparison', path, study: active, index_a: indexA, index_b: indexB })
      : previewPair
        ? { ...previewPair, views: [previewViews[`${active}:${indexA}`], previewViews[`${active}:${indexB}`]] }
        : undefined;
    if (response) {
      setComparison(response);
      setAmplification(0);
      setField('stress');
      setCamera(null);
      setSharedView({});
    }
  }
  async function exportStudy() {
    if (!active) return;
    const request = variantExportRequest({
      studyId: active,
      indexA,
      indexB,
      signature: typeof study?.result_signature_sha256 === 'string' ? study.result_signature_sha256 : undefined,
      contents,
      comparison,
      camera,
      field,
      amplification,
      localScale,
    });
    const parent = await open({ directory: true, multiple: false, title: 'Dossier parent de l’export du lot' });
    if (typeof parent !== 'string') return;
    const response = await perform({
      operation: 'export_variant_study',
      path,
      study: request.study,
      destination: parent + '/Epaisseurs-' + Date.now(),
      contents: request.contents,
      capture: request.capture,
    });
    if (response?.directory)
      setNotice(`Export ${request.contents === 'light' ? 'léger' : 'complet'} : ${response.directory}`);
  }
  function publish(owner: string, pose: { position: [number, number, number]; target: [number, number, number] }) {
    setCamera((current) => ({ ...pose, owner, revision: (current?.revision ?? 0) + 1 }));
  }
  const sharedMax =
    comparison?.superposition_allowed && !localScale ? (comparison.shared_stress_max_MPa ?? null) : null;
  const displayed = sortVariantRows(study?.variants ?? [], sortKey, sortDirection);
  return (
    <section className="variant-layout" aria-label="Comparaison des épaisseurs" data-comparison="f10">
      <div>
        <span className="eyebrow">MÊME TÔLE · PLUSIEURS ÉPAISSEURS</span>
        <h2>Comparer les épaisseurs</h2>
        <p className="helper">
          Panneau {panel}. La configuration active reste inchangée : chaque épaisseur a son cas figé et ses propres
          calculs. Mode scientifique : étude de convergence. Le calcul isolé est exploratoire.
        </p>
        {!native && (
          <p className="helper">Aperçu navigateur : lecture seule. Le worker natif prépare et calcule le lot.</p>
        )}
        {!configurationReady && (
          <p role="alert" className="view3d-warning">
            Enregistrez puis analysez vos réglages dans les onglets Configuration mécanique et Motif avant de préparer
            un lot. Les réglages non enregistrés ne sont jamais envoyés au calcul.
          </p>
        )}
        <Suspense fallback={null}>
          <MechanicalSolutionsPanel path={path} panel={panel} native={native} busy={busy} perform={perform} />
        </Suspense>
        {thicknesses.map((value, index) => (
          <label className="field" key={index}>
            <span>Épaisseur {index + 1}</span>
            <div>
              <input
                aria-label={`Épaisseur ${index + 1}`}
                type="number"
                min={0}
                step="any"
                value={Number.isFinite(value) ? value : ''}
                onChange={(event) => {
                  const next = [...thicknesses];
                  next[index] = event.target.valueAsNumber;
                  setThicknesses(next);
                }}
              />
              <small>mm</small>
            </div>
          </label>
        ))}
        <div className="form-pair">
          <button
            disabled={thicknesses.length >= 8}
            onClick={() => setThicknesses((values) => [...values, Number((values.at(-1) ?? 1) + 1)])}
          >
            Ajouter
          </button>
          <button disabled={thicknesses.length <= 2} onClick={() => setThicknesses((values) => values.slice(0, -1))}>
            Retirer
          </button>
        </div>
        {errors.map((error) => (
          <p className="helper" role="alert" key={error}>
            {error}
          </p>
        ))}
        <label className="field">
          <span>Solveur explicite</span>
          <select aria-label="Solveur du lot" value={solver} onChange={(event) => setSolver(event.target.value)}>
            <option value="aster">Code_Aster</option>
            <option value="calculix">CalculiX</option>
          </select>
        </label>
        <label className="field">
          <span>Mode</span>
          <select
            aria-label="Mode du lot"
            value={mode}
            onChange={(event) => setMode(event.target.value as 'study' | 'run')}
          >
            <option value="study">Étude de convergence</option>
            <option value="run">Calcul isolé exploratoire</option>
          </select>
        </label>
        <p className="helper">
          Coût maximal : {previewCost.variants} variantes × {previewCost.levels} niveau
          {previewCost.levels > 1 ? 'x' : ''} autorisé{previewCost.levels > 1 ? 's' : ''} = {previewCost.maximum} calcul
          {previewCost.maximum > 1 ? 's' : ''}. Limites solveur inchangées : {number(mechanical.resources.cpus)} CPU,{' '}
          {number(mechanical.resources.memory_mb)} Mio, {number(mechanical.resources.timeout_seconds)} s. Délai Gmsh
          distinct : {number(mechanical.mesh.timeout_seconds)} s.
        </p>
        <p className="helper">
          Appui : {supports[mechanical.support] ?? mechanical.support}. Pression {number(mechanical.loads.pressure_MPa)}{' '}
          MPa. Gravité [{mechanical.loads.gravity_m_s2.map((value: number) => number(value)).join(' ; ')}] m/s². E{' '}
          {number(mechanical.material.E_MPa)} MPa, ν {number(mechanical.material.poisson)}, ρ{' '}
          {number(mechanical.material.density_kg_m3)} kg/m³.{' '}
          {mechanical.material.yield_strength_MPa
            ? `fy ${number(mechanical.material.yield_strength_MPa)} MPa de ${number(mechanical.material.yield_thickness_min_mm)} à ${number(mechanical.material.yield_thickness_max_mm)} mm.`
            : 'fy non renseignée.'}
        </p>
        <button
          className="full"
          disabled={!native || blocked || !configurationReady || errors.length > 0}
          onClick={prepare}
        >
          Préparer le lot figé
        </button>
        <button
          className="primary full"
          disabled={!native || blocked || !active || study?.execution_status !== 'created'}
          onClick={launch}
        >
          Lancer les calculs
        </button>
        <button
          className="full"
          disabled={
            !native || blocked || !['partial', 'failed', 'cancelled', 'interrupted'].includes(study?.execution_status)
          }
          onClick={resume}
        >
          Reprendre explicitement
        </button>
        {panelStudies.length > 0 && (
          <label className="field">
            <span>Lot du panneau {panel}</span>
            <select
              aria-label="Lot d’épaisseurs"
              value={active}
              onChange={(event) => {
                setChosen(event.target.value);
                setComparison(null);
              }}
            >
              {panelStudies.map((item) => (
                <option value={item.id} key={item.id}>
                  {item.name ?? item.id} · {item.thicknesses_mm?.join(' / ')} mm · {item.solver} ·{' '}
                  {labels[item.execution_status] ?? item.execution_status}
                </option>
              ))}
            </select>
          </label>
        )}
        {studies.length > 0 && panelStudies.length === 0 && (
          <p className="helper">
            Aucun lot n’est enregistré pour le panneau {panel}. Les lots des autres panneaux restent dans le projet et
            ne sont pas affichés ici.
          </p>
        )}
        {notice && <p className="helper">{notice}</p>}
      </div>
      <div>
        {!study ? (
          <p className="helper">
            Préparez un lot pour figer la géométrie, les appuis et les charges. Le lancement est une action séparée.
          </p>
        ) : (
          <>
            {!contextCurrent && (
              <p className="view3d-warning">
                {unsaved
                  ? 'Les réglages affichés ne sont pas enregistrés.'
                  : study.configuration_matches_active === false
                    ? 'La géométrie ou les paramètres mécaniques ont changé depuis ce lot.'
                    : 'La correspondance avec la configuration active n’est pas établie.'}{' '}
                Le lot figé reste celui qui a été calculé.
              </p>
            )}
            <h2>{study.name ?? 'Lot d’épaisseurs'}</h2>
            <VariantNames
              key={`${active}:${study.identity?.version ?? 0}`}
              study={study}
              path={path}
              disabled={!native || blocked}
              perform={perform}
              onCopy={(id) => {
                setChosen(id);
                setComparison(null);
                setNotice('Copie indépendante préparée. Aucun résultat repris, aucun calcul lancé.');
              }}
            />
            <Identity study={study} />
            <p className="helper">
              Lot {study.id} · panneau calculé : {study.panel} · solveur : {study.solver}. Motif source :{' '}
              {study.identity?.origin?.source?.source?.original_name ?? 'origine historique non renseignée'}.{' '}
              {study.identity?.origin?.parent_study_id ? `Copie du lot ${study.identity.origin.parent_study_id}.` : ''}
            </p>
            <p className="helper">
              Exécution du lot : {labels[study.execution_status] ?? study.execution_status}. Lot complet :{' '}
              {study.batch_complete ? 'oui' : 'non'}. Vérification numérique : par variante. Qualification physique :
              non évaluée. {study.reason ?? ''}
            </p>
            {study.estimate && (
              <p className="helper">
                Coût figé à la préparation : {study.estimate.maximum_solver_runs} calculs au maximum,{' '}
                {study.estimate.solver_cpus} CPU, {study.estimate.solver_memory_mb} Mio,{' '}
                {study.estimate.solver_timeout_seconds} s solveur, {study.estimate.mesh_timeout_seconds} s maillage.
              </p>
            )}
            <p className="helper">
              {study.mode === 'run'
                ? 'Calculs isolés exploratoires : un contrôle élémentaire satisfaisant ne prouve pas la convergence du maillage.'
                : 'Études de convergence : les critères portent sur les déplacements. La convergence des maxima de contraintes n’est pas démontrée par ce statut.'}
            </p>
            <div className="variant-table-tools">
              <button type="button" aria-pressed={sortKey === 'stored'} onClick={() => onSort('stored')}>
                Ordre du lot
              </button>
              <p className="helper">
                Le tri lit les valeurs calculées. Une valeur absente reste absente et n’est pas traitée comme zéro.
                L’ordre enregistré du lot ne change pas.
              </p>
            </div>
            <div className="variant-table-wrap">
              <table className="variant-table" data-sort={sortKey} data-direction={sortDirection}>
                <caption className="sr-only">Variantes du lot, unités dans les en-têtes</caption>
                <thead>
                  <tr>
                    <th scope="col">Comparaison</th>
                    <SortHead column="name" sortKey={sortKey} direction={sortDirection} onSort={onSort} />
                    <SortHead column="thickness_mm" sortKey={sortKey} direction={sortDirection} onSort={onSort} />
                    <th scope="col">Exécution</th>
                    <SortHead column="mass_kg" sortKey={sortKey} direction={sortDirection} onSort={onSort} />
                    <SortHead column="reference_weight_N" sortKey={sortKey} direction={sortDirection} onSort={onSort} />
                    <SortHead
                      column="max_displacement_mm"
                      sortKey={sortKey}
                      direction={sortDirection}
                      onSort={onSort}
                    />
                    <SortHead column="min_uz_mm" sortKey={sortKey} direction={sortDirection} onSort={onSort} />
                    <SortHead column="max_uz_mm" sortKey={sortKey} direction={sortDirection} onSort={onSort} />
                    <SortHead column="max_von_mises_MPa" sortKey={sortKey} direction={sortDirection} onSort={onSort} />
                    <SortHead column="yield_ratio" sortKey={sortKey} direction={sortDirection} onSort={onSort} />
                    <th scope="col">{study.mode === 'run' ? 'Contrôles élémentaires' : 'Vérification de l’étude'}</th>
                    <SortHead column="solver_seconds" sortKey={sortKey} direction={sortDirection} onSort={onSort} />
                  </tr>
                </thead>
                <tbody>
                  {displayed.map((row: Data) => (
                    <tr
                      key={row.index}
                      data-variant={row.index}
                      className={[indexA === row.index ? 'is-a' : '', indexB === row.index ? 'is-b' : '']
                        .filter(Boolean)
                        .join(' ')}
                    >
                      <td>
                        <label>
                          <input
                            type="radio"
                            name="variant-a"
                            checked={indexA === row.index}
                            onChange={() => setIndexA(row.index)}
                            aria-label={`Variante A ${row.thickness_mm} mm`}
                          />{' '}
                          A
                        </label>{' '}
                        <label>
                          <input
                            type="radio"
                            name="variant-b"
                            checked={indexB === row.index}
                            onChange={() => setIndexB(row.index)}
                            aria-label={`Variante B ${row.thickness_mm} mm`}
                          />{' '}
                          B
                        </label>
                      </td>
                      <td className="variant-name">{variantDisplayName(row)}</td>
                      <td>{number(row.thickness_mm)}</td>
                      <td>
                        {labels[row.status] ?? row.status}
                        {row.reason ? ` — ${row.reason}` : ''}
                        {row.missing_reason && row.missing_reason !== row.reason ? ` — ${row.missing_reason}` : ''}
                      </td>
                      <td>{number(variantMetric(row, 'mass_kg'))}</td>
                      <td>{number(variantMetric(row, 'reference_weight_N'))}</td>
                      <td>{number(variantMetric(row, 'max_displacement_mm'), 5)}</td>
                      <td>{number(variantMetric(row, 'min_uz_mm'), 5)}</td>
                      <td>{number(variantMetric(row, 'max_uz_mm'), 5)}</td>
                      <td>{number(variantMetric(row, 'max_von_mises_MPa'))}</td>
                      <td title={row.yield_reason ?? ''}>{number(variantMetric(row, 'yield_ratio'))}</td>
                      <td>{labels[row.numerical_status] ?? row.numerical_status ?? '—'}</td>
                      <td>{number(row.solver_seconds)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <details>
              <summary>Méthodes d’extraction et limites matière</summary>
              {[...new Set((study.variants ?? []).map((r: Data) => r.stress_method).filter(Boolean))].map(
                (value: any) => (
                  <p className="helper" key={value}>
                    {value}
                  </p>
                ),
              )}
              {[...new Set((study.variants ?? []).map((r: Data) => r.yield_reason).filter(Boolean))].map(
                (value: any) => (
                  <p className="helper" key={value}>
                    {value}
                  </p>
                ),
              )}
            </details>
            <p className="helper">
              Temps solveur réellement enregistré, cumulé sur les niveaux retenus ; hors préparation géométrique,
              maillage et anciennes tentatives. « — » signifie indisponible. Poids de référence à 9,80665 m/s² ; aucune
              charge ajoutée.
            </p>
            <div className="variant-curves">
              <Curve title="Épaisseur → masse (kg)" rows={study.variants ?? []} metric="mass_kg" digits={4} />
              <Curve
                title="Épaisseur → déplacement maximal (mm)"
                rows={study.variants ?? []}
                metric="max_displacement_mm"
                digits={5}
              />
              <Curve
                title="Épaisseur → contrainte maximale (MPa)"
                rows={study.variants ?? []}
                metric="max_von_mises_MPa"
                digits={4}
              />
            </div>
            <div className="form-pair">
              <button disabled={(!native && !previewPair) || blocked || indexA === indexB} onClick={compare}>
                Comparer A et B
              </button>
              <label className="field">
                <span>Dossier exporté</span>
                <select
                  aria-label="Contenu du dossier exporté"
                  value={contents}
                  onChange={(event) => setContents(event.target.value as 'light' | 'complete')}
                >
                  <option value="light">Léger · cas, géométrie, tableau</option>
                  <option value="complete">Complet · avec les résultats retenus</option>
                </select>
              </label>
            </div>
            <button disabled={!native || blocked} onClick={exportStudy}>
              Exporter le dossier autonome
            </button>
            <p className="helper">
              Le dossier se relit sans le projet. Une capture n’est jointe que si une comparaison est affichée, et elle
              ne prouve pas la convergence. L’export garde la sélection du clic, même si A ou B change pendant le choix
              du dossier.
            </p>
            {comparisonResult && !comparison && (
              <p className="view3d-warning" role="status">
                La sélection ou les preuves du lot ont changé. Rechargez les résultats puis comparez à nouveau ; aucune
                ancienne vue n’est réutilisée.
                <button
                  disabled={!native || blocked}
                  onClick={() => {
                    setComparison(null);
                    void perform({ operation: 'open_project', path });
                  }}
                >
                  Actualiser les résultats
                </button>
              </p>
            )}
            {comparison && (
              <div className="variant-comparison">
                {comparison.superposition_allowed ? (
                  <>
                    <p className="helper">
                      {comparison.calculation_policy}{' '}
                      {field === 'stress'
                        ? localScale
                          ? comparison.local_scale_note
                          : comparison.shared_scale_note
                        : field === 'yield'
                          ? 'Rapport σ/fy : échelle fixe 0 à 2 dans les deux vues.'
                          : 'Affichage métal sans échelle de contraintes.'}{' '}
                      {comparison.yield_comparison_reason}
                    </p>
                    <label className="check">
                      <input
                        type="checkbox"
                        checked={localScale}
                        disabled={field !== 'stress'}
                        onChange={(event) => setLocalScale(event.target.checked)}
                      />
                      Échelle de contraintes locale, annoncée comme un choix d’affichage
                    </label>
                    <div className="view3d-options">
                      <button onClick={() => setAmplification(0)}>Non déformée · les deux vues</button>
                      <button onClick={() => setAmplification(1)}>Déformée réelle ×1 · les deux vues</button>
                    </div>
                    <div className="variant-views">
                      {comparison.views?.map((view: ViewData, position: number) => (
                        <View3DBoundary
                          key={`${active}:${study.result_signature_sha256}:${position}:${view.thickness_mm}`}
                          onExit={() => setComparison(null)}
                          exitLabel="Revenir au tableau des variantes"
                        >
                          <Suspense fallback={<div className="view3d-loading">Chargement de la vue…</div>}>
                            <section className="variant-view">
                              <h3>
                                {position === 0 ? 'A' : 'B'} ·{' '}
                                {study.variants.find((row: Data) => row.index === (position === 0 ? indexA : indexB))
                                  ?.name ?? 'Variante'}{' '}
                                · {number(view.thickness_mm)} mm
                              </h3>
                              <Plate3D
                                data={{ ...view, panel: study.panel, current: contextCurrent }}
                                unsaved={unsaved}
                                viewId={position === 0 ? 'A' : 'B'}
                                colorMaximum={sharedMax}
                                amplification={amplification}
                                onAmplification={setAmplification}
                                fieldValue={field}
                                onField={setField}
                                camera={camera}
                                shared={sharedView}
                                onShared={(change) => setSharedView((current) => ({ ...current, ...change }))}
                                onCamera={(pose) => publish(position === 0 ? 'A' : 'B', pose)}
                                yieldComparison={comparison.yield_comparison_allowed}
                              />
                            </section>
                          </Suspense>
                        </View3DBoundary>
                      ))}
                    </div>
                  </>
                ) : (
                  <div role="alert" data-refusal="superposition">
                    <strong>Superposition refusée</strong>
                    <ul>
                      {comparison.differences?.map((item: string) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                    <p className="helper">
                      Les variantes restent lisibles dans le tableau. Aucune échelle commune n’est appliquée.
                    </p>
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </section>
  );
}
