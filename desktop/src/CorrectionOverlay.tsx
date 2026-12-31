import { operationIssue, type Issue } from './actionableError';
import IssueNotice from './IssueNotice';
import { useEffect, useMemo, useRef, useState } from 'react';
import { createNativeWorkerTransport } from './services/nativeWorker';
import { createCorrectionPreviewSession } from './services/correctionPreview';
import type { WorkerTransport } from './workerSession';
import { IconButton } from './ActionIcon';
import { drawingScale, screenToPanel, viewedFrame } from './panelCoordinates';
import { bridgeContours, snapBridgePoint } from './bridgeSnap';
import { finishDrag, gestureContext, nudge } from './correctionGesture';
import type { DrawingViewport } from './drawingTools';
import type { ReadonlyZone } from './protectedZones';

type Data = Record<string, any>;
type Point = { x: number; y: number; snapped?: boolean };
type Points = { x: number; y: number; x2: number; y2: number; width: number; radius: number; amount: number };
export default function CorrectionOverlay({
  width,
  height,
  panel,
  path,
  revision,
  previewIdentity,
  baseSvg,
  previewTransport,
  viewport,
  correction,
  points,
  protectedZones,
  bridgeWidth,
  radius,
  amount,
  native,
  busy,
  onPreview,
  onCommit,
  onPoints,
}: {
  width: number;
  height: number;
  panel: number;
  path: string;
  revision: string;
  previewIdentity?: string;
  baseSvg?: string;
  previewTransport?: WorkerTransport;
  viewport?: DrawingViewport;
  correction: string;
  points: Points;
  protectedZones?: readonly ReadonlyZone[];
  bridgeWidth: number;
  radius: number;
  amount: number;
  native: boolean;
  busy: boolean;
  onPreview: (value: Data | null) => void;
  onCommit: (parameters: Data) => void;
  onPoints: (points: Partial<Points>) => void;
}) {
  const host = useRef<HTMLDivElement>(null),
    timer = useRef<number | undefined>(undefined),
    dropped = useRef(false),
    committed = useRef<string | null>(null);
  const preview = useRef(onPreview);
  preview.current = onPreview;
  const service = useRef<ReturnType<typeof createCorrectionPreviewSession> | null>(null);
  const [zoom, setZoom] = useState(1),
    [pan, setPan] = useState({ x: 0, y: 0 }),
    [draft, setDraft] = useState<Point | null>(null),
    [end, setEnd] = useState<Point | null>(null),
    [note, setNote] = useState(''),
    [issue, setIssue] = useState<Issue | null>(null);
  const contours = useMemo(
    () => (correction === 'bridge' && baseSvg ? bridgeContours(baseSvg) : []),
    [correction, baseSvg],
  );
  const pointer = useRef<{ id: number; movingStart: boolean; clientX: number; clientY: number } | null>(null);
  const context = JSON.stringify([
    gestureContext(path, panel, correction),
    revision,
    width,
    height,
    previewIdentity,
    viewport,
    protectedZones ?? [],
  ]);
  const currentContext = useRef(context);
  currentContext.current = context;
  function drop(message = '') {
    pointer.current = null;
    dropped.current = true;
    window.clearTimeout(timer.current);
    service.current?.invalidate();
    setDraft(null);
    setEnd(null);
    preview.current(null);
    setNote(message);
    setIssue(null);
  }
  useEffect(() => {
    if (!native) return;
    const mounted = createCorrectionPreviewSession(
      previewTransport ?? createNativeWorkerTransport(),
      (value, error, request) => {
        if (request.identity !== currentContext.current) return;
        preview.current(value);
        setNote('');
        setIssue(error ? operationIssue(error) : null);
      },
    );
    service.current = mounted;
    return () => {
      window.clearTimeout(timer.current);
      mounted.dispose();
      if (service.current === mounted) service.current = null;
    };
  }, [native, previewTransport]);
  useEffect(() => {
    drop();
    committed.current = null;
  }, [context]);
  useEffect(() => {
    service.current?.pause(busy);
    if (busy && pointer.current) drop();
    else if (busy) preview.current(null);
  }, [busy, native, previewTransport]);
  useEffect(() => {
    if (!draft) return;
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.preventDefault();
        drop('Geste annulé.');
      }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [draft]);
  useEffect(() => {
    if (viewport) return;
    const plate = host.current?.parentElement;
    if (!plate) return;
    plate.style.setProperty('--plate-transform', `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`);
    plate.style.setProperty('--correction-zoom', String(zoom));
    return () => {
      plate.style.removeProperty('--plate-transform');
      plate.style.removeProperty('--correction-zoom');
    };
  }, [zoom, pan, !!viewport]);
  function frame() {
    const rect = host.current!.getBoundingClientRect();
    return {
      left: rect.left,
      top: rect.top,
      width: rect.width,
      height: rect.height,
      panelWidthMm: width,
      panelHeightMm: height,
      zoom: viewport?.zoom ?? zoom,
      panX: viewport?.panX ?? pan.x,
      panY: viewport?.panY ?? pan.y,
    };
  }
  function locate(event: React.PointerEvent) {
    const box = frame();
    // The main plan shows the zoomed panel in its whole area; a plate with its own tools stays cut at its frame.
    const point = screenToPanel(event.clientX, event.clientY, viewport ? viewedFrame(box) : box, panel);
    if (!point || correction !== 'bridge' || event.altKey) return point;
    return snapBridgePoint(point, contours, 8 / (drawingScale(box.width, box.height, width, height) * box.zoom));
  }
  function parameters(point: Point, other = point) {
    return {
      start: [point.x, point.y],
      end: [other.x, other.y],
      center: [point.x, point.y],
      width_mm: bridgeWidth,
      radius_mm: radius,
      amount_mm: amount,
    };
  }
  function schedule(value: Data) {
    if (!native || !revision) {
      setNote(native ? 'Préparez le dessin pour voir la correction.' : 'Aperçu disponible dans l’application native.');
      return;
    }
    window.clearTimeout(timer.current);
    service.current?.supersede();
    preview.current(null);
    timer.current = window.setTimeout(() => {
      if (currentContext.current !== context) return;
      service.current?.request({
        revision,
        identity: context,
        payload: {
          operation: 'preview_correction',
          path,
          panel,
          correction,
          parameters: value,
          ...(protectedZones?.length ? { preserved_zones: protectedZones } : {}),
        },
      });
    }, 80);
  }
  function down(event: React.PointerEvent) {
    if (event.button !== 0 || busy || pointer.current) return;
    const target = event.target as Element;
    if (
      target.closest('.correction-tools, .correction-issue') ||
      (correction !== 'bridge' && target.closest('.correction-handle'))
    )
      return;
    const point = locate(event);
    if (!point) {
      setNote('Point hors du panneau : aucune correction créée.');
      preview.current(null);
      return;
    }
    dropped.current = false;
    committed.current = null;
    setNote('');
    setIssue(null);
    const handle = correction === 'bridge' ? target.closest('[data-endpoint]')?.getAttribute('data-endpoint') : null;
    pointer.current = {
      id: event.pointerId,
      movingStart: handle === 'start',
      clientX: event.clientX,
      clientY: event.clientY,
    };
    setDraft(handle === 'end' ? { x: points.x, y: points.y } : point);
    setEnd(handle === 'start' ? { x: points.x2, y: points.y2 } : point);
    event.currentTarget.setPointerCapture(event.pointerId);
    if (correction !== 'bridge') schedule(parameters(point));
  }
  function move(event: React.PointerEvent) {
    if (!draft || !end || pointer.current?.id !== event.pointerId || correction !== 'bridge' || dropped.current) return;
    const point = locate(event);
    if (!point) {
      setNote('Le geste sort du panneau.');
      return;
    }
    setNote('');
    if (pointer.current.movingStart) {
      setDraft(point);
      schedule(parameters(point, end));
    } else {
      setEnd(point);
      schedule(parameters(draft, point));
    }
  }
  function up(event: React.PointerEvent) {
    if (!draft || !end || pointer.current?.id !== event.pointerId) return;
    const { movingStart, clientX, clientY } = pointer.current;
    if (correction === 'bridge' && Math.hypot(event.clientX - clientX, event.clientY - clientY) < 2) {
      drop();
      return;
    }
    pointer.current = null;
    const point = locate(event);
    window.clearTimeout(timer.current);
    const decision = finishDrag(dropped.current, !!draft && !!point);
    dropped.current = false;
    setDraft(null);
    setEnd(null);
    if (decision !== 'commit' || !point || committed.current) {
      service.current?.invalidate();
      preview.current(null);
      return;
    }
    const value = parameters(correction === 'bridge' && !movingStart ? draft : point, movingStart ? end : point);
    if (correction === 'bridge' && value.start[0] === value.end[0] && value.start[1] === value.end[1]) {
      drop('Choisissez deux points distincts pour le pont.');
      return;
    }
    onPoints(
      correction === 'bridge'
        ? { x: value.start[0], y: value.start[1], x2: value.end[0], y2: value.end[1] }
        : { x: value.center[0], y: value.center[1] },
    );
    if (native && !busy) {
      service.current?.invalidate();
      preview.current(null);
      committed.current = JSON.stringify(value);
      onCommit(value);
    } else schedule(value);
  }
  function onHandleKey(event: React.KeyboardEvent, which: 'start' | 'end' | 'center') {
    if (event.key === 'Escape') {
      event.preventDefault();
      drop('Geste annulé.');
      return;
    }
    if (event.key === 'Enter') {
      event.preventDefault();
      if (!native || busy) return;
      const value = {
        start: [points.x, points.y],
        end: [points.x2, points.y2],
        center: [points.x, points.y],
        width_mm: bridgeWidth,
        radius_mm: radius,
        amount_mm: amount,
      };
      const identity = JSON.stringify(value);
      if (committed.current === identity) return;
      service.current?.invalidate();
      preview.current(null);
      window.clearTimeout(timer.current);
      committed.current = identity;
      onCommit(value);
      return;
    }
    const current = which === 'end' ? { x: points.x2, y: points.y2 } : { x: points.x, y: points.y };
    const moved = nudge(current, event.key, event.shiftKey ? 10 : 1, width, height);
    if (!moved) return;
    event.preventDefault();
    onPoints(which === 'end' ? { x2: moved.x, y2: moved.y } : { x: moved.x, y: moved.y });
    const value = {
      start: which === 'end' ? [points.x, points.y] : [moved.x, moved.y],
      end: which === 'end' ? [moved.x, moved.y] : [points.x2, points.y2],
      center: [moved.x, moved.y],
      width_mm: bridgeWidth,
      radius_mm: radius,
      amount_mm: amount,
    };
    schedule(value);
  }
  const start = draft ?? { x: points.x, y: points.y },
    arrival = end ?? { x: points.x2, y: points.y2 };
  // The same size on screen at every zoom: enlarged with the plan, the handles hid the bridge they hold.
  const mark = Math.max(width, height) / 45 / (viewport?.zoom ?? zoom);
  return (
    <div
      ref={host}
      className="correction-overlay"
      onPointerDown={down}
      onPointerMove={move}
      onPointerUp={up}
      onPointerCancel={(event) => {
        if (pointer.current?.id === event.pointerId) drop('Geste annulé.');
      }}
      onLostPointerCapture={(event) => {
        if (pointer.current?.id === event.pointerId) drop('Geste annulé.');
      }}
    >
      {!viewport && (
        <div className="correction-tools" onPointerDown={(event) => event.stopPropagation()}>
          <IconButton icon="zoomIn" label="Agrandir" onClick={() => setZoom((value) => Math.min(6, value * 1.25))} />
          <IconButton icon="zoomOut" label="Réduire" onClick={() => setZoom((value) => Math.max(0.5, value / 1.25))} />
          <IconButton
            icon="moveRight"
            label="Déplacer à droite"
            onClick={() => setPan((value) => ({ x: value.x + 20, y: value.y }))}
          />
          <IconButton
            icon="frame"
            label="Recentrer"
            onClick={() => {
              setZoom(1);
              setPan({ x: 0, y: 0 });
            }}
          />
        </div>
      )}
      <svg
        className="correction-handles"
        viewBox={`0 0 ${width} ${height}`}
        role="group"
        aria-label="Poignées de correction"
      >
        {correction === 'bridge' && (
          <line
            className="bridge-footprint"
            x1={start.x}
            y1={start.y}
            x2={arrival.x}
            y2={arrival.y}
            strokeWidth={bridgeWidth}
            strokeLinecap="square"
          />
        )}
        {correction === 'thicken' && <circle className="zone" cx={start.x} cy={start.y} r={radius} />}
        <circle
          className="correction-handle"
          tabIndex={0}
          role="button"
          aria-label={
            correction === 'bridge' ? 'Départ du pont' : correction === 'thicken' ? 'Centre de la zone' : 'Évidement'
          }
          data-endpoint="start"
          data-snapped={draft?.snapped || undefined}
          cx={start.x}
          cy={start.y}
          r={mark}
          onKeyDown={(event) => onHandleKey(event, 'start')}
        />
        {correction === 'bridge' && (
          <circle
            className="correction-handle"
            tabIndex={0}
            role="button"
            aria-label="Arrivée du pont"
            data-endpoint="end"
            data-snapped={end?.snapped || undefined}
            cx={arrival.x}
            cy={arrival.y}
            r={mark}
            onKeyDown={(event) => onHandleKey(event, 'end')}
          />
        )}
        {correction === 'bridge' && (
          <text
            x={(start.x + arrival.x) / 2}
            y={(start.y + arrival.y) / 2 - Math.max(bridgeWidth / 2, mark) - mark / 2}
            fontSize={mark * 1.2}
            strokeWidth={mark / 3}
          >
            {bridgeWidth} mm
          </text>
        )}
      </svg>
      {note && <p role="alert">{note}</p>}
      {issue && (
        <div className="correction-issue">
          <IssueNotice alert issue={issue} />
        </div>
      )}
    </div>
  );
}
