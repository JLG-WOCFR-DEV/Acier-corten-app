import { motifOptionsValid } from '../motifProperties.ts';

/** The library thickness field is millimetres. The probe does not offer another unit. */
export const THICKNESS_UNIT = 'mm';

/**
 * Same reading as the library number input: valueAsNumber.
 * An empty field is NaN, so it stays null instead of becoming zero.
 */
export function readThicknessMm(valueAsNumber: number): number | null {
  return Number.isFinite(valueAsNumber) ? valueAsNumber : null;
}

export function thicknessFieldValue(mm: number | null): number | '' {
  return mm === null ? '' : mm;
}

/** Positive finite thickness, the same gate as motifOptionsValid. The unit stays mm. */
export function thicknessError(mm: number | null): string | null {
  if (mm !== null && motifOptionsValid({ thickness_mm: mm, density_kg_m3: 7850 })) return null;
  return 'Saisissez une épaisseur positive et finie. L’unité reste le mm.';
}
