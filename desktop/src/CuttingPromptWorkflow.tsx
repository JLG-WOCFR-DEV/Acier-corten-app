import IssueNotice from './IssueNotice';
import { copyText } from './services/browserFiles';
import { preferencesStorage } from './services/preferencesStore';
import { ActionIcon, IconButton } from './ActionIcon';
import { useEffect, useRef, useState } from 'react';
import {
  buildCuttingPrompt,
  buildRefusalRepairPrompt,
  buildRepairPrompt,
  canRepairWithBridges,
  checkedInputKey,
  cuttingEvidence,
  cuttingSpecIssue,
  initialCuttingSpec,
  type CuttingCheck,
  type CuttingSpec,
} from './cuttingPrompt';
import { errorMessage, parseError, operationIssue } from './actionableError';
import exampleTree from '../../examples/laser-tree-brief.svg?raw';
import type { WorkshopProfile, WorkshopState } from './workshopForm';
import { loadCuttingDraft, saveCuttingDraft, clearCuttingDraft } from './cuttingDraft';
import { findingMessage } from './journeyMessages';
import './cuttingPrompt.css';

const exampleBrief =
  'Un arbre de vie avec un tronc robuste et des branches arrondies, reliés à la bordure. Les feuilles font partie du métal continu, sans îlots détachés.';
const fields: [keyof Omit<CuttingSpec, 'process' | 'material' | 'supplier'>, string][] = [
  ['width_mm', 'Largeur'],
  ['height_mm', 'Hauteur'],
  ['thickness_mm', 'Épaisseur'],
  ['bridge_mm', 'Ponts minimum'],
  ['hole_mm', 'Ouvertures minimum'],
  ['border_mm', 'Bordure continue'],
  ['tolerance_mm', 'Discrétisation des courbes'],
];

export default function CuttingPromptWorkflow({
  open,
  onClose,
  native,
  busy,
  error,
  settings,
  path,
  perform,
  onCreate,
}: {
  open: boolean;
  onClose: () => void;
  native: boolean;
  busy: boolean;
  error: string;
  settings?: Record<string, any>;
  path?: string;
  perform: (payload: Record<string, any>) => Promise<Record<string, any> | undefined>;
  onCreate: (
    svg: string,
    spec: CuttingSpec,
    prompt: string,
    repairDisconnected?: boolean,
    description?: string,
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
  const [pending, setPending] = useState(false);
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const stepTitle = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (open) stepTitle.current?.focus({ preventScroll: true });
  }, [step, open]);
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
          setStep(saved.svg.trim() ? 3 : 1);
          setResult(null);
          setNotice('Brouillon local restauré. Relancez le contrôle du SVG.');
        }
      } catch {
        setNotice(
          'Brouillon local illisible ou stockage indisponible. La saisie reste possible ; le brouillon existant est conservé.',
        );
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
  const current = result?.key === checkedInputKey(svg, spec) ? result.check : null;
  function editSpec(key: keyof CuttingSpec, value: string | number) {
    setSpec((s) => ({ ...s, [key]: value }));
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
      const response = await perform({ operation: 'check_generated_svg', svg, spec });
      if (response) setResult({ key, check: response as CuttingCheck });
    } finally {
      setPending(false);
    }
  }
  function saveDraft() {
    try {
      saveCuttingDraft(preferencesStorage, { spec, brief, svg });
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
        setSpec(response.spec);
        setBrief(response.description || 'Décrivez la prochaine modification de ce motif.');
        setSvg(response.svg);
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
        setNotice(
          'Profil enregistré chargé. Reportez ses seuils chiffrés dans les champs du brief ; les textes ne sont pas interprétés automatiquement.',
        );
      }
    } finally {
      setPending(false);
    }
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
            <div className="cutting-fields">{fields.slice(0, 3).map(dimension)}</div>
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
                Seuils du projet, sinon ponts 8 mm et ouvertures 3 mm. À confirmer avec l’atelier pour cette matière et
                cette épaisseur.
              </p>
              {path && (
                <button disabled={!native || locked} onClick={() => void loadProfile()}>
                  <ActionIcon name="import" />
                  Charger le profil atelier
                </button>
              )}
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
                <h4>
                  {current.geometry_status === 'rejected'
                    ? 'Motif à corriger'
                    : current.findings.length
                      ? 'Observations à examiner'
                      : 'Contours vérifiés'}
                </h4>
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
                            <p>{human.next}</p>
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
                      if (await onCreate(svg, spec, prompt, false, brief)) onClose();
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
                          if (await onCreate(svg, spec, prompt, true, brief)) onClose();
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
      <p className="cutting-session-note">Copier-coller manuel · aucun générateur connecté</p>
      <p role="status" aria-live="polite">
        {notice}
      </p>
    </dialog>
  );
}
