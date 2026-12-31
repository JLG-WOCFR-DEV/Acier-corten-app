import { memo, useEffect, useRef, useState } from 'react';
import IssueNotice from './IssueNotice';
import { operationIssue } from './actionableError';
import {
  consequences,
  interval,
  mm,
  sameRequest,
  scaleText,
  seriesProblem,
  type Series,
  type SeriesPreview,
} from './formatAdaptation';
import NewFindings from './NewFindings';
import { decimals, svgImage } from './workbench/display';
import Field from './workbench/Field';
import type { Data } from './workbench/types';
import './formatAdaptation.css';

type Props = {
  path: string;
  name: string;
  settings: { panel_width_mm: number; panel_height_mm: number; panels: number };
  panel: number;
  busy: boolean;
  error: string;
  perform: (payload: Data) => Promise<Data | undefined>;
  onCreate: (name: string, series: Series) => void;
  onClose: () => void;
};

const LAYOUTS = {
  repeat: ['Répété', 'Le même panneau partout : une seule pièce à découper.'],
  mirror: ['Miroir', 'Un panneau sur deux est retourné : les bords se répondent.'],
  panorama: ['Panorama', 'Le dessin est agrandi sur toute la largeur et continue derrière les montants.'],
} as const;
const LAYOUT_NAMES = Object.keys(LAYOUTS) as Series['layout'][];

