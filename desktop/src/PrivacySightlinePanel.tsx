import { useState } from 'react';
import type { Data } from './workbench/types';

type Props = {
  path: string;
  native: boolean;
  busy: boolean;
  unsaved: boolean;
  dirty: boolean;
  gapMm: number;
  /** The measurement recorded in the project (snapshot.privacy_measurement), current or stale. */
  recorded?: Data | null;
  perform: (payload: Data) => Promise<Data | undefined>;
};

type Preset = {
  id: string;
  label: string;
  observerDistanceMm: number;
  observerEyeMm: number;
  targetDistanceMm: number;
  targetBottomMm: number;
  targetTopMm: number;
};

const PRESETS: Preset[] = [
  {
    id: 'standing_to_seated',
    label: 'Voisin debout → terrasse assise',
    observerDistanceMm: 3000,
    observerEyeMm: 1650,
    targetDistanceMm: 2000,
    targetBottomMm: 450,
    targetTopMm: 1200,
  },
  {
    id: 'street_to_standing',
    label: 'Rue debout → terrasse debout',
    observerDistanceMm: 4000,
    observerEyeMm: 1650,
    targetDistanceMm: 2500,
    targetBottomMm: 900,
    targetTopMm: 1700,
  },
  {
    id: 'window_to_terrace',
    label: 'Fenêtre étage → terrasse',
    observerDistanceMm: 5000,
    observerEyeMm: 3200,
    targetDistanceMm: 2000,
    targetBottomMm: 450,
    targetTopMm: 1650,
  },
];

const pct = (value: number) => `${(value * 100).toFixed(1).replace('.', ',')} %`;

