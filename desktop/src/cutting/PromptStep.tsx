import { useState } from 'react';
import type { StepProps, GenerationTrial } from './steps';
import {
  buildArbitration,
  checkHeading,
  type BriefArbitration,
  type BriefContradiction,
  type CuttingCheck,
  type CuttingSpec,
  type imageMaskBrief,
} from '../cuttingPrompt';
import type { WorkshopProfile } from '../workshopForm';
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
  compatibleBand?: {
    minMetalPercent: number;
    maxMetalPercent: number;
    maxOpenPercent: number;
    ruleStatus: 'provisional' | 'confirmed';
  } | null;
  profile?: WorkshopProfile | null;
  activeArbitration?: BriefArbitration;
  arbitrationStale?: boolean;
  onArbitrate?: (decision: BriefArbitration | undefined) => void;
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
  compatibleBand = null,
  profile = null,
  activeArbitration,
  arbitrationStale = false,
  onArbitrate,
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
  const [arbAuthor, setArbAuthor] = useState(activeArbitration?.author ?? '');
  const [arbReason, setArbReason] = useState(activeArbitration?.reason ?? '');
  const [arbError, setArbError] = useState('');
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
        <p className="helper">
          Métal de face ({Number.isFinite(target) ? target : '—'} % ± {Number.isFinite(tolerance) ? tolerance : '—'}{' '}
          pts) et ajour (
          {Number.isFinite(target) && Number.isFinite(tolerance)
            ? `${Math.max(0, 100 - target - tolerance)}–${Math.min(100, 100 - target + tolerance)} %`
            : '—'}
          ) sont complémentaires sur le panneau ; la part masquée d’une cible dépend de la scène.
        </p>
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
      {compatibleBand && (
        <div className="proportion-notice" role="status">
          <strong>Plage partiellement au-delà du repère d’ajour</strong>
          <p>
            Plage compatible avec le repère ({compatibleBand.maxOpenPercent} % d’ajour max,{' '}
            {compatibleBand.ruleStatus === 'confirmed' ? 'confirmé' : 'provisoire'}) : {compatibleBand.minMetalPercent}–
            {compatibleBand.maxMetalPercent} % de métal. Chaque variante sera contrôlée individuellement.
          </p>
        </div>
      )}
      {arbitrationStale && (
        <div className="proportion-notice" role="status">
          <strong>Arbitrage précédent rouvert</strong>
          <p>
            La cible, la tolérance, la règle d’ajour, le profil atelier ou le format a changé : confirmez de nouveau
            votre décision si un conflit subsiste.
          </p>
        </div>
      )}
      {activeArbitration && (
        <div className="proportion-notice" role="status">
          <strong>
            {activeArbitration.choice === 'explore_study'
              ? 'Arbitrage enregistré · Étude (dérogation d’ajour recherchée)'
              : 'Arbitrage enregistré · Cible ajustée'}
          </strong>
          <p>
            Par {activeArbitration.author} ({activeArbitration.decided_utc.slice(0, 10)}) ·{' '}
            {activeArbitration.before.target_percent} % → {activeArbitration.after.target_percent} % ±{' '}
            {activeArbitration.after.tolerance_points} pts (règle {activeArbitration.rule_reference.max_open_percent}{' '}
            {activeArbitration.unit},{' '}
            {activeArbitration.rule_reference.status === 'confirmed' ? 'confirmée' : 'provisoire'}). Motif :{' '}
            {activeArbitration.reason}
          </p>
          {activeArbitration.choice === 'explore_study' && (
            <p className="helper">
              Les blocages de fabrication et la revue atelier restent actifs ; la demande d’avis indiquera cette
              dérogation.
            </p>
          )}
          {onArbitrate && (
            <button type="button" disabled={locked} onClick={() => onArbitrate(undefined)}>
              Modifier l’arbitrage
            </button>
          )}
        </div>
      )}
      {contradictions.map((item) => (
        <div key={item.code} className="proportion-notice" role="status">
          <strong>{item.title}</strong>
          <p>{item.detail}</p>
          {onArbitrate && !activeArbitration && (
            <div className="cutting-arbitration">
              <label>
                Auteur du brief{' '}
                <input
                  type="text"
                  maxLength={120}
                  placeholder="Nom de l’auteur"
                  value={arbAuthor}
                  disabled={locked}
                  onChange={(e) => {
                    setArbAuthor(e.target.value);
                    setArbError('');
                  }}
                />
              </label>
              <label>
                Motif de l’arbitrage{' '}
                <input
                  type="text"
                  maxLength={1000}
                  placeholder="Ex. conserver l’intention d’ajour pour étude"
                  value={arbReason}
                  disabled={locked}
                  onChange={(e) => {
                    setArbReason(e.target.value);
                    setArbError('');
                  }}
                />
              </label>
              {arbError && <p role="alert">{arbError}</p>}
              <div className="form-pair">
                <button
                  type="button"
                  disabled={locked}
                  onClick={() => {
                    try {
                      const decision = buildArbitration({
                        choice: 'adjust_target',
                        author: arbAuthor,
                        reason:
                          arbReason.trim() ||
                          `Cible ajustée à ${item.recommendedTargetPercent} % ± ${tolerance} pts pour respecter ${item.maxOpenPercent} % d’ajour max.`,
                        contradiction: item,
                        spec,
                        target,
                        tolerance,
                        profile,
                      });
                      setTarget(item.recommendedTargetPercent);
                      onArbitrate(decision);
                      setArbError('');
                    } catch (e) {
                      setArbError(e instanceof Error ? e.message : String(e));
                    }
                  }}
                >
                  Ajuster la cible ({item.recommendedTargetPercent} % ± {tolerance} pts)
                </button>
                <button
                  type="button"
                  disabled={locked}
                  onClick={() => {
                    try {
                      const decision = buildArbitration({
                        choice: 'explore_study',
                        author: arbAuthor,
                        reason: arbReason,
                        contradiction: item,
                        spec,
                        target,
                        tolerance,
                        profile,
                      });
                      onArbitrate(decision);
                      setArbError('');
                    } catch (e) {
                      setArbError(e instanceof Error ? e.message : String(e));
                    }
                  }}
                >
                  Explorer malgré l’écart (Étude)
                </button>
                <button
                  type="button"
                  disabled={locked}
                  onClick={() => {
                    setArbError('');
                    setStep(1);
                  }}
                >
                  Revenir au brief
                </button>
              </div>
            </div>
          )}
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
