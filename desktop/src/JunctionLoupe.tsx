import { useLayoutEffect, useMemo, useRef } from 'react';
import { IconButton } from './ActionIcon';
import { bridgeContours } from './bridgeSnap';
import { cuttingFindingTitle } from './cuttingFindings';
import type { DrawingViewport } from './drawingTools';
import { viewedFrame } from './panelCoordinates';
import { TO_MEASURE, inMillimetres, localWidth, loupeSpan, measuredChord, metalPath } from './planLayers';
import './planLayers.css';

type Finding = { code?: unknown; position_mm?: number[] | null; evidence?: Record<string, unknown> | null };

/** Around the chosen place: its halo stays visible beside the magnifier. */
const MARGIN = 48;
const plateBox = ({ left, top, width, height }: DOMRect) => ({ left, top, width, height });

/** The place of one finding, enlarged, with the width the analysis measured there. It never measures by itself. */
export default function JunctionLoupe({
  finding,
  index,
  metalSvg,
  width,
  height,
  viewport,
  mono,
  onMeasure,
  onClose,
}: {
  finding: Finding;
  index: number;
  metalSvg: string;
  width: number;
  height: number;
  viewport: DrawingViewport;
  mono: boolean;
  onMeasure?: () => void;
  onClose: () => void;
}) {
  const metal = useMemo(() => metalPath(metalSvg), [metalSvg]);
  const rings = useMemo(() => bridgeContours(metalSvg), [metalSvg]);
  const position = finding.position_mm!;
  const centre = { x: position[0], y: position[1] };
  const figure = useRef<HTMLElement>(null);
  // On the right, unless it would cover the very place it enlarges.
  useLayoutEffect(() => {
    const loupe = figure.current!;
    const plan = loupe.closest('.drawing')!;
    const window = plan.getBoundingClientRect(),
      plate = plan.querySelector('.plate')!.getBoundingClientRect();
    const seen = viewedFrame({ ...viewport, ...plateBox(plate), panelWidthMm: width, panelHeightMm: height });
    const x = seen.left + (centre.x / width) * seen.width,
      y = seen.top + (centre.y / height) * seen.height;
    const covered = x > window.right - loupe.offsetWidth - MARGIN && y < window.top + loupe.offsetHeight + MARGIN;
    // A place in the middle of a small plan is as close on either side.
    loupe.dataset.side = covered && x > window.left + window.width / 2 + 1 ? 'left' : 'right';
  }, [centre.x, centre.y, width, height, viewport]);
  const measure = localWidth(finding);
  const span = loupeSpan(measure, Math.min(width, height));
  const chord = measure?.widthMm ? measuredChord(centre, measure.widthMm, rings) : null;
  // One screen pixel in a magnifier of about 160 pixels.
  const unit = span / 160;
  const ends = chord && {
    x: ((chord[1].x - chord[0].x) / measure!.widthMm!) * 5 * unit,
    y: ((chord[1].y - chord[0].y) / measure!.widthMm!) * 5 * unit,
  };
  // The width between its two edges, with a stroke across each end.
  const dimension =
    chord &&
    ends &&
    `M${chord[0].x} ${chord[0].y}L${chord[1].x} ${chord[1].y}` +
      chord.map(({ x, y }) => `M${x - ends.y} ${y + ends.x}L${x + ends.y} ${y - ends.x}`).join('');
  return (
    <figure
      ref={figure}
      className="junction-loupe"
      data-mono={mono || undefined}
      aria-label={`Loupe de l’observation ${index + 1}`}
    >
      <svg viewBox={`${centre.x - span / 2} ${centre.y - span / 2} ${span} ${span}`} aria-hidden="true">
        <rect className="loupe-paper" x={0} y={0} width={width} height={height} />
        <path className="loupe-metal" fillRule="evenodd" d={metal} />
        {dimension ? (
          <g className="loupe-dimension" data-chord={measure!.widthMm!}>
            <path className="layer-casing" d={dimension} strokeWidth={5 * unit} />
            <path className="layer-line" d={dimension} strokeWidth={2 * unit} />
          </g>
        ) : (
          <g className="loupe-dimension">
            <circle className="layer-casing" cx={centre.x} cy={centre.y} r={14 * unit} strokeWidth={5 * unit} />
            <circle
              className="layer-line"
              cx={centre.x}
              cy={centre.y}
              r={14 * unit}
              strokeWidth={2 * unit}
              strokeDasharray={`${5 * unit} ${4 * unit}`}
            />
          </g>
        )}
      </svg>
      <figcaption>
        <span>
          {index + 1} · {cuttingFindingTitle(String(finding.code))}
        </span>
        {measure && (
          <>
            <strong data-local-width={measure.widthMm ?? ''}>
              {measure.widthMm === null ? TO_MEASURE : inMillimetres(measure.widthMm)}
            </strong>
            <small>
              {measure.across === 'metal' ? 'Métal' : 'Ouverture'}
              {measure.widthMm === null &&
                measure.meanMm !== null &&
                ` · largeur moyenne ${inMillimetres(measure.meanMm)}`}
              {measure.minimumMm !== null &&
                ` · minimum ${inMillimetres(measure.minimumMm)}${measure.provisional ? ' (provisoire)' : ''}`}
            </small>
            {measure.widthMm === null && onMeasure && (
              <button type="button" onClick={onMeasure}>
                Mesurer sur le plan
              </button>
            )}
          </>
        )}
      </figcaption>
      <IconButton icon="close" label="Masquer la loupe" onClick={onClose} />
    </figure>
  );
}
