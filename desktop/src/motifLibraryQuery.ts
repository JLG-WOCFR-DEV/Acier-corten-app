import type { Motif } from './motifCatalog';
import type { MotifOptions } from './motifProperties';
import type { Draft } from './LocalProjects';

/** « Mes projets », « Collection » (atelier or historical) and « Cas techniques ». */
export type LibraryCollection = 'projects' | 'atelier' | 'examples' | 'technical';
export type PanelFilter = 'all' | 1 | 2 | 3;
export type DensityFilter = 'all' | 'closed' | 'medium' | 'open' | 'unknown';
export type UsageFilter = 'all' | 'screen' | 'openwork' | 'planted' | 'unknown';
export type LibraryQuery = {
  collection: LibraryCollection;
  family: string;
  panels: PanelFilter;
  density: DensityFilter;
  usage: UsageFilter;
  name: string;
};

export const families: Record<Motif['family'], string> = {
  botanical: 'Végétal',
  geometric: 'Géométrique',
  linear: 'Lignes',
  triptych: 'Triptyque',
  reference: 'Référence',
};
export const familyLabel = (family: Motif['family'] | null) => (family ? families[family] : 'Famille inconnue');

/**
 * Marks of the market study of 26 October 2026: privacy screens stay under 45 % open. Provisional, like the
 * 50 % alert of the analysis; they sort the library and judge nothing.
 */
export const SCREEN_OPEN_AREA_PERCENT = 45;
const CLOSED_OPEN_AREA_PERCENT = 25;
export const densities: [DensityFilter, string][] = [
  ['all', 'Tous'],
  ['closed', 'Moins de 25 %'],
  ['medium', 'De 25 à 45 %'],
  ['open', 'Plus de 45 %'],
  ['unknown', 'Inconnu'],
];
export const usages: [UsageFilter, string][] = [
  ['all', 'Tous'],
  ['screen', 'Brise-vue · ajour jusqu’à 45 %'],
  ['openwork', 'Claustra ajouré · plus de 45 %'],
  ['planted', 'À planter au sol'],
  ['unknown', 'Inconnu'],
];
const panelFilters: PanelFilter[] = ['all', 1, 2, 3];

export function initialLibraryQuery(collection: LibraryCollection = 'atelier'): LibraryQuery {
  return { collection, family: 'all', panels: 'all', density: 'all', usage: 'all', name: '' };
}
/** Another section keeps the search and the filters, except the family, whose choices differ. */
export function inSection(query: LibraryQuery, collection: LibraryCollection): LibraryQuery {
  return query.collection === collection ? query : { ...query, collection, family: 'all' };
}
export const activeFilters = (query: LibraryQuery) =>
  [query.family, query.panels, query.density, query.usage].filter((value) => value !== 'all').length;

export const LIBRARY_FILTERS_KEY = 'oxypanel.library-filters';
/** The search text is left out: found again days later, it would hide motifs for no visible reason. */
export function saveLibraryFilters({ name: _name, ...filters }: LibraryQuery) {
  return JSON.stringify(filters);
}
/** Anything unknown, from another version or damaged, falls back to « all ». */
export function readLibraryFilters(stored: string | null): LibraryQuery {
  let value: Record<string, unknown>;
  try {
    value = Object(JSON.parse(stored ?? '{}')) as Record<string, unknown>;
  } catch {
    value = {};
  }
  const pick = <T>(candidate: unknown, known: readonly T[], fallback: T) =>
    known.includes(candidate as T) ? (candidate as T) : fallback;
  return {
    collection: pick<LibraryCollection>(value.collection, ['projects', 'atelier', 'examples', 'technical'], 'atelier'),
    family: pick(value.family, [...Object.keys(families), 'unknown'], 'all'),
    panels: pick(value.panels, panelFilters, 'all'),
    density: pick(
      value.density,
      densities.map(([id]) => id),
      'all',
    ),
    usage: pick(
      value.usage,
      usages.map(([id]) => id),
      'all',
    ),
    name: '',
  };
}

function fold(value: string) {
  return value.normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase('fr').trim();
}

export function motifInCollection(row: Pick<Motif, 'category' | 'collection'>, collection: LibraryCollection) {
  if (collection === 'projects') return false;
  if (collection === 'technical') return row.category === 'technical';
  return row.category === 'decorative' && (row.collection ?? 'examples') === collection;
}

