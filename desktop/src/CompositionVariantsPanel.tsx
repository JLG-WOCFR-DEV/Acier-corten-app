import { useEffect, useState, type CSSProperties } from 'react';
import ProtectedZonesEditor from './ProtectedZonesEditor';
import { sameZones, type ProtectedZone } from './protectedZones';
import { decimals, svgImage } from './workbench/display';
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
  preserved: ProtectedZone[];
  onPreservedChange: (zones: ProtectedZone[]) => void;
  perform: (payload: Data) => Promise<Data | undefined>;
  onKeepOriginal: () => void;
  unsaved: boolean;
  onCreateProject: (entry: { id: string; title: string }) => void;
};

type DerivedEntry = {
  variant: Data;
  action: 'vary_rhythm' | 'combine_band';
  sourceLabel: string;
  consequencesVsSource: Data;
  seamSummary?: Data;
};

function signed(value: number, digits = 1): string {
  const prefix = value > 0 ? '+' : '';
  return `${prefix}${decimals(value, digits)}`;
}

function signedInt(value: number): string {
  return value > 0 ? `+${value}` : `${value}`;
}

function ConsequencesBlock({ label, data }: { label: string; data: Data }) {
  const bands = data.modified_bands?.length ? data.modified_bands.join(', ') : 'aucune';
  return (
    <p className="helper composition-consequences">
      <strong>{label}</strong> · métal {signed(data.metal_ratio_delta * 100, 1)} pts ({signed(data.mass_delta_kg, 2)}{' '}
      kg) · amorçages estimés {signedInt(data.piercings_delta)} · coupe {signed(data.cut_length_delta_mm / 1000, 2)} m ·
      zones modifiées {decimals(data.modified_area_mm2, 0)} mm² ({decimals(data.modified_area_percent, 1)} %, bandes :{' '}
      {bands}).
    </p>
  );
}

const FAMILY_OPTIONS = [
  ['bamboo', 'Bambou'],
  ['branches', 'Ramures'],
  ['foliage', 'Feuillage'],
  ['waves', 'Vagues'],
  ['lattice', 'Treillis'],
] as const;

type FamilyId = (typeof FAMILY_OPTIONS)[number][0];

