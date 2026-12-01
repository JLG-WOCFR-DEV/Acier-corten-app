import { clipboardPngPath } from './services/desktopService';
import ProtectedZoneDrawing from './ProtectedZoneDrawing';
import IssueNotice from './IssueNotice';
import PanelFormatSelect from './workbench/PanelFormatSelect';
import { copyText } from './services/browserFiles';
import { preferencesStorage } from './services/preferencesStore';
import { ActionIcon, IconButton } from './ActionIcon';
import { useEffect, useRef, useState } from 'react';
import {
  applyWorkshopProfileToSpec,
  buildCuttingPrompt,
  buildRefusalRepairPrompt,
  buildRepairPrompt,
  canRepairWithBridges,
  checkHeading,
  checkedInputKey,
  cuttingEvidence,
  cuttingSpecIssue,
  initialCuttingSpec,
  imageMaskBrief,
  type CuttingCheck,
  type CuttingSpec,
  type LocalDesign,
  type ImageMaskImport,
} from './cuttingPrompt';
import { errorMessage, parseError, operationIssue } from './actionableError';
import exampleTree from '../../examples/laser-tree-brief.svg?raw';
import type { WorkshopProfile, WorkshopState } from './workshopForm';
import { loadCuttingDraft, saveCuttingDraft, clearCuttingDraft } from './cuttingDraft';
import { findingMessage, findingSummary } from './journeyMessages';
import './cuttingPrompt.css';

function measuredNeck(check: CuttingCheck) {
  const widths = check.findings.flatMap((f) =>
    typeof f.evidence.measured_width_mm === 'number' ? [f.evidence.measured_width_mm] : [],
  );
  return widths.length ? `Col signalé le plus fin ${Math.min(...widths).toFixed(2)} mm` : 'Col minimal indéterminé';
}

const exampleBrief =
  'Un arbre de vie avec un tronc robuste et des branches arrondies, reliés à la bordure. Les feuilles font partie du métal continu, sans îlots détachés.';
const fields: [keyof Omit<CuttingSpec, 'process' | 'material' | 'supplier' | 'protected_zones'>, string][] = [
  ['width_mm', 'Largeur'],
  ['height_mm', 'Hauteur'],
  ['thickness_mm', 'Épaisseur'],
  ['bridge_mm', 'Largeur minimale des attaches'],
  ['hole_mm', 'Ouvertures minimum'],
  ['border_mm', 'Bordure continue'],
  ['tolerance_mm', 'Discrétisation des courbes'],
];

