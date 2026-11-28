import { hasControlChars } from './textGuards.ts';
import { readStrictJson } from './strictJson.ts';
/** Preparatory monotonic hardening data. Never applied to the production solver. */
export type MaterialCurve = {
  schema_version: 1;
  kind: 'MonotonicMaterialCurve';
  units: { stress: 'MPa'; strain: '1' };
  stress_measure: 'cauchy';
  strain_measure: 'equivalent_plastic_logarithmic';
  grade: string;
  delivery_state: string;
  source: string;
  provenance: 'synthetic' | 'declared_external';
  E_MPa: number;
  poisson: number;
  thickness_range_mm: [number, number];
  test_orientation: 'longitudinal' | 'transverse' | 'unknown';
  temperature_C: number | null;
  points: [number, number][]; // [equivalent plastic strain, true stress in MPa]
};
export const curveFileLimit = 100000,
  curvePointLimit = 512;
const keys = [
  'schema_version',
  'kind',
  'units',
  'stress_measure',
  'strain_measure',
  'grade',
  'delivery_state',
  'source',
  'provenance',
  'E_MPa',
  'poisson',
  'thickness_range_mm',
  'test_orientation',
  'temperature_C',
  'points',
];
function object(value: unknown, label: string): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw Error(`${label} : objet requis.`);
  return value as Record<string, unknown>;
}
function exactKeys(value: Record<string, unknown>, required: string[], label: string) {
  if (Object.keys(value).some((k) => !required.includes(k)) || required.some((k) => !Object.hasOwn(value, k)))
    throw Error(`${label} : champs absents ou inconnus.`);
}
function finite(value: unknown, label: string): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) throw Error(`${label} : nombre fini requis.`);
  return value;
}
function text(value: unknown, label: string): string {
  if (
    typeof value !== 'string' ||
    !value.trim() ||
    value.length > 2000 ||
    hasControlChars(value, { del: true, separators: true })
  )
    throw Error(`${label} : texte non vide sur une ligne requis (2 000 caractères maximum).`);
  return value.trim();
}
export function parseMaterialCurve(value: unknown): MaterialCurve {
  const raw = object(value, 'Courbe');
  exactKeys(raw, keys, 'Courbe');
  if (raw.schema_version !== 1 || raw.kind !== 'MonotonicMaterialCurve')
    throw Error('Version ou type de courbe non pris en charge.');
  const units = object(raw.units, 'Unités');
  exactKeys(units, ['stress', 'strain'], 'Unités');
  if (units.stress !== 'MPa' || units.strain !== '1')
    throw Error('Unités requises : contrainte en MPa et déformation sans unité (1), pas en pourcentage.');
  if (raw.stress_measure !== 'cauchy' || raw.strain_measure !== 'equivalent_plastic_logarithmic')
    throw Error(
      'Courbe requise : contrainte vraie et déformation plastique équivalente logarithmique. Aucune conversion automatique de données conventionnelles ou totales.',
    );
  if (!['synthetic', 'declared_external'].includes(raw.provenance as string))
    throw Error('Origine requise : synthetic ou declared_external.');
  if (!['longitudinal', 'transverse', 'unknown'].includes(raw.test_orientation as string))
    throw Error('Orientation d’essai invalide.');
  const E = finite(raw.E_MPa, 'Module de Young'),
    poisson = finite(raw.poisson, 'Coefficient de Poisson');
  if (
    E <= 0 ||
    poisson <= -1 ||
    poisson >= 0.5 ||
    ![E / (2 * (1 + poisson)), E / (3 * (1 - 2 * poisson))].every((v) => Number.isFinite(v) && v > 0)
  )
    throw Error('Paramètres élastiques isotropes non exploitables : E > 0 et −1 < ν < 0,5 requis.');
  if (!Array.isArray(raw.thickness_range_mm) || raw.thickness_range_mm.length !== 2)
    throw Error('Intervalle d’épaisseur [minimum, maximum] requis.');
  const min = finite(raw.thickness_range_mm[0], 'Épaisseur minimale'),
    max = finite(raw.thickness_range_mm[1], 'Épaisseur maximale');
  if (min <= 0 || max < min) throw Error('Intervalle d’épaisseur invalide.');
  const temperature = raw.temperature_C === null ? null : finite(raw.temperature_C, 'Température d’essai');
  if (temperature !== null && temperature <= -273.15) throw Error('Température d’essai physiquement invalide.');
  if (!Array.isArray(raw.points) || raw.points.length < 2 || raw.points.length > curvePointLimit)
    throw Error(`De 2 à ${curvePointLimit} points requis.`);
  let previous: [number, number] | undefined;
  const points: [number, number][] = raw.points.map((point: unknown, index: number) => {
    if (!Array.isArray(point) || point.length !== 2)
      throw Error(`Point ${index + 1} : paire [déformation plastique, contrainte vraie] requise.`);
    const strain = finite(point[0], `Déformation au point ${index + 1}`),
      stress = finite(point[1], `Contrainte au point ${index + 1}`);
    if (strain < 0 || stress <= 0)
      throw Error(`Point ${index + 1} : déformation positive ou nulle et contrainte strictement positive requises.`);
    if (index === 0 && strain !== 0)
      throw Error('Le premier point doit être à déformation plastique nulle ; aucun seuil d’écoulement n’est inventé.');
    if (previous && (strain <= previous[0] || stress < previous[1]))
      throw Error(
        `Point ${index + 1} : déformations strictement croissantes et contraintes non décroissantes requises. Un adoucissement nécessite un modèle dédié.`,
      );
    if (!Number.isFinite(stress / E)) throw Error(`Point ${index + 1} : rapport contrainte/E non exploitable.`);
    previous = [strain, stress];
    return previous;
  });
  return {
    schema_version: 1,
    kind: 'MonotonicMaterialCurve',
    units: { stress: 'MPa', strain: '1' },
    stress_measure: 'cauchy',
    strain_measure: 'equivalent_plastic_logarithmic',
    grade: text(raw.grade, 'Nuance'),
    delivery_state: text(raw.delivery_state, 'État de livraison'),
    source: text(raw.source, 'Source'),
    provenance: raw.provenance as MaterialCurve['provenance'],
    E_MPa: E,
    poisson,
    thickness_range_mm: [min, max],
    test_orientation: raw.test_orientation as MaterialCurve['test_orientation'],
    temperature_C: temperature,
    points,
  };
}
// Native JSON.parse accepts duplicate keys. Reject those instead of choosing one.
export function readMaterialCurve(text: string): MaterialCurve {
  return parseMaterialCurve(
    readStrictJson(text, curveFileLimit, 'JSON invalide. Importez le format de courbe documenté.'),
  );
}
export function serializeMaterialCurve(curve: MaterialCurve): string {
  return JSON.stringify(parseMaterialCurve(curve), null, 2) + '\n';
}
export function stressAt(curve: MaterialCurve, strain: number): number {
  if (!Number.isFinite(strain) || strain < 0 || strain > curve.points.at(-1)![0])
    throw Error('Déformation hors de la courbe : aucune extrapolation.');
  for (let i = 1; i < curve.points.length; i++) {
    const [x0, y0] = curve.points[i - 1],
      [x1, y1] = curve.points[i];
    if (strain <= x1) return y0 + (y1 - y0) * ((strain - x0) / (x1 - x0));
  }
  throw Error('Courbe inexploitable.');
}
export function assessMaterialCurve(
  curve: MaterialCurve,
  context: { grade: string; deliveryState: string; thicknessMm: number },
  repeat: boolean,
) {
  const errors: string[] = [],
    missing: string[] = [],
    notes: string[] = [];
  if (!context.grade.trim()) missing.push('Nuance du dossier pour comparer la courbe');
  else if (curve.grade !== context.grade.trim()) errors.push('La nuance de la courbe diffère de celle du dossier.');
  if (!context.deliveryState.trim()) missing.push('État de livraison du dossier pour comparer la courbe');
  else if (curve.delivery_state !== context.deliveryState.trim())
    errors.push('L’état de livraison de la courbe diffère de celui du dossier.');
  const [min, max] = curve.thickness_range_mm;
  if (!Number.isFinite(context.thicknessMm) || context.thicknessMm < min || context.thicknessMm > max)
    errors.push('L’épaisseur du panneau est hors de l’intervalle déclaré pour la courbe.');
  if (curve.provenance === 'synthetic')
    notes.push('Données synthétiques : recette logicielle uniquement, aucune matière réelle qualifiée.');
  else
    notes.push('Source externe déclarée : données et représentativité à vérifier, aucune qualification automatique.');
  if (curve.test_orientation === 'unknown') missing.push('Orientation de l’éprouvette par rapport au laminage');
  if (curve.temperature_C === null) missing.push('Température de l’essai');
  notes.push('Une courbe monotone ne décrit ni l’anisotropie complète, ni l’historique cyclique, ni la fissuration.');
  if (repeat) notes.push('Pli-dépli-repli : courbe monotone insuffisante ; loi cyclique et essais dédiés nécessaires.');
  return {
    status: errors.length
      ? 'inconsistent'
      : missing.length
        ? 'incomplete'
        : curve.provenance === 'synthetic'
          ? 'synthetic'
          : 'declared',
    errors,
    missing,
    notes,
    qualification: 'not_evaluated' as const,
  };
}
export function materialCurveNote(curve: MaterialCurve): string {
  return [
    `COURBE MONOTONE — ${curve.provenance === 'synthetic' ? 'SYNTHÉTIQUE' : 'SOURCE EXTERNE DÉCLARÉE'}`,
    `Nuance : ${curve.grade} ; état : ${curve.delivery_state}.`,
    `Source : ${curve.source}.`,
    `E = ${curve.E_MPa} MPa ; ν = ${curve.poisson}.`,
    `Épaisseur déclarée : ${curve.thickness_range_mm[0]} à ${curve.thickness_range_mm[1]} mm ; température : ${curve.temperature_C ?? 'inconnue'}${curve.temperature_C === null ? '' : ' °C'} ; orientation d’essai : ${curve.test_orientation}.`,
    'Contrainte vraie (MPa), déformation plastique équivalente logarithmique (sans unité).',
    `Domaine déclaré : 0 à ${curve.points.at(-1)![0]} ; ${curve.points.length} points ; aucune extrapolation.`,
    ...curve.points.map(([strain, stress]) => `${strain} ; ${stress}`),
    'Courbe conservée pour préparation ; non appliquée au solveur du panneau. Effort, retour élastique et fissuration non évalués.',
  ].join('\n');
}
export function syntheticMaterialCurve(): MaterialCurve {
  return {
    schema_version: 1,
    kind: 'MonotonicMaterialCurve',
    units: { stress: 'MPa', strain: '1' },
    stress_measure: 'cauchy',
    strain_measure: 'equivalent_plastic_logarithmic',
    grade: 'MATIÈRE FICTIVE — RECETTE',
    delivery_state: 'SYNTHÉTIQUE',
    source: 'Exemple de recette logicielle — aucune mesure matière réelle',
    provenance: 'synthetic',
    E_MPa: 210000,
    poisson: 0.3,
    thickness_range_mm: [0.5, 10],
    test_orientation: 'unknown',
    temperature_C: null,
    points: [
      [0, 250],
      [0.01, 275],
      [0.04, 320],
      [0.1, 360],
    ],
  };
}