/** B3/B4/B6 · Lazy 5-family comparator, read-only variant explorer & local composition library. */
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
  unsaved,
  onCreateProject,
}: Props) {
  const [family, setFamily] = useState<FamilyId>('bamboo');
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
  const [pinnedVariant, setPinnedVariant] = useState<Data | null>(null);
  const [derivedEntries, setDerivedEntries] = useState<DerivedEntry[]>([]);
  const [keepBand, setKeepBand] = useState<'bottom' | 'top'>('bottom');
  const [rhythmStep, setRhythmStep] = useState(1);
  const [resumedNotice, setResumedNotice] = useState('');
  const [libraryEntries, setLibraryEntries] = useState<Data[] | null>(null);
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
    setPinnedVariant(null);
    setDerivedEntries([]);
    setResumedNotice('');
    setSelectedId('');
  }, [path, panel]);

  function resetSession() {
    setComparison(null);
    setPinnedVariant(null);
    setDerivedEntries([]);
    setResumedNotice('');
    setSelectedId('');
  }

  async function compare() {
    setResumedNotice('');
    const response = await perform({
      operation: 'propose_composition_variants',
      path,
      panel,
      family,
      base_seed: Math.max(0, Math.round(baseSeed || 1)),
      dense_zones: denseZones,
      cane_count: caneCount,
      ...(useOpening ? { opening_zone: openingRect, opening_mode: openingMode } : {}),
      ...(preserved.length ? { preserved_zones: preserved } : {}),
    });
    if (response) {
      setComparison(response);
      setDerivedEntries([]);
      setSelectedId(response.variants?.[0]?.id ?? '');
    }
  }

  async function saveToLibrary(variant: Data) {
    if (!variant || busy || applying) return;
    const saved = await perform({
      operation: 'save_composition_library_entry',
      path,
      panel,
      title: `${FAMILY_OPTIONS.find(([id]) => id === (variant.parameters?.family ?? family))?.[1] ?? family} · ${variant.label}`,
      parameters: variant.parameters,
      provenance: {
        source: `générateur local (${variant.parameters?.family ?? family})`,
        rights: 'internal_project',
        client_asset_consent: false,
        provider: 'oxypanel.composition',
        duration_ms: variant.duration_ms ?? 0,
        known_cost_eur: null,
        attempts: Math.max(1, comparison?.tried_count ?? 1),
      },
    });
    if (saved) {
      setResumedNotice(`Composition enregistrée dans la bibliothèque locale (${saved.id}) sans fichier client.`);
      setLibraryEntries((prev) => (prev ? [saved, ...prev.filter((row) => row.id !== saved.id)] : [saved]));
    }
  }

  async function loadLibrary() {
    const response = await perform({ operation: 'list_composition_library' });
    if (response?.entries) setLibraryEntries(response.entries);
  }

  async function varyRhythm(variant: Data) {
    if (!variant || stale || applying) return;
    const step = ((rhythmStep - 1) % 12) + 1;
    const response = await perform({
      operation: 'derive_composition_variant',
      path,
      panel,
      action: 'vary_rhythm',
      source_parameters: variant.parameters,
      rhythm_step: step,
      ...(preserved.length ? { preserved_zones: preserved } : {}),
    });
    if (response?.variant) {
      setRhythmStep((step % 12) + 1);
      setDerivedEntries((prev) => [
        {
          variant: response.variant,
          action: 'vary_rhythm',
          sourceLabel: variant.label,
          consequencesVsSource: response.consequences_vs_source,
        },
        ...prev.filter((entry) => entry.variant.id !== response.variant.id).slice(0, 3),
      ]);
      setSelectedId(response.variant.id);
    }
  }

  async function combineWithPinned(variant: Data) {
    if (!variant || !pinnedVariant || stale || applying) return;
    const response = await perform({
      operation: 'derive_composition_variant',
      path,
      panel,
      action: 'combine_band',
      source_parameters: variant.parameters,
      partner_parameters: pinnedVariant.parameters,
      keep_band: keepBand,
      split_y_ratio: 0.5,
      ...(preserved.length ? { preserved_zones: preserved } : {}),
    });
    if (response?.variant) {
      setDerivedEntries((prev) => [
        {
          variant: response.variant,
          action: 'combine_band',
          sourceLabel: `${variant.label} + ${pinnedVariant.label}`,
          consequencesVsSource: response.consequences_vs_source,
          seamSummary: response.seam_summary,
        },
        ...prev.filter((entry) => entry.variant.id !== response.variant.id).slice(0, 3),
      ]);
      setSelectedId(response.variant.id);
    }
  }

  function resumeFrom(variant: Data) {
    const params = variant.parameters ?? {};
    if (params.family && FAMILY_OPTIONS.some(([id]) => id === params.family)) {
      setFamily(params.family as FamilyId);
    }
    if (params.dense_band && ['none', 'bottom', 'center', 'top'].includes(params.dense_band)) {
      setDenseZones(params.dense_band);
    }
    if (typeof params.cane_count === 'number') {
      setCaneCount(Math.max(2, Math.min(8, Math.round(params.cane_count))));
    }
    if (typeof params.seed === 'number') {
      setBaseSeed(Math.max(0, Math.round(params.seed)));
    }
    if (Array.isArray(params.opening_zone) && params.opening_zone.length === 4) {
      setUseOpening(true);
      setOpeningRect(params.opening_zone as Rect);
      setOpeningMode(params.opening_mode === 'clear' ? 'clear' : 'leafless');
    } else {
      setUseOpening(false);
    }
    setSelectedId(variant.id);
    setResumedNotice(`Paramètres repris depuis « ${variant.label} » (sans modifier le projet).`);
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
        resetSession();
      }
    } finally {
      setApplying(false);
    }
  }

  const allCandidates: Data[] = [
    ...(pinnedVariant &&
    !comparison?.variants?.some((v: Data) => v.id === pinnedVariant.id) &&
    !derivedEntries.some((e) => e.variant.id === pinnedVariant.id)
      ? [pinnedVariant]
      : []),
    ...(comparison?.variants ?? []),
    ...derivedEntries.map((entry) => entry.variant),
  ];
  const selectedVariant = allCandidates.find((v: Data) => v.id === selectedId) ?? null;

  function renderVariantCard(variant: Data, derived?: DerivedEntry) {
    const isPinned = pinnedVariant?.id === variant.id;
    const canCombine = Boolean(pinnedVariant && pinnedVariant.id !== variant.id && !stale && !applying && !busy);
    return (
      <article
        key={variant.id}
        className="composition-card"
        data-selected={selectedId === variant.id || undefined}
        data-pinned={isPinned || undefined}
      >
        <div className="composition-card-head">
          <label className="check">
            <input
              type="radio"
              name="b3-composition-choice"
              checked={selectedId === variant.id}
              onChange={() => setSelectedId(variant.id)}
            />
            <strong>{variant.label}</strong>
          </label>
          {isPinned && <span className="composition-badge">Épinglée</span>}
          {derived && (
            <span className="composition-badge">
              {derived.action === 'combine_band' ? 'Combinaison' : 'Rythme dérivé'}
            </span>
          )}
        </div>
        <img src={svgImage(variant.svg)} alt={`Variante ${variant.label}`} />
        <p className="helper">
          Métal {decimals(variant.metal_ratio * 100, 1)} % · ajour {decimals(variant.open_area_percent, 1)} % ·{' '}
          {decimals(variant.mass_kg, 2)} kg · coupe {decimals(variant.cut_length_mm / 1000, 2)} m ·{' '}
          {variant.closed_contours} amorçages estimés · {variant.findings_count} alerte(s) · écart silhouette{' '}
          {decimals(variant.silhouette_distance * 100, 1)} %.
        </p>
        {variant.consequences_vs_original && (
          <ConsequencesBlock label="Vs original" data={variant.consequences_vs_original} />
        )}
        {derived && <ConsequencesBlock label={`Vs ${derived.sourceLabel}`} data={derived.consequencesVsSource} />}
        {derived?.seamSummary && (
          <p className="helper">
            Raccord reconstruit à y = {decimals(derived.seamSummary.seam_y_mm, 0)} mm (largeur{' '}
            {decimals(derived.seamSummary.seam_width_mm, 1)} mm) ·{' '}
            {derived.seamSummary.disconnected_finding ? 'alerte métal déconnecté' : 'relié au cadre'}
            {derived.seamSummary.pruned_fragments > 0
              ? ` · ${derived.seamSummary.pruned_fragments} fragment(s) coupé(s) retiré(s)`
              : ''}
            .
          </p>
        )}
        {variant.opening_mode && (
          <p className="helper">
            Fenêtre ({variant.opening_mode === 'clear' ? 'entièrement vide' : 'sans feuilles'}) :{' '}
            {decimals(variant.opening_zone_metal_mm2, 1)} mm² de métal dans la zone.
          </p>
        )}
        <div className="composition-actions">
          <button
            type="button"
            disabled={busy || applying || stale}
            onClick={() => setPinnedVariant(isPinned ? null : variant)}
          >
            {isPinned ? 'Désépingler' : 'Épingler'}
          </button>
          <button
            type="button"
            disabled={!native || busy || !usable || stale || applying}
            onClick={() => void varyRhythm(variant)}
          >
            Varier le rythme
          </button>
          <button
            type="button"
            disabled={!native || !usable || !canCombine}
            title={
              pinnedVariant
                ? `Combiner (${keepBand === 'bottom' ? 'bas' : 'haut'} de cette variante + complément de la variante épinglée)`
                : 'Épinglez d’abord une autre variante pour combiner les deux parties'
            }
            onClick={() => void combineWithPinned(variant)}
          >
            Conserver cette partie
          </button>
          <button type="button" disabled={busy || applying} onClick={() => resumeFrom(variant)}>
            Reprendre ici
          </button>
          <button
            type="button"
            disabled={!native || busy || !usable || applying}
            onClick={() => void saveToLibrary(variant)}
          >
            Enregistrer en bibliothèque
          </button>
        </div>
      </article>
    );
  }

  return (
    <div className="composition-variants">
      <p className="helper">
        Génère localement jusqu’à 9 compositions par famille (bambou, ramures, feuillage, vagues, treillis), filtre les
        doublons, permet d’épingler, varier le rythme, combiner avec raccord reconstruit ou enregistrer en bibliothèque
        locale sans modifier le projet.
      </p>
      <label className="field">
        <span>Famille de composition</span>
        <select value={family} onChange={(e) => setFamily(e.target.value as FamilyId)}>
          {FAMILY_OPTIONS.map(([id, label]) => (
            <option key={id} value={id}>
              {label}
            </option>
          ))}
        </select>
      </label>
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
        Comparer des compositions ({FAMILY_OPTIONS.find(([id]) => id === family)?.[1].toLowerCase()})
      </button>
      <details>
        <summary>Bibliothèque locale de compositions retenues</summary>
        <button type="button" disabled={!native || busy} onClick={() => void loadLibrary()}>
          Actualiser la bibliothèque locale
        </button>
        {libraryEntries && libraryEntries.length === 0 && (
          <p className="helper">Aucune composition enregistrée dans la bibliothèque locale.</p>
        )}
        {libraryEntries && libraryEntries.length > 0 && (
          <ul>
            {libraryEntries.map((entry: Data) => (
              <li key={entry.id}>
                <strong>{entry.title}</strong> ({entry.family} · v{entry.provenance?.generator_version} ·{' '}
                {entry.integrity === 'verified' ? 'SHA-256 vérifié' : entry.integrity}) — {entry.provenance?.source} (
                {entry.provenance?.attempts} essais, {decimals(entry.provenance?.duration_ms ?? 0, 0)} ms)
                <div className="composition-actions">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => resumeFrom({ id: entry.id, label: entry.title, parameters: entry.parameters })}
                  >
                    Reprendre
                  </button>
                  <button
                    type="button"
                    disabled={!native || busy || applying || unsaved || entry.integrity !== 'verified'}
                    aria-label={`Créer un projet depuis « ${entry.title} »`}
                    onClick={() => onCreateProject({ id: entry.id, title: entry.title })}
                  >
                    Créer un projet
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </details>
      {resumedNotice && (
        <p className="helper" role="status">
          {resumedNotice}
        </p>
      )}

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
            {comparison.tried_count} candidats évalués en {decimals(comparison.total_duration_ms, 0)} ms ·{' '}
            {comparison.variants.length} alternative(s) distincte(s) retenue(s). Panneau{' '}
            {decimals(comparison.panel_width_mm, 0)} × {decimals(comparison.panel_height_mm, 0)} mm, ép.{' '}
            {decimals(comparison.thickness_mm, 1)} mm
            {comparison.density_kg_m3 ? `, densité ${decimals(comparison.density_kg_m3, 0)} kg/m³` : ''} · flèche non
            calculée · consommation de tôle estimée dans Dossier.
          </p>
          {pinnedVariant && (
            <div className="composition-pinned-bar" role="status">
              <span>
                Variante épinglée : <strong>{pinnedVariant.label}</strong>
              </span>
              <label className="field composition-band-pick">
                <span>Partie à conserver</span>
                <select value={keepBand} onChange={(e) => setKeepBand(e.target.value as 'bottom' | 'top')}>
                  <option value="bottom">Bas de la variante + haut épinglé</option>
                  <option value="top">Haut de la variante + bas épinglé</option>
                </select>
              </label>
              <div className="composition-actions">
                <button type="button" onClick={() => setSelectedId(pinnedVariant.id)}>
                  Revenir à l’épinglée
                </button>
                <button type="button" onClick={() => setPinnedVariant(null)}>
                  Désépingler
                </button>
              </div>
            </div>
          )}
          <div className="composition-cards" style={{ '--panel-aspect': `${widthMm} / ${heightMm}` } as CSSProperties}>
            <article className="composition-card">
              <strong>Original · témoin fixe</strong>
              <img src={svgImage(comparison.original.svg)} alt="Original témoin du panneau" />
              <p className="helper">
                Métal {decimals(comparison.original.metal_ratio * 100, 1)} % · ajour{' '}
                {decimals(comparison.original.open_area_percent, 1)} % · {decimals(comparison.original.mass_kg, 2)} kg ·
                coupe {decimals(comparison.original.cut_length_mm / 1000, 2)} m · {comparison.original.closed_contours}{' '}
                amorçages estimés · {comparison.original.findings_count} alerte(s).
              </p>
            </article>
            {pinnedVariant &&
              !comparison.variants.some((v: Data) => v.id === pinnedVariant.id) &&
              !derivedEntries.some((e) => e.variant.id === pinnedVariant.id) &&
              renderVariantCard(pinnedVariant)}
            {comparison.variants.map((variant: Data) => renderVariantCard(variant))}
            {derivedEntries.map((entry) => renderVariantCard(entry.variant, entry))}
          </div>
          {comparison.variants.length === 0 && derivedEntries.length === 0 && (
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
                    <strong>{item.label}</strong> ({decimals(item.duration_ms, 0)} ms) : {item.reason}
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
                resetSession();
                onKeepOriginal();
              }}
            >
              Garder l’original
            </button>
            <button
              type="button"
              className="primary"
              disabled={!native || busy || !usable || stale || applying || !selectedVariant}
              onClick={() => selectedVariant && void applyVariant(selectedVariant)}
            >
              Appliquer la variante choisie
            </button>
          </div>
        </section>
      )}
    </div>
  );
}
