import { useEffect, useState, type CSSProperties } from 'react';
import ProtectedZonesEditor from './ProtectedZonesEditor';
import { sameZones } from './protectedZones';
import { number, svgImage } from './workbench/display';
import type { Rect } from './RectInputs';
import type { Data } from './workbench/types';
import './compositionVariants.css';

type Props = {
  path: string;
  panel: number;
  revision: string;
  hasRecipe: boolean;
  widthMm: number;
  heightMm: number;
  previewSvg?: string;
  native: boolean;
  busy: boolean;
  usable: boolean;
  preserved: Rect[];
  onPreservedChange: (zones: Rect[]) => void;
  perform: (payload: Data) => Promise<Data | undefined>;
  onKeepOriginal: () => void;
};

/** B3 · Lazy comparator of bounded deterministic bamboo compositions alongside the fixed original witness. */
export default function CompositionVariantsPanel({
  path,
  panel,
  revision,
  hasRecipe,
  widthMm,
  heightMm,
  previewSvg,
  native,
  busy,
  usable,
  preserved,
  onPreservedChange,
  perform,
  onKeepOriginal,
}: Props) {
  const [denseZones, setDenseZones] = useState<'none' | 'bottom' | 'center' | 'top' | 'left' | 'right'>('bottom');
  const [baseSeed, setBaseSeed] = useState(1);
  const [caneCount, setCaneCount] = useState(4);
  const [useOpening, setUseOpening] = useState(false);
  const [openingMode, setOpeningMode] = useState<'leafless' | 'clear'>('leafless');
  const [openingRect, setOpeningRect] = useState<Rect>(() => [
    Math.round(widthMm * 0.5),
    Math.round(heightMm * 0.12),
    Math.round(widthMm * 0.34),
    Math.round(heightMm * 0.18),
  ]);
  const [comparison, setComparison] = useState<Data | null>(null);
  const [selectedId, setSelectedId] = useState<string>('');
  const [applying, setApplying] = useState(false);

  // Expire any stale comparison when the revision, panel or protected zones change.
  const stale = Boolean(
    comparison &&
    (comparison.base_revision !== revision ||
      comparison.panel !== panel ||
      !sameZones(comparison.preserved_zones, preserved)),
  );

  useEffect(() => {
    setComparison(null);
    setSelectedId('');
  }, [path, panel]);

  async function compare() {
    const response = await perform({
      operation: 'propose_composition_variants',
      path,
      panel,
      family: 'bamboo',
      base_seed: Math.max(0, Math.round(baseSeed || 1)),
      dense_zones: denseZones,
      cane_count: caneCount,
      ...(useOpening ? { opening_zone: openingRect, opening_mode: openingMode } : {}),
      ...(preserved.length ? { preserved_zones: preserved } : {}),
    });
    if (response) {
      setComparison(response);
      setSelectedId(response.variants?.[0]?.id ?? '');
    }
  }

  async function applyVariant(variant: Data) {
    if (!variant || stale || applying) return;
    setApplying(true);
    try {
      if (!hasRecipe) {
        const adopted = await perform({ operation: 'adopt_recipe', path });
        if (!adopted) return;
      }
      const added = await perform({
        operation: 'add_recipe_step',
        path,
        panel,
        correction: 'composition',
        parameters: variant.parameters,
      });
      if (!added) return;
      const applied = await perform({
        operation: 'apply_recipe',
        path,
        ...(preserved.length ? { panel, preserved_zones: preserved } : {}),
      });
      if (applied) {
        setComparison(null);
        setSelectedId('');
      }
    } finally {
      setApplying(false);
    }
  }

  const selectedVariant = comparison?.variants?.find((v: Data) => v.id === selectedId) ?? null;

  return (
    <div className="composition-variants">
      <p className="helper">
        Génère localement jusqu’à 9 compositions bambou (3 mises en page × 3 graines), filtre les doublons et compare au
        plus 2 alternatives à l’original sans modifier le projet.
      </p>
      <div className="form-pair">
        <label className="field">
          <span>Bande dense</span>
          <select value={denseZones} onChange={(e) => setDenseZones(e.target.value as typeof denseZones)}>
            <option value="none">Aucune</option>
            <option value="bottom">Bas du panneau</option>
            <option value="center">Bande centrale</option>
            <option value="top">Haut du panneau</option>
            <option value="left">Gauche (indication image)</option>
            <option value="right">Droite (indication image)</option>
          </select>
        </label>
        <label className="field">
          <span>Cannes (2 à 8)</span>
          <input
            type="number"
            min={2}
            max={8}
            step={1}
            value={caneCount}
            onChange={(e) => setCaneCount(Math.max(2, Math.min(8, Math.round(e.target.valueAsNumber || 4))))}
          />
        </label>
      </div>
      <div className="form-pair">
        <label className="field">
          <span>Graine de départ</span>
          <input
            type="number"
            min={0}
            step={1}
            value={baseSeed}
            onChange={(e) => setBaseSeed(Math.max(0, Math.round(e.target.valueAsNumber || 0)))}
          />
        </label>
        <label className="check">
          <input type="checkbox" checked={useOpening} onChange={(e) => setUseOpening(e.target.checked)} />
          Fenêtre d’ouverture
        </label>
      </div>
      {useOpening && (
        <fieldset>
          <legend>Fenêtre d’ouverture (mm)</legend>
          <label className="field">
            <span>Règle d’ouverture</span>
            <select value={openingMode} onChange={(e) => setOpeningMode(e.target.value as 'leafless' | 'clear')}>
              <option value="leafless">Sans feuilles (v1 · cannes et attaches autorisées)</option>
              <option value="clear">Entièrement vide (v2 · 0 mm² toléré, aucune attache coupée)</option>
            </select>
          </label>
          <div className="form-pair">
            {(['X', 'Y', 'L', 'H'] as const).map((label, idx) => (
              <label key={label} className="field">
                <span>{label}</span>
                <input
                  type="number"
                  min={0}
                  step={10}
                  value={openingRect[idx]}
                  onChange={(e) => {
                    const next = [...openingRect] as Rect;
                    next[idx] = Number.isFinite(e.target.valueAsNumber) ? e.target.valueAsNumber : 0;
                    setOpeningRect(next);
                  }}
                />
              </label>
            ))}
          </div>
        </fieldset>
      )}
      <ProtectedZonesEditor
        zones={preserved}
        widthMm={widthMm}
        heightMm={heightMm}
        previewSvg={previewSvg}
        disabled={!native || busy || !usable || applying}
        help="Les variantes qui modifieraient métal ou vides dans ces zones sont écartées."
        onChange={onPreservedChange}
      />
      <button
        type="button"
        className="primary full"
        disabled={!native || busy || !usable || applying}
        onClick={() => void compare()}
      >
        Comparer des compositions (bambou)
      </button>

      {comparison && (
        <section className="composition-results" aria-label="Comparaison de compositions">
          {stale && (
            <p role="alert">
              Le dessin, le panneau ou les zones protégées ont changé : relancez la comparaison avant d’appliquer.
            </p>
          )}
          {comparison.study_arbitration && (
            <p className="helper" role="status">
              <strong>Étude (D11)</strong> · dérogation d’ajour enregistrée par {comparison.study_arbitration.author} :{' '}
              {comparison.study_arbitration.reason}
            </p>
          )}
          {comparison.dense_zone_note && <p className="helper">{comparison.dense_zone_note}</p>}
          <p className="helper">
            {comparison.tried_count} candidats évalués en {number(comparison.total_duration_ms, 0)} ms ·{' '}
            {comparison.variants.length} alternative(s) distincte(s) retenue(s). Masse nette du panneau ; flèche non
            calculée ; consommation de tôle estimée dans Dossier.
          </p>
          <div className="composition-cards" style={{ '--panel-aspect': `${widthMm} / ${heightMm}` } as CSSProperties}>
            <article className="composition-card">
              <strong>Original · témoin fixe</strong>
              <img src={svgImage(comparison.original.svg)} alt="Original témoin du panneau" />
              <p className="helper">
                Métal {number(comparison.original.metal_ratio * 100, 1)} % · ajour{' '}
                {number(comparison.original.open_area_percent, 1)} % · {number(comparison.original.mass_kg, 2)} kg ·
                coupe {number(comparison.original.cut_length_mm / 1000, 2)} m · {comparison.original.closed_contours}{' '}
                contours · {comparison.original.findings_count} alerte(s).
              </p>
            </article>
            {comparison.variants.map((variant: Data) => (
              <article
                key={variant.id}
                className="composition-card"
                data-selected={selectedId === variant.id || undefined}
              >
                <label className="check">
                  <input
                    type="radio"
                    name="b3-composition-choice"
                    checked={selectedId === variant.id}
                    onChange={() => setSelectedId(variant.id)}
                  />
                  <strong>{variant.label}</strong>
                </label>
                <img src={svgImage(variant.svg)} alt={`Variante ${variant.label}`} />
                <p className="helper">
                  Métal {number(variant.metal_ratio * 100, 1)} % · ajour {number(variant.open_area_percent, 1)} % ·{' '}
                  {number(variant.mass_kg, 2)} kg · coupe {number(variant.cut_length_mm / 1000, 2)} m ·{' '}
                  {variant.closed_contours} contours · {variant.findings_count} alerte(s) · écart silhouette{' '}
                  {number(variant.silhouette_distance * 100, 1)} %.
                </p>
                {variant.opening_mode && (
                  <p className="helper">
                    Fenêtre ({variant.opening_mode === 'clear' ? 'entièrement vide' : 'sans feuilles'}) :{' '}
                    {number(variant.opening_zone_metal_mm2, 1)} mm² de métal dans la zone.
                  </p>
                )}
              </article>
            ))}
          </div>
          {comparison.variants.length === 0 && (
            <p className="helper">
              Aucune alternative admissible avec ces contraintes : consultez les rejets ci-dessous ou gardez l’original.
            </p>
          )}
          {comparison.rejected?.length > 0 && (
            <details>
              <summary>Candidats écartés ({comparison.rejected.length})</summary>
              <ul>
                {comparison.rejected.map((item: Data) => (
                  <li key={item.id}>
                    <strong>{item.label}</strong> ({number(item.duration_ms, 0)} ms) : {item.reason}
                  </li>
                ))}
              </ul>
            </details>
          )}
          <div className="form-pair">
            <button
              type="button"
              disabled={busy || applying}
              onClick={() => {
                setComparison(null);
                setSelectedId('');
                onKeepOriginal();
              }}
            >
              Garder l’original
            </button>
            <button
              type="button"
              className="primary"
              disabled={!native || busy || !usable || stale || applying || !selectedVariant}
              onClick={() => void applyVariant(selectedVariant)}
            >
              Appliquer la variante choisie
            </button>
          </div>
        </section>
      )}
    </div>
  );
}
