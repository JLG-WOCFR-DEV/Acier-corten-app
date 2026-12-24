import type { Site, SiteSupports } from './siteForm.ts';

// Where the panel is looked at from: a view setting kept on this machine, never part of the project. No measurement is
// taken from it; the sightline measurement (PrivacySightlinePanel) stays the only one.

export const situationKey = 'oxypanel.situation.v1';
export const TARGET_KINDS = [
  { id: 'none', label: 'Aucune', height_mm: 0 },
  { id: 'seated', label: 'Personne assise', height_mm: 1300 },
  { id: 'standing', label: 'Personne debout', height_mm: 1750 },
] as const;
export const GROUNDS = [
  { id: 'garden', label: 'Jardin au soleil' },
  { id: 'terrace', label: 'Terrasse pavée' },
  { id: 'courtyard', label: 'Cour plantée' },
  { id: 'plain', label: 'Neutre, sans texture' },
] as const;
export type TargetKind = (typeof TARGET_KINDS)[number]['id'];
export type Ground = (typeof GROUNDS)[number]['id'];
/** A photographed place: its picture, and the light that was in it. */
export type Place = Exclude<Ground, 'plain'>;
export type SituationSetting = {
  /** Horizontal distance from the eye to the panel, in millimetres. */
  distance_mm: number;
  eye_mm: number;
  /** The face the observer sees. */
  side: 'front' | 'back';
  /** Degrees off the panel's normal, positive towards the observer's right. */
  angle_deg: number;
  clearance_mm: number;
  ground: Ground;
  target: TargetKind;
  /** Behind the panel for the observer, or on their side of it. */
  target_side: 'behind' | 'before';
  target_distance_mm: number;
  /** Cast the sun's shadow: only once the orientation of the site has been entered. Each site has its own: this
   * choice is not carried from one session or project to another. */
  shadow: boolean;
};
export const defaultSituation: SituationSetting = {
  distance_mm: 3000,
  eye_mm: 1650,
  side: 'front',
  angle_deg: -30,
  clearance_mm: 0,
  ground: 'garden',
  target: 'seated',
  target_side: 'behind',
  target_distance_mm: 2000,
  shadow: false,
};
/** Distances and heights share the bounds of the sightline measurement; the angle keeps the face in view. */
export const SITUATION_RANGES = {
  distance_mm: { min: 500, max: 50000, step: 100 },
  eye_mm: { min: 100, max: 15000, step: 50 },
  angle_deg: { min: -80, max: 80, step: 5 },
  clearance_mm: { min: 0, max: 3000, step: 50 },
  target_distance_mm: { min: 100, max: 50000, step: 100 },
} as const;
export type SituationNumber = keyof typeof SITUATION_RANGES;
export const inRange = (key: SituationNumber, value: unknown): value is number =>
  typeof value === 'number' && value >= SITUATION_RANGES[key].min && value <= SITUATION_RANGES[key].max;

/** Each stored value is checked alone: one that is out of bounds falls back to its default. */
export function parseSituation(raw: string | null): SituationSetting {
  let value: Record<string, unknown> | null = null;
  try {
    value = JSON.parse(raw ?? 'null');
  } catch {
    /* Réglage illisible : valeurs par défaut. */
  }
  if (value?.schema_version !== 1) return { ...defaultSituation };
  const stored = value,
    number = (key: SituationNumber) => (inRange(key, stored[key]) ? (stored[key] as number) : defaultSituation[key]),
    choice = <T extends string>(key: 'side' | 'ground' | 'target' | 'target_side', all: readonly T[]) =>
      all.includes(stored[key] as T) ? (stored[key] as T) : (defaultSituation[key] as T);
  return {
    distance_mm: number('distance_mm'),
    eye_mm: number('eye_mm'),
    side: choice('side', ['front', 'back']),
    angle_deg: number('angle_deg'),
    clearance_mm: number('clearance_mm'),
    ground: choice(
      'ground',
      GROUNDS.map((g) => g.id),
    ),
    target: choice(
      'target',
      TARGET_KINDS.map((t) => t.id),
    ),
    target_side: choice('target_side', ['behind', 'before']),
    target_distance_mm: number('target_distance_mm'),
    shadow: false,
  };
}
export const serializeSituation = (value: SituationSetting) => JSON.stringify({ schema_version: 1, ...value });

