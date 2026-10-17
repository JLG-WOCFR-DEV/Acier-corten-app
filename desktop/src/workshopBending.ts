import type { ViewData } from './plateGeometry';

export type BendSpec = { axis: 'vertical' | 'horizontal'; positionMm: number; angleDeg: number; radiusMm: number };
export type BendSetup = {
  valid: boolean;
  errors: string[];
  warnings: string[];
  start: number;
  end: number;
  length: number;
  extent: number;
  holes: number;
};
export const bendingScope =
  'Aperçu géométrique : effort de presse, retour élastique, déformation permanente, collisions et rupture non calculés.';
export function defaultBend(data: ViewData): BendSpec {
  return {
    axis: 'vertical',
    positionMm: data.width_mm / 2,
    angleDeg: 90,
    radiusMm: Math.max(1, data.thickness_mm * 2),
  };
}
export function bendSetup(data: ViewData, spec: BendSpec): BendSetup {
  const errors: string[] = [],
    warnings: string[] = [];
  const extent = spec.axis === 'vertical' ? data.width_mm : data.height_mm;
  const length = ((spec.radiusMm + data.thickness_mm / 2) * Math.abs(spec.angleDeg) * Math.PI) / 180;
  const start = spec.positionMm - length / 2,
    end = spec.positionMm + length / 2;
  if (data.kind !== 'geometry' || !data.polygons?.length)
    errors.push('Ouvrez la géométrie analysée du panneau pour préparer un pli.');
  const rings = (data.polygons ?? []).flatMap((p) => [p.outer, ...p.holes]);
  if (
    rings.some(
      (ring) => ring.length < 3 || ring.some((p) => p.length < 2 || !Number.isFinite(p[0]) || !Number.isFinite(p[1])),
    )
  )
    errors.push('Les contours du panneau sont invalides.');
  if (rings.reduce((n, ring) => n + ring.length, 0) > 50000)
    errors.push('Motif trop complexe pour cet aperçu de pliage ; simplifiez le contour.');
  if (![data.width_mm, data.height_mm, data.thickness_mm].every((v) => Number.isFinite(v) && v > 0))
    errors.push('Dimensions ou épaisseur de la géométrie invalides.');
  if (!['vertical', 'horizontal'].includes(spec.axis)) errors.push('Direction du pli invalide.');
  if (!Number.isFinite(spec.angleDeg) || Math.abs(spec.angleDeg) > 150)
    errors.push('L’angle doit être compris entre −150° et 150°.');
  if (!Number.isFinite(spec.radiusMm) || spec.radiusMm <= 0)
    errors.push('Renseignez un rayon intérieur strictement positif.');
  if (!Number.isFinite(spec.positionMm) || spec.positionMm <= 0 || spec.positionMm >= extent)
    errors.push('Placez le centre du pli à l’intérieur du panneau.');
  else if (Number.isFinite(length) && (start < 0 || end > extent))
    errors.push('La zone courbe dépasse le panneau : déplacez le pli ou réduisez son angle/rayon.');
  const index = spec.axis === 'vertical' ? 0 : 1;
  const holes = (data.polygons ?? [])
    .flatMap((p) => p.holes)
    .filter((ring) => {
      let low = Infinity,
        high = -Infinity;
      for (const p of ring) {
        low = Math.min(low, p[index]);
        high = Math.max(high, p[index]);
      }
      return low < end && high > start;
    }).length;
  if (holes)
    warnings.push(
      `La zone de pli traverse ${holes} ajour${holes > 1 ? 's' : ''} : continuité et comportement à confirmer avec l’atelier.`,
    );
  if ((data.polygons?.length ?? 0) > 1)
    warnings.push('Le panneau contient plusieurs morceaux de métal ; leur maintien n’est pas représenté.');
  return { valid: !errors.length, errors, warnings, start, end, length, extent, holes };
}
// This is a prescribed path, never a material history or a prediction of springback.
export function bendProgress(stage: number): number {
  if (!Number.isFinite(stage) || stage < 0 || stage > 3) throw Error('Étape géométrique invalide.');
  return stage <= 1 ? stage : stage <= 2 ? 2 - stage : stage - 2;
}
export function bendStage(stage: number): string {
  return stage === 0
    ? 'À plat'
    : stage <= 1
      ? 'Pliage prescrit'
      : stage < 2
        ? 'Dépliage prescrit'
        : stage === 2
          ? 'Retour à plat prescrit'
          : 'Repliage prescrit';
}
export function bendPoint(
  point: [number, number, number],
  data: ViewData,
  spec: BendSpec,
  progress: number,
): [number, number, number] {
  const setup = bendSetup(data, spec);
  if (!setup.valid) throw Error(setup.errors[0]);
  if (point.length !== 3 || !point.every(Number.isFinite)) throw Error('Point géométrique invalide.');
  if (!Number.isFinite(progress) || progress < 0 || progress > 1) throw Error('Progression géométrique invalide.');
  return mapBendPoint(point, spec, setup, data, progress);
}
// Midsurface arc length is preserved. This .5t construction is for visualization,
// not the real neutral-axis position, a bend allowance, or a machine flat pattern.
export function mapBendPoint(
  point: [number, number, number],
  spec: BendSpec,
  setup: BendSetup,
  data: ViewData,
  progress: number,
): [number, number, number] {
  const angle = ((spec.angleDeg * Math.PI) / 180) * progress;
  if (Math.abs(angle) < 1e-9 || setup.length === 0) return [...point];
  const vertical = spec.axis === 'vertical',
    u = point[vertical ? 0 : 1],
    v = point[vertical ? 1 : 0],
    z = point[2];
  const start = setup.start - setup.extent / 2,
    end = setup.end - setup.extent / 2;
  if (u <= start) return [...point];
  const local = Math.min(u, end) - start,
    theta = (angle * local) / setup.length,
    k = angle / setup.length;
  let bent = start + Math.sin(theta) / k - z * Math.sin(theta),
    height = (1 - Math.cos(theta)) / k + z * Math.cos(theta);
  if (u > end) {
    bent += (u - end) * Math.cos(angle);
    height += (u - end) * Math.sin(angle);
  }
  return vertical ? [bent, v, height] : [v, bent, height];
}
export function bendRotation(u: number, setup: BendSetup, spec: BendSpec, progress: number): number {
  if (!setup.length) return 0;
  return (
    ((Math.max(0, Math.min(1, (u - (setup.start - setup.extent / 2)) / setup.length)) * spec.angleDeg * Math.PI) /
      180) *
    progress
  );
}
export function workshopBendNote(data: ViewData, spec: BendSpec, materialName: string, repeat: boolean): string {
  const setup = bendSetup(data, spec);
  if (!setup.valid) throw Error(setup.errors[0]);
  const fmt = (n: number) => new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 3 }).format(n);
  return [
    'DEMANDE DE FAISABILITÉ — PLIAGE ATELIER OXYMAX',
    `Panneau ${data.panel} · révision ${data.revision_id ?? 'non renseignée'}`,
    `Dimensions du panneau à plat : ${fmt(data.width_mm)} × ${fmt(data.height_mm)} mm ; épaisseur ${fmt(data.thickness_mm)} mm.`,
    `Matière renseignée dans le projet : ${materialName || 'non renseignée'} — nuance et certificat à confirmer.`,
    `Pli ${spec.axis === 'vertical' ? 'vertical (parallèle à Y)' : 'horizontal (parallèle à X)'}, centré à ${fmt(spec.positionMm)} mm du bord ${spec.axis === 'vertical' ? 'gauche' : 'inférieur'} du dessin à plat.`,
    `Rotation visée : ${fmt(spec.angleDeg)}° depuis le panneau à plat ; rayon intérieur cible : ${fmt(spec.radiusMm)} mm.`,
    `Opération souhaitée : ${repeat ? 'plier, déplier puis replier au même endroit' : 'un pli unique'}.`,
    ...setup.warnings,
    'Merci de confirmer la nuance, le sens de laminage, le rayon admissible, l’outillage, le retour élastique et la faisabilité près des ajours.',
    ...(repeat
      ? [
          'Merci d’évaluer séparément le risque de fissuration lors du dépliage/repliage, avec essais sur une chute représentative si nécessaire.',
        ]
      : []),
    bendingScope,
    'Les angles intermédiaires sont prescrits. Le retour à plat affiché ne démontre pas qu’un redressement est possible sans fissure.',
    'Le SVG/DXF reste le panneau à plat original. Aucun développé de fabrication ni programme machine n’est produit.',
  ].join('\n');
}
