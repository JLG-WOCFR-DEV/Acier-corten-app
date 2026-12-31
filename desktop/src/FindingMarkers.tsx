import { cuttingFindingTitle } from './cuttingFindings';
import { markerRadius, numberedPlaces } from './findingPlaces';
import './findingMarkers.css';

type Finding = { code?: unknown; severity?: unknown; position_mm?: number[] | null; [key: string]: unknown };
export default function FindingMarkers({
  findings,
  width,
  height,
  zoom = 1,
  least,
  selected,
  only,
  onSelect,
}: {
  findings: Finding[];
  width: number;
  height: number;
  zoom?: number;
  /** Smallest radius of a number, in millimetres. */
  least?: number;
  selected?: Finding | null;
  /** The one finding still shown when the others are hidden; null hides them all. Numbers never change. */
  only?: Finding | null;
  onSelect: (finding: Finding) => void;
}) {
  const radius = markerRadius(width, height, zoom, least);
  // A dark disc to correct, a light one to check: the difference stays without colour.
  const rank = (finding: Finding) => (finding.severity === 'error' ? 'is-error' : 'is-warning');
  const inside = (place: number, side: number) =>
    side > radius * 2 ? Math.min(side - radius, Math.max(radius, place)) : place;
  const places = findings.map((finding): [number, number] | null => {
    const position = finding.position_mm;
    if (only !== undefined && finding !== only) return null;
    if (!position || position.length !== 2 || !position.every(Number.isFinite)) return null;
    // A position off the physical format would draw a marker over nothing; the finding stays listed.
    if (position[0] < 0 || position[0] > width || position[1] < 0 || position[1] > height) return null;
    // At the edge, the drawing would cut the number in half. The finding's own place stays under its marker.
    return [inside(position[0], width), inside(position[1], height)];
  });
  const numbered = numberedPlaces(places, radius, findings, selected ? findings.indexOf(selected) : -1);
  return (
    <g className="finding-markers">
      {findings.map(
        (finding, i) =>
          places[i] &&
          !numbered.has(i) && (
            <circle
              key={`point-${i}`}
              className={'finding-dot ' + rank(finding)}
              cx={finding.position_mm![0]}
              cy={finding.position_mm![1]}
              r={radius * 0.3}
              vectorEffect="non-scaling-stroke"
              onClick={() => onSelect(finding)}
            />
          ),
      )}
      {findings.map((finding, i) => {
        if (!places[i] || !numbered.has(i)) return null;
        const [x, y] = places[i];
        return (
          <g
            key={i}
            role="button"
            tabIndex={0}
            aria-label={`Observation ${i + 1} : ${cuttingFindingTitle(String(finding.code))}`}
            aria-pressed={selected === finding}
            className={rank(finding) + (selected === finding ? ' selected' : '')}
            onPointerDown={(e) => e.stopPropagation()}
            onClick={(e) => {
              e.stopPropagation();
              onSelect(finding);
            }}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                e.stopPropagation();
                onSelect(finding);
              }
            }}
          >
            <circle cx={x} cy={y} r={radius} vectorEffect="non-scaling-stroke" />
            <text
              x={x}
              y={y}
              fontSize={radius * (i < 99 ? 1.2 : i < 999 ? 0.95 : 0.75)}
              textAnchor="middle"
              dominantBaseline="central"
            >
              {i + 1}
            </text>
          </g>
        );
      })}
    </g>
  );
}
