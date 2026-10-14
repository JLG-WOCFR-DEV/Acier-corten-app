import { downloadText, readLocalText } from './services/browserFiles';
import { errorMessage } from './actionableError';
import { ActionIcon } from './ActionIcon';
import SectionBendingBench from './SectionBendingBench';
import { useEffect, useRef, useState } from 'react';
import {
  assessMaterialCurve,
  curveFileLimit,
  readMaterialCurve,
  serializeMaterialCurve,
  stressAt,
  syntheticMaterialCurve,
  type MaterialCurve,
} from './materialCurve';
const fmt = (value: number) =>
  new Intl.NumberFormat('fr-FR', {
    maximumSignificantDigits: 5,
    notation: value !== 0 && (Math.abs(value) < 0.0001 || Math.abs(value) >= 1e6) ? 'scientific' : 'standard',
  }).format(value);
async function saveCurve(curve: MaterialCurve) {
  await downloadText(
    serializeMaterialCurve(curve),
    curve.provenance === 'synthetic' ? 'courbe-synthetique-recette.json' : 'courbe-matiere-declaree.json',
  );
}
export default function MaterialCurveForm({
  curve,
  grade,
  deliveryState,
  thicknessMm,
  repeat,
  panelThicknessMm,
  onChange,
  onIdentity,
}: {
  curve: MaterialCurve | null;
  grade: string;
  deliveryState: string;
  thicknessMm: number;
  repeat: boolean;
  panelThicknessMm: number;
  onChange: (curve: MaterialCurve | null) => void;
  onIdentity: () => void;
}) {
  const [input, setInput] = useState(''),
    [message, setMessage] = useState(''),
    [fraction, setFraction] = useState(0),
    [reading, setReading] = useState(false);
  const change = useRef(onChange);
  change.current = onChange;
  const request = useRef(0),
    alive = useRef(true),
    fileInput = useRef<HTMLInputElement>(null);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      request.current++;
    };
  }, []);
  useEffect(() => {
    setFraction(0);
  }, [curve]);
  const cancelRead = () => {
    request.current++;
    setReading(false);
  };
  function attach(text: string) {
    try {
      const parsed = readMaterialCurve(text);
      change.current(parsed);
      setInput('');
      setMessage('Courbe importée ; source et représentativité restent à vérifier.');
    } catch (e) {
      setMessage(
        `Import refusé : ${(e instanceof Error ? e.message : 'fichier illisible').replace(/\.$/, '')}. La courbe précédente est conservée.`,
      );
    }
  }
  async function readFile(file: File | undefined) {
    const token = ++request.current;
    if (fileInput.current) fileInput.current.value = '';
    if (!file) {
      setReading(false);
      return;
    }
    if (file.size > curveFileLimit) {
      setReading(false);
      setMessage('Import refusé : fichier de plus de 100 000 octets. La courbe précédente est conservée.');
      return;
    }
    setReading(true);
    setMessage('Lecture du fichier…');
    try {
      const text = await readLocalText(file);
      if (alive.current && token === request.current) attach(text);
    } catch {
      if (alive.current && token === request.current)
        setMessage('Lecture impossible. La courbe précédente est conservée.');
    } finally {
      if (alive.current && token === request.current) {
        setReading(false);
        if (fileInput.current) fileInput.current.value = '';
      }
    }
  }
  const assessment = curve ? assessMaterialCurve(curve, { grade, deliveryState, thicknessMm }, repeat) : null;
  const maxStrain = curve?.points.at(-1)?.[0] ?? 1,
    maxStress = curve?.points.at(-1)?.[1] ?? 1,
    strain = fraction * maxStrain,
    stress = curve ? stressAt(curve, strain) : 0;
  const x = (value: number) => 112 + (value / maxStrain) * 392,
    y = (value: number) => 204 - (value / maxStress) * 160;
  return (
    <section className="material-curve" aria-labelledby="material-curve-title">
      <h3 id="material-curve-title">Courbe matière monotone</h3>
      <p>
        Importez un JSON avec source, nuance, état de livraison, E, ν et domaine d’épaisseur. Les points associent
        déformation plastique équivalente logarithmique (sans unité) et contrainte vraie (MPa). Les courbes
        conventionnelles, en pourcentage ou en déformation totale ne sont pas converties.
      </p>
      <div className="bend-actions">
        <button
          type="button"
          onClick={() => void saveCurve(syntheticMaterialCurve()).catch((error) => setMessage(errorMessage(error)))}
        >
          <ActionIcon name="download" />
          Télécharger le modèle JSON fictif
        </button>
        <button
          type="button"
          onClick={() => {
            cancelRead();
            onChange(syntheticMaterialCurve());
            setMessage(
              'Exemple synthétique chargé pour tester l’interface. Aucune donnée réelle du panneau n’a été modifiée.',
            );
          }}
        >
          Explorer une courbe fictive
        </button>
      </div>
      <div className="bend-actions curve-file-actions">
        <button type="button" onClick={() => fileInput.current?.click()}>
          <ActionIcon name="import" />
          Choisir un fichier JSON
        </button>
        <span>100 000 octets et 512 points maximum</span>
      </div>
      <input
        hidden
        ref={fileInput}
        aria-label="Fichier courbe JSON"
        type="file"
        accept=".json,application/json"
        onChange={(e) => void readFile(e.target.files?.[0])}
      />
      <details className="curve-paste">
        <summary>Ou coller le JSON d’une courbe</summary>
        <label>
          JSON de la courbe
          <textarea
            aria-label="JSON de la courbe"
            maxLength={curveFileLimit}
            value={input}
            spellCheck={false}
            onChange={(e) => {
              cancelRead();
              setInput(e.target.value);
              setMessage('');
            }}
          />
        </label>
        <button
          type="button"
          disabled={!input.trim() || reading}
          onClick={() => {
            cancelRead();
            attach(input);
          }}
        >
          <ActionIcon name="import" />
          Importer le JSON
        </button>
      </details>
      <p role="status" className="curve-import-status">
        {message}
      </p>
      {curve && assessment ? (
        <>
          <p className="curve-origin">
            <strong>
              {curve.provenance === 'synthetic'
                ? 'SYNTHÉTIQUE — recette logicielle'
                : 'SOURCE EXTERNE DÉCLARÉE — non vérifiée'}
            </strong>
            <br />
            {curve.grade} · {curve.delivery_state}
            <br />
            Source : {curve.source}
          </p>
          <p>
            {curve.points.length} points · E {fmt(curve.E_MPa)} MPa · ν {fmt(curve.poisson)} · épaisseur déclarée{' '}
            {fmt(curve.thickness_range_mm[0])}–{fmt(curve.thickness_range_mm[1])} mm. Température :{' '}
            {curve.temperature_C === null ? 'inconnue' : `${fmt(curve.temperature_C)} °C`} · orientation d’essai :{' '}
            {curve.test_orientation === 'unknown'
              ? 'inconnue'
              : curve.test_orientation === 'longitudinal'
                ? 'longitudinale'
                : 'transversale'}
            .
          </p>
          {assessment.errors.length > 0 && (
            <ul className="bend-errors" role="alert">
              {assessment.errors.map((e) => (
                <li key={e}>{e}</li>
              ))}
            </ul>
          )}
          {assessment.missing.length > 0 && (
            <ul className="bend-warnings">
              {assessment.missing.map((e) => (
                <li key={e}>À recueillir : {e}</li>
              ))}
            </ul>
          )}
          <svg
            className="curve-chart"
            viewBox="0 0 560 260"
            role="img"
            aria-label={`Courbe d’écrouissage monotone ${curve.provenance === 'synthetic' ? 'synthétique' : 'déclarée'}. Abscisse : déformation plastique sans unité. Ordonnée : contrainte vraie en MPa.`}
          >
            {[0, 0.25, 0.5, 0.75, 1].map((f) => (
              <g key={f}>
                <line className="curve-grid" x1="112" x2="504" y1={y(f * maxStress)} y2={y(f * maxStress)} />
                <text x="104" y={y(f * maxStress) + 4} textAnchor="end">
                  {fmt(f * maxStress)}
                </text>
                <text x={x(f * maxStrain)} y="223" textAnchor="middle">
                  {fmt(f * maxStrain)}
                </text>
              </g>
            ))}
            <line className="curve-axis" x1="112" y1="44" x2="112" y2="204" />
            <line className="curve-axis" x1="112" y1="204" x2="504" y2="204" />
            <text x="112" y="24">
              Contrainte vraie (MPa)
            </text>
            <text x="284" y="246" textAnchor="middle">
              Déformation plastique équivalente (sans unité)
            </text>
            <polyline className="curve-line" points={curve.points.map(([e, s]) => `${x(e)},${y(s)}`).join(' ')} />
            <circle className="curve-selected" cx={x(strain)} cy={y(stress)} r="4" />
          </svg>
          <label>
            Explorer la courbe importée
            <input
              aria-label="Explorer la courbe importée"
              type="range"
              min="0"
              max="1"
              step="0.001"
              value={fraction}
              onChange={(e) => setFraction(Number(e.target.value))}
            />
          </label>
          <p className="curve-sample" aria-live="polite">
            Déformation plastique {fmt(strain)} → contrainte vraie interpolée {fmt(stress)} MPa. Aucune extrapolation
            hors des points importés.
          </p>
          <details className="curve-points-table">
            <summary>Voir les points numériques</summary>
            <div className="curve-table">
              <table>
                <caption>Points importés ; données de la courbe matière</caption>
                <thead>
                  <tr>
                    <th>Déformation plastique (1)</th>
                    <th>Contrainte vraie (MPa)</th>
                  </tr>
                </thead>
                <tbody>
                  {curve.points.map(([e, s], i) => (
                    <tr key={i}>
                      <td>{fmt(e)}</td>
                      <td>{fmt(s)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
          <SectionBendingBench curve={curve} panelThicknessMm={panelThicknessMm} repeat={repeat} />
          <ul className="bend-study-notes">
            {assessment.notes.map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
          <div className="bend-actions">
            <button
              type="button"
              onClick={() => {
                cancelRead();
                onIdentity();
                setMessage(
                  'Nuance, état et source reportés dans le dossier préparatoire. La matière du projet reste inchangée.',
                );
              }}
            >
              Reporter nuance, état et source
            </button>
            <button
              type="button"
              onClick={() => void saveCurve(curve).catch((error) => setMessage(errorMessage(error)))}
            >
              <ActionIcon name="download" />
              Exporter la courbe JSON
            </button>
            <button
              type="button"
              onClick={() => {
                cancelRead();
                onChange(null);
                setMessage('Courbe retirée du dossier.');
              }}
            >
              <ActionIcon name="remove" />
              Retirer la courbe
            </button>
          </div>
        </>
      ) : (
        <p>
          Aucune courbe numérique jointe. Une référence documentaire seule ne fournit pas les paramètres mécaniques.
        </p>
      )}
      <p>
        La courbe alimente uniquement le banc de section indépendant. Elle n’est pas appliquée aux calculs du panneau.
        Retour élastique atelier, effort de presse, repliage et fissuration : non évalués.
      </p>
    </section>
  );
}
