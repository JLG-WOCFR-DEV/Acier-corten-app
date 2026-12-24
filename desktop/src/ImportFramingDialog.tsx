import { lazy, Suspense, useCallback, useEffect, useId, useMemo, useRef, useState, type PointerEvent } from 'react';
import { ActionIcon, IconButton } from './ActionIcon';
import Field from './workbench/Field';
import PanelFormatSelect from './workbench/PanelFormatSelect';
import IssueNotice from './IssueNotice';
import { operationIssue, parseError } from './actionableError';
import {
  adaptDimensions,
  changeFramingMode,
  fillPlacement,
  fitPlacement,
  frameLayout,
  frameWidth,
  initialFraming,
  initialPlacement,
  moveFraming,
  placeAt,
  resizePlacement,
  type FrameDimensions,
  type FramingOptions,
  type PhotoInput,
} from './importFraming';
import type { Corners } from './straighten';
import {
  estimateGaps,
  gapMarkers,
  gapsReport,
  reachToRequest,
  summarizeGaps,
  type GapRules,
  type MotifGapsTable,
} from './motifGaps';
import { createMotifGapsSession } from './services/motifGaps';
import { createNativeWorkerTransport } from './services/nativeWorker';
import { isNativeDesktop } from './services/desktopService';
import { canvasSize } from './platesPreview';
import type { WorkerTransport } from './workerSession';
import './importFraming.css';
const PlatesPreview3D = lazy(() => import('./PlatesPreview3D'));
const StraightenDialog = lazy(() => import('./StraightenDialog'));

type Input = { width: number; height: number; image: string; invert: boolean; kind?: 'svg' | 'raster' };
type Base = { path: string; updated_utc: string; source_sha256: string };
type Layout = NonNullable<ReturnType<typeof frameLayout>>;
type GapsTable = MotifGapsTable & { thresholds: GapRules };
/** Enough to show where the motif is too tight; more would only slow the gesture. */
const MAX_GAP_MARKERS = 300;
/** How long the placement must stay still before the exact drawing and the 3D preview are brought up to date. */
const SETTLE_MS = 200;
/** Longest side, in pixels, of the bitmap that stands in for an SVG source while it moves. */
const MAX_STAND_IN_SIDE = 2048;

/**
 * A bitmap of an SVG source, drawn once. The browser draws every shape of an SVG `<image>` again each time
 * it moves or changes size, which a dense motif cannot follow; a bitmap only has to be scaled.
 * `null` until it is ready, for an image source (already a bitmap) and when the source cannot be drawn.
 */
