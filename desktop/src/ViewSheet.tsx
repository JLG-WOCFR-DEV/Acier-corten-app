import { useMemo, useRef, useState } from 'react';
import type { ViewData } from './plateGeometry';
import { downloadText } from './services/browserFiles';
import {
  SECTION_HEIGHT,
  cartoucheText,
  chooseCuts,
  chooseSection,
  formatMm,
  sheetCaption,
  sheetStiffeners,
  sheetLayout,
  standaloneSheet,
  viewSheet,
  type Box,
  type Interval,
  type ProjectionSymbol,
} from './viewSheetModel';
import './viewSheet.css';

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

/** Metal of an edge view, as a strip of the box's thickness. */
function Strip({
  intervals,
  along,
  box,
  horizontal,
}: {
  intervals: Interval[];
  along: (value: number) => number;
  box: Box;
  horizontal: boolean;
}) {
  return (
    <g className="sheet-metal">
      {intervals.map(([a, b]) => {
        const p = Math.min(along(a), along(b)),
          q = Math.max(along(a), along(b));
        return horizontal ? (
          <rect key={a} x={p} y={box.y} width={q - p} height={box.height} />
        ) : (
          <rect key={a} x={box.x} y={p} width={box.width} height={q - p} />
        );
      })}
    </g>
  );
}