/** What the library knows of a drawing; null is « inconnu », never a guess. */
export type LibraryTraits = {
  title: string;
  words: string;
  family: Motif['family'] | null;
  panels: number | null;
  openArea: number | null;
  planted: boolean;
};
export function motifTraits(row: Motif): LibraryTraits {
  return {
    title: row.title,
    words: [row.summary, families[row.family]].join(' '),
    family: row.family,
    panels: row.panels,
    openArea: row.reference?.openAreaPercent ?? null,
    planted: !!row.mounting,
  };
}
/** The motif a project was copied from, when its drawing is still that motif's. */
export function projectMotif(row: Draft, entries: Motif[]): Motif | null {
  const summary = row.summary;
  if (!summary?.catalog_id) return null;
  return (
    entries.find((entry) => entry.id === summary.catalog_id && entry.sourceSha256 === summary.source_sha256) ?? null
  );
}
export function projectTraits(row: Draft, entries: Motif[]): LibraryTraits {
  const motif = projectMotif(row, entries),
    panels = row.summary?.settings.panels;
  return {
    title: row.name,
    words: [
      row.summary?.source_name,
      row.summary?.origin_name,
      motif?.title,
      motif?.summary,
      motif && families[motif.family],
    ]
      .filter(Boolean)
      .join(' '),
    family: motif?.family ?? null,
    panels: typeof panels === 'number' ? panels : null,
    openArea: row.summary?.open_area_percent ?? null,
    planted: !!motif?.mounting,
  };
}
function density(openArea: number | null): DensityFilter {
  if (openArea === null) return 'unknown';
  if (openArea < CLOSED_OPEN_AREA_PERCENT) return 'closed';
  return openArea <= SCREEN_OPEN_AREA_PERCENT ? 'medium' : 'open';
}
function hasUsage({ openArea, planted }: LibraryTraits, usage: UsageFilter) {
  if (usage === 'planted') return planted;
  if (usage === 'unknown') return openArea === null && !planted;
  return openArea !== null && openArea <= SCREEN_OPEN_AREA_PERCENT === (usage === 'screen');
}
function matches(traits: LibraryTraits, query: LibraryQuery) {
  if (query.family !== 'all' && (traits.family ?? 'unknown') !== query.family) return false;
  if (query.panels !== 'all' && traits.panels !== query.panels) return false;
  if (query.density !== 'all' && density(traits.openArea) !== query.density) return false;
  if (query.usage !== 'all' && !hasUsage(traits, query.usage)) return false;
  const text = fold(traits.title + ' ' + traits.words);
  return fold(query.name)
    .split(/\s+/)
    .every((word) => text.includes(word));
}
/** Drawings whose title holds the search come before those that only describe it. */
function titleFirst<T>(rows: T[], title: (row: T) => string, query: LibraryQuery) {
  const needle = fold(query.name);
  if (!needle) return rows;
  const named = rows.filter((row) => fold(title(row)).includes(needle));
  return [...named, ...rows.filter((row) => !named.includes(row))];
}
/** Motif, family, usage, open area and panel count. The default collection is the real atelier set. */
export function filterMotifs(entries: Motif[], query: LibraryQuery): Motif[] {
  return titleFirst(
    entries.filter((row) => motifInCollection(row, query.collection) && matches(motifTraits(row), query)),
    (row) => row.title,
    query,
  );
}
export function filterProjects(drafts: Draft[], entries: Motif[], query: LibraryQuery): Draft[] {
  return titleFirst(
    drafts.filter((row) => matches(projectTraits(row, entries), query)),
    (row) => row.name,
    query,
  );
}

export function libraryUse(native: boolean): {
  label: string;
  operation: 'create_motif_draft' | 'preview';
  opensFileDialog: false;
} {
  return native
    ? { label: 'Utiliser ce motif', operation: 'create_motif_draft', opensFileDialog: false }
    : { label: 'Voir le motif', operation: 'preview', opensFileDialog: false };
}

export const libraryImport = {
  label: 'Importer mon fichier…',
  operation: 'new_project' as const,
  opensFileDialog: true,
};

/** A built-in motif becomes a local copy. No source path and no file dialog. */
export function motifDraftRequest(id: string, options: MotifOptions) {
  return { operation: 'create_motif_draft' as const, motif: id, options };
}

export function reopenDraftRequest(path: string) {
  return { operation: 'open_project' as const, path };
}

/** Opening the gallery lists local copies. It does not analyse or calculate. */
/** The managed library, plus the projects folder where imports are saved when it is known. */
export function libraryOpenRequest(projectsFolder?: string | null) {
  return projectsFolder
    ? { operation: 'list_drafts' as const, folders: [projectsFolder] }
    : { operation: 'list_drafts' as const };
}
