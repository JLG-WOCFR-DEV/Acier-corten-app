import type { ParametricFamily } from './motifCatalog';
import type { ParametricParameters } from './motifLibraryQuery';

/** Worker answer to `parametric_motif_preview`. */
export type ParametricPreview = {
  motif: string;
  family: ParametricFamily;
  thicknessMm: number;
  parameters: ParametricParameters;
  bounds: Record<string, { min: number; max: number; min_rule: string; max_rule: string }>;
  violations: { parameter: string | null; rule: string; message: string }[];
  thresholds: Record<string, number>;
  svg: string | null;
  openings: number | null;
  openPercent: number | null;
};

export type ParametricField = { key: string; label: string; hint: string; unit: string; step: string };

const common: ParametricField[] = [
  { key: 'width_mm', label: 'Largeur du panneau (mm)', hint: 'Format de tôle', unit: ' mm', step: '10' },
  { key: 'height_mm', label: 'Hauteur du panneau (mm)', hint: 'Format de tôle', unit: ' mm', step: '10' },
  {
    key: 'cell_mm',
    label: 'Taille de maille (mm)',
    hint: 'Largeur d’une maille, pont compris',
    unit: ' mm',
    step: '5',
  },
  { key: 'bridge_mm', label: 'Largeur de pont (mm)', hint: 'Métal entre deux ouvertures', unit: ' mm', step: '0.5' },
  { key: 'border_mm', label: 'Marge de bord (mm)', hint: 'Cadre plein autour du motif', unit: ' mm', step: '5' },
];

/** Numeric settings of a family, in display order; the honeycomb orientation is a choice apart. */
export function parametricFields(family: ParametricFamily): ParametricField[] {
  return family === 'treillis'
    ? [
        ...common,
        {
          key: 'aspect',
          label: 'Élancement des losanges',
          hint: 'Hauteur ÷ largeur d’un losange',
          unit: '',
          step: '0.1',
        },
      ]
    : common;
}

export function sameParameters(left: ParametricParameters, right: ParametricParameters) {
  const keys = new Set([...Object.keys(left), ...Object.keys(right)]);
  return [...keys].every((key) => left[key] === right[key]);
}

/** One line under the preview: openings, open area and the thickness the bounds were read at. */
export function parametricSummary(preview: ParametricPreview): string | null {
  if (preview.openings === null || preview.openPercent === null) return null;
  const fmt = (value: number) => new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 }).format(value);
  return `${preview.openings} ouvertures · ajour ${fmt(preview.openPercent)} % · épaisseur ${fmt(preview.thicknessMm)} mm`;
}