function ProjectionMark({ symbol }: { symbol: ProjectionSymbol }) {
  return (
    <g className="sheet-symbol" aria-hidden="true">
      <line className="sheet-axis" x1={symbol.axis.x1} y1={symbol.axis.y} x2={symbol.axis.x2} y2={symbol.axis.y} />
      {symbol.circles.map((circle) => (
        <circle key={circle.r} cx={circle.cx} cy={circle.cy} r={circle.r} />
      ))}
      <polygon points={symbol.trapezoid.map((point) => point.join(',')).join(' ')} />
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
 * First-angle sheet of one panel (ISO 5456-2, method E): the face, the view
 * from above below it, the left edge to its right and the back beyond; then
 * sections through the thinnest metal or the most severe bending finding, a
 * true-proportion detail of the bridge they aim at and the title block.
 */
export default function ViewSheet({
  data,
  findings = NO_FINDINGS,
  project,
}: {
  data: ViewData;
  findings?: readonly Finding[];
  project?: Parameters<typeof sheetCaption>[0];
}) {
  const automatic = useMemo(() => chooseCuts(data, findings), [data, findings]);
  const [chosenA, setChosenA] = useState<number | null>(null);
  const [chosenB, setChosenB] = useState<number | null>(null);
  const drawing = useRef<SVGGElement>(null);
  const cuts = useMemo(
    () => ({ a_mm: chosenA ?? automatic.a_mm, b_mm: chosenB ?? automatic.b_mm, target: automatic.target }),
    [automatic, chosenA, chosenB],
  );
  const sheet = useMemo(() => viewSheet(data, cuts), [data, cuts]);
  const caption = useMemo(() => sheetCaption(project, data.panel, new Date()), [project, data.panel]);
  const stiffeners = useMemo(() => sheetStiffeners(project, sheet.height_mm), [project, sheet.height_mm]);
  const [exportIssue, setExportIssue] = useState('');
  const { width_mm: w, height_mm: h, thickness_mm: t } = sheet;
  if (!(data.polygons ?? []).length || !(w > 0 && h > 0 && t > 0)) {
    return <p role="status">Aucun contour de métal à représenter pour ce panneau.</p>;
  }

  const profileLines = stiffeners?.profile.match(/.{1,60}(?:\s|$)|.{1,60}/gu) ?? [];
  const layout = sheetLayout(sheet, stiffeners ? profileLines.length + 1 : 0);
  const { face, left, top, back, s } = layout;
  const strips = sheet.sections.map((cut, index) => ({ cut, letter: LETTERS[index], ...layout.sections[index] }));
  const detail = sheet.detail;
  const detailLetter = LETTERS.length > strips.length ? LETTERS[strips.length] : 'C';
  const focus = strips.find((strip) => strip.cut.axis === detail?.axis)!;
  const d = layout.detail?.d ?? 0;
  const yDetail = layout.detail?.box.y ?? 0;
  const detailThickness = layout.detail?.box.height ?? 0;
  const detailWidth = layout.detail?.box.width ?? 0;
  const x0 = face.x;
  const words = cartoucheText(caption, sheet, layout.scale);
  const box = layout.cartouche;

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
    ...(stiffeners
      ? [
          `${stiffeners.heights_mm.length} ${stiffeners.heights_mm.length > 1 ? 'traverses horizontales' : 'traverse horizontale'} (${stiffeners.profile}, provisoire) à ${stiffeners.heights_mm.map((y) => formatMm(y)).join(', ')} mm du bas.`,
        ]
      : []),
    ...(target ? [`La coupe passe par le constat ${target.code} le plus sévère.`] : []),
  ].join(' ');
  const setters = [setChosenA, setChosenB];
  const title = `Planche du panneau ${caption.panel}${caption.project ? ` · ${caption.project}` : ''}`;

  const exportSheet = async () => {
    if (!drawing.current) return;
    setExportIssue('');
    try {
      const markup = new XMLSerializer().serializeToString(drawing.current);
      const name = (caption.project ?? 'projet')
        .normalize('NFD')
        .replace(/[̀-ͯ]/g, '')
        .replace(/[^A-Za-z0-9]+/g, '-')
        .replace(/^-|-$/g, '')
        .toLowerCase();
      await downloadText(
        standaloneSheet(markup, layout, title),
        `planche-${name || 'projet'}-panneau-${caption.panel}.svg`,
        'text/plain;charset=utf-8',
      );
    } catch {
      setExportIssue('Export de la planche non confirmé. Réessayez.');
    }
  };

  return (
    <section className="view-sheet" aria-label="Planche des vues cotées">
      <svg
        viewBox={`0 0 ${layout.width} ${layout.height}`}
        role="img"
        aria-label={`${title}, premier dièdre : face, dessus sous la face, chant gauche à droite de la face, dos, ${strips.map(({ letter }) => `coupe ${letter}-${letter}`).join(', ')}${detail ? `, détail ${detailLetter}` : ''} et cartouche. ${summary}`}
      >
        <g ref={drawing}>
          <rect className="sheet-frame" {...layout.frame} />

          <text className="sheet-title" x={face.x + face.width / 2} y={face.y - 30} textAnchor="middle">
            Face
          </text>
          <path
            className="sheet-face"
            d={sheet.front}
            fillRule="evenodd"
            transform={`translate(${face.x} ${face.y}) scale(${s})`}
          />
          <Dimension
            x1={face.x - 20}
            y1={face.y}
            x2={face.x - 20}
            y2={face.y + face.height}
            label={`${formatMm(h)} mm`}
            vertical
          />
          {strips.map(({ cut, letter }) => {
            if (cut.axis === 'horizontal') {
              const y = face.y + (h - cut.at_mm) * s;
              return (
                <g key={letter} className="sheet-cut-line">
                  <line x1={face.x - 6} y1={y} x2={face.x + face.width + 6} y2={y} />
                  <text x={face.x - 6} y={y - 4} textAnchor="end">
                    {letter}
                  </text>
                  <text x={face.x + face.width + 6} y={y - 4}>
                    {letter}
                  </text>
                </g>
              );
            }
            const x = face.x + cut.at_mm * s;
            return (
              <g key={letter} className="sheet-cut-line">
                <line x1={x} y1={face.y - 6} x2={x} y2={face.y + face.height + 6} />
                <text x={x} y={face.y - 10} textAnchor="middle">
                  {letter}
                </text>
                <text x={x} y={face.y + face.height + 20} textAnchor="middle">
                  {letter}
                </text>
              </g>
            );
          })}

          <Strip intervals={sheet.top} along={(x) => face.x + x * s} box={top} horizontal />
          <text className="sheet-title" x={top.x + top.width + 10} y={top.y + top.height / 2 + 4}>
            Dessus
          </text>
          <Dimension
            x1={face.x}
            y1={top.y + top.height + 18}
            x2={face.x + face.width}
            y2={top.y + top.height + 18}
            label={`${formatMm(w)} mm`}
          />

          <text className="sheet-title" x={left.x + left.width / 2} y={face.y - 30} textAnchor="middle">
            Chant gauche
          </text>
          <Strip intervals={sheet.side} along={(y) => face.y + (h - y) * s} box={left} horizontal={false} />
          <text className="sheet-note" x={left.x + left.width / 2} y={face.y + face.height + 20} textAnchor="middle">
            ép. {formatMm(t)} mm
          </text>

          <text className="sheet-title" x={back.x + back.width / 2} y={face.y - 30} textAnchor="middle">
            Dos
          </text>
          <path
            className="sheet-face"
            d={sheet.back}
            fillRule="evenodd"
            transform={`translate(${back.x} ${back.y}) scale(${s})`}
          />

          {stiffeners && (
            <g className="sheet-stiffener">
              {stiffeners.heights_mm.map((at, index) => {
                const y = face.y + (h - at) * s;
                return (
                  <g key={at}>
                    <line x1={face.x - 10} y1={y} x2={face.x + face.width + 10} y2={y} />
                    <line x1={back.x - 10} y1={y} x2={back.x + back.width + 10} y2={y} />
                    <text x={face.x + face.width + 12} y={y + 4}>
                      T{index + 1}
                    </text>
                  </g>
                );
              })}
              <text x={face.x} y={layout.frame.y + 16}>
                Traverses {stiffeners.heights_mm.map((at, i) => `T${i + 1} ${formatMm(at)}`).join(', ')} mm du bas
                {' (provisoire, liaison sans jeu supposée)'}
                {profileLines.map((line, index) => (
                  <tspan key={index} x={face.x} dy={14}>
                    {line.trim()}
                  </tspan>
                ))}
              </text>
            </g>
          )}

          {strips.map(({ cut, letter, sx, box: strip }) => (
            <g key={letter}>
              <text className="sheet-title" x={strip.x} y={strip.y - 14}>
                Coupe {letter}-{letter}
              </text>
              <text className="sheet-note" x={strip.x + strip.width} y={strip.y - 14} textAnchor="end">
                {cut.axis === 'vertical' && 'tournée, bas du panneau à gauche · '}
                longueur ×{formatMm(sx / s)} · épaisseur ×{formatMm(SECTION_HEIGHT / (t * sx))} par rapport à la face
              </text>
              <g className="sheet-section">
                {cut.metal.map(([a, b]) => (
                  <rect key={a} x={strip.x + a * sx} y={strip.y} width={(b - a) * sx} height={strip.height} />
                ))}
              </g>
            </g>
          ))}
          {detail && (
            <g className="sheet-detail-mark">
              <rect
                x={focus.box.x + detail.x0 * focus.sx - 3}
                y={focus.box.y - 5}
                width={(detail.x1 - detail.x0) * focus.sx + 6}
                height={SECTION_HEIGHT + 10}
              />
              <text x={focus.box.x + detail.x1 * focus.sx + 6} y={focus.box.y + SECTION_HEIGHT + 18}>
                {detailLetter}
              </text>
            </g>
          )}

          {detail && (
            <>
              <text className="sheet-title" x={x0} y={yDetail - 40}>
                Détail {detailLetter}
              </text>
              <text className="sheet-note" x={x0 + detailWidth} y={yDetail - 40} textAnchor="end">
                proportions réelles · ×{formatMm(d / s)} par rapport à la face
              </text>
              <g className="sheet-section">
                {detail.metal.map(([a, b]) => (
                  <rect key={a} x={x0 + (a - detail.x0) * d} y={yDetail} width={(b - a) * d} height={detailThickness} />
                ))}
              </g>
              <Dimension
                x1={x0 + detailWidth + 18}
                y1={yDetail}
                x2={x0 + detailWidth + 18}
                y2={yDetail + detailThickness}
                label=""
                vertical
              />
              <text className="sheet-dimension-label" x={x0 + detailWidth + 30} y={yDetail + detailThickness / 2 + 4}>
                ép. {formatMm(t)} mm
              </text>
              {bridgeInDetail ? (
                <>
                  <Dimension
                    x1={x0 + (detail.bridge[0] - detail.x0) * d}
                    y1={yDetail - 12}
                    x2={x0 + (detail.bridge[1] - detail.x0) * d}
                    y2={yDetail - 12}
                    label=""
                  />
                  <text
                    className="sheet-dimension-label"
                    x={x0 + ((detail.bridge[0] + detail.bridge[1]) / 2 - detail.x0) * d}
                    y={yDetail - 18}
                    textAnchor="middle"
                  >
                    {formatMm(bridge!)} mm
                  </text>
                </>
              ) : (
                <text className="sheet-dimension-label" x={x0} y={yDetail - 14}>
                  Partie {detail.bridge === focus.cut.target ? 'visée' : 'la plus fine'} : {formatMm(bridge!)} mm, plus
                  large que le détail
                </text>
              )}
              <text className="sheet-note" x={x0} y={yDetail + detailThickness + 24}>
                {detail.axis === 'horizontal' ? 'x' : 'y'} = {formatMm(detail.x0)} mm
              </text>
              <text className="sheet-note" x={x0 + detailWidth} y={yDetail + detailThickness + 24} textAnchor="end">
                {detail.axis === 'horizontal' ? 'x' : 'y'} = {formatMm(detail.x1)} mm
              </text>
            </>
          )}

          <g className="sheet-cartouche">
            <rect {...box} />
            <line x1={box.x} y1={box.y + 30} x2={box.x + box.width} y2={box.y + 30} />
            <line x1={box.x} y1={box.y + 74} x2={box.x + box.width} y2={box.y + 74} />
            <line x1={box.x} y1={box.y + 112} x2={box.x + box.width} y2={box.y + 112} />
            <line x1={box.x + 250} y1={box.y} x2={box.x + 250} y2={box.y + 74} />
            <text className="sheet-title" x={box.x + 8} y={box.y + 20}>
              {words.project}
            </text>
            <text x={box.x + 258} y={box.y + 20}>
              {words.panel}
            </text>
            <text x={box.x + 8} y={box.y + 46}>
              {words.size}
            </text>
            <text x={box.x + 258} y={box.y + 46}>
              {words.thickness}
            </text>
            <text x={box.x + 8} y={box.y + 66}>
              {words.quantity}
            </text>
            <text x={box.x + 258} y={box.y + 66}>
              {words.date}
            </text>
            <text x={box.x + 8} y={box.y + 90}>
              {words.material}
            </text>
            <text x={box.x + 8} y={box.y + 105}>
              {words.scale}
            </text>
            <ProjectionMark symbol={layout.symbol} />
            <text className="sheet-note" x={box.x + 82} y={box.y + 128}>
              {words.projection}
            </text>
            <text className="sheet-note" x={box.x + 82} y={box.y + 142}>
              {words.note}
            </text>
          </g>
        </g>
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
        <button type="button" onClick={() => void exportSheet()}>
          Exporter la planche en SVG
        </button>
      </div>
      {exportIssue && <p role="alert">{exportIssue}</p>}
      <p className="view-sheet-summary" role="status">
        {summary}
      </p>
    </section>
  );
}
