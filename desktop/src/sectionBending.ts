import { parseMaterialCurve, type MaterialCurve } from './materialCurve.ts';
/** Independent rectangular section, symmetric monotonic uniaxial law, small strain.
 * Positive k puts +z in tension. Never a panel or press/tool contact model.
 */
export type SectionSpec = { thicknessMm: number; widthMm: number; lengthMm: number; curvaturePerMm: number };
export const sectionScope =
  'Banc de section pleine en petites déformations : flexion pure, loi traction/compression symétrique supposée, état initial vierge et un déchargement élastique. Ni panneau ajouré, ni presse, ni cycles, ni rupture.';
export const maxSectionStrain = 0.01,
  maxSectionRotation = 0.1;
export function defaultSection(curve: MaterialCurve, thicknessMm: number): SectionSpec {
  const spec = { thicknessMm, widthMm: 5 * thicknessMm, lengthMm: 20 * thicknessMm };
  // A well-formed import may still be numerically unusable for this model.
  // Let sectionResponse explain that case instead of throwing during React init.
  try {
    const limits = sectionLimits(curve, spec);
    return { ...spec, curvaturePerMm: Math.min(limits.yieldCurvaturePerMm * 1.25, limits.maxCurvaturePerMm * 0.8) };
  } catch {
    return { ...spec, curvaturePerMm: 0 };
  }
}
function totalKnots(curve: MaterialCurve): [number, number][] {
  const nodes: [number, number][] = curve.points.map(([p, s]) => [p + s / curve.E_MPa, s]);
  if (nodes.some(([e]) => !Number.isFinite(e) || e <= 0) || nodes.some(([e], i) => i > 0 && e <= nodes[i - 1][0]))
    throw Error('La courbe ne fournit pas de nœuds de déformation totale exploitables dans ce banc.');
  return nodes;
}
// The sum p + sigma/E is the small-strain approximation used only in this lab.
function stress(nodes: [number, number][], E: number, strain: number): number {
  const e = Math.abs(strain),
    sign = Math.sign(strain);
  if (e <= nodes[0][0]) return E * strain;
  for (let i = 1; i < nodes.length; i++) {
    const [e0, s0] = nodes[i - 1],
      [e1, s1] = nodes[i];
    if (e <= e1) return sign * (s0 + (s1 - s0) * ((e - e0) / (e1 - e0)));
  }
  throw Error('Déformation hors de la courbe : aucune extrapolation dans le banc.');
}
export function sectionLimits(curve: MaterialCurve, spec: Pick<SectionSpec, 'thicknessMm' | 'lengthMm'>) {
  const nodes = totalKnots(curve),
    h = spec.thicknessMm / 2;
  return {
    maxCurvaturePerMm: Math.min(maxSectionStrain / h, maxSectionRotation / spec.lengthMm, nodes.at(-1)![0] / h),
    yieldCurvaturePerMm: nodes[0][0] / h,
  };
}
export function sectionResponse(inputCurve: MaterialCurve, spec: SectionSpec) {
  const curve = parseMaterialCurve(inputCurve),
    { thicknessMm: t, widthMm: b, lengthMm: L, curvaturePerMm: k } = spec;
  if (![t, b, L, k].every((v) => typeof v === 'number' && Number.isFinite(v)))
    throw Error('Dimensions et courbure : nombres finis requis.');
  // Explicit software range, not workshop capability or a recommended coupon.
  if (t < 0.001 || t > 100 || b < 0.01 || b > 10000 || L < 0.01 || L > 10000)
    throw Error(
      'Dimensions hors du domaine logiciel du banc : épaisseur 0,001–100 mm ; largeur et longueur 0,01–10 000 mm.',
    );
  if (t < curve.thickness_range_mm[0] || t > curve.thickness_range_mm[1])
    throw Error('Épaisseur du coupon hors de l’intervalle déclaré pour la courbe.');
  if (L / t < 10) throw Error('Longueur inférieure à dix épaisseurs : hors de l’hypothèse de bande élancée du banc.');
  const E = curve.E_MPa,
    h = t / 2,
    absK = Math.abs(k),
    q = absK * h,
    rotation = absK * L,
    nodes = totalKnots(curve),
    fy = nodes[0][1],
    inertia = (b * t * t * t) / 12,
    EI = E * inertia;
  if (q > maxSectionStrain * (1 + 1e-12))
    throw Error('Déformation de surface supérieure à 1 % : hors du banc en petites déformations.');
  if (rotation > maxSectionRotation * (1 + 1e-12))
    throw Error('Rotation supérieure à 0,1 rad : hors du banc en petites rotations.');
  if (q > nodes.at(-1)![0]) throw Error('Déformation hors de la courbe importée : aucune extrapolation.');
  const limits = sectionLimits(curve, spec);
  if (![EI, limits.yieldCurvaturePerMm, limits.maxCurvaturePerMm].every((v) => Number.isFinite(v) && v > 0))
    throw Error('Rigidité ou bornes numériques non exploitables.');
  const yielded = q > nodes[0][0] * (1 + 1e-12),
    cuts = [0, 1];
  if (q > 0)
    for (const [e] of nodes) {
      const u = e / q;
      if (u > 0 && u < 1) cuts.push(u);
    }
  cuts.sort((a, b) => a - b);
  let integral = 0;
  // Split at every material interface. sigma(u)*u has degree <= 2 on each
  // interval, so two-point Gauss integration is exact up to roundoff.
  for (let i = 1; i < cuts.length; i++) {
    const mid = (cuts[i] + cuts[i - 1]) / 2,
      half = (cuts[i] - cuts[i - 1]) / 2,
      d = half / Math.sqrt(3);
    for (const u of [mid - d, mid + d]) integral += half * stress(nodes, E, q * u) * u;
  }
  const moment = yielded ? Math.sign(k) * 2 * b * h * h * integral : EI * k,
    deltaK = moment / EI;
  const candidate = yielded ? k - deltaK : 0;
  if (Math.sign(k) * candidate < -limits.yieldCurvaturePerMm * 1e-10)
    throw Error('Courbure résiduelle incohérente : résultat numérique refusé.');
  // All residual/yield functions are piecewise affine: check every endpoint,
  // not only the displayed profile samples, to detect reverse yielding.
  let reverseRatio = 0,
    maximumElasticUnloadFraction = 1;
  for (const u of cuts) {
    const peak = stress(nodes, E, q * u),
      threshold = Math.max(fy, peak),
      recovered = yielded ? E * Math.abs(deltaK) * h * u : peak;
    const residual = yielded ? peak - recovered : 0;
    reverseRatio = Math.max(reverseRatio, Math.abs(residual) / threshold);
    // On each affine interval (peak + threshold) / recovered has no interior
    // extremum. The first inverse-yield event is therefore at an interface.
    if (recovered > 0)
      maximumElasticUnloadFraction = Math.min(maximumElasticUnloadFraction, (peak + threshold) / recovered);
  }
  const unloadingValid = reverseRatio <= 1 + 1e-10,
    residualCurvature = unloadingValid ? (yielded ? Math.sign(k) * Math.max(0, Math.sign(k) * candidate) : 0) : null;
  const profile = Array.from({ length: 81 }, (_, i) => {
    const z = t * (i / 80 - 0.5),
      peak = stress(nodes, E, k * z),
      elasticTrial = E * k * z;
    return {
      zMm: z,
      peakStressMPa: peak,
      plasticStrain: yielded ? Math.max(0, Math.abs(k * z) - Math.abs(peak) / E) : 0,
      residualStressMPa: unloadingValid ? (yielded ? peak - E * deltaK * z : 0) : null,
      elasticTrialStressMPa: elasticTrial,
    };
  });
  let residualIntegral = 0;
  if (unloadingValid && yielded)
    for (let i = 1; i < cuts.length; i++) {
      const mid = (cuts[i] + cuts[i - 1]) / 2,
        half = (cuts[i] - cuts[i - 1]) / 2,
        d = half / Math.sqrt(3);
      for (const u of [mid - d, mid + d])
        residualIntegral += half * (stress(nodes, E, q * u) - E * Math.abs(deltaK) * h * u) * u;
    }
  const residualMoment = unloadingValid
    ? residualIntegral === 0
      ? 0
      : Math.sign(k) * 2 * b * h * h * residualIntegral
    : null;
  const output = {
    kind: 'small_strain_section_reference' as const,
    qualification: 'not_evaluated' as const,
    spec: { ...spec },
    source: {
      grade: curve.grade,
      deliveryState: curve.delivery_state,
      provenance: curve.provenance,
      source: curve.source,
    },
    scope: sectionScope,
    assumptions: [
      'ε ≈ εp + σ/E ; approximation des mesures importées en petites déformations',
      'Loi uniaxiale symétrique et écrouissage isotrope supposés ; aucun effet Bauschinger identifié',
      'Sections planes, section rectangulaire pleine, effort axial nul par symétrie',
      'Aucun contact, trou, fixation, anisotropie complète, température variable ou endommagement',
    ],
    limits: { ...limits, maxSurfaceStrain: maxSectionStrain, maxRotationRad: maxSectionRotation },
    yielded,
    surfacePlasticFraction: yielded ? Math.max(0, 1 - nodes[0][0] / q) : 0,
    inertiaMm4: inertia,
    yieldMomentNmm: (fy * b * t * t) / 6,
    momentNmm: moment,
    loadedCurvaturePerMm: k,
    loadedRotationRad: k * L,
    surfaceStrain: q,
    peakSurfaceStressMPa: Math.abs(stress(nodes, E, k * h)),
    peakSurfacePlasticStrain: profile.at(-1)!.plasticStrain,
    unloading: {
      status: unloadingValid ? 'elastic_unloading_computed' : 'reverse_yield_not_modelled',
      maximumElasticUnloadFraction: unloadingValid ? 1 : maximumElasticUnloadFraction,
      reverseYieldRatio: reverseRatio,
      residualCurvaturePerMm: residualCurvature,
      residualRotationRad: residualCurvature === null ? null : residualCurvature * L,
      residualMomentNmm: residualMoment,
      axialResultantN: unloadingValid ? 0 : null,
    },
    profile,
  };
  const numbers = [
    moment,
    output.yieldMomentNmm,
    output.peakSurfaceStressMPa,
    reverseRatio,
    ...profile.flatMap((p) => [
      p.zMm,
      p.peakStressMPa,
      p.plasticStrain,
      p.elasticTrialStressMPa,
      ...(p.residualStressMPa === null ? [] : [p.residualStressMPa]),
    ]),
    ...(residualCurvature === null ? [] : [residualCurvature, residualMoment!]),
  ];
  if (!numbers.every(Number.isFinite)) throw Error('Résultat non fini : domaine numérique du banc dépassé.');
  if (residualMoment !== null && Math.abs(residualMoment) > Math.max(Math.abs(moment), output.yieldMomentNmm) * 1e-9)
    throw Error('Équilibre après déchargement non satisfait : résultat refusé.');
  return output;
}

