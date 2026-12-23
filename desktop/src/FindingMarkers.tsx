import { cuttingFindingTitle } from './cuttingFindings';

type Finding = { code?: unknown; severity?: unknown; position_mm?: number[] | null; [key: string]: unknown };
export default function FindingMarkers({
  findings,
  width,
  height,
  selected,
  onSelect,
}: {
  findings: Finding[];
  width: number;
  height: number;
  selected?: Finding | null;
  onSelect: (finding: Finding) => void;
}) {
  const radius = Math.max(width, height) / 45;
  const inside = (place: number, side: number) =>
    side > radius * 2 ? Math.min(side - radius, Math.max(radius, place)) : place;
  return (
    <g className="finding-markers">
      {findings.map((finding, i) => {
        const position = finding.position_mm;
        if (!position || position.length !== 2 || !position.every(Number.isFinite)) return null;
        // A position off the physical format would draw a marker over nothing; the finding stays listed.
        if (position[0] < 0 || position[0] > width || position[1] < 0 || position[1] > height) return null;
        // At the edge, the drawing would cut the number in half. The finding's own place stays under its marker.
        const [x, y] = [inside(position[0], width), inside(position[1], height)];
        return (
          <g
            key={i}
            role="button"
            tabIndex={0}
            aria-label={`Observation ${i + 1} : ${cuttingFindingTitle(String(finding.code))}`}
            aria-pressed={selected === finding}
            className={selected === finding ? 'selected' : ''}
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
            <text x={x} y={y} fontSize={radius * 1.2} textAnchor="middle" dominantBaseline="central">
              {i + 1}
            </text>
          </g>
        );
      })}
    </g>
  );
}
