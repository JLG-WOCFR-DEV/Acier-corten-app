import { useMemo, useState } from 'react';
import type { ViewData } from './plateGeometry';
import { chooseCuts, chooseSection, formatMm, viewSheet, type Interval } from './viewSheet';
import './viewSheet.css';

// Sheet coordinates: a fixed 1000-unit wide drawing that the SVG scales to its column.
const WIDTH = 1000;
const MARGIN = 56;
const BAND = 40;
const GAP = 40;
const SECTION_HEIGHT = 18;
const DETAIL_WIDTH = 560;

function Dimension({
  x1,
  y1,
  x2,
  y2,
  label,
  vertical = false,
}: {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  label: string;
  vertical?: boolean;
}) {
  const tick = 5;
  const mx = (x1 + x2) / 2,
    my = (y1 + y2) / 2;
  return (
    <g className="sheet-dimension">
      <line x1={x1} y1={y1} x2={x2} y2={y2} />
      {vertical ? (
        <>
          <line x1={x1 - tick} y1={y1} x2={x1 + tick} y2={y1} />
          <line x1={x2 - tick} y1={y2} x2={x2 + tick} y2={y2} />
          <text x={mx - 8} y={my} transform={`rotate(-90 ${mx - 8} ${my})`} textAnchor="middle">
            {label}
          </text>
        </>
      ) : (
        <>
          <line x1={x1} y1={y1 - tick} x2={x1} y2={y1 + tick} />
          <line x1={x2} y1={y2 - tick} x2={x2} y2={y2 + tick} />
          <text x={mx} y={my + 16} textAnchor="middle">
            {label}
          </text>
        </>
      )}
    </g>
  );
}

function Strip({
  intervals,
  along,
  across,
  thickness,
  scale,
  horizontal,
}: {
  intervals: Interval[];
  along: (value: number) => number;
  across: number;
  thickness: number;
  scale: number;
  horizontal: boolean;
}) {
  return (
    <g className="sheet-metal">
      {intervals.map(([a, b]) => {
        const p = Math.min(along(a), along(b)),
          q = Math.max(along(a), along(b));
        const size = Math.max(thickness * scale, 2);
        return horizontal ? (
          <rect key={a} x={p} y={across - size / 2} width={q - p} height={size} />
        ) : (
          <rect key={a} x={across - size / 2} y={p} width={size} height={q - p} />
        );
      })}
    </g>
  );
}

type Finding = { code?: unknown; position_mm?: unknown; evidence?: unknown };

const NO_FINDINGS: readonly Finding[] = [];
const LETTERS = ['A', 'B'];
const AXIS_WORDS = {
  horizontal: { slider: 'Hauteur de la coupe', from: 'du bas' },
  vertical: { slider: 'Abscisse de la coupe', from: 'du bord gauche' },
} as const;

/**
 * Orthographic sheet of one panel: front, back, both edges, sections through
 * the thinnest metal or the most severe bending finding, and a true-proportion
 * detail of the bridge they aim at.
 */
