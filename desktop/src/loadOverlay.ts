import type { Point3, ViewData } from './plateGeometry';
export type LoadContext =
  | { status: 'unavailable'; reason: string }
  | {
      status: 'available';
      coordinates: 'mechanical_y_up';
      support: 'clamped_bottom' | 'clamped_perimeter' | 'simply_supported_perimeter';
      support_segments_mm: [Point3, Point3][];
      anchors: { position_mm: Point3; dofs: number[] }[];
      pressure_MPa: number;
      pressure_force_N: Point3;
      pressure_points_mm: Point3[];
      gravity_m_s2: Point3;
      gravity_force_N: Point3;
      centroid_mm: Point3;
      applied_force_N: Point3;
      symbol_convention: 'undeformed_reference_schematic_lengths';
      source: string;
    };
export const supportNames = {
  clamped_bottom: 'Encastrement du bord inférieur',
  clamped_perimeter: 'Encastrement périphérique idéal',
  simply_supported_perimeter: 'Appui simple périphérique · Uz bloqué',
};
export function overlaySymbols(data: ViewData) {
  const context = data.load_context;
  if (!context || context.status !== 'available') return null;
  const center = (p: Point3): Point3 => [p[0] - data.width_mm / 2, p[1] - data.height_mm / 2, p[2]];
  const length = Math.max(data.width_mm, data.height_mm) * 0.22;
  const arrows: { origin: Point3; direction: Point3; length: number; kind: 'pressure' | 'gravity' }[] = [];
  if (context.pressure_MPa !== 0)
    for (const p of context.pressure_points_mm) {
      const sign = context.pressure_MPa > 0 ? 1 : -1,
        point = center(p);
      // Arrow ends at the shell face; sign follows the recorded mechanical +Z traction.
      point[2] -= sign * (length + data.thickness_mm / 2);
      arrows.push({ origin: point, direction: [0, 0, sign], length, kind: 'pressure' });
    }
  const magnitude = Math.hypot(...context.gravity_force_N);
  if (magnitude > 0)
    arrows.push({
      origin: center(context.centroid_mm),
      direction: context.gravity_force_N.map((v) => v / magnitude) as Point3,
      length,
      kind: 'gravity',
    });
  return {
    segments: context.support_segments_mm.map(([a, b]) => [center(a), center(b)] as [Point3, Point3]),
    anchors: context.anchors.map((a) => ({ ...a, position_mm: center(a.position_mm) })),
    arrows,
  };
}
