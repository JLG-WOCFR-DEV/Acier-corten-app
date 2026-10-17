import type { Motif } from './motifCatalog';
export type MotifOptions = { thickness_mm: number; density_kg_m3: number };
export function motifOptionsValid(options: MotifOptions) {
  return (
    Number.isFinite(options.thickness_mm) &&
    options.thickness_mm >= 1e-6 &&
    Number.isFinite(options.density_kg_m3) &&
    options.density_kg_m3 >= 1e-12
  );
}
/** Reference metal area is already the sum of all panels; do not multiply by count. */
export function motifMass(row: Motif, options: MotifOptions): number | null {
  const ref = row.reference;
  if (
    !ref ||
    !motifOptionsValid(options) ||
    ref.sourceSha256 !== row.sourceSha256 ||
    ref.panelWidthMm !== row.panelWidthMm ||
    ref.panelHeightMm !== row.panelHeightMm ||
    ref.panels !== row.panels
  )
    return null;
  const mass = ref.metalAreaMm2 * options.thickness_mm * options.density_kg_m3 * 1e-9;
  return Number.isFinite(mass) && mass > 0 ? mass : null;
}
