import data from '../../src/oxypanel/data/motifs/catalog.json';
import { legacyEntries, validateCatalog } from './motifCatalog';
import type { Motif } from './motifCatalog';

const images = import.meta.glob<string>('../../src/oxypanel/data/motifs/sources/*', {
  query: '?url',
  import: 'default',
  eager: true,
});
export const motifImage = (row: Motif) => images['../../src/oxypanel/data/motifs/sources/' + row.thumbnail];

export const motifCatalog = validateCatalog(data);
export const presets = legacyEntries(motifCatalog, 'preset');
export const trials = legacyEntries(motifCatalog, 'trial');
