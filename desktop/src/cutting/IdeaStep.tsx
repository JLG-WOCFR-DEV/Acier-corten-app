import type { Dispatch, SetStateAction } from 'react';
import type { StepProps } from './steps';
import type { CuttingSpec } from '../cuttingPrompt';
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
  spec,
  setSpec,
  profile,
  hasProject,
  loadProfile,
  applyProfileThresholds,
}: Props) {
  function editSpec(key: keyof CuttingSpec, value: string | number) {
    setSpec((s) => ({
      ...s,
      ...(['material', 'supplier', 'width_mm', 'height_mm', 'thickness_mm', 'process'].includes(key)
        ? { stock_reference: undefined }
        : {}),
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
            setSpec((current) => ({ ...current, width_mm: width, height_mm: height, stock_reference: undefined }));
          }}
        />
        <div className="cutting-fields">{fields.slice(0, 3).map(dimension)}</div>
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
                    setSpec({ ...spec, stock_reference: undefined });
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
