import './validityReport.css';
import { provenance, STATE_LABELS, validityRows, type ValidityEvidence } from './validity';

/** One line for each quantity, so that a sound deflection never vouches for the rest. */
export default function ValidityReport(evidence: ValidityEvidence) {
  const origin = provenance(evidence.run);
  return (
    <section className="validity-report" aria-label="Validité par grandeur">
      <h3>Ce que valent ces chiffres</h3>
      <dl>
        {validityRows(evidence).map((row) => (
          <div key={row.id} data-quantity={row.id} data-state={row.state}>
            <dt>{row.label}</dt>
            <dd>
              {row.value && <strong>{row.value}</strong>}{' '}
              <span className="validity-state">{STATE_LABELS[row.state]}</span>
              <small>{row.detail}</small>
            </dd>
          </div>
        ))}
      </dl>
      {origin.length > 0 && (
        <details>
          <summary>Maillage et matière du calcul</summary>
          <dl>
            {origin.map(([label, value]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </details>
      )}
      <p className="helper">
        « Confirmé » porte sur le calcul seul. Le cadre, les soudures, les fixations et la pose réelle ne sont pas
        vérifiés.
      </p>
    </section>
  );
}
