export const defaultThicknesses = [1, 1.5, 2, 3];

export function comparisonMatches(comparison: {study_id?:string;index_a?:number;index_b?:number}|null, study:string, a:number, b:number) {
  return !!comparison && comparison.study_id===study && comparison.index_a===a && comparison.index_b===b;
}

export function thicknessErrors(values: number[]) {
  const errors: string[] = [];
  if (!Array.isArray(values) || values.length < 2 || values.length > 8) errors.push('Indiquer entre 2 et 8 épaisseurs.');
  values.forEach((value, index) => {
    if (!Number.isFinite(value) || value <= 0) errors.push(`Épaisseur ${index + 1} : nombre fini strictement positif requis.`);
  });
  const finite = values.filter(value => Number.isFinite(value));
  for (let i = 0; i < finite.length; i++) for (let j = i + 1; j < finite.length; j++) {
    if (Math.abs(finite[i] - finite[j]) <= 1e-9) errors.push('Les épaisseurs doivent rester distinctes. La liste n’est pas réordonnée ni dédoublonnée.');
  }
  return [...new Set(errors)];
}

export type MeasuredPoint = {thickness: number; value: number};

export function measuredPoints(rows: {status?: string; thickness_mm?: number; missing_reason?: string | null; [key: string]: unknown}[], key: string): MeasuredPoint[] {
  return rows.flatMap(row => {
    const value = row[key];
    if (row.status !== 'completed' || row.missing_reason || typeof value !== 'number' || !Number.isFinite(value) || typeof row.thickness_mm !== 'number') return [];
    return [{thickness: row.thickness_mm, value}];
  }).sort((a, b) => a.thickness - b.thickness);
}
