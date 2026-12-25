import { hasControlChars } from './textGuards.ts';
import { variantDisplayName } from './comparisonDisplay.ts';
type Data = Record<string, any>;
export type NameValues = { name: string; variants: Record<string, string> };
export type NameDraft = {
  schema_version: 1;
  study_id: string;
  base_version: number;
  values: NameValues;
  saved_utc: string;
};
export type DraftStorage = Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>;
export const nameDraftKey = (path: string, study: string) => 'oxypanel.variant-names:' + JSON.stringify([path, study]);
export const storedNames = (study: Data): NameValues => ({
  name: study.name ?? `Épaisseurs — panneau ${study.panel}`,
  variants: Object.fromEntries(
    study.variants.map((row: Data) => [
      String(row.index),
      row.name ?? variantDisplayName({ thickness_mm: row.thickness_mm }),
    ]),
  ),
});
const label = (v: unknown): v is string => typeof v === 'string' && v.length <= 120 && !hasControlChars(v);
export const validNames = (v: NameValues) =>
  [v.name, ...Object.values(v.variants)].every((s) => label(s) && s.trim().length > 0);
export function sameNames(a: NameValues, b: NameValues) {
  const keys = Object.keys(a.variants).sort();
  return (
    a.name.trim() === b.name.trim() &&
    JSON.stringify(keys) === JSON.stringify(Object.keys(b.variants).sort()) &&
    keys.every((k) => a.variants[k].trim() === b.variants[k].trim())
  );
}
export function readNameDraft(raw: string | null, study: string): NameDraft | null {
  if (raw === null) return null;
  if (raw.length > 32768) throw Error('Copie des noms trop volumineuse ; elle est conservée.');
  const d = JSON.parse(raw),
    v = d?.values;
  if (
    d?.schema_version !== 1 ||
    d.study_id !== study ||
    !Number.isSafeInteger(d.base_version) ||
    d.base_version < 0 ||
    typeof d.saved_utc !== 'string' ||
    !Number.isFinite(Date.parse(d.saved_utc)) ||
    !v ||
    !label(v.name) ||
    !v.variants ||
    typeof v.variants !== 'object' ||
    Array.isArray(v.variants) ||
    Object.keys(v.variants).length === 0 ||
    Object.keys(v.variants).length > 64 ||
    !Object.entries(v.variants).every(([k, value]) => /^[1-9][0-9]*$/.test(k) && label(value))
  )
    throw Error('Copie des noms illisible ou incompatible ; elle est conservée.');
  return d;
}
export function nameDraftStatus(d: NameDraft, study: Data) {
  const saved = storedNames(study);
  if (sameNames(d.values, saved)) return 'applied';
  return d.base_version === (study.identity?.version ?? 0) &&
    JSON.stringify(Object.keys(d.values.variants).sort()) === JSON.stringify(Object.keys(saved.variants).sort())
    ? 'recoverable'
    : 'conflict';
}
export function writeNameDraft(
  storage: DraftStorage,
  key: string,
  expected: string | null,
  study: Data,
  values: NameValues,
) {
  if (storage.getItem(key) !== expected)
    throw Error(
      'Une autre fenêtre a modifié la copie locale. Votre saisie reste affichée, mais sa récupération n’est pas enregistrée.',
    );
  const draft: NameDraft = {
    schema_version: 1,
    study_id: study.id,
    base_version: study.identity?.version ?? 0,
    values,
    saved_utc: new Date().toISOString(),
  };
  const raw = JSON.stringify(draft);
  readNameDraft(raw, study.id);
  storage.setItem(key, raw);
  return raw;
}
export function clearNameDraft(storage: DraftStorage, key: string, expected: string | null) {
  // A late save response must not delete newer typing or another window's copy.
  if (storage.getItem(key) !== expected) return false;
  storage.removeItem(key);
  return true;
}
