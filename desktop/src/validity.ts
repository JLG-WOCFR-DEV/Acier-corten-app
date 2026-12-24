/** What each figure of a calculation is worth, one quantity at a time. Nothing here raises a proof: it reads them. */
import { numericalVerdict } from './numericalVerdict.ts';

type Data = Record<string, any>;
/** `confirmed` is numerical only: several meshes agree. It never says the panel holds. */
export type ValidityState = 'confirmed' | 'unconfirmed' | 'not_converged' | 'indicator' | 'not_computed';
export type ValidityRow = {
  id: 'deflection' | 'stress' | 'buckling' | 'unloading' | 'permanent' | 'distortion';
  label: string;
  value: string | null;
  state: ValidityState;
  detail: string;
};
export const STATE_LABELS: Record<ValidityState, string> = {
  confirmed: 'Confirmé sur plusieurs maillages',
  unconfirmed: 'Non confirmé',
  not_converged: 'Non convergé',
  indicator: 'Repère, pas un calcul',
  not_computed: 'Non calculé',
};
export type ValidityEvidence = {
  run: Data | null | undefined;
  /** Results of the separate studies, only when they belong to this very run. */
  stability?: Data | null;
  cycle?: Data | null;
  /** Indicators of the analysed drawing, for the distortion left by the cut. */
  metrics?: Data | null;
};

const fmt = (value: number, digits = 4) =>
  new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: digits }).format(value);
const finite = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value);
const own = (study: Data | null | undefined, run: Data | null | undefined) =>
  study?.status === 'completed' && !!run?.id && study.run_id === run.id ? study : null;

/** Levels finished before a study stopped, for lack of memory for instance: kept, and never presented as its result. */
export function partialLevels(run: Data | null | undefined): Data[] {
  if (!run?.study || run.read_error || (run.data?.execution_status ?? run.execution_status) === 'completed') return [];
  return (run.data?.runs ?? []).filter(
    (level: Data) => level.execution_status === 'completed' && finite(level.results?.max_displacement_mm),
  );
}

function deflectionRow(run: Data | null | undefined): ValidityRow {
  const base = { id: 'deflection' as const, label: 'Flèche sous charge' };
  const verdict = numericalVerdict(run);
  if (!verdict.usable) {
    const last = partialLevels(run).at(-1);
    if (last)
      return {
        ...base,
        value: `${fmt(last.results.max_displacement_mm)} mm`,
        state: 'unconfirmed',
        detail: `Étude arrêtée avant la fin : valeur du dernier maillage terminé (${fmt(last.mesh_size_mm)} mm), que rien ne confirme.`,
      };
    return { ...base, value: null, state: 'not_computed', detail: 'Aucun calcul terminé et lisible pour ce panneau.' };
  }
  const value = `${fmt(run!.results.max_displacement_mm)} mm`;
  const change =
    verdict.fieldChange === null
      ? ''
      : ` Écart entre les deux derniers maillages : ${fmt(verdict.fieldChange * 100, 2)} %.`;
  if (verdict.converged) return { ...base, value, state: 'confirmed', detail: `${verdict.levels} maillages.${change}` };
  if (run!.study)
    return {
      ...base,
      value,
      state: 'not_converged',
      detail: `Les maillages autorisés ne s’accordent pas assez.${change}`,
    };
  return {
    ...base,
    value,
    state: 'unconfirmed',
    detail: 'Un seul maillage : relancez avec « Étude de convergence » pour savoir si la valeur tient.',
  };
}

/** Same 5 % as the load cycle asks of its peaks. */
const SETTLED_PEAK = 0.05;
function peakChange(run: Data | null | undefined) {
  const peaks = (run?.study ? (run.data?.runs ?? []) : []).map((level: Data) => level.results?.max_von_mises_MPa);
  const [before, after] = peaks.slice(-2);
  return finite(before) && finite(after) && after > 0
    ? { before, after, change: Math.abs(after - before) / after }
    : null;
}

function stressRow(run: Data | null | undefined, cycle: Data | null): ValidityRow {
  const base = { id: 'stress' as const, label: 'Contrainte locale' };
  if (!numericalVerdict(run).usable)
    return { ...base, value: null, state: 'not_computed', detail: 'Aucun calcul terminé et lisible pour ce panneau.' };
  const stress = run!.results.max_von_mises_MPa;
  const ratio = run!.results.model_assessment?.yield?.ratio;
  const part = finite(ratio)
    ? ` Soit ${fmt(ratio * 100, 3)} % de la limite élastique saisie.`
    : ' Limite élastique non applicable ou absente.';
  const moving = peakChange(run);
  const levels = moving
    ? ` Entre les deux derniers maillages, le pic passe de ${fmt(moving.before, 3)} à ${fmt(moving.after, 3)} MPa.`
    : '';
  const studied =
    cycle?.stress_convergence === 'converged'
      ? ' Le cycle donne des contraintes convergées aux points de Gauss, une mesure différente de ce maximum.'
      : cycle?.stress_convergence === 'not_converged'
        ? ' Le cycle de charge non plus ne donne pas de pic convergé.'
        : '';
  const unsettled = cycle?.stress_convergence === 'not_converged' || (moving && moving.change > SETTLED_PEAK);
  return {
    ...base,
    value: finite(stress) ? `${fmt(stress)} MPa` : null,
    state: unsettled ? 'not_converged' : 'unconfirmed',
    detail: `Pic sensible au maillage près des angles rentrants : la convergence de la flèche ne le confirme pas.${levels}${part}${studied}`,
  };
}

