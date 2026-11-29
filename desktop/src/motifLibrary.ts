import catalogUrl from '../../src/oxypanel/data/motifs/catalog.json?url&no-inline';
import { readBundledCatalog } from './services/demoResources';
import { legacyEntries, validateCatalog } from './motifCatalog';
import type { Motif, MotifCatalog } from './motifCatalog';

const images = import.meta.glob<string>('./*', {
  base: '../../src/oxypanel/data/motifs/sources',
  query: '?url&no-inline',
  import: 'default',
  eager: true,
});
export const motifImage = (row: Motif) => images['./' + row.thumbnail];

async function loadCatalog(): Promise<{ catalog: MotifCatalog; error: string | null }> {
  try {
    return { catalog: validateCatalog(await readBundledCatalog(catalogUrl)), error: null };
  } catch {
    return {
      catalog: { kind: 'AcierCortenMotifCatalog', schemaVersion: 1, entries: [] },
      error: 'Catalogue de motifs indisponible. Rouvrez l’application pour le recharger.',
    };
  }
}
export const { catalog: motifCatalog, error: catalogError } = await loadCatalog();
export const presets = legacyEntries(motifCatalog, 'preset');
export const trials = legacyEntries(motifCatalog, 'trial');