/** The pieces as they are mounted, posts included, then what each one is. */
const Assembly = memo(function Assembly({ answer }: { answer: SeriesPreview }) {
  const { series, panels, after_mm: size } = answer;
  const step = size[0] + series.gap_mm;
  const scale = scaleText(panels[0]?.drawing?.scale ?? 1);
  return (
    <div className="format-preview">
      <figure>
        <div className="series-assembly">
          <img src={svgImage(answer.assembly_svg)} alt={`Série de ${series.panels} panneaux, vue de face`} />
          <svg viewBox={`0 0 ${series.assembly_width_mm} ${size[1]}`} aria-hidden="true">
            {series.post_width_mm > 0 &&
              series.pieces
                .slice(1)
                .map((piece, index) => (
                  <rect
                    key={piece.mark}
                    x={(index + 1) * step - series.gap_mm + series.play_mm}
                    y={0}
                    width={series.post_width_mm}
                    height={size[1]}
                  />
                ))}
          </svg>
        </div>
        <figcaption>
          Vue de face, de gauche à droite · {mm(series.assembly_width_mm)} × {mm(size[1])} mm
        </figcaption>
      </figure>
      <table className="variant-table">
        <thead>
          <tr>
            <th scope="col">Pièce</th>
            <th scope="col">À découper</th>
            <th scope="col">Masse</th>
            <th scope="col">Coupe</th>
            <th scope="col">Verdict</th>
          </tr>
        </thead>
        <tbody>
          {panels.map((row, index) => {
            const piece = series.pieces[index]!;
            return (
              <tr key={piece.mark}>
                <th scope="row">{piece.mark}</th>
                <td>{piece.same_as ? `Identique à ${piece.same_as}` : 'Dessin propre'}</td>
                <td>{decimals(row.after?.mass_kg, 1)} kg</td>
                <td>{decimals((row.after?.cut_length_mm ?? Number.NaN) / 1000, 1)} m</td>
                <td>{row.after?.verdict.label}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {scale && <p>{scale}</p>}
      {panels.flatMap((row, index) =>
        series.pieces[index]!.same_as
          ? []
          : consequences(row).map((line) => (
              <p key={`${index}-${line}`}>
                {series.pieces[index]!.mark} : {line}
              </p>
            )),
      )}
      {panels.map(
        (row, index) =>
          !series.pieces[index]!.same_as && (
            <NewFindings key={series.pieces[index]!.mark} row={row} mark={series.pieces[index]!.mark} />
          ),
      )}
    </div>
  );
});

/** Roadmap E4: one drawing over two or three panels, seen mounted before an independent copy is made. */
export default function PanelSeriesDialog(props: Props) {
  const { path, name, settings, panel, busy, error, perform, onCreate, onClose } = props;
  const dialog = useRef<HTMLDialogElement>(null);
  const [series, setSeries] = useState<Series>({
    layout: 'repeat',
    panels: 2,
    source_panel: panel,
    post_width_mm: 60,
    play_mm: 5,
    reading: 'left_to_right',
    anchor: 'center',
  });
  const [preview, setPreview] = useState<{ request: Series; answer: SeriesPreview } | null>(null);
  const [title, setTitle] = useState('');
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    dialog.current?.showModal();
    return () => {
      dialog.current?.close();
      previous?.focus();
    };
  }, []);
  const set = (value: Partial<Series>) => setSeries((current) => ({ ...current, ...value }));
  const problem = seriesProblem(series);
  const current = preview !== null && sameRequest(preview.request, series);
  const gap = interval(series.post_width_mm, series.play_mm);
  const suggested = `${name.slice(0, 90)} — ${LAYOUTS[series.layout][0].toLowerCase()} × ${series.panels}`;
  const status =
    problem ||
    (!preview
      ? 'Préparez l’aperçu : rien n’est modifié.'
      : current
        ? 'Aperçu à jour. La copie sera analysée ; le projet actuel reste intact.'
        : 'Des choix ont changé : préparez de nouveau l’aperçu.');
  async function prepare() {
    const answer = (await perform({ operation: 'preview_format', path, adaptation: { series } })) as
      | SeriesPreview
      | undefined;
    if (answer) setPreview({ request: series, answer });
  }
  return (
    <dialog
      ref={dialog}
      className="format-dialog"
      aria-labelledby="series-title"
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onClose();
      }}
    >
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (busy || problem) return;
          if (current) onCreate((title.trim() || suggested).slice(0, 120), series);
          else void prepare();
        }}
      >
        <h2 id="series-title">Composer une série de panneaux</h2>
        <p>
          Chaque panneau reste une pièce entière de {mm(settings.panel_width_mm)} × {mm(settings.panel_height_mm)} mm,
          avec son cadre et ses perçages.
        </p>
        <fieldset disabled={busy} className="format-modes">
          <legend>Disposition du dessin</legend>
          {LAYOUT_NAMES.map((layout) => (
            <label className="check" key={layout}>
              <input
                type="radio"
                name="series-layout"
                checked={series.layout === layout}
                onChange={() => set({ layout })}
              />
              <span>
                <strong>{LAYOUTS[layout][0]}</strong>
                <small>{LAYOUTS[layout][1]}</small>
              </span>
            </label>
          ))}
        </fieldset>
        <fieldset disabled={busy} className="format-target">
          <legend>Montage</legend>
          <label className="field">
            <span>Panneaux</span>
            <select value={series.panels} onChange={(event) => set({ panels: Number(event.target.value) })}>
              <option>2</option>
              <option>3</option>
            </select>
          </label>
          {settings.panels > 1 && (
            <label className="field">
              <span>Dessin de départ</span>
              <select
                value={series.source_panel}
                onChange={(event) => set({ source_panel: Number(event.target.value) })}
              >
                {Array.from({ length: settings.panels }, (_, i) => (
                  <option key={i} value={i + 1}>
                    Panneau {i + 1}
                  </option>
                ))}
              </select>
            </label>
          )}
          <Field
            label="Largeur du montant"
            unit="mm"
            min={0}
            required
            value={series.post_width_mm}
            onChange={(value) => set({ post_width_mm: value })}
          />
          <Field
            label={series.post_width_mm ? 'Jeu de chaque côté' : 'Jeu entre panneaux'}
            unit="mm"
            min={0}
            required
            value={series.play_mm}
            onChange={(value) => set({ play_mm: value })}
          />
          {series.layout !== 'repeat' && (
            <label className="field">
              <span>Sens de lecture</span>
              <select
                value={series.reading}
                onChange={(event) => set({ reading: event.target.value as Series['reading'] })}
              >
                <option value="left_to_right">De gauche à droite</option>
                <option value="right_to_left">De droite à gauche</option>
              </select>
            </label>
          )}
          {series.layout === 'panorama' && (
            <label className="field">
              <span>Partie du dessin gardée</span>
              <select
                value={series.anchor}
                onChange={(event) => set({ anchor: event.target.value as Series['anchor'] })}
              >
                <option value="top">Le haut</option>
                <option value="center">Le milieu</option>
                <option value="bottom">Le bas</option>
              </select>
            </label>
          )}
        </fieldset>
        {!problem && (
          <p>
            Intervalle entre panneaux : {mm(gap)} mm
            {series.post_width_mm > 0 && ` (montant ${mm(series.post_width_mm)} + 2 × ${mm(series.play_mm)} de jeu)`}.
            Ces valeurs sont les vôtres, à confirmer avec l’atelier et le poseur.
          </p>
        )}
        {preview && (
          <div className="format-preview" data-stale={!current || undefined}>
            <Assembly answer={preview.answer} />
          </div>
        )}
        {current && (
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
        <p role="status" id="series-status">
          {status}
        </p>
        <footer>
          <button type="button" disabled={busy} onClick={onClose}>
            Annuler
          </button>
          <button type="submit" className="primary" disabled={busy || !!problem} aria-describedby="series-status">
            {busy ? 'En cours…' : current ? 'Créer la série' : 'Préparer l’aperçu'}
          </button>
        </footer>
      </form>
    </dialog>
  );
}
