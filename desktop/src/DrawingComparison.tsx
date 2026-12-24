import { useId, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from 'react';
import { IconButton } from './ActionIcon';
import { ChangeLayer, LayerPatterns } from './PlanOverlay';
import { metalPath } from './planLayers';
import {
  boundedWindow,
  changeSteps,
  commonFrame,
  wholeFrame,
  windowBox,
  windowOn,
  type DrawingChange,
} from './comparisonWindow';
import './drawingComparison.css';

export type ComparedDrawing = { name: string; svg: string; width: number; height: number };
const place = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 }).format;
const MODES = [
  ['side', 'Côte à côte'],
  ['swipe', 'Volet coulissant'],
  ['difference', 'Différence seule'],
] as const;
type Mode = (typeof MODES)[number][0];

/** Two drawings through one window: same scale, same place, in the same millimetres. */
export default function DrawingComparison({
  before,
  after,
  change,
  refusal,
}: {
  before: ComparedDrawing;
  after: ComparedDrawing;
  change: DrawingChange | null;
  /** Why the drawings cannot be laid one over the other. */
  refusal?: string;
}) {
  const id = useId().replace(/[^\w-]/g, '');
  const frame = useMemo(() => commonFrame(before, after), [before, after]);
  const [asked, setMode] = useState<Mode>('side');
  const mode = refusal || (asked === 'difference' && !change) ? 'side' : asked;
  const [view, setView] = useState(() => wholeFrame(frame));
  const [split, setSplit] = useState(50);
  const [pointer, setPointer] = useState<{ x: number; y: number } | null>(null);
  const [step, setStep] = useState(-1);
  const steps = useMemo(() => changeSteps(change), [change]);
  const paths = useMemo(() => [metalPath(before.svg), metalPath(after.svg)], [before.svg, after.svg]);
  const drag = useRef<{ id: number; x: number; y: number; scale: number } | null>(null);
  const box = windowBox(view, frame);
  // About one screen pixel, whatever the zoom: strokes and signs are written in millimetres.
  const unit = Math.max(box.width, box.height) / 420;
  const current = steps[step];
  const zoom = (factor: number) => setView((now) => boundedWindow({ ...now, zoom: now.zoom * factor }, frame));
  const pan = (dx: number, dy: number) =>
    setView((now) => boundedWindow({ ...now, x: now.x + dx, y: now.y + dy }, frame));
  function visit(next: number) {
    const index = (next + steps.length) % steps.length;
    setStep(index);
    setView(windowOn(steps[index], frame));
  }
  /** Millimetres per screen pixel, and the drawing point under the pointer. */
  function locate(event: PointerEvent<SVGSVGElement>) {
    const matrix = event.currentTarget.getScreenCTM();
    if (!matrix) return null;
    const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    return { x: point.x, y: point.y, scale: 1 / matrix.a };
  }
  function down(event: PointerEvent<SVGSVGElement>) {
    const at = event.button === 0 ? locate(event) : null;
    if (!at) return;
    drag.current = { id: event.pointerId, x: event.clientX, y: event.clientY, scale: at.scale };
    event.currentTarget.setPointerCapture(event.pointerId);
  }
  function move(event: PointerEvent<SVGSVGElement>) {
    const held = drag.current;
    if (held?.id === event.pointerId) {
      pan((held.x - event.clientX) * held.scale, (held.y - event.clientY) * held.scale);
      drag.current = { ...held, x: event.clientX, y: event.clientY };
      return;
    }
    const at = locate(event);
    setPointer(
      at && at.x >= 0 && at.y >= 0 && at.x <= frame.width && at.y <= frame.height ? { x: at.x, y: at.y } : null,
    );
  }
  function release() {
    drag.current = null;
  }
  function key(event: KeyboardEvent) {
    const move = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
    if (move) pan((move[0] * box.width) / 10, (move[1] * box.height) / 10);
    else if (event.key === '+' || event.key === '=') zoom(1.25);
    else if (event.key === '-') zoom(0.8);
    else if (event.key === '0') setView(wholeFrame(frame));
    else return;
    event.preventDefault();
  }
  const sheet = (index: 0 | 1, difference = false) => {
    const drawing = index ? after : before;
    const wide = 11 * unit;
    return (
      <svg
        viewBox={`${box.x} ${box.y} ${box.width} ${box.height}`}
        role="img"
        aria-label={difference ? `Écarts de ${before.name} à ${after.name}` : `Découpe · ${drawing.name}`}
        onPointerDown={down}
        onPointerMove={move}
        onPointerUp={release}
        onPointerCancel={release}
        onPointerLeave={() => setPointer(null)}
      >
        <rect className="compared-paper" width={drawing.width} height={drawing.height} strokeWidth={unit} />
        <path className={`compared-metal${difference ? ' is-common' : ''}`} fillRule="evenodd" d={paths[index]} />
        {difference && change && (
          <>
            <LayerPatterns prefix={id} unit={unit} />
            <ChangeLayer id={id} unit={unit} change={change} />
          </>
        )}
        {current && (
          <g className="compared-place" data-kind={current.kind}>
            {['compared-casing', 'compared-line'].map((name, i) => (
              <rect
                key={name}
                className={name}
                x={current.x - current.width / 2 - wide}
                y={current.y - current.height / 2 - wide}
                width={current.width + 2 * wide}
                height={current.height + 2 * wide}
                rx={4 * unit}
                strokeWidth={(i ? 2 : 5) * unit}
              />
            ))}
          </g>
        )}
        {pointer && (
          <g className="compared-cross">
            {['compared-casing', 'compared-line'].map((name, i) => (
              <path
                key={name}
                className={name}
                strokeWidth={(i ? 1.2 : 3.2) * unit}
                d={`M${pointer.x - wide} ${pointer.y}H${pointer.x + wide}M${pointer.x} ${pointer.y - wide}V${pointer.y + wide}`}
              />
            ))}
          </g>
        )}
      </svg>
    );
  };
  return (
    <section className="drawing-comparison" aria-label="Dessins comparés">
      <div className="drawing-comparison-tools">
        <div role="group" aria-label="Présentation">
          {MODES.map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={mode === value}
              disabled={value !== 'side' && (!!refusal || (value === 'difference' && !change))}
              onClick={() => setMode(value)}
            >
              {label}
            </button>
          ))}
        </div>
        <div role="group" aria-label="Cadrage commun">
          <IconButton icon="zoomIn" label="Agrandir les deux dessins" onClick={() => zoom(1.25)} />
          <IconButton icon="zoomOut" label="Réduire les deux dessins" onClick={() => zoom(0.8)} />
          <IconButton icon="frame" label="Voir les dessins entiers" onClick={() => setView(wholeFrame(frame))} />
          <span className="drawing-zoom" aria-label="Agrandissement commun">
            {Math.round(view.zoom * 100)} %
          </span>
        </div>
        {change && !steps.length && <span role="status">Dessins identiques</span>}
        {steps.length > 0 && (
          <div role="group" aria-label="Écarts">
            <button type="button" onClick={() => visit(step < 0 ? steps.length - 1 : step - 1)}>
              Écart précédent
            </button>
            <button type="button" onClick={() => visit(step + 1)}>
              Écart suivant
            </button>
            <span role="status">
              {current
                ? `${step + 1} sur ${steps.length} · ${current.kind === 'added' ? '+ métal ajouté' : '− métal retiré'} · X ${place(current.x)}, Y ${place(current.y)} mm`
                : `${steps.length} ${steps.length > 1 ? 'écarts' : 'écart'}`}
            </span>
          </div>
        )}
      </div>
      {refusal && (
        <p role="note" data-refusal="drawing">
          <strong>Volet et différence désactivés.</strong> {refusal}
        </p>
      )}
      <div
        className={`compared-stage is-${mode}`}
        tabIndex={0}
        role="application"
        aria-label="Dessins comparés : flèches pour déplacer, plus et moins pour agrandir ou réduire, zéro pour tout voir"
        onKeyDown={key}
      >
        {mode === 'side' ? (
          [before, after].map((drawing, i) => (
            <figure key={i}>
              {sheet(i as 0 | 1)}
              <figcaption>{drawing.name}</figcaption>
            </figure>
          ))
        ) : mode === 'difference' ? (
          <figure>
            {sheet(1, true)}
            <figcaption>
              Gris : métal commun · hachures bleues et + : ajouté · points rouges et − : retiré, de {before.name} à{' '}
              {after.name}
            </figcaption>
          </figure>
        ) : (
          <figure style={{ '--split': `${split}%` } as CSSProperties}>
            {sheet(0)}
            <div className="compared-over">{sheet(1)}</div>
            {/* The slider under the drawing does the same from the keyboard. */}
            <div
              className="compared-split"
              aria-hidden="true"
              onPointerDown={(event) => {
                if (event.button === 0) event.currentTarget.setPointerCapture(event.pointerId);
              }}
              onPointerMove={(event) => {
                if (!event.currentTarget.hasPointerCapture(event.pointerId)) return;
                const { left, width } = event.currentTarget.parentElement!.getBoundingClientRect();
                setSplit(Math.min(100, Math.max(0, ((event.clientX - left) / width) * 100)));
              }}
            />
            <figcaption>
              <span>{before.name}</span>
              <span>{after.name}</span>
            </figcaption>
          </figure>
        )}
      </div>
      {mode === 'swipe' && (
        <label className="compared-range">
          <span>
            Position du volet : {before.name} à gauche, {after.name} à droite
          </span>
          <input type="range" min={0} max={100} value={split} onChange={(e) => setSplit(Number(e.target.value))} />
        </label>
      )}
      <p className="helper compared-readout">
        {pointer
          ? `X ${place(pointer.x)} · Y ${place(pointer.y)} mm, au même endroit sur les deux dessins`
          : 'Cadrage et échelle communs. Glissez pour déplacer les deux dessins ensemble.'}
      </p>
    </section>
  );
}
