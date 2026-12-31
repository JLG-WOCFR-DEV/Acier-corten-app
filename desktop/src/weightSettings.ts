export const weightSupports = ['clamped_bottom', 'clamped_perimeter', 'simply_supported_perimeter'] as const;
export type WeightSupport = (typeof weightSupports)[number];
export type WeightSettings = { thickness: number; density: number; inclination: number; support: WeightSupport };

// Apart from selfWeight: the library and the parameters check these inputs at startup, the calculation loads on demand.
export function weightSettingsError(settings: WeightSettings): string | null {
  if (!Number.isFinite(settings.thickness) || settings.thickness < 0.5 || settings.thickness > 12)
    return 'Épaisseur : saisir une valeur entre 0,5 et 12 mm.';
  if (!Number.isFinite(settings.density) || settings.density < 1000 || settings.density > 12000)
    return 'Masse volumique : saisir une valeur entre 1 000 et 12 000 kg/m³.';
  if (!Number.isFinite(settings.inclination) || settings.inclination < 0 || settings.inclination > 90)
    return 'Inclinaison : saisir une valeur entre 0° (verticale) et 90° (couchée).';
  if (!weightSupports.includes(settings.support)) return 'Choisir un appui proposé.';
  return null;
}
