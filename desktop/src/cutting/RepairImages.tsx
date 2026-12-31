import { useState } from 'react';
import { ActionIcon } from '../ActionIcon';
import { cuttingFindingTitle } from '../cuttingFindings';
import type { CuttingFinding, CuttingSpec } from '../cuttingPrompt';
import { copyText, downloadImage } from '../services/browserFiles';
import { buildImageRepairPrompt, repairAreas, repairPng } from './maskImages';
import { LiveNotice } from '../LiveNotice';

type Panel = Pick<CuttingSpec, 'width_mm' | 'height_mm' | 'bridge_mm' | 'hole_mm'> &
  Partial<Pick<CuttingSpec, 'border_mm' | 'protected_zones'>>;

export default function RepairImages({
  panel,
  svg,
  findings,
  disabled,
}: {
  panel: Panel;
  svg: string;
  findings: CuttingFinding[];
  disabled: boolean;
}) {
  const [selected, setSelected] = useState<number>();
  const [status, setStatus] = useState('');
  const [pending, setPending] = useState(false);
  const areas = repairAreas(findings, panel, 2 * Math.max(panel.bridge_mm, panel.hole_mm));
  const area = areas.find((entry) => entry.number === selected) ?? areas[0];
  if (!area) return null;
  async function save(kind: 'drawing' | 'annotated' | 'mask') {
    setPending(true);
    setStatus('');
    try {
      const uri = await repairPng(panel, Math.min(panel.bridge_mm, panel.hole_mm), svg, area, kind);
      const file = { drawing: 'dessin', annotated: 'repere', mask: 'masque' }[kind];
      await downloadImage(uri, `retouche-${area.number}-${file}.png`);
    } catch {
      setStatus('Téléchargement impossible. Réessayez.');
    } finally {
      setPending(false);
    }
  }
  async function copyPrompt() {
    try {
      await copyText(buildImageRepairPrompt(panel, area));
      setStatus('Consigne copiée.');
    } catch {
      setStatus('Copie impossible. Réessayez.');
    }
  }
  return (
    <details className="cutting-repair-images">
      <summary>Préparer une retouche image avec l’IA</summary>
      <fieldset disabled={disabled || pending}>
        <legend>Zone à retoucher</legend>
        <select
          aria-label="Constat à retoucher"
          value={area.number}
          onChange={(event) => {
            setSelected(Number(event.target.value));
            setStatus('');
          }}
        >
          {areas.map(({ number, finding }) => (
            <option key={number} value={number}>
              {number}. {cuttingFindingTitle(finding.code)}
            </option>
          ))}
        </select>
        <p className="helper">{area.finding.message}</p>
        {(Boolean(area.finding.evidence.source_mm_per_pixel) || area.finding.code === 'CUT_DENSITY') && (
          <p className="helper">Vérifiez le tracé et le seuil utilisé avant de retoucher cette zone.</p>
        )}
        <div className="cutting-step-actions">
          <button onClick={() => void save('drawing')}>Dessin PNG</button>
          <button onClick={() => void save('annotated')}>Repère annoté PNG</button>
          <button onClick={() => void save('mask')}>Masque de retouche PNG</button>
          <button onClick={() => void copyPrompt()}>
            <ActionIcon name="copy" />
            Copier la consigne
          </button>
        </div>
        <p className="helper">
          Joignez le dessin et le repère à la consigne. Pour un outil de retouche par masque, le blanc indique la zone à
          modifier. Importez puis contrôlez le PNG obtenu.
        </p>
      </fieldset>
      <LiveNotice>{status}</LiveNotice>
    </details>
  );
}
