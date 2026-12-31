import { useState } from 'react';
import { cuttingFindingTitle } from './cuttingFindings';
import ProtectedZonesEditor from './ProtectedZonesEditor';
import type { ProtectedZone } from './protectedZones';
import RectInputs, { type Rect } from './RectInputs';
import { number } from './workbench/display';
import type { Data } from './workbench/types';

type Props = {
  path: string;
  panel: number;
  widthMm: number;
  heightMm: number;
  previewSvg?: string;
  native: boolean;
  busy: boolean;
  usable: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
  /** Protected zones shared with the other tools of this panel. */
  preserved: ProtectedZone[];
  onPreservedChange: (zones: ProtectedZone[]) => void;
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

const deltaCounts = (record: Record<string, number> | undefined, sign: '+' | '-') =>
  Object.entries(record ?? {}).map(([code, count]) => `${cuttingFindingTitle(code)} (${sign}${count})`);

/** Bounded junction reinforcement with protected drawing zones and multi-radius comparison. */
export default function JunctionReinforcePanel({
  path,
  panel,
  widthMm,
  heightMm,
  previewSvg,
  native,
  busy,
  usable,
  perform,
  preserved,
  onPreservedChange: setPreserved,
  onSelectProposal,
  onKeepOriginal,
}: Props) {
  const [zone, setZone] = useState<Rect>(() =>
    clampRect([Math.round(widthMm * 0.33), Math.round(heightMm * 0.85), 25, 25], widthMm, heightMm),
  );
  const [filletRadius, setFilletRadius] = useState(4.5);
  const [useFill, setUseFill] = useState(false);
  const [fill, setFill] = useState<Rect>(() =>
    clampRect([Math.round(widthMm * 0.33), Math.round(heightMm * 0.88), 20, 14], widthMm, heightMm),
  );
  const [rejectAggravated, setRejectAggravated] = useState(true);
  const [comparison, setComparison] = useState<Data | null>(null);
  const [selectedRadius, setSelectedRadius] = useState<number | null>(null);

  const editRect = (setter: (next: Rect) => void, current: Rect, index: number, raw: number) => {
    const next: Rect = [...current];
    next[index] = Number.isFinite(raw) ? raw : 0;
    setter(next);
    setComparison(null);
  };

  async function proposeSingle() {
    const response = await perform({
      operation: 'propose_correction',
      path,
      panel,
      correction: 'reinforce_junction',
      parameters: {
        zone_mm: zone,
        fillet_radius_mm: filletRadius,
        ...(useFill ? { fill_mm: fill } : {}),
        ...(preserved.length ? { preserved_zones: preserved } : {}),
        reject_if_aggravated: rejectAggravated,
      },
    });
    if (response) onSelectProposal(response);
  }

  async function compareVariants() {
    const radii = Array.from(
      new Set([
        Math.max(0.5, Number((filletRadius - 1.5).toFixed(2))),
        filletRadius,
        Math.min(25, Number((filletRadius + 1.5).toFixed(2))),
      ]),
    );
    const response = await perform({
      operation: 'propose_junction_variants',
      path,
      panel,
      zone_mm: zone,
      ...(useFill ? { fill_mm: fill } : {}),
      radii_mm: radii,
      ...(preserved.length ? { preserved_zones: preserved } : {}),
      reject_if_aggravated: rejectAggravated,
    });
    if (response) {
      setComparison(response);
      setSelectedRadius(null);
    }
  }

  return (
    <div className="junction-reinforce">
      <RectInputs label="Zone de raccord autorisée" value={zone} onChange={(i, v) => editRect(setZone, zone, i, v)} />
      <label className="field">
        <span>Rayon de congé nominal (mm)</span>
        <input
          type="number"
          min={0.5}
          max={25}
          step="0.5"
          value={Number.isFinite(filletRadius) ? filletRadius : ''}
          onChange={(e) => {
            setFilletRadius(e.target.valueAsNumber);
            setComparison(null);
          }}
        />
      </label>
      <label className="check">
        <input
          type="checkbox"
          checked={useFill}
          onChange={(e) => {
            setUseFill(e.target.checked);
            setComparison(null);
          }}
        />
        Relever le fond d’encoche avant les congés
      </label>
      {useFill && (
        <RectInputs label="Rectangle de remplissage" value={fill} onChange={(i, v) => editRect(setFill, fill, i, v)} />
      )}
      <ProtectedZonesEditor
        zones={preserved}
        widthMm={widthMm}
        heightMm={heightMm}
        previewSvg={previewSvg}
        help="Fige le contour exact (métal et vides, par ex. les feuilles). Distinct des réserves de métal plein du brief : tout conflit est bloqué."
        onChange={(zones) => {
          setPreserved(zones);
          setComparison(null);
        }}
      />
      <label className="check">
        <input
          type="checkbox"
          checked={rejectAggravated}
          onChange={(e) => {
            setRejectAggravated(e.target.checked);
            setComparison(null);
          }}
        />
        Refuser toute variante qui aggrave la zone ciblée
      </label>
      <button type="button" className="full" disabled={!native || busy || !usable} onClick={() => void proposeSingle()}>
        Prévisualiser ce raccord
      </button>
      <button
        type="button"
        className="full"
        disabled={!native || busy || !usable}
        onClick={() => void compareVariants()}
      >
        Comparer 3 variantes de congé
      </button>
      {comparison && (
        <section className="junction-variants" aria-label="Comparaison des variantes de raccord">
          <h4>Original et variantes proposées</h4>
          <p className="helper">
            {/* number() keeps significant digits: 4 for the mass (16,56 kg), 3 for the cut length (30,5 m). */}
            Original : {number(comparison.original.metrics.mass_kg, 4)} kg · coupe{' '}
            {number(comparison.original.metrics.cut_length_mm / 1000, 3)} m · {comparison.original.findings.length}{' '}
            constat(s).
          </p>
          <ul>
            {comparison.variants.map((item: Data) => {
              const summary = item.proposal?.junction_summary;
              const addedAlerts = deltaCounts(summary?.new_findings, '+');
              const resolvedAlerts = deltaCounts(summary?.resolved_findings, '-');
              return (
                <li key={item.fillet_radius_mm} data-variant-status={item.status}>
                  <strong>{item.label}</strong>
                  {item.status === 'proposed' && item.proposal ? (
                    <>
                      <p className="helper">
                        +{number(item.proposal.added_metal_mm2, 4)} mm² ·{' '}
                        {summary ? `${summary.mass_delta_g >= 0 ? '+' : ''}${number(summary.mass_delta_g, 2)} g` : '—'}{' '}
                        · coupe{' '}
                        {summary
                          ? `${summary.cut_length_delta_mm >= 0 ? '+' : ''}${number(summary.cut_length_delta_mm, 3)} mm`
                          : '—'}
                      </p>
                      <p className="helper">
                        Feuilles/zones protégées : {summary?.preserved_zones_intact ? 'intactes' : 'à vérifier'}
                        {resolvedAlerts.length > 0 ? ` · résolus : ${resolvedAlerts.join(', ')}` : ''}
                        {addedAlerts.length > 0 ? ` · nouvelles alertes : ${addedAlerts.join(', ')}` : ''}
                      </p>
                      <button
                        type="button"
                        className={selectedRadius === item.fillet_radius_mm ? 'primary full' : 'full'}
                        disabled={busy}
                        onClick={() => {
                          setSelectedRadius(item.fillet_radius_mm);
                          onSelectProposal(item.proposal);
                        }}
                      >
                        {selectedRadius === item.fillet_radius_mm
                          ? 'Variante affichée'
                          : 'Prévisualiser cette variante'}
                      </button>
                    </>
                  ) : (
                    <p role="status" className="helper">
                      Écartée : {item.error}
                    </p>
                  )}
                </li>
              );
            })}
          </ul>
          <button
            type="button"
            className="full"
            disabled={busy}
            onClick={() => {
              setSelectedRadius(null);
              setComparison(null);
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