export type SightlinePreset = {
  id: string;
  label: string;
  observerDistanceMm: number;
  observerEyeMm: number;
  targetDistanceMm: number;
  targetBottomMm: number;
  targetTopMm: number;
  /** The observer walks along the screen: measured from each place, so not a point of view to stand at. */
  walkMm?: number;
};
/** The situations offered by the sightline measurement and by the 3D view. */
export const SIGHTLINE_PRESETS: readonly SightlinePreset[] = [
  {
    id: 'standing_to_seated',
    label: 'Voisin debout → terrasse assise',
    observerDistanceMm: 3000,
    observerEyeMm: 1650,
    targetDistanceMm: 2000,
    targetBottomMm: 450,
    targetTopMm: 1200,
  },
  {
    id: 'seated_to_seated',
    label: 'Voisin assis → terrasse assise',
    observerDistanceMm: 3000,
    observerEyeMm: 1200,
    targetDistanceMm: 2000,
    targetBottomMm: 450,
    targetTopMm: 1200,
  },
  {
    id: 'street_to_standing',
    label: 'Rue debout → terrasse debout',
    observerDistanceMm: 4000,
    observerEyeMm: 1650,
    targetDistanceMm: 2500,
    targetBottomMm: 900,
    targetTopMm: 1700,
  },
  {
    id: 'window_to_terrace',
    label: 'Fenêtre étage → terrasse',
    observerDistanceMm: 5000,
    observerEyeMm: 3200,
    targetDistanceMm: 2000,
    targetBottomMm: 450,
    targetTopMm: 1650,
  },
  {
    id: 'passing_by',
    label: 'Passage le long du panneau → terrasse assise',
    observerDistanceMm: 2000,
    observerEyeMm: 1650,
    targetDistanceMm: 2000,
    targetBottomMm: 450,
    targetTopMm: 1200,
    walkMm: 4000,
  },
];
/** A target that stops below a standing person's shoulders is shown seated. */
const targetFor = (top: number): TargetKind => (top <= 1400 ? 'seated' : 'standing');
/** A preset looks squarely at the panel. */
export const fromPreset = (preset: SightlinePreset): Partial<SituationSetting> => ({
  angle_deg: 0,
  distance_mm: preset.observerDistanceMm,
  eye_mm: preset.observerEyeMm,
  target_distance_mm: preset.targetDistanceMm,
  target: targetFor(preset.targetTopMm),
  target_side: 'behind',
});
/**
 * The scene of a recorded sightline measurement, or null when a value is missing or outside this view's bounds.
 * Seen from the side, the measured distance is square to the panel, and this view's one is the eye's own.
 */
export function fromMeasurement(scene: Record<string, unknown> | undefined): Partial<SituationSetting> | null {
  if (!scene) return null;
  const top = scene.target_top_mm,
    away = Number(scene.observer_distance_mm),
    aside = Number(scene.observer_x_mm ?? 0) - Number(scene.assembly_width_mm ?? 0) / 2,
    values = {
      distance_mm: Math.round(Math.hypot(away, aside)),
      eye_mm: scene.observer_eye_mm,
      target_distance_mm: scene.target_distance_mm,
      clearance_mm: scene.ground_clearance_mm,
    };
  if (typeof top !== 'number') return null;
  for (const [key, value] of Object.entries(values)) if (!inRange(key as SituationNumber, value)) return null;
  const angle_deg = Math.round((Math.atan2(aside, away) * 180) / Math.PI);
  if (!inRange('angle_deg', angle_deg)) return null;
  return {
    angle_deg,
    ...(values as Record<keyof typeof values, number>),
    target: targetFor(top),
    target_side: 'behind',
  };
}

/** A point of the photo as shares of its width and height, from its top left corner. */
type Point = { x: number; y: number };
/** A local picture behind the panel, held in memory for the session. */
export type SitePhoto = {
  /** Changes with the picture, not with its marks. */
  id: string;
  name: string;
  /** The picture upright and reduced, without the file's metadata. */
  image: HTMLCanvasElement;
  width: number;
  height: number;
  /** Height of the horizon, share from the top. */
  horizon?: number;
  /** Foot of the size reference, which is also where the panel stands. */
  foot?: Point;
  /** Top of the size reference, share from the top. */
  top?: number;
  reference_mm?: number;
};
export const REFERENCE_RANGE = { min: 100, max: 10000 };
export type PhotoMarks = Pick<SitePhoto, 'width' | 'height' | 'horizon' | 'foot' | 'top' | 'reference_mm'>;
export type PhotoScale = { scaled: true; pxPerMm: number; eye_mm: number } | { scaled: false; missing: string };
/**
 * Scale and eye height read from a level photo: an upright object of known height, standing where the panel will,
 * gives the pixels per millimetre in that plane; the horizon passes at the height of the lens.
 */
