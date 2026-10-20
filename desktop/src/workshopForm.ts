export type SheetFormat = { width_mm: number | null; height_mm: number | null };
export type WorkshopMeasurement =
  | { unit: 'mm'; value: number }
  | { unit: 'mm'; minimum: number | null; maximum: number | null }
  | { process: WorkshopProcess }
  | { unit: 'mm'; formats: SheetFormat[] }
  | { bridges: number | null; holes: number | null; borders: number | null }
  | { unit: 'm/m2'; value: number }
  | { outer_layer: string; inner_layer: string; direction: DxfDirection }
  | { finish: WorkshopFinish };
export type WorkshopProcess = 'laser_fibre' | 'plasma' | 'jet_eau' | 'to_confirm';
export type WorkshopFinish = 'raw' | 'pre_weathered' | 'other';
export type DxfDirection = 'outer_ccw_inner_cw' | 'outer_cw_inner_ccw' | 'any';
export const numericWorkshopKeys = ['bridges', 'holes', 'borders', 'tolerance', 'thicknesses'];
/** Schema 4 rules: process, sheet and cut measurements declared by the workshop. */
export const workshopV4Fields: Record<string, string> = {
  process: 'Procédé de découpe',
  sheet_formats: 'Formats de tôle disponibles',
  inner_radius: 'Rayon intérieur minimal',
  lead_in: 'Distance d’amorçage au contour',
  thickness_factors: 'Facteurs k du procédé (ponts, trous, bords)',
  cut_density: 'Densité de coupe maximale',
};
/** Rules that cannot be confirmed without their measurement, by schema. */
export const measuredWorkshopKeys = (version: number) =>
  version === 4 ? [...numericWorkshopKeys, ...Object.keys(workshopV4Fields)] : numericWorkshopKeys;
export const workshopProcesses: [WorkshopProcess, string][] = [
  ['laser_fibre', 'Laser fibre'],
  ['plasma', 'Plasma'],
  ['jet_eau', 'Jet d’eau'],
  ['to_confirm', 'À confirmer'],
];
export const workshopFinishes: [WorkshopFinish, string][] = [
  ['raw', 'Brut (calamine)'],
  ['pre_weathered', 'Pré-patiné'],
  ['other', 'Autre (voir la valeur)'],
];
export const dxfDirections: [DxfDirection, string][] = [
  ['outer_ccw_inner_cw', 'Extérieur anti-horaire, intérieurs horaires'],
  ['outer_cw_inner_ccw', 'Extérieur horaire, intérieurs anti-horaires'],
  ['any', 'Sens indifférent'],
];
/** Labels of a profile's rules: schema 4 adds its rubrics to the stored ones. */
export function workshopFields(fields: Record<string, string>, version: number): Record<string, string> {
  const base = Object.fromEntries(Object.entries(fields).filter(([key]) => !(key in workshopV4Fields)));
  return version === 4 ? { ...base, ...workshopV4Fields } : base;
}
export type WorkshopRule = {
  measurement?: WorkshopMeasurement | null;
  value: string;
  source: string;
  date: string;
  status: 'provisional' | 'confirmed';
  confirmed_by: string;
};
export type WorkshopProfile = {
  schema_version: 2 | 3 | 4;
  kind: 'WorkshopProfile';
  revision: number;
  name: string;
  rules: Record<string, WorkshopRule>;
};
export type WorkshopState = {
  profile: WorkshopProfile;
  etag: string;
  fields: Record<string, string>;
  confirmed_count: number;
  status: string;
  missing: string[];
};
export const workshopDraftKey = (path: string) => 'oxypanel.workshop:' + JSON.stringify(path);
export function changeWorkshopRule(
  profile: WorkshopProfile,
  key: string,
  field: keyof WorkshopRule,
  value: string,
): WorkshopProfile {
  return {
    ...profile,
    rules: {
      ...profile.rules,
      [key]: {
        ...profile.rules[key],
        [field]: value,
        ...(field === 'status' ? {} : { status: 'provisional' as const }),
      },
    },
  };
}
export function readWorkshopDraft(
  raw: string | null,
  fields: Record<string, string>,
): { base: string; profile: WorkshopProfile } | null {
  if (raw === null) return null;
  if (raw.length > 70000) throw Error('Copie atelier trop volumineuse, conservée.');
  const value = JSON.parse(raw),
    p = value?.profile;
  if (
    typeof value?.base !== 'string' ||
    !/^[a-f0-9]{64}$/.test(value.base) ||
    ![2, 3, 4].includes(p?.schema_version) ||
    p.kind !== 'WorkshopProfile' ||
    !Number.isSafeInteger(p.revision) ||
    p.revision < 0 ||
    typeof p.name !== 'string' ||
    p.name.length > 120 ||
    !p.rules ||
    Object.keys(p.rules).sort().join('|') !== Object.keys(workshopFields(fields, p.schema_version)).sort().join('|') ||
    !Object.values(p.rules).every(
      (r: any) =>
        r &&
        ['value', 'source', 'date', 'confirmed_by'].every((k) => typeof r[k] === 'string') &&
        ['provisional', 'confirmed'].includes(r.status),
    )
  )
    throw Error('Copie atelier illisible, conservée.');
  if (
    p.schema_version === 3 &&
    !Object.entries(p.rules).every(([key, row]: [string, any]) => {
      const m = row.measurement;
      if (m === null) return true;
      if (!m || !numericWorkshopKeys.includes(key) || m.unit !== 'mm') return false;
      const keys = key === 'thicknesses' ? ['unit', 'minimum', 'maximum'] : ['unit', 'value'];
      return (
        Object.keys(m).sort().join('|') === keys.sort().join('|') &&
        keys
          .filter((k) => k !== 'unit')
          .every((k) => m[k] === null || (typeof m[k] === 'number' && Number.isFinite(m[k])))
      );
    })
  )
    throw Error('Valeurs de la copie atelier incompatibles ; original conservé.');
  // Schema 4: the server validates every measurement again; the copy only needs its shape.
  if (
    p.schema_version === 4 &&
    !Object.values(p.rules).every(
      (row: any) =>
        row.measurement === null || (typeof row.measurement === 'object' && !Array.isArray(row.measurement)),
    )
  )
    throw Error('Valeurs de la copie atelier incompatibles ; original conservé.');
  return value;
}

