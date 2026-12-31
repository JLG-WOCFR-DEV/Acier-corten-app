/** Findings drawn on the 3D plate (V8): front view, a tap at the canvas centre must select the centre finding.
 * The result is written in the page, so a headless capture shows it; no project, worker or solver. */
import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import Plate3D from '../src/Plate3D';
import type { ViewData } from '../src/plateGeometry';
import '../src/style.css';
import '../src/workbench.css';

const w = 600,
  h = 900,
  t = 3;
const circle = (cx: number, cy: number, r: number) =>
  Array.from({ length: 48 }, (_, i) => [
    cx + r * Math.cos((-i / 48) * Math.PI * 2),
    cy + r * Math.sin((-i / 48) * Math.PI * 2),
  ]);
const data = {
  schema_version: 1,
  kind: 'geometry',
  panel: 1,
  current: true,
  revision_id: 'fixture-findings',
  width_mm: w,
  height_mm: h,
  thickness_mm: t,
  mass_kg: 12,
  weight_N: 117.7,
  polygons: [
    {
      outer: [
        [0, 0],
        [w, 0],
        [w, h],
        [0, h],
      ],
      holes: [circle(150, 700, 60), circle(450, 200, 60)],
    },
  ],
} as ViewData;
// Drawing frame, Y down: the second finding is the plate centre, the third sits near the top-left hole.
const findings = [
  { code: 'EMPTY', message: 'Sans position' },
  { code: 'THIN_METAL', position_mm: [w / 2, h / 2] },
  { code: 'CLOSE_CUTS', severity: 'error', position_mm: [150, 140] },
  { code: 'OFF', position_mm: [-10, 20] },
];
function Fixture() {
  const [selected, setSelected] = useState<(typeof findings)[number] | null>(null);
  return (
    <main className="app" style={{ maxWidth: 1280, margin: 'auto', padding: 0 }}>
      <output data-testid="selected" style={{ fontSize: 24 }}>
        {selected ? `Sélection : ${selected.code}` : 'Aucune sélection'}
      </output>
      <Plate3D
        data={data}
        unsaved={false}
        initialView="front"
        findings={findings}
        selectedFinding={selected}
        onSelectFinding={(finding) => setSelected(finding as (typeof findings)[number])}
      />
    </main>
  );
}
createRoot(document.getElementById('root')!).render(<Fixture />);
setTimeout(() => {
  const canvas = document.querySelector('canvas')!;
  const rect = canvas.getBoundingClientRect();
  const at = {
    clientX: rect.left + rect.width / 2,
    clientY: rect.top + rect.height / 2,
    button: 0,
    pointerId: 1,
    bubbles: true,
  };
  canvas.dispatchEvent(new PointerEvent('pointerdown', at));
  canvas.dispatchEvent(new PointerEvent('pointerup', at));
}, 6000);
