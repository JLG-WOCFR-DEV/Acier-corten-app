/** Site and mounting of a project (site_conditions.py): defaults, bounds and their cited provenance. */
export type SiteSupports = 'two_posts' | 'top_bottom_rails' | 'four_edges' | 'posts_with_brackets' | 'ground_stakes';
/** Section of a traverse: `depth_mm` across the sheet (wind direction), `breadth_mm` in its plane. */
export type StiffenerSection =
  | { shape: 'tube'; depth_mm: number; breadth_mm: number; wall_mm: number }
  | { shape: 'flat'; depth_mm: number; breadth_mm: number };
/** Without a section the traverse is only a label: drawn and quoted, never counted as a support. */
export type SiteStiffeners = { count: number; profile: string; section?: StiffenerSection };
export type Site = {
  schema_version: 1;
  wind_pressure_kN_m2: number;
  cp_net: number;
  load_factor: number;
  supports: SiteSupports;
  brackets_per_edge: number | null;
  /** Planted depth from the bottom edge; present only for `ground_stakes`. */
  embedment_mm?: number;
  /** Optional horizontal traverses anchored to posts or frame (1 to 3); omitted when absent. */
  horizontal_stiffeners?: SiteStiffeners;
  deflection_ratio: number;
  source: string;
};
type NumericKey = 'wind_pressure_kN_m2' | 'cp_net' | 'load_factor' | 'deflection_ratio';

/** Provisional defaults, each cited until a site study or Oxymax confirms it. */
export const SITE_DEFAULTS: Site = {
  schema_version: 1,
  wind_pressure_kN_m2: 0.6,
  cp_net: 1.3,
  load_factor: 1.5,
  supports: 'two_posts',
  brackets_per_edge: null,
  deflection_ratio: 100,
  source: '',
};
export const SITE_FIELDS: { key: NumericKey; label: string; unit: string; min: number; max: number; cite: string }[] = [
  {
    key: 'wind_pressure_kN_m2',
    label: 'Vent de référence',
    unit: 'kN/m²',
    min: 0.05,
    max: 5,
    cite: 'Défaut provisoire 0,6 kN/m² : ordre de grandeur d’un jardin peu exposé, à établir pour le site.',
  },
  {
    key: 'cp_net',
    label: 'Coefficient de pression cp_net',
    unit: '',
    min: 0.1,
    max: 4,
    cite: 'Défaut provisoire 1,3 : mur isolé plein, EN 1991-1-4 §7.4.1, à confirmer.',
  },
  {
    key: 'load_factor',
    label: 'Coefficient de charge γ',
    unit: '',
    min: 1,
    max: 3,
    cite: 'Défaut provisoire 1,5 : action variable à l’état limite ultime (EN 1990). La flèche se lit sans γ.',
  },
  {
    key: 'deflection_ratio',
    label: 'Flèche admissible, portée /',
    unit: '',
    min: 20,
    max: 1000,
    cite: 'Défaut provisoire L/100, indicateur seulement : la poutre ignore l’effet de membrane de la tôle.',
  },
];
export const SITE_SUPPORTS: [SiteSupports, string][] = [
  ['two_posts', 'Deux poteaux (bords verticaux)'],
  ['top_bottom_rails', 'Rails haut et bas (bords horizontaux)'],
  ['four_edges', 'Cadre sur les quatre bords'],
  ['posts_with_brackets', 'Poteaux avec pattes de fixation'],
  ['ground_stakes', 'Planté au sol (pied encastré)'],
];
/** Spike of the stake panels sold in garden centres. */
export const DEFAULT_EMBEDMENT_MM = 200;
/** Provisional horizontal traverse section for stiffness estimation. */
export const DEFAULT_STIFFENER_PROFILE = 'Tube carré 40 × 40 × 3 mm';
/** Common sections; the app checks each as a beam between its fixings before counting it as a support. */
export const STIFFENER_PRESETS: readonly { profile: string; section: StiffenerSection }[] = [
  { profile: 'Tube carré 30 × 30 × 2 mm', section: { shape: 'tube', depth_mm: 30, breadth_mm: 30, wall_mm: 2 } },
  { profile: DEFAULT_STIFFENER_PROFILE, section: { shape: 'tube', depth_mm: 40, breadth_mm: 40, wall_mm: 3 } },
  { profile: 'Tube carré 50 × 50 × 3 mm', section: { shape: 'tube', depth_mm: 50, breadth_mm: 50, wall_mm: 3 } },
  {
    profile: 'Tube rectangulaire 60 × 40 × 3 mm (60 mm dans le sens du vent)',
    section: { shape: 'tube', depth_mm: 60, breadth_mm: 40, wall_mm: 3 },
  },
  { profile: 'Plat 40 × 5 mm sur chant', section: { shape: 'flat', depth_mm: 40, breadth_mm: 5 } },
];
export const DEFAULT_STIFFENER_SECTION = STIFFENER_PRESETS[1].section;
/** Index of the preset holding exactly this section, or -1 for a custom or missing one. */
export const stiffenerPresetIndex = (section: StiffenerSection | undefined) =>
  section
    ? STIFFENER_PRESETS.findIndex(
        (preset) =>
          preset.section.shape === section.shape &&
          preset.section.depth_mm === section.depth_mm &&
          preset.section.breadth_mm === section.breadth_mm &&
          (preset.section.shape !== 'tube' || (section.shape === 'tube' && preset.section.wall_mm === section.wall_mm)),
      )
    : -1;

