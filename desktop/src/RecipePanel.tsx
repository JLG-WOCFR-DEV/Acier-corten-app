import { useEffect, useState } from 'react';
import { ActionIcon } from './ActionIcon';
import { draftFromStep, sameDraft } from './recipeDraft';
import type { ReadonlyZone } from './protectedZones';
type Data = Record<string, any>;
const labels: Record<string, string> = {
  ok: 'prête',
  failed: 'impossible',
  blocked: 'bloquée',
  disabled: 'désactivée',
  pending: 'en attente',
  import: 'Motif initial',
  pattern: 'Motif',
  composition: 'Composition',
  rounds: 'Trous ronds',
  slots: 'Fentes arrondies',
};
const number = (value: unknown) =>
  typeof value === 'number' && Number.isFinite(value)
    ? new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 4 }).format(value)
    : '—';
export default function RecipePanel({
  recipe,
  path,
  panel,
  correction,
  points,
  protectedZones,
  native,
  busy,
  usable,
  perform,
  onPreview,
}: {
  recipe: Data | null;
  path: string;
  panel: number;
  correction: string;
  points: Data;
  protectedZones?: readonly ReadonlyZone[];
  native: boolean;
  busy: boolean;
  usable: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
  onPreview: (svg: string | null) => void;
}) {
  const parameters = {
    start: [points.x, points.y],
    end: [points.x2, points.y2],
    center: [points.x, points.y],
    width_mm: points.width,
    radius_mm: points.radius,
    amount_mm: points.amount,
  };
  const [pattern, setPattern] = useState({
    kind: 'foliage',
    motif: 'leaves',
    margin_mm: 25,
    pitch_mm: 64,
    row_pitch_mm: 94,
    orientation_deg: 0,
    radius_mm: 4,
    slot_length_mm: 12,
    leaf_length_mm: 80,
    leaf_width_mm: 50,
    columns: 12,
    rows: 18,
    stagger: true,
    gradient: false,
    axis: 'y',
    radius_min_mm: 3,
    radius_max_mm: 6,
    scale_min: 0.75,
    scale_max: 1,
  });
  const [selected, setSelected] = useState('');
  const chosen = (recipe?.steps ?? []).find((step: Data) => step.id === selected) ?? null;
  const [draft, setDraft] = useState<Data>({});
  useEffect(() => {
    if (chosen) setDraft(draftFromStep(chosen));
  }, [chosen?.id, JSON.stringify(chosen?.parameters)]);
  const draftDirty = !!chosen && !sameDraft(draft, chosen);
  function setNumber(key: string, value: number) {
    setDraft((current) => ({ ...current, [key]: value }));
  }
  function setPair(key: string, index: number, value: number) {
    setDraft((current) => {
      const pair = [...(current[key] ?? [0, 0])];
      pair[index] = value;
      return { ...current, [key]: pair };
    });
  }
  const patternParameters =
    pattern.kind === 'foliage'
      ? {
          kind: 'foliage',
          motif: pattern.motif,
          margin_mm: pattern.margin_mm,
          pitch_mm: pattern.pitch_mm,
          row_pitch_mm: pattern.row_pitch_mm,
          orientation_deg: pattern.orientation_deg,
          leaf_length_mm: pattern.leaf_length_mm,
          leaf_width_mm: pattern.leaf_width_mm,
          columns: pattern.columns,
          rows: pattern.rows,
          stagger: pattern.stagger,
          gradient: {
            enabled: pattern.gradient,
            axis: pattern.axis,
            scale_min: pattern.scale_min,
            scale_max: pattern.scale_max,
          },
        }
      : {
          kind: pattern.kind,
          margin_mm: pattern.margin_mm,
          pitch_mm: pattern.pitch_mm,
          orientation_deg: pattern.orientation_deg,
          radius_mm: pattern.radius_mm,
          slot_length_mm: pattern.slot_length_mm,
          columns: pattern.columns,
          rows: pattern.rows,
          gradient: {
            enabled: pattern.gradient,
            axis: pattern.axis,
            radius_min_mm: pattern.radius_min_mm,
            radius_max_mm: pattern.radius_max_mm,
          },
        };
  if (recipe && (recipe.status === 'future' || recipe.status === 'unreadable' || recipe.status === 'missing')) {
    return (
      <div className="recipe-panel">
        <h2>Étapes du motif</h2>
        <p role="alert">{recipe.reason}</p>
        {recipe.status !== 'future' && (
          <button disabled={!native || busy || !usable} onClick={() => perform({ operation: 'recover_recipe', path })}>
            <ActionIcon name="reset" /> Restaurer la copie précédente
          </button>
        )}
      </div>
    );
  }
  return (
    <div className="recipe-panel">
      <h2>Étapes du motif</h2>
      <p className="helper">Ajustez les étapes, puis appliquez le résultat.</p>
      {recipe?.recovery && (
        <p className="helper" role="status">
          {recipe.recovery}
        </p>
      )}
      {!recipe ? (
        <button
          className="full"
          disabled={!native || busy || !usable}
          onClick={() => perform({ operation: 'adopt_recipe', path })}
        >
          Créer une recette
        </button>
      ) : (
        <>
          {(recipe.steps ?? []).some((step: Data) => step.status === 'pending') && (
            <button
              disabled={!native || busy || !usable}
              onClick={() => perform({ operation: 'evaluate_recipe', path })}
            >
              <ActionIcon name="check" /> Recalculer l’aperçu
            </button>
          )}
          <ol className="recipe-steps">
            {(recipe.steps ?? []).map((step: Data) => (
              <li key={step.id}>
                <strong>
                  {labels[step.type] ?? step.type} · panneau {step.panel ?? '—'}
                </strong>
                <span>{labels[step.status] ?? step.status}</span>
                {step.reason && <small>{step.reason}</small>}
                {step.report && (
                  <small>
                    Ajourage {number(step.report.open_area_percent_before)} →{' '}
                    {number(step.report.open_area_percent_after)} %. Masse {number(step.report.mass_kg_before)} →{' '}
                    {number(step.report.mass_kg_after)} kg. Écart minimal {number(step.report.minimum_gap_mm)} mm.{' '}
                    {step.report.gradient_axis
                      ? `Gradient ${String(step.report.gradient_axis).toUpperCase()} ${number(step.report.radius_min_mm)}–${number(step.report.radius_max_mm)} mm. `
                      : ''}
                    {step.report.rule_statement} {step.report.wind_statement}
                  </small>
                )}
                <span className="recipe-actions">
                  <button
                    disabled={!native || busy || !usable || step.type === 'import'}
                    onClick={() => setSelected(step.id)}
                  >
                    {selected === step.id ? 'Étape choisie' : 'Modifier'}
                  </button>
                  <button
                    disabled={!native || busy || !usable || step.status !== 'ok'}
                    onClick={async () => {
                      const value = await perform({ operation: 'preview_recipe_step', path, step: step.id });
                      onPreview(value?.preview_svg ?? null);
                    }}
                  >
                    <ActionIcon name="search" /> Aperçu
                  </button>
                  <button
                    disabled={!native || busy || !usable || step.status !== 'ok' || recipe.output_step_id === step.id}
                    onClick={() => perform({ operation: 'designate_output', path, step: step.id })}
                  >
                    Sortie
                  </button>
                  {step.type !== 'import' && (
                    <button
                      disabled={!native || busy || !usable}
                      onClick={() => perform({ operation: 'duplicate_recipe_step', path, step: step.id })}
                    >
                      <ActionIcon name="copy" /> Dupliquer
                    </button>
                  )}
                  {step.type !== 'import' && (
                    <button
                      disabled={!native || busy || !usable}
                      onClick={() =>
                        perform({ operation: 'update_recipe_step', path, step: step.id, enabled: !step.enabled })
                      }
                    >
                      {step.enabled ? 'Désactiver' : 'Activer'}
                    </button>
                  )}
                </span>
              </li>
            ))}
          </ol>
          {chosen && chosen.type !== 'import' && (
            <div className="recipe-draft">
              <h3>Paramètres de l’étape</h3>
              <p className="helper">
                {draftDirty
                  ? 'Brouillon local, pas encore enregistré.'
                  : 'Les champs montrent les paramètres de cette étape.'}{' '}
                Un échec laisse cette saisie et la dernière géométrie appliquée.
              </p>
              {chosen.type === 'remove_hole' && (
                <div className="form-pair">
                  <label className="field">
                    <span>X</span>
                    <input
                      aria-label="Centre X de l’étape"
                      type="number"
                      value={draft.center?.[0] ?? ''}
                      onChange={(event) => setPair('center', 0, event.target.valueAsNumber)}
                    />
                  </label>
                  <label className="field">
                    <span>Y</span>
                    <input
                      aria-label="Centre Y de l’étape"
                      type="number"
                      value={draft.center?.[1] ?? ''}
                      onChange={(event) => setPair('center', 1, event.target.valueAsNumber)}
                    />
                  </label>
                </div>
              )}
              {chosen.type === 'bridge' && (
                <>
                  <div className="form-pair">
                    <label className="field">
                      <span>Départ X</span>
                      <input
                        aria-label="Départ X du pont"
                        type="number"
                        value={draft.start?.[0] ?? ''}
                        onChange={(event) => setPair('start', 0, event.target.valueAsNumber)}
                      />
                    </label>
                    <label className="field">
                      <span>Départ Y</span>
                      <input
                        aria-label="Départ Y du pont"
                        type="number"
                        value={draft.start?.[1] ?? ''}
                        onChange={(event) => setPair('start', 1, event.target.valueAsNumber)}
                      />
                    </label>
                  </div>
                  <div className="form-pair">
                    <label className="field">
                      <span>Arrivée X</span>
                      <input
                        aria-label="Arrivée X du pont"
                        type="number"
                        value={draft.end?.[0] ?? ''}
                        onChange={(event) => setPair('end', 0, event.target.valueAsNumber)}
                      />
                    </label>
                    <label className="field">
                      <span>Arrivée Y</span>
                      <input
                        aria-label="Arrivée Y du pont"
                        type="number"
                        value={draft.end?.[1] ?? ''}
                        onChange={(event) => setPair('end', 1, event.target.valueAsNumber)}
                      />
                    </label>
                  </div>
                  <label className="field">
                    <span>Largeur</span>
                    <input
                      aria-label="Largeur du pont de l’étape"
                      type="number"
                      value={draft.width_mm ?? ''}
                      onChange={(event) => setNumber('width_mm', event.target.valueAsNumber)}
                    />
                  </label>
                </>
              )}
              {chosen.type === 'thicken' && (
                <>
                  <div className="form-pair">
                    <label className="field">
                      <span>Centre X</span>
                      <input
                        aria-label="Centre X de l’épaississement"
                        type="number"
                        value={draft.center?.[0] ?? ''}
                        onChange={(event) => setPair('center', 0, event.target.valueAsNumber)}
                      />
                    </label>
                    <label className="field">
                      <span>Centre Y</span>
                      <input
                        aria-label="Centre Y de l’épaississement"
                        type="number"
                        value={draft.center?.[1] ?? ''}
                        onChange={(event) => setPair('center', 1, event.target.valueAsNumber)}
                      />
                    </label>
                  </div>
                  <div className="form-pair">
                    <label className="field">
                      <span>Rayon</span>
                      <input
                        aria-label="Rayon de l’étape"
                        type="number"
                        value={draft.radius_mm ?? ''}
                        onChange={(event) => setNumber('radius_mm', event.target.valueAsNumber)}
                      />
                    </label>
                    <label className="field">
                      <span>Épaisseur dans le plan</span>
                      <input
                        aria-label="Épaississement de l’étape"
                        type="number"
                        value={draft.amount_mm ?? ''}
                        onChange={(event) => setNumber('amount_mm', event.target.valueAsNumber)}
                      />
                    </label>
                  </div>
                </>
              )}
              {chosen.type === 'pattern' && draft.kind === 'rounds' && (
                <label className="field">
                  <span>Rayon</span>
                  <input
                    aria-label="Rayon du motif de l’étape"
                    type="number"
                    value={draft.radius_mm ?? ''}
                    onChange={(event) => setNumber('radius_mm', event.target.valueAsNumber)}
                  />
                </label>
              )}
              {chosen.type === 'pattern' && draft.kind === 'slots' && (
                <div className="form-pair">
                  <label className="field">
                    <span>Rayon</span>
                    <input
                      aria-label="Rayon du motif de l’étape"
                      type="number"
                      value={draft.radius_mm ?? ''}
                      onChange={(event) => setNumber('radius_mm', event.target.valueAsNumber)}
                    />
                  </label>
                  <label className="field">
                    <span>Longueur</span>
                    <input
                      aria-label="Longueur de fente de l’étape"
                      type="number"
                      value={draft.slot_length_mm ?? ''}
                      onChange={(event) => setNumber('slot_length_mm', event.target.valueAsNumber)}
                    />
                  </label>
                </div>
              )}
              {chosen.type === 'pattern' && draft.kind === 'foliage' && (
                <div className="form-pair">
                  <label className="field">
                    <span>Longueur de feuille</span>
                    <input
                      aria-label="Longueur de feuille de l’étape"
                      type="number"
                      value={draft.leaf_length_mm ?? ''}
                      onChange={(event) => setNumber('leaf_length_mm', event.target.valueAsNumber)}
                    />
                  </label>
                  <label className="field">
                    <span>Largeur de feuille</span>
                    <input
                      aria-label="Largeur de feuille de l’étape"
                      type="number"
                      value={draft.leaf_width_mm ?? ''}
                      onChange={(event) => setNumber('leaf_width_mm', event.target.valueAsNumber)}
                    />
                  </label>
                </div>
              )}
              <div className="form-pair">
                <button
                  disabled={!native || busy || !usable || !draftDirty}
                  onClick={() => perform({ operation: 'update_recipe_step', path, step: chosen.id, parameters: draft })}
                >
                  Enregistrer les paramètres
                </button>
                <button disabled={!draftDirty} onClick={() => setDraft(draftFromStep(chosen))}>
                  Abandonner le brouillon
                </button>
              </div>
            </div>
          )}
          <p className="helper">
            Résultat : {recipe.output_ready ? 'prêt' : 'indisponible'}. {recipe.output_reason ?? ''}
          </p>
          <button
            className="full"
            disabled={!native || busy || !usable || correction === 'simplify_contours'}
            onClick={() => perform({ operation: 'add_recipe_step', path, panel, correction, parameters })}
          >
            Ajouter l’opération courante
          </button>
          {correction === 'simplify_contours' && (
            <p>
              Pour cette simplification, utilisez « Prévisualiser la proposition », puis « Appliquer et réanalyser ».
            </p>
          )}
          <div className="form-pair">
            <button
              disabled={!native || busy || !usable || !(recipe.history_cursor > 0)}
              onClick={() => perform({ operation: 'undo_recipe', path, direction: -1 })}
            >
              <ActionIcon name="undo" /> Annuler
            </button>
            <button
              disabled={!native || busy || !usable || recipe.history_cursor >= recipe.history_length - 1}
              onClick={() => perform({ operation: 'undo_recipe', path, direction: 1 })}
            >
              <ActionIcon name="redo" /> Rétablir
            </button>
          </div>
          <button
            className="primary full"
            disabled={!native || busy || !usable || !recipe.output_ready}
            onClick={() =>
              perform({
                operation: 'apply_recipe',
                path,
                ...(protectedZones?.length ? { panel, preserved_zones: protectedZones } : {}),
              })
            }
          >
            <ActionIcon name="check" /> Appliquer au motif
          </button>
        </>
      )}
      <details className="pattern-form" open>
        <summary>Motif paramétrique</summary>
        <p className="helper">
          Règle atelier provisoire : la bordure ne peut pas être plus étroite que le seuil de ligament du projet. Ce
          n’est pas une donnée fournisseur confirmée. Un ajourage plus grand n’est pas présenté comme une charge de vent
          plus faible. Le feuillage est un tracé original d’écran d’intimité, dans la famille des panneaux à feuilles :
          les modèles du commerce annoncent souvent environ 35 % d’ouverture, sans que ce générateur reproduise un de
          leurs fichiers.
        </p>
        <label className="field">
          <span>Famille</span>
          <select
            aria-label="Famille de motif"
            value={pattern.kind}
            onChange={(event) => setPattern((current) => ({ ...current, kind: event.target.value }))}
          >
            <option value="rounds">Trous ronds</option>
            <option value="slots">Fentes arrondies</option>
            <option value="foliage">Feuillage d’écran</option>
          </select>
        </label>
        <div className="form-pair">
          <label className="field">
            <span>Bordure</span>
            <div>
              <input
                aria-label="Bordure du motif"
                type="number"
                min={0}
                step="any"
                value={pattern.margin_mm}
                onChange={(event) => setPattern((current) => ({ ...current, margin_mm: event.target.valueAsNumber }))}
              />
              <small>mm</small>
            </div>
          </label>
          <label className="field">
            <span>Pas</span>
            <div>
              <input
                aria-label="Pas du motif"
                type="number"
                min={0}
                step="any"
                value={pattern.pitch_mm}
                onChange={(event) => setPattern((current) => ({ ...current, pitch_mm: event.target.valueAsNumber }))}
              />
              <small>mm</small>
            </div>
          </label>
        </div>
        <div className="form-pair">
          <label className="field">
            <span>Orientation</span>
            <div>
              <input
                aria-label="Orientation du motif"
                type="number"
                min={0}
                max={180}
                step="any"
                value={pattern.orientation_deg}
                onChange={(event) =>
                  setPattern((current) => ({ ...current, orientation_deg: event.target.valueAsNumber }))
                }
              />
              <small>°</small>
            </div>
          </label>
          {pattern.kind !== 'foliage' && (
            <label className="field">
              <span>Rayon</span>
              <div>
                <input
                  aria-label="Rayon du motif"
                  type="number"
                  min={0}
                  step="any"
                  value={pattern.radius_mm}
                  onChange={(event) => setPattern((current) => ({ ...current, radius_mm: event.target.valueAsNumber }))}
                />
                <small>mm</small>
              </div>
            </label>
          )}
        </div>
        {pattern.kind === 'slots' && (
          <label className="field">
            <span>Longueur de fente</span>
            <div>
              <input
                aria-label="Longueur de fente"
                type="number"
                min={0}
                step="any"
                value={pattern.slot_length_mm}
                onChange={(event) =>
                  setPattern((current) => ({ ...current, slot_length_mm: event.target.valueAsNumber }))
                }
              />
              <small>mm</small>
            </div>
          </label>
        )}
        {pattern.kind === 'foliage' && (
          <>
            <label className="field">
              <span>Feuillage</span>
              <select
                aria-label="Type de feuillage"
                value={pattern.motif}
                onChange={(event) => setPattern((current) => ({ ...current, motif: event.target.value }))}
              >
                <option value="leaves">Feuilles alternées</option>
                <option value="fronds">Frondes étroites</option>
              </select>
            </label>
            <div className="form-pair">
              <label className="field">
                <span>Longueur de feuille</span>
                <div>
                  <input
                    aria-label="Longueur de feuille"
                    type="number"
                    min={0}
                    step="any"
                    value={pattern.leaf_length_mm}
                    onChange={(event) =>
                      setPattern((current) => ({ ...current, leaf_length_mm: event.target.valueAsNumber }))
                    }
                  />
                  <small>mm</small>
                </div>
              </label>
              <label className="field">
                <span>Largeur de feuille</span>
                <div>
                  <input
                    aria-label="Largeur de feuille"
                    type="number"
                    min={0}
                    step="any"
                    value={pattern.leaf_width_mm}
                    onChange={(event) =>
                      setPattern((current) => ({ ...current, leaf_width_mm: event.target.valueAsNumber }))
                    }
                  />
                  <small>mm</small>
                </div>
              </label>
            </div>
            <label className="field">
              <span>Pas vertical</span>
              <div>
                <input
                  aria-label="Pas vertical"
                  type="number"
                  min={0}
                  step="any"
                  value={pattern.row_pitch_mm}
                  onChange={(event) =>
                    setPattern((current) => ({ ...current, row_pitch_mm: event.target.valueAsNumber }))
                  }
                />
                <small>mm</small>
              </div>
            </label>
            <label className="check">
              <input
                aria-label="Rangées décalées"
                type="checkbox"
                checked={pattern.stagger}
                onChange={(event) => setPattern((current) => ({ ...current, stagger: event.target.checked }))}
              />
              Rangées décalées
            </label>
          </>
        )}
        <div className="form-pair">
          <label className="field">
            <span>Colonnes</span>
            <div>
              <input
                aria-label="Colonnes du motif"
                type="number"
                min={1}
                max={pattern.kind === 'foliage' ? 40 : 16}
                step={1}
                value={pattern.columns}
                onChange={(event) => setPattern((current) => ({ ...current, columns: event.target.valueAsNumber }))}
              />
            </div>
          </label>
          <label className="field">
            <span>Rangées</span>
            <div>
              <input
                aria-label="Rangées du motif"
                type="number"
                min={1}
                max={pattern.kind === 'foliage' ? 40 : 16}
                step={1}
                value={pattern.rows}
                onChange={(event) => setPattern((current) => ({ ...current, rows: event.target.valueAsNumber }))}
              />
            </div>
          </label>
        </div>
        <label className="check">
          <input
            type="checkbox"
            checked={pattern.gradient}
            onChange={(event) => setPattern((current) => ({ ...current, gradient: event.target.checked }))}
          />
          {pattern.kind === 'foliage' ? 'Gradient de taille' : 'Gradient de rayon'}
        </label>
        {pattern.gradient && pattern.kind !== 'foliage' && (
          <div className="form-pair">
            <label className="field">
              <span>Direction</span>
              <select
                aria-label="Direction du gradient"
                value={pattern.axis}
                onChange={(event) => setPattern((current) => ({ ...current, axis: event.target.value }))}
              >
                <option value="x">X</option>
                <option value="y">Y</option>
              </select>
            </label>
            <label className="field">
              <span>Rayon min</span>
              <div>
                <input
                  aria-label="Rayon minimal"
                  type="number"
                  min={0}
                  step="any"
                  value={pattern.radius_min_mm}
                  onChange={(event) =>
                    setPattern((current) => ({ ...current, radius_min_mm: event.target.valueAsNumber }))
                  }
                />
                <small>mm</small>
              </div>
            </label>
            <label className="field">
              <span>Rayon max</span>
              <div>
                <input
                  aria-label="Rayon maximal"
                  type="number"
                  min={0}
                  step="any"
                  value={pattern.radius_max_mm}
                  onChange={(event) =>
                    setPattern((current) => ({ ...current, radius_max_mm: event.target.valueAsNumber }))
                  }
                />
                <small>mm</small>
              </div>
            </label>
          </div>
        )}
        {pattern.gradient && pattern.kind === 'foliage' && (
          <div className="form-pair">
            <label className="field">
              <span>Direction</span>
              <select
                aria-label="Direction du gradient"
                value={pattern.axis}
                onChange={(event) => setPattern((current) => ({ ...current, axis: event.target.value }))}
              >
                <option value="x">X</option>
                <option value="y">Y</option>
              </select>
            </label>
            <label className="field">
              <span>Échelle min</span>
              <div>
                <input
                  aria-label="Échelle minimale"
                  type="number"
                  min={0.4}
                  max={1.5}
                  step="any"
                  value={pattern.scale_min}
                  onChange={(event) => setPattern((current) => ({ ...current, scale_min: event.target.valueAsNumber }))}
                />
              </div>
            </label>
            <label className="field">
              <span>Échelle max</span>
              <div>
                <input
                  aria-label="Échelle maximale"
                  type="number"
                  min={0.4}
                  max={1.5}
                  step="any"
                  value={pattern.scale_max}
                  onChange={(event) => setPattern((current) => ({ ...current, scale_max: event.target.valueAsNumber }))}
                />
              </div>
            </label>
          </div>
        )}
        <button
          className="full"
          disabled={!native || busy || !usable || !recipe}
          onClick={() =>
            perform({ operation: 'add_recipe_step', path, panel, correction: 'pattern', parameters: patternParameters })
          }
        >
          Ajouter le motif à la recette
        </button>
      </details>
    </div>
  );
}
