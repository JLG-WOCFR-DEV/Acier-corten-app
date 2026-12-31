import {
  decisionActionInDossier,
  decisionActionLabel,
  decisionCountSummary,
  decisionIcon,
  decisionTone,
  type DecisionSheetData,
} from './decisionSheetDisplay';

export default function DecisionSheetPanel({
  sheet,
  onCutting,
  onWorkshop,
  onMechanics,
}: {
  sheet: DecisionSheetData;
  onCutting: (panel?: number) => void;
  onWorkshop: (field?: 'material' | 'workshop') => void;
  onMechanics?: (panel: number) => void;
}) {
  function handleAction(action: string | null) {
    if (action === 'cutting' || action === 'analyze' || action === 'preview') onCutting();
    else if (action === 'workshop') onWorkshop('workshop');
    else if (action === 'mechanics') onMechanics?.(1);
  }

  return (
    <section
      className="decision-sheet"
      aria-labelledby="decision-sheet-title"
      data-decision-sheet="v1"
      data-overall-status={sheet.overall_status}
    >
      <header>
        <span className="eyebrow">FICHE DE DÉCISION · 5 QUESTIONS · SANS SCORE MOYEN</span>
        <h2 id="decision-sheet-title">
          <span aria-hidden="true">{decisionIcon(sheet.overall_status)} </span>
          {sheet.overall_label}
        </h2>
        <p className="helper">
          {decisionCountSummary(sheet.counts)}
          {sheet.revision_id ? ` · Révision ${sheet.revision_id}` : ' · Aucune révision active'}
          {sheet.dirty ? ' · Modifications non analysées' : ''}
        </p>
      </header>
      <table className="variant-table">
        <thead>
          <tr>
            <th>Question</th>
            <th>Statut</th>
            <th>Preuves et point bloquant</th>
            <th>Suite</th>
          </tr>
        </thead>
        <tbody>
          {sheet.questions.map((item) => {
            const actionLabel = decisionActionLabel(item.next_action);
            return (
              <tr key={item.id} data-question={item.id} data-tone={decisionTone(item.status)}>
                <td>
                  <strong>{item.question}</strong>
                </td>
                <td>
                  <span aria-hidden="true">{decisionIcon(item.status)} </span>
                  {item.status_label}
                </td>
                <td>
                  <div>{item.summary}</div>
                  {item.missing_proof && (
                    <div className="helper">
                      {item.status === 'blocked' ? 'À faire' : 'Si la preuve manque'} : {item.missing_proof}
                    </div>
                  )}
                  {item.evidence.length > 0 && <div className="helper">{item.evidence.join(' · ')}</div>}
                </td>
                <td>
                  {actionLabel && !decisionActionInDossier(item.next_action) ? (
                    <button type="button" onClick={() => handleAction(item.next_action)}>
                      {actionLabel}
                    </button>
                  ) : (
                    <span>{actionLabel ?? '—'}</span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}
