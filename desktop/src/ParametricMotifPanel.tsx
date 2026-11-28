import { useEffect, useRef, useState } from 'react';
import { ActionIcon } from './ActionIcon';
import type { Motif, ParametricFamily } from './motifCatalog';
import { parametricPreviewRequest, type ParametricParameters } from './motifLibraryQuery';
import type { MotifOptions } from './motifProperties';
import { parametricFields, parametricSummary, sameParameters, type ParametricPreview } from './parametricMotifs';

type Preview = (payload: Record<string, any>) => Promise<Record<string, any>>;

/** Settings of a parametric family with the worker's preview: bounds read from the rules in
 * force, refusals stated as they are, never corrected. Nothing is written before « Créer ». */
export default function ParametricMotifPanel({
  motif,
  options,
  optionsValid,
  busy,
  preview,
  onCreate,
}: {
  motif: Motif & { parametric: { family: ParametricFamily } };
  options: MotifOptions;
  optionsValid: boolean;
  busy: boolean;
  preview?: Preview;
  onCreate: (parameters: ParametricParameters) => void;
}) {
  const family = motif.parametric.family;
  const [parameters, setParameters] = useState<ParametricParameters | null>(null);
  const [result, setResult] = useState<ParametricPreview | null>(null);
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  const sequence = useRef(0);
  const fields = parametricFields(family);
  const incomplete = parameters !== null && fields.some((field) => !Number.isFinite(parameters[field.key]));
  useEffect(() => {
    if (!preview || !optionsValid || incomplete) return;
    const ticket = ++sequence.current;
    setPending(true);
    const timer = window.setTimeout(
      () => {
        preview(parametricPreviewRequest(motif.id, options, parameters))
          .then((value) => {
            if (ticket !== sequence.current) return;
            setResult(value as ParametricPreview);
            if (parameters === null) setParameters((value as ParametricPreview).parameters);
            setError('');
          })
          .catch((reason) => {
            if (ticket !== sequence.current) return;
            setError(reason instanceof Error ? reason.message : String(reason));
          })
          .finally(() => {
            if (ticket === sequence.current) setPending(false);
          });
      },
      parameters === null ? 0 : 350,
    );
    return () => window.clearTimeout(timer);
  }, [preview, motif.id, options.thickness_mm, options.density_kg_m3, optionsValid, parameters, incomplete]);
  const fmt = (value: number) => new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 }).format(value);
  if (!preview)
    return (
      <p className="detail-note parametric-note">
        Réglages et aperçu disponibles dans l’application installée : la maille, le pont et la marge y sont bornés par
        les seuils de découpe à l’épaisseur choisie.
      </p>
    );
  const current = result !== null && parameters !== null && sameParameters(result.parameters, parameters);
  const ready = current && !pending && result.violations.length === 0 && result.svg !== null;
  const summary = result && current ? parametricSummary(result) : null;
  return (
    <section className="parametric-panel" aria-label={'Réglages de ' + motif.title}>
      <div className="parametric-picture">
        {result?.svg ? (
          <img
            src={'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(result.svg)}
            alt={'Aperçu de la découpe : ' + motif.title}
          />
        ) : (
          <p className="detail-note">{pending ? 'Calcul de l’aperçu…' : 'Aucun aperçu pour ces réglages.'}</p>
        )}
        {pending && result?.svg && <span className="parametric-pending">Mise à jour…</span>}
      </div>
      {summary && (
        <p className="parametric-summary" aria-live="polite">
          {summary}
        </p>
      )}
      {parameters && (
        <div className="parametric-fields">
          {fields.map((field) => {
            const bound = result?.bounds[field.key];
            return (
              <label key={field.key}>
                <span>{field.label}</span>
                <input
                  type="number"
                  step={field.step}
                  aria-label={field.label}
                  aria-describedby={'parametric-hint-' + field.key}
                  value={Number.isFinite(parameters[field.key]) ? parameters[field.key] : ''}
                  onChange={(event) =>
                    setParameters({ ...parameters, [field.key]: event.target.valueAsNumber } as ParametricParameters)
                  }
                />
                <small id={'parametric-hint-' + field.key}>
                  {field.hint}
                  {bound && bound.min <= bound.max ? ` · de ${fmt(bound.min)} à ${fmt(bound.max)}${field.unit}` : ''}
                </small>
              </label>
            );
          })}
          {family === 'nid-abeille' && (
            <label>
              <span>Orientation</span>
              <select
                aria-label="Orientation des hexagones"
                value={String(parameters.orientation)}
                onChange={(event) => setParameters({ ...parameters, orientation: event.target.value })}
              >
                <option value="pointe">Pointe en haut</option>
                <option value="plat">Côté plat en haut</option>
              </select>
              <small>Sens des alvéoles</small>
            </label>
          )}
        </div>
      )}
      {incomplete && <p role="alert">Saisissez une valeur dans chaque réglage.</p>}
      {current && result.violations.length > 0 && (
        <div role="alert" className="parametric-refusal">
          <strong>Réglage refusé, rien n’est corrigé à votre place :</strong>
          <ul>
            {result.violations.map((row) => (
              <li key={row.message}>{row.message}</li>
            ))}
          </ul>
        </div>
      )}
      {error && <p role="alert">{error}</p>}
      <div className="parametric-actions">
        <button
          type="button"
          disabled={busy || pending || parameters === null}
          onClick={() => {
            setParameters(null);
            setResult(null);
          }}
        >
          <ActionIcon name="reset" />
          Réglages par défaut
        </button>
        <button
          className="primary"
          type="button"
          data-action="use"
          disabled={busy || !ready || !optionsValid}
          onClick={() => parameters && onCreate(parameters)}
        >
          <ActionIcon name="create" />
          Créer le projet
        </button>
      </div>
      <p className="detail-note">
        Bornes lues dans les seuils de découpe à {fmt(options.thickness_mm)} mm (pont, ouverture, bord, ajour au plus de
        50 %) et dans les indicateurs de tenue au vent d’un nouveau projet. Seules des mailles entières sont découpées :
        aucune maille n’est coupée par la marge.
      </p>
    </section>
  );
}
