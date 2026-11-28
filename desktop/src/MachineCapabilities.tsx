import { capabilityRows, installationStatus, type MachineDiagnostic } from './machineCapabilitiesModel';
import { capabilityIssue } from './actionableError';
import IssueNotice from './IssueNotice';
import './machineCapabilities.css';
export default function MachineCapabilities({
  diagnostic,
  native,
  diagnosing,
  busy,
  onRefresh,
}: {
  diagnostic: MachineDiagnostic | null;
  native: boolean;
  diagnosing: boolean;
  busy: boolean;
  onRefresh: () => void;
}) {
  const installation = installationStatus(diagnostic),
    worker = diagnostic?.worker_runtime,
    ui = diagnostic?.ui_runtime;
  return (
    <section
      id="machine-diagnostic"
      className="machine-capabilities"
      aria-label="Diagnostic des capacités"
      aria-busy={diagnosing}
    >
      <div className="machine-capabilities-heading">
        <div>
          <h2>Capacités de la machine</h2>
          <p role="status">
            {!native
              ? 'Le navigateur ne peut pas vérifier les outils installés sur cette machine.'
              : diagnosing
                ? 'Diagnostic en cours…'
                : !diagnostic
                  ? 'Diagnostic non obtenu. Actualisez pour vérifier les outils locaux.'
                  : `${diagnostic.host?.system ?? 'Système non renseigné'} · ${diagnostic.host?.architecture ?? 'Architecture non renseignée'}`}
          </p>
        </div>
        {native && (
          <button disabled={busy || diagnosing} onClick={onRefresh}>
            {diagnosing ? 'Vérification…' : 'Actualiser le diagnostic'}
          </button>
        )}
      </div>
      {native && !diagnosing && (
        <div className="runtime-identity">
          <h3>Version utilisée</h3>
          <p role={installation.warning ? 'alert' : 'status'}>{installation.label}</p>
          <dl>
            <dt>Interface</dt>
            <dd>{ui?.version ?? 'Non obtenue'}</dd>
            <dt>Moteur de calcul</dt>
            <dd>{worker?.version ?? 'Non obtenu'}</dd>
            <dt>Installation du moteur</dt>
            <dd>{worker?.release_id ?? 'Non identifiée'}</dd>
          </dl>
          {(ui?.executable || worker) && (
            <details>
              <summary>Informations pour le diagnostic</summary>
              <p>
                Ces informations décrivent les processus interrogés. Après une mise à jour, fermez puis relancez
                l’application. Les contrôles portent sur les fichiers installés, pas sur la qualification mécanique.
              </p>
              <dl>
                <dt>Interface exécutée</dt>
                <dd>{ui?.executable ?? 'Non obtenue'}</dd>
                <dt>Python exécuté</dt>
                <dd>{worker?.executable ?? 'Non obtenu'}</dd>
                <dt>Paquet Python chargé</dt>
                <dd>{worker?.package ?? 'Non obtenu'}</dd>
              </dl>
              {worker?.detail && <p>{worker.detail}</p>}
            </details>
          )}
        </div>
      )}
      {!native ? (
        <p>
          Ouvrez l’application installée pour diagnostiquer Gmsh, Docker et les solveurs. Les démonstrations restent
          consultables ici.
        </p>
      ) : (
        !diagnosing &&
        diagnostic && (
          <ul className="machine-capabilities-list">
            {capabilityRows(diagnostic).map((row) => (
              <li key={row.id}>
                <div className="machine-capabilities-label">
                  <strong>{row.name}</strong>
                  <span data-state={row.state}>{row.label}</span>
                </div>
                <IssueNotice issue={capabilityIssue(row.reason, row.detail)} />
                {row.state !== 'available' && row.detail && !capabilityIssue(row.reason, row.detail) && (
                  <details>
                    <summary>Détail du diagnostic</summary>
                    <pre>{row.detail}</pre>
                  </details>
                )}
              </li>
            ))}
          </ul>
        )
      )}
    </section>
  );
}
