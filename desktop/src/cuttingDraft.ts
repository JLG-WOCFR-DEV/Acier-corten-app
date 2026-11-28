import { Schema } from 'effect';
import { LocalDesignArchive } from './services/contracts/geometry.ts';
import type { LocalDesign, CuttingSpec } from './cuttingPrompt';

export const cuttingDraftKey = 'acier-corten.cutting-draft.v1';
export type CuttingDraft = { spec: CuttingSpec; brief: string; svg: string; generation?: LocalDesign };
type StoragePort = Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>;
const dimensions = [
  'width_mm',
  'height_mm',
  'thickness_mm',
  'bridge_mm',
  'hole_mm',
  'border_mm',
  'tolerance_mm',
] as const;

function decode(raw: string): CuttingDraft {
  if (raw.length > 800000) throw Error('Brouillon trop volumineux.');
  const data = JSON.parse(raw);
  if (
    data?.schema_version !== 1 ||
    data.kind !== 'CuttingDraft' ||
    typeof data.brief !== 'string' ||
    data.brief.length > 2000 ||
    typeof data.svg !== 'string' ||
    data.svg.length > 300000
  )
    throw Error('Brouillon incompatible.');
  const spec = data.spec;
  if (
    !spec ||
    typeof spec.material !== 'string' ||
    spec.material.length > 120 ||
    typeof spec.supplier !== 'string' ||
    spec.supplier.length > 120 ||
    !['laser', 'plasma', 'to_confirm'].includes(spec.process)
  )
    throw Error('Brief incompatible.');
  for (const key of dimensions)
    if (spec[key] !== null && (typeof spec[key] !== 'number' || !Number.isFinite(spec[key])))
      throw Error('Dimension incompatible.');
  // Preserve incomplete inputs, never substitute a valid default for an empty field.
  return {
    ...(data.generation
      ? { generation: structuredClone(Schema.decodeUnknownSync(LocalDesignArchive)(data.generation)) as LocalDesign }
      : {}),
    brief: data.brief,
    svg: data.svg,
    spec: {
      ...Object.fromEntries(dimensions.map((key) => [key, spec[key] === null ? NaN : spec[key]])),
      ...(Array.isArray(spec.protected_zones) ? { protected_zones: spec.protected_zones } : {}),
      material: spec.material,
      supplier: spec.supplier,
      ...(typeof spec.stock_reference === 'string' ? { stock_reference: spec.stock_reference } : {}),
      process: spec.process,
    } as CuttingSpec,
  };
}
export function loadCuttingDraft(storage: StoragePort): CuttingDraft | null {
  const raw = storage.getItem(cuttingDraftKey);
  return raw === null ? null : decode(raw);
}
export function saveCuttingDraft(storage: StoragePort, draft: CuttingDraft): void {
  const raw = JSON.stringify({
    schema_version: 1,
    kind: 'CuttingDraft',
    spec: draft.spec,
    ...(draft.generation ? { generation: draft.generation } : {}),
    brief: draft.brief,
    svg: draft.svg,
  });
  decode(raw);
  storage.setItem(cuttingDraftKey, raw);
}
export function clearCuttingDraft(storage: StoragePort): void {
  storage.removeItem(cuttingDraftKey);
}
