import data from '../../src/oxypanel/data/motifs/catalog.json';
import { expandCatalog, legacyEntries } from './motifCatalog';
import type { Motif } from './motifCatalog';

const images = import.meta.glob<string>('./*', {
  base: '../../src/oxypanel/data/motifs/sources',
  query: '?url&no-inline',
  import: 'default',
  eager: true,
});
export const motifImage = (row: Motif) => images['./' + row.thumbnail];

// `bundlePlugins.ts` checks and compacts this file when it is loaded.
export const motifCatalog = expandCatalog(data as unknown as Parameters<typeof expandCatalog>[0]);
export const presets = legacyEntries(motifCatalog, 'preset');
export const trials = legacyEntries(motifCatalog, 'trial');
