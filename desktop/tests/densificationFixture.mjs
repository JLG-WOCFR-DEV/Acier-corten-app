/** Simulated answers of `propose_privacy_variants`, for the model tests and the browser recipe. */
const svg =
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 1800"><path fill="black" fill-rule="evenodd" d="M0 0H900V1800H0ZM60 60V1740H840V60Z"/></svg>';
const base = {
  schema_version: 1,
  purpose: 'privacy_variants_not_applied',
  base_revision: 'rev-1',
  wanted: ['Voisin debout'],
  assembly_mm: [900, 1800],
  bands_mm: [[265, 415, 370, 460]],
  limiting: null,
  variants: [],
  refused: [],
};
const variant = (kind, label, parameters, change = {}) => ({
  kind,
  label,
  parameters,
  openings_changed: 3,
  mass_delta_kg: 0.92,
  cut_length_delta_mm: -1240,
  added_metal_mm2: 39000,
  verdict: { status: 'ok', label: 'Découpable selon les seuils provisoires' },
  conflicts: [],
  situations: [{ name: 'Voisin debout', verdict: 'met', before_percent: 25, after_percent: 14.8 }],
  assembly_svg: svg,
  ...change,
});
export const found = {
  ...base,
  variants: [
    variant('shrink', 'Resserrer les ajours', { margin_mm: 7.4 }),
    variant(
      'bars',
      'Ajouter des barres',
      { bar_mm: 28, pitch_mm: 57.5 },
      {
        cut_length_delta_mm: 3746,
        conflicts: [{ message: 'Ouverture étroite à vérifier avec l’atelier.', blocking: false }],
      },
    ),
  ],
  refused: [{ kind: 'close', label: 'Fermer des ajours', reason: 'Les ajours de la bande ne suffisent pas.' }],
};
export const limited = {
  ...base,
  limiting: {
    name: 'Voisin debout',
    visible_percent: 13.3,
    limit_percent: 10,
    through_gap_percent: 13.3,
    around_frame_percent: 0,
    through_cutout_percent: 0,
  },
};
export const incompatible = {
  ...found,
  variants: found.variants.map((row) => ({
    ...row,
    verdict: { status: 'blocked', label: 'Non découpable selon les seuils provisoires' },
    conflicts: [{ message: 'La flexion dépasse la limite élastique.', blocking: true }],
  })),
};
export const nothing = { ...base, refused: found.refused };
