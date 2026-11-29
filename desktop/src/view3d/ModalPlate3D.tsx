import { useEffect, useRef, useState } from 'react';
import { number } from '../workbench/display';
import type { StabilityResult } from '../services/contracts/responses';

/** Orthographic projection of the computed midsurface, with a dimensionless normal amplitude. */
export default function ModalPlate3D({ result }: { result: StabilityResult }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [mode, setMode] = useState(0);
  const [angle, setAngle] = useState(38);
  useEffect(() => {
    const context = canvas.current?.getContext('2d');
    if (!context) return;
    const size = 512;
    const radians = (angle * Math.PI) / 180;
    const sin = Math.sin(radians),
      cos = Math.cos(radians);
    let xmin = Infinity,
      xmax = -Infinity,
      ymin = Infinity,
      ymax = -Infinity;
    for (const [x, y] of result.points) {
      xmin = Math.min(xmin, x);
      xmax = Math.max(xmax, x);
      ymin = Math.min(ymin, y);
      ymax = Math.max(ymax, y);
    }
    const extent = Math.max(xmax - xmin, ymax - ymin, 1);
    const scale = (size * 0.78) / extent;
    const values = result.amplitudes[mode];
    const points = result.points.map(([x, y], i) => {
      const dx = x - (xmin + xmax) / 2,
        dy = y - (ymin + ymax) / 2;
      const z = values[i] * extent * 0.12;
      return [size / 2 + scale * (dx * cos + z * sin), size / 2 - scale * dy, -dx * sin + z * cos];
    });
    const faces = result.triangles.map(([a, b, c]) => ({ a, b, c, depth: points[a][2] + points[b][2] + points[c][2] }));
    faces.sort((a, b) => a.depth - b.depth);
    context.clearRect(0, 0, size, size);
    for (const { a, b, c } of faces) {
      const mean = (values[a] + values[b] + values[c]) / 3;
      context.fillStyle = 'hsl(18 40% ' + (48 + mean * 24) + '%)';
      context.beginPath();
      context.moveTo(points[a][0], points[a][1]);
      context.lineTo(points[b][0], points[b][1]);
      context.lineTo(points[c][0], points[c][1]);
      context.closePath();
      context.fill();
    }
  }, [result, mode, angle]);
  return (
    <section className="form-group" aria-label="Déformée modale">
      <label className="field">
        Mode et facteur critique
        <select value={mode} onChange={(e) => setMode(Number(e.target.value))}>
          {result.factors.map((factor, i) => (
            <option key={i} value={i}>
              Mode {i + 1} · × {number(factor, 5)}
            </option>
          ))}
        </select>
      </label>
      <canvas
        ref={canvas}
        width={512}
        height={512}
        className="modal-plate-canvas"
        role="img"
        aria-label={'Déformée normalisée du mode ' + (mode + 1)}
      />
      <label className="field">
        Rotation · {angle}°
        <input type="range" min="-90" max="90" value={angle} onChange={(e) => setAngle(Number(e.target.value))} />
      </label>
      <p className="helper">
        La forme représente le déplacement normal relatif (pic normalisé à 1). Son amplitude graphique est arbitraire.
      </p>
    </section>
  );
}
