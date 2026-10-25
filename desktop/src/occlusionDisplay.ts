/** One line for the share of the view a panel stops, square on and from the side (occlusion.py). */
const finite = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);
const percent = (value: number) => `${Math.round(value * 100)} %`;

/** « Occulte 62 % de face, 73 % à 45° », with every measured angle; null when the analysis predates it. */
export function occlusionText(metrics: unknown): { summary: string; detail: string } | null {
  const occlusion = (metrics as { occlusion?: { angles_deg?: unknown; occluded?: unknown; thickness_mm?: unknown } })
    ?.occlusion;
  const angles = occlusion?.angles_deg,
    occluded = occlusion?.occluded;
  if (!Array.isArray(angles) || !Array.isArray(occluded) || angles.length !== occluded.length || !angles.length)
    return null;
  if (!angles.every(finite) || !occluded.every(finite)) return null;
  const at = (angle: number) => (angle === 0 ? 'de face' : `à ${angle}°`);
  const parts = angles.map((angle, i) => `${percent(occluded[i])} ${at(angle)}`);
  const thickness = finite(occlusion?.thickness_mm) ? `${occlusion.thickness_mm.toLocaleString('fr-FR')} mm` : null;
  return {
    summary: `Occulte ${parts.join(', ')}`,
    detail:
      'Part du regard arrêtée par le métal, en se déplaçant le long du panneau' +
      (thickness ? ` (chants de ${thickness} compris)` : '') +
      ' ; sans cadre, poteaux ni distance de l’observateur.',
  };
}