/** Observer-to-target geometric sightline simulator (P1·3): separates metal share from true visibility. */
export default function PrivacySightlinePanel({ path, native, busy, unsaved, dirty, gapMm, recorded, perform }: Props) {
  const [observerDistanceMm, setObserverDistanceMm] = useState(3000);
  const [observerEyeMm, setObserverEyeMm] = useState(1650);
  const [targetDistanceMm, setTargetDistanceMm] = useState(2000);
  const [targetBottomMm, setTargetBottomMm] = useState(450);
  const [targetTopMm, setTargetTopMm] = useState(1200);
  const [groundClearanceMm, setGroundClearanceMm] = useState(0);
  const [postWidthMm, setPostWidthMm] = useState(() => (gapMm > 0 ? Math.min(gapMm, 40) : 0));
  const [result, setResult] = useState<Data | null>(null);

  function applyPreset(preset: Preset) {
    setObserverDistanceMm(preset.observerDistanceMm);
    setObserverEyeMm(preset.observerEyeMm);
    setTargetDistanceMm(preset.targetDistanceMm);
    setTargetBottomMm(preset.targetBottomMm);
    setTargetTopMm(preset.targetTopMm);
    setResult(null);
  }

  async function measure() {
    const response = await perform({
      operation: 'measure_privacy',
      path,
      observer_distance_mm: observerDistanceMm,
      observer_eye_mm: observerEyeMm,
      target_distance_mm: targetDistanceMm,
      target_bottom_mm: targetBottomMm,
      target_top_mm: targetTopMm,
      ground_clearance_mm: groundClearanceMm,
      post_width_mm: postWidthMm,
    });
    if (response) setResult(response);
  }

  const disabled = !native || busy || unsaved || dirty || !(targetTopMm > targetBottomMm);
  return (
    <div className="privacy-sightlines">
      {recorded && (
        <p className="helper" role="status" data-privacy-recorded={recorded.current ? 'current' : 'stale'}>
          Mesure enregistrée le {new Date(recorded.measured_utc).toLocaleString('fr-FR')} :{' '}
          {pct(recorded.visible_fraction)} de la cible visible.{' '}
          {recorded.current
            ? 'Elle vaut pour la révision active et alimente la fiche de décision.'
            : `Périmée : ${recorded.stale_reason}`}
        </p>
      )}
      <div className="form-pair">
        {PRESETS.map((preset) => (
          <button key={preset.id} type="button" disabled={busy} onClick={() => applyPreset(preset)}>
            {preset.label}
          </button>
        ))}
      </div>
      <div className="form-pair">
        <label className="field">
          <span>Distance observateur (mm)</span>
          <input
            type="number"
            min={100}
            max={50000}
            step={100}
            value={Number.isFinite(observerDistanceMm) ? observerDistanceMm : ''}
            onChange={(e) => setObserverDistanceMm(e.target.valueAsNumber)}
          />
        </label>
        <label className="field">
          <span>Yeux observateur (mm)</span>
          <input
            type="number"
            min={100}
            max={15000}
            step={50}
            value={Number.isFinite(observerEyeMm) ? observerEyeMm : ''}
            onChange={(e) => setObserverEyeMm(e.target.valueAsNumber)}
          />
        </label>
      </div>
      <div className="form-pair">
        <label className="field">
          <span>Distance cible (mm)</span>
          <input
            type="number"
            min={100}
            max={50000}
            step={100}
            value={Number.isFinite(targetDistanceMm) ? targetDistanceMm : ''}
            onChange={(e) => setTargetDistanceMm(e.target.valueAsNumber)}
          />
        </label>
        <label className="field">
          <span>Cible : bas / haut (mm)</span>
          <div className="form-pair">
            <input
              aria-label="Bas de la cible (mm)"
              type="number"
              min={0}
              max={10000}
              step={50}
              value={Number.isFinite(targetBottomMm) ? targetBottomMm : ''}
              onChange={(e) => setTargetBottomMm(e.target.valueAsNumber)}
            />
            <input
              aria-label="Haut de la cible (mm)"
              type="number"
              min={10}
              max={15000}
              step={50}
              value={Number.isFinite(targetTopMm) ? targetTopMm : ''}
              onChange={(e) => setTargetTopMm(e.target.valueAsNumber)}
            />
          </div>
        </label>
      </div>
      <div className="form-pair">
        <label className="field">
          <span>Garde au sol / muret (mm)</span>
          <input
            type="number"
            min={0}
            max={3000}
            step={50}
            value={Number.isFinite(groundClearanceMm) ? groundClearanceMm : ''}
            onChange={(e) => setGroundClearanceMm(e.target.valueAsNumber)}
          />
        </label>
        <label className="field">
          <span>Largeur poteau entre panneaux (mm)</span>
          <input
            type="number"
            min={0}
            max={500}
            step={5}
            value={Number.isFinite(postWidthMm) ? postWidthMm : ''}
            onChange={(e) => setPostWidthMm(e.target.valueAsNumber)}
          />
        </label>
      </div>
      <button type="button" className="full" disabled={disabled} onClick={() => void measure()}>
        Mesurer et enregistrer la visibilité géométrique
      </button>
      {result && (
        <dl className="privacy-result" aria-live="polite">
          <div>
            <dt>Taux de métal posé</dt>
            <dd>
              <strong>{pct(result.metal_ratio)}</strong>
            </dd>
          </div>
          <div>
            <dt>Visibilité géométrique de la cible</dt>
            <dd>
              <strong>{pct(result.visible_fraction)}</strong> (occultation réelle {pct(result.occluded_fraction)})
            </dd>
          </div>
          <div>
            <dt>Détail des {result.rays_count} rayons</dt>
            <dd>
              Métal et poteaux : {pct(result.breakdown.blocked_by_metal)} · à travers les ajours :{' '}
              {pct(result.breakdown.through_cutout)} · par les joints ouverts : {pct(result.breakdown.through_gap)} ·
              contournement du cadre : {pct(result.breakdown.around_frame)}.
            </dd>
          </div>
          {result.by_panel.length > 1 && (
            <div>
              <dt>Par panneau</dt>
              <dd>
                {result.by_panel
                  .map(
                    (row: Data) =>
                      `P${row.panel} : ${pct(row.metal_ratio)} métal, ${
                        row.visible_fraction === null ? 'hors champ' : `${pct(row.visible_fraction)} visible`
                      }`,
                  )
                  .join(' · ')}
              </dd>
            </div>
          )}
        </dl>
      )}
    </div>
  );
}
