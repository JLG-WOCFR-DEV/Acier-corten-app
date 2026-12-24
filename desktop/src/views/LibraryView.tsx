import type { StudyName } from '../services/demoResources';
import type { MotifOptions } from '../motifProperties';
import type { Draft } from '../LocalProjects';
import { ActionIcon, IconButton } from '../ActionIcon';
import NearImage from '../NearImage';
import { readOptionalPreference, writeOptionalPreference } from '../services/preferencesStore';
import { lazy, Suspense, useEffect, useRef, useState, type CSSProperties } from 'react';
import { motifCatalog, motifImage } from '../motifLibrary';
import { motifPreviewStaysOpen, targetInsideDialog } from '../shellContract';
import type { Motif } from '../motifCatalog';
import { motifMass, motifOptionsValid } from '../motifProperties';
import { weightSettingsError } from '../weightSettings';
import {
  LIBRARY_FILTERS_KEY,
  activeFilters,
  densities,
  families,
  familyLabel,
  filterMotifs,
  filterProjects,
  inSection,
  initialLibraryQuery,
  libraryImport,
  libraryUse,
  motifInCollection,
  projectTraits,
  readLibraryFilters,
  saveLibraryFilters,
  usages,
  type DensityFilter,
  type LibraryCollection,
  type LibraryQuery,
  type PanelFilter,
  type UsageFilter,
} from '../motifLibraryQuery';
import '../motifGallery.css';

import CreationPreparations, { type CreationPreparation, type UnreadableCreation } from '../CreationPreparations';
// « Mes projets » opens on demand: kept out of the first screen.
/** « 1 panneau », « 3 panneaux ». */
const panelCount = (count: number) => (count > 1 ? `${count} panneaux` : '1 panneau');
const LocalProjects = lazy(() => import('../LocalProjects'));
export type { Draft } from '../LocalProjects';
export type LibrarySession = {
  query: LibraryQuery;
  ambience: boolean;
  thickness: number;
  density: number;
  selectedId: string | null;
};
export const initialLibrarySession = (): LibrarySession => ({
  query: readLibraryFilters(readOptionalPreference(LIBRARY_FILTERS_KEY)),
  ambience: false,
  thickness: 3,
  density: 7850,
  selectedId: null,
});
const collections: [LibraryCollection, string][] = [
  ['atelier', 'Atelier'],
  ['examples', 'Historiques'],
];

