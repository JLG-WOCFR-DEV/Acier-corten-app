import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react';
import { ActionIcon, IconButton } from './ActionIcon';
import Field from './workbench/Field';
import PanelFormatSelect from './workbench/PanelFormatSelect';
import IssueNotice from './IssueNotice';
import { operationIssue } from './actionableError';
import { frameWidth, type FrameDimensions, type PhotoInput } from './importFraming';
import { canvasSize } from './platesPreview';
import {
  CORNER_NAMES,
  coarsestMm,
  initialCorners,
  moveCorner,
  straightenPixels,
  validCorners,
  type Corners,
} from './straighten';
import './straighten.css';

/** Longest side of the face-on preview, in pixels. */
const PREVIEW_SIDE = 420;
const LENS_ZOOM = 6;
const arrows: Record<string, readonly [number, number]> = {
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
  ArrowUp: [0, -1],
  ArrowDown: [0, 1],
};
const percent = (v: number) => (v * 100).toLocaleString('fr-FR', { maximumFractionDigits: 1 });

/** Four corners placed on the photograph; the engine keeps the photograph and straightens a copy. */
export default function StraightenDialog({
  photo,
  dimensions,
  busy,
  stale,
  error,
  onClose,
  onApply,
}: {
  photo: PhotoInput;
  dimensions: FrameDimensions;
  busy: boolean;
  /** The project changed since the dialog opened: applying would be refused. */
  stale: boolean;
  error: string;
  onClose: () => void;
  onApply: (corners: Corners, dimensions: FrameDimensions) => Promise<boolean>;
}) {
  const dialog = useRef<HTMLDialogElement>(null),
    svg = useRef<SVGSVGElement>(null),
    canvas = useRef<HTMLCanvasElement>(null),
    ids = useId();
  const [corners, setCorners] = useState<Corners>(() => photo.corners ?? initialCorners());
  const [size, setSize] = useState(() => ({ ...dimensions }));
  const [active, setActive] = useState(0);
  const [pixels, setPixels] = useState<ImageData | null>(null);
  const [unreadable, setUnreadable] = useState(false);
  const [applying, setApplying] = useState(false);
  const drag = useRef<{ id: number; index: number; dx: number; dy: number } | null>(null);
  const locked = busy || applying;
  const width = frameWidth(size),
    height = size.panel_height_mm;
  const measured = width > 0 && height > 0 && Number.isFinite(width / height);
  const valid = validCorners(corners);
  const ready = measured && valid;

  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    const opener = document.activeElement as HTMLElement | null;
    element.showModal();
    return () => {
      element.close();
      requestAnimationFrame(() => {
        if (!element.isConnected && opener?.isConnected) opener.focus();
      });
    };
  }, []);
  useEffect(() => {
    let cancelled = false;
    const image = new Image();
    image.src = photo.image;
    image
      .decode()
      .then(() => {
        if (cancelled) return;
        const copy = document.createElement('canvas');
        copy.width = image.naturalWidth;
        copy.height = image.naturalHeight;
        const context = copy.getContext('2d', { willReadFrequently: true });
        if (!context) return setUnreadable(true);
        context.drawImage(image, 0, 0);
        setPixels(context.getImageData(0, 0, copy.width, copy.height));
      })
      .catch(() => !cancelled && setUnreadable(true));
    return () => {
      cancelled = true;
    };
  }, [photo.image]);
  const preview = useMemo(() => (measured ? canvasSize(width, height, PREVIEW_SIDE) : null), [measured, width, height]);
  useEffect(() => {
    const context = canvas.current?.getContext('2d');
    if (!context || !pixels || !preview || !valid) return;
    const target = context.createImageData(preview.width, preview.height);
    target.data.set(straightenPixels(pixels, corners, preview.width, preview.height));
    context.putImageData(target, 0, 0);
  }, [pixels, preview, corners, valid]);

  const detail = ready ? coarsestMm(corners, photo, width, height) : null;
  const unit = Math.max(photo.width, photo.height) / 100;
  const at = corners.map(([x, y]) => [x * photo.width, y * photo.height]);
  const outline = at.map((p) => p.join(' ')).join(' L ');
  const lens = Math.max(photo.width, photo.height) / LENS_ZOOM;
  // Lines through the corner, with a gap that leaves its exact place visible.
  const cross = [
    [-1, 0],
    [1, 0],
    [0, -1],
    [0, 1],
  ]
    .map(([dx, dy]) =>
      [0.03, 0.12].map((far) => `${at[active][0] + dx * lens * far} ${at[active][1] + dy * lens * far}`).join(' L '),
    )
    .join(' M ');
  const point = (event: PointerEvent) => {
    const matrix = svg.current?.getScreenCTM();
    if (!matrix) return null;
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    return [p.x / photo.width, p.y / photo.height];
  };
  const press = (event: PointerEvent, index: number) => {
    const p = point(event);
    if (locked || !p || event.button !== 0 || !event.isPrimary) return;
    svg.current?.setPointerCapture(event.pointerId);
    // The corner keeps its distance to the pointer: grabbing it does not move it.
    drag.current = { id: event.pointerId, index, dx: corners[index][0] - p[0], dy: corners[index][1] - p[1] };
  };
  const nudge = (event: KeyboardEvent, index: number) => {
    const arrow = arrows[event.key];
    if (locked || !arrow) return;
    event.preventDefault();
    // The engine measures what one step changes (corner_placement.STEP).
    const step = event.shiftKey ? 0.01 : 0.001;
    setCorners((current) =>
      moveCorner(current, index, current[index][0] + arrow[0] * step, current[index][1] + arrow[1] * step),
    );
  };
  const release = () => {
    drag.current = null;
  };

  return (
    <dialog
      ref={dialog}
      className="import-framing-dialog straighten-dialog"
      aria-labelledby={ids + 'title'}
      onCancel={(event) => {
        event.preventDefault();
        if (!locked) onClose();
      }}
    >
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          if (!ready || locked || stale) return;
          setApplying(true);
          try {
            await onApply(corners, size);
          } finally {
            setApplying(false);
          }
        }}
      >
        <header>
          <h2 id={ids + 'title'}>Redresser la photo</h2>
          <IconButton icon="close" label="Fermer le redressement" disabled={locked} onClick={onClose} />
        </header>
        <p>Placez les quatre coins sur ceux du panneau.</p>
        <div className="straighten-body">
          <section className="framing-preview" aria-label="Photo importée">
            <svg
              ref={svg}
              viewBox={`${-unit * 2} ${-unit * 2} ${photo.width + unit * 4} ${photo.height + unit * 4}`}
              role="group"
              aria-label="Coins du panneau sur la photo"
              onPointerMove={(event) => {
                const held = drag.current,
                  p = point(event);
                if (!held || !p || locked || event.pointerId !== held.id) return;
                setCorners((current) => moveCorner(current, held.index, p[0] + held.dx, p[1] + held.dy));
              }}
              onPointerUp={release}
              onPointerCancel={release}
              onLostPointerCapture={release}
            >
              <image href={photo.image} width={photo.width} height={photo.height} preserveAspectRatio="none" />
              <path
                className="straighten-outside"
                fillRule="evenodd"
                d={`M0 0H${photo.width}V${photo.height}H0Z M ${outline} Z`}
              />
              <path className="straighten-line is-under" d={`M ${outline} Z`} strokeWidth={unit * 0.7} />
              <path
                className="straighten-line"
                data-invalid={!valid || undefined}
                d={`M ${outline} Z`}
                strokeWidth={unit * 0.3}
              />
              {at.map(([x, y], index) => (
                <circle
                  key={index}
                  className="straighten-corner"
                  data-active={active === index || undefined}
                  cx={x}
                  cy={y}
                  r={unit * 1.8}
                  strokeWidth={unit * 0.4}
                  tabIndex={0}
                  role="button"
                  aria-label={`Coin ${CORNER_NAMES[index]}, ${percent(corners[index][0])} % en largeur, ${percent(corners[index][1])} % en hauteur`}
                  aria-describedby={ids + 'keys'}
                  onFocus={() => setActive(index)}
                  onPointerDown={(event) => press(event, index)}
                  onKeyDown={(event) => nudge(event, index)}
                />
              ))}
            </svg>
            <p id={ids + 'keys'}>Glissez un coin • flèches pour l’ajuster, Maj + flèches pour aller plus vite.</p>
          </section>
          <div className="straighten-side">
            <section aria-label={`Loupe sur le coin ${CORNER_NAMES[active]}`}>
              <h3 className="eyebrow">Coin {CORNER_NAMES[active]}</h3>
              <svg
                className="straighten-lens"
                viewBox={`${at[active][0] - lens / 2} ${at[active][1] - lens / 2} ${lens} ${lens}`}
                aria-hidden="true"
              >
                <image href={photo.image} width={photo.width} height={photo.height} preserveAspectRatio="none" />
                {['is-under', ''].map((under) => (
                  <path
                    key={under}
                    className={`straighten-line ${under}`}
                    d={`M ${outline} Z M ${cross}`}
                    strokeWidth={(unit * (under ? 1.4 : 0.6)) / LENS_ZOOM}
                  />
                ))}
              </svg>
            </section>
            <section aria-label="Panneau vu de face">
              <h3 className="eyebrow">Vu de face</h3>
              {preview && valid && !unreadable ? (
                <canvas
                  ref={canvas}
                  className="straighten-result"
                  width={preview.width}
                  height={preview.height}
                  role="img"
                  aria-label="Aperçu du panneau redressé"
                />
              ) : (
                <p role="status">
                  {unreadable
                    ? 'Aperçu indisponible.'
                    : valid
                      ? 'Complétez les dimensions du panneau.'
                      : 'Les coins se croisent ou sont alignés. Replacez chacun sur son coin du panneau.'}
                </p>
              )}
            </section>
          </div>
          <fieldset disabled={locked} className="framing-controls">
            <legend>
              {size.panels > 1 ? `Taille réelle de chacun des ${size.panels} panneaux` : 'Taille réelle du panneau'}
            </legend>
            <PanelFormatSelect
              widthMm={size.panel_width_mm}
              heightMm={size.panel_height_mm}
              onChange={([panelWidth, panelHeight]) =>
                setSize((current) => ({ ...current, panel_width_mm: panelWidth, panel_height_mm: panelHeight }))
              }
            />
            <div className="form-pair">
              <Field
                label="Largeur / panneau"
                value={size.panel_width_mm}
                unit="mm"
                min={1}
                required
                onChange={(value) => setSize((current) => ({ ...current, panel_width_mm: value }))}
              />
              <Field
                label="Hauteur"
                value={size.panel_height_mm}
                unit="mm"
                min={1}
                required
                onChange={(value) => setSize((current) => ({ ...current, panel_height_mm: value }))}
              />
            </div>
            <p className="helper">
              {size.panels > 1 && `Les coins entourent les ${size.panels} panneaux et leurs intervalles. `}
              Une photo ne donne pas la taille : mesurez le panneau, sinon le motif sera étiré.
              {detail !== null &&
                ` Au coin le moins net, un pixel couvre ${detail.toLocaleString('fr-FR', { maximumFractionDigits: 1 })} mm.`}{' '}
              La photo d’origine est conservée.
            </p>
          </fieldset>
        </div>
        {stale && <p role="alert">Le projet a changé. Fermez et rouvrez le placement.</p>}
        {error && <IssueNotice alert issue={operationIssue(error)} />}
        <footer>
          <button type="button" disabled={locked} onClick={() => setCorners(photo.corners ?? initialCorners())}>
            <ActionIcon name="reset" />
            Remettre les coins
          </button>
          <button type="button" disabled={locked} onClick={onClose}>
            Annuler
          </button>
          <button type="submit" className="primary" disabled={!ready || locked || stale}>
            <ActionIcon name="check" />
            {applying ? 'Redressement…' : 'Redresser et vérifier'}
          </button>
        </footer>
      </form>
    </dialog>
  );
}
