export type SheetFormat = { width_mm: number | null; height_mm: number | null };
export type WorkshopMeasurement =
  | { unit: 'mm'; value: number }
  | { unit: 'mm'; minimum: number | null; maximum: number | null }
  | { process: WorkshopProcess }
  | { unit: 'mm'; formats: SheetFormat[] }
  | { bridges: number | null; holes: number | null; borders: number | null }
  | {
      unit: 'm/m2';
      value: number;
      domain?: { grade: string; process: WorkshopProcess; thickness_mm: number | null; window_mm: number | null };
    }
  | { outer_layer: string; inner_layer: string; direction: DxfDirection }
  | { finish: WorkshopFinish }
  | { unit: 'mm'; value: number; length_mm: number }
  | { unit: '%'; value: number }
  | { unit: 'kg'; value: number }
  | { unit: 'mm/m'; value: number }
  | SheetPlacement;
/** How pieces sit on a sheet. Null answers stay visible and keep the rule from being saved. */
export type SheetPlacement = {
  unit: 'mm';
  edge_mm: number | null;
  spacing_mm: number | null;
  edges_deducted: boolean | null;
  spacing_covers_cut: boolean | null;
  rotations: 'none' | 'half_turn' | 'quarter_turns' | 'free' | null;
  face: 'free' | 'fixed' | null;
};
/** Grade, thickness and process a confirmation was given for. */
export type WorkshopScope = { grade: string | null; thickness_mm: number; process: WorkshopProcess };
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
/** Schema 6 rules: references that bounded the verdict without a way to confirm them. Handling (an
 * existing rubric) also takes its measurement there, in kg per person. */
