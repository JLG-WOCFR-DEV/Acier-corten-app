import { useEffect, useMemo, useRef, useState } from 'react';
import { resultGeometry, solidGeometry, type Point3, type ViewData } from './plateGeometry';
import { overlaySymbols } from './loadOverlay';

/** CPU projection of the actual 3D faces; no WebGL required. */
export default function SoftwarePlate3D({ data, amplification }: { data: ViewData; amplification: number }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [rotation, setRotation] = useState([0.15, -0.45]),
    [zoom, setZoom] = useState(1);
  const drag = useRef<number[] | null>(null);
  const meshes = useMemo(
    () => (data.kind === 'result' ? Object.values(resultGeometry(data, amplification)) : [solidGeometry(data)]),
    [data, amplification],
  );
  useEffect(
    () => () => {
      for (const mesh of meshes) mesh.dispose();
    },
    [meshes],
  );
  useEffect(() => {
    const ctx = canvas.current?.getContext('2d');
    if (!ctx) return;
    const width = 1000,
      height = 760;
    ctx.fillStyle = '#20252a';
    ctx.fillRect(0, 0, width, height);
    const [rx, ry] = rotation,
      cx = Math.cos(rx),
      sx = Math.sin(rx),
      cy = Math.cos(ry),
      sy = Math.sin(ry);
    const span = Math.max(data.width_mm, data.height_mm, (data.max_displacement_mm ?? 0) * amplification * 2);
    const scale = ((0.8 * Math.min(width, height)) / span) * zoom;
    function rotate(x: number, y: number, z: number): Point3 {
      const a = cy * x + sy * z,
        b = -sy * x + cy * z;
      return [a, cx * y - sx * b, sx * y + cx * b];
    }
    const project = (p: Point3): Point3 => [width / 2 + p[0] * scale, height / 2 - p[1] * scale, p[2]];
    const triangles: { p: Point3[]; depth: number; color: string }[] = [];
    for (const mesh of meshes) {
      const p = mesh.getAttribute('position'),
        indices = mesh.getIndex(),
        count = indices?.count ?? p.count;
      for (let i = 0; i < count; i += 3) {
        const points: Point3[] = [];
        for (let k = 0; k < 3; k++) {
          const n = indices?.getX(i + k) ?? i + k;
          points.push(rotate(p.getX(n), p.getY(n), p.getZ(n)));
        }
        const [a, b, c] = points;
        const ux = b[0] - a[0],
          uy = b[1] - a[1],
          uz = b[2] - a[2],
          vx = c[0] - a[0],
          vy = c[1] - a[1],
          vz = c[2] - a[2];
        const nx = uy * vz - uz * vy,
          ny = uz * vx - ux * vz,
          nz = ux * vy - uy * vx;
        const light = 0.38 + 0.58 * Math.abs((nx * 0.3 + ny * 0.4 + nz * 0.86) / (Math.hypot(nx, ny, nz) || 1));
        triangles.push({
          p: points.map(project),
          depth: (a[2] + b[2] + c[2]) / 3,
          color: `hsl(22 45% ${light * 48}%)`,
        });
      }
    }
    triangles.sort((a, b) => a.depth - b.depth);
    for (const t of triangles) {
      ctx.beginPath();
      ctx.moveTo(t.p[0][0], t.p[0][1]);
      ctx.lineTo(t.p[1][0], t.p[1][1]);
      ctx.lineTo(t.p[2][0], t.p[2][1]);
      ctx.closePath();
      ctx.fillStyle = t.color;
      ctx.fill();
    }
    const symbols = overlaySymbols(data);
    if (symbols) {
      ctx.strokeStyle = '#72b8ff';
      ctx.lineWidth = 3;
      for (const [a, b] of symbols.segments) {
        const p = project(rotate(...a)),
          q = project(rotate(...b));
        ctx.beginPath();
        ctx.moveTo(p[0], p[1]);
        ctx.lineTo(q[0], q[1]);
        ctx.stroke();
      }
      ctx.strokeStyle = '#fff';
      ctx.fillStyle = '#fff';
      for (const arrow of symbols.arrows) {
        const start = project(rotate(...arrow.origin));
        const end = project(rotate(...(arrow.origin.map((v, i) => v + arrow.length * arrow.direction[i]) as Point3)));
        ctx.beginPath();
        ctx.moveTo(start[0], start[1]);
        ctx.lineTo(end[0], end[1]);
        ctx.stroke();
        const angle = Math.atan2(end[1] - start[1], end[0] - start[0]);
        ctx.beginPath();
        ctx.moveTo(end[0], end[1]);
        ctx.lineTo(end[0] - 12 * Math.cos(angle - 0.45), end[1] - 12 * Math.sin(angle - 0.45));
        ctx.lineTo(end[0] - 12 * Math.cos(angle + 0.45), end[1] - 12 * Math.sin(angle + 0.45));
        ctx.fill();
      }
    }
  }, [meshes, rotation, zoom, data, amplification]);
  return (
    <section className="software-plate" aria-label="Vue 3D sans WebGL">
      <div className="weight-view-controls">
        <button onClick={() => setRotation([0, 0])}>Face</button>
        <button onClick={() => setRotation([0.15, -0.45])}>Perspective 3D</button>
        <button onClick={() => setZoom((v) => Math.min(4, v * 1.2))}>Zoom +</button>
        <button onClick={() => setZoom((v) => Math.max(0.2, v / 1.2))}>Zoom −</button>
        <label>
          Rotation{' '}
          <input
            aria-label="Rotation 3D"
            type="range"
            min={-180}
            max={180}
            value={(rotation[1] * 180) / Math.PI}
            onChange={(e) => setRotation([rotation[0], (Number(e.target.value) * Math.PI) / 180])}
          />
        </label>
        <label>
          Inclinaison{' '}
          <input
            aria-label="Inclinaison 3D"
            type="range"
            min={-90}
            max={90}
            value={(rotation[0] * 180) / Math.PI}
            onChange={(e) => setRotation([(Number(e.target.value) * Math.PI) / 180, rotation[1]])}
          />
        </label>
      </div>
      <canvas
        ref={canvas}
        width={1000}
        height={760}
        role="img"
        aria-label="Tôle en 3D sans WebGL"
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId);
          drag.current = [e.clientX, e.clientY, ...rotation];
        }}
        onPointerMove={(e) => {
          const d = drag.current;
          if (d) setRotation([d[2] + (e.clientY - d[1]) * 0.008, d[3] + (e.clientX - d[0]) * 0.008]);
        }}
        onPointerUp={() => {
          drag.current = null;
        }}
        onPointerCancel={() => {
          drag.current = null;
        }}
      />
      <p>Glisser pour tourner · bleu : appuis · flèche blanche : poids propre. Déplacement affiché ×{amplification}.</p>
    </section>
  );
}
