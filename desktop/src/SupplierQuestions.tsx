import { useState } from 'react';
import { ActionIcon } from './ActionIcon';
import { LiveNotice } from './LiveNotice';
import { copyText } from './services/browserFiles';
import type { SupplierQuestionsData } from './services/contracts/workshopDelivery';
import type { Data } from './workbench/types';
import './supplierQuestions.css';

const day = (value: string) => value.split('-').reverse().join('/');
const TONES: Record<string, string> = { reconfirm: 'warning' };

/** Questions for the workshop, each beside what the project assumes. Nothing is sent from here. */
export default function SupplierQuestions({
  path,
  busy,
  unsaved,
  perform,
  onWorkshop,
  copy = copyText,
}: {
  path: string;
  busy: boolean;
  unsaved: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
  onWorkshop: () => void;
  copy?: (text: string) => Promise<void>;
}) {
  const [sheet, setSheet] = useState<SupplierQuestionsData | null>(null),
    [issue, setIssue] = useState(''),
    [notice, setNotice] = useState('');
  async function prepare() {
    setIssue('');
    setNotice('');
    const result = await perform({ operation: 'supplier_questions', path });
    if (result) setSheet(result as SupplierQuestionsData);
    else setIssue('Questions non préparées. Réessayez.');
  }
  async function copyMessage() {
    try {
      await copy(sheet!.text);
      setNotice('Message copié. Relisez-le avant de l’envoyer.');
    } catch {
      setIssue('Copie non confirmée. Réessayez.');
    }
  }
  const open = sheet
    ? sheet.counts.missing + sheet.counts.assumed + sheet.counts.reconfirm + sheet.counts.published
    : 0;
  return (
    <section className="supplier-questions" aria-labelledby="questions-title">
      <h2 id="questions-title">Questions à l’atelier</h2>
      <p className="helper">
        Ce que l’atelier doit confirmer avant la commande, avec l’hypothèse prise par le projet. Rien n’est envoyé.
      </p>
      <div className="supplier-questions-actions">
        <button type="button" disabled={busy || unsaved} onClick={() => void prepare()}>
          <ActionIcon name="create" />
          {sheet ? 'Actualiser les questions' : 'Préparer les questions'}
        </button>
        {sheet && (
          <>
            <button type="button" disabled={busy} onClick={() => void copyMessage()}>
              <ActionIcon name="copy" />
              Copier le message
            </button>
            <button type="button" disabled={busy} onClick={onWorkshop}>
              <ActionIcon name="tools" />
              Saisir une réponse
            </button>
          </>
        )}
      </div>
      {unsaved && <p role="status">Enregistrez vos saisies avant de préparer les questions.</p>}
      {issue && <p role="alert">{issue}</p>}
      <LiveNotice>{notice}</LiveNotice>
      {sheet && (
        <>
          <p>
            <strong>
              {open === 0
                ? 'Toutes les règles sont confirmées'
                : `${open} point${open > 1 ? 's' : ''} à faire confirmer`}
            </strong>{' '}
            pour {sheet.scope_text}. {sheet.counts.confirmed} confirmé{sheet.counts.confirmed > 1 ? 's' : ''}
            {sheet.counts.reconfirm > 0 && `, ${sheet.counts.reconfirm} à reconfirmer`}, {sheet.counts.assumed} en
            hypothèse, {sheet.counts.missing + sheet.counts.published} sans hypothèse. État du {day(sheet.prepared)}.
          </p>
          {sheet.groups.map((group) => (
            <details key={group.id}>
              <summary>
                {group.label}{' '}
                <span className="helper">
                  {group.rows.filter((r) => r.status === 'confirmed').length}/{group.rows.length} confirmés
                </span>
              </summary>
              <ul>
                {group.rows.map((row) => (
                  <li key={row.key} data-question={row.key} data-status={row.status}>
                    <p>
                      <strong>{row.label}</strong>{' '}
                      <span className={'badge ' + (TONES[row.status] ?? 'neutral')}>{row.status_label}</span>
                    </p>
                    <p>{row.question}</p>
                    {row.values.map((value) => (
                      <div key={value.status + value.text} className="supplier-questions-value">
                        <p>
                          {value.status_label} : {value.text}
                        </p>
                        <p className="helper">
                          Pour {value.scope}. Source : {value.source}
                          {value.date ? `, ${day(value.date)}` : ', date non renseignée'}.
                          {value.confirmed_by && ` Confirmé par ${value.confirmed_by}.`}
                          {value.reason && ` ${value.reason}`}
                        </p>
                      </div>
                    ))}
                  </li>
                ))}
              </ul>
            </details>
          ))}
          <details>
            <summary>Message à copier</summary>
            <pre>{sheet.text}</pre>
          </details>
        </>
      )}
    </section>
  );
}