/** The site with its supports changed: brackets, planted depth and stiffeners stay only where allowed. */
export function withSupports(site: Site, supports: SiteSupports): Site {
  const { embedment_mm, horizontal_stiffeners, ...rest } = site;
  return {
    ...rest,
    supports,
    brackets_per_edge: supports === 'posts_with_brackets' ? (site.brackets_per_edge ?? 3) : null,
    ...(supports === 'ground_stakes'
      ? { embedment_mm: embedment_mm ?? DEFAULT_EMBEDMENT_MM }
      : horizontal_stiffeners
        ? { horizontal_stiffeners: { ...horizontal_stiffeners } }
        : {}),
  };
}

/** Set or clear horizontal stiffeners (count 0 removes them, 1..3 sets them with a profile). New ones
 *  start on the default tube with its section; `section: null` removes the section (label only). */
export function withHorizontalStiffeners(
  site: Site,
  count: number,
  profile?: string,
  section?: StiffenerSection | null,
): Site {
  const { horizontal_stiffeners, ...rest } = site;
  if (count <= 0 || site.supports === 'ground_stakes') return rest;
  const kept =
    section === null
      ? undefined
      : (section ?? (horizontal_stiffeners ? horizontal_stiffeners.section : DEFAULT_STIFFENER_SECTION));
  return {
    ...rest,
    horizontal_stiffeners: {
      count,
      profile: profile ?? horizontal_stiffeners?.profile ?? DEFAULT_STIFFENER_PROFILE,
      ...(kept ? { section: { ...kept } } : {}),
    },
  };
}

function sectionDesignation(section: StiffenerSection): string {
  const preset = STIFFENER_PRESETS[stiffenerPresetIndex(section)];
  if (preset) return preset.profile;
  const tube = section.shape === 'tube';
  const sizes = [section.depth_mm, section.breadth_mm, ...(tube ? [section.wall_mm] : [])];
  const dimensions = sizes.map((n) => (Number.isFinite(n) ? String(n).replace('.', ',') : '…')).join(' × ');
  return tube ? `Tube ${dimensions} mm` : `Plat ${dimensions} mm sur chant`;
}

/** Keep an operator's reference while updating the suggested name as dimensions change. */
export function withStiffenerSection(site: Site, section: StiffenerSection): Site {
  const stiffener = site.horizontal_stiffeners!;
  const automatic =
    STIFFENER_PRESETS.some((item) => item.profile === stiffener.profile) ||
    (stiffener.section && stiffener.profile === sectionDesignation(stiffener.section));
  const profile = automatic ? sectionDesignation(section) : stiffener.profile;
  return withHorizontalStiffeners(site, stiffener.count, profile, section);
}