type SectionResult = ReturnType<typeof sectionResponse>;
function unloadState(result: SectionResult, E: number, fraction: number) {
  if (typeof fraction !== 'number' || !Number.isFinite(fraction) || fraction < 0 || fraction > 1)
    throw Error('Fraction de déchargement : nombre fini entre 0 et 1 requis.');
  if (fraction > result.unloading.maximumElasticUnloadFraction)
    throw Error('Plastification inverse : cet état dépasse la décharge élastique calculable.');
  const complete = fraction === 1,
    deltaK = result.yielded ? result.momentNmm / (E * result.inertiaMm4) : result.loadedCurvaturePerMm;
  const curvature = complete
    ? result.unloading.residualCurvaturePerMm!
    : result.loadedCurvaturePerMm - fraction * deltaK;
  const profile = result.profile.map((p) => ({
    zMm: p.zMm,
    stressMPa: complete
      ? p.residualStressMPa!
      : fraction === 0
        ? p.peakStressMPa
        : result.yielded
          ? p.peakStressMPa - fraction * E * deltaK * p.zMm
          : (1 - fraction) * p.peakStressMPa,
    plasticStrain: p.plasticStrain,
  }));
  const output = {
    qualification: 'not_evaluated' as const,
    unloadFraction: fraction,
    remainingMomentFraction: 1 - fraction,
    appliedMomentNmm: fraction === 1 || result.momentNmm === 0 ? 0 : (1 - fraction) * result.momentNmm,
    curvaturePerMm: curvature,
    rotationRad: curvature * result.spec.lengthMm,
    surfaceTotalStrain: (Math.abs(curvature) * result.spec.thicknessMm) / 2,
    completeUnloading: complete,
    profile,
  };
  if (
    ![
      curvature,
      output.appliedMomentNmm,
      output.rotationRad,
      output.surfaceTotalStrain,
      ...profile.flatMap((p) => [p.stressMPa, p.plasticStrain]),
    ].every(Number.isFinite)
  )
    throw Error('Décharge non finie : domaine numérique dépassé.');
  return output;
}
/** A state on the same elastic unload branch, not a new virgin loading. */
export function sectionUnloadState(curve: MaterialCurve, spec: SectionSpec, fraction: number) {
  return unloadState(sectionResponse(curve, spec), curve.E_MPa, fraction);
}
/** Includes the last admissible state at inverse-yield onset. No samples beyond it. */
export function sectionUnloadPath(curve: MaterialCurve, spec: SectionSpec, steps = 20) {
  if (!Number.isInteger(steps) || steps < 1 || steps > 200)
    throw Error('Parcours de décharge : 1 à 200 intervalles entiers requis.');
  const result = sectionResponse(curve, spec),
    limit = result.unloading.maximumElasticUnloadFraction;
  return {
    kind: 'elastic_section_unload_path' as const,
    qualification: 'not_evaluated' as const,
    status: limit === 1 ? 'complete_elastic_unload' : 'stopped_at_reverse_yield',
    maximumElasticUnloadFraction: limit,
    states: Array.from({ length: steps + 1 }, (_, i) =>
      unloadState(result, curve.E_MPa, i === steps ? limit : limit * (i / steps)),
    ),
  };
}
