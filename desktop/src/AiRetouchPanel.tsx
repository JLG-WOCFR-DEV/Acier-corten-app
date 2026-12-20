import { useState } from 'react';
import { openDialog } from './services/desktopService';
import { number } from './workbench/display';
import type { Data } from './workbench/types';

type Rect = [number, number, number, number];
type Props = {
  path: string;
  panel: number;
  widthMm: number;
  heightMm: number;
  native: boolean;
  busy: boolean;
  usable: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
  /** Protected zones shared with the other tools of this panel. */
  preserved: Rect[];
  onPreservedChange: (zones: Rect[]) => void;
  onSelectProposal: (proposal: Data) => void;
  onKeepOriginal: () => void;
};

const clampRect = (rect: Rect, widthMm: number, heightMm: number): Rect => {
  const w = Math.min(Math.max(1, rect[2]), widthMm);
  const h = Math.min(Math.max(1, rect[3]), heightMm);
  const x = Math.min(Math.max(0, rect[0]), Math.max(0, widthMm - w));
  const y = Math.min(Math.max(0, rect[1]), Math.max(0, heightMm - h));
  return [x, y, w, h];
};

/** Reinsert exact original contours outside an AI retouch zone before cutting checks (P1.5). */
export default function AiRetouchPanel({
  path,
  panel,
  widthMm,
  heightMm,
  native,
  busy,
  usable,
  perform,
  preserved,
  onPreservedChange,
  onSelectProposal,
  onKeepOriginal,
}: Props) {
  const [imagePath, setImagePath] = useState('');
  const [provider, setProvider] = useState<'chatgpt_image' | 'comfyui' | 'manual'>('chatgpt_image');
  const [prompt, setPrompt] = useState('');
  const [zone, setZone] = useState<Rect>(() =>
    clampRect([Math.round(widthMm * 0.2), Math.round(heightMm * 0.2), 120, 120], widthMm, heightMm),
  );
  const [enforceNominalMetal, setEnforceNominalMetal] = useState(true);
  const [rejectIfAggravated, setRejectIfAggravated] = useState(true);
  const [proposal, setProposal] = useState<Data | null>(null);
  // A result computed with other protected zones no longer describes what the drawing keeps.
  const setPreserved = (zones: Rect[]) => {
    onPreservedChange(zones);
    setProposal(null);
  };

  const editZone = (index: number, raw: number) => {
    const next: Rect = [...zone];
    next[index] = Number.isFinite(raw) ? raw : 0;
    setZone(next);
    setProposal(null);
  };

  async function chooseImage() {
    const chosen = await openDialog({
      multiple: false,
      title: 'Choisir l’image ou le SVG retouché par l’IA',
      filters: [{ name: 'Image ou SVG', extensions: ['png', 'jpg', 'jpeg', 'svg'] }],
    });
    if (typeof chosen === 'string') {
      setImagePath(chosen);
      setProposal(null);
    }
  }

  async function runReinsert() {
    if (!imagePath) return;
    const response = await perform({
      operation: 'reinsert_ai_retouch',
      path,
      panel,
      image_path: imagePath,
      zone_mm: zone,
      provider,
      ...(prompt.trim() ? { prompt: prompt.trim() } : {}),
      ...(preserved.length ? { preserved_zones: preserved } : {}),
      enforce_nominal_metal: enforceNominalMetal,
      reject_if_aggravated: rejectIfAggravated,
    });
    if (response) {
      setProposal(response);
      onSelectProposal(response);
    }
  }

  return (
    <div className="ai-retouch-panel" data-ai-retouch="p1-5">
      <p className="helper">
        Conserve les contours vectoriels d’origine en dehors de la zone autorisée, restaure le cadre et les réserves si
        besoin, puis contrôle la pièce avant toute application.
      </p>
      <div className="cutting-step-actions">
        <button type="button" disabled={!native || busy} onClick={() => void chooseImage()}>
          Choisir l’image retouchée…
        </button>
      </div>
      {imagePath && (
        <p className="helper" title={imagePath}>
          Fichier : {imagePath.split(/[\\/]/).pop()}
        </p>
      )}
      <label className="field">
        <span>Outil utilisé</span>
        <select
          value={provider}
          onChange={(e) => setProvider(e.target.value as 'chatgpt_image' | 'comfyui' | 'manual')}
        >
          <option value="chatgpt_image">ChatGPT Image</option>
          <option value="comfyui">ComfyUI</option>
          <option value="manual">Retouche manuelle (PNG / SVG)</option>
        </select>
      </label>
      <label className="field">
        <span>Consigne archivée (facultatif)</span>
        <textarea
          rows={2}
          value={prompt}
          maxLength={16000}
          placeholder="Consigne donnée pour la retouche…"
          onChange={(e) => setPrompt(e.target.value)}
        />
      </label>
      <fieldset className="junction-rect">
        <legend>Zone autorisée pour la retouche IA (mm)</legend>
        <div className="form-pair">
          {(['X', 'Y', 'Largeur', 'Hauteur'] as const).map((fieldLabel, i) => (
            <label className="field" key={fieldLabel}>
              <span>{fieldLabel}</span>
              <input
                type="number"
                step="any"
                min={i < 2 ? 0 : 0.1}
                value={Number.isFinite(zone[i]) ? zone[i] : ''}
                onChange={(e) => editZone(i, e.target.valueAsNumber)}
              />
            </label>
          ))}
        </div>
      </fieldset>
      <details>
        <summary>
          Zones de dessin protégées ({preserved.length} zone{preserved.length > 1 ? 's' : ''})
        </summary>
        {preserved.map((rect, idx) => (
          <div key={idx}>
            <div className="form-pair">
              {(['X', 'Y', 'Largeur', 'Hauteur'] as const).map((fieldLabel, i) => (
                <label className="field" key={fieldLabel}>
                  <span>
                    Z{idx + 1} {fieldLabel}
                  </span>
                  <input
                    type="number"
                    step="any"
                    min={i < 2 ? 0 : 0.1}
                    value={Number.isFinite(rect[i]) ? rect[i] : ''}
                    onChange={(e) => {
                      const raw = e.target.valueAsNumber;
                      setPreserved(
                        preserved.map((row, n) =>
                          n === idx
                            ? (row.map((val, j) => (j === i ? (Number.isFinite(raw) ? raw : 0) : val)) as Rect)
                            : row,
                        ),
                      );
                    }}
                  />
                </label>
              ))}
            </div>
            <button type="button" onClick={() => setPreserved(preserved.filter((_, n) => n !== idx))}>
              Retirer Z{idx + 1}
            </button>
          </div>
        ))}
        <button
          type="button"
          disabled={preserved.length >= 16}
          onClick={() =>
            setPreserved([
              ...preserved,
              clampRect([20, 20, Math.round(widthMm * 0.4), Math.round(heightMm * 0.4)], widthMm, heightMm),
            ])
          }
        >
          Ajouter une zone protégée
        </button>
      </details>
      <label className="check">
        <input
          type="checkbox"
          checked={enforceNominalMetal}
          onChange={(e) => setEnforceNominalMetal(e.target.checked)}
        />
        Rétablir le cadre et les réserves du brief dans la zone
      </label>
      <label className="check">
        <input type="checkbox" checked={rejectIfAggravated} onChange={(e) => setRejectIfAggravated(e.target.checked)} />
        Refuser si la retouche aggrave le défaut ciblé
      </label>
      <button
        type="button"
        className="full"
        disabled={!native || busy || !usable || !imagePath}
        onClick={() => void runReinsert()}
      >
        Réinsérer hors masque et contrôler
      </button>
      {proposal?.retouch_archive && (
        <section className="ai-retouch-audit" aria-label="Audit de réinsertion IA">
          <p className="helper">
            Dérive hors masque écartée : {number(proposal.retouch_archive.discarded_outside_drift_mm2, 2)} mm² · métal
            nominal rétabli : {number(proposal.retouch_archive.nominal_restored_mm2, 2)} mm² · zones protégées :{' '}
            {proposal.junction_summary?.preserved_zones_intact ? 'intactes' : 'à vérifier'}.
          </p>
          {proposal.retouch_archive.seam_restored_mm2 > 0 && (
            <p className="helper">
              Pour séparer les contours tangents, la retouche rétablit{' '}
              {number(proposal.retouch_archive.seam_restored_mm2)} mm² de métal d’origine au bord du masque.
            </p>
          )}
          <p className="helper">
            Écart hors zone : {number(proposal.junction_summary?.outside_zone_change_mm2 ?? 0, 6)} mm² · Archive :{' '}
            {proposal.retouch_archive.archive_path}
            {proposal.retouch_archive.tracing_threshold != null
              ? ` · seuil ${proposal.retouch_archive.tracing_threshold}`
              : ''}
          </p>
          <button
            type="button"
            className="full"
            disabled={busy}
            onClick={() => {
              setProposal(null);
              onKeepOriginal();
            }}
          >
            Conserver l’original
          </button>
        </section>
      )}
    </div>
  );
}