export const siteOf = (project: { site?: Site | null } | null | undefined): Site =>
  project?.site
    ? {
        ...project.site,
        ...(project.site.horizontal_stiffeners
          ? { horizontal_stiffeners: { ...project.site.horizontal_stiffeners } }
          : {}),
      }
    : { ...SITE_DEFAULTS };

/** First problem of the entry, or '' when the server would accept it. With the panel height, a planted
 *  depth must also leave part of the panel above ground, as site_conditions.check_embedment requires. */
export function siteIssue(site: Site, panelHeightMm?: number): string {
  for (const field of SITE_FIELDS) {
    const value = site[field.key];
    if (!Number.isFinite(value) || value < field.min || value > field.max)
      return `${field.label} : entre ${fr(field.min)} et ${fr(field.max)}.`;
  }
  if (site.supports === 'posts_with_brackets') {
    if (!Number.isInteger(site.brackets_per_edge) || site.brackets_per_edge! < 2 || site.brackets_per_edge! > 12)
      return 'Pattes : 2 à 12 par bord.';
  } else if (site.brackets_per_edge !== null) return 'Pattes : réservées aux poteaux avec pattes.';
  if (site.supports === 'ground_stakes') {
    const depth = site.embedment_mm;
    if (depth === undefined || !Number.isFinite(depth) || depth < 50 || depth > 1000)
      return 'Profondeur plantée : entre 50 et 1 000 mm.';
    if (panelHeightMm !== undefined && depth >= panelHeightMm)
      return `Profondeur plantée : moins que la hauteur du panneau (${fr(panelHeightMm)} mm), pour qu’une partie reste hors sol.`;
  } else if (site.embedment_mm !== undefined) return 'Profondeur plantée : réservée au panneau planté.';
  if (site.horizontal_stiffeners !== undefined) {
    if (site.supports === 'ground_stakes') return 'Traverses horizontales : non prévues sur un panneau planté au sol.';
    const { count, profile } = site.horizontal_stiffeners;
    if (!Number.isInteger(count) || count < 1 || count > 3) return 'Traverses horizontales : 1 à 3 traverses.';
    if (!profile.trim() || profile.trim().length > 120) return 'Profil de traverse : 1 à 120 caractères requis.';
    const section = site.horizontal_stiffeners.section;
    if (section) {
      const sizes = [section.depth_mm, section.breadth_mm];
      if (!sizes.every((value) => Number.isFinite(value) && value >= 1 && value <= 500))
        return 'Section de traverse : dimensions entre 1 et 500 mm.';
      if (section.shape === 'tube' && !(section.wall_mm > 0 && 2 * section.wall_mm < Math.min(...sizes)))
        return 'Section de traverse : paroi du tube trop épaisse pour sa section.';
    }
  }
  if (site.source.length > 1000) return 'Source : 1 000 caractères au plus.';
  return '';
}

/** Design pressure of a nearly solid panel (≥ 80 % metal); flatness.py lowers it for an open one. */
export const designPressure = (site: Site) => site.wind_pressure_kN_m2 * site.cp_net * site.load_factor;
export const LATTICE_NOTE =
  'Sous 80 % de plein, l’analyse prend 2 × la part de plein au lieu de cp_net quand c’est moins (paroi ajourée, EN 1991-1-4 §7.11, provisoire).';

/** Values still on their provisional default, with no named source to vouch for them. */
export function provisionalFields(site: Site): string[] {
  if (site.source.trim()) return [];
  return SITE_FIELDS.filter((field) => site[field.key] === SITE_DEFAULTS[field.key]).map((field) => field.label);
}

export function fr(value: number, digits = 2) {
  return value.toLocaleString('fr-FR', { maximumFractionDigits: digits, minimumFractionDigits: 0 });
}
