import type { StabilityResult } from '../services/contracts/responses';
import type { Data, Setter } from '../workbench/types';
import type { ResultPresentation } from '../resultPresentation';
import { openReport } from '../services/desktopService';
import { historyReason } from '../cancellationDisplay';
import AssessmentCard, { assessmentTitle } from '../ModelAssessment';
import NumericalStatus from '../NumericalStatus';
import { resultContext } from '../sessionState';
import { presentCalculation } from '../resultPresentation';
import { runIssue } from '../actionableError';
import IssueNotice from '../IssueNotice';
import { number, runStatus } from '../workbench/display';
type ResultsParametersProps = {
  stability?: StabilityResult;
  mode: string;
  sceneRun: Data | null | undefined;
  setRunChoice: Setter<string>;
  panelRuns: Data[];
  unsaved: boolean;
  summary: ResultPresentation;
  latest: Data | null | undefined;
  setMode: Setter<string>;
  setView: Setter<string>;
  results: Data | null | undefined;
};
export function ResultsParameters({
  stability,
  mode,
  sceneRun,
  setRunChoice,
  panelRuns,
  unsaved,
  summary,
  latest,
  setMode,
  setView,
  results,
}: ResultsParametersProps) {
  return (
    <>
      <h2>Le calcul affiché</h2>
      <p className="helper">Les valeurs appartiennent à la révision sélectionnée.</p>{' '}
      {mode === 'results' && (
        <select
          className="view3d-source"
          aria-label="Calcul affiché"
          value={sceneRun?.id ?? 'geometry'}
          onChange={(e) => setRunChoice(e.target.value)}
        >
          <option value="geometry">Géométrie analysée · sans contraintes</option>
          {panelRuns.map((r: Data) => (
            <option value={r.id} key={r.id}>
              {r.solver} · t {number(r.data?.case?.thickness_mm)} mm · {new Date(r.created_utc).toLocaleString('fr-FR')}{' '}
              · {resultContext(!!r.current, unsaved).short} · {runStatus(r)}
            </option>
          ))}
        </select>
      )}
      {stability && (
        <section className="form-group">
          <h2>Stabilité au flambement</h2>
          <p>
            Facteurs critiques par rapport au poids propre appliqué. Étude linéaire expérimentale sur un seul maillage,
            sans qualification de résistance.
          </p>
          <ol>
            {stability.factors.map((factor, i) => (
              <li key={i}>
                Mode {i + 1} · × {number(factor, 5)}
              </li>
            ))}
          </ol>
        </section>
      )}
      <dl>
        <dt>Épaisseur calculée</dt>
        <dd>{number(summary.thicknessMm)} mm</dd>
        <dt>Masse du métal</dt>
        <dd>{number(summary.massKg)} kg</dd>
        <dt>Poids de référence</dt>
        <dd>{number(summary.weightN)} N</dd>
        <dt>Solveur</dt>
        <dd>{latest?.solver ?? '—'}</dd>
      </dl>
      <p className="helper">
        Poids de référence à 9,80665 m/s², hors cadre et fixations. Il n’ajoute aucune charge au calcul.
      </p>
      {latest && (
        <details>
          <summary>Identité et poids propre appliqué</summary>
          <dl>
            <dt>Calcul</dt>
            <dd className="result-identifier">{summary.id}</dd>
            <dt>Révision calculée</dt>
            <dd className="result-identifier">{summary.revision ?? 'Non renseignée'}</dd>
            <dt>Poids propre [X, Y, Z]</dt>
            <dd>
              {summary.gravityForceN
                ? summary.gravityForceN.map((v) => number(v)).join(' ; ') + ' N'
                : 'Non disponible'}
            </dd>
          </dl>
        </details>
      )}
      <button
        className="full"
        onClick={() => {
          setMode('mechanics');
          setView('2d');
        }}
      >
        Modifier le cas mécanique
      </button>
      <details>
        <summary>Hypothèses et limites</summary>
        <AssessmentCard value={results?.model_assessment} />
      </details>
    </>
  );
}

