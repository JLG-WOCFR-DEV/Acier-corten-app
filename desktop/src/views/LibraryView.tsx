import type { LibraryCollection } from '../motifLibraryQuery';
import type { MotifOptions } from '../motifProperties';
import type { Draft } from '../LocalProjects';
import { ActionIcon, IconButton } from '../ActionIcon';
import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { motifCatalog, motifImage } from '../motifLibrary';
import { motifPreviewStaysOpen, targetInsideDialog } from '../shellContract';
import type { Motif } from '../motifCatalog';
import { motifMass, motifOptionsValid } from '../motifProperties';
import {
  filterMotifs,
  initialLibraryQuery,
  libraryImport,
  libraryUse,
  motifInCollection,
  type LibraryQuery,
  type PanelFilter,
} from '../motifLibraryQuery';
import '../motifGallery.css';

import LocalProjects from '../LocalProjects';
export type { Draft } from '../LocalProjects';
const families: Record<Motif['family'], string> = {
  botanical: 'Végétal',
  geometric: 'Géométrique',
  linear: 'Lignes',
  triptych: 'Triptyque',
  reference: 'Référence',
};
const collections: [LibraryCollection, string][] = [
  ['atelier', 'Atelier'],
  ['examples', 'Historiques'],
];

export default function LibraryView({
  native,
  busy,
  onPick,
  onImport,
  onPrompt,
  onClose,
  drafts,
  onOpenDraft,
  onDemo,
  onVariantDemo,
  onRamuresDemo,
  onRefreshDrafts,
  perform,
}: {
  native: boolean;
  busy: boolean;
  onPick: (id: string, options: MotifOptions) => void;
  onImport: () => void;
  onPrompt?: () => void;
  onClose?: () => void;
  drafts: Draft[];
  onOpenDraft: (path: string) => void;
  onDemo: () => void;
  onVariantDemo?: () => void;
  onRamuresDemo?: () => void;
  onRefreshDrafts?: () => void;
  perform?: (payload: Record<string, any>) => Promise<Record<string, any> | undefined>;
}) {
  const [query, setQuery] = useState<LibraryQuery>(initialLibraryQuery);
  const [ambience, setAmbience] = useState(false);
  const [thickness, setThickness] = useState(3),
    [density, setDensity] = useState(7850);
  const options = { thickness_mm: thickness, density_kg_m3: density },
    valid = motifOptionsValid(options);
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
        <img
          src={motifImage(row)}
          alt={(staged ? 'Ambiance schématique : ' : 'Découpe : ') + row.title}
          loading="lazy"
        />
        {staged && (
          <span
            aria-hidden="true"
            className="scene-metal"
            style={
              {
                '--motif-aspect': (row.panelWidthMm * row.panels + (row.panels - 1) * 30) / row.panelHeightMm,
                maskImage: `url("${motifImage(row)}")`,
                WebkitMaskImage: `url("${motifImage(row)}")`,
              } as CSSProperties
            }
          />
        )}
      </div>
    );
  }
  const [selected, setSelected] = useState<Motif | null>(null);
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    title.current?.focus({ preventScroll: true });
  }, []);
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
    setQuery(initialLibraryQuery());
    setSelected(null);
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
  const entries = filterMotifs(motifCatalog.entries, query);
  const availableFamilies = [
    ...new Set(motifCatalog.entries.filter((row) => motifInCollection(row, query.collection)).map((row) => row.family)),
  ];
  const useAction = libraryUse(native);
  const shown = selected && entries.some((row) => row.id === selected.id) ? selected : null;
  return (
    <main className="motif-library" data-library="f05" data-collection={query.collection}>
      <header className="library-heading">
        <div>
          <h1 ref={title} tabIndex={-1}>
            Motifs
          </h1>
          <p>
            Choisissez une découpe de l’atelier. Utiliser un motif crée une copie ; importer un fichier est une autre
            action.
          </p>
        </div>
        <div className="library-actions">
          {native && drafts.length > 0 && <a href="#local-projects-title">Vos projets ({drafts.length})</a>}
          {onClose && (
            <button onClick={onClose}>
              <ActionIcon name="back" />
              Retour à l’atelier
            </button>
          )}
          {onPrompt && (
            <button disabled={busy} onClick={onPrompt}>
              <ActionIcon name="prompt" />
              Créer avec ChatGPT
            </button>
          )}
          <button data-action="import" disabled={!native || busy} onClick={onImport}>
            <ActionIcon name="import" />
            {libraryImport.label}
          </button>
        </div>
      </header>
      {!native && (
        <p className="library-browser-note">Aperçu navigateur : la copie se crée dans l’application installée.</p>
      )}
      <div className="library-toolbar">
        <label className="library-search">
          <ActionIcon name="search" />
          Rechercher
          <input type="search" value={query.name} onChange={(event) => revise({ name: event.target.value })} />
        </label>
        <label>
          Famille
          <select
            aria-label="Famille"
            value={query.family}
            onChange={(event) => revise({ family: event.target.value })}
          >
            <option value="all">Toutes</option>
            {availableFamilies.map((key) => (
              <option key={key} value={key}>
                {families[key]}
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
        <div role="group" aria-label="Collection">
          {collections.map(([id, label]) => (
            <button
              key={id}
              aria-pressed={query.collection === id}
              onClick={() => revise({ collection: id, family: 'all', panels: 'all' })}
            >
              {label}
            </button>
          ))}
        </div>
        <div className="library-preview-options" role="group" aria-label="Présentation des motifs">
          <button aria-pressed={!ambience} onClick={() => setAmbience(false)}>
            Silhouettes
          </button>
          <button aria-pressed={ambience} onClick={() => setAmbience(true)}>
            En situation
          </button>
        </div>
        <span aria-live="polite">
          {entries.length} motif{entries.length > 1 ? 's' : ''}
        </span>
      </div>
      <div className="library-secondary">
        <details className="library-material">
          <summary>Épaisseur et masse</summary>
          <label>
            Épaisseur (mm)
            <input
              aria-label="Épaisseur dans la bibliothèque"
              type="number"
              min="0.000001"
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
              min="0.000000000001"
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
              Saisissez une épaisseur et une masse volumique positives et finies. La création est indisponible tant que
              ces valeurs sont invalides.
            </p>
          )}
        </details>
        {(!native || onRamuresDemo) && (
          <details className="library-examples">
            <summary>Démonstrations et exemples techniques</summary>
            <div>
              {!native && (
                <>
                  <button onClick={onDemo}>Voir un projet de démonstration</button>
                  {onVariantDemo && <button onClick={onVariantDemo}>Comparer des épaisseurs · démo</button>}
                </>
              )}
              {onRamuresDemo && <button onClick={onRamuresDemo}>Ramures · étude et vue 3D</button>}
              <button
                aria-pressed={query.collection === 'technical'}
                onClick={() => revise({ collection: 'technical', family: 'all', panels: 'all' })}
              >
                Tests techniques
              </button>
            </div>
            <p>
              Résultats conservés en lecture seule, indépendants de votre projet. Les tests techniques ne sont pas des
              modèles prêts à fabriquer.
            </p>
          </details>
        )}
      </div>
      {query.collection === 'technical' && (
        <p className="library-notice">
          Cas de référence et défauts volontaires pour tester les contrôles. Ces exemples ne constituent pas des modèles
          prêts à fabriquer.
        </p>
      )}
      {query.collection === 'examples' && (
        <p className="library-notice">Exemples historiques, à part de la collection atelier.</p>
      )}
      {entries.length === 0 && (
        <p className="library-empty" role="status">
          Aucun motif pour cette recherche.{' '}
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
                  aria-label={'Voir ' + row.title}
                  aria-pressed={shown?.id === row.id}
                  onClick={() => selectMotif(row)}
                >
                  {picture(row)}
                  <span>{row.panels > 1 ? row.panels + ' panneaux' : '1 panneau'}</span>
                </button>
                <div className="motif-caption">
                  <p>{families[row.family]}</p>
                  <h2>{row.title}</h2>
                  <span>
                    {row.panelWidthMm} × {row.panelHeightMm} mm / panneau
                  </span>
                  {row.reference && (
                    <span className="motif-properties">
                      {fmt(row.reference.openAreaPercent)} % ajouré · {mass(row)}
                      {row.panels > 1 ? ' au total' : ''}
                      <small>
                        {valid ? `À ${parameter(thickness)} mm · ${parameter(density)} kg/m³` : 'Paramètres à corriger'}
                      </small>
                    </span>
                  )}
                  <button
                    data-action="use"
                    disabled={busy || (native && !valid)}
                    onClick={() => (native ? onPick(row.id, options) : selectMotif(row))}
                  >
                    {useAction.label} <ActionIcon name={native ? 'create' : 'next'} />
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
              <dt>Dimensions</dt>
              <dd>
                {shown.panelWidthMm} × {shown.panelHeightMm} mm
              </dd>
              <dt>Panneaux</dt>
              <dd>{shown.panels}</dd>
              {shown.reference && (
                <>
                  <dt>Ajourage</dt>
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
              {shown.reference && (
                <p className="detail-note">
                  Masse estimée par surface de métal × épaisseur × densité, hors cadre et fixations. La surface et
                  l’ajourage proviennent de la géométrie de référence aux dimensions indiquées ; ils sont à recalculer
                  après modification du dessin ou des dimensions. Géométrie de référence :{' '}
                  {shown.reference.geometryStatus === 'checked_in_supported_scope' ? 'contrôles passés' : 'à examiner'}.
                  DXF relu : {shown.reference.dxfRoundtrip ? 'concordant' : 'non vérifié'}. La découpe reste à confirmer
                  avec l’atelier.
                </p>
              )}
              <p className="detail-note">
                Motif original du projet, sans validation mécanique. La vue d’ambiance ne représente ni un cadre calculé
                ni un montage qualifié.
              </p>
            </div>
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
            ) : (
              <p className="detail-note detail-action">Création de projet disponible dans l’application installée.</p>
            )}
          </aside>
        )}
      </div>
      <p className="library-footnote">
        Collection de démonstration · motifs originaux du projet · aucun calcul lancé à l’ouverture.
      </p>
      {native && (
        <LocalProjects drafts={drafts} busy={busy} onOpen={onOpenDraft} onRefresh={onRefreshDrafts} perform={perform} />
      )}
    </main>
  );
}
