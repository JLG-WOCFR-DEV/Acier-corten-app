import type { Dispatch, SetStateAction } from 'react';
import type { StepProps } from './steps';
import {
  explainCompositionDrivers,
  withoutStockReference,
  type CompositionIntent,
  type CuttingSpec,
} from '../cuttingPrompt';
import type { WorkshopProfile } from '../workshopForm';
import PanelFormatSelect from '../workbench/PanelFormatSelect';
import ProtectedZoneDrawing from '../ProtectedZoneDrawing';
import { ActionIcon } from '../ActionIcon';
const fields: [keyof Omit<CuttingSpec, 'process' | 'material' | 'supplier' | 'protected_zones'>, string][] = [
  ['width_mm', 'Largeur'],
  ['height_mm', 'Hauteur'],
  ['thickness_mm', 'Épaisseur'],
  ['bridge_mm', 'Largeur minimale des attaches'],
  ['hole_mm', 'Ouvertures minimum'],
  ['border_mm', 'Bordure continue'],
  ['tolerance_mm', 'Discrétisation des courbes'],
];

type Props = StepProps & {
  brief: string;
  setBrief: (value: string) => void;
  composition?: CompositionIntent;
  setComposition?: Dispatch<SetStateAction<CompositionIntent>>;
  spec: CuttingSpec;
  setSpec: Dispatch<SetStateAction<CuttingSpec>>;
  profile: WorkshopProfile | null;
  hasProject: boolean;
  loadProfile: () => Promise<void>;
  applyProfileThresholds: () => void;
};
export default function IdeaStep({
  stepTitle,
  locked,
  native,
  issue,
  setStep,
  brief,
  setBrief,
  composition = {},
  setComposition,
  spec,
  setSpec,
  profile,
  hasProject,
  loadProfile,
  applyProfileThresholds,
}: Props) {
  function editSpec(key: keyof CuttingSpec, value: string | number) {
    setSpec((s) => ({
      ...(['material', 'supplier', 'width_mm', 'height_mm', 'thickness_mm', 'process'].includes(key)
        ? withoutStockReference(s)
        : s),
      [key]: value,
    }));
  }
  const dimension = ([key, label]: (typeof fields)[number]) => (
    <label className="cutting-field" key={key}>
      {label} (mm)
      <input
        type="number"
        min="0.000001"
        step="any"
        value={Number.isFinite(spec[key]) ? spec[key] : ''}
        onChange={(e) => editSpec(key, e.target.valueAsNumber)}
      />
    </label>
  );
  const drivers = explainCompositionDrivers(spec, composition);
  function editComposition<K extends keyof CompositionIntent>(key: K, value: string) {
    if (!setComposition) return;
    setComposition((current) => {
      const next = { ...current };
      if (!value) delete next[key];
      else (next as Record<string, string>)[key] = value;
      return next;
    });
  }
  return (
    <section aria-labelledby="cutting-step-title">
      <h3 id="cutting-step-title" ref={stepTitle} tabIndex={-1}>
        Votre idée
      </h3>
      <fieldset disabled={locked}>
        <label className="cutting-field">
          Votre motif
          <textarea
            aria-label="Votre motif"
            rows={4}
            maxLength={2000}
            value={brief}
            onChange={(e) => {
              setBrief(e.target.value);
            }}
          />
        </label>
        <PanelFormatSelect
          className="cutting-field"
          widthMm={spec.width_mm}
          heightMm={spec.height_mm}
          onChange={([width, height]) => {
            setSpec((current) => ({ ...withoutStockReference(current), width_mm: width, height_mm: height }));
          }}
        />
        <div className="cutting-fields">{fields.slice(0, 3).map(dimension)}</div>
        {setComposition && (
          <fieldset className="cutting-composition" disabled={locked}>
            <legend>Intention de composition (facultatif)</legend>
            <div className="cutting-fields">
              <label className="cutting-field">
                Rythme
                <select
                  aria-label="Rythme du motif"
                  value={composition.rhythm ?? ''}
                  onChange={(e) => editComposition('rhythm', e.target.value)}
                >
                  <option value="">Non précisé</option>
                  <option value="regular">Régulier</option>
                  <option value="organic">Organique</option>
                  <option value="clustered">En amas</option>
                  <option value="gradient">Progressif</option>
                </select>
              </label>
              <label className="cutting-field">
                Zones denses
                <select
                  aria-label="Zones denses"
                  value={composition.dense_zones ?? ''}
                  onChange={(e) => editComposition('dense_zones', e.target.value)}
                >
                  <option value="">Non précisé</option>
                  <option value="none">Aucune zone densifiée</option>
                  <option value="bottom">Bas du panneau</option>
                  <option value="center">Bande centrale</option>
                  <option value="top">Haut du panneau</option>
                  <option value="left">Côté gauche</option>
                  <option value="right">Côté droit</option>
                </select>
              </label>
              <label className="cutting-field">
                Direction dominante
                <select
                  aria-label="Direction dominante"
                  value={composition.dominant_direction ?? ''}
                  onChange={(e) => editComposition('dominant_direction', e.target.value)}
                >
                  <option value="">Non précisé</option>
                  <option value="vertical">Verticale</option>
                  <option value="horizontal">Horizontale</option>
                  <option value="diagonal">Diagonale</option>
                  <option value="radial">Rayonnante</option>
                </select>
              </label>
              <label className="cutting-field">
                Degré d’asymétrie
                <select
                  aria-label="Degré d’asymétrie"
                  value={composition.asymmetry ?? ''}
                  onChange={(e) => editComposition('asymmetry', e.target.value)}
                >
                  <option value="">Non précisé</option>
                  <option value="low">Faible</option>
                  <option value="medium">Modéré</option>
                  <option value="high">Marqué</option>
                </select>
              </label>
              <label className="cutting-field">
                Point de vue
                <select
                  aria-label="Point de vue d’usage"
                  value={composition.viewpoint ?? ''}
                  onChange={(e) => editComposition('viewpoint', e.target.value)}
                >
                  <option value="">Non précisé</option>
                  <option value="seated_terrace">Terrasse assise</option>
                  <option value="standing_street">Rue debout</option>
                  <option value="upper_floor">Étage</option>
                  <option value="close_passage">Passage proche</option>
                </select>
              </label>
            </div>
            <details>
              <summary>Détails de composition (détail à préserver, répétitions interdites)</summary>
              <label className="cutting-field">
                Détail à préserver
                <input
                  type="text"
                  maxLength={240}
                  placeholder="Ex. pointes libres des feuilles de bambou"
                  value={composition.preserve_detail ?? ''}
                  onChange={(e) => editComposition('preserve_detail', e.target.value)}
                />
              </label>
              <label className="cutting-field">
                Répétitions interdites
                <input
                  type="text"
                  maxLength={240}
                  placeholder="Ex. pas de grille carrée ni de bandes répétées"
                  value={composition.forbidden_repetitions ?? ''}
                  onChange={(e) => editComposition('forbidden_repetitions', e.target.value)}
                />
              </label>
            </details>
            <p className="helper">
              <strong>Piloté géométriquement :</strong> {drivers.driven_by_engine.join(' · ')}.{' '}
              {drivers.prompt_and_image_guidance.length > 0 ? (
                <>
                  <strong>Indications pour l’image / le prompt uniquement :</strong>{' '}
                  {drivers.prompt_and_image_guidance.join(' ')}
                </>
              ) : (
                'Un brief texte seul reste entièrement valable.'
              )}
            </p>
          </fieldset>
        )}
        <details>
          <summary>Zones à conserver en métal plein</summary>
          <ProtectedZoneDrawing
            key={JSON.stringify([spec.width_mm, spec.height_mm])}
            width={spec.width_mm}
            height={spec.height_mm}
            zones={spec.protected_zones ?? []}
            disabled={locked}
            onAdd={(zone) => {
              setSpec((current) =>
                (current.protected_zones?.length ?? 0) >= 16
                  ? current
                  : { ...current, protected_zones: [...(current.protected_zones ?? []), zone] },
              );
            }}
          />
          {spec.protected_zones?.map((zone, i) => (
            <fieldset key={i}>
              <legend>Zone {i + 1}</legend>
              {['X', 'Y', 'Largeur', 'Hauteur'].map((label, j) => (
                <label key={label}>
                  {label}{' '}
                  <input
                    type="number"
                    step="any"
                    value={Number.isFinite(zone[j]) ? zone[j] : ''}
                    onChange={(e) => {
                      const zones = structuredClone(spec.protected_zones!);
                      zones[i][j] = e.target.valueAsNumber;
                      setSpec({ ...spec, protected_zones: zones });
                    }}
                  />
                </label>
              ))}
              <button
                onClick={() => {
                  setSpec({ ...spec, protected_zones: spec.protected_zones?.filter((_, n) => n !== i) });
                }}
              >
                Retirer la zone
              </button>
            </fieldset>
          ))}
          <button
            disabled={(spec.protected_zones?.length ?? 0) >= 16}
            onClick={() => {
              setSpec({ ...spec, protected_zones: [...(spec.protected_zones ?? []), [0, 0, 10, 10]] });
            }}
          >
            Ajouter un rectangle
          </button>
        </details>
        <details className="cutting-workshop">
          <summary>Réglages atelier</summary>
          <label className="cutting-field">
            Atelier cible
            <input maxLength={120} value={spec.supplier} onChange={(e) => editSpec('supplier', e.target.value)} />
          </label>
          <div className="cutting-fields">
            <label className="cutting-field">
              Procédé
              <select value={spec.process} onChange={(e) => editSpec('process', e.target.value)}>
                <option value="laser">Laser</option>
                <option value="plasma">Plasma</option>
                <option value="to_confirm">À confirmer</option>
              </select>
            </label>
            <label className="cutting-field">
              Matière
              <input maxLength={120} value={spec.material} onChange={(e) => editSpec('material', e.target.value)} />
            </label>
            {fields.slice(3).map(dimension)}
          </div>
          <p className="helper">
            La largeur des attaches concerne les liaisons de métal. Les pointes libres peuvent s’effiler. Confirmez les
            seuils avec l’atelier pour la matière et l’épaisseur choisies.
          </p>
          {hasProject && (
            <button type="button" disabled={!native || locked} onClick={() => void loadProfile()}>
              <ActionIcon name="import" />
              Charger le profil atelier
            </button>
          )}
          {profile && (
            <button type="button" disabled={locked} onClick={applyProfileThresholds}>
              <ActionIcon name="check" />
              Appliquer les seuils du profil
            </button>
          )}
          {profile?.stock?.length ? (
            <label>
              Tôle du brief
              <select
                value={spec.stock_reference ?? ''}
                onChange={(e) => {
                  const row = profile.stock?.find((entry) => entry.reference === e.target.value);
                  if (!row) {
                    setSpec(withoutStockReference(spec));
                    return;
                  }
                  if (row?.thickness_mm && row.process !== 'jet_eau') {
                    setSpec({
                      ...spec,
                      stock_reference: row.reference,
                      material: row.grade,
                      thickness_mm: row.thickness_mm,
                      process:
                        row.process === 'laser_fibre' ? 'laser' : row.process === 'plasma' ? 'plasma' : 'to_confirm',
                      supplier: profile.name,
                    });
                  }
                }}
              >
                <option value="">Choisir une référence</option>
                {profile.stock
                  .filter((r) => r.process !== 'jet_eau')
                  .map((row) => (
                    <option key={row.reference} value={row.reference}>
                      {row.reference} · {row.grade} · {row.thickness_mm} mm
                    </option>
                  ))}
              </select>
            </label>
          ) : null}
          {profile && (
            <p className="helper">
              Profil : {profile.name || 'atelier non renseigné'}. Ses déclarations sont incluses dans le prompt ;
              reportez ses seuils chiffrés dans les champs.
            </p>
          )}
        </details>
      </fieldset>
      {issue && <p role="alert">{issue} Vérifiez aussi les réglages atelier.</p>}
      <button className="primary" disabled={locked || !!issue} onClick={() => setStep(2)}>
        <ActionIcon name="next" />
        Préparer le prompt
      </button>
    </section>
  );
}
