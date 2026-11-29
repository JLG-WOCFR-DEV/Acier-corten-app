import type { CuttingCheck } from './cuttingPrompt';
import { cachePastedPng } from './services/desktopService';
import { ActionIcon } from './ActionIcon';
import { checkHeading, checkedInputKey } from './cuttingPrompt';
import { errorMessage } from './actionableError';
import type { CuttingWorkflowModel } from './CuttingPromptWorkflow';
function measuredNeck(check: CuttingCheck) {
  const widths = check.findings.flatMap((f) =>
    typeof f.evidence.measured_width_mm === 'number' ? [f.evidence.measured_width_mm] : [],
  );
  return widths.length ? `Col signalé le plus fin ${Math.min(...widths).toFixed(2)} mm` : 'Col minimal indéterminé';
}

export function CuttingGenerationStep({ model }: { model: CuttingWorkflowModel }) {
  const {
    cancel,
    onClose,
    native,
    perform,
    onImportMask,
    spec,
    brief,
    setSvg,
    profile,
    setResult,
    setNotice,
    pastedImage,
    setPastedImage,
    localAttachments,
    setLocalAttachments,
    pending,
    setPending,
    setStep,
    stepTitle,
    mode,
    setMode,
    target,
    setTarget,
    tolerance,
    setTolerance,
    setChosen,
    setGeneration,
    locked,
    issue,
    prompt,
    mask,
    trialKey,
    trial,
    copy,
  } = model;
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
      <details className="cutting-prompt-code" open={pastedImage ? true : undefined}>
        <summary>Créer un masque PNG avec ChatGPT Image</summary>
        <p className="helper">
          {native
            ? 'Importez le PNG aux dimensions du brief, puis analysez le motif.'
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
            {native && onImportMask && (
              <label>
                <input
                  type="checkbox"
                  checked={localAttachments}
                  disabled={locked}
                  onChange={(event) => setLocalAttachments(event.target.checked)}
                />
                Ajouter le cadre et renforcer les attaches localement. Les détails trop fins pour la résolution de la
                photo sont conservés pour vérification.
              </label>
            )}
            {pastedImage && (
              <button disabled={locked} onClick={() => setPastedImage(null)}>
                Retirer l’image collée
              </button>
            )}
            {native && onImportMask && (
              <button
                disabled={locked}
                onClick={async () => {
                  setPending(true);
                  try {
                    if (
                      await onImportMask(
                        {
                          spec,
                          ...(localAttachments ? { local_attachments: true } : {}),
                          prompt: mask.prompt,
                          description: brief,
                          target,
                          tolerance,
                          ...(profile ? { workshop: profile } : {}),
                        },
                        pastedImage ? await cachePastedPng(pastedImage) : undefined,
                      )
                    )
                      onClose();
                  } catch (e) {
                    setNotice(errorMessage(e));
                  } finally {
                    setPending(false);
                  }
                }}
              >
                {pastedImage ? 'Importer le PNG collé avec ce brief' : 'Importer le PNG avec ce brief'}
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
            onClick={async () => {
              setPending(true);
              try {
                const data = await perform({
                  operation: 'generate_local_svg',
                  mode,
                  prompt,
                  spec,
                  target,
                  tolerance,
                  ...(profile ? { workshop: profile } : {}),
                });
                if (data) setGeneration({ key: trialKey, candidates: data.candidates, failure: data.failure });
              } finally {
                setPending(false);
              }
            }}
          >
            Générer et contrôler
          </button>
          {prompt.length > 16000 && <p>Brief local limité à 16 000 caractères.</p>}
          {pending && cancel && (
            <button onClick={() => void cancel().catch((e) => setNotice(errorMessage(e)))}>
              Annuler la génération
            </button>
          )}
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
                  <button
                    disabled={locked}
                    onClick={() => {
                      setChosen({
                        selected: index,
                        target,
                        tolerance,
                        prompt,
                        candidates: trial.candidates.map(({ variant, attempt, model, raw, model_output, seconds }) => ({
                          variant,
                          attempt,
                          model,
                          raw,
                          model_output,
                          seconds,
                        })),
                      });
                      setSvg(row.raw);
                      setResult({ key: checkedInputKey(row.raw, spec), check: row.check! });
                      setStep(3);
                    }}
                  >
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
