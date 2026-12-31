import { comparisonMatches, exportCapture, variantMetric, type ExportCapture } from './variantForm.ts';

export const variantValueHeaders = [
  { key: 'thickness_mm', label: 'Épaisseur', unit: 'mm' },
  { key: 'mass_kg', label: 'Masse', unit: 'kg' },
  { key: 'reference_weight_N', label: 'Poids de référence', unit: 'N' },
  { key: 'max_displacement_mm', label: 'Déplacement maximal', unit: 'mm' },
  { key: 'min_uz_mm', label: 'Uz minimal', unit: 'mm' },
  { key: 'max_uz_mm', label: 'Uz maximal', unit: 'mm' },
  { key: 'max_von_mises_MPa', label: 'Contrainte de von Mises', unit: 'MPa' },
  { key: 'yield_ratio', label: 'Rapport à la limite', unit: 'σ/fy' },
  { key: 'solver_seconds', label: 'Temps solveur', unit: 's' },
] as const;

export type ValueSortKey = (typeof variantValueHeaders)[number]['key'];
export type SortKey = 'stored' | 'name' | ValueSortKey;
export type SortDirection = 'asc' | 'desc';

type VariantRow = {
  index?: number;
  name?: unknown;
  thickness_mm?: unknown;
  status?: string;
  missing_reason?: string | null;
  solver_seconds?: unknown;
  [key: string]: unknown;
};

function finiteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

/** Display name only. The stored string is kept whole, including a 120-character name. */
export function variantDisplayName(row: { name?: unknown; thickness_mm?: unknown }): string {
  if (typeof row.name === 'string') return row.name;
  if (finiteNumber(row.thickness_mm)) return `Tôle ${String(row.thickness_mm).replace('.', ',')} mm`;
  return 'Variante';
}

function sortValue(row: VariantRow, key: ValueSortKey): number | null {
  if (key === 'thickness_mm') return finiteNumber(row.thickness_mm) && row.thickness_mm > 0 ? row.thickness_mm : null;
  if (key === 'solver_seconds')
    return finiteNumber(row.solver_seconds) && row.solver_seconds >= 0 ? row.solver_seconds : null;
  return variantMetric(row, key);
}

/** Display order only. Absent metrics stay last in both directions and are never sorted as zero. */
export function sortVariantRows<T extends VariantRow>(rows: readonly T[], key: SortKey, direction: SortDirection): T[] {
  const ordered = rows.map((row, order) => ({ row, order }));
  if (key === 'stored') return ordered.map((item) => item.row);
  ordered.sort((left, right) => {
    if (key === 'name') {
      const delta = variantDisplayName(left.row).localeCompare(variantDisplayName(right.row), 'fr', {
        sensitivity: 'base',
        numeric: true,
      });
      return (direction === 'asc' ? delta : -delta) || left.order - right.order;
    }
    const a = sortValue(left.row, key);
    const b = sortValue(right.row, key);
    if (a === null || b === null) return a === b ? left.order - right.order : a === null ? 1 : -1;
    return (direction === 'asc' ? a - b : b - a) || left.order - right.order;
  });
  return ordered.map((item) => item.row);
}

export type CurvePoint = { index: number; thickness: number; value: number; name: string };
export type CurveAbsence = {
  index: number;
  name: string;
  thickness_mm: number | null;
  status?: string;
  missing_reason?: string | null;
  reason?: string;
};

export function curveSeries(
  rows: readonly VariantRow[],
  metric: string,
): { measured: CurvePoint[]; absent: CurveAbsence[] } {
  const measured: CurvePoint[] = [];
  const absent: CurveAbsence[] = [];
  rows.forEach((row, position) => {
    const index = finiteNumber(row.index) ? row.index : position;
    const value = variantMetric(row, metric);
    const thickness = row.thickness_mm;
    if (value !== null && finiteNumber(thickness) && thickness > 0) {
      measured.push({ index, thickness, value, name: variantDisplayName(row) });
    } else {
      absent.push({
        index,
        name: variantDisplayName(row),
        thickness_mm: finiteNumber(thickness) ? thickness : null,
        status: row.status,
        missing_reason: row.missing_reason ?? null,
        reason: typeof row.reason === 'string' ? row.reason : undefined,
      });
    }
  });
  measured.sort((a, b) => a.thickness - b.thickness || a.index - b.index);
  return { measured, absent };
}

