import type { Data, Setter, CorrectionPoints } from '../workbench/types';
import type { ProportionNotice } from '../configurationForm';
import type { CuttingReadiness } from '../cuttingReadiness';
import { invoke } from '@tauri-apps/api/core';
import RecipePanel from '../RecipePanel';
import { CONFIGURATION_GROUPS } from '../configurationForm';
import { cuttingFindingTitle } from '../cuttingPrompt';
import { number } from '../workbench/display';
import Field from '../workbench/Field';
type GeometryParametersProps = {
  settings: Data;
  edit: (section: string, key: string, value: any) => void;
  proportions: ProportionNotice | null;
  restoreProportions: () => void;
  data: Data;
  config: Data;
  busy: boolean;
  native: boolean;
  unsaved: boolean;
  analyze: () => Promise<void>;
  exportState: CuttingReadiness;
  exportPanel: (format: 'svg' | 'dxf') => Promise<void>;
  panel: number;
  packageQuantity: number;
  setPackageQuantity: Setter<number>;
  packageQuantityReady: boolean;
  packagePanelsReady: boolean;
  exportCuttingPackage: () => Promise<void>;
  correctionsOpen: boolean;
  setCorrectionsOpen: Setter<boolean>;
  correction: string;
  setCorrection: Setter<string>;
  setProposal: Setter<Data | null>;
  setLivePreview: Setter<Data | null>;
  points: CorrectionPoints;
  setPoints: Setter<CorrectionPoints>;
  contourTolerance: number;
  setContourTolerance: Setter<number>;
  usable: boolean;
  previewCorrection: () => Promise<void>;
  proposal: Data | null | undefined;
  setFinding: Setter<Data | null>;
  showDifferences: boolean;
  setShowDifferences: Setter<boolean>;
  showProposal: boolean;
  setShowProposal: Setter<boolean>;
  proposalCurrent: boolean;
  perform: (payload: Data) => Promise<Data | undefined>;
};
export function GeometryParameters({
  settings,
  edit,
  proportions,
  restoreProportions,
  data,
  config,
  busy,
  native,
  unsaved,
  analyze,
  exportState,
  exportPanel,
  panel,
  packageQuantity,
  setPackageQuantity,
  packageQuantityReady,
  packagePanelsReady,
  exportCuttingPackage,
  correctionsOpen,
  setCorrectionsOpen,
  correction,
  setCorrection,
  setProposal,
  setLivePreview,
  points,
  setPoints,
  contourTolerance,
  setContourTolerance,
  usable,
  previewCorrection,
  proposal,
  setFinding,
  showDifferences,
  setShowDifferences,
  showProposal,
  setShowProposal,
  proposalCurrent,
  perform,
}: GeometryParametersProps) {
  return (
    <>
      <section className="form-group" data-form-group="dimensions" aria-labelledby="group-dimensions">
        <h2 id="group-dimensions">{CONFIGURATION_GROUPS[0]}</h2>
        <div className="form-pair">
          <Field
            required
            label="Largeur / panneau"
            value={settings.panel_width_mm}
            unit="mm"
            min={1}
            onChange={(v) => edit('settings', 'panel_width_mm', v)}
          />
          <Field
            required
            label="Hauteur"
            value={settings.panel_height_mm}
            unit="mm"
            min={1}
            onChange={(v) => edit('settings', 'panel_height_mm', v)}
          />
        </div>
        {proportions && (
          <div className="proportion-notice" role="alert">
            <p>{proportions.text}</p>
            {proportions.restore && (
              <button type="button" onClick={restoreProportions}>
                Rétablir les proportions
              </button>
            )}
          </div>
        )}
        <div className="form-pair">
          <label className="field">
            <span>Panneaux</span>
            <select value={settings.panels} onChange={(e) => edit('settings', 'panels', Number(e.target.value))}>
              {[1, 2, 3].map((n) => (
                <option key={n}>{n}</option>
              ))}
            </select>
          </label>
          <Field
            required
            label="Intervalle"
            value={settings.gap_mm}
            unit="mm"
            min={0}
            onChange={(v) => edit('settings', 'gap_mm', v)}
          />
        </div>
        <Field
          required
          label="Épaisseur"
          value={settings.thickness_mm}
          unit="mm"
          min={0.1}
          onChange={(v) => edit('settings', 'thickness_mm', v)}
        />
      </section>
      {/\.(png|jpe?g)$/i.test(data.project.source.original_name) && (
        <>
          {' '}
          <div className="divider" />
          <h2>Lecture du motif</h2>
          <p className="helper">
            Les zones remplies représentent le métal conservé. Les réglages ci-dessous concernent les images PNG/JPEG.
          </p>
          <Field
            required
            label="Seuil de vectorisation"
            value={config.raster.threshold}
            min={1}
            step="1"
            onChange={(v) => edit('raster', 'threshold', v)}
          />
          <label className="check">
            <input
              type="checkbox"
              checked={config.raster.invert}
              onChange={(e) => edit('raster', 'invert', e.target.checked)}
            />
            Inverser métal et vide
          </label>
        </>
      )}
      {data.original_image && (
        <details>
          <summary>Comparer à l’image maîtresse originale</summary>
          <img
            src={data.original_image}
            alt="Image importée avant vectorisation, composition complète"
            style={{ width: '100%', marginTop: 12 }}
          />
          <p className="helper">
            L’aperçu central montre le panneau vectorisé. Cette image est la composition originale complète.
          </p>
        </details>
      )}
      <button className="primary full" disabled={busy || !native || unsaved} onClick={analyze}>
        Analyser la géométrie →
      </button>
      <p className="helper">Une analyse crée une nouvelle révision. Les dessins précédents restent conservés.</p>
      <section className="export-readiness" aria-label="Préparation de l’export" role="status" aria-live="polite">
        <span className={'badge ' + exportState.tone}>{exportState.title}</span>
        <p className="helper">{exportState.next}</p>
        <div className="export-actions">
          <button className="full" disabled={!exportState.canExport} onClick={() => void exportPanel('dxf')}>
            Exporter le DXF du panneau {panel}…
          </button>
          <button className="full" disabled={!exportState.canExport} onClick={() => void exportPanel('svg')}>
            Exporter le SVG corrigé…
          </button>
        </div>
        <Field label="Quantité par panneau" value={packageQuantity} min={1} step="1" onChange={setPackageQuantity} />
        {!packageQuantityReady && <p className="helper">Saisissez un entier de 1 à 999.</p>}
        <button
          className="full"
          disabled={!exportState.canExport || !packagePanelsReady || !packageQuantityReady}
          onClick={() => void exportCuttingPackage()}
        >
          Exporter le dossier atelier ZIP…
        </button>
        {!packagePanelsReady && exportState.canExport && (
          <p className="helper">Le dossier ZIP exige le contrôle et la relecture DXF de tous les panneaux.</p>
        )}
        <p className="helper">
          Tous les panneaux, fichiers relus, quantités, brief et profil atelier pour revue et devis.
        </p>
      </section>
      <p className="helper">
        DXF en mm, contours fermés sur le calque CUT. Appliquez les propositions avant l’export ; les observations et
        règles atelier restent à examiner.
      </p>
      <details open={correctionsOpen} onToggle={(event) => setCorrectionsOpen(event.currentTarget.open)}>
        <summary>Corrections réversibles</summary>
        <label className="field">
          <span>Proposition</span>
          <select
            value={correction}
            onChange={(e) => {
              setCorrection(e.target.value);
              setProposal(null);
              setLivePreview(null);
            }}
          >
            <option value="bridge">Ajouter un pont</option>
            <option value="bridge_group">Relier tous les îlots</option>
            <option value="thicken">Épaissir le métal dans le plan</option>
            <option value="remove_hole">Supprimer un évidement</option>
            <option value="simplify_contours">Simplifier les petits segments du contour</option>
          </select>
        </label>
        <p className="helper">
          Positions dans le dessin : X vers la droite, Y vers le bas. Une proposition reste un aperçu jusqu’à son
          application.
        </p>
        {correction === 'bridge_group' ? (
          <>
            <Field
              label="Largeur des ponts"
              value={points.width}
              unit="mm"
              onChange={(v) => setPoints((p) => ({ ...p, width: v }))}
            />
            <p className="helper">
              Jusqu’à 64 ponts, préparés ensemble. Vérifiez chaque liaison ; une application crée une seule révision et
              peut être annulée.
            </p>
          </>
        ) : correction === 'simplify_contours' ? (
          <>
            <Field
              label="Tolérance du contour"
              value={contourTolerance}
              unit="mm"
              min={0.001}
              step="0.001"
              onChange={(v) => {
                setContourTolerance(v);
                setProposal(null);
                setLivePreview(null);
              }}
            />
            <p className="helper">
              Sur le panneau entier, entre 0,001 et 0,15 mm. Les régions, évidements et dimensions doivent être
              conservés. Examinez le métal ajouté et retiré avant application ; aucun résultat mécanique n’est
              transféré.
            </p>
          </>
        ) : (
          <div className="form-pair">
            <Field label="Point X" value={points.x} unit="mm" onChange={(v) => setPoints((p) => ({ ...p, x: v }))} />
            <Field label="Point Y" value={points.y} unit="mm" onChange={(v) => setPoints((p) => ({ ...p, y: v }))} />
          </div>
        )}
        {correction === 'bridge' && (
          <>
            <div className="form-pair">
              <Field
                label="Arrivée X"
                value={points.x2}
                unit="mm"
                onChange={(v) => setPoints((p) => ({ ...p, x2: v }))}
              />
              <Field
                label="Arrivée Y"
                value={points.y2}
                unit="mm"
                onChange={(v) => setPoints((p) => ({ ...p, y2: v }))}
              />
            </div>
            <Field
              label="Largeur du pont"
              value={points.width}
              unit="mm"
              onChange={(v) => setPoints((p) => ({ ...p, width: v }))}
            />
          </>
        )}
        {correction === 'thicken' && (
          <>
            <Field
              label="Rayon de la zone"
              value={points.radius}
              unit="mm"
              onChange={(v) => setPoints((p) => ({ ...p, radius: v }))}
            />
            <Field
              label="Ajout dans le plan"
              value={points.amount}
              unit="mm"
              onChange={(v) => setPoints((p) => ({ ...p, amount: v }))}
            />
          </>
        )}
        <button className="full" disabled={!native || busy || !usable} onClick={() => void previewCorrection()}>
          Prévisualiser la proposition
        </button>
        {proposal && (
          <>
            {proposal.operation === 'bridge_group' && (
              <ol className="bridge-plan" aria-label="Ponts proposés">
                {proposal.parameters.bridges.map((bridge: Data, i: number) => (
                  <li key={i}>
                    Pont {i + 1} · {number(bridge.width_mm)} mm · (
                    {bridge.start.map((v: number) => number(v)).join(' ; ')}) → (
                    {bridge.end.map((v: number) => number(v)).join(' ; ')})
                  </li>
                ))}
              </ol>
            )}
            <button
              className="full"
              disabled={busy}
              onClick={() => {
                setProposal(null);
                setLivePreview(null);
                setFinding(null);
              }}
            >
              Abandonner la proposition
            </button>
            <p className="helper">
              Métal ajouté : {number(proposal.added_metal_mm2)} mm² ; retiré : {number(proposal.removed_metal_mm2)} mm².
              Régions : {proposal.before.metrics.metal_components} → {proposal.after.metrics.metal_components}.
            </p>
            {proposal.change_metrics && (
              <p className="helper">
                Écart mesuré du contour : {number(proposal.change_metrics.boundary_deviation_mm, 5)} mm. Sommets :{' '}
                {proposal.change_metrics.vertices_before} → {proposal.change_metrics.vertices_after}.
              </p>
            )}
            <label className="check">
              <input type="checkbox" checked={showDifferences} onChange={(e) => setShowDifferences(e.target.checked)} />
              Montrer le métal ajouté et retiré
            </label>
            <label className="check">
              <input type="checkbox" checked={showProposal} onChange={(e) => setShowProposal(e.target.checked)} />
              Afficher après correction
            </label>
            <button
              className="primary full"
              disabled={!native || busy || !usable || !proposalCurrent}
              onClick={() => perform({ operation: 'apply_correction', path: data.path, proposal: proposal.id })}
            >
              Appliquer et réanalyser
            </button>
          </>
        )}
        <div className="form-pair action-pair">
          <button
            disabled={!native || busy || unsaved || !(config.source_cursor > 0)}
            onClick={() => perform({ operation: 'undo', path: data.path })}
          >
            Annuler
          </button>
          <button
            disabled={
              !native ||
              busy ||
              unsaved ||
              !config.source_versions ||
              config.source_cursor >= config.source_versions.length - 1
            }
            onClick={() => perform({ operation: 'redo', path: data.path })}
          >
            Rétablir
          </button>
        </div>
        {correction !== 'bridge_group' && (
          <RecipePanel
            key={data.path}
            usable={usable}
            recipe={data.recipe ?? null}
            path={data.path}
            panel={panel}
            correction={correction}
            points={points}
            native={native}
            busy={busy}
            perform={perform}
            onPreview={(svg) => setLivePreview(svg ? { preview_svg: svg } : null)}
          />
        )}
      </details>
    </>
  );
}

