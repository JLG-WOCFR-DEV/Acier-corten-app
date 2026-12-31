import './deflectionPanel.css';
import { useMemo, useState } from 'react';
import { formatProbe, probeMesh } from '../inspection';
import type { ViewData } from '../plateGeometry';
import {
  connectedDirection,
  displacementPeaks,
  examinationScale,
  invisibleAtTrueScale,
  runAt,
  runLength,
  section,
  staysInPlane,
  type Direction,
  type DisplacementPeak,
  type SectionRun,
} from '../deflectionSection';

const fmt = (value: number) => new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 4 }).format(value);
const WIDTH = 640;
const HEIGHT = 120;

/** The sheet seen on edge: straight at rest, dashed; moved by `scale` times the calculated value. */
function SectionDrawing({ runs, length, scale }: { runs: SectionRun[]; length: number; scale: number }) {
  const ratio = (WIDTH - 20) / length;
  const x = (at: number) => 10 + at * ratio;
  // Same ratio on both axes, so ×1 is the true shape; a move larger than the frame is cut by it.
  const y = (uz: number) => HEIGHT / 2 - uz * scale * ratio;
  const path = (run: SectionRun, moved: boolean) =>
    run.map((p, i) => `${i ? 'L' : 'M'}${x(p.at).toFixed(2)} ${(moved ? y(p.uz) : HEIGHT / 2).toFixed(2)}`).join('');
  return (
    <svg className="section-drawing" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} aria-hidden="true" focusable="false">
      {runs.map((run) => (
        <g key={run[0].at}>
          <path className="section-rest" d={path(run, false)} />
          <path className="section-moved" d={path(run, true)} />
        </g>
      ))}
    </svg>
  );
}

