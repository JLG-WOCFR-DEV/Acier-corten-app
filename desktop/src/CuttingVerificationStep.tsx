import { ActionIcon } from './ActionIcon';
import {
  buildRefusalRepairPrompt,
  buildRepairPrompt,
  canRepairWithBridges,
  checkHeading,
  cuttingEvidence,
} from './cuttingPrompt';
import { errorMessage, parseError } from './actionableError';
import { findingMessage, findingSummary } from './journeyMessages';
import type { CuttingWorkflowModel } from './CuttingPromptWorkflow';
export function CuttingVerificationStep({ model }: { model: CuttingWorkflowModel }) {
  const {
    onClose,
    native,
    error,
    onCreate,
    spec,
    brief,
    svg,
    setSvg,
    profile,
    result,
    setNotice,
    pending,
    setPending,
    setStep,
    stepTitle,
    chosen,
    setChosen,
    locked,
    issue,
    prompt,
    origin,
    archive,
    designPrompt,
    current,
    copy,
    check,
  } = model;
  return (
    <section className="cutting-check" aria-labelledby="cutting-step-title">
      <h3 id="cutting-step-title" ref={stepTitle} tabIndex={-1}>
        Vérifier le dessin
      </h3>
      <label className="cutting-field">
        Code SVG reçu
        <textarea
          className="cutting-code"
          aria-label="Code SVG reçu"
          rows={6}
          maxLength={300000}
          spellCheck={false}
          value={svg}
          disabled={locked}
          onChange={(e) => {
            setSvg(e.target.value);
            setNotice('');
          }}
          placeholder={'<svg xmlns="http://www.w3.org/2000/svg" …>…</svg>'}
        />
      </label>
      {chosen && (
        <p>
          Origine du dessin · variante IA {origin?.variant}, essai {origin?.attempt}.{' '}
          <button
            disabled={locked}
            onClick={() => {
              setChosen(undefined);
              setNotice('Origine du dessin réinitialisée.');
            }}
          >
            Remplacer par un dessin indépendant
          </button>
        </p>
      )}
      {issue && (
        <p role="alert">
          {issue}{' '}
          <button disabled={locked} onClick={() => setStep(1)}>
            Modifier les réglages
          </button>
        </p>
      )}
      <button className="primary" disabled={!native || locked || !!issue || !svg.trim()} onClick={() => void check()}>
        <ActionIcon name="check" />
        {pending ? 'Contrôle en cours…' : 'Vérifier le SVG'}
      </button>
      {!native && <p className="helper">La vérification et la création utilisent l’application installée.</p>}
      {result && !current && <p role="status">Le dessin ou ses réglages ont changé. Relancez la vérification.</p>}
      {current && (
        <div className="cutting-verdict">
          <div>
            <h4>{checkHeading(current)}</h4>
            <p>
              {current.metrics.metal_components} pièce(s) de métal · {current.metrics.holes} ouverture(s)
            </p>
            {current.findings.length > 0 && (
              <>
                <ul>
                  {current.findings.map((f, i) => {
                    const human = findingMessage(f.code);
                    return (
                      <li key={i} data-finding-severity={f.severity}>
                        <strong>{human.title}</strong>
                        <p>
                          {f.evidence.source_mm_per_pixel || f.code === 'CUT_DENSITY' ? findingSummary(f) : human.next}
                        </p>
                        <details>
                          <summary>Détails</summary>
                          <p>{f.message}</p>
                          <code>{f.code}</code>
                          <small>{cuttingEvidence(f.evidence)}</small>
                        </details>
                      </li>
                    );
                  })}
                </ul>
                <button disabled={locked} onClick={() => void copy(buildRepairPrompt(prompt, current))}>
                  <ActionIcon name="copy" />
                  Copier le prompt de correction
                </button>
              </>
            )}
            <button
              className="primary"
              disabled={locked || current.geometry_status === 'rejected'}
              onClick={async () => {
                setPending(true);
                try {
                  if (await onCreate(svg, spec, designPrompt, false, brief, profile ?? undefined, archive)) onClose();
                } finally {
                  setPending(false);
                }
              }}
            >
              <ActionIcon name="create" />
              Créer le projet
            </button>
            {canRepairWithBridges(current) && (
              <>
                <button
                  disabled={locked}
                  onClick={async () => {
                    setPending(true);
                    try {
                      if (await onCreate(svg, spec, designPrompt, true, brief, profile ?? undefined, archive))
                        onClose();
                    } finally {
                      setPending(false);
                    }
                  }}
                >
                  <ActionIcon name="bridge" />
                  Corriger dans l’atelier
                </button>
                <p className="helper">Reliez les morceaux détachés avant l’export.</p>
              </>
            )}
            <details>
              <summary>Détails du contrôle</summary>
              <p className="helper">
                Contrôle des contours, îlots, espacements, ouvertures et bordure. Les cols internes utilisent une
                heuristique d’érosion. La fabrication reste à confirmer avec l’atelier.
              </p>
              <p>
                {new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 }).format(current.metrics.open_area_percent)}{' '}
                % ajouré
              </p>
            </details>
          </div>
          <img
            src={'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(current.preview_svg)}
            alt="Métal conservé après contrôle du SVG"
          />
        </div>
      )}
      <button disabled={locked} onClick={() => setStep(2)}>
        <ActionIcon name="back" />
        Revenir au prompt
      </button>

      {error && prompt && parseError(error).operation === 'check_generated_svg' && (
        <button disabled={locked} onClick={() => void copy(buildRefusalRepairPrompt(prompt, errorMessage(error)))}>
          <ActionIcon name="copy" />
          Copier le prompt de correction du fichier refusé
        </button>
      )}
    </section>
  );
}
