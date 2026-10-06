import { useEffect, useRef, useState } from 'react';
import { ActionIcon } from './ActionIcon';
import { methodLabels, studyFields, studyNumbers, type BendingStudy } from './bendingStudy';
import {
  readStudyTransfer,
  serializeStudyTransfer,
  studyTransferConflicts,
  studyTransferLimit,
  type StudyTransfer,
} from './bendingStudyTransfer';
import type { ViewData } from './plateGeometry';

const errorText = (error: unknown) => (error instanceof Error ? error.message : 'fichier illisible');
export default function BendingStudyTransfer({
  data,
  study,
  onChange,
}: {
  data: ViewData;
  study: BendingStudy;
  onChange: (study: BendingStudy) => void;
}) {
  const [pending, setPending] = useState<{ transfer: StudyTransfer; base: BendingStudy; context: string } | null>(null),
    [reading, setReading] = useState(false),
    [message, setMessage] = useState('');
  const fileInput = useRef<HTMLInputElement>(null),
    request = useRef(0),
    alive = useRef(true);
  const context = JSON.stringify([data.revision_id, data.panel, data.width_mm, data.height_mm, data.thickness_mm]);
  const latest = useRef({ study, context, onChange });
  latest.current = { study, context, onChange };
  const previous = useRef({ study, context });
  const importing = useRef(false);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      request.current++;
    };
  }, []);
  useEffect(() => {
    if (previous.current.study !== study || previous.current.context !== context) {
      previous.current = { study, context };
      request.current++;
      setReading(false);
      setPending(null);
      if (importing.current) {
        importing.current = false;
        setMessage('Dossier importé. La portée des limites atelier est à reconfirmer.');
      } else
        setMessage(
          pending || reading
            ? 'Le dossier courant a changé ; choisissez à nouveau le fichier pour préparer un remplacement.'
            : '',
        );
    }
  }, [study, context]);
  function cancel() {
    request.current++;
    setReading(false);
    setPending(null);
    setMessage('Import annulé. Le dossier courant est conservé.');
  }
  async function readFile(file: File | undefined) {
    if (!file) return;
    const token = ++request.current,
      base = study,
      baseContext = context;
    setPending(null);
    if (fileInput.current) fileInput.current.value = '';
    if (file.size > studyTransferLimit) {
      setReading(false);
      setMessage('Import refusé : fichier de plus de 100 000 octets. Le dossier courant est conservé.');
      return;
    }
    setReading(true);
    setMessage('Lecture du dossier…');
    const current = () =>
      alive.current &&
      token === request.current &&
      latest.current.study === base &&
      latest.current.context === baseContext;
    try {
      const transfer = readStudyTransfer(await file.text());
      if (current()) {
        setPending({ transfer, base, context: baseContext });
        setMessage('Fichier lu. Vérifiez les différences avant de remplacer le dossier courant.');
      }
    } catch (error) {
      if (current()) setMessage(`Import refusé : ${errorText(error)} Le dossier courant est conservé.`);
    } finally {
      if (current()) setReading(false);
    }
  }
  function download() {
    try {
      const text = serializeStudyTransfer(study, data),
        url = URL.createObjectURL(new Blob([text], { type: 'application/json;charset=utf-8' })),
        a = document.createElement('a');
      a.href = url;
      a.download = `dossier-pliage-panneau-${data.panel}.json`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 0);
      setMessage(
        'Dossier exporté avec ses dimensions et sa courbe éventuelle. La portée des limites devra être reconfirmée à l’import.',
      );
    } catch (error) {
      setMessage(`Export refusé : ${errorText(error)}`);
    }
  }
  const ready = pending?.base === study && pending.context === context ? pending.transfer : null;
  const conflicts = ready ? studyTransferConflicts(ready, data) : [];
  function apply() {
    if (!ready || conflicts.length) return;
    request.current++;
    setPending(null);
    setReading(false);
    setMessage('');
    importing.current = true;
    latest.current.onChange({ ...ready.study, limitsApplicable: false });
  }
  const rows = ready
    ? [
        ...Object.entries(studyFields).map(([key, label]) => ({
          label,
          before: study[key as keyof typeof studyFields] || 'Non renseigné',
          after: ready.study[key as keyof typeof studyFields] || 'Non renseigné',
        })),
        ...Object.entries(studyNumbers).map(([key, label]) => ({
          label,
          before:
            study[key as keyof typeof studyNumbers] === null
              ? 'Non renseigné'
              : `${study[key as keyof typeof studyNumbers]} mm`,
          after:
            ready.study[key as keyof typeof studyNumbers] === null
              ? 'Non renseigné'
              : `${ready.study[key as keyof typeof studyNumbers]} mm`,
        })),
        {
          label: 'Sens de laminage',
          before: study.rolling === 'unknown' ? 'Inconnu' : study.rolling,
          after: ready.study.rolling === 'unknown' ? 'Inconnu' : ready.study.rolling,
        },
        { label: 'Procédé de pliage', before: methodLabels[study.method], after: methodLabels[ready.study.method] },
        { label: 'Courbe matière', before: curveLabel(study), after: curveLabel(ready.study) },
      ]
    : [];
  return (
    <section className="study-transfer" aria-labelledby="study-transfer-title">
      <h3 id="study-transfer-title">Sauvegarder ou reprendre le dossier</h3>
      <p>
        Le JSON conserve les références matière et outillage, les dimensions et la courbe jointe. Les réglages du pli et
        les résultats du banc ne sont pas inclus. L’import remplace tout le dossier après votre choix explicite.
      </p>
      <div className="bend-actions">
        <button type="button" onClick={download}>
          <ActionIcon name="download" />
          Exporter le dossier JSON
        </button>
        <button type="button" onClick={() => fileInput.current?.click()}>
          <ActionIcon name="import" />
          Choisir un dossier JSON
        </button>
        {reading && (
          <button type="button" onClick={cancel}>
            Annuler la lecture
          </button>
        )}
      </div>
      <input
        hidden
        ref={fileInput}
        type="file"
        accept=".json,application/json"
        aria-label="Fichier dossier de pliage JSON"
        onChange={(e) => void readFile(e.target.files?.[0])}
      />
      <p>100 000 octets maximum. La largeur, la hauteur et l’épaisseur doivent correspondre au panneau courant.</p>
      <p className="study-transfer-status" role="status">
        {message}
      </p>
      {ready && (
        <div className="study-transfer-preview">
          <h4>
            Dossier à importer · {ready.stock.width_mm} × {ready.stock.height_mm} × {ready.stock.thickness_mm} mm
          </h4>
          <p>
            Nuance : {ready.study.grade || 'non renseignée'} · {curveLabel(ready.study)}
          </p>
          {conflicts.length > 0 && (
            <div className="bend-errors" role="alert">
              <strong>Dimensions incompatibles : remplacement indisponible.</strong>
              <ul>
                {conflicts.map((x) => (
                  <li key={x}>{x}</li>
                ))}
              </ul>
            </div>
          )}
          <details>
            <summary>Comparer les valeurs avant remplacement</summary>
            <div className="curve-table">
              <table>
                <caption>
                  Le dossier importé remplacera toutes les valeurs, y compris les champs vides et la courbe.
                </caption>
                <thead>
                  <tr>
                    <th>Information</th>
                    <th>Dossier courant</th>
                    <th>Dossier importé</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={row.label}>
                      <th scope="row">{row.label}</th>
                      <td>{row.before}</td>
                      <td>{row.after}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
          <p>
            La portée des limites atelier sera décochée. Source, représentativité et qualification du pliage restent à
            vérifier.
          </p>
          <div className="bend-actions">
            <button type="button" disabled={conflicts.length > 0} onClick={apply}>
              <ActionIcon name="import" />
              Remplacer le dossier courant
            </button>
            <button type="button" onClick={cancel}>
              Annuler l’import
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
function curveLabel(study: BendingStudy) {
  const c = study.materialCurve;
  return c
    ? `${c.provenance === 'synthetic' ? 'Courbe synthétique' : 'Source externe déclarée'} · ${c.points.length} points · ${c.source}`
    : 'Aucune courbe jointe';
}
