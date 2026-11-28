export type SheetFormat = { width_mm: number | null; height_mm: number | null };
export type WorkshopMeasurement =
  | { unit: 'mm'; value: number }
  | { unit: 'mm'; minimum: number | null; maximum: number | null }
  | { process: WorkshopProcess }
  | { unit: 'mm'; formats: SheetFormat[] }
  | { bridges: number | null; holes: number | null; borders: number | null }
  | { unit: 'm/m2'; value: number }
  | { outer_layer: string; inner_layer: string; direction: DxfDirection }
  | { finish: WorkshopFinish }
  | WorkshopPricing;
export type MaterialBasis = 'kg' | 'm2';
export type PricingRate = {
  thickness_mm: number | null;
  material_basis: MaterialBasis | null;
  material_price: number | null;
  cut_per_m: number | null;
  piercing: number | null;
};
/** Schema 5: indicative rates declared by the workshop; a missing price stays to be specified. */
export type WorkshopPricing = {
  currency: 'EUR';
  taxes: 'HT' | 'TTC';
  setup_fee: number | null;
  rates: PricingRate[];
};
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
/** Schema 5 rubric: indicative rates for the quote estimate. */
export const workshopPricingFields: Record<string, string> = { pricing: 'Tarifs indicatifs (devis)' };
export const workshopSchemaVersion = 5;
/** Rules that cannot be confirmed without their measurement, by schema. */
export const measuredWorkshopKeys = (version: number) => [
  ...numericWorkshopKeys,
  ...(version >= 4 ? Object.keys(workshopV4Fields) : []),
  ...(version >= 5 ? Object.keys(workshopPricingFields) : []),
];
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
/** Labels of a profile's rules: schemas 4 and 5 add their rubrics to the stored ones. */
export function workshopFields(fields: Record<string, string>, version: number): Record<string, string> {
  const base = Object.fromEntries(
    Object.entries(fields).filter(([key]) => !(key in workshopV4Fields) && !(key in workshopPricingFields)),
  );
  return {
    ...base,
    ...(version >= 4 ? workshopV4Fields : {}),
    ...(version >= 5 ? workshopPricingFields : {}),
  };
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
  schema_version: 2 | 3 | 4 | 5;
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
    ![2, 3, 4, 5].includes(p?.schema_version) ||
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
  // Schemas 4 and 5: the server validates every measurement again; the copy only needs its shape.
  if (
    p.schema_version >= 4 &&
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
const price = (value: unknown) => value === null || (typeof value === 'number' && value >= 0 && value <= 100000);
/** Same rules as workshop_profile.pricing: a basis goes with its price, one row per thickness. */
export function pricingValid(m: WorkshopPricing) {
  const thicknesses = m.rates.map((rate) => rate.thickness_mm);
  return (
    m.currency === 'EUR' &&
    ['HT', 'TTC'].includes(m.taxes) &&
    price(m.setup_fee) &&
    m.rates.length <= 12 &&
    (m.rates.length > 0 || m.setup_fee !== null) &&
    new Set(thicknesses).size === thicknesses.length &&
    m.rates.every(
      (rate) =>
        positive(rate.thickness_mm, 100) &&
        [rate.material_price, rate.cut_per_m, rate.piercing].every(price) &&
        [rate.material_price, rate.cut_per_m, rate.piercing].some((value) => value !== null) &&
        (rate.material_basis === null) === (rate.material_price === null) &&
        [null, 'kg', 'm2'].includes(rate.material_basis),
    )
  );
}
export function workshopMeasurementValid(measurement: WorkshopMeasurement | null | undefined, key: string) {
  if (measurement === null) return true;
  if (!measurement) return false;
  if (key === 'pricing') return 'rates' in measurement && pricingValid(measurement);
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
/** What a rule still lacks before the workshop can confirm it; empty when the confirmation is open. */
export function workshopConfirmationMissing(profile: WorkshopProfile, key: string): string[] {
  const row = profile.rules[key];
  const missing: string[] = (
    [
      [profile.name, 'nom de l’atelier'],
      [row.value, 'valeur et domaine'],
      [row.source, 'source'],
      [row.date, 'date de la source'],
      [row.confirmed_by, 'confirmée par'],
    ] as const
  )
    .filter(([value]) => !value.trim())
    .map(([, label]) => label);
  if (
    profile.schema_version >= 3 &&
    measuredWorkshopKeys(profile.schema_version).includes(key) &&
    (!row.measurement || !workshopMeasurementValid(row.measurement, key))
  )
    missing.push('mesure');
  return missing;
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
/** Schema 5 without loss: every rule, measurement and status is kept; new rubrics arrive empty.
 * From schema 2, measured confirmations reopen, since their measurement is still to enter. */
export function enableNumericWorkshop(profile: WorkshopProfile): WorkshopProfile {
  if (profile.schema_version === workshopSchemaVersion) return profile;
  const added = [...Object.keys(workshopV4Fields), ...Object.keys(workshopPricingFields)].filter(
    (key) => !(key in profile.rules),
  );
  return {
    ...profile,
    schema_version: workshopSchemaVersion,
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
      ...Object.fromEntries(added.map((key) => [key, emptyRule()])),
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
/** Market study of 26 October 2026, §5: comfortable laser-cutting margins for 2 mm Corten.
 * They stay provisional until the workshop confirms them; factors scale them with thickness. */
export const comfortPresetSource =
  'Étude du marché des brise-vue, docs/product/ETUDE_BRISE_VUE_2026-10-26.md §5 : valeurs de confort proposées, non confirmées par l’atelier';
export const comfortPresetDate = '2026-10-26';
const comfortPreset: Record<string, { value: string; measurement?: WorkshopMeasurement }> = {
  bridges: {
    value:
      'Confort 2 mm : ponts et nervures ≥ 4 mm (2 × e) ; viser 6 mm (3 × e) pour un pont long ou qui porte un îlot.',
    measurement: { unit: 'mm', value: 4 },
  },
  holes: {
    value: 'Confort 2 mm : plus petite dimension d’une ouverture ≥ 3 mm (1,5 × e).',
    measurement: { unit: 'mm', value: 3 },
  },
  borders: {
    value: 'Confort 2 mm : bordure pleine de 40 mm au moins, ou chant plié.',
    measurement: { unit: 'mm', value: 40 },
  },
  thickness_factors: {
    value: 'Confort : ponts 2 × e, ouvertures 1,5 × e, bords 2 × e, pour suivre une autre épaisseur.',
    measurement: { bridges: 2, holes: 1.5, borders: 2 },
  },
  inner_radius: {
    value: 'Confort 2 mm : angles intérieurs arrondis à 1 mm (e / 2) au moins.',
    measurement: { unit: 'mm', value: 1 },
  },
  thicknesses: {
    value: 'Confort : 2 mm recommandé (1,5 mm voile facilement, 3 mm pèse 50 % de plus) ; ajour global ≤ 50 %.',
  },
};
/** Fills the comfort rules on schema 4, leaving every confirmed rule and its measurement untouched. */
export function applyComfortPreset(profile: WorkshopProfile): { profile: WorkshopProfile; skipped: string[] } {
  const upgraded = enableNumericWorkshop(profile);
  const skipped: string[] = [];
  const rules = { ...upgraded.rules };
  for (const [key, preset] of Object.entries(comfortPreset)) {
    if (rules[key].status === 'confirmed') {
      skipped.push(key);
      continue;
    }
    rules[key] = {
      ...rules[key],
      value: preset.value,
      source: comfortPresetSource,
      date: comfortPresetDate,
      confirmed_by: '',
      status: 'provisional',
      ...(preset.measurement ? { measurement: preset.measurement } : {}),
    };
  }
  return { profile: { ...upgraded, rules }, skipped };
}
