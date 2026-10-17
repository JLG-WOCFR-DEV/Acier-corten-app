import { numericalVerdict } from './numericalVerdict';
const percent = (value: number | null) =>
  value === null
    ? 'Non disponible'
    : new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 3 }).format(value * 100) + ' %';
export default function NumericalStatus({ run }: { run: Record<string, any> }) {
  const verdict = numericalVerdict(run);
  return (
    <section className="numerical-status" aria-label="Vérification numérique et qualification">
      {verdict.alerts.length > 0 && (
        <div className="numerical-alert" role="status">
          <strong>Points à examiner</strong>
          <ul>
            {verdict.alerts.map((message) => (
              <li key={message}>{message}</li>
            ))}
          </ul>
        </div>
      )}
      <dl>
        <dt>Équilibre global</dt>
        <dd>{verdict.balanceLabel}</dd>
        <dt>Convergence du maillage</dt>
        <dd>{verdict.convergence}</dd>
        <dt>Qualification physique</dt>
        <dd>{verdict.qualification}</dd>
      </dl>
      <details>
        <summary>Preuves et portée des contrôles</summary>
        <dl>
          <dt>Écart de forces</dt>
          <dd>{percent(verdict.force)}</dd>
          <dt>Écart de moments</dt>
          <dd>{percent(verdict.moment)}</dd>
          <dt>Tolérance enregistrée</dt>
          <dd>{percent(verdict.tolerance)}</dd>
          {run.study && (
            <>
              <dt>Niveaux enregistrés</dt>
              <dd>{verdict.levels}</dd>
              <dt>Variation déplacement maximal</dt>
              <dd>{percent(verdict.characteristicChange)}</dd>
              <dt>Variation du champ de déplacements</dt>
              <dd>{percent(verdict.fieldChange)}</dd>
              <dt>Tolérance de convergence</dt>
              <dd>{percent(verdict.convergenceTolerance)}</dd>
            </>
          )}
        </dl>
        <p className="helper">
          {verdict.scope} Ces contrôles ne qualifient ni la matière, ni le cadre, ni les fixations.
        </p>
      </details>
    </section>
  );
}
