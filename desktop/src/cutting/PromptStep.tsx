import { useState } from 'react';
import type { StepProps, GenerationTrial } from './steps';
import {
  checkHeading,
  type BriefContradiction,
  type CuttingCheck,
  type CuttingSpec,
  type imageMaskBrief,
} from '../cuttingPrompt';
import { ActionIcon } from '../ActionIcon';
import { downloadImage } from '../services/browserFiles';
import { maskImageSize, templatePng } from './maskImages';
function measuredNeck(check: CuttingCheck) {
  const widths = check.findings.flatMap((f) =>
    typeof f.evidence.measured_width_mm === 'number' ? [f.evidence.measured_width_mm] : [],
  );
  return widths.length ? `Col signalé le plus fin ${Math.min(...widths).toFixed(2)} mm` : 'Col minimal indéterminé';
}

type Props = StepProps & {
  prompt: string;
  copy: (text: string) => Promise<void>;
  target: number;
  tolerance: number;
  setTarget: (n: number) => void;
  setTolerance: (n: number) => void;
  mask: ReturnType<typeof imageMaskBrief>;
  contradictions?: BriefContradiction[];
  spec: CuttingSpec;
  canImport: boolean;
  importMask: () => Promise<void>;
  localAttachments: boolean;
  setLocalAttachments: (v: boolean) => void;
  mode: 'svg' | 'parametric';
  setMode: (v: 'svg' | 'parametric') => void;
  generate: () => Promise<void>;
  pending: boolean;
  cancel?: () => Promise<unknown>;
  trial: GenerationTrial | null;
  choose: (index: number) => void;
};
export default function PromptStep({
  stepTitle,
  locked,
  native,
  issue,
  setStep,
  prompt,
  copy,
  target,
  tolerance,
  setTarget,
  setTolerance,
  mask,
  contradictions = [],
  spec,
  canImport,
  importMask,
  localAttachments,
  setLocalAttachments,
  mode,
  setMode,
  generate,
  pending,
  cancel,
  trial,
  choose,
}: Props) {
  const [exportError, setExportError] = useState('');
  const layout = mask.layout;
  const imageSize = layout ? maskImageSize(spec, layout.minimum) : null;
  async function exportTemplate() {
    if (!layout) return;
    setExportError('');
    try {
      await downloadImage(templatePng(spec, layout.border, layout.minimum), 'gabarit-claustra.png');
    } catch {
      setExportError('Téléchargement du gabarit impossible. Réessayez.');
    }
  }
  return (
    <section aria-labelledby="cutting-step-title">
      <h3 id="cutting-step-title" ref={stepTitle} tabIndex={-1}>
        Copier dans ChatGPT
      </h3>
      <p className="helper">Collez le prompt dans votre conversation ChatGPT et demandez le code SVG.</p>
      {issue ? (
        <p role="alert">{issue}</p>
      ) : (
        <>
          <button className="primary" disabled={locked} onClick={() => void copy(prompt)}>
            <ActionIcon name="copy" />
            Copier le prompt
          </button>
          <details className="cutting-prompt-code">
            <summary>Voir le prompt</summary>
            <textarea className="cutting-code" aria-label="Prompt pour ChatGPT" readOnly rows={10} value={prompt} />
          </details>
        </>
      )}
      <fieldset disabled={locked}>
        <legend>Occultation pour l’image ou les variantes locales</legend>
        <label>
          Occultation cible (%){' '}
          <input type="number" min="1" max="99" value={target} onChange={(e) => setTarget(e.target.valueAsNumber)} />
        </label>
        <label>
          Tolérance (points){' '}
          <input
            type="number"
            min="0.1"
            max="25"
            step="0.1"
            value={tolerance}
            onChange={(e) => setTolerance(e.target.valueAsNumber)}
          />
        </label>
      </fieldset>
      {contradictions.map((item) => (
        <div key={item.code} className="proportion-notice" role="status">
          <strong>{item.title}</strong>
          <p>{item.detail}</p>
        </div>
      ))}
      <details className="cutting-prompt-code">
        <summary>Créer un masque PNG avec ChatGPT Image</summary>
        <p className="helper">
          {native
            ? 'À l’import, le cadre et les réserves du gabarit sont remplis aux cotes. Le tracé du motif est conservé ailleurs. Analysez ensuite le résultat.'
            : 'La copie du prompt fonctionne ici. L’import du masque et son analyse sont disponibles dans l’application installée.'}{' '}
          Si le générateur ajoute une marge blanche, recadrez le PNG au contour extérieur du cadre noir avant l’import.
        </p>
        {mask.issue ? (
          <p role="alert">{mask.issue}</p>
        ) : (
          <>
            <textarea
              className="cutting-code"
              aria-label="Prompt du masque PNG"
              readOnly
              rows={8}
              value={mask.prompt}
            />
            <button disabled={locked} onClick={() => void copy(mask.prompt)}>
              <ActionIcon name="copy" />
              Copier le prompt image
            </button>
            {imageSize && (
              <>
                <button disabled={locked} onClick={() => void exportTemplate()}>
                  <ActionIcon name="download" />
                  Télécharger le gabarit PNG
                </button>
                <p className="helper">
                  Joignez le gabarit au prompt. {imageSize.width} × {imageSize.height} px · cadre et réserves en noir.
                  {imageSize.pixelsPerMinimum < 3.95 &&
                    ' La plus petite largeur du brief occupe moins de quatre pixels à cette résolution. Vérifiez les détails après vectorisation.'}
                </p>
                {exportError && <p role="alert">{exportError}</p>}
              </>
            )}
            {native && canImport && (
              <label>
                <input
                  type="checkbox"
                  checked={localAttachments}
                  disabled={locked}
                  onChange={(event) => setLocalAttachments(event.target.checked)}
                />
                Renforcer aussi les attaches fines. Cette option peut retoucher les raccords du motif.
              </label>
            )}
            {native && canImport && (
              <button disabled={locked} onClick={() => void importMask()}>
                Importer le PNG avec ce brief
              </button>
            )}
          </>
        )}
      </details>
      {native && (
        <details>
          <summary>Générer deux variantes avec une IA locale</summary>
          <label>
            Dessin par le modèle
            <select value={mode} onChange={(e) => setMode(e.target.value as typeof mode)}>
              <option value="parametric">Ouvertures paramétriques</option>
              <option value="svg">SVG libre</option>
            </select>
          </label>
          <p>
            Envoi local du brief, de la cible et du format demandé.{' '}
            {mode === 'svg'
              ? 'Le modèle dessine le SVG complet.'
              : 'L’IA choisit les formes et leur grille. Le moteur ajuste l’aire des ouvertures.'}{' '}
            Deux essais par variante, 120 s au total, sans frais de service.
          </p>
          <button
            disabled={
              locked ||
              !!issue ||
              prompt.length > 16000 ||
              !(target > 0 && target < 100 && tolerance > 0 && tolerance <= 25)
            }
            onClick={() => void generate()}
          >
            Générer et contrôler
          </button>
          {prompt.length > 16000 && <p>Brief local limité à 16 000 caractères.</p>}
          {pending && cancel && <button onClick={() => void cancel()}>Annuler la génération</button>}
          {trial?.failure && <p role="alert">{trial.failure}</p>}
          {trial?.candidates.map((row, index) => (
            <article key={row.variant + '-' + row.attempt}>
              <h4>
                Variante {row.variant} · essai {row.attempt}
              </h4>
              <p>
                {row.model} · {row.seconds.toFixed(1)} s · {row.reason}
              </p>
              {row.check && (
                <>
                  <img
                    alt={'Aperçu de la variante ' + row.variant}
                    width={140}
                    height={140}
                    src={'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(row.check.preview_svg)}
                  />
                  <p>
                    {checkHeading(row.check)} ·{' '}
                    {Math.abs(100 - row.check.metrics.open_area_percent - target) <= tolerance
                      ? 'Occultation dans la cible'
                      : 'Occultation hors cible'}
                    .
                  </p>
                  <p>
                    Masse {row.check.metrics.mass_kg.toFixed(3)} kg · {measuredNeck(row.check)} ·{' '}
                    {row.check.findings.length} constats · déplacement à calculer dans le projet.
                  </p>
                  <button disabled={locked} onClick={() => choose(index)}>
                    Examiner cette variante
                  </button>
                </>
              )}
            </article>
          ))}
        </details>
      )}
      <div className="cutting-step-actions">
        <button disabled={locked} onClick={() => setStep(1)}>
          <ActionIcon name="back" />
          Modifier l’idée
        </button>
        <button disabled={locked} onClick={() => setStep(3)}>
          <ActionIcon name="next" />
          Coller le dessin
        </button>
      </div>
    </section>
  );
}
