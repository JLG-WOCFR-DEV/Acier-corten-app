export const appearanceKey = 'oxypanel.material-appearance.v1';
export { OXYMAX_LASER_SOURCE, OXYMAX_MATERIAL_SOURCE } from './oxymaxPublic.ts';
/** Laser assist gas: oxygen leaves an oxide skin on carbon steel, nitrogen a bright edge; coated edges are painted. */
export type CutProcess = 'oxygen' | 'nitrogen' | 'coated';
/** What the sheet is; each material offers its own finishes. */
export type MaterialFamily = 'corten' | 'steel' | 'zinc' | 'inox' | 'aluminium' | 'coating';
export const materialFamilies: readonly { id: MaterialFamily; label: string }[] = [
  { id: 'corten', label: 'Corten' },
  { id: 'steel', label: 'Acier' },
  { id: 'zinc', label: 'Acier galvanisé' },
  { id: 'inox', label: 'Inox 304L / 316L' },
  { id: 'aluminium', label: 'Aluminium AG3 / AG4' },
  { id: 'coating', label: 'Thermolaquage' },
];
export type MaterialPreset = {
  id: string;
  label: string;
  family: MaterialFamily;
  finish: 'weathering' | 'raw' | 'brushed' | 'polished' | 'zinc' | 'paint';
  colors: [string, string];
  metalness: number;
  roughness: number;
  tileMm: number;
  relief: number;
  anisotropy: number;
  edgeColor: string;
  cut: CutProcess;
};
export const cutLabels: Record<CutProcess, string> = {
  oxygen: 'chants coupe laser oxygène',
  nitrogen: 'chants coupe laser azote',
  coated: 'chants revêtus',
};
// Typical outdoor exposure with wet/dry cycles. Estimates to be calibrated on photographed samples:
// rust = share of the face covered, age = position on the orange → violet-brown ramp, streaks = run-off.
export const cortenExposures = [
  { id: 'delivery', label: 'Livraison', rust: 0, age: 0, streaks: 0 },
  { id: '2w', label: '2 semaines', rust: 0.4, age: 0, streaks: 0.5 },
  { id: '1m', label: '1 mois', rust: 0.7, age: 0.08, streaks: 1 },
  { id: '3m', label: '3 mois', rust: 0.95, age: 0.3, streaks: 0.8 },
  { id: '6m', label: '6 mois', rust: 1, age: 0.52, streaks: 0.5 },
  { id: '1y', label: '1 an', rust: 1, age: 0.74, streaks: 0.25 },
  { id: '3y', label: '3 ans et plus', rust: 1, age: 0.95, streaks: 0.1 },
] as const;
export type CortenExposure = (typeof cortenExposures)[number]['id'];
export function cortenExposure(id: string) {
  return cortenExposures.find((stage) => stage.id === id) ?? cortenExposures[5];
}
/** Weathered zinc: a matt grey, partly dielectric carbonate layer. */
export const ZINC_DULL = { color: '#858b8e', metalness: 0.55, roughness: 0.64 };
/** Zinc turns from bright spangle to matt grey as it exposes; 0 new, 1 fully dulled. Estimates, as above. */
export function zincDulling(id: string) {
  const stage = cortenExposure(id);
  return Math.min(1, stage.rust * 0.35 + stage.age * 0.75);
}
/** Powder coat, on any support; RAL tones are indicative on screen. A fine texture is coarser and a little glossier
 * in its peaks than a smooth matt coat. */
const coating = (id: string, label: string, colors: [string, string]): MaterialPreset[] =>
  [false, true].map((fine) => ({
    id: fine ? `${id}-fine` : id,
    label: `${label}${fine ? ' · fine texture' : ' · lisse mat'}`,
    family: 'coating',
    finish: 'paint',
    colors,
    metalness: 0,
    roughness: fine ? 0.68 : 0.76,
    tileMm: 60,
    relief: fine ? 0.5 : 0.1,
    anisotropy: 0,
    edgeColor: colors[1],
    cut: 'coated',
  }));
