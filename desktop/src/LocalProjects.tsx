import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react';
import './localProjects.css';
import { readingLabel } from './imageReading';
import { useNear } from './NearImage';
import { motifCatalog, motifImage } from './motifLibrary';
import { familyLabel, projectMotif, projectTraits } from './motifLibraryQuery';
import { projectDamage } from './projectDamage';
import { isNativeDesktop } from './services/desktopService';
import { createNativeWorkerTransport } from './services/nativeWorker';
import { createProjectDrawingReader } from './services/projectDrawings';
import type { WorkerData, WorkerTransport } from './workerSession';
// Shown only once two projects are selected: kept out of the main bundle.
const ProjectResultsComparison = lazy(() => import('./ProjectResultsComparison'));

type Fields = Record<string, string | number | boolean | number[] | null>;
export type Draft = {
  path: string;
  name: string;
  state: 'ready' | 'recoverable' | 'incomplete';
  error?: string;
  summary?: {
    updated_utc?: string;
    source_name: string;
    source_sha256: string;
    origin_name?: string | null;
    catalog_id?: string | null;
    open_area_percent?: number | null;
    revision: string | null;
    dirty: boolean;
    settings: Fields;
    raster: Fields;
    material: Fields;
    support: string;
    loads: Fields;
  };
};
const supports: Record<string, string> = {
  clamped_bottom: 'Bord inférieur encastré',
  clamped_perimeter: 'Pourtour encastré',
  simply_supported_perimeter: 'Pourtour simplement appuyé',
};
const fields: [string, (s: NonNullable<Draft['summary']>) => unknown][] = [
  ['Source importée', (s) => s.source_name],
  ['Empreinte de la source importée', (s) => s.source_sha256],
  ['Origine de la variante', (s) => s.origin_name],
  ['Révision géométrique', (s) => s.revision],
  ['Analyse de la configuration', (s) => (s.dirty ? 'À refaire' : 'Enregistrée · contrôles à consulter')],
  ['Largeur / panneau (mm)', (s) => s.settings.panel_width_mm],
  ['Hauteur / panneau (mm)', (s) => s.settings.panel_height_mm],
  ['Nombre de panneaux', (s) => s.settings.panels],
  ['Intervalle (mm)', (s) => s.settings.gap_mm],
  ['Épaisseur (mm)', (s) => s.settings.thickness_mm],
  ['Matériau expérimental', (s) => s.material.name],
  ['Module E (MPa)', (s) => s.material.E_MPa],
  ['Coefficient de Poisson', (s) => s.material.poisson],
  ['Masse volumique mécanique (kg/m³)', (s) => s.material.density_kg_m3],
  ['Masse volumique géométrique (kg/m³)', (s) => s.settings.density_kg_m3],
  ['Limite élastique renseignée (MPa)', (s) => s.material.yield_strength_MPa],
  ['Source de la limite élastique', (s) => s.material.yield_strength_source],
  ['Épaisseur minimale de validité (mm)', (s) => s.material.yield_thickness_min_mm],
  ['Épaisseur maximale de validité (mm)', (s) => s.material.yield_thickness_max_mm],
  ['Appui', (s) => supports[s.support] ?? s.support],
  ['Pression signée (MPa)', (s) => s.loads.pressure_MPa],
  ['Gravité X, Y, Z (m/s²)', (s) => s.loads.gravity_m_s2],
  ['Usage de la charge', (s) => s.loads.application],
  ['Cycles renseignés', (s) => s.loads.cycles],
  ['Profil atelier', (s) => s.settings.profile_name],
  ['Tolérance géométrique (mm)', (s) => s.settings.tolerance_mm],
  ['Alerte pont (mm)', (s) => s.settings.ligament_alert_mm],
  ['Alerte trou (mm)', (s) => s.settings.hole_alert_mm],
  ['Lecture de l’image', (s) => readingLabel(s.raster.reading)],
  ['Seuil image', (s) => s.raster.threshold],
  ['Image inversée', (s) => s.raster.invert],
];
function display(value: unknown): string {
  if (value === null || value === undefined) return 'Non renseigné';
  if (typeof value === 'boolean') return value ? 'Oui' : 'Non';
  if (typeof value === 'number')
    return Number.isFinite(value)
      ? new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 12 }).format(value)
      : 'Non renseigné';
  if (Array.isArray(value)) return value.map(display).join(' ; ');
  return String(value);
}
const percent = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 });
/** The panels as they were last cut, side by side. Black is metal, like the collection. */
function ProjectPicture({
  row,
  drawing,
  onNear,
}: {
  row: Draft;
  drawing: WorkerData | null | undefined;
  onNear: () => void;
}) {
  const box = useRef<HTMLDivElement>(null);
  const near = useNear(box);
  const images: string[] = useMemo(
    () => (drawing?.panels ?? []).map((svg: string) => 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg)),
    [drawing],
  );
  const analysed = !!row.summary?.revision;
  const motif = analysed ? null : projectMotif(row, motifCatalog.entries);
  useEffect(() => {
    if (near && analysed && drawing === undefined) onNear();
  }, [near, analysed, drawing]);
  const text = !row.summary
    ? 'Dessin inconnu'
    : motif
      ? 'Motif d’origine, à analyser'
      : !analysed
        ? 'Dessin à analyser'
        : drawing === undefined
          ? 'Lecture…'
          : !images.length
            ? 'Aperçu indisponible'
            : drawing?.current
              ? ''
              : 'Avant les derniers réglages';
  return (
    <div ref={box} className="project-picture">
      <span className="project-panels">
        {motif && near ? (
          <img src={motifImage(motif)} alt={'Découpe : ' + row.name} />
        ) : (
          images.map((url, i) => (
            <img key={i} src={url} alt={'Découpe : ' + row.name + (images.length > 1 ? `, panneau ${i + 1}` : '')} />
          ))
        )}
      </span>
      {text && <small>{text}</small>}
    </div>
  );
}
export default function LocalProjects({
  drafts,
  shown = drafts,
  drawingTransport,
  focusRequest = 0,
  busy,
  onOpen,
  onRefresh,
  perform,
}: {
  drafts: Draft[];
  /** Those the search keeps, in its order. */
  shown?: Draft[];
  drawingTransport?: WorkerTransport;
  /** « Projets » in the shell asks for the keyboard to land here. */
  focusRequest?: number;
  busy: boolean;
  onOpen: (path: string) => void;
  onRefresh?: () => void;
  perform?: (payload: Record<string, any>) => Promise<Record<string, any> | undefined>;
}) {
  const [selected, setSelected] = useState<string[]>([]),
    [onlyDifferences, setOnlyDifferences] = useState(true);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (focusRequest) heading.current?.focus();
  }, [focusRequest]);
  // Kept by revision: a project analysed again shows its new drawing.
  const [drawings, setDrawings] = useState<Record<string, WorkerData | null>>({});
  const drawingKey = (row: Draft) =>
    JSON.stringify([row.path, row.summary?.revision, row.summary?.dirty, row.summary?.updated_utc]);
  const reader = useRef<ReturnType<typeof createProjectDrawingReader> | null>(null);
  const readable = !!drawingTransport || isNativeDesktop();
  const asked = useRef(new Map<string, string>());
  useEffect(
    () => () => {
      reader.current?.dispose();
      reader.current = null;
    },
    [],
  );
  function readDrawing(row: Draft) {
    asked.current.set(row.path, drawingKey(row));
    reader.current ??= createProjectDrawingReader(drawingTransport ?? createNativeWorkerTransport(), (path, value) => {
      const key = asked.current.get(path);
      if (key) setDrawings((current) => ({ ...current, [key]: value }));
    });
    reader.current.request(row.path);
  }
  const chosen = drafts.filter((row) => selected.includes(row.path) && row.summary && row.state === 'ready');
  function toggle(path: string) {
    setSelected(
      chosen.some((row) => row.path === path)
        ? chosen.filter((row) => row.path !== path).map((row) => row.path)
        : [...chosen.map((row) => row.path), path],
    );
  }
  return (
    <section className="library-drafts" aria-labelledby="local-projects-title">
      <div className="local-projects-heading">
        <h2 ref={heading} id="local-projects-title" tabIndex={-1}>
          Mes projets et variantes
        </h2>
        {onRefresh && (
          <button disabled={busy} onClick={onRefresh}>
            Actualiser les projets
          </button>
        )}
      </div>
      <p>Choisissez deux projets pour comparer leurs réglages enregistrés. Aucun calcul n’est lancé.</p>
      {!drafts.length ? (
        <p>Vos copies apparaîtront ici automatiquement.</p>
      ) : (
        <ul>
          {shown.map((row) => {
            const damage = row.state === 'incomplete' ? projectDamage(row.error ?? '') : null;
            return (
              <li key={row.path}>
                <ProjectPicture
                  key={drawingKey(row)}
                  row={row}
                  drawing={readable ? drawings[drawingKey(row)] : null}
                  onNear={() => readDrawing(row)}
                />
                <div>
                  <strong>{row.name}</strong>
                  <small>
                    {row.state === 'recoverable'
                      ? 'Création interrompue · copie récupérable'
                      : (damage?.state ?? 'Copie enregistrée localement')}
                  </small>
                  {row.summary && (
                    <>
                      <p className="local-project-properties">
                        {familyLabel(projectTraits(row, motifCatalog.entries).family)} ·{' '}
                        {typeof row.summary.open_area_percent === 'number'
                          ? `ajour ${percent.format(row.summary.open_area_percent)} %`
                          : 'ajour inconnu'}
                        <br />
                        {display(row.summary.settings.thickness_mm)} mm · {display(row.summary.material.name)}
                        <br />
                        {display(row.summary.settings.panels)}{' '}
                        {Number(row.summary.settings.panels) > 1 ? 'panneaux' : 'panneau'} ·{' '}
                        {display(row.summary.settings.panel_width_mm)} × {display(row.summary.settings.panel_height_mm)}{' '}
                        mm
                      </p>
                      {row.summary.origin_name && <small>Variante de {row.summary.origin_name}</small>}
                    </>
                  )}
                  {damage && <p>{damage.next}</p>}
                  <details>
                    <summary>Source et emplacement</summary>
                    {row.summary && (
                      <>
                        <p>
                          Source importée : {row.summary.source_name}
                          <br />
                          Révision : {row.summary.revision ?? 'Non analysée'}
                          <br />
                          {row.summary.dirty ? 'Analyse à refaire.' : 'Analyse enregistrée ; consulter ses contrôles.'}
                        </p>
                        <p>État enregistré : {row.summary.updated_utc ?? 'Date non renseignée'}</p>
                      </>
                    )}
                    <code>{row.path}</code>
                    {row.error && <p>Cause : {row.error}</p>}
                  </details>
                </div>
                <div className="local-project-actions">
                  <label>
                    <input
                      type="checkbox"
                      checked={chosen.some((item) => item.path === row.path)}
                      disabled={
                        busy ||
                        row.state !== 'ready' ||
                        !row.summary ||
                        (chosen.length === 2 && !chosen.some((item) => item.path === row.path))
                      }
                      onChange={() => toggle(row.path)}
                    />
                    Comparer {row.name}
                  </label>
                  <button
                    disabled={busy}
                    onClick={() => onOpen(row.path)}
                    aria-label={(damage?.action ?? 'Reprendre') + ' ' + row.name}
                  >
                    {damage?.action ?? 'Reprendre'}
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
      <p role="status">{chosen.length} / 2 projets sélectionnés</p>
      {chosen.length === 2 && (
        <div className="project-configuration-comparison">
          <h3>Comparaison des réglages</h3>
          <p>
            Les différences sont signalées dans la première colonne. Ce tableau ne compare ni les géométries corrigées
            ni les résultats mécaniques ; il ne conclut pas à leur compatibilité.
          </p>
          <label className="project-difference-filter">
            <input
              type="checkbox"
              checked={onlyDifferences}
              onChange={(event) => setOnlyDifferences(event.target.checked)}
            />
            Afficher uniquement les différences
          </label>
          <div
            className="project-comparison-scroll"
            tabIndex={0}
            role="region"
            aria-label="Tableau des réglages comparés"
          >
            <table>
              <caption>
                {chosen[0].name} / {chosen[1].name}
              </caption>
              <thead>
                <tr>
                  <th scope="col">Réglage</th>
                  {chosen.map((row, i) => (
                    <th scope="col" key={row.path}>
                      {i === 0 ? 'A' : 'B'} · {row.name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {fields.map(([label, get]) => {
                  const values = chosen.map((row) => get(row.summary!));
                  const differs = JSON.stringify(values[0] ?? null) !== JSON.stringify(values[1] ?? null);
                  if (onlyDifferences && !differs) return null;
                  return (
                    <tr key={label} className={differs ? 'is-different' : ''}>
                      <th scope="row">
                        {label}
                        {differs && <small>Différent</small>}
                      </th>
                      {values.map((value, i) => (
                        <td key={i}>{display(value)}</td>
                      ))}
                    </tr>
                  );
                })}
                {onlyDifferences &&
                  !fields.some(
                    ([, get]) =>
                      JSON.stringify(get(chosen[0].summary!) ?? null) !==
                      JSON.stringify(get(chosen[1].summary!) ?? null),
                  ) && (
                    <tr>
                      <td colSpan={3}>
                        Aucune différence parmi les réglages affichables. Les géométries corrigées et les résultats ne
                        sont pas comparés.
                      </td>
                    </tr>
                  )}
              </tbody>
            </table>
          </div>
          <button onClick={() => setSelected([])}>Effacer la sélection</button>
        </div>
      )}
      {chosen.length === 2 && perform && (
        <Suspense fallback={<p role="status">Chargement de la comparaison des résultats…</p>}>
          <ProjectResultsComparison
            key={JSON.stringify(chosen.map((row) => [row.path, row.summary?.updated_utc]))}
            paths={chosen.map((row) => row.path)}
            busy={busy}
            perform={perform}
          />
        </Suspense>
      )}
    </section>
  );
}
