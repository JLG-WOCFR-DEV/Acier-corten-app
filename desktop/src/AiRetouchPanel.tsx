import { useState, type CSSProperties } from 'react';
import { openDialog } from './services/desktopService';
import { decimals, number, svgImage } from './workbench/display';
import type { Data } from './workbench/types';
import './aiRetouch.css';

type Rect = [number, number, number, number];
type Props = {
  path: string;
  panel: number;
  widthMm: number;
  heightMm: number;
  native: boolean;
  busy: boolean;
  usable: boolean;
  archives?: Data[];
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

/** B5 / P1.5 · Composition image handoff disclosure, vector reinsertion outside mask & local archive check. */
export default function AiRetouchPanel({
  path,
  panel,
  widthMm,
  heightMm,
  native,
  busy,
  usable,
  archives,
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
  const [blackIsMetal, setBlackIsMetal] = useState(true);
  const [thresholdText, setThresholdText] = useState('');
  const [enforceNominalMetal, setEnforceNominalMetal] = useState(true);
  const [rejectIfAggravated, setRejectIfAggravated] = useState(true);
  const [handoff, setHandoff] = useState<Data | null>(null);
  const [proposal, setProposal] = useState<Data | null>(null);

  const panelAspectStyle = { '--panel-aspect': `${widthMm} / ${heightMm}` } as CSSProperties;

  // A result computed with other protected zones no longer describes what the drawing keeps.
  const setPreserved = (zones: Rect[]) => {
    onPreservedChange(zones);
    setHandoff(null);
    setProposal(null);
  };

  const editZone = (index: number, raw: number) => {
    const next: Rect = [...zone];
    next[index] = Number.isFinite(raw) ? raw : 0;
    setZone(next);
    setHandoff(null);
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

  async function prepareHandoff() {
    const response = await perform({
      operation: 'prepare_ai_retouch_handoff',
      path,
      panel,
      zone_mm: zone,
      provider,
      ...(prompt.trim() ? { prompt: prompt.trim() } : {}),
      ...(preserved.length ? { preserved_zones: preserved } : {}),
      black_is_metal: blackIsMetal,
    });
    if (response) setHandoff(response);
  }

  async function runReinsert() {
    if (!imagePath) return;
    const parsedThreshold = thresholdText.trim() ? Math.round(Number(thresholdText)) : null;
    const validThreshold =
      parsedThreshold !== null && Number.isFinite(parsedThreshold) && parsedThreshold >= 1 && parsedThreshold <= 254
        ? parsedThreshold
        : null;
    const response = await perform({
      operation: 'reinsert_ai_retouch',
      path,
      panel,
      image_path: imagePath,
      zone_mm: zone,
      provider,
      ...(prompt.trim() ? { prompt: prompt.trim() } : {}),
      ...(validThreshold !== null ? { threshold: validThreshold } : {}),
      black_is_metal: blackIsMetal,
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
    <div className="ai-retouch-panel" data-ai-retouch="b5">
      <p className="helper">
        Réservé aux changements de composition. Aucun envoi externe automatique : sans modèle local, vos paramètres et
        l’import manuel restent disponibles hors ligne. Les contours d’origine hors masque restent intacts.
      </p>
      {archives && archives.length > 0 && (
        <section className="ai-retouch-archives" aria-label="Archives IA vérifiées à la réouverture">
          <strong>Archives IA vérifiées à la réouverture ({archives.length})</strong>
          {archives.map((item: Data) => (
            <p key={item.proposal_id} className="helper" role={item.status === 'verified' ? undefined : 'alert'}>
              <strong>{item.proposal_id}</strong> ({item.provider}) ·{' '}
              {item.status === 'verified'
                ? 'Empreinte SHA-256 vérifiée'
                : item.status === 'missing'
                  ? 'Archive manquante'
                  : 'Empreinte modifiée'}{' '}
              · {item.detail}
              {item.source_sha256 ? ` (${String(item.source_sha256).slice(0, 12)}…)` : ''}
            </p>
          ))}
        </section>
      )}
      <label className="field">
        <span>Outil utilisé</span>
        <select
          value={provider}
          onChange={(e) => {
            setProvider(e.target.value as 'chatgpt_image' | 'comfyui' | 'manual');
            setHandoff(null);
          }}
        >
          <option value="chatgpt_image">ChatGPT Image (transfert manuel uniquement)</option>
          <option value="comfyui">ComfyUI (local)</option>
          <option value="manual">Retouche manuelle hors ligne (PNG / SVG)</option>
        </select>
      </label>
      <label className="field">
        <span>Consigne archivée (facultatif)</span>
        <textarea
          rows={2}
          value={prompt}
          maxLength={16000}
          placeholder="Changement de composition souhaité dans la zone autorisée…"
          onChange={(e) => {
            setPrompt(e.target.value);
            setHandoff(null);
          }}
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
        <div className="ai-retouch-recovery-row">
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              setZone(clampRect([zone[0] + 2, zone[1] + 2, zone[2], zone[3]], widthMm, heightMm));
              setHandoff(null);
              setProposal(null);
            }}
          >
            Décaler la zone (+2 mm · couture tangente)
          </button>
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
      <div className="form-pair">
        <label className="check">
          <input
            type="checkbox"
            checked={blackIsMetal}
            onChange={(e) => {
              setBlackIsMetal(e.target.checked);
              setHandoff(null);
              setProposal(null);
            }}
          />
          Noir = métal (décocher si image inversée)
        </label>
        <label className="field">
          <span>Seuil (1–254, auto si vide)</span>
          <input
            type="number"
            min={1}
            max={254}
            step={1}
            placeholder="Auto"
            value={thresholdText}
            onChange={(e) => setThresholdText(e.target.value)}
          />
        </label>
      </div>
      <button
        type="button"
        className="full"
        disabled={!native || busy || !usable}
        onClick={() => void prepareHandoff()}
      >
        Préparer gabarit, masque et divulgation (sans envoi)
      </button>
      {handoff && (
        <section className="ai-retouch-disclosure" aria-label="Aperçu avant sortie de la machine">
          <strong>Gabarit, masque autorisé et divulgation</strong>
          <p className="helper">{handoff.composition_scope_note}</p>
          <div className="ai-retouch-previews" style={panelAspectStyle}>
            <div className="ai-retouch-preview-card">
              <span>Gabarit noir/blanc</span>
              <img src={svgImage(handoff.template_svg)} alt="Gabarit noir et blanc du panneau" />
            </div>
            <div className="ai-retouch-preview-card">
              <span>Masque autorisé (blanc)</span>
              <img src={svgImage(handoff.mask_svg)} alt="Masque de la zone autorisée" />
            </div>
          </div>
          <p className="helper">
            Échelle : {decimals(handoff.scale.width_mm, 0)} × {decimals(handoff.scale.height_mm, 0)} mm (rapport{' '}
            {decimals(handoff.scale.aspect_ratio, 3)}) · format conseillé {handoff.scale.recommended_pixels[0]} ×{' '}
            {handoff.scale.recommended_pixels[1]} px ({decimals(handoff.scale.recommended_px_per_mm, 2)} px/mm) ·{' '}
            {handoff.scale.polarity === 'black_is_metal' ? 'noir = métal' : 'blanc = métal'} · zone éditable{' '}
            {decimals(handoff.allowed_area_mm2, 0)} mm².
          </p>
          <p className="helper">
            <strong>Ce qui sortirait de la machine :</strong> {handoff.outbound_disclosure.summary}
          </p>
          {handoff.outbound_disclosure.would_leave_machine.length > 0 && (
            <ul>
              {handoff.outbound_disclosure.would_leave_machine.map((line: string) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          )}
          <details>
            <summary>Reste strictement sur cette machine ({handoff.outbound_disclosure.stays_local.length})</summary>
            <ul>
              {handoff.outbound_disclosure.stays_local.map((line: string) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </details>
          <p className="helper">{handoff.outbound_disclosure.offline_fallback_note}</p>
        </section>
      )}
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
        className="full primary"
        disabled={!native || busy || !usable || !imagePath}
        onClick={() => void runReinsert()}
      >
        Réinsérer hors masque et contrôler
      </button>
      {proposal?.retouch_archive && (
        <section className="ai-retouch-audit" aria-label="Audit de réinsertion IA">
          {proposal.retouch_archive.template_svg && proposal.retouch_archive.mask_svg && (
            <div className="ai-retouch-previews" style={panelAspectStyle}>
              <div className="ai-retouch-preview-card">
                <span>Gabarit</span>
                <img src={svgImage(proposal.retouch_archive.template_svg)} alt="Gabarit noir et blanc" />
              </div>
              <div className="ai-retouch-preview-card">
                <span>Masque</span>
                <img src={svgImage(proposal.retouch_archive.mask_svg)} alt="Masque autorisé" />
              </div>
              {proposal.preview_svg && (
                <div className="ai-retouch-preview-card">
                  <span>Résultat réinséré</span>
                  <img src={svgImage(proposal.preview_svg)} alt="Résultat réinséré dans le panneau" />
                </div>
              )}
            </div>
          )}
          {proposal.retouch_archive.scale && (
            <p className="helper">
              Échelle : {decimals(proposal.retouch_archive.scale.width_mm, 0)} ×{' '}
              {decimals(proposal.retouch_archive.scale.height_mm, 0)} mm
              {proposal.retouch_archive.scale.actual_pixels
                ? ` · image ${proposal.retouch_archive.scale.actual_pixels[0]} × ${proposal.retouch_archive.scale.actual_pixels[1]} px (${decimals(proposal.retouch_archive.scale.actual_px_per_mm, 2)} px/mm)`
                : ' · import SVG direct'}
              .
            </p>
          )}
          <p className="helper">
            Dérive hors masque écartée : {decimals(proposal.retouch_archive.discarded_outside_drift_mm2, 2)} mm² · métal
            nominal rétabli : {decimals(proposal.retouch_archive.nominal_restored_mm2, 2)} mm² · zones protégées :{' '}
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
            {proposal.retouch_archive.archive_path} (SHA-256{' '}
            {String(proposal.retouch_archive.source_sha256).slice(0, 12)}
            …)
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