type ResultsInspectionProps = {
  panel: number;
  latest: Data | null | undefined;
  unsaved: boolean;
  summary: ResultPresentation;
  view: string;
  results: Data | null | undefined;
  native: boolean;
  setError: Setter<string>;
  historyOpen: boolean;
  setHistoryOpen: Setter<boolean>;
  data: Data;
  sceneRun: Data | null | undefined;
  busy: boolean;
  setRunChoice: Setter<string>;
  setView: Setter<string>;
};
export function ResultsInspection({
  panel,
  latest,
  unsaved,
  summary,
  view,
  results,
  native,
  setError,
  historyOpen,
  setHistoryOpen,
  data,
  sceneRun,
  busy,
  setRunChoice,
  setView,
}: ResultsInspectionProps) {
  return (
    <>
      <span className="eyebrow">MÉCANIQUE EXPÉRIMENTALE</span>
      <h2>Résultats du panneau {panel}</h2>
      {latest ? (
        <>
          <span
            className={
              'badge ' + (resultContext(!!latest.current, unsaved).short === 'courant' ? 'neutral' : 'warning')
            }
          >
            {resultContext(!!latest.current, unsaved).long}
          </span>
          <div className="result-main">
            <strong>{number(summary.displacementMm, 5)}</strong>
            <span>mm · déplacement maximal</span>
          </div>
          <dl>
            <dt>Exécution</dt>
            <dd>{runStatus(latest)}</dd>
            <dt>Vérification numérique</dt>
            <dd>{summary.numerical}</dd>
            <dt>Qualification physique</dt>
            <dd>{summary.qualification}</dd>
            <dt>Hypothèses du modèle</dt>
            <dd>{assessmentTitle[summary.modelStatus ?? ''] ?? 'Non évaluées'}</dd>
            <dt>Contraintes maximales</dt>
            <dd>{number(summary.stressMPa)} MPa</dd>
          </dl>
          <NumericalStatus run={latest} />
          <IssueNotice issue={runIssue(latest)} />
          {view === '2d' && <AssessmentCard value={results?.model_assessment} />}
          <p className="helper">
            Les contraintes dépendent de la méthode d’extraction. Elles ne constituent pas un verdict de résistance.
          </p>
          <button
            className="full"
            disabled={!native || !latest.report_path || !!latest.read_error}
            onClick={() => openReport(latest.report_path).catch((e) => setError(String(e)))}
          >
            Ouvrir le rapport détaillé ↗
          </button>
        </>
      ) : (
        <p className="helper">
          Sélectionnez un calcul dans la liste 3D ou lancez-en un depuis la configuration mécanique.
        </p>
      )}
      <div className="divider" />
      <button
        type="button"
        className="history-toggle"
        aria-expanded={historyOpen}
        aria-controls="run-history"
        onClick={() => setHistoryOpen((open) => !open)}
      >
        Historique conservé
      </button>
      {historyOpen && (
        <div id="run-history">
          {data.runs
            .filter((r: Data) => r.panel === panel)
            .map((r: Data) => {
              const row = presentCalculation(r, unsaved);
              const reason = historyReason(r);
              return (
                <button
                  className={'history-row ' + (sceneRun?.id === r.id ? 'selected' : '')}
                  aria-pressed={sceneRun?.id === r.id}
                  data-execution={r.execution_status}
                  key={r.id}
                  disabled={busy}
                  onClick={() => {
                    setRunChoice(r.id);
                    if ((r.data?.execution_status ?? r.execution_status) === 'completed' && !r.read_error && r.results)
                      setView('3d');
                  }}
                >
                  <span>
                    {r.solver} · t {number(row.caseThicknessMm)} mm ·{' '}
                    {new Date(r.created_utc).toLocaleDateString('fr-FR')}
                  </span>
                  <strong>{number(row.displacementMm, 5)} mm</strong>
                  <small>
                    {number(row.massKg)} kg · {resultContext(!!r.current, unsaved).long} · {runStatus(r)}
                    {reason ? ` · ${reason}` : ''}
                    {r.read_error ? ` · ${r.read_error}` : ''}
                  </small>
                </button>
              );
            })}
        </div>
      )}
    </>
  );
}
