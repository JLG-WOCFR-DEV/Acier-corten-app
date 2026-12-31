/** Mass and loads of one panel, each figure from a named origin. No worker call, no display setting. */
import { STANDARD_GRAVITY } from './resultSummary.ts';

/** Structural steel, for traverses whose section is declared without a grade. */
const STEEL_KG_M3 = 7850;

type Section = { shape: 'tube' | 'flat'; depth_mm: number; breadth_mm: number; wall_mm?: number };
type Stiffeners = { count: number; profile: string; section?: Section | null };
export type Loads = { pressure_MPa: number; gravity_m_s2: readonly number[] };
export type WeightInput = {
  /** Metal of the analysed drawing; left out for a run, whose own mass decides. */
  areaMm2?: number | null;
  thicknessMm: number;
  densityKgM3: number;
  /** Mass of a completed run, on its own mesh. */
  massKg?: number | null;
  loads: Loads;
  widthMm: number;
  stiffeners?: Stiffeners | null;
};
export type Accessory = { label: string; massKg: number | null; note: string };
export type WeightAccount = {
  areaMm2: number;
  massKg: number;
  referenceN: number;
  gravityN: number[];
  pressureN: number;
  totalN: number[];
  /** Gravity of the case beside standard gravity: 0 when the case leaves the weight out. */
  gravityShare: number;
  /** The typed pressure already stands for the weight that gravity applies too. */
  doubled: boolean;
  accessories: Accessory[];
};

const positive = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value) && value > 0;

function sectionArea({ shape, depth_mm: depth, breadth_mm: breadth, wall_mm: wall }: Section) {
  if (shape === 'flat') return depth * breadth;
  return depth * breadth - (depth - 2 * wall!) * (breadth - 2 * wall!);
}

/** What stands beside the sheet: weighed when its section is known, named otherwise. */
function accessoriesOf(stiffeners: Stiffeners | null | undefined, widthMm: number): Accessory[] {
  const rows: Accessory[] = [];
  if (stiffeners) {
    const { count, profile, section } = stiffeners;
    rows.push({
      label: `${count} traverse${count > 1 ? 's' : ''} (${profile})`,
      massKg: section ? count * sectionArea(section) * widthMm * STEEL_KG_M3 * 1e-9 : null,
      note: section ? 'section déclarée, longueur prise égale à la largeur du panneau' : 'section non déclarée',
    });
  }
  rows.push({ label: 'Poteaux, cadre, fixations, visserie', massKg: null, note: 'non déclarés' });
  return rows;
}

/** Null when a needed figure is absent: nothing is guessed from another panel or run. */
export function weightAccount(input: WeightInput): WeightAccount | null {
  const { areaMm2, thicknessMm, densityKgM3, massKg, loads, widthMm, stiffeners } = input;
  if (!positive(thicknessMm) || !positive(densityKgM3)) return null;
  const perArea = thicknessMm * densityKgM3 * 1e-9;
  const mass = positive(massKg) ? massKg : positive(areaMm2) ? areaMm2 * perArea : null;
  if (mass === null) return null;
  const area = mass / perArea;
  if (loads.gravity_m_s2.length !== 3 || ![loads.pressure_MPa, ...loads.gravity_m_s2].every(Number.isFinite))
    return null;
  const gravityN = loads.gravity_m_s2.map((g) => mass * g);
  const pressureN = loads.pressure_MPa * area;
  const across = gravityN[2];
  return {
    areaMm2: area,
    massKg: mass,
    referenceN: mass * STANDARD_GRAVITY,
    gravityN,
    pressureN,
    totalN: [gravityN[0], gravityN[1], across + pressureN],
    gravityShare: Math.hypot(...loads.gravity_m_s2) / STANDARD_GRAVITY,
    doubled: across !== 0 && pressureN !== 0 && Math.abs(pressureN - across) <= 0.01 * Math.abs(across),
    accessories: accessoriesOf(stiffeners, widthMm),
  };
}
