import type { Motif } from './motifCatalog';
import type { MotifOptions } from './motifProperties';

export type LibraryCollection = 'atelier' | 'examples' | 'technical';
export type PanelFilter = 'all' | 1 | 2 | 3;
export type LibraryQuery = {
  collection: LibraryCollection;
  family: string;
  panels: PanelFilter;
  name: string;
};

export function initialLibraryQuery(): LibraryQuery {
  return { collection: 'atelier', family: 'all', panels: 'all', name: '' };
}

function fold(value: string) {
  return value.normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase('fr').trim();
}

export function motifInCollection(row: Pick<Motif, 'category' | 'collection'>, collection: LibraryCollection) {
  if (collection === 'technical') return row.category === 'technical';
  return row.category === 'decorative' && (row.collection ?? 'examples') === collection;
}

/** Name, family, and panel count. The default collection is the real atelier set. */
export function filterMotifs(entries: Motif[], query: LibraryQuery): Motif[] {
  const needle = fold(query.name);
  return entries.filter((row) => {
    if (!motifInCollection(row, query.collection)) return false;
    if (query.family !== 'all' && row.family !== query.family) return false;
    if (query.panels !== 'all' && row.panels !== query.panels) return false;
    if (needle && !fold(row.title).includes(needle)) return false;
    return true;
  });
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
