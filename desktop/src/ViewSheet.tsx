import { useMemo, useState } from 'react';
import type { ViewData } from './plateGeometry';
import { chooseSection, formatMm, viewSheet, type Interval } from './viewSheet';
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

/**
 * Orthographic sheet of one panel: front, back, both edges, a section through
 * the most bridges and a true-proportion detail of its thinnest bridge.
 */
export default function ViewSheet({ data }: { data: ViewData }) {
  const automatic = useMemo(() => chooseSection(data), [data]);
  const [chosen, setChosen] = useState<number | null>(null);
  const cutY = chosen ?? automatic;
  const sheet = useMemo(() => viewSheet(data, cutY), [data, cutY]);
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
  const yCut = yFace + (h - sheet.section.y_mm) * s;

  const sectionLength = WIDTH - 1.5 * MARGIN;
  const sx = sectionLength / w;
  const exaggeration = SECTION_HEIGHT / (t * sx);
  const ySection = yFace + fh + 92;

  const detail = sheet.detail;
  const d = detail ? DETAIL_WIDTH / (detail.x1 - detail.x0) : 0;
  const yDetail = ySection + SECTION_HEIGHT + 86;
  const detailThickness = t * d;
  const height = detail ? yDetail + detailThickness + 70 : ySection + SECTION_HEIGHT + 50;

  const narrowest = sheet.section.narrowest;
  const bridgeInDetail = !!(detail && narrowest && narrowest[0] >= detail.x0 && narrowest[1] <= detail.x1);
  const bridge = narrowest ? narrowest[1] - narrowest[0] : null;
  const summary = narrowest
    ? `Coupe A-A à ${formatMm(sheet.section.y_mm)} mm du bas : ${sheet.section.metal.length} ${sheet.section.metal.length > 1 ? 'parties' : 'partie'} de métal, la plus fine fait ${formatMm(bridge!)} mm, soit ${formatMm(bridge! / t)} fois l’épaisseur de ${formatMm(t)} mm.`
    : `La coupe à ${formatMm(sheet.section.y_mm)} mm ne traverse pas de métal.`;

  return (
    <section className="view-sheet" aria-label="Planche des vues cotées">
      <svg
        viewBox={`0 0 ${WIDTH} ${height}`}
        role="img"
        aria-label={`Planche du panneau ${data.panel} : face, dos, dessus, côté, coupe A-A et détail B. ${summary}`}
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

        <g className="sheet-cut-line">
          <line x1={MARGIN - 6} y1={yCut} x2={MARGIN + fw + 6} y2={yCut} />
          <text x={MARGIN - 6} y={yCut - 4} textAnchor="end">
            A
          </text>
          <text x={MARGIN + fw + 6} y={yCut - 4}>
            A
          </text>
        </g>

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

        <text className="sheet-title" x={MARGIN} y={ySection - 14}>
          Coupe A-A
        </text>
        <text className="sheet-note" x={MARGIN + sectionLength} y={ySection - 14} textAnchor="end">
          longueur ×{formatMm(sx / s)} · épaisseur ×{formatMm(exaggeration)}
        </text>
        <g className="sheet-section">
          {sheet.section.metal.map(([a, b]) => (
            <rect key={a} x={MARGIN + a * sx} y={ySection} width={(b - a) * sx} height={SECTION_HEIGHT} />
          ))}
        </g>
        {detail && (
          <g className="sheet-detail-mark">
            <rect
              x={MARGIN + detail.x0 * sx - 3}
              y={ySection - 5}
              width={(detail.x1 - detail.x0) * sx + 6}
              height={SECTION_HEIGHT + 10}
            />
            <text x={MARGIN + detail.x1 * sx + 6} y={ySection + SECTION_HEIGHT + 18}>
              B
            </text>
          </g>
        )}

        {detail && narrowest && (
          <>
            <text className="sheet-title" x={MARGIN} y={yDetail - 40}>
              Détail B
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
                  x1={MARGIN + (narrowest[0] - detail.x0) * d}
                  y1={yDetail - 12}
                  x2={MARGIN + (narrowest[1] - detail.x0) * d}
                  y2={yDetail - 12}
                  label=""
                />
                <text
                  className="sheet-dimension-label"
                  x={MARGIN + ((narrowest[0] + narrowest[1]) / 2 - detail.x0) * d}
                  y={yDetail - 18}
                  textAnchor="middle"
                >
                  {formatMm(bridge!)} mm
                </text>
              </>
            ) : (
              <text className="sheet-dimension-label" x={MARGIN} y={yDetail - 14}>
                Partie la plus fine : {formatMm(bridge!)} mm, plus large que le détail (bord côté découpe montré)
              </text>
            )}
            <text className="sheet-note" x={MARGIN} y={yDetail + detailThickness + 24}>
              x = {formatMm(detail.x0)} mm
            </text>
            <text className="sheet-note" x={MARGIN + DETAIL_WIDTH} y={yDetail + detailThickness + 24} textAnchor="end">
              x = {formatMm(detail.x1)} mm
            </text>
          </>
        )}
      </svg>
      <div className="view-sheet-controls">
        <label>
          Hauteur de la coupe A-A
          <input
            type="range"
            min={0}
            max={h}
            step={Math.max(h / 1000, 0.1)}
            value={cutY}
            onChange={(event) => setChosen(Number(event.target.value))}
          />
          <output>{formatMm(cutY)} mm</output>
        </label>
        <button type="button" disabled={chosen === null} onClick={() => setChosen(null)}>
          Coupe automatique
        </button>
      </div>
      <p className="view-sheet-summary" role="status">
        {summary}
      </p>
    </section>
  );
}
