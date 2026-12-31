import * as THREE from 'three';

// Indicative sun for the garden scene: where the motif's shadow falls at a given solar hour and month, for a panel
// whose front face looks towards a compass direction. Outside the physics and the project's settings.

export const sunKey = 'oxypanel.garden-sun.v1';
/** Compass direction the panel's front face (+Z) looks towards, in degrees clockwise from north. */
export const facings = [
  { id: 'N', label: 'Nord', azimuth: 0 },
  { id: 'NE', label: 'Nord-est', azimuth: 45 },
  { id: 'E', label: 'Est', azimuth: 90 },
  { id: 'SE', label: 'Sud-est', azimuth: 135 },
  { id: 'S', label: 'Sud', azimuth: 180 },
  { id: 'SW', label: 'Sud-ouest', azimuth: 225 },
  { id: 'W', label: 'Ouest', azimuth: 270 },
  { id: 'NW', label: 'Nord-ouest', azimuth: 315 },
] as const;
export type Facing = (typeof facings)[number]['id'];
export const months = [
  'janvier',
  'février',
  'mars',
  'avril',
  'mai',
  'juin',
  'juillet',
  'août',
  'septembre',
  'octobre',
  'novembre',
  'décembre',
] as const;
/** Month 1–12 (the 21st), local apparent solar hour, panel facing and latitude in degrees north. */
export type SunSetting = { month: number; hour: number; facing: Facing; latitude: number };
// Morning in June, south-east-facing, at the latitude of Brittany: the face is lit, the motif's shadow falls behind on
// the left, and the sun stands on the same side as in the photographed garden, whose trees keep their own shadows.
export const defaultSun: SunSetting = { month: 6, hour: 8, facing: 'SE', latitude: 48 };
export const HOURS = { min: 4, max: 20, step: 0.5 };
export const LATITUDES = { min: 35, max: 60 };

export function parseSun(raw: string | null): SunSetting {
  try {
    const value = JSON.parse(raw ?? 'null');
    if (
      value?.schema_version !== 1 ||
      !Number.isInteger(value.month) ||
      value.month < 1 ||
      value.month > 12 ||
      !(value.hour >= HOURS.min && value.hour <= HOURS.max) ||
      !facings.some((f) => f.id === value.facing) ||
      !(value.latitude >= LATITUDES.min && value.latitude <= LATITUDES.max)
    )
      return { ...defaultSun };
    return { month: value.month, hour: value.hour, facing: value.facing, latitude: value.latitude };
  } catch {
    return { ...defaultSun };
  }
}
export const serializeSun = (value: SunSetting) => JSON.stringify({ schema_version: 1, ...value });

const RAD = Math.PI / 180;
/** Day of the year of the month's 21st, close to the solstices and equinoxes. */
export const dayOfYear = (month: number) => [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334][month - 1] + 21;
/**
 * Elevation above the horizon and azimuth clockwise from north, in degrees, at a local apparent solar hour (noon:
 * sun due south or north). Cooper's declination, no refraction or equation of time: about a degree of accuracy.
 */
export function sunPosition({ month, hour, latitude }: Pick<SunSetting, 'month' | 'hour' | 'latitude'>) {
  const declination = 23.44 * RAD * Math.sin(((2 * Math.PI) / 365) * (284 + dayOfYear(month))),
    angle = 15 * (hour - 12) * RAD,
    phi = latitude * RAD;
  const elevation = Math.asin(
    Math.sin(phi) * Math.sin(declination) + Math.cos(phi) * Math.cos(declination) * Math.cos(angle),
  );
  // Measured from south, positive towards the west, then turned to a compass bearing.
  const fromSouth = Math.atan2(
    Math.sin(angle),
    Math.cos(angle) * Math.sin(phi) - Math.tan(declination) * Math.cos(phi),
  );
  return { elevation: elevation / RAD, azimuth: (((fromSouth / RAD + 180) % 360) + 360) % 360 };
}
/**
 * Unit vector towards the sun in scene coordinates: +Y up, +Z the bearing of the front face, +X on the right of a
 * viewer facing the front.
 */