export default function LibraryView({
  native,
  busy,
  onPick,
  onOpen3D,
  onImport,
  onPrompt,
  onClose,
  drafts,
  preparations = [],
  unreadableCreations = [],
  unsaved = false,
  onOpenDraft,
  onDemo,
  onVariantDemo,
  onLimitsDemo,
  onStudy,
  onRefreshDrafts,
  perform,
  session,
  onSessionChange,
  projectsRequest = 0,
}: {
  /** Raised by « Projets » in the shell: each new value shows « Mes projets ». */
  projectsRequest?: number;
  session?: LibrarySession;
  onSessionChange?: (session: LibrarySession) => void;
  native: boolean;
  busy: boolean;
  onPick: (id: string, options: MotifOptions) => void;
  onOpen3D?: (motif: Motif, options: MotifOptions) => void;
  onImport: () => void;
  onPrompt?: () => void;
  onClose?: () => void;
  drafts: Draft[];
  preparations?: CreationPreparation[];
  unreadableCreations?: UnreadableCreation[];
  unsaved?: boolean;
  onOpenDraft: (path: string) => void;
  onDemo: () => void;
  onVariantDemo?: () => void;
  onLimitsDemo?: () => void;
  onStudy?: (name: StudyName) => void;
  onRefreshDrafts?: () => void;
  perform?: (payload: Record<string, any>) => Promise<Record<string, any> | undefined>;
}) {
  const [query, setQuery] = useState<LibraryQuery>(() => session?.query ?? initialLibraryQuery());
  const [ambience, setAmbience] = useState(session?.ambience ?? false);
  const [thickness, setThickness] = useState(session?.thickness ?? 3),
    [density, setDensity] = useState(session?.density ?? 7850);
  const options = { thickness_mm: thickness, density_kg_m3: density },
    weightError = onOpen3D
      ? weightSettingsError({ thickness, density, inclination: 0, support: 'clamped_bottom' })
      : null,
    valid = motifOptionsValid(options) && (native || !weightError);
  const mass = (row: Motif) => {
    const value = motifMass(row, options);
    return value === null ? 'Non disponible' : fmt(value) + ' kg';
  };
  const parameter = (value: number) => new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 6 }).format(value);
  const fmt = (value: number) => new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 }).format(value);
  function picture(row: Motif, detail = false) {
    const staged = ambience && row.source.endsWith('.svg');
    return (
      <div className={'motif-picture' + (staged ? ' is-scene' : '') + (detail ? ' is-detail' : '')}>
        <NearImage src={motifImage(row)} alt={(staged ? 'Ambiance schématique : ' : 'Découpe : ') + row.title} />
        {staged && (
          <span
            aria-hidden="true"
            className="scene-metal"
            style={
              {
                '--motif-aspect': (row.panelWidthMm * row.panels + (row.panels - 1) * 30) / row.panelHeightMm,
                '--motif-mask': `url("${motifImage(row)}")`,
              } as CSSProperties
            }
          />
        )}
      </div>
    );
  }
  const [selected, setSelected] = useState<Motif | null>(
    () => motifCatalog.entries.find((row) => row.id === session?.selectedId) ?? null,
  );
  const search = useRef<HTMLInputElement>(null);
  useEffect(() => {
    onSessionChange?.({ query, ambience, thickness, density, selectedId: selected?.id ?? null });
  }, [query, ambience, thickness, density, selected, onSessionChange]);
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    title.current?.focus({ preventScroll: true });
  }, []);
  useEffect(() => {
    writeOptionalPreference(LIBRARY_FILTERS_KEY, saveLibraryFilters(query));
  }, [query]);
  const projectsShown = useRef(projectsRequest);
  // Only « Projets » moves the keyboard to the list; its own button keeps it.
  const [focusProjects, setFocusProjects] = useState(projectsRequest);
  useEffect(() => {
    if (projectsShown.current === projectsRequest) return;
    projectsShown.current = projectsRequest;
    setQuery((current) => inSection(current, 'projects'));
    setSelected(null);
    setFocusProjects(projectsRequest);
  }, [projectsRequest]);
  const detailTitle = useRef<HTMLHeadingElement>(null),
    detailPanel = useRef<HTMLElement>(null),
    selectionReturn = useRef<HTMLElement | null>(null);
  function selectMotif(row: Motif) {
    selectionReturn.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setSelected(row);
  }
  function closeDetail() {
    setSelected(null);
    selectionReturn.current?.focus();
  }
  function revise(patch: Partial<LibraryQuery>) {
    setQuery((current) => ({ ...current, ...patch }));
    setSelected(null);
  }
  function resetQuery() {
    setQuery((current) => initialLibraryQuery(current.collection));
    setSelected(null);
  }
  function showSection(collection: LibraryCollection) {
    setFocusProjects(0);
    revise(inSection(query, collection));
  }
  useEffect(() => {
    if (!selected) return;
    detailTitle.current?.focus({ preventScroll: true });
    detailPanel.current?.scrollIntoView({ block: 'nearest' });
    function onKey(event: KeyboardEvent) {
      if (
        motifPreviewStaysOpen(event.key, event.altKey, event.ctrlKey, event.metaKey, targetInsideDialog(event.target))
      )
        return;
      event.preventDefault();
      event.stopPropagation();
      closeDetail();
    }
    window.addEventListener('keydown', onKey, true);
    return () => window.removeEventListener('keydown', onKey, true);
  }, [selected]);
  // The browser preview has no projects.
  const section = !native && query.collection === 'projects' ? 'atelier' : query.collection;
  const shownQuery = inSection(query, section);
  const entries = filterMotifs(motifCatalog.entries, shownQuery);
  const projects = filterProjects(drafts, motifCatalog.entries, shownQuery);
  const inProjects = section === 'projects';
  const pending = preparations.length + unreadableCreations.length;
  const found = inProjects ? projects.length : entries.length;
  const sections: [LibraryCollection, string, boolean][] = [
    ...(native ? ([['projects', 'Mes projets', inProjects]] as [LibraryCollection, string, boolean][]) : []),
    ['atelier', 'Collection', section === 'atelier' || section === 'examples'],
    ['technical', 'Cas techniques', section === 'technical'],
  ];
  // The other sections announce what the same search finds there.
  function sectionCount(id: LibraryCollection, current: boolean) {
    if (current) return found;
    const there = inSection(query, id);
    return id === 'projects'
      ? filterProjects(drafts, motifCatalog.entries, there).length
      : filterMotifs(motifCatalog.entries, there).length;
  }
  const availableFamilies = [
    ...new Set<string>(
      inProjects
        ? drafts.map((row) => projectTraits(row, motifCatalog.entries).family ?? 'unknown')
        : motifCatalog.entries.filter((row) => motifInCollection(row, section)).map((row) => row.family),
    ),
  ];
  const filters = activeFilters(shownQuery);
  const useAction = libraryUse(native);
  const shown = selected && entries.some((row) => row.id === selected.id) ? selected : null;
  return (
    <main className="motif-library" data-library="f05" data-collection={section}>
      <header className="library-heading">
        <div>
          <h1 ref={title} tabIndex={-1}>
            Bibliothèque
          </h1>
          <p>
            {onOpen3D
              ? 'Ouvrez un motif en 3D et calculez sa déformation sous son poids propre.'
              : 'Un motif, votre fichier ou une idée.'}
          </p>
        </div>
        <div className="library-actions">
          {onClose && (
            <button onClick={onClose}>
              <ActionIcon name="back" />
              Retour à l’atelier
            </button>
          )}
        </div>
      </header>
      <nav className="library-entrypoints" aria-label="Commencer un motif">
        <button
          onClick={() => {
            if (section !== 'atelier') showSection('atelier');
            search.current?.scrollIntoView({ block: 'nearest' });
            search.current?.focus();
          }}
        >
          <ActionIcon name="library" />
          <span>
            Motif existant<small>Parcourir la collection</small>
          </span>
        </button>
        <button data-action="import" disabled={!native || busy} onClick={onImport}>
          <ActionIcon name="import" />
          <span>
            {libraryImport.label}
            <small>{native ? 'Choisir ou déposer un SVG, un DXF ou une image' : 'Dans l’application installée'}</small>
          </span>
        </button>
        {onPrompt && (
          <button disabled={busy} onClick={onPrompt}>
            <ActionIcon name="prompt" />
            <span>
              Décrire une idée<small>Copier-coller avec ChatGPT</small>
            </span>
          </button>
        )}
      </nav>
      <div className="library-sections" role="group" aria-label="Rubriques de la bibliothèque">
        {sections.map(([id, label, current]) => (
          <button key={id} aria-pressed={current} onClick={() => current || showSection(id)}>
            {label} <span>{sectionCount(id, current)}</span>
          </button>
        ))}
        {pending > 0 && !inProjects && (
          <button onClick={() => showSection('projects')}>
            {pending > 1 ? `${pending} créations à terminer` : '1 création à terminer'}
          </button>
        )}
      </div>
      <div className="library-toolbar">
        <label className="library-search">
          <ActionIcon name="search" />
          <span className="sr-only">Rechercher</span>
          <input
            ref={search}
            type="search"
            placeholder={inProjects ? 'Rechercher un projet' : 'Rechercher un motif'}
            value={query.name}
            onChange={(event) => revise({ name: event.target.value })}
          />
        </label>
        <details className="library-filters">
          <summary>Filtres{filters > 0 && ` · ${filters}`}</summary>
          <div>
            <label>
              Famille
              <select
                aria-label="Famille"
                value={availableFamilies.includes(shownQuery.family) ? shownQuery.family : 'all'}
                onChange={(event) => revise({ family: event.target.value })}
              >
                <option value="all">Toutes</option>
                {availableFamilies.map((key) => (
                  <option key={key} value={key}>
                    {key === 'unknown' ? 'Inconnue' : families[key as Motif['family']]}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Panneaux
              <select
                aria-label="Nombre de panneaux"
                value={String(query.panels)}
                onChange={(event) =>
                  revise({ panels: (event.target.value === 'all' ? 'all' : Number(event.target.value)) as PanelFilter })
                }
              >
                <option value="all">Tous</option>
                <option value="1">1</option>
                <option value="2">2</option>
                <option value="3">3</option>
              </select>
            </label>
            <label>
              Ajour
              <select
                aria-label="Ajour"
                value={query.density}
                onChange={(event) => revise({ density: event.target.value as DensityFilter })}
              >
                {densities.map(([id, label]) => (
                  <option key={id} value={id}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Usage
              <select
                aria-label="Usage"
                value={query.usage}
                onChange={(event) => revise({ usage: event.target.value as UsageFilter })}
              >
                {usages.map(([id, label]) => (
                  <option key={id} value={id}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            {(section === 'atelier' || section === 'examples') && (
              <div role="group" aria-label="Collection">
                {collections.map(([id, label]) => (
                  <button key={id} aria-pressed={section === id} onClick={() => showSection(id)}>
                    {label}
                  </button>
                ))}
              </div>
            )}
            <p className="helper">Le repère de 45 % d’ajour est provisoire. Il trie, il ne valide pas un usage.</p>
          </div>
        </details>
        {filters > 0 && (
          <button onClick={resetQuery}>
            <ActionIcon name="reset" />
            Effacer les filtres
          </button>
        )}
        {!inProjects && (
          <details className="library-display">
            <summary>Affichage</summary>
            <div className="library-preview-options" role="group" aria-label="Présentation des motifs">
              <button aria-pressed={!ambience} onClick={() => setAmbience(false)}>
                Silhouettes
              </button>
              <button aria-pressed={ambience} onClick={() => setAmbience(true)}>
                En situation
              </button>
            </div>
          </details>
        )}
        <span aria-live="polite">
          {found} {inProjects ? 'projet' : 'motif'}
          {found > 1 ? 's' : ''}
        </span>
      </div>
      {!valid && !inProjects && (
        <p role="alert" className="library-settings-issue">
          {weightError ?? 'Corrigez les valeurs dans Épaisseur et masse.'}
        </p>
      )}
      {!inProjects && (
        <div className="library-secondary">
          <span className="library-mass-basis">
            Masses estimées à {Number.isFinite(thickness) ? parameter(thickness) : '—'} mm
          </span>
          <details className="library-material">
            <summary>Épaisseur et masse</summary>
            <label>
              Épaisseur (mm)
              <input
                aria-label="Épaisseur dans la bibliothèque"
                type="number"
                min={!native && onOpen3D ? '0.5' : '0.000001'}
                max={!native && onOpen3D ? '12' : undefined}
                step="any"
                value={Number.isFinite(thickness) ? thickness : ''}
                onChange={(event) => setThickness(event.target.valueAsNumber)}
              />
            </label>
            <label>
              Masse volumique (kg/m³)
              <input
                aria-label="Masse volumique dans la bibliothèque"
                type="number"
                min={!native && onOpen3D ? '1000' : '0.000000000001'}
                max={!native && onOpen3D ? '12000' : undefined}
                step="any"
                value={Number.isFinite(density) ? density : ''}
                onChange={(event) => setDensity(event.target.valueAsNumber)}
              />
            </label>
            <button
              onClick={() => {
                setThickness(3);
                setDensity(7850);
              }}
            >
              <ActionIcon name="reset" />
              Réinitialiser
            </button>
            <p>
              {ambience
                ? 'Ambiance schématique, silhouette issue du SVG exact.'
                : 'Noir : métal conservé · clair : ajourage.'}{' '}
              7 850 kg/m³ par défaut. Modifier la densité ne sélectionne pas une nuance ni sa résistance. Ces valeurs
              seront conservées dans votre nouvelle copie.
            </p>
            {!valid && (
              <p role="alert">
                Saisissez une épaisseur et une masse volumique positives et finies. La création est indisponible tant
                que ces valeurs sont invalides.
              </p>
            )}
          </details>
          {!native && (
            <details className="library-examples">
              <summary>Démonstrations</summary>
              <div>
                <button onClick={onDemo}>Voir un projet de démonstration</button>
                {onVariantDemo && <button onClick={onVariantDemo}>Comparer des épaisseurs · démo</button>}
                {onLimitsDemo && <button onClick={onLimitsDemo}>Calculs mécaniques · démo</button>}
              </div>
              <p>Résultats conservés en lecture seule, indépendants de votre projet.</p>
            </details>
          )}
        </div>
      )}
      {section === 'technical' && (
        <p className="library-notice">
          Cas de référence et défauts volontaires pour tester les contrôles. Ces exemples ne constituent pas des modèles
          prêts à fabriquer.
        </p>
      )}
      {section === 'technical' && onStudy && (
        <div className="library-studies" role="group" aria-label="Études conservées, en lecture seule">
          <span>Études en lecture seule</span>
          <button onClick={() => onStudy('bambou-renforce')}>Bambou renforcé · matière et debug 3D</button>
          <button onClick={() => onStudy('poids-bambou-ramures')}>Bambou et ramures · comparer la flexion</button>
          <button onClick={() => onStudy('treillis')}>Treillis · flexion sous son poids</button>
          <button onClick={() => onStudy('ramures')}>Ramures · étude et vue 3D</button>
        </div>
      )}
      {section === 'examples' && (
        <p className="library-notice">Exemples historiques, à part de la collection atelier.</p>
      )}
      {found === 0 && (!inProjects || drafts.length > 0) && (
        <p className="library-empty" role="status">
          {inProjects ? 'Aucun projet' : 'Aucun motif'} pour cette recherche.{' '}
          <button onClick={resetQuery}>
            <ActionIcon name="reset" />
            Remettre à zéro
          </button>
        </p>
      )}
      <div className={'library-content' + (shown ? ' has-selection' : '')}>
        <ul className="motif-grid">
          {entries.map((row) => (
            <li key={row.id}>
              <article className={'motif-card' + (shown?.id === row.id ? ' is-selected' : '')}>
                <button
                  className="motif-image-button"
                  aria-label={`Voir ${row.title}, ${panelCount(row.panels)}`}
                  aria-pressed={shown?.id === row.id}
                  onClick={() => selectMotif(row)}
                >
                  {picture(row)}
                  <span>{panelCount(row.panels)}</span>
                </button>
                <div className="motif-caption">
                  <h2>{row.title}</h2>
                  <span>
                    {familyLabel(row.family)} · {row.panelWidthMm} × {row.panelHeightMm} mm
                    {row.panels > 1 ? ' / panneau' : ''}
                  </span>
                  <span className="motif-properties">
                    {!row.reference
                      ? 'Ajour et masse inconnus'
                      : `Ajour ${fmt(row.reference.openAreaPercent)} % · ` +
                        (valid ? `${mass(row)} estimés${row.panels > 1 ? ' au total' : ''}` : 'masse à recalculer')}
                  </span>
                  <button
                    data-action="use"
                    disabled={busy || ((native || !!onOpen3D) && !valid)}
                    onClick={() =>
                      native ? onPick(row.id, options) : onOpen3D ? onOpen3D(row, options) : selectMotif(row)
                    }
                  >
                    {!native && onOpen3D ? 'Ouvrir en 3D' : useAction.label}{' '}
                    <ActionIcon name={native ? 'create' : 'next'} />
                  </button>
                </div>
              </article>
            </li>
          ))}
        </ul>
        {shown && (
          <aside ref={detailPanel} className="motif-detail" aria-label={'Aperçu de ' + shown.title}>
            <div className="detail-heading">
              <h2 ref={detailTitle} tabIndex={-1}>
                {shown.title}
              </h2>
              <IconButton onClick={closeDetail} label="Fermer l’aperçu" icon="close" />
            </div>
            {picture(shown, true)}
            <dl>
              <dt>Famille</dt>
              <dd>{familyLabel(shown.family)}</dd>
              <dt>Dimensions</dt>
              <dd>
                {shown.panelWidthMm} × {shown.panelHeightMm} mm
              </dd>
              <dt>Panneaux</dt>
              <dd>{shown.panels}</dd>
              {shown.mounting && (
                <>
                  <dt>Pose</dt>
                  <dd>
                    Planté au sol, pique de {shown.mounting.embedmentMm} mm ; référence à{' '}
                    {fmt(shown.reference?.thicknessMm ?? 0)} mm
                  </dd>
                </>
              )}
              {!shown.reference && (
                <>
                  <dt>Ajour et masse</dt>
                  <dd>Inconnus</dd>
                </>
              )}
              {shown.reference && (
                <>
                  <dt>Ajour</dt>
                  <dd>{fmt(shown.reference.openAreaPercent)} %</dd>
                  <dt>Masse</dt>
                  <dd>{mass(shown)}</dd>
                  <dt>Épaisseur</dt>
                  <dd>{valid ? parameter(thickness) : '—'} mm</dd>
                  <dt>Densité</dt>
                  <dd>{valid ? parameter(density) : '—'} kg/m³</dd>
                </>
              )}
            </dl>
            <div className="detail-scroll">
              <p>{shown.summary}</p>
              <details>
                <summary>Détails du motif</summary>
                {shown.reference && (
                  <p className="detail-note">
                    Masse estimée par surface de métal × épaisseur × densité, hors cadre et fixations. La surface et
                    l’ajourage proviennent de la géométrie de référence aux dimensions indiquées ; ils sont à recalculer
                    après modification du dessin ou des dimensions. Géométrie de référence :{' '}
                    {shown.reference.geometryStatus === 'checked_in_supported_scope'
                      ? 'contrôles passés'
                      : 'à examiner'}
                    . DXF relu : {shown.reference.dxfRoundtrip ? 'concordant' : 'non vérifié'}. La découpe reste à
                    confirmer avec l’atelier.
                  </p>
                )}
                <p className="detail-note">
                  Motif original du projet, sans validation mécanique. La vue d’ambiance ne représente ni un cadre
                  calculé ni un montage qualifié.
                </p>
              </details>
            </div>
            {native && onOpen3D && (
              <>
                <button disabled={busy || !!weightError} onClick={() => onOpen3D(shown, options)}>
                  Aperçu rapide poids propre
                </button>
                {valid && weightError && <p className="helper">Aperçu 3D · {weightError}</p>}
              </>
            )}
            {native ? (
              <button
                className="primary"
                data-action="use"
                disabled={busy || !valid}
                onClick={() => onPick(shown.id, options)}
              >
                <ActionIcon name="create" />
                {useAction.label}
              </button>
            ) : onOpen3D ? (
              <button className="primary" disabled={busy || !valid} onClick={() => onOpen3D(shown, options)}>
                Ouvrir en 3D · poids propre
              </button>
            ) : (
              <p className="detail-note detail-action">Création de projet disponible dans l’application installée.</p>
            )}
          </aside>
        )}
      </div>
      {!inProjects && (
        <details className="library-footnote">
          <summary>À propos des motifs</summary>
          <p>
            Motifs originaux du projet. Utiliser un motif crée une copie locale ; les contrôles restent à examiner avec
            l’atelier.
          </p>
        </details>
      )}
      {inProjects && (
        <CreationPreparations
          preparations={preparations}
          unreadable={unreadableCreations}
          busy={busy}
          unsaved={unsaved}
          perform={perform}
          onRefresh={onRefreshDrafts}
        />
      )}
      {inProjects && (
        <Suspense fallback={<p role="status">Chargement des projets…</p>}>
          <LocalProjects
            focusRequest={focusProjects}
            drafts={drafts}
            shown={projects}
            busy={busy}
            onOpen={onOpenDraft}
            onRefresh={onRefreshDrafts}
            perform={perform}
          />
        </Suspense>
      )}
    </main>
  );
}
