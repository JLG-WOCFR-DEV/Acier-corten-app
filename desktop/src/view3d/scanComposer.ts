import ScanWorker from './scanWorker.ts?worker';
import { readMaterialAsset } from '../services/materialAssets.ts';
import { createScanQueue, type ComposerWorker, type LayerName, type RawLayer, type RawLayers } from './scans.ts';

async function pixels(file: string) {
  // Data maps are linear: no colour management between the file and the bytes.
  const bitmap = await createImageBitmap(new Blob([await readMaterialAsset(file)]), {
    colorSpaceConversion: 'none',
    premultiplyAlpha: 'none',
  });
  const canvas = document.createElement('canvas');
  canvas.width = bitmap.width;
  canvas.height = bitmap.height;
  const context = canvas.getContext('2d', { willReadFrequently: true });
  if (!context) throw Error('Canevas 2D indisponible.');
  context.drawImage(bitmap, 0, 0);
  bitmap.close();
  const { width, data } = context.getImageData(0, 0, canvas.width, canvas.height);
  canvas.width = canvas.height = 0;
  return { size: width, data };
}
/** Decodes the named layers on the page, where images decode. The queue asks for each layer once. */
async function loadRawLayers(names: LayerName[]): Promise<RawLayers> {
  const entries = await Promise.all(
    names.map(async (name) => {
      const [color, normal, data] = await Promise.all([
        pixels(`${name}-color.webp`),
        pixels(`${name}-normal.jpg`),
        pixels(`${name}-hrm.jpg`),
      ]);
      const layer: RawLayer = {
        size: color.size,
        color: color.data,
        normal: normal.data,
        dataSize: data.size,
        data: data.data,
      };
      return [name, layer] as const;
    }),
  );
  return Object.fromEntries(entries);
}
/** Composes a finish from its scans in the scan worker; null when it has no scans or was cancelled. */
export const composeScannedAsync = createScanQueue(() => new ScanWorker() as unknown as ComposerWorker, loadRawLayers);
