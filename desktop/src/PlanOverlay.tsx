import { useMemo } from 'react';
import { markerRadius } from './findingPlaces';
import { changePlaces, drawableZones, metalPath, type PlanLayers, type Zone } from './planLayers';
import { isPolygonZone, zoneCentroid, zoneSvgPoints } from './protectedZones';
import './planLayers.css';

export type PlanChange = { added_svg?: string; removed_svg?: string };
export type PlanFinding = { severity?: unknown; position_mm?: number[] | null; evidence?: Record<string, unknown> };
export type PlanContent = {
  /** The analysed panel, for the cut line. */
  metalSvg?: string;
  /** Solid metal asked for by the cutting brief: rectangles and a border. */
  reserves?: { border_mm: number; zones: readonly Zone[] } | null;
  /** Zones the correction tools must leave alone. */
  protections?: readonly Zone[];
  change?: PlanChange | null;
  findings?: readonly PlanFinding[];
};
export const LAYER_KINDS = ['added', 'removed', 'protected', 'reserve', 'error', 'warning'] as const;
export type LayerKind = (typeof LAYER_KINDS)[number];

/** One pattern per meaning: the direction and the rhythm of the lines tell them apart without colour. */
export function LayerPatterns({ prefix, unit }: { prefix: string; unit: number }) {
  const line = (d: string, width = 1.4) => (
    <>
      <path className="layer-casing" d={d} strokeWidth={(width + 1.6) * unit} />
      <path className="layer-line" d={d} strokeWidth={width * unit} />
    </>
  );
  const tile = (kind: LayerKind, size: number, angle: number, content: React.ReactNode) => (
    <pattern
      id={`${prefix}-${kind}`}
      className={`layer-${kind}`}
      width={size * unit}
      height={size * unit}
      patternUnits="userSpaceOnUse"
      patternTransform={`rotate(${angle})`}
    >
      {content}
    </pattern>
  );
  const across = (size: number) => `M0 ${(size / 2) * unit}H${size * unit}`;
  const down = (size: number) => `M${(size / 2) * unit} 0V${size * unit}`;
  return (
    <defs>
      {tile(
        'added',
        5,
        -45,
        <>
          <rect className="layer-paper" width={5 * unit} height={5 * unit} />
          <path className="layer-line" d={across(5)} strokeWidth={2.2 * unit} />
        </>,
      )}
      {tile(
        'removed',
        6,
        0,
        <>
          <rect className="layer-paper" width={6 * unit} height={6 * unit} />
          <circle className="layer-dot" cx={3 * unit} cy={3 * unit} r={1.3 * unit} />
        </>,
      )}
      {tile('protected', 11, 45, line(across(11) + down(11), 1.1))}
      {tile('reserve', 9, 0, line(across(9)))}
      {tile('error', 5, 45, line(across(5) + down(5), 1))}
      {tile('warning', 6, 45, line(across(6), 1))}
    </defs>
  );
}

/** A sign written over the drawing, readable on the metal and in the voids. */
const sign = (unit: number, text: string, x: number, y: number, kind: LayerKind, key: string) => (
  <text
    key={key}
    className={`layer-sign layer-${kind}`}
    x={x}
    y={y}
    fontSize={13 * unit}
    strokeWidth={(text.length > 1 ? 5 : 3) * unit}
  >
    {text}
  </text>
);

/** Metal added and removed, with the patterns of `prefix`. */
export function ChangeLayer({ id, unit, change }: { id: string; unit: number; change?: PlanChange | null }) {
  const changes = useMemo(
    () =>
      (['added', 'removed'] as const).map((kind) => {
        const svg = change?.[`${kind}_svg`];
        return { kind, path: metalPath(svg), places: changePlaces(svg) };
      }),
    [change],
  );
  return changes.map(
    ({ kind, path, places }) =>
      path && (
        <g key={kind}>
          <path className={`layer-change layer-${kind}`} fillRule="evenodd" fill={`url(#${id}-${kind})`} d={path} />
          {places.map((place, i) => sign(unit, kind === 'added' ? '+' : '−', place.x, place.y, kind, `${kind}${i}`))}
        </g>
      ),
  );
}

