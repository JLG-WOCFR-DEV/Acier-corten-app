import { useRef, useState } from 'react';
import { ActionIcon } from './ActionIcon';
import { LiveNotice } from './LiveNotice';
import type { Data } from './workbench/types';
import type { ThresholdOriginsData, ThresholdRow } from './services/contracts/thresholdOrigins';
import { dayText, originState, takeBackRule } from './thresholdOriginsModel';
import './thresholdOrigins.css';

/** Which source gives each threshold in force, and the way back to a rule the workshop had confirmed. */
export default function ThresholdOrigins({
  path,
  state,
  disabled,
  perform,
}: {
  path: string;
  /** Changes with the project: a list read before is not shown for it. */
  state: string;
  disabled: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
}) {
  const [report, setReport] = useState<ThresholdOriginsData | null>(null),
    [read, setRead] = useState(''),
    [notice, setNotice] = useState(''),
    [issue, setIssue] = useState('');
  const latest = useRef(state),
    summary = useRef<HTMLElement>(null);
  latest.current = state;
  const shown = report && read === state ? report : null;

  async function load() {
    setIssue('');
    const answer = await perform({ operation: 'threshold_origins', path });
    if (answer) {
      setReport(answer as ThresholdOriginsData);
      setRead(latest.current);
    } else setIssue('Lecture interrompue. Réessayez.');
  }
  async function takeBack(rule: string, history: string, done: string) {
    if (!shown) return;
    setNotice('');
    setIssue('');
    const outcome = await takeBackRule(perform, { path, expected: shown.etag, rule, history });
    if (outcome === 'unchanged') return setIssue('Rien n’a changé. Relisez la liste, puis réessayez.');
    summary.current?.focus();
    // A failed analysis keeps its own message: reading the list again would clear it.
    if (outcome === 'to_analyse') return setIssue('Le profil est enregistré, mais l’analyse reste à refaire.');
    await load();
    setNotice(done);
  }
  return (
    <details
      className="threshold-origins"
      onToggle={(e) => {
        if (e.currentTarget.open && !shown && !disabled) void load();
      }}
    >
      <summary ref={summary}>Origine des seuils</summary>
      <LiveNotice>{notice}</LiveNotice>
      {issue && <p role="alert">{issue}</p>}
      {!shown && (
        <button type="button" className="full" disabled={disabled} onClick={() => void load()}>
          <ActionIcon name="search" /> Lire l’origine des seuils
        </button>
      )}
      {shown && <ThresholdList report={shown} disabled={disabled} onTakeBack={(...rule) => void takeBack(...rule)} />}
    </details>
  );
}

const line = (row: ThresholdRow) => {
  const { label, tone } = originState(row);
  const source = [row.reference, row.date && dayText(row.date)].filter(Boolean).join(', ');
  return (
    <li key={row.key} data-threshold={row.key} data-origin={row.origin}>
      <span>{row.label}</span> <strong>{row.value}</strong>
      <span className={'badge ' + tone}>{label}</span>
      {source && <p className="helper">{source}</p>}
      {row.note && <p className="helper">{row.note}</p>}
    </li>
  );
};

/** The replaced rules first, then each threshold with its source. */
export function ThresholdList({
  report,
  disabled,
  onTakeBack,
}: {
  report: ThresholdOriginsData;
  disabled: boolean;
  onTakeBack: (rule: string, history: string, done: string) => void;
}) {
  return (
    <>
      {report.to_analyse && <p className="helper">Un seuil a changé depuis l’analyse. Relancez-la pour l’appliquer.</p>}
      {report.conflict && (
        <p className="helper">
          Le brief et le profil atelier ne nomment pas le même atelier ou le même procédé. Une règle du profil ne
          s’applique que si elle est plus stricte.
        </p>
      )}
      {report.undo && (
        <section className="threshold-change" aria-label="Dernier retour">
          <p>
            <strong>{report.undo.label}</strong> : {report.undo.current}, règle de l’atelier rétablie.
          </p>
          <button
            type="button"
            className="full"
            disabled={disabled}
            onClick={() => onTakeBack(report.undo!.key, report.undo!.history, 'Retour annulé. L’analyse est refaite.')}
          >
            <ActionIcon name="undo" /> Annuler ce retour
          </button>
        </section>
      )}
      {report.replaced.map((rule) => (
        <section className="threshold-change" key={rule.key} aria-label={`Règle remplacée : ${rule.label}`}>
          <p>
            <strong>{rule.label}</strong> : {rule.current || 'non renseigné'}. L’atelier avait confirmé {rule.confirmed}{' '}
            ({rule.reference}, {dayText(rule.date)}, {rule.confirmed_by}).
          </p>
          {rule.note && <p className="helper">{rule.note}</p>}
          <button
            type="button"
            className="full"
            disabled={disabled}
            onClick={() => onTakeBack(rule.key, rule.history, 'Règle de l’atelier rétablie. L’analyse est refaite.')}
          >
            <ActionIcon name="reset" /> Revenir à la règle de l’atelier
          </button>
        </section>
      ))}
      <ul>{report.rows.map(line)}</ul>
      {report.unread_history > 0 && (
        <p className="helper">
          {report.unread_history === 1
            ? 'Une ancienne version du profil est illisible ou modifiée : elle n’est pas utilisée.'
            : `${report.unread_history} anciennes versions du profil sont illisibles ou modifiées : elles ne sont pas utilisées.`}
        </p>
      )}
    </>
  );
}
