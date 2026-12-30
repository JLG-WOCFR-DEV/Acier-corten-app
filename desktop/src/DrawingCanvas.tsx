import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
  type PointerEvent,
  type KeyboardEvent,
} from 'react';
import {
  INITIAL_VIEWPORT,
  centreOn,
  measuredDistance,
  nearestFinding,
  zoomDrawing,
  type DrawingPoint,
  type DrawingTool,
  type DrawingViewport,
} from './drawingTools';
import { screenToPanel } from './panelCoordinates';
import { nudge } from './correctionGesture';
import { number } from './workbench/display';
import FindingMarkers from './FindingMarkers';
import DrawingToolbar, { type DrawingActions } from './DrawingToolbar';
import './drawingTools.css';

type Finding = { position_mm?: number[] | null; [key: string]: unknown };
const LOCATE_ZOOM = 2.5;
const listedFinding = () => document.querySelector<HTMLElement>('.inspection button.finding.focused');
export default function DrawingCanvas({
  width,
  height,
  panel,
  findings,
  onFinding,
  selectedFinding,
  locateRequest,
  children,
  correctionOverlay,
  correctionsActive,
  onLeaveCorrection,
  actions,
}: {
  width: number;
  height: number;
  panel: number;
  findings: Finding[];
  onFinding: (finding: Finding | null) => void;
  selectedFinding?: Finding | null;
  /** A new object at each choice, even of the same finding; `reveal` when it comes from a list. */
  locateRequest?: { reveal?: boolean } | null;
  children: ReactNode;
  correctionOverlay: (viewport: DrawingViewport) => ReactNode;
  correctionsActive: boolean;
  onLeaveCorrection: () => void;
  actions?: DrawingActions;
}) {
  const plate = useRef<HTMLDivElement>(null);
  const interaction = useRef<HTMLDivElement>(null);
  const [viewport, setViewport] = useState(INITIAL_VIEWPORT);
  const [tool, setTool] = useState<DrawingTool>('select');
  const [cursor, setCursor] = useState<DrawingPoint>({ x: width / 2, y: height / 2 });
  const [measurement, setMeasurement] = useState<{ start: DrawingPoint; end: DrawingPoint; complete: boolean } | null>(
    null,
  );
  const drag = useRef<{ id: number; x: number; y: number; initial: DrawingViewport } | null>(null);
  const measuring = useRef<number | null>(null);
  const [note, setNote] = useState('');
  const [scrolledFromList, setScrolledFromList] = useState(false);
  // A finding picked on the drawing is already in view; one picked from the list ("Localiser") is brought to it.
  const pickedHere = useRef<Finding | null>(null);
  useEffect(() => {
    const position = selectedFinding?.position_mm;
    const picked = pickedHere.current;
    pickedHere.current = null;
    setScrolledFromList(false);
    if (!selectedFinding || selectedFinding === picked || !plate.current) return;
    if (!position || position.length !== 2 || !position.every(Number.isFinite)) return;
    const { clientWidth, clientHeight } = plate.current;
    drag.current = null;
    setViewport((current) =>
      centreOn(
        { x: position[0], y: position[1] },
        width,
        height,
        clientWidth,
        clientHeight,
        Math.max(current.zoom, LOCATE_ZOOM),
      ),
    );
    if (!locateRequest?.reveal) return;
    // The finding is now at the centre of the plate, which a large interface may leave above the list, off screen.
    const rect = plate.current.getBoundingClientRect();
    const shown = document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2);
    if (!rect.width || plate.current.contains(shown)) return;
    plate.current.scrollIntoView({ block: 'center', inline: 'nearest' });
    setScrolledFromList(!!listedFinding());
  }, [selectedFinding, locateRequest, width, height]);
  function returnToList() {
    const row = listedFinding();
    row?.scrollIntoView({ block: 'center' });
    row?.focus({ preventScroll: true });
    setScrolledFromList(false);
  }
  function pick(finding: Finding | null) {
    pickedHere.current = finding;
    onFinding(finding);
  }
  useEffect(() => {
    setTool((current) => (correctionsActive ? 'correction' : current === 'correction' ? 'select' : current));
    measuring.current = null;
    drag.current = null;
    setMeasurement(null);
    setNote('');
  }, [correctionsActive]);
  function chooseTool(next: DrawingTool) {
    drag.current = null;
    measuring.current = null;
    setMeasurement(null);
    setNote('');
    setTool(next);
    if (next !== 'correction') onLeaveCorrection();
  }
  function frame() {
    // The interaction layer, not the plate: its border is not part of the drawing.
    const rect = interaction.current!.getBoundingClientRect();
    return {
      left: rect.left,
      top: rect.top,
      width: rect.width,
      height: rect.height,
      panelWidthMm: width,
      panelHeightMm: height,
      ...viewport,
    };
  }
  function locate(event: PointerEvent) {
    return screenToPanel(event.clientX, event.clientY, frame(), panel);
  }
  function select(point: DrawingPoint) {
    setCursor(point);
    const finding = nearestFinding(findings, point, width, height);
    pick(finding);
    setNote(finding ? 'Observation sélectionnée.' : 'Aucune observation à cet endroit.');
  }
  function release(event: PointerEvent) {
    if (event.currentTarget.hasPointerCapture(event.pointerId))
      event.currentTarget.releasePointerCapture(event.pointerId);
  }
  function down(event: PointerEvent<HTMLDivElement>) {
    if (event.button !== 0) return;
    event.currentTarget.focus();
    if (tool === 'pan') {
      drag.current = { id: event.pointerId, x: event.clientX, y: event.clientY, initial: viewport };
      event.currentTarget.setPointerCapture(event.pointerId);
      return;
    }
    const point = locate(event);
    if (!point) return;
    setCursor(point);
    setNote('');
    if (tool === 'select') select(point);
    if (tool === 'measure') {
      // Both a drag and two clicks are supported; neither writes to the project.
      if (measurement && !measurement.complete && measuring.current === null) {
        setMeasurement({ ...measurement, end: point, complete: true });
      } else {
        setMeasurement({ start: point, end: point, complete: false });
        measuring.current = event.pointerId;
        event.currentTarget.setPointerCapture(event.pointerId);
      }
    }
  }
  function move(event: PointerEvent<HTMLDivElement>) {
    const held = drag.current;
    if (held && held.id === event.pointerId) {
      setViewport({
        ...held.initial,
        panX: held.initial.panX + event.clientX - held.x,
        panY: held.initial.panY + event.clientY - held.y,
      });
      return;
    }
    if (tool === 'measure' && measurement && !measurement.complete) {
      const point = locate(event);
      if (point) {
        setCursor(point);
        setMeasurement({ ...measurement, end: point });
      }
    }
  }
  function up(event: PointerEvent<HTMLDivElement>) {
    if (drag.current?.id === event.pointerId) {
      drag.current = null;
      release(event);
      return;
    }
    if (measuring.current !== event.pointerId) return;
    measuring.current = null;
    const point = locate(event);
    if (!point) {
      setMeasurement(null);
      setNote('Mesure annulée : point hors du panneau.');
    } else if (measurement && measuredDistance(measurement.start, point) > 0.001)
      setMeasurement({ ...measurement, end: point, complete: true });
    release(event);
  }
  function cancel() {
    if (drag.current) setViewport(drag.current.initial);
    drag.current = null;
    measuring.current = null;
    setMeasurement(null);
    setNote('Geste annulé.');
  }
  function zoom(factor: number) {
    cancel();
    setNote('');
    setViewport((current) => zoomDrawing(current, factor));
  }
  function reset() {
    cancel();
    setNote('');
    setViewport(INITIAL_VIEWPORT);
  }
  function key(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Escape') {
      event.preventDefault();
      cancel();
      return;
    }
    if (event.key === '+' || event.key === '=' || event.key === '-') {
      event.preventDefault();
      zoom(event.key === '-' ? 0.8 : 1.25);
      return;
    }
    if (event.key === '0') {
      event.preventDefault();
      reset();
      return;
    }
    if (tool === 'pan') {
      const delta = { ArrowLeft: [-20, 0], ArrowRight: [20, 0], ArrowUp: [0, -20], ArrowDown: [0, 20] }[event.key];
      if (delta) {
        event.preventDefault();
        setViewport((current) => ({ ...current, panX: current.panX + delta[0], panY: current.panY + delta[1] }));
      }
      return;
    }
    const moved = nudge(cursor, event.key, event.shiftKey ? 10 : 1, width, height);
    if (moved) {
      event.preventDefault();
      setCursor(moved);
      if (tool === 'measure' && measurement && !measurement.complete) setMeasurement({ ...measurement, end: moved });
    }
    if (event.key === 'Enter') {
      event.preventDefault();
      if (tool === 'select') select(cursor);
      if (tool === 'measure')
        setMeasurement(
          measurement && !measurement.complete
            ? { ...measurement, end: cursor, complete: true }
            : { start: cursor, end: cursor, complete: false },
        );
    }
  }
  const transform = `translate(${viewport.panX}px, ${viewport.panY}px) scale(${viewport.zoom})`;
  return (
    <>
      {actions && (
        <DrawingToolbar
          tool={tool}
          viewport={viewport}
          onTool={chooseTool}
          onZoom={zoom}
          onFrame={reset}
          actions={actions}
        />
      )}
      <div className="drawing" data-drawing-tool={tool} data-drawing-zoom={viewport.zoom}>
        <div className="plate-frame" style={{ '--plate-aspect': width / height } as CSSProperties}>
          <div className="dimension horizontal">{number(width)} mm</div>
          <div
            ref={plate}
            className={`plate${actions ? ' drawing-viewport' : ''}`}
            style={
              {
                '--plate-transform': transform,
                '--correction-zoom': viewport.zoom,
              } as CSSProperties
            }
          >
            {children}
            {actions && tool !== 'correction' && (
              <div
                ref={interaction}
                className={`drawing-interaction tool-${tool}`}
                tabIndex={0}
                role="group"
                aria-label={
                  tool === 'pan'
                    ? 'Déplacement du dessin'
                    : tool === 'measure'
                      ? 'Mesure sur le panneau'
                      : 'Sélection sur le panneau'
                }
                aria-describedby="drawing-instructions"
                onPointerDown={down}
                onPointerMove={move}
                onPointerUp={up}
                onPointerCancel={cancel}
                onLostPointerCapture={() => {
                  if (drag.current || measuring.current !== null) cancel();
                }}
                onKeyDown={key}
              >
                <svg
                  className="drawing-marks"
                  viewBox={`0 0 ${width} ${height}`}
                  aria-label="Carte des observations du panneau"
                >
                  <FindingMarkers
                    findings={findings}
                    width={width}
                    height={height}
                    onSelect={pick}
                    selected={selectedFinding}
                  />
                  {measurement && (
                    <>
                      <line
                        x1={measurement.start.x}
                        y1={measurement.start.y}
                        x2={measurement.end.x}
                        y2={measurement.end.y}
                      />
                      <circle cx={measurement.start.x} cy={measurement.start.y} r={Math.max(width, height) / 100} />
                      <circle cx={measurement.end.x} cy={measurement.end.y} r={Math.max(width, height) / 100} />
                    </>
                  )}
                  {(tool === 'measure' || tool === 'select') && (
                    <circle className="drawing-cursor" cx={cursor.x} cy={cursor.y} r={Math.max(width, height) / 80} />
                  )}
                </svg>
              </div>
            )}
            {tool === 'correction' && correctionOverlay(viewport)}
          </div>
          <div className="dimension vertical">{number(height)} mm</div>
        </div>
        <div className="axis">
          X → · Y ↓<br />
          <small>Repère du dessin</small>
        </div>
      </div>
      {actions && (
        <div className="drawing-instructions" id="drawing-instructions" role="status" aria-live="polite">
          {measurement
            ? `${number(measuredDistance(measurement.start, measurement.end), 5)} mm${measurement.complete ? '' : ' · Choisissez le second point.'}`
            : note ||
              (tool === 'pan'
                ? 'Glissez pour déplacer. Flèches au clavier.'
                : tool === 'measure'
                  ? 'Deux points pour mesurer. Au clavier : Entrée, flèches, Entrée.'
                  : tool === 'correction'
                    ? 'Tracez la correction ; elle restera une proposition.'
                    : 'Sélectionnez une observation. Au clavier : flèches puis Entrée.')}
        </div>
      )}
      {scrolledFromList && (
        <button type="button" className="drawing-return" onClick={returnToList}>
          Retour à la liste
        </button>
      )}
    </>
  );
}
