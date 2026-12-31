import { memo, useEffect, useRef, useState, type CSSProperties } from 'react';
import IssueNotice from './IssueNotice';
import { operationIssue } from './actionableError';
import {
  asked,
  consequences,
  edgesText,
  scaleText,
  frameText,
  KIND_NAMES,
  mm,
  sameRequest,
  targetProblem,
  X_NAMES,
  Y_NAMES,
  type Adaptation,
  type AdaptedPanel,
  type FormatPreview,
  type Lock,
  type Mode,
} from './formatAdaptation';
import NewFindings from './NewFindings';
import RectInputs, { type Rect } from './RectInputs';
import { decimals, svgImage } from './workbench/display';
import Field from './workbench/Field';
import PanelFormatSelect from './workbench/PanelFormatSelect';
import type { Data } from './workbench/types';
import './formatAdaptation.css';

type Props = {
  path: string;
  name: string;
  widthMm: number;
  heightMm: number;
  panels: number;
  busy: boolean;
  error: string;
  perform: (payload: Data) => Promise<Data | undefined>;
  onCreate: (name: string, adaptation: Adaptation) => void;
  onClose: () => void;
};

/** Both plates at one scale, with what stays fixed outlined. */
function Plate({ svg, size, largest, rects, label }: PlateProps) {
  return (
    <figure>
      <div className="format-plate" style={{ '--share': `${(100 * size[0]) / largest}%` } as CSSProperties}>
        <img src={svgImage(svg)} alt={label} />
        <svg viewBox={`0 0 ${size[0]} ${size[1]}`} aria-hidden="true">
          {rects.map(([x, y, width, height], index) => (
            <rect key={index} x={x} y={y} width={width} height={height} />
          ))}
        </svg>
      </div>
      <figcaption>
        {mm(size[0])} × {mm(size[1])} mm
      </figcaption>
    </figure>
  );
}
type PlateProps = { svg: string; size: [number, number]; largest: number; rects: Rect[]; label: string };