export const workshopV6Fields: Record<string, string> = {
  long_bridges: 'Ponts longs (largeur minimale au-delà d’une longueur)',
  open_area: 'Ajour global maximal',
};
/** Schema 7 rules: what the workshop alone can say about slots, kerf, warp and the use of a sheet. */
export const workshopV7Fields: Record<string, string> = {
  slots: 'Largeur minimale des fentes',
  kerf: 'Largeur du trait de coupe',
  warp: 'Voile admis après découpe',
  placement: 'Placement sur la tôle',
};
export const v6MeasuredKeys = [...Object.keys(workshopV6Fields), 'handling'];
/** Rules that cannot be confirmed without their measurement, by schema. */
export const measuredWorkshopKeys = (version: number) =>
  version >= 6
    ? [
        ...numericWorkshopKeys,
        ...Object.keys(workshopV4Fields),
        ...v6MeasuredKeys,
        ...(version >= 7 ? Object.keys(workshopV7Fields) : []),
      ]
    : version >= 4
      ? [...numericWorkshopKeys, ...Object.keys(workshopV4Fields)]
      : numericWorkshopKeys;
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
/** Labels of a profile's rules: schemas 4 and 6 add their rubrics to the stored ones. */
export function workshopFields(fields: Record<string, string>, version: number): Record<string, string> {
  const base = Object.fromEntries(
    Object.entries(fields).filter(
      ([key]) => !(key in workshopV4Fields) && !(key in workshopV6Fields) && !(key in workshopV7Fields),
    ),
  );
  if (version >= 7) return { ...base, ...workshopV4Fields, ...workshopV6Fields, ...workshopV7Fields };
  if (version >= 6) return { ...base, ...workshopV4Fields, ...workshopV6Fields };
  return version >= 4 ? { ...base, ...workshopV4Fields } : base;
}
export type WorkshopRule = {
  domain?: WorkshopScope | null;
  measurement?: WorkshopMeasurement | null;
  value: string;
  source: string;
  date: string;
  status: 'provisional' | 'confirmed';
  confirmed_by: string;
};
export type StockEntry = {
  reference: string;
  grade: string;
  source: string;
  date: string;
  thickness_mm: number | null;
  tolerance_mm: number | null;
  width_mm: number | null;
  height_mm: number | null;
  process: Exclude<WorkshopProcess, 'to_confirm'>;
  availability: 'capacity' | 'quote' | 'confirmed';
};
export type WorkshopProfile = {
  schema_version: 2 | 3 | 4 | 5 | 6 | 7;
  stock?: StockEntry[];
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
  scope?: WorkshopScope;
  outside_scope?: string[];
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
    ![2, 3, 4, 5, 6, 7].includes(p?.schema_version) ||
    (p.schema_version >= 5 &&
      (!Array.isArray(p.stock) ||
        p.stock.length > 48 ||
        !p.stock.every(
          (r: StockEntry) =>
            r && ['reference', 'grade', 'source', 'date'].every((k) => typeof r[k as keyof StockEntry] === 'string'),
        ))) ||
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
    return (
      'unit' in measurement &&
      measurement.unit === 'm/m2' &&
      positive(measurement.value, 1000) &&
      (!measurement.domain ||
        (!!measurement.domain.grade.trim() &&
          measurement.domain.grade.length <= 40 &&
          ['laser_fibre', 'plasma', 'jet_eau'].includes(measurement.domain.process) &&
          positive(measurement.domain.thickness_mm, 500) &&
          positive(measurement.domain.window_mm, 2000) &&
          measurement.domain.window_mm! >= 10))
    );
  if (key === 'inner_radius' || key === 'lead_in')
    return 'value' in measurement && measurement.unit === 'mm' && positive(measurement.value);
  if (key === 'long_bridges')
    return (
      'length_mm' in measurement &&
      measurement.unit === 'mm' &&
      positive(measurement.value, 500) &&
      positive(measurement.length_mm, 20000)
    );
  if (key === 'open_area')
    return 'unit' in measurement && measurement.unit === '%' && positive(measurement.value) && measurement.value < 100;
  if (key === 'slots' || key === 'kerf')
    return (
      'value' in measurement && measurement.unit === 'mm' && positive(measurement.value, key === 'slots' ? 500 : 20)
    );
  if (key === 'warp') return 'unit' in measurement && measurement.unit === 'mm/m' && positive(measurement.value, 100);
  if (key === 'placement')
    return (
      'edge_mm' in measurement &&
      [measurement.edge_mm, measurement.spacing_mm].every((v) => v === 0 || positive(v, 1000)) &&
      [measurement.edges_deducted, measurement.spacing_covers_cut].every((v) => typeof v === 'boolean') &&
      ['none', 'half_turn', 'quarter_turns', 'free'].includes(measurement.rotations ?? '') &&
      ['free', 'fixed'].includes(measurement.face ?? '')
    );
  if (key === 'handling') return 'unit' in measurement && measurement.unit === 'kg' && positive(measurement.value, 200);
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
/** Schema 4 without loss: every rule, measurement and status is kept; new rubrics arrive empty.
 * From schema 2, measured confirmations reopen, since their measurement is still to enter. */
export function enableNumericWorkshop(profile: WorkshopProfile): WorkshopProfile {
  if (profile.schema_version >= 4) return profile;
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
/** Schema 6 without loss: schema 4 first, then the reference rubrics (empty, provisional) and an
 * empty sheet catalogue when there was none. As for schema 3, a confirmed handling rule without its
 * mass reopens, since that measurement is still to enter. */
export function enableReferenceWorkshop(profile: WorkshopProfile): WorkshopProfile {
  if (profile.schema_version >= 6) return profile;
  const upgraded = enableNumericWorkshop(profile);
  const handling = upgraded.rules.handling;
  return {
    ...upgraded,
    schema_version: 6,
    stock: upgraded.stock ?? [],
    rules: {
      ...upgraded.rules,
      handling: handling.measurement ? handling : { ...handling, measurement: null, status: 'provisional' },
      ...Object.fromEntries(Object.keys(workshopV6Fields).map((key) => [key, emptyRule()])),
    },
  };
}
/** Schema 7 without loss: schema 6 first, then slots, kerf, warp and placement. A confirmation given
 * before keeps its text, but the sheet it was given for was never recorded: it is to be asked again. */
export function enableScopedWorkshop(profile: WorkshopProfile): WorkshopProfile {
  if (profile.schema_version >= 7) return profile;
  const upgraded = enableReferenceWorkshop(profile);
  return {
    ...upgraded,
    schema_version: 7,
    rules: Object.fromEntries(
      [
        ...Object.entries(upgraded.rules),
        ...Object.keys(workshopV7Fields).map((key) => [key, emptyRule()] as const),
      ].map(([key, row]) => [key, { ...row, domain: null }]),
    ),
  };
}
/** Confirms a rule for the sheet of this project. The engine records that sheet itself when saving. */
export function confirmForScope(profile: WorkshopProfile, key: string, scope?: WorkshopScope): WorkshopProfile {
  const next = changeWorkshopRule(profile, key, 'status', 'confirmed');
  if (profile.schema_version < 7) return next;
  return { ...next, rules: { ...next.rules, [key]: { ...next.rules[key], domain: scope ?? null } } };
}
/** A confirmation given for another sheet, and not given again since. */
export const toReconfirm = (state: WorkshopState, profile: WorkshopProfile, key: string) =>
  profile.rules[key].status === 'confirmed' &&
  !!state.outside_scope?.includes(key) &&
  JSON.stringify(profile.rules[key]) === JSON.stringify(state.profile.rules[key]);
export function scopeText(scope: WorkshopScope): string {
  const process = workshopProcesses.find(([id]) => id === scope.process);
  return [
    scope.grade ?? 'nuance à préciser',
    `${scope.thickness_mm.toLocaleString('fr-FR')} mm`,
    scope.process === 'to_confirm' || !process ? 'procédé à confirmer' : process[1].toLowerCase(),
  ].join(', ');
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

/** Confirmations of the kept profile that a renamed one no longer holds: another workshop has to give them itself. */
export function reopenedRules(
  kept: Pick<WorkshopProfile, 'name' | 'rules'>,
  next: Pick<WorkshopProfile, 'name' | 'rules'>,
) {
  if (kept.name === next.name) return 0;
  return Object.entries(kept.rules).filter(
    ([key, rule]) => rule.status === 'confirmed' && next.rules[key]?.status !== 'confirmed',
  ).length;
}