const positive = (value: unknown, maximum = Infinity) =>
  typeof value === 'number' && Number.isFinite(value) && value > 0 && value <= maximum;
export function workshopMeasurementValid(measurement: WorkshopMeasurement | null | undefined, key: string) {
  if (measurement === null) return true;
  if (!measurement) return false;
  if (key === 'process')
    return 'process' in measurement && workshopProcesses.some(([id]) => id === measurement.process);
  if (key === 'finish') return 'finish' in measurement && workshopFinishes.some(([id]) => id === measurement.finish);
  if (key === 'dxf')
    return (
      'outer_layer' in measurement &&
      [measurement.outer_layer, measurement.inner_layer].every((layer) => /^[A-Za-z0-9_-]{1,31}$/.test(layer)) &&
      measurement.outer_layer !== measurement.inner_layer
    );
  if (key === 'thickness_factors')
    return (
      'borders' in measurement &&
      [measurement.bridges, measurement.holes, measurement.borders].every((k) => positive(k, 10))
    );
  if (key === 'sheet_formats')
    return (
      'formats' in measurement &&
      measurement.formats.length >= 1 &&
      measurement.formats.length <= 12 &&
      measurement.formats.every((f) => positive(f.width_mm, 20000) && positive(f.height_mm, 20000))
    );
  if (key === 'cut_density')
    return 'unit' in measurement && measurement.unit === 'm/m2' && positive((measurement as any).value, 1000);
  if (key === 'inner_radius' || key === 'lead_in')
    return 'value' in measurement && measurement.unit === 'mm' && positive(measurement.value);
  if (!numericWorkshopKeys.includes(key) || !('unit' in measurement) || measurement.unit !== 'mm') return false;
  if (key === 'thicknesses')
    return (
      'minimum' in measurement &&
      typeof measurement.minimum === 'number' &&
      typeof measurement.maximum === 'number' &&
      Number.isFinite(measurement.minimum) &&
      Number.isFinite(measurement.maximum) &&
      measurement.minimum > 0 &&
      measurement.maximum >= measurement.minimum
    );
  return 'value' in measurement && Number.isFinite(measurement.value) && measurement.value > 0;
}
export function workshopInputsValid(profile: WorkshopProfile) {
  return (
    profile.schema_version === 2 ||
    Object.entries(profile.rules).every(([key, row]) => workshopMeasurementValid(row.measurement, key))
  );
}

const emptyRule = (): WorkshopRule => ({
  value: '',
  source: '',
  date: '',
  status: 'provisional',
  confirmed_by: '',
  measurement: null,
});
/** Schema 4 without loss: every rule, measurement and status is kept; new rubrics arrive empty.
 * From schema 2, measured confirmations reopen, since their measurement is still to enter. */
export function enableNumericWorkshop(profile: WorkshopProfile): WorkshopProfile {
  if (profile.schema_version === 4) return profile;
  return {
    ...profile,
    schema_version: 4,
    rules: {
      ...Object.fromEntries(
        Object.entries(profile.rules).map(([key, row]) => [
          key,
          {
            ...row,
            measurement: row.measurement ?? null,
            status: profile.schema_version === 2 && numericWorkshopKeys.includes(key) ? 'provisional' : row.status,
          },
        ]),
      ),
      ...Object.fromEntries(Object.keys(workshopV4Fields).map((key) => [key, emptyRule()])),
    },
  };
}
export function changeWorkshopMeasurement(
  profile: WorkshopProfile,
  key: string,
  measurement: WorkshopMeasurement | null,
): WorkshopProfile {
  if (measurement && 'minimum' in measurement && measurement.minimum === null && measurement.maximum === null)
    measurement = null;
  const upgraded = enableNumericWorkshop(profile);
  return {
    ...upgraded,
    rules: { ...upgraded.rules, [key]: { ...upgraded.rules[key], measurement, status: 'provisional' } },
  };
}
