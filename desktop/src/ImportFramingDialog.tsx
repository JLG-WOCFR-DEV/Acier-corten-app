import { useEffect, useId, useRef, useState } from 'react';
import { ActionIcon, IconButton } from './ActionIcon';
import Field from './workbench/Field';
import IssueNotice from './IssueNotice';
import { operationIssue, parseError } from './actionableError';
import {
  adaptDimensions,
  changeFramingMode,
  frameLayout,
  initialFraming,
  moveFraming,
  type FrameDimensions,
  type FramingOptions,
} from './importFraming';
import './importFraming.css';

type Input = { width: number; height: number; image: string; invert: boolean };
type Base = { path: string; updated_utc: string; source_sha256: string };
export default function ImportFramingDialog({
  input,
  base,
  dimensions,
  saved,
  busy,
  error,
  onClose,
  onApply,
}: {
  input: Input;
  base: Base;
  dimensions: FrameDimensions;
  saved?: FramingOptions;
  busy: boolean;
  error: string;
  onClose: () => void;
  onApply: (base: Base, options: FramingOptions, dimensions: FrameDimensions) => Promise<boolean>;
}) {
  const dialog = useRef<HTMLDialogElement>(null),
    svg = useRef<SVGSVGElement>(null),
    clip = useId();
  const opener = useRef<HTMLElement | null>(null);
  const [identity] = useState(() => ({ ...base }));
  const [options, setOptions] = useState(() => (saved ? { ...saved } : initialFraming()));
  const [size, setSize] = useState(() => ({ ...dimensions }));
  const [applying, setApplying] = useState(false);
  const drag = useRef<{
    id: number;
    x: number;
    y: number;
    options: FramingOptions;
    layout: NonNullable<ReturnType<typeof frameLayout>>;
  } | null>(null);
  const target = options.mode === 'adapt' ? adaptDimensions(input.width, input.height, size) : size;
  const layout = frameLayout(input.width, input.height, target, options);
  const locked = busy || applying;
  const conflict = !!error && parseError(error).code === 'import_framing_conflict';
  const changed =
    base.path !== identity.path ||
    base.source_sha256 !== identity.source_sha256 ||
    base.updated_utc !== identity.updated_utc;
  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    opener.current ??= document.activeElement as HTMLElement | null;
    element.showModal();
    return () => {
      element.close();
      requestAnimationFrame(() => {
        if (!element.isConnected && opener.current?.isConnected) opener.current.focus();
      });
    };
  }, []);
  const point = (clientX: number, clientY: number) => {
    const matrix = svg.current?.getScreenCTM();
    if (!matrix) return null;
    const p = new DOMPoint(clientX, clientY).matrixTransform(matrix.inverse());
    return { x: p.x, y: p.y };
  };
  return (
    <dialog
      ref={dialog}
      className="import-framing-dialog"
      aria-labelledby="framing-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!locked) onClose();
      }}
    >
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          if (!layout || locked || changed || conflict) return;
          setApplying(true);
          try {
            await onApply(identity, options, target);
          } finally {
            setApplying(false);
          }
        }}
      >
        <header>
          <h2 id="framing-title">Cadrer l’image</h2>
          <IconButton icon="close" label="Fermer le cadrage" disabled={locked} onClick={onClose} />
        </header>
        <div className="framing-modes" role="group" aria-label="Choix de cadrage">
          {(
            [
              ['crop', 'crop', 'Recadrer'],
              ['pad', 'border', 'Marges vides'],
              ['adapt', 'format', 'Adapter le format'],
            ] as const
          ).map(([mode, icon, label]) => (
            <button
              type="button"
              key={mode}
              aria-pressed={options.mode === mode}
              disabled={locked}
              onClick={() => {
                drag.current = null;
                setOptions((current) => changeFramingMode(current, mode));
              }}
            >
              <ActionIcon name={icon} />
              {label}
            </button>
          ))}
        </div>
        <div className="framing-body">
          <section className="framing-preview" aria-label="Aperçu du cadrage">
            {layout ? (
              <svg
                ref={svg}
                viewBox={`${-layout.width * 0.05} ${-layout.height * 0.05} ${layout.width * 1.1} ${layout.height * 1.1}`}
                tabIndex={0}
                role="img"
                aria-label="Image dans le format choisi. Glissez ou utilisez les flèches pour la déplacer."
                style={{ touchAction: 'none' }}
                onPointerDown={(event) => {
                  if (locked || options.mode === 'adapt' || event.button !== 0 || !event.isPrimary) return;
                  const p = point(event.clientX, event.clientY);
                  if (!p) return;
                  event.currentTarget.setPointerCapture(event.pointerId);
                  drag.current = { id: event.pointerId, ...p, options: { ...options }, layout };
                }}
                onPointerMove={(event) => {
                  const start = drag.current,
                    p = point(event.clientX, event.clientY);
                  if (!start || !p || locked || event.pointerId !== start.id) return;
                  setOptions(moveFraming(start.options, p.x - start.x, p.y - start.y, start.layout));
                }}
                onPointerUp={() => {
                  drag.current = null;
                }}
                onPointerCancel={() => {
                  drag.current = null;
                }}
                onLostPointerCapture={() => {
                  drag.current = null;
                }}
                onKeyDown={(event) => {
                  if (locked) return;
                  const vectors: Record<string, number[]> = {
                    ArrowLeft: [-1, 0],
                    ArrowRight: [1, 0],
                    ArrowUp: [0, -1],
                    ArrowDown: [0, 1],
                  };
                  const direction = vectors[event.key];
                  if (!direction) return;
                  event.preventDefault();
                  const amount = Math.min(layout.width, layout.height) * (event.shiftKey ? 0.05 : 0.01);
                  setOptions((current) => moveFraming(current, direction[0] * amount, direction[1] * amount, layout));
                }}
              >
                <defs>
                  <clipPath id={clip}>
                    <rect width={layout.width} height={layout.height} />
                  </clipPath>
                </defs>
                <image
                  href={input.image}
                  x={layout.x}
                  y={layout.y}
                  width={layout.imageWidth}
                  height={layout.imageHeight}
                  preserveAspectRatio="xMidYMid meet"
                  opacity=".18"
                />
                <rect width={layout.width} height={layout.height} fill="white" />
                <g clipPath={`url(#${clip})`}>
                  <image
                    href={input.image}
                    x={layout.x}
                    y={layout.y}
                    width={layout.imageWidth}
                    height={layout.imageHeight}
                    preserveAspectRatio="xMidYMid meet"
                    style={{ filter: input.invert ? 'invert(1)' : undefined }}
                  />
                </g>
                {Array.from({ length: target.panels - 1 }, (_, i) => (
                  <rect
                    key={i}
                    x={(i + 1) * target.panel_width_mm + i * target.gap_mm}
                    width={target.gap_mm}
                    height={layout.height}
                    fill="#d68b48"
                    fillOpacity=".45"
                  />
                ))}
                <rect
                  width={layout.width}
                  height={layout.height}
                  fill="none"
                  stroke="#cd7d38"
                  strokeWidth={Math.max(layout.width, layout.height) / 300}
                />
              </svg>
            ) : (
              <p role="status">Complétez les dimensions pour voir le cadrage.</p>
            )}
            {layout && (
              <p>
                {options.mode === 'adapt'
                  ? 'Le format suit les proportions de l’image.'
                  : 'Glissez l’image • flèches pour déplacer.'}
              </p>
            )}
            <span className="helper">Aperçu de l’image source ; les contours seront contrôlés après application.</span>
          </section>
          <fieldset disabled={locked} className="framing-controls">
            <legend>Format en mm</legend>
            <div className="form-pair">
              <Field
                label="Largeur / panneau"
                value={size.panel_width_mm}
                unit="mm"
                min={1}
                required
                onChange={(value) => setSize((current) => ({ ...current, panel_width_mm: value }))}
              />
              {options.mode === 'adapt' ? (
                <label className="field">
                  <span>Hauteur adaptée</span>
                  <output>
                    {Number.isFinite(target.panel_height_mm)
                      ? target.panel_height_mm.toLocaleString('fr-FR', { maximumFractionDigits: 2 })
                      : '—'}{' '}
                    mm
                  </output>
                </label>
              ) : (
                <Field
                  label="Hauteur"
                  value={size.panel_height_mm}
                  unit="mm"
                  min={1}
                  required
                  onChange={(value) => setSize((current) => ({ ...current, panel_height_mm: value }))}
                />
              )}
            </div>
            <div className="form-pair">
              <label className="field">
                <span>Panneaux</span>
                <select
                  value={size.panels}
                  onChange={(event) => setSize((current) => ({ ...current, panels: Number(event.target.value) }))}
                >
                  {[1, 2, 3].map((n) => (
                    <option key={n}>{n}</option>
                  ))}
                </select>
              </label>
              <Field
                label="Intervalle"
                value={size.gap_mm}
                unit="mm"
                min={0}
                required
                onChange={(value) => setSize((current) => ({ ...current, gap_mm: value }))}
              />
            </div>
            {options.mode === 'crop' && (
              <label className="field">
                <span>Zoom · {Math.round(options.zoom * 100)} %</span>
                <input
                  type="range"
                  min="1"
                  max="10"
                  step=".05"
                  value={options.zoom}
                  onChange={(event) => setOptions((current) => ({ ...current, zoom: Number(event.target.value) }))}
                />
              </label>
            )}
            {options.mode === 'pad' && (
              <label className="field">
                <span>Marges · {Math.round(options.margin * 100)} %</span>
                <input
                  type="range"
                  min="0"
                  max=".45"
                  step=".01"
                  value={options.margin}
                  onChange={(event) => setOptions((current) => ({ ...current, margin: Number(event.target.value) }))}
                />
              </label>
            )}
            {options.mode !== 'adapt' && (
              <>
                <button
                  type="button"
                  onClick={() => setOptions((current) => ({ ...current, position_x: 0.5, position_y: 0.5 }))}
                >
                  <ActionIcon name="frame" />
                  Centrer
                </button>
                <details>
                  <summary>Position précise</summary>
                  <Field
                    label="Position horizontale"
                    value={options.position_x * 100}
                    unit="%"
                    min={0}
                    onChange={(value) =>
                      setOptions((current) => ({ ...current, position_x: Math.max(0, Math.min(1, value / 100)) }))
                    }
                  />
                  <Field
                    label="Position verticale"
                    value={options.position_y * 100}
                    unit="%"
                    min={0}
                    onChange={(value) =>
                      setOptions((current) => ({ ...current, position_y: Math.max(0, Math.min(1, value / 100)) }))
                    }
                  />
                </details>
              </>
            )}
            <p className="helper">
              {options.mode === 'pad'
                ? 'Les marges sont du vide, sans ajout de métal.'
                : !layout
                  ? 'Le cadrage reste à compléter.'
                  : layout.clipped
                    ? 'Ce cadrage retire une partie de l’image.'
                    : 'L’image reste entière.'}{' '}
              L’original est conservé.
            </p>
          </fieldset>
        </div>
        {changed && <p role="alert">Le projet a changé. Fermez et rouvrez le cadrage.</p>}
        {error && <IssueNotice alert issue={operationIssue(error)} />}
        <footer>
          <button type="button" disabled={locked} onClick={onClose}>
            Annuler
          </button>
          <button type="submit" className="primary" disabled={!layout || locked || changed || conflict}>
            <ActionIcon name="check" />
            {applying ? 'Application…' : 'Appliquer et vérifier'}
          </button>
        </footer>
      </form>
    </dialog>
  );
}