export default function ViewSheet({ data, findings = NO_FINDINGS }: { data: ViewData; findings?: readonly Finding[] }) {
  const automatic = useMemo(() => chooseCuts(data, findings), [data, findings]);
  const [chosenA, setChosenA] = useState<number | null>(null);
  const [chosenB, setChosenB] = useState<number | null>(null);
  const cuts = useMemo(
    () => ({ a_mm: chosenA ?? automatic.a_mm, b_mm: chosenB ?? automatic.b_mm, target: automatic.target }),
    [automatic, chosenA, chosenB],
  );
  const sheet = useMemo(() => viewSheet(data, cuts), [data, cuts]);
  const { width_mm: w, height_mm: h, thickness_mm: t } = sheet;
  if (!(data.polygons ?? []).length || !(w > 0 && h > 0 && t > 0)) {
    return <p role="status">Aucun contour de métal à représenter pour ce panneau.</p>;
  }

  const faceWidth = (WIDTH - 1.5 * MARGIN - 12 - BAND - GAP) / 2;
  const s = Math.min(faceWidth / w, 380 / h);
  const yTop = 30;
  const yFace = yTop + BAND + 8;
  const fw = w * s,
    fh = h * s;
  const xSide = MARGIN + fw + 12 + BAND / 2;
  const xBack = MARGIN + fw + 12 + BAND + GAP;

  const sectionLength = WIDTH - 1.5 * MARGIN;
  const sectionStep = SECTION_HEIGHT + 82;
  const strips = sheet.sections.map((cut, index) => {
    const length = cut.axis === 'horizontal' ? w : h;
    const sx = sectionLength / length;
    return { cut, letter: LETTERS[index], sx, y: yFace + fh + 92 + index * sectionStep };
  });
  const lastSection = strips[strips.length - 1].y;

  const detail = sheet.detail;
  const detailLetter = LETTERS.length > strips.length ? LETTERS[strips.length] : 'C';
  const focus = strips.find((strip) => strip.cut.axis === detail?.axis)!;
  const d = detail ? DETAIL_WIDTH / (detail.x1 - detail.x0) : 0;
  const yDetail = lastSection + SECTION_HEIGHT + 86;
  const detailThickness = t * d;
  const height = detail ? yDetail + detailThickness + 70 : lastSection + SECTION_HEIGHT + 50;

  const bridge = detail ? detail.bridge[1] - detail.bridge[0] : null;
  const bridgeInDetail = !!(detail && detail.bridge[0] >= detail.x0 && detail.bridge[1] <= detail.x1);
  const describe = ({ cut, letter }: (typeof strips)[number]) => {
    const where = `Coupe ${letter}-${letter} à ${formatMm(cut.at_mm)} mm ${AXIS_WORDS[cut.axis].from}`;
    if (!cut.narrowest) return `${where} : aucun métal traversé.`;
    const thin = cut.narrowest[1] - cut.narrowest[0];
    const parts = `${cut.metal.length} ${cut.metal.length > 1 ? 'parties' : 'partie'} de métal`;
    return `${where} : ${parts}, la plus fine fait ${formatMm(thin)} mm, soit ${formatMm(thin / t)} fois l’épaisseur de ${formatMm(t)} mm.`;
  };
  const target = sheet.sections.some((cut) => cut.target) ? automatic.target : null;
  const summary = [
    ...strips.map(describe),
    ...(target ? [`La coupe passe par le constat ${target.code} le plus sévère.`] : []),
  ].join(' ');
  const setters = [setChosenA, setChosenB];

  return (
    <section className="view-sheet" aria-label="Planche des vues cotées">
      <svg
        viewBox={`0 0 ${WIDTH} ${height}`}
        role="img"
        aria-label={`Planche du panneau ${data.panel} : face, dos, dessus, côté, ${strips.map(({ letter }) => `coupe ${letter}-${letter}`).join(', ')}${detail ? ` et détail ${detailLetter}` : ''}. ${summary}`}
      >
        <text className="sheet-title" x={MARGIN} y={yTop - 10}>
          Dessus
        </text>
        <Strip
          intervals={sheet.top}
          along={(x) => MARGIN + x * s}
          across={yTop + BAND / 2}
          thickness={t}
          scale={s}
          horizontal
        />

        <path
          className="sheet-face"
          d={sheet.front}
          fillRule="evenodd"
          transform={`translate(${MARGIN} ${yFace}) scale(${s})`}
        />
        <Dimension x1={MARGIN} y1={yFace + fh + 14} x2={MARGIN + fw} y2={yFace + fh + 14} label={`${formatMm(w)} mm`} />
        <Dimension x1={MARGIN - 18} y1={yFace} x2={MARGIN - 18} y2={yFace + fh} label={`${formatMm(h)} mm`} vertical />
        <text className="sheet-title" x={MARGIN + fw / 2} y={yFace + fh + 54} textAnchor="middle">
          Face
        </text>

        {strips.map(({ cut, letter }) =>
          cut.axis === 'horizontal' ? (
            <g key={letter} className="sheet-cut-line">
              <line
                x1={MARGIN - 6}
                y1={yFace + (h - cut.at_mm) * s}
                x2={MARGIN + fw + 6}
                y2={yFace + (h - cut.at_mm) * s}
              />
              <text x={MARGIN - 6} y={yFace + (h - cut.at_mm) * s - 4} textAnchor="end">
                {letter}
              </text>
              <text x={MARGIN + fw + 6} y={yFace + (h - cut.at_mm) * s - 4}>
                {letter}
              </text>
            </g>
          ) : (
            <g key={letter} className="sheet-cut-line">
              <line x1={MARGIN + cut.at_mm * s} y1={yFace - 6} x2={MARGIN + cut.at_mm * s} y2={yFace + fh + 6} />
              <text x={MARGIN + cut.at_mm * s + 4} y={yFace - 4}>
                {letter}
              </text>
              <text x={MARGIN + cut.at_mm * s + 4} y={yFace + fh + 14}>
                {letter}
              </text>
            </g>
          ),
        )}

        <Strip
          intervals={sheet.side}
          along={(y) => yFace + (h - y) * s}
          across={xSide}
          thickness={t}
          scale={s}
          horizontal={false}
        />
        <text className="sheet-title" x={xSide} y={yFace + fh + 54} textAnchor="middle">
          Côté
        </text>
        <text className="sheet-note" x={xSide} y={yFace + fh + 70} textAnchor="middle">
          ép. {formatMm(t)} mm
        </text>

        <path
          className="sheet-face"
          d={sheet.back}
          fillRule="evenodd"
          transform={`translate(${xBack} ${yFace}) scale(${s})`}
        />
        <text className="sheet-title" x={xBack + fw / 2} y={yFace + fh + 54} textAnchor="middle">
          Dos
        </text>

        {strips.map(({ cut, letter, sx, y }) => (
          <g key={letter}>
            <text className="sheet-title" x={MARGIN} y={y - 14}>
              Coupe {letter}-{letter}
            </text>
            <text className="sheet-note" x={MARGIN + sectionLength} y={y - 14} textAnchor="end">
              {cut.axis === 'vertical' && 'tournée, bas du panneau à gauche · '}
              longueur ×{formatMm(sx / s)} · épaisseur ×{formatMm(SECTION_HEIGHT / (t * sx))}
            </text>
            <g className="sheet-section">
              {cut.metal.map(([a, b]) => (
                <rect key={a} x={MARGIN + a * sx} y={y} width={(b - a) * sx} height={SECTION_HEIGHT} />
              ))}
            </g>
          </g>
        ))}
        {detail && (
          <g className="sheet-detail-mark">
            <rect
              x={MARGIN + detail.x0 * focus.sx - 3}
              y={focus.y - 5}
              width={(detail.x1 - detail.x0) * focus.sx + 6}
              height={SECTION_HEIGHT + 10}
            />
            <text x={MARGIN + detail.x1 * focus.sx + 6} y={focus.y + SECTION_HEIGHT + 18}>
              {detailLetter}
            </text>
          </g>
        )}

        {detail && (
          <>
            <text className="sheet-title" x={MARGIN} y={yDetail - 40}>
              Détail {detailLetter}
            </text>
            <text className="sheet-note" x={MARGIN + DETAIL_WIDTH} y={yDetail - 40} textAnchor="end">
              proportions réelles · ×{formatMm(d / s)} par rapport à la face
            </text>
            <g className="sheet-section">
              {detail.metal.map(([a, b]) => (
                <rect
                  key={a}
                  x={MARGIN + (a - detail.x0) * d}
                  y={yDetail}
                  width={(b - a) * d}
                  height={detailThickness}
                />
              ))}
            </g>
            <Dimension
              x1={MARGIN + DETAIL_WIDTH + 18}
              y1={yDetail}
              x2={MARGIN + DETAIL_WIDTH + 18}
              y2={yDetail + detailThickness}
              label=""
              vertical
            />
            <text
              className="sheet-dimension-label"
              x={MARGIN + DETAIL_WIDTH + 30}
              y={yDetail + detailThickness / 2 + 4}
            >
              ép. {formatMm(t)} mm
            </text>
            {bridgeInDetail ? (
              <>
                <Dimension
                  x1={MARGIN + (detail.bridge[0] - detail.x0) * d}
                  y1={yDetail - 12}
                  x2={MARGIN + (detail.bridge[1] - detail.x0) * d}
                  y2={yDetail - 12}
                  label=""
                />
                <text
                  className="sheet-dimension-label"
                  x={MARGIN + ((detail.bridge[0] + detail.bridge[1]) / 2 - detail.x0) * d}
                  y={yDetail - 18}
                  textAnchor="middle"
                >
                  {formatMm(bridge!)} mm
                </text>
              </>
            ) : (
              <text className="sheet-dimension-label" x={MARGIN} y={yDetail - 14}>
                Partie {detail.bridge === focus.cut.target ? 'visée' : 'la plus fine'} : {formatMm(bridge!)} mm, plus
                large que le détail (bord côté découpe montré)
              </text>
            )}
            <text className="sheet-note" x={MARGIN} y={yDetail + detailThickness + 24}>
              {detail.axis === 'horizontal' ? 'x' : 'y'} = {formatMm(detail.x0)} mm
            </text>
            <text className="sheet-note" x={MARGIN + DETAIL_WIDTH} y={yDetail + detailThickness + 24} textAnchor="end">
              {detail.axis === 'horizontal' ? 'x' : 'y'} = {formatMm(detail.x1)} mm
            </text>
          </>
        )}
      </svg>
      <div className="view-sheet-controls">
        {strips.map(({ cut, letter }, index) => {
          const span = cut.axis === 'horizontal' ? h : w;
          return (
            <label key={letter}>
              {AXIS_WORDS[cut.axis].slider} {letter}-{letter}
              <input
                type="range"
                min={0}
                max={span}
                step={Math.max(span / 1000, 0.1)}
                value={cut.at_mm}
                onChange={(event) => setters[index](Number(event.target.value))}
              />
              <output>{formatMm(cut.at_mm)} mm</output>
            </label>
          );
        })}
        {strips.length < 2 && (
          <button type="button" onClick={() => setChosenB(chooseSection(data, 360, 'vertical'))}>
            Ajouter la coupe B-B
          </button>
        )}
        <button
          type="button"
          disabled={chosenA === null && chosenB === null}
          onClick={() => {
            setChosenA(null);
            setChosenB(null);
          }}
        >
          Coupe automatique
        </button>
      </div>
      <p className="view-sheet-summary" role="status">
        {summary}
      </p>
    </section>
  );
}
