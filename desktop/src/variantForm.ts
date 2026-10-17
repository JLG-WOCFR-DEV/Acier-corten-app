export const defaultThicknesses = [1, 1.5, 2, 3];

export type ExportCapture = {
  camera: { position: number[]; target: number[] } | null;
  field: string;
  range: string;
  amplification: number;
  local_scale: boolean;
  variants: {
    index: number;
    thickness_mm?: number;
    max_displacement_mm?: number | null;
    min_uz_mm?: number | null;
    max_uz_mm?: number | null;
    max_von_mises_MPa?: number | null;
  }[];
};

export function exportCapture(
  comparison: { superposition_allowed?: boolean; variants?: ExportCapture['variants'] } | null,
  camera: ExportCapture['camera'],
  field: string,
  amplification: number,
  localScale: boolean,
): ExportCapture | null {
  if (!comparison?.superposition_allowed || !comparison.variants?.length) return null;
  if (!['stress', 'yield', 'metal'].includes(field) || !Number.isFinite(amplification) || amplification < 0)
    return null;
  return {
    camera,
    field,
    range:
      field === 'yield' ? 'rapport fixe 0 à 2' : field === 'metal' ? 'sans échelle' : localScale ? 'locale' : 'commune',
    amplification,
    local_scale: field === 'stress' && localScale,
    variants: comparison.variants.map((variant) => ({
      index: variant.index,
      thickness_mm: variant.thickness_mm,
      max_displacement_mm: variant.max_displacement_mm ?? null,
      min_uz_mm: variant.min_uz_mm ?? null,
      max_uz_mm: variant.max_uz_mm ?? null,
      max_von_mises_MPa: variant.max_von_mises_MPa ?? null,
    })),
  };
}

export function comparisonMatches(
  comparison: { study_id?: string; index_a?: number; index_b?: number; result_signature_sha256?: string } | null,
  study: string,
  a: number,
  b: number,
  signature?: string,
) {
  return (
    !!comparison &&
    comparison.study_id === study &&
    comparison.index_a === a &&
    comparison.index_b === b &&
    typeof signature === 'string' &&
    /^[a-f0-9]{64}$/.test(signature) &&
    comparison.result_signature_sha256 === signature
  );
}

/** Failed/refused attempts never reuse scalar values left on an older row. */
export function variantMetric(
  row: { status?: string; missing_reason?: string | null; [key: string]: unknown },
  key: string,
): number | null {
  const value = row[key];
  return row.status === 'completed' && !row.missing_reason && typeof value === 'number' && Number.isFinite(value)
    ? value
    : null;
}

export function thicknessErrors(values: number[]) {
  const errors: string[] = [];
  if (!Array.isArray(values) || values.length < 2 || values.length > 8)
    errors.push('Indiquer entre 2 et 8 épaisseurs.');
  values.forEach((value, index) => {
    if (!Number.isFinite(value) || value <= 0)
      errors.push(`Épaisseur ${index + 1} : nombre fini strictement positif requis.`);
  });
  const finite = values.filter((value) => Number.isFinite(value));
  for (let i = 0; i < finite.length; i++)
    for (let j = i + 1; j < finite.length; j++) {
      if (Math.abs(finite[i] - finite[j]) <= 1e-9)
        errors.push('Les épaisseurs doivent rester distinctes. La liste n’est pas réordonnée ni dédoublonnée.');
    }
  return [...new Set(errors)];
}

export type MeasuredPoint = { thickness: number; value: number };

export function measuredPoints(
  rows: { status?: string; thickness_mm?: number; missing_reason?: string | null; [key: string]: unknown }[],
  key: string,
): MeasuredPoint[] {
  return rows
    .flatMap((row) => {
      const value = variantMetric(row, key);
      if (
        value === null ||
        typeof row.thickness_mm !== 'number' ||
        !Number.isFinite(row.thickness_mm) ||
        row.thickness_mm <= 0
      )
        return [];
      return [{ thickness: row.thickness_mm, value }];
    })
    .sort((a, b) => a.thickness - b.thickness);
}
