import { formatQuantity } from './configurationForm.ts';

export type MaskRepair = { detail_px: number };

/** What the tracer had to clean before reading an image, in millimetres on the panel. */
export function maskRepairNotice(repair: MaskRepair | undefined, mmPerPixel: number) {
  if (!repair) return null;
  const detail = repair.detail_px * mmPerPixel;
  return `Image nettoyée avant le tracé : les détails de moins de ${formatQuantity(Number(detail.toPrecision(2)))} mm ont pu disparaître ou se boucher. Comparez les contours à l’image.`;
}

/** The same notice for the analysed revision on screen; nothing once its settings have changed. */
export function analysedMaskRepairNotice(source: Record<string, any> | undefined) {
  if (source?.state !== 'current') return null;
  const conversion = source.contract.preprocessing[2];
  return maskRepairNotice(conversion?.mask_repair, conversion?.mm_per_pixel);
}