type GeometryInspectionProps = {
  selected: Data | null | undefined;
  original: Data | null | undefined;
  native: boolean;
  busy: boolean;
  usable: boolean;
  proposal: Data | null | undefined;
  livePreview: Data | null | undefined;
  prepareBridges: (widthMm?: number) => Promise<void>;
  mode: string;
  finding: Data | null | undefined;
  setFinding: Setter<Data | null>;
  setView: Setter<string>;
  prepareBridge: (center?: number[]) => Promise<void>;
  setError: Setter<string>;
};
export function GeometryInspection({
  selected,
  original,
  native,
  busy,
  usable,
  proposal,
  livePreview,
  prepareBridges,
  mode,
  finding,
  setFinding,
  setView,
  prepareBridge,
  setError,
}: GeometryInspectionProps) {
  return (
    <>
      <span className="eyebrow">CONTRÔLE GÉOMÉTRIQUE</span>
      <h2>Points à examiner</h2>
      {selected ? (
        <>
          <span
            className={
              'badge ' +
              (selected.geometry_status === 'rejected' ? 'danger' : selected.findings.length ? 'warning' : 'neutral')
            }
          >
            {selected.geometry_status === 'rejected'
              ? 'Géométrie refusée'
              : selected.findings.length
                ? selected.findings.length + ' observation(s)'
                : 'Contrôles géométriques passés'}
          </span>
          {original?.metrics?.metal_components > 2 && (
            <button
              className="full"
              disabled={!native || busy || !usable || !!proposal || !!livePreview}
              onClick={() => void prepareBridges()}
            >
              Préparer les ponts pour tous les îlots
            </button>
          )}
          {mode === 'geometry' && (!!proposal || !!livePreview) && (
            <p className="helper">
              Observations de l’aperçu. Appliquez et réanalysez pour les enregistrer dans une révision.
            </p>
          )}
          <div className="finding-list">
            {selected.findings.map((f: Data, i: number) => (
              <div key={i}>
                <button
                  className={'finding ' + (finding === f ? 'focused' : '')}
                  onClick={() => {
                    setFinding(f);
                    setView('2d');
                  }}
                >
                  <span>
                    {f.severity === 'error' ? '●' : '◐'} {cuttingFindingTitle(f.code)}
                  </span>
                  <p>{f.message}</p>
                  <small>{f.position_mm ? 'Localiser sur le panneau ↗' : 'Observation globale'}</small>
                  <small>{f.code}</small>
                </button>
                {f.code === 'DISCONNECTED_METAL' && (
                  <button
                    className="full"
                    disabled={!native || busy || !usable || !!proposal || !!livePreview}
                    onClick={() => void prepareBridge(f.position_mm)}
                  >
                    Préparer un pont pour cet îlot
                  </button>
                )}
              </div>
            ))}
          </div>
          {selected.findings.length === 0 && (
            <div className="quiet-state">
              <span>✓</span>
              <p>Métal continu et contours contrôlés dans le périmètre pris en charge.</p>
            </div>
          )}
          <button
            className="full"
            disabled={!native || busy || !!proposal || !!livePreview}
            onClick={() => invoke('open_report', { path: selected.report_path }).catch((e) => setError(String(e)))}
          >
            Rapport géométrique ↗
          </button>
        </>
      ) : (
        <p className="helper">Les observations apparaîtront après l’analyse du motif.</p>
      )}
      <div className="scope-note">
        <strong>Un dossier de revue</strong>
        <p>
          Les règles atelier restent provisoires. Le maillage et la géométrie ne suffisent pas à vérifier la résistance
          d’un montage réel.
        </p>
      </div>
    </>
  );
}