/** Drawn once per preview: typing in a field does not draw the plates again. */
const PanelComparison = memo(function PanelComparison({ row, preview }: { row: AdaptedPanel; preview: FormatPreview }) {
  const locks = preview.locks.filter((lock) => lock.panel === null || lock.panel === row.panel);
  const largest = Math.max(preview.before_mm[0], preview.after_mm[0]);
  const { before, after, drawing } = row;
  const figures: [string, string, string][] = [
    ['Masse', `${decimals(before.mass_kg, 1)} kg`, after ? `${decimals(after.mass_kg, 1)} kg` : '—'],
    [
      'Longueur de coupe',
      `${decimals(before.cut_length_mm / 1000, 1)} m`,
      after ? `${decimals(after.cut_length_mm / 1000, 1)} m` : '—',
    ],
    ['Verdict', before.verdict.label, after?.verdict.label ?? '—'],
    ['Constats', String(before.findings.length), after ? String(after.findings.length) : '—'],
  ];
  if (drawing) figures.unshift(['Cadre', frameText(drawing.frame_before_mm), frameText(drawing.frame_after_mm)]);
  return (
    <section aria-label={`Panneau ${row.panel}`}>
      {preview.panels.length > 1 && <h3>Panneau {row.panel}</h3>}
      <div className="format-plates">
        <Plate
          svg={row.before_svg}
          size={preview.before_mm}
          largest={largest}
          rects={locks.map((lock) => lock.rect_mm)}
          label="Dessin actuel"
        />
        {row.after_svg && (
          <Plate
            svg={row.after_svg}
            size={preview.after_mm}
            largest={largest}
            rects={locks.map((lock) => lock.new_rect_mm)}
            label="Dessin adapté"
          />
        )}
      </div>
      <table className="variant-table">
        <thead>
          <tr>
            <th scope="col">Mesure</th>
            <th scope="col">Avant</th>
            <th scope="col">Après</th>
          </tr>
        </thead>
        <tbody>
          {figures.map(([label, was, is]) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td>{was}</td>
              <td>{is}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {[...consequences(row), scaleText(drawing?.scale ?? 1)].filter(Boolean).map((line) => (
        <p key={line}>{line}</p>
      ))}
      <NewFindings row={row} />
    </section>
  );
});

/** Roadmap E3: the drawing on another format, seen and measured before an independent copy is made. */
export default function FormatAdaptationDialog(props: Props) {
  const { path, name, widthMm, heightMm, panels, busy, error, perform, onCreate, onClose } = props;
  const dialog = useRef<HTMLDialogElement>(null);
  const [size, setSize] = useState<[number, number]>([widthMm, heightMm]);
  const [mode, setMode] = useState<Mode>('redistribute');
  const [locks, setLocks] = useState<Lock[] | null>(null);
  const [preview, setPreview] = useState<{ request: Adaptation; answer: FormatPreview } | null>(null);
  const [zone, setZone] = useState<Rect>([0, 0, 100, 100]);
  const [zonePanel, setZonePanel] = useState(1);
  const [title, setTitle] = useState('');
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    dialog.current?.showModal();
    return () => {
      dialog.current?.close();
      previous?.focus();
    };
  }, []);
  const request: Adaptation = { width_mm: size[0], height_mm: size[1], mode, ...(locks ? { locks } : {}) };
  const current = preview !== null && sameRequest(preview.request, request);
  const problem = targetProblem(size[0], size[1], [widthMm, heightMm]);
  const answer = preview?.answer;
  const suggested = `${name.slice(0, 90)} — ${mm(size[0])} × ${mm(size[1])}`;
  const zoneFits =
    zone.every(Number.isFinite) &&
    Math.min(zone[0], zone[1]) >= 0 &&
    Math.min(zone[2], zone[3]) > 0 &&
    zone[0] + zone[2] <= widthMm &&
    zone[1] + zone[3] <= heightMm;

  async function prepare() {
    const response = (await perform({ operation: 'preview_format', path, adaptation: request })) as
      | FormatPreview
      | undefined;
    if (!response) return;
    // From here the fixed elements are the user's list, no longer the engine's suggestion.
    const kept = response.locks.map(asked);
    setLocks(kept);
    setPreview({ request: { ...request, locks: kept }, answer: response });
  }
  const change = (index: number, value: Partial<Lock>) =>
    setLocks((rows) => rows && rows.map((row, i) => (i === index ? { ...row, ...value } : row)));

  const status = problem
    ? problem
    : !preview
      ? 'Préparez l’aperçu : rien n’est modifié.'
      : !current
        ? 'Des choix ont changé : préparez de nouveau l’aperçu.'
        : !answer?.applicable
          ? 'Un élément fixe ne tient pas sur ce format : indiquez sa nouvelle position.'
          : 'Aperçu à jour. La copie sera analysée ; le projet actuel reste intact.';
  return (
    <dialog
      ref={dialog}
      className="format-dialog"
      aria-labelledby="format-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onClose();
      }}
    >
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (busy || problem) return;
          if (current && answer?.applicable) onCreate((title.trim() || suggested).slice(0, 120), request);
          else void prepare();
        }}
      >
        <h2 id="format-title">Adapter à un autre format</h2>
        <p>
          Le cadre, les perçages et les zones fixes gardent leurs cotes. Le dessin s’adapte entre eux, sans être étiré.
        </p>
        <fieldset disabled={busy} className="format-target">
          <legend>Nouveau format</legend>
          <PanelFormatSelect widthMm={size[0]} heightMm={size[1]} onChange={([w, h]) => setSize([w, h])} />
          <Field label="Largeur" unit="mm" value={size[0]} min={50} required onChange={(v) => setSize([v, size[1]])} />
          <Field label="Hauteur" unit="mm" value={size[1]} min={50} required onChange={(v) => setSize([size[0], v])} />
        </fieldset>
        <fieldset disabled={busy} className="format-modes">
          <legend>Dessin</legend>
          <label className="check">
            <input
              type="radio"
              name="format-mode"
              checked={mode === 'redistribute'}
              onChange={() => setMode('redistribute')}
            />
            <span>
              <strong>Répartir les ajours</strong>
              <small>Chaque ajour garde sa taille ; les intervalles changent.</small>
            </span>
          </label>
          <label className="check">
            <input type="radio" name="format-mode" checked={mode === 'crop'} onChange={() => setMode('crop')} />
            <span>
              <strong>Recadrer</strong>
              <small>Le dessin est centré, agrandi s’il le faut, et coupé par le cadre. Il n’est jamais réduit.</small>
            </span>
          </label>
        </fieldset>
        {answer && locks && (
          <fieldset disabled={busy} className="format-locks">
            <legend>Éléments fixes</legend>
            {locks.length === 0 && <p>Aucun perçage repéré, aucune réserve dans le brief.</p>}
            <ul>
              {locks.map((lock, index) => {
                const placed = current ? answer.locks[index] : undefined;
                const label = `${KIND_NAMES[lock.kind]} ${index + 1}`;
                return (
                  <li key={index}>
                    <strong>{label}</strong>
                    <span>
                      {lock.panel ? `panneau ${lock.panel} · ` : ''}
                      {mm(lock.rect_mm[2])} × {mm(lock.rect_mm[3])} mm
                      {placed && ` · ${edgesText(placed)}`}
                      {placed?.clearance_before_mm != null &&
                        placed.clearance_after_mm != null &&
                        ` · métal autour ${mm(placed.clearance_before_mm)} → ${mm(placed.clearance_after_mm)} mm`}
                    </span>
                    <label>
                      <span className="sr-only">{label} : </span>Côté
                      <select value={lock.x} onChange={(e) => change(index, { x: e.target.value as Lock['x'] })}>
                        {Object.entries(X_NAMES).map(([value, text]) => (
                          <option key={value} value={value}>
                            {text}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      <span className="sr-only">{label} : </span>Niveau
                      <select value={lock.y} onChange={(e) => change(index, { y: e.target.value as Lock['y'] })}>
                        {Object.entries(Y_NAMES).map(([value, text]) => (
                          <option key={value} value={value}>
                            {text}
                          </option>
                        ))}
                      </select>
                    </label>
                    {(placed?.problem || lock.position_mm) && (
                      <div className="format-position">
                        {placed?.problem && (
                          <p role="alert">
                            {placed.problem === 'outside'
                              ? 'Sort du nouveau format. Indiquez son coin haut gauche.'
                              : 'Recouvre un autre élément fixe. Indiquez son coin haut gauche.'}
                          </p>
                        )}
                        {([0, 1] as const).map((axis) => (
                          <Field
                            key={axis}
                            label={`${axis ? 'Y' : 'X'} de ${label}`}
                            unit="mm"
                            value={(lock.position_mm ?? placed?.new_rect_mm ?? lock.rect_mm)[axis]!}
                            onChange={(value) => {
                              const from = lock.position_mm ?? placed?.new_rect_mm ?? lock.rect_mm;
                              const position: [number, number] = [from[0], from[1]];
                              position[axis] = value;
                              change(index, { position_mm: position });
                            }}
                          />
                        ))}
                      </div>
                    )}
                    {lock.kind !== 'reserve' && (
                      <button
                        type="button"
                        aria-label={`Ne plus fixer : ${label}`}
                        onClick={() => setLocks(locks.filter((_, i) => i !== index))}
                      >
                        Ne plus fixer
                      </button>
                    )}
                  </li>
                );
              })}
            </ul>
            <details>
              <summary>Fixer une autre zone du dessin actuel</summary>
              {panels > 1 && (
                <label className="field">
                  <span>Panneau</span>
                  <select value={zonePanel} onChange={(event) => setZonePanel(Number(event.target.value))}>
                    {Array.from({ length: panels }, (_, i) => (
                      <option key={i}>{i + 1}</option>
                    ))}
                  </select>
                </label>
              )}
              <RectInputs
                label="Zone"
                value={zone}
                onChange={(index, value) =>
                  setZone((rect) => rect.map((n, i) => (i === index ? value : n)) as unknown as Rect)
                }
              />
              <button
                type="button"
                disabled={!zoneFits || locks.length >= 64}
                onClick={() => {
                  const near = (start: number, length: number, total: number) =>
                    Math.abs(2 * start + length - total) < 1 ? 1 : 2 * start + length < total ? 0 : 2;
                  setLocks([
                    ...locks,
                    {
                      panel: zonePanel,
                      kind: 'zone',
                      rect_mm: zone,
                      x: (['left', 'center', 'right'] as const)[near(zone[0], zone[2], widthMm)]!,
                      y: (['top', 'center', 'bottom'] as const)[near(zone[1], zone[3], heightMm)]!,
                      position_mm: null,
                    },
                  ]);
                }}
              >
                Fixer cette zone
              </button>
            </details>
          </fieldset>
        )}
        {answer && (
          <div className="format-preview" data-stale={!current || undefined}>
            {answer.panels.map((row) => (
              <PanelComparison key={row.panel} row={row} preview={answer} />
            ))}
          </div>
        )}
        {current && answer?.applicable && (
          <label className="field">
            <span>Nom de la copie</span>
            <input
              maxLength={120}
              value={title}
              placeholder={suggested}
              disabled={busy}
              onChange={(event) => setTitle(event.target.value)}
            />
          </label>
        )}
        {error && <IssueNotice alert issue={operationIssue(error)} />}
        <p role="status" id="format-status">
          {status}
        </p>
        <footer>
          <button type="button" disabled={busy} onClick={onClose}>
            Annuler
          </button>
          <button type="submit" className="primary" disabled={busy || !!problem} aria-describedby="format-status">
            {busy ? 'En cours…' : current && answer?.applicable ? 'Créer la copie adaptée' : 'Préparer l’aperçu'}
          </button>
        </footer>
      </form>
    </dialog>
  );
}
