export const appearanceKey = 'oxypanel.material-appearance.v1';
export const OXYMAX_MATERIAL_SOURCE = 'https://www.oxymax.fr/clients/agenceur-mobilier-urbain-decoration/';
export const OXYMAX_LASER_SOURCE = 'https://www.oxymax.fr/nos-services/decoupe-laser/';
export type MaterialPreset = {
  id: string;
  label: string;
  family: string;
  finish: 'raw' | 'oxide' | 'brushed' | 'polished' | 'zinc' | 'paint';
  colors: [string, string];
  metalness: number;
  roughness: number;
  tileMm: number;
  relief: number;
  anisotropy: number;
  edgeColor: string;
};
export const materialPresets: readonly MaterialPreset[] = [
  {
    id: 'corten-raw',
    label: 'Corten · brut',
    family: 'Acier Corten',
    finish: 'raw',
    colors: ['#41464a', '#687078'],
    metalness: 0.9,
    roughness: 0.55,
    tileMm: 140,
    relief: 0.16,
    anisotropy: 0,
    edgeColor: '#77797b',
  },
  {
    id: 'corten-young',
    label: 'Corten · patine naissante',
    family: 'Acier Corten',
    finish: 'oxide',
    colors: ['#714430', '#ba743e'],
    metalness: 0.08,
    roughness: 0.84,
    tileMm: 180,
    relief: 0.35,
    anisotropy: 0,
    edgeColor: '#77797b',
  },
  {
    id: 'corten-aged',
    label: 'Corten · patine développée',
    family: 'Acier Corten',
    finish: 'oxide',
    colors: ['#51352b', '#95603d'],
    metalness: 0.04,
    roughness: 0.9,
    tileMm: 180,
    relief: 0.4,
    anisotropy: 0,
    edgeColor: '#77797b',
  },
  {
    id: 'inox-brushed',
    label: 'Inox · brossé',
    family: 'Inox 304L / 316L',
    finish: 'brushed',
    colors: ['#b5babd', '#d0d4d6'],
    metalness: 1,
    roughness: 0.4,
    tileMm: 80,
    relief: 0.03,
    anisotropy: 0.35,
    edgeColor: '#b9bec1',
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
  },
  {
    id: 'aluminium-satin',
    label: 'Aluminium · satiné',
    family: 'Aluminium AG3 / AG4',
    finish: 'brushed',
    colors: ['#afb3b6', '#c9cccf'],
    metalness: 1,
    roughness: 0.48,
    tileMm: 80,
    relief: 0.12,
    anisotropy: 0.28,
    edgeColor: '#bfc3c7',
  },
  {
    id: 'steel-raw',
    label: 'Acier · brut',
    family: 'Acier standard',
    finish: 'raw',
    colors: ['#3d444a', '#747b80'],
    metalness: 0.9,
    roughness: 0.6,
    tileMm: 140,
    relief: 0.22,
    anisotropy: 0,
    edgeColor: '#747a80',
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
    edgeColor: '#8e969b',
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
  },
];
export type MaterialAppearance = { preset: string; grain: 'vertical' | 'horizontal'; scene: 'studio' | 'garden' };
export const defaultAppearance: MaterialAppearance = { preset: 'corten-aged', grain: 'vertical', scene: 'studio' };
export function materialPreset(id: string): MaterialPreset {
  return materialPresets.find((p) => p.id === id) ?? materialPresets[2];
}
export function parseAppearance(raw: string | null): MaterialAppearance {
  try {
    const value = JSON.parse(raw ?? 'null');
    if (
      value?.schema_version !== 1 ||
      !materialPresets.some((p) => p.id === value.preset) ||
      !['vertical', 'horizontal'].includes(value.grain) ||
      !['studio', 'garden'].includes(value.scene)
    )
      return { ...defaultAppearance };
    return { preset: value.preset, grain: value.grain, scene: value.scene };
  } catch {
    return { ...defaultAppearance };
  }
}
export function serializeAppearance(value: MaterialAppearance): string {
  return JSON.stringify({ schema_version: 1, ...parseAppearance(JSON.stringify({ schema_version: 1, ...value })) });
}
export function appearanceCaption(value: MaterialAppearance): string {
  const preset = materialPreset(value.preset);
  return `${preset.label}${preset.finish === 'brushed' ? ' · grain ' + (value.grain === 'vertical' ? 'vertical' : 'horizontal') : ''} · ${value.scene === 'garden' ? 'ambiance jardin' : 'éclairage studio'} · aperçu indicatif`;
}