/** Layers over the metal, in drawing millimetres. Signs and lines keep their size on screen when the plan is zoomed. */
export default function PlanOverlay({
  id,
  width,
  height,
  zoom,
  least,
  layers,
  content,
  selected,
}: {
  id: string;
  width: number;
  height: number;
  zoom: number;
  /** Smallest radius of a number, in millimetres. */
  least?: number;
  layers: PlanLayers;
  content: PlanContent;
  selected?: PlanFinding | null;
}) {
  const { metalSvg, change } = content;
  const position = selected?.position_mm;
  const located = position?.length === 2 && position.every(Number.isFinite) ? position : null;
  const severity = selected?.severity === 'error' ? 'error' : 'warning';
  const cut = useMemo(() => (layers.cuts ? metalPath(metalSvg) : ''), [layers.cuts, metalSvg]);
  // About one screen pixel on a plate of 400 pixels, whatever the zoom.
  const unit = Math.max(width, height) / 400 / Math.max(0.5, zoom);
  // Stroke widths are written in millimetres: the zoom is a transform of the whole drawing, which would thicken them.
  const dashes = (...lengths: number[]) => lengths.map((length) => length * unit).join(' ');
  const reserves = layers.reserves ? drawableZones(content.reserves?.zones) : [];
  const border = layers.reserves ? Math.min(content.reserves?.border_mm ?? 0, Math.min(width, height) / 2) : 0;
  const frame = `M0 0H${width}V${height}H0ZM${border} ${border}V${height - border}H${width - border}V${border}Z`;
  const protections = layers.protections ? drawableZones(content.protections) : [];
  const zone = (shape: Zone, i: number, kind: 'reserve' | 'protected', letter: string) => {
    const [cx, cy] = zoneCentroid(shape);
    const dash = kind === 'reserve' ? dashes(8, 3, 1.5, 3) : undefined;
    const strokeWidth = (kind === 'protected' ? 2.5 : 1.5) * unit;
    if (isPolygonZone(shape)) {
      const pts = zoneSvgPoints(shape);
      return (
        <g key={kind + i}>
          <polygon className="layer-casing" points={pts} strokeWidth={5 * unit} />
          <polygon
            className={`layer-zone layer-${kind}`}
            points={pts}
            fill={`url(#${id}-${kind})`}
            strokeWidth={strokeWidth}
            strokeDasharray={dash}
          />
          {sign(unit, `${letter}${i + 1}`, cx, cy, kind, 'sign')}
        </g>
      );
    }
    const [x, y, w, h] = shape;
    return (
      <g key={kind + i}>
        <rect className="layer-casing" x={x} y={y} width={w} height={h} strokeWidth={5 * unit} />
        <rect
          className={`layer-zone layer-${kind}`}
          x={x}
          y={y}
          width={w}
          height={h}
          fill={`url(#${id}-${kind})`}
          strokeWidth={strokeWidth}
          strokeDasharray={dash}
        />
        {sign(unit, `${letter}${i + 1}`, cx, cy, kind, 'sign')}
      </g>
    );
  };
  return (
    <svg
      className="overlay plan-layers"
      viewBox={`0 0 ${width} ${height}`}
      aria-hidden="true"
      data-mono={layers.mono || undefined}
    >
      <LayerPatterns prefix={id} unit={unit} />
      {cut && (
        <g className="layer-cut">
          <path className="layer-casing" d={cut} strokeWidth={3.4 * unit} />
          <path className="layer-line" d={cut} strokeWidth={1.2 * unit} />
        </g>
      )}
      {border > 0 && <path className="layer-casing" d={frame} strokeWidth={4 * unit} />}
      {border > 0 && (
        <path
          className="layer-zone layer-reserve"
          fillRule="evenodd"
          fill={`url(#${id}-reserve)`}
          strokeWidth={1.5 * unit}
          strokeDasharray={dashes(8, 3, 1.5, 3)}
          d={frame}
        />
      )}
      {reserves.map((rect, i) => zone(rect, i, 'reserve', 'R'))}
      {protections.map((rect, i) => zone(rect, i, 'protected', 'P'))}
      <ChangeLayer id={id} unit={unit} change={change} />
      {selected && located && (
        <circle
          className={`layer-zone layer-${severity} finding-spot`}
          cx={located[0]}
          cy={located[1]}
          // A halo around the numbered marker, which would otherwise cover it.
          r={markerRadius(width, height, zoom, least) * 2}
          fill={`url(#${id}-${severity})`}
          strokeWidth={2 * unit}
        />
      )}
    </svg>
  );
}

const LEGENDS: Record<LayerKind, string> = {
  added: '+ Métal ajouté',
  removed: '− Métal retiré',
  protected: 'P · Zone protégée',
  reserve: 'R · Réserve pleine',
  error: 'Risque : à corriger',
  warning: 'Risque : à vérifier',
};
/** Names what is drawn, and only that. */
export function PlanLegend({
  id,
  layers,
  content,
  only,
}: {
  id: string;
  layers: PlanLayers;
  content: PlanContent;
  /** As for the markers: the only finding drawn, or null for none. Undefined: all of them. */
  only?: PlanFinding | null;
}) {
  const findings = (only === undefined ? (content.findings ?? []) : only ? [only] : []).filter(
    (finding) => finding.position_mm,
  );
  const drawn: Record<LayerKind, boolean> = {
    added: !!metalPath(content.change?.added_svg),
    removed: !!metalPath(content.change?.removed_svg),
    protected: layers.protections && drawableZones(content.protections).length > 0,
    reserve:
      layers.reserves && (drawableZones(content.reserves?.zones).length > 0 || (content.reserves?.border_mm ?? 0) > 0),
    error: findings.some((finding) => finding.severity === 'error'),
    warning: findings.some((finding) => finding.severity !== 'error'),
  };
  const kinds = LAYER_KINDS.filter((kind) => drawn[kind]);
  if (!kinds.length && !layers.cuts) return null;
  return (
    <ul className="plan-legend" aria-label="Légende du plan" data-mono={layers.mono || undefined}>
      <li hidden={false} className="legend-patterns" aria-hidden="true">
        <svg>
          <LayerPatterns prefix={`${id}-legend`} unit={1} />
        </svg>
      </li>
      {kinds.map((kind) => (
        <li key={kind} data-layer={kind}>
          <svg viewBox="0 0 20 14" aria-hidden="true">
            {kind === 'error' || kind === 'warning' ? (
              <circle className={`finding-swatch is-${kind}`} cx="10" cy="7" r="5" />
            ) : (
              <rect
                className={`layer-zone layer-${kind}`}
                x="1"
                y="1"
                width="18"
                height="12"
                fill={`url(#${id}-legend-${kind})`}
                strokeDasharray={kind === 'reserve' ? '6 2 1.5 2' : kind === 'removed' ? '4 3' : undefined}
              />
            )}
          </svg>
          {LEGENDS[kind]}
        </li>
      ))}
      {layers.cuts && (
        <li data-layer="cut">
          <svg viewBox="0 0 20 14" aria-hidden="true">
            <g className="layer-cut">
              <path className="layer-line" d="M1 7H19" strokeWidth={1.4} />
            </g>
          </svg>
          Trait de coupe
        </li>
      )}
    </ul>
  );
}
