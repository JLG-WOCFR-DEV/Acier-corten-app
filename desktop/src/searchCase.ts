/** What the reinforcement search calculates, read from the saved project case. No worker call. */

const SUPPORTS: Record<string, string> = {
  clamped_perimeter: 'Pourtour encastré idéal',
  clamped_bottom: 'Bord inférieur encastré idéal',
  simply_supported_perimeter: 'Pourtour simplement appuyé idéal',
};

const APPLICATIONS: Record<string, string> = {
  unspecified: 'usage non précisé',
  single_static: 'charge statique isolée',
  repeated: 'charge répétée',
};

/** The case a new project starts from (projects.new_project): it describes no real installation. */
export const DEFAULT_PRESSURE_MPA = 1e-5;

type Mechanics = {
  support: string;
  loads: { pressure_MPa: number; gravity_m_s2: number[]; application?: string };
};

export type SearchCase = { support: string; loads: string[]; thickness: string; isDefault: boolean };

const fr = (value: number, digits = 4) =>
  new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: digits }).format(value);

export function describeSearchCase(mechanics: Mechanics, thicknessMm: number): SearchCase {
  const { pressure_MPa: pressure, gravity_m_s2: gravity, application = 'unspecified' } = mechanics.loads;
  const loads: string[] = [];
  if (pressure) loads.push(`pression ${fr(Math.abs(pressure) * 1e6)} Pa ${pressure > 0 ? 'vers +Z' : 'vers −Z'}`);
  const g = Math.hypot(...gravity);
  if (g) {
    const axis = ['X', 'Y', 'Z'][gravity.findIndex((x) => Math.abs(x) === Math.max(...gravity.map(Math.abs)))];
    loads.push(`poids propre ${fr(g, 3)} m/s², axe ${axis}${axis === 'Z' ? ' (plaque couchée)' : ' (plaque dressée)'}`);
  }
  loads.push(APPLICATIONS[application] ?? application);
  return {
    support: SUPPORTS[mechanics.support] ?? mechanics.support,
    loads,
    thickness: `${fr(thicknessMm)} mm`,
    isDefault:
      mechanics.support === 'clamped_perimeter' &&
      pressure === DEFAULT_PRESSURE_MPA &&
      !g &&
      application === 'unspecified',
  };
}
