import { hasControlChars } from './textGuards.ts';
import { assessMaterialCurve, materialCurveNote, parseMaterialCurve, type MaterialCurve } from './materialCurve.ts';
import { bendSetup, type BendSpec } from './workshopBendingModel.ts';
import type { ViewData } from './plateGeometry';

// References are declarations to collect, not constitutive parameters or solver results.
export type BendingStudy = {
  grade: string;
  deliveryState: string;
  certificate: string;
  rolling: 'unknown' | 'X' | 'Y';
  edges: string;
  curveSource: string;
  cyclicSource: string;
  damageSource: string;
  method: 'unknown' | 'air' | 'bottoming' | 'coining';
  dieOpeningMm: number | null;
  punchRadiusMm: number | null;
  toolSource: string;
  minRadiusMm: number | null;
  minFlangeMm: number | null;
  limitSource: string;
  limitsApplicable: boolean;
  materialCurve: MaterialCurve | null;
};
export const emptyBendingStudy = (): BendingStudy => ({
  grade: '',
  deliveryState: '',
  certificate: '',
  rolling: 'unknown',
  edges: '',
  curveSource: '',
  cyclicSource: '',
  damageSource: '',
  method: 'unknown',
  dieOpeningMm: null,
  punchRadiusMm: null,
  toolSource: '',
  minRadiusMm: null,
  minFlangeMm: null,
  limitSource: '',
  limitsApplicable: false,
  materialCurve: null,
});
export const studyFields = {
  grade: 'Nuance exacte',
  deliveryState: 'État de livraison',
  certificate: 'Référence du certificat matière',
  edges: 'État des bords découpés',
  curveSource: 'Référence des données élastoplastiques',
  cyclicSource: 'Référence des essais / données cycliques',
  damageSource: 'Référence des essais de fissuration',
  toolSource: 'Référence de l’outillage et de son plan',
  limitSource: 'Référence des limites atelier',
} as const;
export const studyNumbers = {
  dieOpeningMm: 'Ouverture de matrice',
  punchRadiusMm: 'Rayon du poinçon',
  minRadiusMm: 'Rayon intérieur minimal déclaré',
  minFlangeMm: 'Aile minimale déclarée',
} as const;
export const methodLabels = {
  unknown: 'À confirmer',
  air: 'Pliage en l’air',
  bottoming: 'Pliage en fond de matrice',
  coining: 'Frappe / matriçage',
} as const;
export function parseBendingStudy(value: unknown): BendingStudy {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw Error('Dossier de pliage invalide.');
  const raw = value as Record<string, unknown>,
    out = emptyBendingStudy();
  for (const key of Object.keys(studyFields) as (keyof typeof studyFields)[]) {
    const text = raw[key];
    if (typeof text !== 'string' || text.length > 2000 || hasControlChars(text, { del: true }))
      throw Error(`Référence invalide : ${studyFields[key]}.`);
    out[key] = text.trim();
  }
  for (const key of Object.keys(studyNumbers) as (keyof typeof studyNumbers)[]) {
    const number = raw[key];
    if (
      number !== null &&
      (typeof number !== 'number' ||
        !Number.isFinite(number) ||
        number < 0 ||
        (key !== 'punchRadiusMm' && number === 0))
    )
      throw Error(`Valeur invalide : ${studyNumbers[key]}.`);
    out[key] = number as number | null;
  }
  if (
    !['unknown', 'X', 'Y'].includes(raw.rolling as string) ||
    !Object.hasOwn(methodLabels, raw.method as string) ||
    typeof raw.limitsApplicable !== 'boolean'
  )
    throw Error('Sens de laminage, procédé ou portée des limites invalide.');
  out.materialCurve =
    raw.materialCurve === undefined || raw.materialCurve === null ? null : parseMaterialCurve(raw.materialCurve);
  out.rolling = raw.rolling as BendingStudy['rolling'];
  out.method = raw.method as BendingStudy['method'];
  out.limitsApplicable = raw.limitsApplicable;
  return out;
}
export function assessBendingStudy(data: ViewData, spec: BendSpec, repeat: boolean, study: BendingStudy) {
  const geometry = bendSetup(data, spec),
    missing: string[] = [],
    conflicts: string[] = [],
    notes: string[] = [...geometry.warnings];
  const required = ['grade', 'deliveryState', 'certificate', 'edges', 'curveSource', 'toolSource'] as const;
  for (const key of required) if (!study[key].trim()) missing.push(studyFields[key]);
  if (study.rolling === 'unknown') missing.push('Sens de laminage dans le dessin à plat');
  if (study.method === 'unknown') missing.push('Procédé de pliage');
  for (const key of Object.keys(studyNumbers) as (keyof typeof studyNumbers)[]) {
    const value = study[key];
    if (value !== null && (!Number.isFinite(value) || value < 0 || (key !== 'punchRadiusMm' && value === 0)))
      conflicts.push(`${studyNumbers[key]} : valeur invalide.`);
  }
  if (study.dieOpeningMm === null) missing.push(studyNumbers.dieOpeningMm);
  if (study.punchRadiusMm === null) missing.push(studyNumbers.punchRadiusMm);
  if (repeat) {
    if (!study.cyclicSource.trim()) missing.push(studyFields.cyclicSource);
    if (!study.damageSource.trim()) missing.push(studyFields.damageSource);
  }
  const hasLimits = study.minRadiusMm !== null || study.minFlangeMm !== null;
  if (hasLimits) {
    if (!study.limitSource.trim()) missing.push(studyFields.limitSource);
    if (!study.limitsApplicable)
      missing.push('Applicabilité des limites à cette nuance, épaisseur, orientation, angle, procédé et séquence');
  }
  const compare = hasLimits && study.limitSource.trim() && study.limitsApplicable && geometry.valid;
  if (compare) {
    if (study.minRadiusMm !== null && Number.isFinite(study.minRadiusMm) && spec.radiusMm < study.minRadiusMm)
      conflicts.push(`Rayon cible ${spec.radiusMm} mm inférieur au minimum déclaré ${study.minRadiusMm} mm.`);
    // These distances are to the axis on rectangular stock, never actual tool support or usable flange lengths.
    if (
      study.minFlangeMm !== null &&
      Number.isFinite(study.minFlangeMm) &&
      Math.min(spec.positionMm, geometry.extent - spec.positionMm) < study.minFlangeMm
    )
      conflicts.push(
        'Distance axe/bord du rectangle inférieure à l’aile minimale déclarée : implantation à revoir avec l’atelier.',
      );
    notes.push(
      'Comparaison aux limites déclarées uniquement ; support réel, accès aux outils et aile utile non calculés.',
    );
  }
  if (!hasLimits) notes.push('Aucune limite atelier renseignée : rayon minimal et aile utile non évalués.');
  else if (!compare)
    notes.push('Limites non comparées tant que leur source et leur applicabilité ne sont pas confirmées.');
  if (study.rolling !== 'unknown')
    notes.push(
      `Axe du pli ${(spec.axis === 'horizontal' && study.rolling === 'X') || (spec.axis === 'vertical' && study.rolling === 'Y') ? 'parallèle' : 'perpendiculaire'} au sens de laminage déclaré.`,
    );
  if (study.method === 'bottoming' || study.method === 'coining')
    notes.push(
      'Le procédé exige sa propre description de contact et de course ; aucune équivalence avec le pliage en l’air n’est appliquée.',
    );
  if (repeat) notes.push('Un rayon minimal donné pour un pli unique ne qualifie pas une séquence pli-dépli-repli.');
  if (geometry.valid && spec.angleDeg === 0)
    conflicts.push('Rotation nulle : aucun pli à préparer pour l’étude mécanique.');
  let curveAssessment: ReturnType<typeof assessMaterialCurve> | null = null;
  if (study.materialCurve) {
    const curve = assessMaterialCurve(
      study.materialCurve,
      { grade: study.grade, deliveryState: study.deliveryState, thicknessMm: data.thickness_mm },
      repeat,
    );
    curveAssessment = curve;
    conflicts.push(...curve.errors);
    missing.push(...curve.missing);
    notes.push(...curve.notes);
  }
  const errors = [...geometry.errors, ...conflicts];
  return {
    status: errors.length ? 'inconsistent' : missing.length ? 'incomplete' : 'documented',
    errors,
    missing,
    notes,
    curveAssessment,
    qualification: 'not_evaluated' as const,
  };
}
export function bendingStudyNote(data: ViewData, spec: BendSpec, repeat: boolean, study: BendingStudy): string {
  const assessment = assessBendingStudy(data, spec, repeat, study);
  const fields = Object.entries(studyFields).map(
    ([key, label]) => `${label} : ${study[key as keyof typeof studyFields].trim() || 'non renseignée'}.`,
  );
  const numbers = Object.entries(studyNumbers).map(
    ([key, label]) =>
      `${label} : ${study[key as keyof typeof studyNumbers] ?? 'non renseigné'}${study[key as keyof typeof studyNumbers] === null ? '' : ' mm'}.`,
  );
  return [
    ...(study.materialCurve ? [materialCurveNote(study.materialCurve)] : ['Courbe numérique monotone : non jointe.']),
    'DOSSIER PRÉPARATOIRE — AUCUN CALCUL MÉCANIQUE DE PLIAGE',
    ...fields,
    `Sens de laminage déclaré : ${study.rolling === 'unknown' ? 'inconnu' : study.rolling}.`,
    `Procédé : ${methodLabels[study.method]}.`,
    ...numbers,
    `Applicabilité des limites au cas complet : ${study.limitsApplicable ? 'déclarée par l’utilisateur, à vérifier avec l’atelier' : 'non confirmée'}.`,
    ...assessment.errors.map((x) => `Incohérence : ${x}`),
    ...assessment.missing.map((x) => `À recueillir : ${x}`),
    ...assessment.notes,
    `Dossier ${assessment.status === 'documented' ? 'renseigné (références non vérifiées)' : assessment.status === 'inconsistent' ? 'incohérent' : 'incomplet'}. Effort, retour élastique, fissuration et faisabilité : non évalués.`,
  ].join('\n');
}
export function studyStorageKey(data: ViewData): string | null {
  return data.current && data.revision_id
    ? `oxypanel:bending-study:v1:${JSON.stringify([data.revision_id, data.panel, data.width_mm, data.height_mm, data.thickness_mm])}`
    : null;
}
export function readStudyDraft(text: string | null): BendingStudy {
  if (text === null) return emptyBendingStudy();
  if (text.length > 100000) throw Error('Dossier local trop volumineux.');
  const envelope = JSON.parse(text);
  if (![1, 2].includes(envelope?.schema_version) || envelope?.kind !== 'BendingStudyDraft')
    throw Error('Version du dossier local non reconnue.');
  if (envelope.schema_version === 2 && !Object.hasOwn(envelope.study ?? {}, 'materialCurve'))
    throw Error('Courbe absente du format de dossier version 2.');
  // Applicability belongs to the current bend/sequence, which is not restored with this dossier.
  return { ...parseBendingStudy(envelope.study), limitsApplicable: false };
}
export function serializeStudyDraft(study: BendingStudy): string {
  return JSON.stringify({
    schema_version: 2,
    kind: 'BendingStudyDraft',
    study: { ...parseBendingStudy(study), limitsApplicable: false },
  });
}