export default function CuttingPromptWorkflow({
  open,
  cancel,
  onClose,
  native,
  busy,
  error,
  settings,
  path,
  perform,
  onCreate,
  onImportMask,
}: {
  open: boolean;
  cancel?: () => Promise<unknown>;
  onClose: () => void;
  native: boolean;
  busy: boolean;
  error: string;
  settings?: Record<string, any>;
  path?: string;
  perform: (payload: Record<string, any>) => Promise<Record<string, any> | undefined>;
  onImportMask?: (mask: ImageMaskImport, path?: string) => Promise<boolean>;
  onCreate: (
    svg: string,
    spec: CuttingSpec,
    prompt: string,
    repairDisconnected?: boolean,
    description?: string,
    workshop?: WorkshopProfile,
    generation?: import('./cuttingPrompt').LocalDesign,
  ) => Promise<boolean>;
}) {
  const dialog = useRef<HTMLDialogElement>(null),
    initialized = useRef(false);
  const [spec, setSpec] = useState(() => initialCuttingSpec()),
    [brief, setBrief] = useState(exampleBrief);
  const [svg, setSvg] = useState(''),
    [profile, setProfile] = useState<WorkshopProfile | null>(null);
  const [result, setResult] = useState<{ key: string; check: CuttingCheck } | null>(null),
    [notice, setNotice] = useState('');
  const [localAttachments, setLocalAttachments] = useState(false);
  const [pending, setPending] = useState(false);
  const [pastedImage, setPastedImage] = useState<File | null>(null);
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const stepTitle = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (open) stepTitle.current?.focus({ preventScroll: true });
  }, [step, open]);
  const [mode, setMode] = useState<'parametric' | 'svg'>('parametric');
  const [target, setTarget] = useState(30),
    [tolerance, setTolerance] = useState(5);
  const [chosen, setChosen] = useState<LocalDesign>();
  const [generation, setGeneration] = useState<{
    key: string;
    candidates: {
      variant: number;
      attempt: number;
      model: string;
      raw: string;
      model_output?: string;
      seconds: number;
      reason: string;
      check: CuttingCheck | null;
    }[];
    failure: string | null;
  } | null>(null);
  const locked = busy || pending;
  useEffect(() => {
    if (!open) {
      dialog.current?.close();
      setPastedImage(null);
      return;
    }
    if (!initialized.current) {
      setSpec(initialCuttingSpec(settings));
      try {
        const saved = loadCuttingDraft(preferencesStorage);
        if (saved) {
          setSpec(saved.spec);
          setBrief(saved.brief);
          setSvg(saved.svg);
          setChosen(saved.generation);
          setStep(saved.svg.trim() ? 3 : 1);
          setResult(null);
          setNotice('Brouillon local restauré. Relancez le contrôle du SVG.');
        }
      } catch {
        setNotice('Brouillon illisible ou stockage indisponible. Vous pouvez saisir un nouveau motif.');
      }
      initialized.current = true;
    }
    const previous = document.activeElement as HTMLElement | null;
    dialog.current?.showModal();
    stepTitle.current?.focus({ preventScroll: true });
    return () => {
      dialog.current?.close();
      previous?.focus();
    };
  }, [open]);
  const issue = cuttingSpecIssue(spec) || (!brief.trim() ? 'Décrivez le motif souhaité.' : '');
  const prompt = issue ? '' : buildCuttingPrompt(brief, spec, profile);
  const mask = imageMaskBrief(brief, spec, target, tolerance, profile);
  const trialKey = JSON.stringify([prompt, spec, target, tolerance, profile, mode]);
  const trial = generation?.key === trialKey ? generation : null;
  const origin = chosen?.candidates[chosen.selected];
  const archive = chosen && origin ? { ...chosen, edited: origin.raw !== svg } : undefined;
  const designPrompt = origin
    ? prompt + '\nGénération locale · ' + origin.model + '. Variante ' + origin.variant + ', essai ' + origin.attempt
    : prompt;
  const current = result?.key === checkedInputKey(svg, spec) ? result.check : null;
  function editSpec(key: keyof CuttingSpec, value: string | number) {
    setSpec((s) => ({
      ...s,
      ...(['material', 'supplier', 'width_mm', 'height_mm', 'thickness_mm', 'process'].includes(key)
        ? { stock_reference: undefined }
        : {}),
      [key]: value,
    }));
    setResult(null);
    setNotice('');
  }
  function paste(event: React.ClipboardEvent) {
    if (locked) return;
    const files = Array.from(event.clipboardData.files);
    const png = files.find((file) => file.type === 'image/png');
    if (png) {
      event.preventDefault();
      if (!native || png.size > 8 * 1024 * 1024) {
        setNotice(native ? 'Image trop grande (8 Mio maximum).' : 'L’import PNG nécessite l’application installée.');
        return;
      }
      setPastedImage(png);
      setStep(2);
      setNotice('');
      return;
    }
    const value =
      event.clipboardData.getData('text/plain').trim() || event.clipboardData.getData('image/svg+xml').trim();
    if (!/^(?:<\?xml[^>]*>\s*)?<svg[\s>]/i.test(value)) return;
    event.preventDefault();
    if (value.length > 300000) {
      setNotice('SVG trop long (300 000 caractères maximum).');
      return;
    }
    setSvg(value);
    setChosen(undefined);
    setPastedImage(null);
    setResult(null);
    setStep(3);
    setNotice('');
  }
  async function importMask(file?: File) {
    if (!onImportMask || locked || mask.issue || issue) return;
    setPending(true);
    try {
      const options = {
        spec,
        ...(localAttachments ? { local_attachments: true } : {}),
        prompt: mask.prompt,
        description: brief,
        target,
        tolerance,
        ...(profile ? { workshop: profile } : {}),
      };
      const created = file ? await onImportMask(options, await clipboardPngPath(file)) : await onImportMask(options);
      if (created) {
        setPastedImage(null);
        onClose();
      }
    } catch (e) {
      setNotice(errorMessage(e));
    } finally {
      setPending(false);
    }
  }
  async function copy(text: string) {
    try {
      await copyText(text);
      setNotice('Prompt copié. Collez-le dans ChatGPT.');
    } catch {
      setNotice('Copie indisponible : sélectionnez le texte du prompt et copiez-le manuellement.');
    }
  }
  async function check() {
    setPending(true);
    setResult(null);
    setNotice('');
    const key = checkedInputKey(svg, spec);
    try {
      const response = await perform({
        operation: 'check_generated_svg',
        svg,
        spec,
        ...(profile ? { workshop: profile } : {}),
      });
      if (response) setResult({ key, check: response as CuttingCheck });
    } finally {
      setPending(false);
    }
  }
  function saveDraft() {
    try {
      saveCuttingDraft(preferencesStorage, { spec, brief, svg, generation: archive });
      setNotice('Brouillon enregistré.');
    } catch {
      setNotice('Enregistrement local impossible. Copiez vos saisies pour les conserver.');
    }
  }
  function clearDraft() {
    try {
      clearCuttingDraft(preferencesStorage);
      setSpec(initialCuttingSpec(settings));
      setBrief(exampleBrief);
      setSvg('');
      setChosen(undefined);
      setStep(1);
      setProfile(null);
      setResult(null);
      setNotice('Brouillon effacé.');
    } catch {
      setNotice('Effacement impossible : stockage local indisponible.');
    }
  }
  async function resumeProject() {
    setPending(true);
    try {
      const response = await perform({ operation: 'resume_cutting_workflow', path });
      if (response) {
        setSpec(structuredClone(response.spec) as CuttingSpec);
        setBrief(response.description || 'Décrivez la prochaine modification de ce motif.');
        setSvg(response.svg);
        setChosen(response.generation as LocalDesign | undefined);
        setStep(3);
        setProfile(null);
        setResult(null);
        setNotice(
          'SVG de la révision ' +
            response.revision +
            ' repris avec les réglages courants. Relancez le contrôle avant de créer un nouveau projet.',
        );
      }
    } finally {
      setPending(false);
    }
  }
  async function loadProfile() {
    setPending(true);
    try {
      const response = await perform({ operation: 'load_workshop_profile', path });
      if (response) {
        setProfile((response as WorkshopState).profile);
        setResult(null);
        setNotice('Profil atelier chargé. Cliquez sur « Appliquer les seuils du profil » pour préremplir le brief.');
      }
    } finally {
      setPending(false);
    }
  }
  function applyProfileThresholds() {
    if (!profile) return;
    const { spec: next, applied } = applyWorkshopProfileToSpec(spec, profile);
    setSpec(next);
    setResult(null);
    setNotice(
      applied.length
        ? `Seuils du profil appliqués au brief : ${applied.join(', ')}.`
        : 'Aucun seuil chiffré ou procédé exploitable dans ce profil.',
    );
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
    <dialog
      onPaste={paste}
      ref={dialog}
      className="cutting-dialog"
      aria-labelledby="cutting-title"
      data-prompt-step={step}
      onCancel={(e) => {
        e.preventDefault();
        if (!locked) onClose();
      }}
    >
      <header>
        <div>
          <h2 id="cutting-title">Décrire un motif</h2>
          <p>Copiez le prompt dans ChatGPT, puis collez le dessin ici.</p>
        </div>
        <IconButton label="Fermer" icon="close" disabled={locked} onClick={onClose} />
      </header>
      <p className="helper">Ctrl+V colle un SVG ou un masque PNG dans cet assistant.</p>
      {pastedImage && (
        <div>
          <p>Masque PNG collé · {Math.ceil(pastedImage.size / 1024)} Kio</p>
          {(issue || mask.issue) && <p role="alert">{issue || mask.issue}</p>}
          <button disabled={locked || !!issue || !!mask.issue} onClick={() => void importMask(pastedImage)}>
            Créer avec le PNG collé
          </button>
          <button disabled={locked} onClick={() => setPastedImage(null)}>
            Retirer le PNG collé
          </button>
        </div>
      )}
      <nav className="cutting-steps" aria-label="Étapes de création du motif">
        {(
          [
            ['Idée', 1],
            ['Prompt', 2],
            ['Dessin', 3],
          ] as const
        ).map(([label, id]) => (
          <button
            key={id}
            aria-current={step === id ? 'step' : undefined}
            disabled={locked || (id === 2 && !!issue)}
            onClick={() => setStep(id)}
          >
            {id}. {label}
          </button>
        ))}
      </nav>
      {step === 1 && (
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
                  setNotice('');
                }}
              />
            </label>
            <PanelFormatSelect
              className="cutting-field"
              widthMm={spec.width_mm}
              heightMm={spec.height_mm}
              onChange={([width, height]) => {
                setSpec((current) => ({ ...current, width_mm: width, height_mm: height, stock_reference: undefined }));
                setResult(null);
                setNotice('');
              }}
            />
            <div className="cutting-fields">{fields.slice(0, 3).map(dimension)}</div>
            <details>
              <summary>Zones à conserver en métal plein</summary>
              <ProtectedZoneDrawing
                key={JSON.stringify([spec.width_mm, spec.height_mm, open])}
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
                  setResult(null);
                  setNotice('');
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
                          setResult(null);
                        }}
                      />
                    </label>
                  ))}
                  <button
                    onClick={() => {
                      setSpec({ ...spec, protected_zones: spec.protected_zones?.filter((_, n) => n !== i) });
                      setResult(null);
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
                  setResult(null);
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
                La largeur des attaches concerne les liaisons de métal. Les pointes libres peuvent s’effiler. Confirmez
                les seuils avec l’atelier pour la matière et l’épaisseur choisies.
              </p>
              {path && (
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
                            row.process === 'laser_fibre'
                              ? 'laser'
                              : row.process === 'plasma'
                                ? 'plasma'
                                : 'to_confirm',
                          supplier: profile.name,
                        });
                        setResult(null);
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
      )}
      {step === 2 && (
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
              <input
                type="number"
                min="1"
                max="99"
                value={target}
                onChange={(e) => setTarget(e.target.valueAsNumber)}
              />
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
          <details className="cutting-prompt-code">
            <summary>Créer un masque PNG avec ChatGPT Image</summary>
            <p className="helper">
              {native
                ? 'Importez le PNG aux dimensions du brief, puis analysez le motif.'
                : 'La copie du prompt fonctionne ici. L’import du masque et son analyse sont disponibles dans l’application installée.'}{' '}
              Si le générateur ajoute une marge blanche, recadrez le PNG au contour extérieur du cadre noir avant
              l’import.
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
                    Ajouter le cadre et renforcer les attaches localement. Les détails trop fins pour la résolution de
                    la photo sont conservés pour vérification.
                  </label>
                )}
                {native && onImportMask && (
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
                            candidates: trial.candidates.map(
                              ({ variant, attempt, model, raw, model_output, seconds }) => ({
                                variant,
                                attempt,
                                model,
                                raw,
                                model_output,
                                seconds,
                              }),
                            ),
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
      )}
      {step === 3 && (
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
          <button
            className="primary"
            disabled={!native || locked || !!issue || !svg.trim()}
            onClick={() => void check()}
          >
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
                              {f.evidence.source_mm_per_pixel || f.code === 'CUT_DENSITY'
                                ? findingSummary(f)
                                : human.next}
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
                      if (await onCreate(svg, spec, designPrompt, false, brief, profile ?? undefined, archive))
                        onClose();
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
                    {new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 }).format(
                      current.metrics.open_area_percent,
                    )}{' '}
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
      )}
      {error && <IssueNotice alert issue={operationIssue(error)} />}
      <details className="cutting-draft-actions">
        <summary>Brouillon et exemples</summary>
        <div>
          <button disabled={locked} onClick={saveDraft}>
            <ActionIcon name="save" />
            Enregistrer le brouillon
          </button>
          <button disabled={locked} onClick={clearDraft}>
            <ActionIcon name="remove" />
            Effacer le brouillon
          </button>
          {path && (
            <button disabled={!native || locked} onClick={() => void resumeProject()}>
              <ActionIcon name="import" />
              Reprendre le dessin du projet
            </button>
          )}
          <button
            disabled={locked}
            onClick={() => {
              setSpec({ ...initialCuttingSpec(), width_mm: 200, height_mm: 300 });
              setBrief(exampleBrief);
              setSvg(exampleTree);
              setChosen(undefined);
              setResult(null);
              setStep(3);
              setNotice('Exemple 200 × 300 mm chargé. Vérifiez le dessin.');
            }}
          >
            Essayer l’arbre de démonstration
          </button>
        </div>
        <p className="helper">
          La saisie reste dans cette fenêtre. Enregistrez le brouillon pour le retrouver après redémarrage ; ses
          contrôles seront à refaire.
        </p>
      </details>
      <p className="cutting-session-note">Copier-coller ou IA locale</p>
      <p role="status" aria-live="polite">
        {notice}
      </p>
    </dialog>
  );
}
