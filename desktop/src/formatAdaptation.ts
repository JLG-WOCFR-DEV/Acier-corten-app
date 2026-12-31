import type { Rect } from './RectInputs';

export type Mode = 'redistribute' | 'crop';
export type Lock = {
  panel: number | null;
  kind: 'hole' | 'reserve' | 'zone';
  rect_mm: Rect;
  x: 'left' | 'center' | 'right';
  y: 'top' | 'center' | 'bottom';
  position_mm: [number, number] | null;
};
export type Adaptation = { width_mm: number; height_mm: number; mode: Mode; locks?: Lock[] };
type Edges = { left: number; top: number; right: number; bottom: number };
export type PlacedLock = Lock & {
  new_rect_mm: Rect;
  problem: 'outside' | 'overlap' | null;
  edges_before_mm: Edges;
  edges_after_mm: Edges;
  clearance_before_mm: number | null;
  clearance_after_mm: number | null;
};
type Figures = {
  metal_area_mm2: number;
  mass_kg: number;
  cut_length_mm: number;
  geometry_status: string;
  /** The overall verdict, wind and sheet included. */
  verdict: { status: 'ok' | 'review' | 'blocked'; label: string };
  findings: { code: string; severity: string; message: string; blocking: boolean }[];
};
export type AdaptedPanel = {
  panel: number;
  before: Figures;
  after: Figures | null;
  before_svg: string;
  after_svg: string | null;
  drawing: {
    frame_before_mm: Edges | null;
    frame_after_mm: Edges | null;
    scale: number;
    cut_openings: number;
    dropped_openings: number;
    merged_openings: number;
  } | null;
};
export type Series = {
  layout: 'repeat' | 'mirror' | 'panorama';
  panels: number;
  source_panel: number;
  post_width_mm: number;
  play_mm: number;
  reading: 'left_to_right' | 'right_to_left';
  anchor: 'top' | 'center' | 'bottom';
};
export type SeriesPreview = FormatPreview & {
  assembly_svg: string;
  series: Series & {
    gap_mm: number;
    assembly_width_mm: number;
    pieces: { mark: string; panel: number; same_as: string | null }[];
  };
};
export type FormatPreview = {
  mode: Mode;
  before_mm: [number, number];
  after_mm: [number, number];
  applicable: boolean;
  locks: PlacedLock[];
  panels: AdaptedPanel[];
};

export const KIND_NAMES = { hole: 'Perçage', reserve: 'Réserve du brief', zone: 'Zone fixe' } as const;
export const X_NAMES = { left: 'Gauche', center: 'Milieu', right: 'Droite' } as const;
export const Y_NAMES = { top: 'Haut', center: 'Milieu', bottom: 'Bas' } as const;

const format = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 });
export const mm = (value: number) => format.format(value);

/** What the engine reads: the placed fields are its own answer. */
export const asked = ({ panel, kind, rect_mm, x, y, position_mm }: Lock): Lock => ({
  panel,
  kind,
  rect_mm,
  x,
  y,
  position_mm,
});

/** « 20 mm du bord gauche, 20 mm du bord haut », before → after. */
export function edgesText(lock: PlacedLock): string {
  const side = (axis: 'left' | 'top' | 'right' | 'bottom', name: string) => {
    const [before, after] = [lock.edges_before_mm[axis], lock.edges_after_mm[axis]];
    return `${name} ${mm(before)}${Math.abs(before - after) < 0.05 ? '' : ` → ${mm(after)}`} mm`;
  };
  return [
    side(lock.x === 'right' ? 'right' : 'left', lock.x === 'right' ? 'droite' : 'gauche'),
    side(lock.y === 'bottom' ? 'bottom' : 'top', lock.y === 'bottom' ? 'bas' : 'haut'),
  ].join(' · ');
}

export function frameText(edges: Edges | null): string {
  if (!edges) return 'plaque pleine';
  const values = [edges.left, edges.right, edges.top, edges.bottom].map(mm);
  return new Set(values).size === 1
    ? `${values[0]} mm partout`
    : `gauche ${values[0]}, droite ${values[1]}, haut ${values[2]}, bas ${values[3]} mm`;
}

/** « agrandi de 1,8 % », or « agrandi 3,4 fois » once the percentage says nothing. '' at its own size. */
export function scaleText(scale: number): string {
  if (scale <= 1) return '';
  return `Dessin agrandi ${scale < 2 ? `de ${mm((scale - 1) * 100)} %` : `${mm(scale)} fois`}, sans déformation.`;
}

/** What the change brings that the original did not have, the rules it breaks apart from what is to be examined. */
export function newFindings({ before, after }: Pick<AdaptedPanel, 'before' | 'after'>) {
  const left = before.findings.map((row) => row.code);
  const fresh = (after?.findings ?? []).filter(({ code }) => {
    const known = left.indexOf(code);
    if (known >= 0) left.splice(known, 1);
    return known < 0;
  });
  const messages = (blocking: boolean) => [
    ...new Set(fresh.filter((row) => row.blocking === blocking).map((row) => row.message)),
  ];
  return { broken: messages(true), toExamine: messages(false) };
}

/** What the change did to the drawing, in the order the user should read it. */
export function consequences(panel: AdaptedPanel): string[] {
  const { drawing, after } = panel;
  if (!drawing || !after) return [];
  const lines: string[] = [];
  const many = (count: number, one: string, several: string) =>
    count === 1 ? `Un ajour ${one}.` : `${count} ajours ${several}.`;
  if (drawing.merged_openings)
    lines.push(many(drawing.merged_openings, 'en rejoint un autre', 'se rejoignent : des barres disparaissent'));
  if (drawing.dropped_openings)
    lines.push(
      many(drawing.dropped_openings, 'trop étroit est supprimé au bord', 'trop étroits sont supprimés au bord'),
    );
  if (drawing.cut_openings)
    lines.push(many(drawing.cut_openings, 'est coupé par le cadre', 'sont coupés par le cadre'));
  return lines;
}

/** Between two panels: the post and its play on each side, or the play alone. */
export const interval = (post: number, play: number) => (post ? post + 2 * play : play);

export function seriesProblem({ post_width_mm: post, play_mm: play }: Series): string {
  if (!(post >= 0 && post <= 500)) return 'Largeur du montant : entre 0 (sans montant) et 500 mm.';
  if (!(play >= 0 && play <= 100)) return 'Jeu : entre 0 et 100 mm.';
  return '';
}

/** A sentence for the first obstacle, or '' when the copy can be prepared. */
export function targetProblem(width: number, height: number, current: readonly [number, number]): string {
  if (![width, height].every((value) => Number.isFinite(value) && value >= 50 && value <= 10000))
    return 'Largeur et hauteur : entre 50 et 10 000 mm.';
  if (width === current[0] && height === current[1]) return 'Choisissez un format différent de celui du projet.';
  return '';
}

export const sameRequest = <T>(a: T | null, b: T) => JSON.stringify(a) === JSON.stringify(b);
