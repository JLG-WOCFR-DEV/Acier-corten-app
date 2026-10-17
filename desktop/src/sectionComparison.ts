import type { MaterialCurve } from './materialCurve';
import { sectionUnloadState, sectionScope, type SectionSpec } from './sectionBending.ts';
import { sectionCentreline } from './sectionShape.ts';

/** Recompute both states on one virgin loading and its admissible elastic branch.
 * Differences are consulted minus remembered; cursor direction is not a cycle.
 */
export function sectionUnloadComparison(
  curve: MaterialCurve,
  spec: SectionSpec,
  referenceFraction: number,
  selectedFraction: number,
) {
  const state = (fraction: number) => {
    const s = sectionUnloadState(curve, spec, fraction);
    return { ...s, tipDisplacementMm: sectionCentreline(spec.lengthMm, s.curvaturePerMm).tipDisplacementMm };
  };
  const reference = state(referenceFraction),
    selected = state(selectedFraction);
  return {
    kind: 'elastic_section_unload_comparison' as const,
    qualification: 'not_evaluated' as const,
    scope: sectionScope,
    differenceConvention: 'selected_minus_reference' as const,
    reference,
    selected,
    difference: {
      appliedMomentNmm: selected.appliedMomentNmm - reference.appliedMomentNmm,
      curvaturePerMm: selected.curvaturePerMm - reference.curvaturePerMm,
      rotationRad: selected.rotationRad - reference.rotationRad,
      tipDisplacementMm: selected.tipDisplacementMm - reference.tipDisplacementMm,
    },
  };
}
