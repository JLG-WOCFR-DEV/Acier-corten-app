import { outlineSegments, snapToOutline } from './outlineSnap';
import { operationIssue, type Issue } from './actionableError';
import IssueNotice from './IssueNotice';
import { useEffect, useMemo, useRef, useState } from 'react';
import { createNativeWorkerTransport } from './services/nativeWorker';
import { createCorrectionPreviewSession } from './services/correctionPreview';
import type { WorkerTransport } from './workerSession';
import { IconButton } from './ActionIcon';
import { drawingScale, screenToPanel } from './panelCoordinates';
import { finishDrag, gestureContext, nudge } from './correctionGesture';
import type { DrawingViewport } from './drawingTools';

type Data = Record<string, any>;
type Point = { x: number; y: number };
type Points = { x: number; y: number; x2: number; y2: number; width: number; radius: number; amount: number };
export default function CorrectionOverlay({
  width,
  height,
  panel,
  path,
  revision,
  outlineSvg,
  previewIdentity,
  previewTransport,
  viewport,
  correction,
  points,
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
  outlineSvg?: string;
  previewIdentity?: string;
  previewTransport?: WorkerTransport;
  viewport?: DrawingViewport;
  correction: string;
  points: Points;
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
  const context = JSON.stringify([
    gestureContext(path, panel, correction),
    revision,
    width,
    height,
    previewIdentity,
    viewport,
  ]);
  const currentContext = useRef(context);
  currentContext.current = context;
  function drop(message = '') {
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
    if (busy) preview.current(null);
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
  const edges = useMemo(
    () => (correction === 'bridge' && outlineSvg ? outlineSegments(outlineSvg) : []),
    [correction, outlineSvg],
  );
  function locate(event: React.PointerEvent) {
    const bounds = frame();
    const point = screenToPanel(event.clientX, event.clientY, bounds, panel);
    if (!point || !edges.length) return point;
    const snapped = snapToOutline(
      point,
      edges,
      8 / (drawingScale(bounds.width, bounds.height, width, height) * bounds.zoom),
    );
    return { ...point, ...snapped, mechanicalY: height - snapped.y };
  }
  function parameters(point: Point, other = point) {
    return {
      start: [draft?.x ?? point.x, draft?.y ?? point.y],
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
        payload: { operation: 'preview_correction', path, panel, correction, parameters: value },
      });
    }, 80);
  }
  function down(event: React.PointerEvent) {
    if (event.button !== 0) return;
    if ((event.target as HTMLElement).closest('.correction-tools, .correction-handle')) return;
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
    setDraft(point);
    setEnd(point);
    event.currentTarget.setPointerCapture(event.pointerId);
    if (correction !== 'bridge') schedule(parameters(point));
  }
  function move(event: React.PointerEvent) {
    if (!draft || correction !== 'bridge' || dropped.current) return;
    const point = locate(event);
    if (!point) {
      setNote('Le geste sort du panneau.');
      return;
    }
    setNote('');
    setEnd(point);
    schedule(parameters(draft, point));
  }
  function up(event: React.PointerEvent) {
    if (!draft) return;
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
    const origin = draft ?? point;
    const value = parameters(correction === 'bridge' ? origin : point, point);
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
  const mark = Math.max(width, height) / 45;
  return (
    <div
      ref={host}
      className="correction-overlay"
      onPointerDown={down}
      onPointerMove={move}
      onPointerUp={up}
      onPointerCancel={() => drop('Geste annulé.')}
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
          <path
            className="bridge-footprint"
            strokeWidth={bridgeWidth}
            d={`M ${start.x} ${start.y} L ${arrival.x} ${arrival.y}`}
          />
        )}
        {correction === 'bridge' && <line x1={start.x} y1={start.y} x2={arrival.x} y2={arrival.y} />}
        {correction === 'thicken' && <circle className="zone" cx={start.x} cy={start.y} r={radius} />}
        <circle
          className="correction-handle"
          tabIndex={0}
          role="button"
          aria-label={
            correction === 'bridge' ? 'Départ du pont' : correction === 'thicken' ? 'Centre de la zone' : 'Évidement'
          }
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
            cx={arrival.x}
            cy={arrival.y}
            r={mark}
            onKeyDown={(event) => onHandleKey(event, 'end')}
          />
        )}
        {correction === 'bridge' && (
          <text x={(start.x + arrival.x) / 2} y={(start.y + arrival.y) / 2}>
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