function bucklingRow(run: Data | null | undefined, stability: Data | null): ValidityRow {
  const base = { id: 'buckling' as const, label: 'Mode de flambement' };
  if (!stability) {
    const standing = run?.data?.case?.support === 'clamped_bottom';
    return {
      ...base,
      value: null,
      state: 'not_computed',
      detail: standing
        ? 'Étude distincte, à lancer avec « Calculer les modes de flambement ».'
        : 'Étude réservée à la plaque dressée sous son poids. La flèche ne renseigne pas sur l’instabilité.',
    };
  }
  const state =
    stability.convergence === 'converged'
      ? 'confirmed'
      : stability.convergence === 'not_converged'
        ? 'not_converged'
        : 'unconfirmed';
  return {
    ...base,
    value: `× ${fmt(stability.factors[0])} le poids`,
    state,
    detail:
      'Premier facteur critique linéaire. L’amplitude du mode est conventionnelle et les défauts réels le réduisent.',
  };
}

function unloadingRow(cycle: Data | null): ValidityRow {
  const base = { id: 'unloading' as const, label: 'Retour après décharge' };
  const left = cycle?.levels?.at(-1)?.phases?.unloaded?.peak_resultant_mm;
  if (!cycle || !finite(left))
    return {
      ...base,
      value: null,
      state: 'not_computed',
      detail: 'Étude distincte, « Cycle de charge-décharge ». Une flèche sous charge ne dit pas ce qui reste ensuite.',
    };
  return {
    ...base,
    value: `${fmt(left, 3)} mm restants`,
    state: cycle.convergence === 'converged' ? 'confirmed' : 'not_converged',
    detail: 'Matière supposée élastique : ce reste mesure la qualité du calcul, pas un pli de la tôle.',
  };
}

function distortionRow(metrics: Data | null | undefined): ValidityRow {
  const flat = metrics?.flatness;
  const density = flat?.max_local_cut_density_m_per_m2,
    limit = flat?.cut_density_limit_m_per_m2;
  const known = finite(density) && finite(limit);
  return {
    id: 'distortion',
    label: 'Voile de découpe',
    value: known ? `${fmt(density, 3)} m/m² de coupe` : null,
    state: known ? 'indicator' : 'not_computed',
    detail:
      (known ? `Densité de coupe locale, pour un repère de ${fmt(limit, 3)} m/m². ` : '') +
      'La chaleur du laser n’est pas calculée : seule une pièce d’essai montre le voile.',
  };
}

/** Six quantities, always all of them: the ones that were not calculated are the point of the table. */
export function validityRows({ run, stability, cycle, metrics }: ValidityEvidence): ValidityRow[] {
  const ownCycle = own(cycle, run);
  return [
    deflectionRow(run),
    stressRow(run, ownCycle),
    bucklingRow(run, own(stability, run)),
    unloadingRow(ownCycle),
    {
      id: 'permanent',
      label: 'Déformation permanente',
      value: null,
      state: 'not_computed',
      detail: 'Aucun calcul de plasticité ici. La flèche sous charge n’est pas une déformation permanente.',
    },
    distortionRow(metrics),
  ];
}

/** Mesh and grade behind the figures, as recorded with the run. */
export function provenance(run: Data | null | undefined): [string, string][] {
  const mesh = run?.data?.mesh,
    material = run?.data?.case?.material,
    size = run?.data?.runs?.at?.(-1)?.mesh_size_mm ?? run?.data?.case?.mesh?.size_mm;
  const rows: [string, string][] = [];
  if (finite(size)) rows.push(['Maille la plus fine lancée', `${fmt(size)} mm`]);
  if (run?.study) {
    const levels: Data[] = run.data?.runs ?? [];
    const done = levels.filter((level) => level.execution_status === 'completed').length;
    rows.push(['Maillages terminés', done === levels.length ? String(done) : `${done} sur ${levels.length} lancés`]);
  }
  if (finite(mesh?.minimum_angle_deg))
    rows.push([
      'Qualité du maillage',
      `${mesh.passed_basic_checks ? 'contrôles de base satisfaits' : 'à revoir'}, angle minimal ${fmt(mesh.minimum_angle_deg, 3)}°`,
    ]);
  if (material) {
    rows.push([
      'Matière du calcul',
      `${material.name || 'sans nom'}, E ${fmt(material.E_MPa)} MPa, ν ${fmt(material.poisson)}`,
    ]);
    rows.push([
      'Limite élastique',
      finite(material.yield_strength_MPa)
        ? `${fmt(material.yield_strength_MPa)} MPa, source : ${material.yield_strength_source || 'non citée'}`
        : 'non renseignée',
    ]);
  }
  if (run?.data?.reason) rows.push(['Raison de l’arrêt', String(run.data.reason)]);
  return rows;
}
