export type PanelDimensions = readonly [widthMm: number, heightMm: number];

export const europeanPanelSizes = {
  compact: [600, 1200],
  tall500: [500, 1800],
  tall800: [800, 1800],
  tall850: [850, 1800],
  tall900: [900, 1800],
  tall1050: [1050, 1800],
  tall1080: [1080, 1800],
  tall1100: [1100, 1800],
} as const;

export const americanPanelSizes = {
  compact: [24, 48],
  intermediate: [36, 48],
  tall: [36, 72],
  assembled: [47, 72],
} as const;

export function inchesToMillimetres([width, height]: readonly [number, number]): PanelDimensions {
  // Convert the whole-inch catalogue sizes through integer tenths of a millimetre.
  return [(width * 254) / 10, (height * 254) / 10];
}

const millimetres = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 });
const sizeLabel = (size: PanelDimensions) => size.map((value) => millimetres.format(value)).join(' × ') + ' mm';

export const panelFormatGroups = [
  {
    market: 'Europe',
    formats: Object.values(europeanPanelSizes).map((size) => ({ size, label: sizeLabel(size) })),
  },
  {
    market: 'États-Unis',
    formats: Object.entries(americanPanelSizes).map(([key, inches]) => {
      const size = inchesToMillimetres(inches);
      const detail = key === 'assembled' ? 'écran assemblé' : sizeLabel(size);
      return { size, label: `${inches.join(' × ')} po · ${detail}` };
    }),
  },
];
