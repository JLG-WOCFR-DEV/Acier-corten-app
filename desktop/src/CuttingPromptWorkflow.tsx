import { clipboardPngPath } from './services/desktopService';
import IdeaStep from './cutting/IdeaStep';
import PromptStep from './cutting/PromptStep';
import CheckStep from './cutting/CheckStep';
import type { GenerationTrial } from './cutting/steps';
import IssueNotice from './IssueNotice';
import { copyText } from './services/browserFiles';
import { preferencesStorage } from './services/preferencesStore';
import { ActionIcon, IconButton } from './ActionIcon';
import { useEffect, useRef, useState } from 'react';
import {
  applyWorkshopProfileToSpec,
  arbitrationMatches,
  briefContradictions,
  buildCuttingPrompt,
  checkedInputKey,
  compatibleOpenAreaBand,
  cuttingSpecIssue,
  initialCuttingSpec,
  imageMaskBrief,
  type BriefArbitration,
  type CompositionIntent,
  type CuttingCheck,
  type CuttingSpec,
  type LocalDesign,
  type ImageMaskImport,
} from './cuttingPrompt';
import { errorMessage, operationIssue } from './actionableError';
import exampleTree from '../../examples/laser-tree-brief.svg?raw';
import type { WorkshopProfile, WorkshopState } from './workshopForm';
import { loadCuttingDraft, saveCuttingDraft, clearCuttingDraft } from './cuttingDraft';
import './cuttingPrompt.css';

const exampleBrief =
  'Un arbre de vie avec un tronc robuste et des branches arrondies, reliés à la bordure. Les feuilles font partie du métal continu, sans îlots détachés.';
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
    arbitration?: BriefArbitration,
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
  const [arbitration, setArbitration] = useState<BriefArbitration | undefined>(undefined);
  const [composition, setComposition] = useState<CompositionIntent>({});
  const [chosen, setChosen] = useState<LocalDesign>();
  const [generation, setGeneration] = useState<GenerationTrial | null>(null);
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
          if (typeof saved.target === 'number') setTarget(saved.target);
          if (typeof saved.tolerance === 'number') setTolerance(saved.tolerance);
          setArbitration(saved.arbitration);
          setComposition(saved.composition ?? {});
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
  const prompt = issue ? '' : buildCuttingPrompt(brief, spec, profile, composition);
  const mask = imageMaskBrief(brief, spec, target, tolerance, profile, composition);
  const contradictions = briefContradictions(spec, target, tolerance, profile);
  const compatibleBand = compatibleOpenAreaBand(spec, target, tolerance, profile);
  const activeArbitration =
    arbitration && arbitrationMatches(arbitration, spec, target, tolerance, profile) ? arbitration : undefined;
  const arbitrationStale = Boolean(arbitration && !activeArbitration);
  const trialKey = JSON.stringify([prompt, spec, target, tolerance, profile, mode]);
  const trial = generation?.key === trialKey ? generation : null;
  const origin = chosen?.candidates[chosen.selected];
  const archive = chosen && origin ? { ...chosen, edited: origin.raw !== svg } : undefined;
  const designPrompt = origin
    ? prompt + '\nGénération locale · ' + origin.model + '. Variante ' + origin.variant + ', essai ' + origin.attempt
    : prompt;
  const current = result?.key === checkedInputKey(svg, spec) ? result.check : null;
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
    if (!onImportMask || locked || !mask.layout || issue) return;
    setPending(true);
    try {
      const options = {
        spec: { ...spec, border_mm: mask.layout.border },
        ...(localAttachments ? { local_attachments: true } : {}),
        prompt: mask.prompt,
        description: brief,
        target,
        tolerance,
        ...(profile ? { workshop: profile } : {}),
        ...(activeArbitration ? { arbitration: activeArbitration } : {}),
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
      saveCuttingDraft(preferencesStorage, {
        spec,
        brief,
        svg,
        generation: archive,
        target,
        tolerance,
        arbitration: activeArbitration,
        composition,
      });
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
      setArbitration(undefined);
      setComposition({});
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
        setArbitration(response.arbitration as BriefArbitration | undefined);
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
  async function generate() {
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
  }
  function choose(index: number) {
    const row = trial?.candidates[index];
    if (!trial || !row?.check) return;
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
    setResult({ key: checkedInputKey(row.raw, spec), check: row.check });
    setStep(3);
  }
  async function create(repair: boolean) {
    setPending(true);
    try {
      if (await onCreate(svg, spec, designPrompt, repair, brief, profile ?? undefined, archive, activeArbitration))
        onClose();
    } finally {
      setPending(false);
    }
  }
  const stepProps = { stepTitle, locked, native, issue, setStep };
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
          <p className="helper">Le cadre et les réserves du gabarit seront imposés à l’import.</p>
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
        <IdeaStep
          key={String(open)}
          {...stepProps}
          brief={brief}
          setBrief={(v) => {
            setBrief(v);
            setNotice('');
          }}
          composition={composition}
          setComposition={setComposition}
          spec={spec}
          setSpec={(v) => {
            setSpec(v);
            setResult(null);
            setNotice('');
          }}
          hasProject={!!path}
          profile={profile}
          loadProfile={loadProfile}
          applyProfileThresholds={applyProfileThresholds}
        />
      )}
      {step === 2 && (
        <PromptStep
          {...stepProps}
          prompt={prompt}
          copy={copy}
          target={target}
          tolerance={tolerance}
          setTarget={setTarget}
          setTolerance={setTolerance}
          mask={mask}
          contradictions={contradictions}
          compatibleBand={compatibleBand}
          profile={profile}
          activeArbitration={activeArbitration}
          arbitrationStale={arbitrationStale}
          onArbitrate={setArbitration}
          spec={spec}
          canImport={!!onImportMask}
          importMask={importMask}
          localAttachments={localAttachments}
          setLocalAttachments={setLocalAttachments}
          mode={mode}
          setMode={setMode}
          generate={generate}
          pending={pending}
          cancel={cancel && (() => cancel().catch((e) => setNotice(errorMessage(e))))}
          trial={trial}
          choose={choose}
        />
      )}
      {step === 3 && (
        <CheckStep
          {...stepProps}
          svg={svg}
          setSvg={(v) => {
            setSvg(v);
            setNotice('');
          }}
          origin={origin}
          clearOrigin={() => {
            setChosen(undefined);
            setNotice('Origine du dessin réinitialisée.');
          }}
          check={check}
          pending={pending}
          stale={!!result}
          current={current}
          copy={copy}
          prompt={prompt}
          create={create}
          error={error}
        />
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