export type VariantIdentity = {
  thicknesses_mm: number[];
  material: string | null;
  density_kg_m3: number | null;
  support: string | null;
  pressure_MPa: number | null;
  gravity_m_s2: number[] | null;
  revision_id: string | null;
};

export function variantIdentity(study: {
  revision_id?: unknown;
  thicknesses_mm?: unknown;
  variants?: { thickness_mm?: unknown }[];
  context?: {
    support?: unknown;
    loads?: { pressure_MPa?: unknown; gravity_m_s2?: unknown };
    material?: { name?: unknown; density_kg_m3?: unknown };
  } | null;
}): VariantIdentity {
  const listed = Array.isArray(study.thicknesses_mm) ? study.thicknesses_mm.filter(finiteNumber) : [];
  const thicknesses = listed.length
    ? listed
    : (study.variants ?? []).flatMap((row) => (finiteNumber(row.thickness_mm) ? [row.thickness_mm] : []));
  const material = study.context?.material;
  const loads = study.context?.loads;
  const gravity =
    Array.isArray(loads?.gravity_m_s2) && loads.gravity_m_s2.every(finiteNumber) ? loads.gravity_m_s2 : null;
  return {
    thicknesses_mm: thicknesses,
    material: typeof material?.name === 'string' && material.name.trim() ? material.name : null,
    density_kg_m3: finiteNumber(material?.density_kg_m3) ? material.density_kg_m3 : null,
    support: typeof study.context?.support === 'string' && study.context.support ? study.context.support : null,
    pressure_MPa: finiteNumber(loads?.pressure_MPa) ? loads.pressure_MPa : null,
    gravity_m_s2: gravity,
    revision_id: typeof study.revision_id === 'string' && study.revision_id ? study.revision_id : null,
  };
}

export type VariantExportRequest = {
  study: string;
  index_a: number;
  index_b: number;
  signature: string | null;
  contents: 'light' | 'complete';
  capture: ExportCapture | null;
};

export function variantExportRequest(input: {
  studyId: string;
  indexA: number;
  indexB: number;
  signature?: string;
  contents: 'light' | 'complete';
  comparison: {
    study_id?: string;
    index_a?: number;
    index_b?: number;
    result_signature_sha256?: string;
    superposition_allowed?: boolean;
    variants?: ExportCapture['variants'];
  } | null;
  camera: ExportCapture['camera'];
  field: string;
  amplification: number;
  localScale: boolean;
}): VariantExportRequest {
  const signature = typeof input.signature === 'string' ? input.signature : null;
  const shown = comparisonMatches(input.comparison, input.studyId, input.indexA, input.indexB, signature ?? undefined)
    ? input.comparison
    : null;
  return {
    study: input.studyId,
    index_a: input.indexA,
    index_b: input.indexB,
    signature,
    contents: input.contents,
    capture: exportCapture(shown, input.camera, input.field, input.amplification, input.localScale),
  };
}

export type ProjectExportSide = { path: string; run_id: string; signature: string };

export function projectExportSelection(
  comparison: { results?: { path?: unknown; id?: unknown; signature?: unknown }[] } | null,
): { left: ProjectExportSide; right: ProjectExportSide } | null {
  const rows = comparison?.results;
  if (!rows || rows.length < 2) return null;
  const side = (row: { path?: unknown; id?: unknown; signature?: unknown } | undefined): ProjectExportSide | null =>
    row && typeof row.path === 'string' && typeof row.id === 'string' && typeof row.signature === 'string'
      ? { path: row.path, run_id: row.id, signature: row.signature }
      : null;
  const left = side(rows[0]);
  const right = side(rows[1]);
  return left && right ? { left, right } : null;
}

/** Readable French delta for cutting finding counts in project comparison (A4). */
export function formatFindingsDelta(delta: number): string {
  if (delta === 0) return 'même nombre de constats';
  const count = Math.abs(delta);
  const noun = count === 1 ? 'constat' : 'constats';
  return delta < 0 ? `${count} ${noun} de moins` : `${count} ${noun} de plus`;
}
