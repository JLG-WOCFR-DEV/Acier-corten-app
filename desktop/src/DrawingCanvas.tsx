import {
  Suspense,
  lazy,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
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
import { screenToPanel, viewedFrame } from './panelCoordinates';
import PanelDrawing from './PanelDrawing';
import { nudge } from './correctionGesture';
import { number } from './workbench/display';
import FindingMarkers from './FindingMarkers';
import { readableRadius } from './findingPlaces';
import DrawingToolbar, { type DrawingActions, type LayerChoice } from './DrawingToolbar';
import type { PlanContent } from './PlanOverlay';
import { findingSummary, type PlanLayers } from './planLayers';
import { keepDrawing, resizeDrawing, restoreDrawing, type KeptDrawing } from './workspaceMemory';
import './drawingTools.css';

// The layers and the magnifier come after the drawing: kept out of the first screen.
const PlanOverlay = lazy(() => import('./PlanOverlay'));
const PlanLegend = lazy(() => import('./PlanOverlay').then((module) => ({ default: module.PlanLegend })));
const JunctionLoupe = lazy(() => import('./JunctionLoupe'));
type Finding = { position_mm?: number[] | null; [key: string]: unknown };
const LOCATE_ZOOM = 2.5;
/** The row a finding was located from, while its list is on screen. */
const listedFinding = () => {
  const row = document.querySelector<HTMLElement>('.inspection button.finding.focused');
  return row?.getClientRects().length ? row : null;
};
/** What the plan shows over the metal, and the menu that chooses it. */
export type PlanView = {
  layers: PlanLayers;
  content: PlanContent;
  choices: LayerChoice[];
  onHideLoupe: () => void;
};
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
  drawings,
  place = '',
  plan,
}: {
  width: number;
  height: number;
  panel: number;
  findings: Finding[];
  onFinding: (finding: Finding | null) => void;
  selectedFinding?: Finding | null;
  /** Asked for from a list: a new object at each request, even for the same finding. */
  locateRequest?: { value: unknown } | null;
  children: ReactNode;
  correctionOverlay: (viewport: DrawingViewport) => ReactNode;
  correctionsActive: boolean;
  onLeaveCorrection: () => void;
  actions?: DrawingActions;
  /** Where this drawing finds its zoom and centre again, under `place`. */
  drawings?: Map<string, KeptDrawing>;
  place?: string;
  plan?: PlanView;
}) {
  const planId = useId();
  const plate = useRef<HTMLDivElement>(null);
  const [panelWidth, panelHeight] = [width, height];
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
  const [kept] = useState(() => drawings?.get(place));
  const pickedHere = useRef(kept?.located ?? null);
  const answered = useRef(kept?.answered ?? null);
  const [pixels, setPixels] = useState({ perMm: 0, rem: 0 });
  const plateSize = useRef<{ width: number; height: number } | null>(null);
  useLayoutEffect(() => {
    const node = plate.current!;
    const measure = () => {
      const { width, height } = node.getBoundingClientRect();
      const perMm = Math.min(width / panelWidth, height / panelHeight),
        rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
      setPixels((known) => (known.perMm === perMm && known.rem === rem ? known : { perMm, rem }));
      const before = plateSize.current;
      if (!width || !height || (before?.width === width && before.height === height)) return;
      const size = { width, height };
      plateSize.current = size;
      if (before) setViewport((current) => resizeDrawing(current, before, size));
      else if (kept) setViewport(restoreDrawing(kept, size));
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(node);
    return () => observer.disconnect();
  }, [kept, panelWidth, panelHeight]);
  // The numbers follow the size of the interface, even on a small drawing.
  const least = readableRadius(pixels.perMm * viewport.zoom, pixels.rem);
  useEffect(() => {
    const position = selectedFinding?.position_mm;
    const asked =
      !!locateRequest &&
      locateRequest !== answered.current &&
      locateRequest.value === selectedFinding &&
      !!plate.current;
    if (!asked && selectedFinding === pickedHere.current) return;
    setScrolledFromList(false);
    if (asked) answered.current = locateRequest;
    if (!selectedFinding || !plate.current) return;
    if (!position || position.length !== 2 || !position.every(Number.isFinite)) return;
    const rect = plate.current.getBoundingClientRect();
    drag.current = null;
    setViewport((current) =>
      centreOn(
        { x: position[0], y: position[1] },
        width,
        height,
        rect.width,
        rect.height,
        Math.max(current.zoom, LOCATE_ZOOM),
      ),
    );
    pickedHere.current = selectedFinding;
    if (!asked || !rect.width) return;
    // The finding is now at the centre of the plate, which a large interface may leave above the list, off screen.
    const shown = document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2);
    if (plate.current.contains(shown)) return;
    plate.current.scrollIntoView({ block: 'center', inline: 'nearest' });
    setScrolledFromList(!!listedFinding());
  }, [selectedFinding, locateRequest, width, height]);
  useEffect(() => {
    if (plateSize.current)
      drawings?.set(place, keepDrawing(viewport, plateSize.current, pickedHere.current, answered.current));
  }, [drawings, place, viewport, selectedFinding, locateRequest]);
  function returnToList() {
    const row = listedFinding();
    row?.scrollIntoView({ block: 'center' });
    row?.focus({ preventScroll: true });
    setScrolledFromList(false);
  }
  function pick(finding: Finding | null) {
    setScrolledFromList(false);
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
    return screenToPanel(event.clientX, event.clientY, viewedFrame(frame()), panel);
  }
  function select(point: DrawingPoint) {
    setCursor(point);
    const finding = nearestFinding(findings, point, width, height);
    pick(finding);
    setNote(finding ? '' : 'Aucune observation à cet endroit.');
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
  const selectedIndex = selectedFinding ? findings.indexOf(selectedFinding) : -1;
  const located = selectedIndex >= 0 && selectedFinding!.position_mm?.length === 2;
  const metalSvg = plan?.content.metalSvg;
  // A correction in progress, or a hidden layer, leaves the chosen finding alone on the plan.
  const only = plan && (!plan.layers.risk || tool === 'correction') ? (selectedFinding ?? null) : undefined;
  const loupe =
    plan?.layers.loupe && located && metalSvg && tool !== 'correction' ? (
      <Suspense fallback={null}>
        {' '}
        <JunctionLoupe
          finding={selectedFinding!}
          index={selectedIndex}
          metalSvg={metalSvg}
          width={width}
          height={height}
          viewport={viewport}
          mono={plan.layers.mono}
          onMeasure={actions ? () => chooseTool('measure') : undefined}
          onClose={plan.onHideLoupe}
        />
      </Suspense>
    ) : null;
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
          layers={plan?.choices}
        />
      )}
      <PanelDrawing
        width={width}
        height={height}
        tool={tool}
        viewport={viewport}
        plate={plate}
        interactive={!!actions}
        aside={loupe}
      >
        {children}
        {plan && (
          <Suspense fallback={null}>
            {' '}
            <PlanOverlay
              id={planId}
              width={width}
              height={height}
              zoom={viewport.zoom}
              least={least}
              layers={plan.layers}
              content={plan.content}
              selected={selectedFinding}
            />
          </Suspense>
        )}
        {actions && tool !== 'correction' && (
          <div
            ref={interaction}
            className={`drawing-interaction tool-${tool}`}
            tabIndex={0}
            role="application"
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
              data-mono={plan?.layers.mono || undefined}
              viewBox={`0 0 ${width} ${height}`}
              aria-label="Carte des observations du panneau"
            >
              <FindingMarkers
                findings={findings}
                only={only}
                width={width}
                height={height}
                zoom={viewport.zoom}
                least={least}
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
      </PanelDrawing>
      {actions && (
        <div className="drawing-notes">
          <div className="drawing-instructions" id="drawing-instructions" role="status" aria-live="polite">
            {measurement
              ? `${number(measuredDistance(measurement.start, measurement.end), 5)} mm${measurement.complete ? '' : ' · Choisissez le second point.'}`
              : note ||
                (tool === 'pan'
                  ? 'Glissez pour déplacer. Flèches au clavier.'
                  : tool === 'measure'
                    ? 'Deux points pour mesurer. Au clavier : Entrée, flèches, Entrée.'
                    : tool === 'correction'
                      ? actions.bridgeActive
                        ? 'Glissez entre deux bords pour proposer un pont. Alt permet de placer un point libre.'
                        : 'Tracez la correction ; elle restera une proposition.'
                      : selectedIndex >= 0
                        ? findingSummary(selectedFinding!, selectedIndex)
                        : 'Sélectionnez une observation. Au clavier : flèches puis Entrée.')}
          </div>
          {plan && (
            <Suspense fallback={null}>
              <PlanLegend id={planId} layers={plan.layers} content={plan.content} only={only} />
            </Suspense>
          )}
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
