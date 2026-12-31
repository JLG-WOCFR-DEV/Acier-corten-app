/** The situation view on a drawn panel: no project, worker or solver. `situation` drives it from a recipe or a
 * capture script. */
import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import Plate3D from '../src/Plate3D';
import type { SituatedProject } from '../src/situatedProject';
import type { ViewData } from '../src/plateGeometry';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';

// The recipe reads pixels after the frame is shown.
const getContext = HTMLCanvasElement.prototype.getContext as (...args: unknown[]) => unknown;
HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, kind: string, options?: object) {
  return getContext.call(this, kind, kind === 'webgl2' ? { ...options, preserveDrawingBuffer: true } : options);
} as typeof HTMLCanvasElement.prototype.getContext;

export const width = 900,
  height = 1800;
const rect = (x: number, y: number, w: number, h: number) => [
  [x, y],
  [x, y + h],
  [x + w, y + h],
  [x + w, y],
];
/** Four rows of openings, 300 × 300 mm, wide enough to see the target through. */
const holes = [0, 1, 2, 3].flatMap((row) => [100, 500].map((x) => rect(x, 150 + row * 400, 300, 300)));
const freeze = <T,>(value: T): T => {
  if (value && typeof value === 'object') Object.values(Object.freeze(value)).forEach(freeze);
  return value;
};
/** Frozen: a view that wrote to the panel would throw. */
const data = freeze({
  schema_version: 1,
  kind: 'geometry',
  panel: 1,
  current: true,
  revision_id: 'fixture-situation',
  width_mm: width,
  height_mm: height,
  thickness_mm: 3,
  mass_kg: 21,
  weight_N: 206,
  polygons: [
    {
      outer: [
        [0, 0],
        [width, 0],
        [width, height],
        [0, height],
      ],
      holes,
    },
  ],
} as ViewData);
const posts = {
  schema_version: 1,
  wind_pressure_kN_m2: 0.6,
  cp_net: 1.3,
  load_factor: 1.5,
  supports: 'two_posts',
  brackets_per_edge: null,
  deflection_ratio: 100,
  source: '',
} as const;
export const situation = { exits: 0 } as { set: (next: Partial<SituatedProject>) => void; exits: number };

function Fixture() {
  const [project, setProject] = useState<SituatedProject>({ key: 'fixture', site: posts, panels: 1 });
  situation.set = (next) => setProject((current) => ({ ...current, ...next }));
  return (
    <main className="app" style={{ maxWidth: 1400, margin: 'auto', padding: 0 }}>
      <Plate3D
        data={data}
        unsaved={false}
        initialView="front"
        situated={project}
        findings={[{ code: 'THIN_METAL', severity: 'error', position_mm: [width / 2, height - 100] }]}
        onExit={() => situation.exits++}
      />
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
