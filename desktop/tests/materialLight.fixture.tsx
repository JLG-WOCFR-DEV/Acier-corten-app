/** The metal view of a drawn panel under each light: round holes, wide and narrow slots, square openings.
 * `materialLight` drives it from a recipe or a capture script; no project, worker or solver. */
import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import Plate3D, { type SharedView } from '../src/Plate3D';
import { defaultAppearance, type MaterialAppearance } from '../src/materialAppearance';
import type { ViewData } from '../src/plateGeometry';
import { defaultSun, type SunSetting } from '../src/view3d/sun';
import '../src/probe/shadcn.css';
import '../src/theme/atelier.css';
import '../src/style.css';
import '../src/workbench.css';

// The recipe reads pixels after the frame is shown.
const getContext = HTMLCanvasElement.prototype.getContext as (...args: unknown[]) => unknown;
HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, kind: string, options?: object) {
  return getContext.call(this, kind, kind === 'webgl2' ? { ...options, preserveDrawingBuffer: true } : options);
} as typeof HTMLCanvasElement.prototype.getContext;

const w = 900,
  h = 1800;
const circle = (cx: number, cy: number, r: number) =>
  Array.from({ length: 64 }, (_, i) => [
    cx + r * Math.cos((-i / 64) * Math.PI * 2),
    cy + r * Math.sin((-i / 64) * Math.PI * 2),
  ]);
const rect = (x: number, y: number, width: number, height: number) => [
  [x, y],
  [x, y + height],
  [x + width, y + height],
  [x + width, y],
];
/** Openings by name: centre in the plate's frame (Y up) and clear width, in millimetres. */
export const openings = {
  hole: { x: 450, y: 1500, width: 200 },
  slot: { x: 250, y: 900, width: 40 },
  thin: { x: 650, y: 900, width: 8 },
  square: { x: 450, y: 300, width: 160 },
};
/** Frozen: a view that wrote to the panel would throw. */
const freeze = <T,>(value: T): T => {
  if (value && typeof value === 'object') Object.values(Object.freeze(value)).forEach(freeze);
  return value;
};
const panel = (thickness: number) =>
  freeze({
    schema_version: 1,
    kind: 'geometry',
    panel: 1,
    current: true,
    revision_id: 'fixture-light',
    width_mm: w,
    height_mm: h,
    thickness_mm: thickness,
    mass_kg: 30,
    weight_N: 294.2,
    polygons: [
      {
        outer: [
          [0, 0],
          [w, 0],
          [w, h],
          [0, h],
        ],
        holes: [
          circle(450, 1500, 100),
          circle(200, 1500, 40),
          circle(700, 1500, 40),
          ...[150, 250, 350].map((x) => rect(x - 20, 600, 40, 600)),
          ...[600, 650, 700, 750].map((x) => rect(x - 4, 600, 8, 600)),
          rect(370, 220, 160, 160),
          rect(120, 220, 160, 160),
          rect(620, 220, 160, 160),
        ],
      },
    ],
  } as ViewData);
/** One error on the metal, 100 mm above the bottom edge. */
const findings = [{ code: 'THIN_METAL', severity: 'error', position_mm: [w / 2, h - 100] }];
type Pose = { position: [number, number, number]; target: [number, number, number] };
type Setting = {
  appearance?: Partial<MaterialAppearance>;
  sun?: Partial<SunSetting>;
  thickness?: number;
  pose?: Pose;
};
export const materialLight = {} as { set: (next: Setting) => void };

function Fixture() {
  const [setting, setSetting] = useState<Setting>({}),
    [data, setData] = useState(() => panel(3)),
    [shared, setShared] = useState<SharedView>({});
  materialLight.set = (next) => {
    if (next.thickness && next.thickness !== data.thickness_mm) setData(panel(next.thickness));
    setShared((view) => ({
      ...view,
      appearance: { ...defaultAppearance, ...view.appearance, ...next.appearance },
      sun: { ...defaultSun, ...view.sun, ...next.sun },
    }));
    setSetting((current) => ({ ...current, ...next }));
  };
  return (
    <main className="app" style={{ maxWidth: 1400, margin: 'auto', padding: 0 }}>
      <Plate3D
        data={data}
        unsaved={false}
        initialView="iso"
        findings={findings}
        shared={shared}
        onShared={(change) => setShared((view) => ({ ...view, ...change }))}
        camera={setting.pose ? { ...setting.pose, up: [0, 1, 0], owner: 'fixture' } : null}
      />
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
