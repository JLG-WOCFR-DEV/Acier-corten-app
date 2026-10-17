/** Presentation of recorded checks, never a new physical qualification. */
type Data = Record<string, any>;
const finite = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v) && v >= 0;
export function numericalVerdict(run: Data | null | undefined) {
  const usable = !!run && !run.read_error && run.execution_status === 'completed' && !!run.results;
  const results = usable ? run!.results : null,
    balance = results?.balance;
  const force = finite(balance?.relative_force_error) ? balance.relative_force_error : null;
  const moment = finite(balance?.relative_moment_error) ? balance.relative_moment_error : null;
  const tolerance = finite(balance?.tolerance) ? balance.tolerance : null;
  const balanceKnown = force !== null && moment !== null && tolerance !== null && typeof balance?.passed === 'boolean';
  const balancePassed = balanceKnown && balance.passed === true && force <= tolerance && moment <= tolerance;
  const balanceLabel = !balanceKnown
    ? 'Non établi'
    : balancePassed
      ? 'Critère enregistré satisfait'
      : 'Critère non satisfait';
  const study = run?.study === true;
  const history = usable && study && Array.isArray(run?.data?.convergence) ? run.data.convergence : [];
  const last = history.at(-1);
  const levels = usable && study && Array.isArray(run?.data?.runs) ? run.data.runs : [];
  const required = run?.data?.case?.mesh?.levels;
  const convergenceTolerance = run?.data?.tolerances?.convergence;
  const proof =
    last &&
    finite(last.characteristic_relative_change) &&
    finite(last.field_relative_change) &&
    finite(convergenceTolerance) &&
    Number.isInteger(required) &&
    required >= 3 &&
    levels.length >= required &&
    levels.every((v: Data) => v.execution_status === 'completed') &&
    Array.isArray(last.levels) &&
    last.levels[0] === levels.length - 1 &&
    last.levels[1] === levels.length;
  const numerical = run?.data?.numerical_status ?? run?.numerical_status;
  const converged = !!(
    proof &&
    last.passed === true &&
    last.characteristic_relative_change <= convergenceTolerance &&
    last.field_relative_change <= convergenceTolerance &&
    numerical === 'satisfactory' &&
    balancePassed
  );
  const convergence = !usable
    ? 'Non évaluée'
    : !study
      ? 'Non étudiée · calcul isolé'
      : converged
        ? 'Critères de déplacement satisfaits'
        : numerical === 'not_converged'
          ? 'Non convergée'
          : proof
            ? 'Critères non satisfaits'
            : 'Preuves incomplètes';
  const alerts: string[] = [];
  if (!usable)
    alerts.push(
      run?.read_error
        ? 'Résultats illisibles ou refusés : aucun verdict numérique disponible.'
        : 'Calcul sans résultat exploitable : aucun verdict numérique disponible.',
    );
  else {
    if (!balanceKnown) alerts.push('Bilan de forces et de moments incomplet.');
    else if (!balancePassed)
      alerts.push('Équilibre global non satisfait : examiner les charges, réactions et journaux.');
    if (numerical === 'insufficient')
      alerts.push('Vérification numérique enregistrée insuffisante : consulter le rapport détaillé.');
    if (!study) alerts.push('Calcul isolé : la précision liée au maillage n’est pas établie.');
    else if (!converged)
      alerts.push(
        numerical === 'not_converged'
          ? 'Convergence insuffisante dans les niveaux autorisés.'
          : 'La convergence ne peut pas être confirmée par les preuves disponibles.',
      );
    const assessment = results?.model_assessment;
    if (assessment?.status === 'beyond_elastic_model')
      alerts.push('Limite élastique atteinte : la réponse linéaire ne prédit pas le pli permanent.');
    else if (assessment?.status === 'review_required')
      alerts.push('Hypothèses du modèle à examiner avant toute interprétation physique.');
    else if (assessment?.status !== 'no_limit_detected')
      alerts.push('Résistance matière non évaluée avec les données disponibles.');
  }
  return {
    usable,
    alerts,
    balanceLabel,
    balancePassed,
    force,
    moment,
    tolerance,
    convergence,
    converged,
    characteristicChange: proof ? last.characteristic_relative_change : null,
    fieldChange: proof ? last.field_relative_change : null,
    convergenceTolerance: proof ? convergenceTolerance : null,
    levels: levels.length,
    qualification: 'Non évaluée',
    scope: study
      ? 'Convergence des déplacements ; convergence des maxima de contraintes non démontrée.'
      : 'Contrôles élémentaires du calcul ; aucune étude de convergence.',
  };
}
