import { ActionIcon, IconButton } from './ActionIcon';
import { useEffect, useRef, useState } from 'react';
import {
  buildCuttingPrompt,
  buildRefusalRepairPrompt,
  buildRepairPrompt,
  canRepairWithBridges,
  checkedInputKey,
  cuttingEvidence,
  cuttingFindingTitle,
  cuttingSpecIssue,
  initialCuttingSpec,
  type CuttingCheck,
  type CuttingSpec,
} from './cuttingPrompt';
import { errorMessage, parseError } from './actionableError';
import exampleTree from '../../examples/laser-tree-brief.svg?raw';
import type { WorkshopProfile, WorkshopState } from './workshopForm';
import { loadCuttingDraft, saveCuttingDraft, clearCuttingDraft } from './cuttingDraft';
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
  const locked = busy || pending;
  useEffect(() => {
    if (!open) {
      dialog.current?.close();
      return;
    }
    if (!initialized.current) {
      setSpec(initialCuttingSpec(settings));
      try {
        const saved = loadCuttingDraft(localStorage);
        if (saved) {
          setSpec(saved.spec);
          setBrief(saved.brief);
          setSvg(saved.svg);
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
      await navigator.clipboard.writeText(text);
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
      saveCuttingDraft(localStorage, { spec, brief, svg });
      setNotice('Brouillon enregistré sur cet appareil. Les résultats de contrôle ne sont pas sauvegardés.');
    } catch {
      setNotice('Enregistrement local impossible. Copiez vos saisies pour les conserver.');
    }
  }
  function clearDraft() {
    try {
      clearCuttingDraft(localStorage);
      setSpec(initialCuttingSpec(settings));
      setBrief(exampleBrief);
      setSvg('');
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
  return (
    <dialog
      ref={dialog}
      className="cutting-dialog"
      aria-labelledby="cutting-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!locked) onClose();
      }}
    >
      <header>
        <div>
          <p className="eyebrow">DU MOTIF AU FICHIER DE DÉCOUPE</p>
          <h2 id="cutting-title">Créer un motif avec ChatGPT</h2>
          <p>Décrivez votre idée, copiez le prompt, puis vérifiez le SVG obtenu ici.</p>
        </div>
        <IconButton label="Fermer" icon="close" disabled={locked} onClick={onClose} />
      </header>
      <div className="cutting-draft-actions">
        <button disabled={locked} onClick={saveDraft}>
          <ActionIcon name="save" />
          Enregistrer le brouillon local
        </button>
        <button disabled={locked} onClick={clearDraft}>
          <ActionIcon name="remove" />
          Effacer le brouillon local
        </button>
        {path && (
          <button disabled={!native || locked} onClick={() => void resumeProject()}>
            <ActionIcon name="import" />
            Reprendre le SVG du projet courant
          </button>
        )}
        <p className="helper">Enregistrez vos saisies avant de fermer pour les retrouver après un redémarrage.</p>
      </div>
      <div className="cutting-layout">
        <section aria-labelledby="cutting-brief-title">
          <h3 id="cutting-brief-title">1. Définir le motif</h3>
          <fieldset disabled={locked}>
            <label className="cutting-field">
              Votre motif
              <textarea
                rows={4}
                maxLength={2000}
                value={brief}
                onChange={(e) => {
                  setBrief(e.target.value);
                  setNotice('');
                }}
              />
            </label>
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
              {fields.map(([key, label]) => (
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
              ))}
            </div>
          </fieldset>
          <p className="helper">
            Seuils de départ : ceux du projet ouvert, sinon ponts 8 mm et ouvertures 3 mm. À confirmer pour votre
            atelier laser, matière et épaisseur.
          </p>
          {path && (
            <button disabled={!native || locked} onClick={() => void loadProfile()}>
              <ActionIcon name="import" />
              Charger le profil atelier enregistré
            </button>
          )}
          {profile && (
            <p className="helper">
              Profil : {profile.name || 'atelier non renseigné'} · révision {profile.revision}. Ses déclarations
              figurent dans le prompt.
            </p>
          )}
        </section>
        <section aria-labelledby="cutting-prompt-title">
          <h3 id="cutting-prompt-title">2. Copier dans ChatGPT</h3>
          {issue ? (
            <p role="alert">{issue}</p>
          ) : (
            <>
              <textarea className="cutting-code" aria-label="Prompt pour ChatGPT" readOnly rows={14} value={prompt} />
              <button className="primary" disabled={locked} onClick={() => void copy(prompt)}>
                <ActionIcon name="copy" />
                Copier le prompt
              </button>
            </>
          )}
          <p className="helper">
            Demandez du code SVG. Le noir représente le métal conservé ; toutes les branches et feuilles doivent rester
            reliées à la pièce.
          </p>
        </section>
      </div>
      <section className="cutting-check" aria-labelledby="cutting-check-title">
        <h3 id="cutting-check-title">3. Vérifier le SVG de ChatGPT</h3>
        <button
          disabled={locked}
          onClick={() => {
            setSpec({ ...initialCuttingSpec(), width_mm: 200, height_mm: 300 });
            setBrief(exampleBrief);
            setSvg(exampleTree);
            setResult(null);
            setNotice(
              'Exemple d’arbre 200 × 300 mm chargé. Vérifiez-le avec les seuils du brief avant de créer un projet.',
            );
          }}
        >
          Essayer le SVG d’arbre de démonstration
        </button>
        <label className="cutting-field">
          Code SVG reçu
          <textarea
            className="cutting-code"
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
        <button disabled={!native || locked || !!issue || !svg.trim()} onClick={() => void check()}>
          <ActionIcon name="check" />
          {pending ? 'Contrôle en cours…' : 'Vérifier le SVG'}
        </button>
        {!native && (
          <p className="helper">
            Le prompt est disponible dans cet aperçu. Le contrôle du SVG et la création du projet utilisent
            l’application installée.
          </p>
        )}
        {result && !current && <p role="status">Le SVG ou ses dimensions ont changé : relancez la vérification.</p>}
        {current && (
          <div className="cutting-verdict">
            <div>
              <h4>
                {current.geometry_status === 'rejected'
                  ? 'Motif à corriger'
                  : current.findings.length
                    ? 'Observations à examiner'
                    : 'Contrôles géométriques passés'}
              </h4>
              <p>
                {current.metrics.metal_components} pièce(s) de métal · {current.metrics.holes} évidement(s) ·{' '}
                {new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 }).format(current.metrics.open_area_percent)}{' '}
                % ajouré
              </p>
              <p className="helper">
                Contrôle local des contours, îlots, espacements, ouvertures et bordure. Les cols internes sont examinés
                par une heuristique d’érosion. La revue de fabrication reste à confirmer avec l’atelier.
              </p>
              {current.findings.length > 0 && (
                <>
                  <ul>
                    {current.findings.map((f, i) => (
                      <li key={i}>
                        <strong>{cuttingFindingTitle(f.code)}</strong> — {f.message}
                        <small>{cuttingEvidence(f.evidence)}</small>
                      </li>
                    ))}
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
                Créer le projet et ouvrir l’analyse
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
                    Ouvrir dans l’atelier pour ajouter des ponts
                  </button>
                  <p className="helper">
                    Le motif reste refusé pour l’export DXF tant que les morceaux détachés ne sont pas reliés. Le SVG
                    original est conservé.
                  </p>
                </>
              )}
            </div>
            <img
              src={'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(current.preview_svg)}
              alt="Métal conservé après lecture et contrôle du SVG"
            />
          </div>
        )}
      </section>
      {error && <p role="alert">{errorMessage(error)}</p>}
      {error && prompt && parseError(error).operation === 'check_generated_svg' && (
        <button disabled={locked} onClick={() => void copy(buildRefusalRepairPrompt(prompt, errorMessage(error)))}>
          <ActionIcon name="copy" />
          Copier le prompt pour corriger le SVG refusé
        </button>
      )}
      <p role="status" aria-live="polite">
        {notice}
      </p>
    </dialog>
  );
}
