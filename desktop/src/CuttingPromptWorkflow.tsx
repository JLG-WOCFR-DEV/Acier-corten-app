import IssueNotice from './IssueNotice';
import { copyText, readLocalText } from './services/browserFiles';
import { preferencesStorage } from './services/preferencesStore';
import { ActionIcon, IconButton } from './ActionIcon';
import { useEffect, useRef, useState } from 'react';
import {
  applyWorkshopProfileToSpec,
  buildCuttingPrompt,
  checkedInputKey,
  cuttingSpecIssue,
  initialCuttingSpec,
  imageMaskBrief,
  type CuttingCheck,
  type CuttingSpec,
  type LocalDesign,
  type ImageMaskImport,
} from './cuttingPrompt';
import { errorMessage, operationIssue } from './actionableError';
import exampleTree from '../../examples/laser-tree-brief.svg?raw';
import type { WorkshopProfile, WorkshopState } from './workshopForm';
import { loadCuttingDraft, saveCuttingDraft, clearCuttingDraft } from './cuttingDraft';
import { CuttingBriefStep } from './CuttingBriefStep';
import { CuttingGenerationStep } from './CuttingGenerationStep';
import { CuttingVerificationStep } from './CuttingVerificationStep';
import './cuttingPrompt.css';
type CuttingWorkflowProps = {
  open: boolean;
  cancel?: () => Promise<unknown>;
  onClose: () => void;
  native: boolean;
  busy: boolean;
  error: string;
  settings?: Record<string, any>;
  path?: string;
  perform: (payload: Record<string, any>) => Promise<Record<string, any> | undefined>;
  onImportMask?: (mask: ImageMaskImport, source?: string) => Promise<boolean>;
  onCreate: (
    svg: string,
    spec: CuttingSpec,
    prompt: string,
    repairDisconnected?: boolean,
    description?: string,
    workshop?: WorkshopProfile,
    generation?: import('./cuttingPrompt').LocalDesign,
  ) => Promise<boolean>;
};
const exampleBrief =
  'Un arbre de vie avec un tronc robuste et des branches arrondies, reliés à la bordure. Les feuilles font partie du métal continu, sans îlots détachés.';
function useCuttingWorkflow({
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
}: CuttingWorkflowProps) {
  const dialog = useRef<HTMLDialogElement>(null),
    initialized = useRef(false);
  const [spec, setSpec] = useState(() => initialCuttingSpec()),
    [brief, setBrief] = useState(exampleBrief);
  const [svg, setSvg] = useState(''),
    [profile, setProfile] = useState<WorkshopProfile | null>(null);
  const [result, setResult] = useState<{ key: string; check: CuttingCheck } | null>(null),
    [notice, setNotice] = useState('');
  const [pastedImage, setPastedImage] = useState<Blob | null>(null);
  const [localAttachments, setLocalAttachments] = useState(false);
  const [pending, setPending] = useState(false);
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
      setPastedImage(null);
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
  return {
    native,
    path,
    spec,
    setSpec,
    brief,
    setBrief,
    profile,
    setResult,
    setNotice,
    step,
    setStep,
    stepTitle,
    target,
    locked,
    issue,
    prompt,
    current,
    editSpec,
    check,
    loadProfile,
    applyProfileThresholds,
    open,
    cancel,
    onClose,
    perform,
    onImportMask,
    svg,
    setSvg,
    pastedImage,
    setPastedImage,
    localAttachments,
    setLocalAttachments,
    pending,
    setPending,
    mode,
    setMode,
    setTarget,
    tolerance,
    setTolerance,
    setChosen,
    setGeneration,
    mask,
    trialKey,
    trial,
    copy,
    error,
    onCreate,
    result,
    chosen,
    origin,
    archive,
    designPrompt,
    dialog,
    notice,
    saveDraft,
    clearDraft,
    resumeProject,
  };
}
export type CuttingWorkflowModel = ReturnType<typeof useCuttingWorkflow>;
export default function CuttingPromptWorkflow(props: CuttingWorkflowProps) {
  const model = useCuttingWorkflow(props);
  const {
    onClose,
    native,
    error,
    path,
    onImportMask,
    dialog,
    setSpec,
    setBrief,
    setSvg,
    setResult,
    notice,
    setNotice,
    setPastedImage,
    setPending,
    step,
    setStep,
    setChosen,
    locked,
    issue,
    saveDraft,
    clearDraft,
    resumeProject,
  } = model;
  return (
    <dialog
      ref={dialog}
      className="cutting-dialog"
      aria-labelledby="cutting-title"
      data-prompt-step={step}
      onPaste={async (event) => {
        if (locked) return;
        const file = Array.from(event.clipboardData.files).find((file) => file.type.startsWith('image/'));
        const plain = event.clipboardData.getData('text/plain');
        const markup = event.clipboardData.getData('image/svg+xml') || plain;
        if (file?.type === 'image/svg+xml' || /^\s*(?:<\?xml[^>]*>\s*)?<svg[\s>]/i.test(markup)) {
          event.preventDefault();
          if ((file && file.size > 300_000) || markup.length > 300_000) {
            setNotice('Le SVG dépasse la limite de 300 000 caractères.');
            return;
          }
          setPending(true);
          try {
            setSvg(file?.type === 'image/svg+xml' ? await readLocalText(file) : markup);
            setChosen(undefined);
            setResult(null);
            setStep(3);
            setNotice('SVG collé. Vérifiez le dessin.');
          } catch {
            setNotice('Lecture du SVG impossible.');
          } finally {
            setPending(false);
          }
        } else if (file && native && onImportMask) {
          event.preventDefault();
          setPending(true);
          try {
            if (file.size > 32 * 1024 * 1024) throw Error('Image supérieure à 32 Mio.');
            let png: Blob = file;
            if (file.type !== 'image/png') {
              const image = await createImageBitmap(file);
              try {
                if (image.width * image.height > 32_000_000) throw Error('Image supérieure à 32 mégapixels.');
                const surface = document.createElement('canvas');
                surface.width = image.width;
                surface.height = image.height;
                const ctx = surface.getContext('2d');
                if (!ctx) throw Error('Conversion PNG indisponible.');
                ctx.drawImage(image, 0, 0);
                png = await new Promise<Blob>((resolve, reject) =>
                  surface.toBlob((b) => (b ? resolve(b) : reject(Error('Conversion PNG impossible.'))), 'image/png'),
                );
              } finally {
                image.close();
              }
            }
            setPastedImage(png);
            setStep(2);
            setNotice('Image collée. Importez le PNG avec ce brief.');
          } catch (e) {
            setNotice(errorMessage(e));
          } finally {
            setPending(false);
          }
        }
      }}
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
      {step === 1 && <CuttingBriefStep model={model} />}
      {step === 2 && <CuttingGenerationStep model={model} />}
      {step === 3 && <CuttingVerificationStep model={model} />}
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
