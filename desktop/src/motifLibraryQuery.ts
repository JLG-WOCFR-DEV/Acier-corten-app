import type { Motif } from './motifCatalog';
import type { MotifOptions } from './motifProperties';

export type LibraryCollection = 'atelier' | 'parametric' | 'examples' | 'technical';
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

/** Settings of a parametric family, as the worker reads them. */
export type ParametricParameters = Record<string, number | string>;

/** A built-in motif becomes a local copy. No source path and no file dialog. A parametric family
 * carries its settings; the worker refuses them outside the rules and creates nothing. */
export function motifDraftRequest(id: string, options: MotifOptions, parameters?: ParametricParameters | null) {
  return parameters
    ? { operation: 'create_motif_draft' as const, motif: id, options, parameters }
    : { operation: 'create_motif_draft' as const, motif: id, options };
}

/** Bounds, refusals and SVG of a parametric family at these settings; null asks for the defaults. */
export function parametricPreviewRequest(id: string, options: MotifOptions, parameters: ParametricParameters | null) {
  return { operation: 'parametric_motif_preview' as const, motif: id, options, parameters };
}

export function reopenDraftRequest(path: string) {
  return { operation: 'open_project' as const, path };
}

/** Opening the gallery lists local copies. It does not analyse or calculate. */
export function libraryOpenRequest() {
  return { operation: 'list_drafts' as const };
}