function useStandIn(input: Input, side: () => number) {
  const [standIn, setStandIn] = useState<string | null>(null);
  useEffect(() => {
    if (input.kind !== 'svg') return;
    let cancelled = false;
    const image = new Image();
    image.decoding = 'async';
    image.src = input.image;
    image
      .decode()
      .then(() => {
        if (cancelled) return;
        const size = canvasSize(input.width, input.height, Math.min(MAX_STAND_IN_SIDE, Math.max(256, side())));
        const canvas = document.createElement('canvas');
        canvas.width = size.width;
        canvas.height = size.height;
        canvas.getContext('2d')?.drawImage(image, 0, 0, size.width, size.height);
        // A data URL rather than an object URL: nothing to release, and no browser resource outside the services.
        setStandIn(canvas.toDataURL('image/png'));
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
      setStandIn(null);
    };
    // `side` only reads the size of the preview when the bitmap is drawn.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [input.image, input.kind, input.width, input.height]);
  return standIn;
}
type Gesture = {
  id: number;
  x: number;
  y: number;
  options: FramingOptions;
  layout: Layout;
  resize: boolean;
};
const sameRatio = (input: Input, d: FrameDimensions) =>
  Math.abs((input.width / input.height) * (d.panel_height_mm / frameWidth(d)) - 1) < 1e-6;
/** First placement: a drawing already in the plate's proportions fills it as metal; otherwise it is cut out, smaller. */
export function firstPlacement(input: Input, dimensions: FrameDimensions): FramingOptions {
  if (input.kind !== 'svg') return initialFraming();
  return sameRatio(input, dimensions)
    ? { ...initialPlacement(), zoom: 1, motif: 'metal' }
    : { ...initialPlacement(), zoom: 0.6, motif: 'cut' };
}
const mm = (v: number) => (Number.isFinite(v) ? v.toLocaleString('fr-FR', { maximumFractionDigits: 1 }) : '—');
export default function ImportFramingDialog({
  input,
  base,
  dimensions,
  thickness,
  saved,
  busy,
  error,
  gapsTransport,
  photo,
  onClose,
  onApply,
  onStraighten,
}: {
  input: Input;
  base: Base;
  dimensions: FrameDimensions;
  thickness: number;
  saved?: FramingOptions;
  busy: boolean;
  error: string;
  /** Worker used for the gap estimate; the native one by default, none in the browser preview. */
  gapsTransport?: WorkerTransport;
  /** The imported photograph, when the drawing still comes from it: it can then be straightened. */
  photo?: PhotoInput | null;
  onClose: () => void;
  onApply: (base: Base, options: FramingOptions, dimensions: FrameDimensions) => Promise<boolean>;
  onStraighten?: (base: Base, corners: Corners, dimensions: FrameDimensions) => Promise<boolean>;
}) {
  const dialog = useRef<HTMLDialogElement>(null),
    svg = useRef<SVGSVGElement>(null),
    ids = useId();
  const clip = ids + 'clip',
    plateMask = ids + 'plate',
    metalFilter = ids + 'invert';
  const opener = useRef<HTMLElement | null>(null);
  const [identity] = useState(() => ({ ...base }));
  const [options, setOptions] = useState(() => (saved ? { ...saved } : firstPlacement(input, dimensions)));
  const [size, setSize] = useState(() => ({ ...dimensions }));
  const [applying, setApplying] = useState(false);
  const [straightening, setStraightening] = useState(false);
  const drag = useRef<Gesture | null>(null);
  const target = options.mode === 'adapt' ? adaptDimensions(input.width, input.height, size) : size;
  const layout = frameLayout(input.width, input.height, target, options);
  const locked = busy || applying;
  const conflict = !!error && parseError(error).code === 'import_framing_conflict';
  const cut = options.motif === 'cut';
  const placing = options.mode === 'place';
  const motif = options.motif ?? 'metal';
  // While the placement changes, the plan shows the bitmap and the 3D preview waits: redrawing a dense
  // source and rebuilding the plates at every step is what made the gesture slow.
  const standIn = useStandIn(
    input,
    () => Math.max(svg.current?.clientWidth ?? 0, svg.current?.clientHeight ?? 0) * (window.devicePixelRatio || 1),
  );
  const placementKey = layout
    ? [
        layout.x,
        layout.y,
        layout.imageWidth,
        layout.imageHeight,
        target.panel_width_mm,
        target.panel_height_mm,
        target.panels,
        target.gap_mm,
        motif,
      ].join('|')
    : '';
  const [settled, setSettled] = useState({ key: placementKey, layout, target, motif });
  useEffect(() => {
    const timer = window.setTimeout(
      () =>
        setSettled((current) =>
          current.key === placementKey ? current : { key: placementKey, layout, target, motif },
        ),
      SETTLE_MS,
    );
    return () => window.clearTimeout(timer);
    // The key carries every number of the layout and of the plates.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [placementKey]);
  const moving = settled.key !== placementKey && !!standIn;
  // WebKit does not repaint a mask once the picture inside it has loaded: the plan would stay empty until the
  // first gesture. It is hidden until the picture is decoded, then painted whole; the masked metal is painted
  // again at each signal. The `load` event alone is not enough: WebKit skips it on the first import.
  const [ready, setReady] = useState({ image: '', signals: 0 });
  const pictureReady = useCallback(
    () => setReady((current) => ({ image: input.image, signals: current.signals + 1 })),
    [input.image],
  );
  useEffect(() => {
    let cancelled = false;
    const picture = new Image();
    picture.src = input.image;
    const settle = () => !cancelled && pictureReady();
    picture.decode().then(settle, settle);
    return () => {
      cancelled = true;
    };
  }, [input.image, pictureReady]);
  const source = (filter?: string, opacity?: string, onReady?: () => void) =>
    layout &&
    [input.image, standIn].map(
      (href, i) =>
        href && (
          <image
            key={i}
            href={href}
            x={layout.x}
            y={layout.y}
            width={layout.imageWidth}
            height={layout.imageHeight}
            preserveAspectRatio="none"
            filter={filter}
            opacity={opacity}
            display={moving === (i === 1) ? undefined : 'none'}
            onLoad={i === 0 ? onReady : undefined}
          />
        ),
    );
  // An image has no geometry before it is vectorised, and the browser preview has no worker.
  const estimable = input.kind === 'svg' && (!!gapsTransport || isNativeDesktop());
  const [gaps, setGaps] = useState<Partial<Record<string, GapsTable>>>({});
  const [gapsFailures, setGapsFailures] = useState<Partial<Record<string, boolean>>>({});
  const gapsSession = useRef<ReturnType<typeof createMotifGapsSession> | null>(null);
  const inFlight = useRef<Partial<Record<string, number>>>({});
  useEffect(() => {
    if (!estimable) return;
    setGaps({});
    setGapsFailures({});
    const mounted = createMotifGapsSession(gapsTransport ?? createNativeWorkerTransport(), (value, error, request) => {
      delete inFlight.current[request.motif];
      setGapsFailures((current) => ({ ...current, [request.motif]: !!error || value?.status !== 'available' }));
      if (value?.status === 'available') setGaps((current) => ({ ...current, [request.motif]: value as GapsTable }));
    });
    gapsSession.current = mounted;
    return () => {
      mounted.dispose();
      if (gapsSession.current === mounted) gapsSession.current = null;
      inFlight.current = {};
    };
  }, [estimable, gapsTransport]);
  const table = gaps[motif] ?? null;
  const scale = layout?.scale ?? 0;
  const reach = estimable && !locked ? reachToRequest(table, scale) : null;
  const gapsFailed = gapsFailures[motif] ?? false;
  useEffect(() => {
    if (reach === null || gapsFailed || (inFlight.current[motif] ?? 0) >= reach) return;
    // Wait for the gesture to settle: each request reads the whole source again.
    const timer = window.setTimeout(() => {
      inFlight.current[motif] = reach;
      gapsSession.current?.request({ path: identity.path, source_sha256: identity.source_sha256, motif, reach });
    }, 200);
    return () => window.clearTimeout(timer);
  }, [reach, motif, identity, gapsFailed, gapsTransport]);
  const estimate = useMemo(
    () => (table && layout ? estimateGaps(table, layout, target, table.thresholds) : null),
    // The layout is rebuilt at every render; its three numbers are what the estimate depends on.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [
      table,
      layout?.scale,
      layout?.x,
      layout?.y,
      target.panel_width_mm,
      target.panel_height_mm,
      target.panels,
      target.gap_mm,
    ],
  );
  const report = estimate && table ? gapsReport(summarizeGaps(estimate), table.thresholds, table) : null;
  const markers = estimate?.covered ? gapMarkers(estimate, target, MAX_GAP_MARKERS) : [];
  const changed =
    base.path !== identity.path ||
    base.source_sha256 !== identity.source_sha256 ||
    base.updated_utc !== identity.updated_utc;
  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    opener.current ??= document.activeElement as HTMLElement | null;
    element.showModal();
    return () => {
      element.close();
      requestAnimationFrame(() => {
        if (!element.isConnected && opener.current?.isConnected) opener.current.focus();
      });
    };
  }, []);
  const point = (clientX: number, clientY: number) => {
    const matrix = svg.current?.getScreenCTM();
    if (!matrix) return null;
    const p = new DOMPoint(clientX, clientY).matrixTransform(matrix.inverse());
    return { x: p.x, y: p.y };
  };
  const startGesture = (event: PointerEvent, resize: boolean) => {
    if (locked || options.mode === 'adapt' || event.button !== 0 || !event.isPrimary || !layout) return;
    const p = point(event.clientX, event.clientY);
    if (!p) return;
    event.stopPropagation();
    svg.current?.setPointerCapture(event.pointerId);
    drag.current = { id: event.pointerId, ...p, options: { ...options }, layout, resize };
  };
  // Dark areas of the drawing are its metal, unless the image settings invert it.
  const darkIsMetal = !input.invert;
  const handle = layout ? Math.max(layout.width, layout.height) / 70 : 0;
  const corners = layout
    ? [
        [layout.x, layout.y],
        [layout.x + layout.imageWidth, layout.y],
        [layout.x, layout.y + layout.imageHeight],
        [layout.x + layout.imageWidth, layout.y + layout.imageHeight],
      ]
    : [];
  return (
    <dialog
      ref={dialog}
      className="import-framing-dialog"
      aria-labelledby="framing-title"
      onCancel={(event) => {
        // Escape in the straightening dialog above bubbles here: it closes that one only.
        if (event.target !== event.currentTarget) return;
        event.preventDefault();
        if (!locked) onClose();
      }}
    >
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          if (!layout || locked || changed || conflict) return;
          setApplying(true);
          try {
            await onApply(identity, options, target);
          } finally {
            setApplying(false);
          }
        }}
      >
        <header>
          <h2 id="framing-title">Placer le motif sur la plaque</h2>
          <IconButton icon="close" label="Fermer le placement" disabled={locked} onClick={onClose} />
        </header>
        <div className="framing-modes" role="group" aria-label="Choix de cadrage">
          {(
            [
              ['place', 'move', 'Placer'],
              ['crop', 'crop', 'Recadrer'],
              ['pad', 'border', 'Marges'],
              ['adapt', 'format', 'Adapter le format'],
            ] as const
          ).map(([mode, icon, label]) => (
            <button
              type="button"
              key={mode}
              aria-pressed={options.mode === mode}
              disabled={locked}
              onClick={() => {
                drag.current = null;
                setOptions((current) => changeFramingMode(current, mode));
              }}
            >
              <ActionIcon name={icon} />
              {label}
            </button>
          ))}
          {photo && onStraighten && (
            <button
              type="button"
              className="framing-straighten"
              aria-haspopup="dialog"
              disabled={locked || changed}
              onClick={() => setStraightening(true)}
            >
              <ActionIcon name="straighten" />
              {photo.corners ? 'Reprendre le redressement' : 'Photo de biais : redresser'}
            </button>
          )}
        </div>
        <div className="framing-role" role="radiogroup" aria-label="Rôle du motif">
          {(
            [
              ['cut', 'Évider le motif dans la plaque'],
              ['metal', 'Garder le motif en métal'],
            ] as const
          ).map(([role, label]) => (
            <label key={role}>
              <input
                type="radio"
                name={ids + 'role'}
                checked={(options.motif ?? 'metal') === role}
                disabled={locked}
                onChange={() => setOptions((current) => ({ ...current, motif: role }))}
              />
              {label}
            </label>
          ))}
        </div>
        <div className="framing-body">
          <section className="framing-preview" aria-label="Aperçu du placement">
            <h3 className="eyebrow">PLAN 2D · DÉCOUPE</h3>
            {layout ? (
              <svg
                ref={svg}
                visibility={ready.image === input.image ? undefined : 'hidden'}
                viewBox={`${-layout.width * 0.05} ${-layout.height * 0.05} ${layout.width * 1.1} ${layout.height * 1.1}`}
                tabIndex={0}
                role="application"
                aria-label="Motif sur la plaque. Glissez pour le déplacer, tirez un coin pour changer sa taille ; flèches pour déplacer, + et − pour la taille."
                onPointerDown={(event) => startGesture(event, false)}
                onPointerMove={(event) => {
                  const start = drag.current,
                    p = point(event.clientX, event.clientY);
                  if (!start || !p || locked || event.pointerId !== start.id) return;
                  if (start.resize) {
                    const cx = start.layout.x + start.layout.imageWidth / 2,
                      cy = start.layout.y + start.layout.imageHeight / 2;
                    const half = Math.max(
                      Math.abs(p.x - cx),
                      (Math.abs(p.y - cy) * start.layout.imageWidth) / start.layout.imageHeight,
                    );
                    setOptions(resizePlacement(start.options, half * 2, start.layout));
                  } else setOptions(moveFraming(start.options, p.x - start.x, p.y - start.y, start.layout));
                }}
                onPointerUp={() => {
                  drag.current = null;
                }}
                onPointerCancel={() => {
                  drag.current = null;
                }}
                onLostPointerCapture={() => {
                  drag.current = null;
                }}
                onKeyDown={(event) => {
                  if (locked) return;
                  if (placing && (event.key === '+' || event.key === '-' || event.key === '=')) {
                    event.preventDefault();
                    const factor = event.key === '-' ? 1 / 1.05 : 1.05;
                    setOptions((current) => resizePlacement(current, layout.imageWidth * factor, layout));
                    return;
                  }
                  const vectors: Record<string, number[]> = {
                    ArrowLeft: [-1, 0],
                    ArrowRight: [1, 0],
                    ArrowUp: [0, -1],
                    ArrowDown: [0, 1],
                  };
                  const direction = vectors[event.key];
                  if (!direction) return;
                  event.preventDefault();
                  const amount = Math.min(layout.width, layout.height) * (event.shiftKey ? 0.05 : 0.01);
                  setOptions((current) => moveFraming(current, direction[0] * amount, direction[1] * amount, layout));
                }}
              >
                <defs>
                  <clipPath id={clip}>
                    <rect width={layout.width} height={layout.height} />
                  </clipPath>
                  <filter id={metalFilter} colorInterpolationFilters="sRGB">
                    <feColorMatrix type="matrix" values="-1 0 0 0 1 0 -1 0 0 1 0 0 -1 0 1 0 0 0 1 0" />
                  </filter>
                  <mask
                    id={plateMask}
                    maskUnits="userSpaceOnUse"
                    x={0}
                    y={0}
                    width={layout.width}
                    height={layout.height}
                  >
                    <rect width={layout.width} height={layout.height} fill={cut ? 'white' : 'black'} />
                    {source(cut === darkIsMetal ? undefined : `url(#${metalFilter})`, undefined, pictureReady)}
                  </mask>
                </defs>
                {source(undefined, '.15')}
                <rect width={layout.width} height={layout.height} className="framing-plate" />
                <g key={ready.signals} clipPath={`url(#${clip})`}>
                  <rect
                    width={layout.width}
                    height={layout.height}
                    className="framing-metal"
                    mask={`url(#${plateMask})`}
                  />
                </g>
                {Array.from({ length: target.panels - 1 }, (_, i) => (
                  <rect
                    key={i}
                    x={(i + 1) * target.panel_width_mm + i * target.gap_mm}
                    width={target.gap_mm}
                    height={layout.height}
                    className="framing-gap"
                  />
                ))}
                <rect
                  width={layout.width}
                  height={layout.height}
                  fill="none"
                  className="framing-outline"
                  strokeWidth={Math.max(layout.width, layout.height) / 300}
                />
                {markers.length > 0 && (
                  <g className="framing-thin" aria-hidden="true">
                    {markers.map((marker, i) => (
                      <circle
                        key={i}
                        className={marker.kind}
                        cx={marker.x}
                        cy={marker.y}
                        r={handle}
                        strokeWidth={handle / 3}
                        strokeDasharray={marker.kind === 'border' ? `${handle / 2} ${handle / 3}` : undefined}
                      />
                    ))}
                  </g>
                )}
                {placing && (
                  <g className="framing-selection">
                    <rect
                      x={layout.x}
                      y={layout.y}
                      width={layout.imageWidth}
                      height={layout.imageHeight}
                      fill="none"
                      strokeWidth={handle / 4}
                      strokeDasharray={`${handle} ${handle / 2}`}
                    />
                    {corners.map(([x, y], i) => (
                      <rect
                        key={i}
                        className="framing-handle"
                        x={x - handle / 2}
                        y={y - handle / 2}
                        width={handle}
                        height={handle}
                        strokeWidth={handle / 6}
                        onPointerDown={(event) => startGesture(event, true)}
                      />
                    ))}
                  </g>
                )}
              </svg>
            ) : (
              <p role="status">
                {options.mode === 'place'
                  ? 'Le motif est hors de la plaque. Cliquez sur Ajuster.'
                  : 'Complétez les dimensions pour voir le cadrage.'}
              </p>
            )}
            {estimable && layout && (
              <p className="framing-gaps" role="status" data-tone={report?.tone ?? 'info'}>
                {gapsFailed && !estimate?.covered ? (
                  <>
                    Estimation des ponts indisponible. L’analyse les contrôlera.{' '}
                    <button
                      type="button"
                      disabled={locked}
                      onClick={() => setGapsFailures((current) => ({ ...current, [motif]: false }))}
                    >
                      Réessayer l’estimation
                    </button>
                  </>
                ) : (
                  (report?.text ?? 'Estimation des ponts en cours…')
                )}
              </p>
            )}
            {layout && (
              <p>
                {options.mode === 'adapt'
                  ? 'Le format suit les proportions du motif.'
                  : placing
                    ? 'Glissez le motif • tirez un coin pour la taille • flèches, + et −.'
                    : 'Glissez le motif • flèches pour déplacer.'}
              </p>
            )}
          </section>
          <div className="framing-side">
            <Suspense fallback={<div className="plates-preview is-compact" />}>
              <PlatesPreview3D
                compact
                config={{ ...settled.target, thickness_mm: thickness }}
                motif={
                  settled.layout
                    ? {
                        kind: 'composition',
                        href: input.image,
                        x: settled.layout.x,
                        y: settled.layout.y,
                        width: settled.layout.imageWidth,
                        height: settled.layout.imageHeight,
                        motif: settled.motif,
                        invert: input.invert,
                      }
                    : null
                }
              />
            </Suspense>
          </div>
          <fieldset disabled={locked} className="framing-controls">
            <legend>Plaques en mm</legend>
            <PanelFormatSelect
              widthMm={size.panel_width_mm}
              heightMm={options.mode === 'adapt' ? undefined : size.panel_height_mm}
              onChange={([width, height]) => {
                setSize((current) => ({ ...current, panel_width_mm: width, panel_height_mm: height }));
                drag.current = null;
                setOptions((current) => (current.mode === 'adapt' ? changeFramingMode(current, 'place') : current));
              }}
            />
            {options.mode === 'adapt' && <p className="helper">Choisir un format fixe passe au mode « Placer ».</p>}
            <div className="form-pair">
              <Field
                label="Largeur / panneau"
                value={size.panel_width_mm}
                unit="mm"
                min={1}
                required
                onChange={(value) => setSize((current) => ({ ...current, panel_width_mm: value }))}
              />
              {options.mode === 'adapt' ? (
                <label className="field">
                  <span>Hauteur adaptée</span>
                  <output>{mm(target.panel_height_mm)} mm</output>
                </label>
              ) : (
                <Field
                  label="Hauteur"
                  value={size.panel_height_mm}
                  unit="mm"
                  min={1}
                  required
                  onChange={(value) => setSize((current) => ({ ...current, panel_height_mm: value }))}
                />
              )}
            </div>
            <div className="form-pair">
              <label className="field">
                <span>Panneaux</span>
                <select
                  value={size.panels}
                  onChange={(event) => setSize((current) => ({ ...current, panels: Number(event.target.value) }))}
                >
                  {[1, 2, 3].map((n) => (
                    <option key={n}>{n}</option>
                  ))}
                </select>
              </label>
              <Field
                label="Intervalle"
                value={size.gap_mm}
                unit="mm"
                min={0}
                required
                onChange={(value) => setSize((current) => ({ ...current, gap_mm: value }))}
              />
            </div>
            {placing && (
              <>
                <div className="framing-actions">
                  <button type="button" onClick={() => setOptions((current) => fitPlacement(current))}>
                    <ActionIcon name="fit" />
                    Ajuster
                  </button>
                  <button
                    type="button"
                    onClick={() => setOptions((current) => fillPlacement(current, input.width, input.height, target))}
                  >
                    <ActionIcon name="fill" />
                    Remplir
                  </button>
                  <button
                    type="button"
                    onClick={() => setOptions((current) => ({ ...current, position_x: 0.5, position_y: 0.5 }))}
                  >
                    <ActionIcon name="frame" />
                    Centrer
                  </button>
                </div>
                {layout && (
                  <>
                    <div className="form-pair">
                      <Field
                        label="X (bord gauche)"
                        value={Math.round(layout.x * 10) / 10}
                        unit="mm"
                        onChange={(value) => setOptions((current) => placeAt(current, value, layout.y, layout))}
                      />
                      <Field
                        label="Y (bord haut)"
                        value={Math.round(layout.y * 10) / 10}
                        unit="mm"
                        onChange={(value) => setOptions((current) => placeAt(current, layout.x, value, layout))}
                      />
                    </div>
                    <div className="form-pair">
                      <Field
                        label="Largeur du motif"
                        value={Math.round(layout.imageWidth * 10) / 10}
                        unit="mm"
                        min={1}
                        onChange={(value) => setOptions((current) => resizePlacement(current, value, layout))}
                      />
                      <label className="field">
                        <span>Hauteur du motif</span>
                        <output>{mm(layout.imageHeight)} mm</output>
                      </label>
                    </div>
                  </>
                )}
              </>
            )}
            {options.mode === 'crop' && (
              <label className="field">
                <span>Zoom · {Math.round(options.zoom * 100)} %</span>
                <input
                  type="range"
                  min="1"
                  max="10"
                  step=".05"
                  value={options.zoom}
                  onChange={(event) => setOptions((current) => ({ ...current, zoom: Number(event.target.value) }))}
                />
              </label>
            )}
            {options.mode === 'pad' && (
              <label className="field">
                <span>Marges · {Math.round(options.margin * 100)} %</span>
                <input
                  type="range"
                  min="0"
                  max=".45"
                  step=".01"
                  value={options.margin}
                  onChange={(event) => setOptions((current) => ({ ...current, margin: Number(event.target.value) }))}
                />
              </label>
            )}
            {(options.mode === 'crop' || options.mode === 'pad') && (
              <button
                type="button"
                onClick={() => setOptions((current) => ({ ...current, position_x: 0.5, position_y: 0.5 }))}
              >
                <ActionIcon name="frame" />
                Centrer
              </button>
            )}
            <p className="helper">
              {!layout
                ? 'Le placement reste à compléter.'
                : layout.clipped
                  ? 'Une partie du motif dépasse : elle sera coupée au bord de la plaque.'
                  : 'Le motif reste entier.'}{' '}
              {cut ? 'Le motif sera découpé dans la plaque.' : 'Hors du motif, la plaque reste vide.'} L’original est
              conservé.
            </p>
          </fieldset>
        </div>
        {changed && <p role="alert">Le projet a changé. Fermez et rouvrez le placement.</p>}
        {error && !straightening && <IssueNotice alert issue={operationIssue(error)} />}
        <footer>
          <button type="button" disabled={locked} onClick={onClose}>
            Annuler
          </button>
          <button type="submit" className="primary" disabled={!layout || locked || changed || conflict}>
            <ActionIcon name="check" />
            {applying ? 'Application…' : 'Appliquer et vérifier'}
          </button>
        </footer>
      </form>
      {straightening && photo && onStraighten && (
        <Suspense fallback={null}>
          <StraightenDialog
            photo={photo}
            dimensions={target}
            busy={busy}
            stale={changed || conflict}
            error={error}
            onClose={() => setStraightening(false)}
            onApply={(corners, dimensions) => onStraighten(identity, corners, dimensions)}
          />
        </Suspense>
      )}
    </dialog>
  );
}
