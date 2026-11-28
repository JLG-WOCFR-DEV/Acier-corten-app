/** Display chrome for the 3D view. Theme never enters the scene identity or a stress color. */

export type ResolvedTheme = 'light' | 'dark';

export type SceneChrome = {
  clear: string;
  grid: string;
  sky: string;
  ground: string;
};

const fmt = (value: number) => new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 4 }).format(value);

/** Same surface tokens as the atelier. Axis colors stay X red, Y green, Z blue. */
export function sceneChrome(theme: ResolvedTheme): SceneChrome {
  if (theme === 'dark') return { clear: '#0a0a0a', grid: '#262626', sky: '#d8d6ce', ground: '#2a2b27' };
  return { clear: '#ffffff', grid: '#e5e5e5', sky: '#ffffff', ground: '#c8c6be' };
}

export function resolvedSceneTheme(className: string): ResolvedTheme {
  return className.split(/\s+/).includes('dark') ? 'dark' : 'light';
}

/** Path, revision time, panel and calculation. The theme is not a coordinate. */
export function viewSceneKey(path: string, updated: string, panel: number, runId: string): string {
  return `${path}:${updated}:${panel}:${runId}`;
}

export const AXIS_COLORS = { x: '#ff0000', y: '#00ff00', z: '#0000ff' } as const;

/** A theme must not invert or recolor the stress image. */
export const STRESS_MAP_FILTER = 'none';

export function amplificationCaption(scale: number): string {
  if (!(scale > 0)) return 'Déplacement non amplifié · géométrie non déformée · épaisseur réelle';
  if (scale === 1) return 'Déplacement réel ×1 · épaisseur réelle';
  return `Déplacement amplifié ×${fmt(scale)} pour l’examen · épaisseur réelle`;
}

export function fieldNotice(kind: string, field: string): string {
  if (kind !== 'result' || field === 'metal') return 'Aucune carte de contraintes sur cette vue.';
  if (field === 'deflection')
    return 'Les couleurs mesurent le déplacement perpendiculaire à la tôle, en millimètres réels.';
  if (field === 'yield') return 'Rapport à la limite élastique. Cette carte ne prédit pas des zones plastifiées.';
  return 'Carte de von Mises. Les chants ne portent pas cette carte.';
}

/** Metadata saves must not remount the viewer or discard an open bending draft. */
export function projectSceneKey(
  path: string,
  project: {
    source: { sha256: string };
    settings: unknown;
    mechanical: unknown;
    raster: unknown;
    active_revision: string | null;
    dirty: boolean;
    revisions: { id: string; report_sha256: string }[];
  },
  panel: number,
  run: string,
) {
  const revision = project.revisions.find((row) => row.id === project.active_revision);
  const physical = JSON.stringify([
    project.source.sha256,
    project.settings,
    project.mechanical,
    project.raster,
    project.active_revision,
    revision?.report_sha256 ?? null,
    project.dirty,
  ]);
  return viewSceneKey(path, physical, panel, run);
}