export function photoScale(photo: PhotoMarks): PhotoScale {
  const { horizon, foot, top, reference_mm, height } = photo;
  if (horizon === undefined) return { scaled: false, missing: 'placez l’horizon' };
  if (!foot) return { scaled: false, missing: 'placez le pied du repère' };
  if (top === undefined) return { scaled: false, missing: 'placez le haut du repère' };
  if (!(reference_mm! >= REFERENCE_RANGE.min && reference_mm! <= REFERENCE_RANGE.max))
    return { scaled: false, missing: 'indiquez la hauteur réelle du repère' };
  if ((foot.y - top) * height < 20)
    return { scaled: false, missing: 'le haut du repère doit être nettement au-dessus de son pied' };
  if (foot.y <= horizon) return { scaled: false, missing: 'le pied du repère doit être sous l’horizon' };
  const pxPerMm = ((foot.y - top) * height) / reference_mm!,
    eye_mm = ((foot.y - horizon) * height) / pxPerMm;
  return inRange('eye_mm', eye_mm)
    ? { scaled: true, pxPerMm, eye_mm }
    : { scaled: false, missing: 'vérifiez les repères : la hauteur des yeux obtenue est impossible' };
}
/** Where an unscaled photo puts the panel: large enough to be seen, at a size that means nothing. */
const LOOSE = { horizon: 0.45, foot: { x: 0.5, y: 0.85 }, share: 0.4 };

export type SituationPose = {
  position: [number, number, number];
  target: [number, number, number];
  /** Vertical field of view in degrees. */
  fov: number;
  /** Vertical shift of the picture in canvas pixels, for a level camera whose horizon is off centre. */
  shift: number;
  /** The photo on the canvas, in pixels from its top left corner. */
  frame?: { x: number; y: number; width: number; height: number };
};
/** Vertical angle of the free eye, about that of a phone held upright: a panel looks smaller from further away. */
export const EYE_FOV = 50;
type Panel = { width_mm: number; height_mm: number };
/** Height of the ground in the scene, whose origin is the panel's centre: raised panel, or spike driven in. */
export function groundLevel(panel: Panel, clearance_mm: number, site?: Site | null) {
  return site?.supports === 'ground_stakes'
    ? -panel.height_mm / 2 + (site.embedment_mm ?? 0)
    : -panel.height_mm / 2 - clearance_mm;
}
/** The observer's camera in the scene: +Z leaves the front face, +Y goes up. */
export function situationPose(
  setting: SituationSetting,
  panel: Panel,
  ground: number,
  canvas: { width: number; height: number },
  photo?: PhotoMarks,
): SituationPose {
  const bearing = ((setting.angle_deg + (setting.side === 'back' ? 180 : 0)) * Math.PI) / 180,
    // From the panel towards the observer, and the observer's right.
    out = [Math.sin(bearing), Math.cos(bearing)],
    right = [Math.cos(bearing), -Math.sin(bearing)];
  const at = (away: number, across: number, y: number): [number, number, number] => [
    out[0] * away + right[0] * across,
    y,
    out[1] * away + right[1] * across,
  ];
  if (!photo)
    return {
      position: at(setting.distance_mm, 0, ground + setting.eye_mm),
      target: [0, 0, 0],
      fov: EYE_FOV,
      shift: 0,
    };
  const scale = photoScale(photo),
    horizon = photo.horizon ?? LOOSE.horizon,
    placed =
      photo.foot && photo.foot.y > horizon
        ? photo.foot
        : { ...LOOSE.foot, y: Math.max(LOOSE.foot.y, (1 + horizon) / 2) },
    pxPerMm = scale.scaled ? scale.pxPerMm : (LOOSE.share * photo.height) / panel.height_mm,
    eye = ((placed.y - horizon) * photo.height) / pxPerMm,
    across = ((0.5 - placed.x) * photo.width) / pxPerMm;
  const shown = Math.min(canvas.width / photo.width, canvas.height / photo.height),
    frame = {
      x: (canvas.width - photo.width * shown) / 2,
      y: (canvas.height - photo.height * shown) / 2,
      width: photo.width * shown,
      height: photo.height * shown,
    },
    focal = pxPerMm * setting.distance_mm * shown,
    position = at(setting.distance_mm, across, ground + eye);
  return {
    position,
    // Level, square to the picture: the photo's verticals stay vertical.
    target: at(0, across, ground + eye),
    fov: (2 * Math.atan(canvas.height / 2 / focal) * 180) / Math.PI,
    shift: canvas.height / 2 - (frame.y + horizon * frame.height),
    frame,
  };
}

/** Distance of the target from the panel along +Z: on the panel's axis, as in the sightline measurement. */
export const targetZ = (setting: SituationSetting) =>
  setting.target_distance_mm * ((setting.side === 'front' ? 1 : -1) * (setting.target_side === 'before' ? 1 : -1));
/** The figure would stand where the observer does, and fill the view. */
export function targetAtEye(setting: SituationSetting) {
  const pose = situationPose(setting, { width_mm: 1, height_mm: 1 }, 0, { width: 1, height: 1 });
  return Math.hypot(pose.position[0], pose.position[2] - targetZ(setting)) < 600;
}

