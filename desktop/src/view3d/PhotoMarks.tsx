import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react';
import { REFERENCE_RANGE, type SitePhoto } from '../situation';

const MARKS = [
  { id: 'horizon', label: 'Horizon' },
  { id: 'foot', label: 'Pied du repère' },
  { id: 'top', label: 'Haut du repère' },
] as const;
type Mark = (typeof MARKS)[number]['id'];
/** Pixels of the small copy the marks are placed on. */
const PREVIEW_SIDE = 1200;
const clamp = (value: number) => Math.min(1, Math.max(0, value));
const percent = (value: number | undefined) => (value === undefined ? '' : Math.round(value * 10000) / 100);
/** The marks that are placed with one height or two coordinates, as changes of the photo. */
const placed = (mark: Mark, x: number, y: number): Partial<SitePhoto> =>
  mark === 'foot' ? { foot: { x: clamp(x), y: clamp(y) } } : { [mark]: clamp(y) };

/** Horizon and size reference of a local photo: by pointer, by arrow keys, or as numbers. */
export function PhotoMarks({
  photo,
  onChange,
  disabled,
}: {
  photo: SitePhoto;
  onChange: (change: Partial<SitePhoto>) => void;
  disabled: boolean;
}) {
  const [active, setActive] = useState<Mark>('horizon');
  const { image, width, height, horizon, foot, top } = photo;
  const picture = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = picture.current!,
      reduce = Math.min(1, PREVIEW_SIDE / Math.max(image.width, image.height));
    canvas.width = image.width * reduce;
    canvas.height = image.height * reduce;
    canvas.getContext('2d')?.drawImage(image, 0, 0, canvas.width, canvas.height);
  }, [image]);
  function point(event: PointerEvent<SVGSVGElement>) {
    if (disabled || (event.type === 'pointermove' && !event.buttons)) return;
    const matrix = event.currentTarget.getScreenCTM();
    if (!matrix) return;
    const at = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    if (event.type === 'pointerdown') event.currentTarget.setPointerCapture(event.pointerId);
    onChange(placed(active, at.x / width, at.y / height));
  }
  function nudge(event: KeyboardEvent) {
    const step = event.shiftKey ? 0.01 : 0.001,
      dx = event.key === 'ArrowLeft' ? -step : event.key === 'ArrowRight' ? step : 0,
      dy = event.key === 'ArrowUp' ? -step : event.key === 'ArrowDown' ? step : 0;
    if (disabled || (!dx && !dy)) return;
    event.preventDefault();
    const from = {
      x: foot?.x ?? 0.5,
      y: active === 'foot' ? (foot?.y ?? 0.85) : ((active === 'top' ? top : horizon) ?? 0.5),
    };
    onChange(placed(active, from.x + dx, from.y + dy));
  }
  const x = (foot?.x ?? 0.5) * width;
  const share = (label: string, value: number | undefined, change: (value: number) => Partial<SitePhoto>) => (
    <label>
      {label}
      <input
        type="number"
        min={0}
        max={100}
        step={0.1}
        value={percent(value)}
        disabled={disabled}
        onChange={(event) => {
          const next = event.target.valueAsNumber;
          if (next >= 0 && next <= 100) onChange(change(next / 100));
        }}
      />
    </label>
  );
  return (
    <div className="site-photo">
      <p>
        Le repère est un objet debout de hauteur connue, posé là où ira le panneau : une porte, un poteau, une personne.
        L’horizon est la hauteur de l’objectif : la limite du ciel au loin, ou le point où se rejoignent les lignes
        fuyantes.
      </p>
      <div role="group" aria-label="Repère à placer">
        {MARKS.map(({ id, label }) => (
          <button key={id} type="button" aria-pressed={active === id} disabled={disabled} onClick={() => setActive(id)}>
            {label}
          </button>
        ))}
      </div>
      <div className="site-photo-frame">
        <canvas ref={picture} aria-hidden="true" />
        <svg
          viewBox={`0 0 ${width} ${height}`}
          role="application"
          tabIndex={0}
          aria-label={`Photo du site. Cliquez ou utilisez les flèches pour placer : ${MARKS.find((m) => m.id === active)!.label.toLowerCase()}`}
          onPointerDown={point}
          onPointerMove={point}
          onKeyDown={nudge}
        >
          {(['under', 'over'] as const).map((layer) => (
            <g key={layer} className={`site-photo-marks is-${layer}`}>
              {horizon !== undefined && (
                <line x1={0} x2={width} y1={horizon * height} y2={horizon * height} data-mark="horizon" />
              )}
              {foot && top !== undefined && (
                <line x1={x} x2={x} y1={top * height} y2={foot.y * height} data-mark="height" />
              )}
              {foot && (
                <line
                  x1={x - width * 0.06}
                  x2={x + width * 0.06}
                  y1={foot.y * height}
                  y2={foot.y * height}
                  data-mark="foot"
                />
              )}
              {top !== undefined && (
                <line x1={x - width * 0.04} x2={x + width * 0.04} y1={top * height} y2={top * height} data-mark="top" />
              )}
            </g>
          ))}
        </svg>
      </div>
      <div className="site-photo-values">
        <label>
          Hauteur réelle du repère (mm)
          <input
            type="number"
            min={REFERENCE_RANGE.min}
            max={REFERENCE_RANGE.max}
            step={10}
            defaultValue={photo.reference_mm ?? ''}
            disabled={disabled}
            onChange={(event) => {
              const next = event.target.valueAsNumber;
              onChange({ reference_mm: Number.isFinite(next) ? next : undefined });
            }}
          />
        </label>
        {share('Horizon (% depuis le haut)', horizon, (value) => ({ horizon: value }))}
        {share('Pied (% depuis la gauche)', foot?.x, (value) => ({ foot: { x: value, y: foot?.y ?? 0.85 } }))}
        {share('Pied (% depuis le haut)', foot?.y, (value) => ({ foot: { x: foot?.x ?? 0.5, y: value } }))}
        {share('Haut (% depuis le haut)', top, (value) => ({ top: value }))}
      </div>
    </div>
  );
}
