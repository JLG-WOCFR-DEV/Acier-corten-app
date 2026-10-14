export type WorkshopMeasurement =
  { unit: 'mm'; value: number } | { unit: 'mm'; minimum: number | null; maximum: number | null };
export const numericWorkshopKeys = ['bridges', 'holes', 'borders', 'tolerance', 'thicknesses'];
export type WorkshopRule = {
  measurement?: WorkshopMeasurement | null;
  value: string;
  source: string;
  date: string;
  status: 'provisional' | 'confirmed';
  confirmed_by: string;
};
export type WorkshopProfile = {
  schema_version: 2 | 3;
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
    ![2, 3].includes(p?.schema_version) ||
    p.kind !== 'WorkshopProfile' ||
    !Number.isSafeInteger(p.revision) ||
    p.revision < 0 ||
    typeof p.name !== 'string' ||
    p.name.length > 120 ||
    !p.rules ||
    Object.keys(p.rules).sort().join('|') !== Object.keys(fields).sort().join('|') ||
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
  return value;
}

export function workshopMeasurementValid(measurement: WorkshopMeasurement | null | undefined, key: string) {
  if (measurement === null) return true;
  if (!measurement || !numericWorkshopKeys.includes(key) || measurement.unit !== 'mm') return false;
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

export function enableNumericWorkshop(profile: WorkshopProfile): WorkshopProfile {
  return {
    ...profile,
    schema_version: 3,
    rules: Object.fromEntries(
      Object.entries(profile.rules).map(([key, row]) => [
        key,
        {
          ...row,
          measurement: row.measurement ?? null,
          status: profile.schema_version === 2 && numericWorkshopKeys.includes(key) ? 'provisional' : row.status,
        },
      ]),
    ),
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