const metres = (mm: number) => `${(mm / 1000).toFixed(2).replace('.', ',')} m`;
const supportCaptions: Record<SiteSupports, string> = {
  two_posts: 'deux poteaux',
  top_bottom_rails: 'rails haut et bas',
  four_edges: 'cadre sur les quatre bords',
  posts_with_brackets: 'poteaux avec pattes',
  ground_stakes: 'pied planté au sol',
};
export type SituationNote = { id: 'view' | 'supports' | 'target' | 'ground' | 'photo' | 'shadow'; text: string };
/** What is drawn around the panel, and what each part does not say. For the view, its legend and the exported image. */
export function situationNotes(
  setting: SituationSetting,
  site: Site | null | undefined,
  { photo, standing, panels = 1 }: { photo?: PhotoMarks; standing: boolean; panels?: number },
): SituationNote[] {
  const notes: SituationNote[] = [],
    scale = photo && photoScale(photo),
    place = !photo && setting.ground !== 'plain' && GROUNDS.find((g) => g.id === setting.ground)!.label.toLowerCase(),
    face = setting.side === 'front' ? 'avant' : 'arrière',
    turned = setting.angle_deg ? `, à ${Math.abs(setting.angle_deg)}° de biais` : '';
  if (scale && !scale.scaled)
    notes.push({
      id: 'photo',
      text: `Photo sans repère : la taille et la place du panneau sont arbitraires, aucune mesure n’est possible. Pour une échelle : ${scale.missing}.`,
    });
  else if (scale?.scaled)
    notes.push({
      id: 'photo',
      text: `Photo à l’échelle estimée sur un repère de ${photo!.reference_mm} mm : yeux à environ ${metres(scale.eye_mm)}, photo supposée prise à l’horizontale. Le panneau passe devant tout ce que montre la photo. Aucune cote ne se lit sur cette image.`,
    });
  if (!scale)
    notes.push({
      id: 'view',
      text: standing
        ? `Face ${face} vue à ${metres(setting.distance_mm)}${turned}, yeux à ${metres(setting.eye_mm)} du sol.`
        : 'Point de vue libre : distance et hauteur des yeux ne sont plus celles du réglage.',
    });
  if (panels > 1) notes.push({ id: 'view', text: `Un seul des ${panels} panneaux du projet est montré.` });
  const stiffeners = site?.horizontal_stiffeners;
  notes.push({
    id: 'supports',
    text: site
      ? `Appuis du projet : ${supportCaptions[site.supports]}${stiffeners ? `, ${stiffeners.count} traverse${stiffeners.count > 1 ? 's' : ''}` : ''}. ` +
        (site.supports === 'ground_stakes'
          ? 'Le sol et l’ancrage ne sont pas calculés ici.'
          : 'Section des montants et position des fixations illustratives, non calculées.')
      : 'Appuis non renseignés dans le projet : aucun support n’est dessiné.',
  });
  if (setting.target !== 'none' && scale?.scaled !== false)
    notes.push({
      id: 'target',
      text: targetAtEye(setting)
        ? 'Cible non dessinée : elle serait à la place de l’observateur.'
        : `Cible : ${TARGET_KINDS.find((t) => t.id === setting.target)!.label.toLowerCase()} (${metres(TARGET_KINDS.find((t) => t.id === setting.target)!.height_mm)}), ${setting.target_side === 'behind' ? 'derrière' : 'devant'} le panneau, à ${metres(setting.target_distance_mm)}. Silhouette illustrative ; la part visible se mesure dans « Intimité par hauteur et ligne de vue voisin ».`,
    });
  if (!photo)
    notes.push({
      id: 'ground',
      text: `${place ? `Décor illustratif : ${place}, photographié ailleurs que sur votre site` : 'Sol illustratif'}${setting.clearance_mm && site?.supports !== 'ground_stakes' ? `, garde au sol de ${setting.clearance_mm} mm` : ''}.`,
    });
  if (scale?.scaled !== false)
    notes.push({
      id: 'shadow',
      text: setting.shadow
        ? 'Ombre portée indicative, selon l’orientation saisie.'
        : place
          ? 'Lumière et ombres du lieu photographié : elles ne disent rien de l’ensoleillement de votre site.'
          : 'Aucune ombre portée : l’orientation du site n’est pas renseignée.',
    });
  return notes;
}
/** One line over the view. */
export function situationCaption(setting: SituationSetting, photo: PhotoMarks | undefined, standing: boolean) {
  if (photo) {
    const scale = photoScale(photo);
    return scale.scaled
      ? `Photo · échelle estimée, yeux à environ ${metres(scale.eye_mm)}`
      : 'Photo sans repère · taille arbitraire, aucune mesure';
  }
  return standing ? `Vu à ${metres(setting.distance_mm)}, yeux à ${metres(setting.eye_mm)}` : 'Point de vue libre';
}
