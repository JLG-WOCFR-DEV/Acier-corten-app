import { emptyBendingStudy, parseBendingStudy, type BendingStudy } from './bendingStudy.ts';
import { readStrictJson } from './strictJson.ts';
import type { ViewData } from './plateGeometry';

export const studyTransferLimit = 100000;
type Stock = { width_mm: number; height_mm: number; thickness_mm: number };
export type StudyTransfer = {
  schema_version: 1;
  kind: 'BendingStudyTransfer';
  units: 'mm';
  stock: Stock;
  study: BendingStudy;
};
function exactObject(value: unknown, keys: string[], label: string): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw Error(`${label} : objet requis.`);
  const raw = value as Record<string, unknown>;
  if (Object.keys(raw).some((key) => !keys.includes(key)) || keys.some((key) => !Object.hasOwn(raw, key)))
    throw Error(`${label} : champs absents ou inconnus.`);
  return raw;
}
function stock(value: unknown): Stock {
  const keys = ['width_mm', 'height_mm', 'thickness_mm'] as const,
    raw = exactObject(value, [...keys], 'Dimensions');
  for (const key of keys)
    if (typeof raw[key] !== 'number' || !Number.isFinite(raw[key]) || raw[key] <= 0)
      throw Error('Dimensions : nombres finis strictement positifs requis.');
  return {
    width_mm: raw.width_mm as number,
    height_mm: raw.height_mm as number,
    thickness_mm: raw.thickness_mm as number,
  };
}
export function parseStudyTransfer(value: unknown): StudyTransfer {
  const raw = exactObject(value, ['schema_version', 'kind', 'units', 'stock', 'study'], 'Dossier transférable');
  if (raw.kind !== 'BendingStudyTransfer' || raw.schema_version !== 1)
    throw Error('Type ou version du dossier transférable non reconnu.');
  if (raw.units !== 'mm') throw Error('Dimensions en millimètres requises ; aucune conversion automatique.');
  const study = exactObject(raw.study, Object.keys(emptyBendingStudy()), 'Dossier matière et outillage');
  // Applicability is tied to a particular bend/sequence and never travels with references.
  return {
    schema_version: 1,
    kind: 'BendingStudyTransfer',
    units: 'mm',
    stock: stock(raw.stock),
    study: { ...parseBendingStudy(study), limitsApplicable: false },
  };
}
export function readStudyTransfer(text: string): StudyTransfer {
  return parseStudyTransfer(
    readStrictJson(
      text,
      studyTransferLimit,
      'JSON invalide. Importez un dossier matière et outillage exporté par l’app.',
    ),
  );
}
export function serializeStudyTransfer(study: BendingStudy, data: Pick<ViewData, keyof Stock>): string {
  const output =
    JSON.stringify(
      parseStudyTransfer({
        schema_version: 1,
        kind: 'BendingStudyTransfer',
        units: 'mm',
        stock: { width_mm: data.width_mm, height_mm: data.height_mm, thickness_mm: data.thickness_mm },
        study,
      }),
      null,
      2,
    ) + '\n';
  // Every exported dossier can be imported under the same byte limit.
  readStudyTransfer(output);
  return output;
}
export function studyTransferConflicts(transfer: StudyTransfer, data: Pick<ViewData, keyof Stock>): string[] {
  const current = stock({ width_mm: data.width_mm, height_mm: data.height_mm, thickness_mm: data.thickness_mm });
  const labels = { width_mm: 'Largeur', height_mm: 'Hauteur', thickness_mm: 'Épaisseur' } as const;
  return (Object.keys(labels) as (keyof Stock)[])
    .filter((key) => transfer.stock[key] !== current[key])
    .map((key) => `${labels[key]} du dossier : ${transfer.stock[key]} mm ; panneau courant : ${current[key]} mm.`);
}
