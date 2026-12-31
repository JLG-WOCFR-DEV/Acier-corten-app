import { IMAGE_READINGS } from './imageReading.ts';

type Data = Record<string, any>;
export type EditingCopy = {
  schema_version: 1;
  id: string;
  sequence: number;
  base_sha256: string;
  values: Data;
  saved_utc: string;
};
export const editingValues = (project: Data) => ({
  settings: project.settings,
  mechanical: project.mechanical,
  raster: project.raster,
});
export const editingKey = (path: string) => 'oxypanel.editing:' + path;
const optionalMechanical: Record<string, readonly string[]> = {
  'mechanical.mesh.contour_order': ['source', 'canonical_v1'],
  'mechanical.mesh.contour_detail': ['exact', 'simplified_v1'],
  'mechanical.mesh.size_source_policy': ['legacy', 'background_field'],
  'mechanical.aster_postprocessing': ['auto', 'force'],
};
function shape(value: any, template: any, path = ''): boolean {
  if (Array.isArray(template))
    return (
      Array.isArray(value) &&
      value.length === template.length &&
      value.every((v, i) => shape(v, template[i], `${path}.${i}`))
    );
  if (template !== null && typeof template === 'object') {
    if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
    return [...new Set([...Object.keys(value), ...Object.keys(template)])].every((key) => {
      const next = path ? `${path}.${key}` : key,
        allowed = optionalMechanical[next];
      if (next === 'raster.reading')
        return [value, template].every(
          (item) => !Object.hasOwn(item, key) || IMAGE_READINGS.some((reading) => reading.value === item[key]),
        );
      if (path === 'raster' && ['dust_area_mm2', 'smoothing_mm', 'simplify_mm'].includes(key))
        return !Object.hasOwn(value, key) || shape(value[key], 0, next);
      if (allowed)
        return (
          (!Object.hasOwn(value, key) || allowed.includes(value[key])) &&
          (!Object.hasOwn(template, key) || allowed.includes(template[key]))
        );
      return Object.hasOwn(value, key) && Object.hasOwn(template, key) && shape(value[key], template[key], next);
    });
  }
  if (value === null) return template === null || typeof template === 'number';
  if (typeof value === 'number') return Number.isFinite(value) && (template === null || typeof template === 'number');
  if (typeof value === 'string') return value.length <= 8192 && (template === null || typeof template === 'string');
  return typeof value === 'boolean' && typeof template === 'boolean';
}
export function readEditingCopy(raw: string | null, project: Data): EditingCopy | null {
  if (raw === null) return null;
  if (raw.length > 131072) throw Error('Copie locale trop volumineuse.');
  const copy = JSON.parse(raw);
  if (
    copy?.schema_version !== 1 ||
    !/^[a-f0-9-]{36}$/.test(copy.id) ||
    !/^[a-f0-9]{64}$/.test(copy.base_sha256) ||
    !Number.isInteger(copy.sequence) ||
    copy.sequence < 1 ||
    typeof copy.saved_utc !== 'string' ||
    !shape(copy.values, editingValues(project))
  )
    throw Error('Copie locale illisible ou de version incompatible ; elle est conservée.');
  return copy;
}
export function makeEditingCopy(project: Data, base: string, id: string, sequence: number): EditingCopy {
  // A blank numeric field is JSON null, retained for explicit correction after recovery.
  const values = JSON.parse(JSON.stringify(editingValues(project)));
  // configure() uses the material density as the authoritative input.
  if (Object.hasOwn(values.settings, 'density_kg_m3') && values.mechanical.material)
    values.settings.density_kg_m3 = values.mechanical.material.density_kg_m3;
  return { schema_version: 1, id, sequence, base_sha256: base, values, saved_utc: new Date().toISOString() };
}
export function editingStatus(copy: EditingCopy, project: Data, base: string) {
  if (JSON.stringify(copy.values) === JSON.stringify(editingValues(project))) return 'applied';
  return copy.base_sha256 === base ? 'recoverable' : 'conflict';
}
/** The copies an abandoned entry closes: its own, and the one it was restored from; never another session's. */
export const abandonedCopies = (copy: EditingCopy | null, session: string, restored: string) => [
  ...(copy?.id === session ? [session] : []),
  ...(restored ? [restored] : []),
];
/** The copy of this very entry, which saving it closes. The copy of another session has other values. */
export function copyOf(raw: string | null, config: Data): string | undefined {
  try {
    const copy = JSON.parse(raw ?? 'null');
    return copy && JSON.stringify(copy.values) === JSON.stringify(makeEditingCopy(config, '', '', 1).values)
      ? copy.id
      : undefined;
  } catch {
    return undefined;
  }
}