/** Anodising follows the cut, so edges take the same oxide; dyed anodic oxide keeps the metal's reflections. */
const anodised = (id: string, label: string, colors: [string, string]): MaterialPreset => ({
  id,
  label,
  family: 'aluminium',
  finish: 'brushed',
  colors,
  metalness: 1,
  roughness: 0.44,
  tileMm: 250,
  relief: 0.06,
  anisotropy: 0.2,
  edgeColor: colors[1],
  cut: 'coated',
});
export const materialPresets: readonly MaterialPreset[] = [
  {
    id: 'corten',
    label: 'Patine selon l’exposition',
    family: 'corten',
    finish: 'weathering',
    // Mill scale at delivery; the rust layers come from the exposure stage.
    colors: ['#424a52', '#646c74'],
    metalness: 0.7,
    roughness: 0.4,
    tileMm: 600,
    relief: 0.5,
    anisotropy: 0,
    edgeColor: '#2f3134',
    cut: 'oxygen',
  },
  {
    id: 'steel-raw',
    label: 'Brut laminé à chaud',
    family: 'steel',
    finish: 'raw',
    colors: ['#3d444a', '#747b80'],
    metalness: 0.9,
    roughness: 0.6,
    tileMm: 600,
    relief: 0.22,
    anisotropy: 0,
    edgeColor: '#2f3134',
    cut: 'oxygen',
  },
  {
    id: 'steel-zinc',
    label: 'Fleurs de zinc selon l’exposition',
    family: 'zinc',
    finish: 'zinc',
    colors: ['#939ca2', '#cbd0d3'],
    metalness: 0.95,
    roughness: 0.42,
    tileMm: 450,
    relief: 0.12,
    anisotropy: 0,
    edgeColor: '#34373a',
    cut: 'oxygen',
  },
  {
    id: 'inox-2b',
    label: '2B laminé à froid',
    family: 'inox',
    finish: 'polished',
    colors: ['#c3c7c9', '#cfd2d4'],
    metalness: 1,
    roughness: 0.27,
    tileMm: 100,
    relief: 0.03,
    anisotropy: 0,
    edgeColor: '#b9bec1',
    cut: 'nitrogen',
  },
  {
    id: 'inox-brushed',
    label: 'Brossé',
    family: 'inox',
    finish: 'brushed',
    colors: ['#b5babd', '#d0d4d6'],
    metalness: 1,
    roughness: 0.4,
    tileMm: 250,
    relief: 0.03,
    anisotropy: 0.35,
    edgeColor: '#b9bec1',
    cut: 'nitrogen',
  },
  {
    id: 'inox-polished',
    label: 'Poli miroir',
    family: 'inox',
    finish: 'polished',
    colors: ['#d2d5d7', '#e0e2e3'],
    metalness: 1,
    roughness: 0.1,
    tileMm: 100,
    relief: 0.015,
    anisotropy: 0,
    edgeColor: '#b9bec1',
    cut: 'nitrogen',
  },
  {
    id: 'aluminium-raw',
    label: 'Brut laminé',
    family: 'aluminium',
    finish: 'brushed',
    colors: ['#b4b8bb', '#cdd0d2'],
    metalness: 1,
    roughness: 0.36,
    tileMm: 250,
    relief: 0.06,
    anisotropy: 0.18,
    edgeColor: '#bfc3c7',
    cut: 'nitrogen',
  },
  {
    id: 'aluminium-satin',
    label: 'Brossé',
    family: 'aluminium',
    finish: 'brushed',
    colors: ['#afb3b6', '#c9cccf'],
    metalness: 1,
    roughness: 0.48,
    tileMm: 250,
    relief: 0.12,
    anisotropy: 0.28,
    edgeColor: '#bfc3c7',
    cut: 'nitrogen',
  },
  anodised('anodised-natural', 'Anodisé naturel', ['#b6b9bb', '#c4c7c9']),
  anodised('anodised-bronze', 'Anodisé bronze', ['#4f4034', '#604f41']),
  anodised('anodised-black', 'Anodisé noir', ['#2c2d30', '#393a3d']),
  ...coating('paint-anthracite', 'RAL 7016 anthracite', ['#34393d', '#3c4246']),
  ...coating('paint-7022', 'RAL 7022 gris terre d’ombre', ['#47473f', '#4f4f47']),
  ...coating('paint-9005', 'RAL 9005 noir foncé', ['#0e0f11', '#141517']),
  ...coating('paint-9010', 'RAL 9010 blanc pur', ['#e9e5d9', '#f1ece1']),
];
/** Light and set of the metal view. None of them reaches the project, its files or its calculations. */
export const sceneNames = { studio: 'studio neutre', raking: 'lumière rasante', garden: 'ambiance jardin' } as const;
export type SceneName = keyof typeof sceneNames;
export type MaterialAppearance = {
  preset: string;
  /** The material comes from the project's grade when it names one; choosing a material ends this. */
  followProject: boolean;
  grain: 'vertical' | 'horizontal';
  scene: SceneName;
  exposure: CortenExposure;
};
export const defaultAppearance: MaterialAppearance = {
  preset: 'corten',
  followProject: true,
  grain: 'vertical',
  scene: 'studio',
  exposure: '1y',
};
// Version 1 stored three fixed Corten finishes; they map to the nearest exposure stage.
const legacyCorten: Record<string, CortenExposure> = {
  'corten-raw': 'delivery',
  'corten-young': '1m',
  'corten-aged': '1y',
};
export function materialPreset(id: string): MaterialPreset {
  return materialPresets.find((p) => p.id === id) ?? materialPresets[0];
}
export const familyPresets = (family: MaterialFamily) => materialPresets.filter((p) => p.family === family);
export const familyLabel = (family: MaterialFamily) => materialFamilies.find((f) => f.id === family)!.label;
/** Finishes whose look depends on the exposure stage. */
export const exposes = (preset: MaterialPreset) => preset.finish === 'weathering' || preset.finish === 'zinc';
/** The grades of mechanical_case.py STEEL_GRADES; other materials are chosen by hand. */
const gradePresets: Record<string, string> = {
  S355J2W: 'corten',
  S355J2WP: 'corten',
  S235J2W: 'corten',
  S355JR: 'steel-raw',
  S235JR: 'steel-raw',
};
export const presetForGrade = (grade?: string | null) => (grade && gradePresets[grade]) || null;
/** What the view shows: the project's material unless one was chosen. Grain, scene and stage stay as stored. */
export function projectAppearance(value: MaterialAppearance, grade?: string | null): MaterialAppearance {
  const preset = value.followProject ? presetForGrade(grade) : null;
  return preset ? { ...value, preset } : value;
}
export function parseAppearance(raw: string | null): MaterialAppearance {
  try {
    const value = JSON.parse(raw ?? 'null');
    if (![1, 2, 3].includes(value?.schema_version)) return { ...defaultAppearance };
    const legacy = value.schema_version === 1 ? legacyCorten[value.preset] : undefined;
    const preset = legacy ? 'corten' : value.preset,
      exposure = legacy ?? (value.schema_version === 1 ? defaultAppearance.exposure : value.exposure),
      // Before version 3 Corten was also the untouched default: only another finish is known to be a choice.
      followProject = value.schema_version === 3 ? value.followProject : preset === 'corten';
    if (
      !materialPresets.some((p) => p.id === preset) ||
      typeof followProject !== 'boolean' ||
      !['vertical', 'horizontal'].includes(value.grain) ||
      !Object.hasOwn(sceneNames, value.scene) ||
      !cortenExposures.some((stage) => stage.id === exposure)
    )
      return { ...defaultAppearance };
    return { preset, followProject, grain: value.grain, scene: value.scene, exposure };
  } catch {
    return { ...defaultAppearance };
  }
}
export function serializeAppearance(value: MaterialAppearance): string {
  return JSON.stringify({ schema_version: 3, ...parseAppearance(JSON.stringify({ schema_version: 3, ...value })) });
}
/** Material and finish, for captions and exported sheets. */
export function presetCaption(preset: MaterialPreset): string {
  return exposes(preset) ? familyLabel(preset.family) : `${familyLabel(preset.family)} · ${preset.label}`;
}
export function appearanceCaption(value: MaterialAppearance, situated = false): string {
  const preset = materialPreset(value.preset),
    material = familyLabel(preset.family);
  const finish = exposes(preset)
    ? value.exposure === 'delivery'
      ? `${material} · ${preset.finish === 'zinc' ? 'neuf' : 'livraison, calamine'}`
      : `${material} · ${cortenExposure(value.exposure).label} d’exposition`
    : presetCaption(preset) + (preset.finish === 'brushed' ? ' · grain ' + value.grain : '');
  return `Aspect indicatif · ${finish} · ${cutLabels[preset.cut]} · ${situated ? 'en situation' : sceneNames[value.scene]}`;
}
