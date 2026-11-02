export const appearanceKey = 'oxypanel.material-appearance.v1';
export const OXYMAX_MATERIAL_SOURCE = 'https://www.oxymax.fr/clients/agenceur-mobilier-urbain-decoration/';
export const OXYMAX_LASER_SOURCE = 'https://www.oxymax.fr/nos-services/decoupe-laser/';
/** Laser assist gas: oxygen leaves an oxide skin on carbon steel, nitrogen a bright edge; coated edges are painted. */
export type CutProcess = 'oxygen' | 'nitrogen' | 'coated';
export type MaterialPreset = {
  id: string;
  label: string;
  family: string;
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
export const materialPresets: readonly MaterialPreset[] = [
  {
    id: 'corten',
    label: 'Corten · patine selon l’exposition',
    family: 'Acier Corten',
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
    id: 'inox-brushed',
    label: 'Inox · brossé',
    family: 'Inox 304L / 316L',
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
    label: 'Inox · poli',
    family: 'Inox 304L / 316L',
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
    id: 'aluminium-satin',
    label: 'Aluminium · satiné',
    family: 'Aluminium AG3 / AG4',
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
  {
    id: 'steel-raw',
    label: 'Acier · brut',
    family: 'Acier standard',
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
    label: 'Acier · galvanisé',
    family: 'Acier galvanisé',
    finish: 'zinc',
    colors: ['#939ca2', '#cbd0d3'],
    metalness: 0.95,
    roughness: 0.42,
    tileMm: 70,
    relief: 0.12,
    anisotropy: 0,
    edgeColor: '#34373a',
    cut: 'oxygen',
  },
  {
    id: 'paint-anthracite',
    label: 'Peinture · anthracite mat',
    family: 'Support métallique à préciser',
    finish: 'paint',
    colors: ['#34393d', '#41464a'],
    metalness: 0,
    roughness: 0.76,
    tileMm: 60,
    relief: 0.1,
    anisotropy: 0,
    edgeColor: '#41464a',
    cut: 'coated',
  },
];
export type MaterialAppearance = {
  preset: string;
  grain: 'vertical' | 'horizontal';
  scene: 'studio' | 'garden';
  exposure: CortenExposure;
};
export const defaultAppearance: MaterialAppearance = {
  preset: 'corten',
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
export function parseAppearance(raw: string | null): MaterialAppearance {
  try {
    const value = JSON.parse(raw ?? 'null');
    if (value?.schema_version !== 1 && value?.schema_version !== 2) return { ...defaultAppearance };
    const legacy = value.schema_version === 1 ? legacyCorten[value.preset] : undefined;
    const preset = legacy ? 'corten' : value.preset,
      exposure = legacy ?? (value.schema_version === 1 ? defaultAppearance.exposure : value.exposure);
    if (
      !materialPresets.some((p) => p.id === preset) ||
      !['vertical', 'horizontal'].includes(value.grain) ||
      !['studio', 'garden'].includes(value.scene) ||
      !cortenExposures.some((stage) => stage.id === exposure)
    )
      return { ...defaultAppearance };
    return { preset, grain: value.grain, scene: value.scene, exposure };
  } catch {
    return { ...defaultAppearance };
  }
}
export function serializeAppearance(value: MaterialAppearance): string {
  return JSON.stringify({ schema_version: 2, ...parseAppearance(JSON.stringify({ schema_version: 2, ...value })) });
}
export function appearanceCaption(value: MaterialAppearance): string {
  const preset = materialPreset(value.preset);
  const finish =
    preset.finish === 'weathering'
      ? value.exposure === 'delivery'
        ? 'Corten · livraison, calamine'
        : `Corten · ${cortenExposure(value.exposure).label} d’exposition`
      : preset.label + (preset.finish === 'brushed' ? ' · grain ' + value.grain : '');
  return `${finish} · ${cutLabels[preset.cut]} · ${value.scene === 'garden' ? 'ambiance jardin' : 'éclairage studio'} · aperçu indicatif`;
}
