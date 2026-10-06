import MaterialCurveForm from './MaterialCurveForm';
import BendingStudyTransfer from './BendingStudyTransfer';
import { useState } from 'react';
import type { ViewData } from './plateGeometry';
import type { BendSpec } from './workshopBending';
import { assessBendingStudy, methodLabels, studyFields, studyNumbers, type BendingStudy } from './bendingStudy';
export default function BendingStudyForm({
  data,
  spec,
  repeat,
  study,
  onChange,
  storageMessage,
}: {
  data: ViewData;
  spec: BendSpec;
  repeat: boolean;
  study: BendingStudy;
  onChange: (study: BendingStudy) => void;
  storageMessage: string;
}) {
  const [curveSession, setCurveSession] = useState(0);
  const assessment = assessBendingStudy(data, spec, repeat, study);
  const errors = assessment.errors.filter((x) => !assessment.curveAssessment?.errors.includes(x)),
    missing = assessment.missing.filter((x) => !assessment.curveAssessment?.missing.includes(x)),
    notes = assessment.notes.filter((x) => !assessment.curveAssessment?.notes.includes(x));
  const text = (key: keyof typeof studyFields) => (
    <label key={key}>
      {studyFields[key]}
      <input
        type="text"
        aria-label={studyFields[key]}
        maxLength={2000}
        value={study[key]}
        onChange={(e) => onChange({ ...study, [key]: e.target.value })}
      />
    </label>
  );
  const number = (key: keyof typeof studyNumbers) => (
    <label key={key}>
      {studyNumbers[key]} (mm)
      <input
        type="number"
        step="any"
        min={key === 'punchRadiusMm' ? 0 : 0.001}
        aria-label={studyNumbers[key]}
        value={study[key] === null || !Number.isFinite(study[key]) ? '' : study[key]}
        onChange={(e) => onChange({ ...study, [key]: e.target.value === '' ? null : e.target.valueAsNumber })}
      />
    </label>
  );
  return (
    <details className="bend-study">
      <summary>
        Dossier matière et outillage ·{' '}
        {assessment.status === 'documented'
          ? 'renseigné, à vérifier'
          : assessment.status === 'inconsistent'
            ? 'incohérences à corriger'
            : `${assessment.missing.length} information${assessment.missing.length > 1 ? 's' : ''} à recueillir`}
      </summary>
      <p>
        Renseignez des références de documents ou d’essais correspondant à la tôle réelle. Aucun paramètre matière n’est
        déduit de la finition 3D. Les références saisies ne sont pas vérifiées par l’app.
      </p>
      <BendingStudyTransfer
        data={data}
        study={study}
        onChange={(incoming) => {
          setCurveSession((s) => s + 1);
          onChange(incoming);
        }}
      />
      <div className="bend-study-grid">
        <fieldset>
          <legend>Matière</legend>
          {(['grade', 'deliveryState', 'certificate', 'edges', 'curveSource'] as const).map(text)}
          <label>
            Sens de laminage
            <select
              aria-label="Sens de laminage"
              value={study.rolling}
              onChange={(e) => onChange({ ...study, rolling: e.target.value as BendingStudy['rolling'] })}
            >
              <option value="unknown">Inconnu</option>
              <option value="X">Parallèle à X du dessin à plat</option>
              <option value="Y">Parallèle à Y du dessin à plat</option>
            </select>
          </label>
          {repeat && (
            <>
              {text('cyclicSource')}
              {text('damageSource')}
            </>
          )}
        </fieldset>
        <fieldset>
          <legend>Outillage et limites atelier</legend>
          <label>
            Procédé de pliage
            <select
              aria-label="Procédé de pliage"
              value={study.method}
              onChange={(e) => onChange({ ...study, method: e.target.value as BendingStudy['method'] })}
            >
              {Object.entries(methodLabels).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          {number('dieOpeningMm')}
          {number('punchRadiusMm')}
          {text('toolSource')}
          {number('minRadiusMm')}
          {number('minFlangeMm')}
          {text('limitSource')}
          <label className="bend-check">
            <input
              type="checkbox"
              checked={study.limitsApplicable}
              onChange={(e) => onChange({ ...study, limitsApplicable: e.target.checked })}
            />
            La source couvre cette nuance, épaisseur, orientation, angle, procédé et séquence.
          </label>
          <p>
            Les minima sont facultatifs. Reconfirmez leur portée après un changement de cas ou une réouverture. Le rayon
            du poinçon et le rayon intérieur cible sont deux valeurs distinctes. Une distance axe/bord ne décrit pas
            l’aile utile d’un panneau ajouré.
          </p>
        </fieldset>
      </div>
      <MaterialCurveForm
        key={curveSession}
        curve={study.materialCurve}
        grade={study.grade}
        deliveryState={study.deliveryState}
        thicknessMm={data.thickness_mm}
        panelThicknessMm={data.thickness_mm}
        repeat={repeat}
        onChange={(curve) => onChange({ ...study, materialCurve: curve })}
        onIdentity={() => {
          const c = study.materialCurve;
          if (c) onChange({ ...study, grade: c.grade, deliveryState: c.delivery_state, curveSource: c.source });
        }}
      />
      {errors.length > 0 && (
        <ul className="bend-errors" role="alert">
          {errors.map((x) => (
            <li key={x}>{x}</li>
          ))}
        </ul>
      )}
      {missing.length > 0 && (
        <div className="bend-study-missing">
          <strong>À recueillir pour préparer l’étude</strong>
          <ul>
            {missing.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        </div>
      )}
      <ul className="bend-study-notes">
        {notes.map((x) => (
          <li key={x}>{x}</li>
        ))}
      </ul>
      <p role="status">{storageMessage}</p>
      <p>
        Qualification du pliage : non évaluée. Un dossier renseigné ne calcule ni effort, ni retour élastique, ni risque
        de fissure.
      </p>
    </details>
  );
}
