export type Reading = 'light' | 'red_green' | 'red_blue';
export const IMAGE_READINGS: readonly { value: Reading; label: string }[] = [
  { value: 'light', label: 'Luminosité' },
  { value: 'red_green', label: 'Couleur : rouge ou vert' },
  { value: 'red_blue', label: 'Couleur : chaude ou froide' },
];
export const readingLabel = (value: unknown) =>
  (IMAGE_READINGS.find((reading) => reading.value === (value ?? 'light')) ?? IMAGE_READINGS[0]).label;

export type ImageReading = {
  reading: Reading;
  threshold: number;
  invert: boolean;
  doubt_percent: number;
  detached_percent: number;
  metal_percent: number;
  thumbnail: string;
};
type ReadingDoubt = { reasons: readonly string[]; doubt_percent: number; conflict_percent: number };

/** Beyond this share of metal in loose pieces, the thumbnail is usually the void read as metal. */
const LOOSE_METAL = 20;

/** The readings worth showing: the engine's order, without the ones whose metal falls apart. */
export function readingChoices(readings: readonly ImageReading[]) {
  const whole = readings.filter((reading) => reading.detached_percent < LOOSE_METAL);
  return (whole.length ? whole : readings).slice(0, 4);
}

export const isCurrentReading = (raster: Record<string, unknown>, reading: ImageReading) =>
  (raster.reading ?? 'light') === reading.reading &&
  raster.threshold === reading.threshold &&
  raster.invert === reading.invert;

export function readingDoubtNotice(doubt: ReadingDoubt | undefined) {
  if (!doubt) return null;
  const cause = doubt.reasons.includes('close_levels')
    ? `Le métal et le fond ont presque la même teinte sur ${Math.round(doubt.doubt_percent)} % des zones unies.`
    : `La couleur et la luminosité donnent deux dessins différents sur ${Math.round(doubt.conflict_percent)} % des zones unies.`;
  return `${cause} Ce dessin peut être faux : comparez les contours à l’image et essayez une autre lecture.`;
}