export default function DeflectionPanel({
  data,
  scale,
  setScale,
  reference,
  setReference,
  onProbe,
  disabled,
  steered,
}: {
  data: ViewData;
  scale: number;
  setScale: (value: number) => void;
  reference: boolean;
  setReference: (value: boolean) => void;
  onProbe: (reading: string) => void;
  disabled: boolean;
  /** The page drives the amplification of several views: no second set of buttons here. */
  steered: boolean;
}) {
  const peaks = useMemo(() => displacementPeaks(data), [data]);
  const suggested = useMemo(
    () => (peaks ? connectedDirection(data, peaks.normal.position_mm) : 'x'),
    [data, peaks],
  ) as Direction;
  const [asked, setAsked] = useState<{ direction?: Direction; place?: number }>({});
  const direction = asked.direction ?? suggested;
  const across = direction === 'x' ? 1 : 0;
  const limit = direction === 'x' ? data.height_mm : data.width_mm;
  const length = direction === 'x' ? data.width_mm : data.height_mm;
  const peakPlace = peaks?.normal.position_mm[across] ?? 0;
  const place = asked.place ?? peakPlace;
  const valid = Number.isFinite(place) && place >= 0 && place <= limit;
  const runs = useMemo(
    () => (peaks && valid ? section(data, direction, place) : []),
    [data, direction, place, peaks, valid],
  );
  if (!peaks)
    return (
      <p className="deflection-panel" role="note">
        Modèle seul : ce calcul ne contient pas de déplacement exploitable à chaque nœud. Aucune déformée n’est
        dessinée.
      </p>
    );
  const { total, normal } = peaks;
  const inPlane = staysInPlane(peaks);
  const size = Math.max(data.width_mm, data.height_mm);
  const examined = examinationScale(data);
  const show = (value: number) => {
    setScale(value);
    if (value > 0) setReference(true);
  };
  const probe = (peak: DisplacementPeak) =>
    onProbe(formatProbe(probeMesh(data, [peak.position_mm[0], peak.position_mm[1]])));
  const largest = runs.reduce((most, run) => Math.max(most, ...run.map((p) => Math.abs(p.uz))), 0);
  const held = place === peakPlace ? runAt(runs, normal.position_mm[1 - across]) : undefined;
  const row = (label: string, value: string, peak: DisplacementPeak) => (
    <>
      <dt>{label}</dt>
      <dd>
        <strong>{value}</strong> à X {fmt(peak.position_mm[0])}, Y {fmt(peak.position_mm[1])} mm{' '}
        <button type="button" disabled={disabled} onClick={() => probe(peak)}>
          Sonder ce point
        </button>
      </dd>
    </>
  );
  return (
    <section className="deflection-panel" aria-label="Déformée calculée" data-deflection={scale}>
      {!steered && (
        <div className="deflection-scales" role="group" aria-label="Déformée affichée">
          <button type="button" disabled={disabled} aria-pressed={scale === 0} onClick={() => show(0)}>
            Au repos
          </button>
          <button type="button" disabled={disabled} aria-pressed={scale === 1} onClick={() => show(1)}>
            Déformée réelle ×1
          </button>
          <button
            type="button"
            disabled={disabled || !data.max_displacement_mm}
            aria-pressed={scale > 1}
            onClick={() => show(examined)}
          >
            Amplifier pour examiner{examined > 1 ? ` ×${fmt(examined)}` : ''}
          </button>
          <label>
            <input
              type="checkbox"
              disabled={disabled}
              checked={reference}
              onChange={(event) => setReference(event.target.checked)}
            />{' '}
            Contour au repos
          </label>
        </div>
      )}
      <dl>
        {row('Déplacement total maximal', `${fmt(total.total_mm)} mm`, total)}
        {inPlane ? (
          <>
            <dt>Dont flèche, perpendiculaire à la tôle</dt>
            <dd>
              <strong>Aucune</strong> : tout le déplacement reste dans le plan de la tôle.
            </dd>
          </>
        ) : (
          row('Dont flèche, perpendiculaire à la tôle', `${fmt(normal.displacement_mm[2])} mm`, normal)
        )}
      </dl>
      {total.total_mm === 0 ? (
        <p>Aucun déplacement calculé : la déformée se confond avec la tôle au repos.</p>
      ) : (
        scale === 1 &&
        invisibleAtTrueScale(total.total_mm, size) && (
          <p role="note">
            À l’échelle réelle, {fmt(total.total_mm)} mm sur {fmt(size)} mm font moins d’un pixel : la tôle paraît
            droite, le déplacement existe quand même. « Amplifier pour examiner » le rend visible sans changer les
            chiffres.
          </p>
        )
      )}
      {inPlane ? (
        total.total_mm > 0 && (
          <p>
            Pas de coupe à dessiner : vue par la tranche, la tôle reste droite dans ce calcul. Le déplacement se lit de
            face, amplifié. Un flambement éventuel relève de l’étude de stabilité.
          </p>
        )
      ) : (
        <>
          <div className="section-controls">
            <label>
              Coupe dans le sens{' '}
              <select
                value={direction}
                onChange={(event) => setAsked({ direction: event.target.value as Direction })}
                aria-label="Sens de la coupe de la déformée"
              >
                <option value="x">de la largeur (X)</option>
                <option value="y">de la hauteur (Y)</option>
              </select>
            </label>
            <label>
              à {direction === 'x' ? 'Y' : 'X'} ={' '}
              <input
                type="number"
                step="any"
                min={0}
                max={limit}
                value={Number.isFinite(place) ? Math.round(place * 100) / 100 : ''}
                onChange={(event) => setAsked({ direction, place: event.target.valueAsNumber })}
              />{' '}
              mm
            </label>
            {(asked.direction !== undefined || asked.place !== undefined) && (
              <button type="button" onClick={() => setAsked({})}>
                Revenir au maximum
              </button>
            )}
          </div>
          {runs.length ? (
            <>
              <SectionDrawing runs={runs} length={length} scale={scale} />
              <p className="section-caption">
                Pointillé : au repos. Trait plein : {scale === 0 ? 'au repos aussi' : `déplacement ×${fmt(scale)}`}.
                Flèche maximale sur cette coupe : {fmt(largest)} mm.
                {held ? ` Le métal qui porte le maximum y est continu sur ${fmt(runLength(held))} mm.` : ''}
              </p>
            </>
          ) : (
            <p role="status">
              {valid ? 'Cette ligne ne rencontre aucun métal.' : `Position à saisir entre 0 et ${fmt(limit)} mm.`}
            </p>
          )}
        </>
      )}
    </section>
  );
}