export function sunDirection(position: { elevation: number; azimuth: number }, facing: Facing) {
  const front = facings.find((f) => f.id === facing)!.azimuth,
    h = position.elevation * RAD,
    relative = (position.azimuth - front) * RAD;
  return new THREE.Vector3(-Math.cos(h) * Math.sin(relative), Math.sin(h), Math.cos(h) * Math.cos(relative));
}
/** The front face's side of the light: lit from the front, along the face (within 15°), or from behind. */
export function sunSide(position: { elevation: number; azimuth: number }, facing: Facing) {
  const toFace = sunDirection(position, facing).z;
  return Math.abs(toFace) < Math.sin(15 * RAD) ? 'along' : toFace > 0 ? 'front' : 'behind';
}
/** The facing that puts the sun behind the panel, against the light. */
export const backlitFacing = (azimuth: number): Facing => facings[(Math.round(azimuth / 45) + 4) % 8].id;
const sides = { front: 'face avant éclairée', along: 'lumière rasante sur la face', behind: 'contre-jour' };
/** Warmer and dimmer near the horizon, as the light crosses more atmosphere. Indicative. */
export function sunlight(elevation: number) {
  const low = THREE.MathUtils.smoothstep(elevation, 2, 18);
  return {
    color: new THREE.Color('#ffb070').lerp(new THREE.Color('#fff0d8'), low),
    scale: elevation <= 0 ? 0 : 0.35 + 0.65 * low,
  };
}
/** What is left of a photographed place's daylight at this height of the sun, per channel: all of it by day, warm
 * and dimmer near the horizon, blue once the sun has set. Never dark: the panel stays readable. Indicative. */
export function skylight(elevation: number) {
  return new THREE.Color(0.13, 0.17, 0.27)
    .lerp(new THREE.Color(0.62, 0.5, 0.44), THREE.MathUtils.smoothstep(elevation, -8, 4))
    .lerp(new THREE.Color(1, 1, 1), THREE.MathUtils.smoothstep(elevation, 0, 20));
}
/** Longest shadow drawn, in spans of the scene: near the horizon the shadow runs off towards infinity. */
const MAX_REACH = 8;
/**
 * Orthographic shadow box for a light along `direction`: the scene's box plus the box's shadow on the floor, so a
 * low sun keeps the whole shadow and a high one gets texels of a few millimetres.
 */
export function shadowFrame(direction: THREE.Vector3, box: THREE.Box3, floorY: number) {
  const corners: THREE.Vector3[] = [];
  for (const x of [box.min.x, box.max.x])
    for (const y of [box.min.y, box.max.y])
      for (const z of [box.min.z, box.max.z]) corners.push(new THREE.Vector3(x, y, z));
  const span = Math.max(...box.getSize(new THREE.Vector3()).toArray(), 1),
    longest = (MAX_REACH * span) / Math.max(Math.hypot(direction.x, direction.z), 1e-6),
    points = [...corners];
  // Each corner's shadow on the floor, cut at MAX_REACH spans; no ground shadow once the sun has set.
  if (direction.y > 1e-3)
    for (const corner of corners)
      points.push(
        corner.clone().addScaledVector(direction, -Math.min(Math.max(corner.y - floorY, 0) / direction.y, longest)),
      );
  const center = new THREE.Box3().setFromPoints(points).getCenter(new THREE.Vector3()),
    // Light space, looking along -direction from the centre with the default up vector of three's shadow camera.
    view = new THREE.Matrix4().lookAt(direction, new THREE.Vector3(), new THREE.Vector3(0, 1, 0)),
    inverse = view.clone().invert(),
    local = new THREE.Box3().setFromPoints(points.map((p) => p.clone().sub(center).applyMatrix4(inverse)));
  const margin = 0.03 * span,
    distance = local.max.z + span;
  return {
    center,
    distance,
    left: local.min.x - margin,
    right: local.max.x + margin,
    bottom: local.min.y - margin,
    top: local.max.y + margin,
    near: Math.max(distance - local.max.z - margin, span * 0.01),
    far: distance - local.min.z + margin,
  };
}

export const hourLabel = (hour: number) => `${Math.floor(hour)} h${hour % 1 ? ' 30' : ''}`;
/** Where the sun stands, and which way it lights the panel. */
export function sunState(setting: SunSetting) {
  const position = sunPosition(setting);
  return position.elevation > 0
    ? `hauteur ${Math.round(position.elevation)}°, azimut ${Math.round(position.azimuth)}°, ${sides[sunSide(position, setting.facing)]}`
    : 'sous l’horizon, ciel seul';
}
/** One line for captures: the setting, then the sun's state. */
export function sunCaption(setting: SunSetting) {
  const facing = facings.find((f) => f.id === setting.facing)!.label.toLowerCase();
  return `Soleil indicatif : 21 ${months[setting.month - 1]}, ${hourLabel(setting.hour)} solaire, face avant vers ${facing}, latitude ${setting.latitude}° N · ${sunState(setting)}`;
}
