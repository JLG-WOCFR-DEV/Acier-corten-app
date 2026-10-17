import { maxSectionRotation } from './sectionBending.ts';

/** The section lab's +k puts +z in tension: epsilon_x = k*z = -w''*z.
 * Thus physical displacement has w'' = -k and slope = -rotation_about_Y.
 * The rigid translation/rotation are a comparison gauge, not modelled supports.
 */
export function sectionCentreline(lengthMm: number, curvaturePerMm: number, segments = 60) {
  if (typeof lengthMm !== 'number' || !Number.isFinite(lengthMm) || lengthMm < 0.01 || lengthMm > 10000)
    throw Error('Longueur de ligne médiane hors du domaine 0,01–10 000 mm.');
  if (
    typeof curvaturePerMm !== 'number' ||
    !Number.isFinite(curvaturePerMm) ||
    Math.abs(curvaturePerMm) * lengthMm > maxSectionRotation * (1 + 1e-12)
  )
    throw Error('Courbure hors du domaine de petites rotations du coupon.');
  if (!Number.isInteger(segments) || segments < 2 || segments > 200)
    throw Error('Ligne médiane : 2 à 200 segments entiers requis.');
  const points = Array.from({ length: segments + 1 }, (_, i) => {
    const x = lengthMm * (i / segments);
    return {
      xMm: x,
      zMm: curvaturePerMm === 0 ? 0 : (-curvaturePerMm * x * x) / 2,
      slopeRad: curvaturePerMm === 0 ? 0 : -curvaturePerMm * x,
    };
  });
  return {
    kind: 'linearized_section_centreline' as const,
    qualification: 'not_evaluated' as const,
    lengthMm,
    curvaturePerMm,
    tipDisplacementMm: points.at(-1)!.zMm,
    endSlopeRad: points.at(-1)!.slopeRad,
    points,
  };
}

/** Both shapes share one frame tied to the peak loading, never to the cursor.
 * Display zoom remains uniform; only the declared vertical gain is anisotropic.
 */
export function sectionShapeView(
  lengthMm: number,
  loadedCurvaturePerMm: number,
  currentCurvaturePerMm: number,
  verticalGain = 1,
) {
  if (![1, 5, 20].includes(verticalGain)) throw Error('Amplification verticale autorisée : ×1, ×5 ou ×20.');
  const loaded = sectionCentreline(lengthMm, loadedCurvaturePerMm),
    current = sectionCentreline(lengthMm, currentCurvaturePerMm);
  if (
    Math.abs(currentCurvaturePerMm) > Math.abs(loadedCurvaturePerMm) * (1 + 1e-10) ||
    (currentCurvaturePerMm !== 0 && Math.sign(currentCurvaturePerMm) !== Math.sign(loadedCurvaturePerMm))
  )
    throw Error('La forme sélectionnée ne correspond pas à une décharge du chargement affiché.');
  const scale = Math.min(
    304 / lengthMm,
    loaded.tipDisplacementMm === 0 ? Infinity : 90 / (Math.abs(loaded.tipDisplacementMm) * verticalGain * 1.1),
  );
  const originX = (560 - scale * lengthMm) / 2,
    originY = 140;
  const project = (p: { xMm: number; zMm: number }) => ({
    x: originX + scale * p.xMm,
    y: originY - scale * verticalGain * p.zMm,
  });
  return {
    loaded,
    current,
    verticalGain,
    scalePxPerMm: scale,
    verticalScalePxPerMm: scale * verticalGain,
    originX,
    originY,
    endX: originX + scale * lengthMm,
    verticalTickMm: 90 / (scale * verticalGain),
    loadedPixels: loaded.points.map(project),
    currentPixels: current.points.map(project),
  };
}
