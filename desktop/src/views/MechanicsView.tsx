import { useState } from 'react';
import type { Data, Setter } from '../workbench/types';
import type { MachineDiagnostic } from '../machineCapabilitiesModel';
import { runIssue } from '../actionableError';
import {
  ADVANCED_CALCUL_LABEL,
  CONFIGURATION_GROUPS,
  meshPreparation,
  perforatedResources,
  prepareMesh,
  proposedGradeNotice,
  resizeMesh,
  resourceLimitText,
} from '../configurationForm';
import IssueNotice from '../IssueNotice';
import Field from '../workbench/Field';
type MechanicsParametersProps = {
  mechanics: Data;
  mechanical: (key: string, value: any) => void;
  nested: (section: string, key: string, value: any) => void;
  panel: number;
  calculSummary: string;
  solver: string;
  setSolver: Setter<string>;
  study: boolean;
  setStudy: Setter<boolean>;
  chosen: Data | null | undefined;
  native: boolean;
  busy: boolean;
  usable: boolean;
  capabilities: MachineDiagnostic | null;
  onStability?: () => void;
  calculate: (reuse?: boolean) => Promise<void>;
};
export function MechanicsParameters({
  mechanics,
  mechanical,
  nested,
  panel,
  calculSummary,
  solver,
  setSolver,
  study,
  setStudy,
  chosen,
  native,
  busy,
  usable,
  capabilities,
  onStability,
  calculate,
}: MechanicsParametersProps) {
  const [reuse, setReuse] = useState(true);
  const preparation = meshPreparation(mechanics.mesh as Data & { size_mm: number });
  const gravity = mechanics.loads.gravity_m_s2;
  const upright =
    mechanics.support === 'clamped_bottom' &&
    mechanics.loads.pressure_MPa === 0 &&
    gravity[0] === 0 &&
    gravity[1] === -9.80665 &&
    gravity[2] === 0;
  const source = chosen?.study ? chosen.data?.runs?.at(-1) : chosen?.data;
  const eligible =
    usable &&
    chosen?.current &&
    source?.execution_status === 'completed' &&
    source?.numerical_status === 'satisfactory';
  return (
    <>
      <section className="form-group" data-form-group="appuis" aria-labelledby="group-appuis">
        <h2 id="group-appuis">{CONFIGURATION_GROUPS[2]}</h2>
        <p>
          Ces poses remplacent la pression, la gravité et les cycles saisis par un chargement statique sous le seul
          poids propre.
        </p>
        <button
          id="weight-preset-flat"
          type="button"
          onClick={() => {
            mechanical('support', 'simply_supported_perimeter');
            mechanical('loads', {
              pressure_MPa: 0,
              gravity_m_s2: [0, 0, -9.80665],
              application: 'single_static',
              cycles: null,
            });
          }}
        >
          Poids propre · plaque couchée sur son pourtour
        </button>
        <button
          type="button"
          onClick={() => {
            mechanical('support', 'clamped_bottom');
            mechanical('loads', {
              pressure_MPa: 0,
              gravity_m_s2: [0, -9.80665, 0],
              application: 'single_static',
              cycles: null,
            });
          }}
        >
          Poids propre · plaque dressée sur son bord inférieur
        </button>
        {mechanics.loads.pressure_MPa === 0 &&
          mechanics.loads.gravity_m_s2[1] !== 0 &&
          mechanics.loads.gravity_m_s2[2] === 0 && <p>Calcul linéaire en plan. Stabilité au flambement non évaluée.</p>}
        <label className="field">
          <span>Maintien du panneau</span>
          <select value={mechanics.support} onChange={(e) => mechanical('support', e.target.value)}>
            <option value="clamped_perimeter">Pourtour encastré</option>
            <option value="clamped_bottom">Bord inférieur encastré</option>
            <option value="simply_supported_perimeter">Pourtour simplement appuyé</option>
          </select>
        </label>
        <p className="helper">Le cadre, les soudures et les fixations réels ne sont pas représentés.</p>
      </section>
      <section className="form-group" data-form-group="charges" aria-labelledby="group-charges">
        <h2 id="group-charges">{CONFIGURATION_GROUPS[3]}</h2>
        <Field
          required
          label="Pression uniforme (+Z)"
          value={mechanics.loads.pressure_MPa}
          unit="MPa"
          onChange={(v) => nested('loads', 'pressure_MPa', v)}
        />
        <p className="helper">Appliquée au métal restant. Valeur expérimentale, sans calcul de vent réglementaire.</p>
        <div className="gravity">
          {['X', 'Y', 'Z'].map((axis, i) => (
            <Field
              required
              key={axis}
              label={'Gravité ' + axis}
              value={mechanics.loads.gravity_m_s2[i]}
              unit="m/s²"
              onChange={(v) =>
                nested(
                  'loads',
                  'gravity_m_s2',
                  mechanics.loads.gravity_m_s2.map((x: number, j: number) => (j === i ? v : x)),
                )
              }
            />
          ))}
        </div>
        <details>
          <summary>Répétitions du chargement</summary>
          <label className="field">
            <span>Usage de la charge saisie</span>
            <select
              value={mechanics.loads.application ?? 'unspecified'}
              onChange={(e) =>
                mechanical('loads', {
                  ...mechanics.loads,
                  application: e.target.value,
                  cycles: e.target.value === 'repeated' ? (mechanics.loads.cycles ?? null) : null,
                })
              }
            >
              <option value="unspecified">Non renseigné</option>
              <option value="single_static">Charge statique isolée</option>
              <option value="repeated">Charge répétée / cyclique</option>
            </select>
          </label>
          {mechanics.loads.application === 'repeated' && (
            <Field
              label="Nombre de cycles connu (facultatif)"
              value={mechanics.loads.cycles ?? NaN}
              min={1}
              step="1"
              onChange={(v) => nested('loads', 'cycles', Number.isFinite(v) ? v : null)}
            />
          )}
          <p className="helper">
            Le calcul reste statique, à la charge saisie. Des répétitions peuvent causer une fatigue même sous la limite
            élastique ; aucune durée de vie n’est déduite du nombre de cycles seul.
          </p>
        </details>
      </section>
      <section className="form-group" data-form-group="matiere" aria-labelledby="group-matiere">
        <h2 id="group-matiere">{CONFIGURATION_GROUPS[1]}</h2>
        {proposedGradeNotice(mechanics.material) && (
          <p className="helper" role="note" data-default-grade>
            {proposedGradeNotice(mechanics.material)}
          </p>
        )}
        <label className="field">
          <span>Nom / nuance renseignée</span>
          <input value={mechanics.material.name} onChange={(e) => nested('material', 'name', e.target.value)} />
        </label>
        <Field
          required
          label="Module d’Young"
          value={mechanics.material.E_MPa}
          unit="MPa"
          onChange={(v) => nested('material', 'E_MPa', v)}
        />
        <Field
          required
          label="Coefficient de Poisson"
          value={mechanics.material.poisson}
          onChange={(v) => nested('material', 'poisson', v)}
        />
        <Field
          required
          label="Masse volumique"
          value={mechanics.material.density_kg_m3}
          unit="kg/m³"
          onChange={(v) => nested('material', 'density_kg_m3', v)}
        />
        <details>
          <summary>Limite élastique</summary>
          <Field
            label="Limite élastique (facultative)"
            value={mechanics.material.yield_strength_MPa ?? NaN}
            unit="MPa"
            min={0.001}
            onChange={(v) => nested('material', 'yield_strength_MPa', Number.isFinite(v) ? v : null)}
          />
          <label className="field">
            <span>Source de la limite (fiche, certificat…)</span>
            <input
              maxLength={2000}
              value={mechanics.material.yield_strength_source ?? ''}
              onChange={(e) => nested('material', 'yield_strength_source', e.target.value || null)}
            />
          </label>
          <div className="form-pair">
            <Field
              label="Épaisseur mini couverte"
              value={mechanics.material.yield_thickness_min_mm ?? NaN}
              unit="mm"
              min={0.001}
              onChange={(v) => nested('material', 'yield_thickness_min_mm', Number.isFinite(v) ? v : null)}
            />
            <Field
              label="Épaisseur maxi couverte"
              value={mechanics.material.yield_thickness_max_mm ?? NaN}
              unit="mm"
              min={0.001}
              onChange={(v) => nested('material', 'yield_thickness_max_mm', Number.isFinite(v) ? v : null)}
            />
          </div>
          <p className="helper">
            Renseigner les quatre champs de résistance ensemble, uniquement avec une donnée applicable à cette tôle. Le
            nom d’un acier ne remplit aucune valeur automatiquement. Hors plage d’épaisseur, la limite ne sera pas
            appliquée.
          </p>
          <button
            className="full"
            onClick={() =>
              mechanical('material', {
                ...mechanics.material,
                yield_strength_MPa: null,
                yield_strength_source: null,
                yield_thickness_min_mm: null,
                yield_thickness_max_mm: null,
              })
            }
          >
            Effacer les données de résistance
          </button>
        </details>
      </section>
      <section className="form-group" data-form-group="calcul" aria-labelledby="group-calcul">
        <h2 id="group-calcul">{CONFIGURATION_GROUPS[4]}</h2>
        <p className="launch-summary" role="status" data-launch-panel={panel}>
          {calculSummary}
        </p>
        <label className="field">
          <span>Solveur explicite</span>
          <select value={solver} onChange={(e) => setSolver(e.target.value)}>
            <option value="aster">Code_Aster · Linux x86</option>
            <option value="calculix">CalculiX</option>
          </select>
        </label>
        <label className="check">
          <input type="checkbox" checked={study} onChange={(e) => setStudy(e.target.checked)} />
          Étude de convergence (3 à 4 niveaux)
        </label>
        <p className="helper">
          {resourceLimitText(
            mechanics.resources.cpus,
            mechanics.resources.memory_mb,
            mechanics.resources.timeout_seconds,
          )}
        </p>
        <IssueNotice issue={runIssue(chosen)} />
        <details>
          <summary>{ADVANCED_CALCUL_LABEL}</summary>
          <Field
            required
            label="Taille de maille initiale"
            value={mechanics.mesh.size_mm}
            unit="mm"
            min={0.01}
            onChange={(v) => mechanical('mesh', resizeMesh(mechanics.mesh, v))}
          />
          <label className="field">
            <span>Préparation du maillage</span>
            <select
              aria-describedby="mesh-preparation-help"
              value={preparation}
              onChange={(e) => {
                const next = e.target.value as 'historical' | 'perforated';
                mechanical('mesh', prepareMesh(mechanics.mesh, next));
                if (next === 'perforated') mechanical('resources', perforatedResources(mechanics.resources));
              }}
            >
              <option value="perforated">Motifs ajourés</option>
              <option value="historical">Historique</option>
              {preparation === 'custom' && (
                <option value="custom" disabled>
                  Personnalisée
                </option>
              )}
            </select>
          </label>
          <p id="mesh-preparation-help" className="helper">
            « Motifs ajourés » affine la maille près des découpes et simplifie leurs contours à 0,05 mm près, pour le
            calcul seulement, avec au moins 4 096 Mio de mémoire. Le dessin et le DXF restent exacts. Enregistrez puis
            recalculez.
          </p>
          <label className="field">
            <span>Préparation des contours</span>
            <select
              aria-describedby="contour-order-help"
              value={mechanics.mesh.contour_order ?? 'source'}
              onChange={(e) => nested('mesh', 'contour_order', e.target.value)}
            >
              <option value="source">Ordre du dessin</option>
              <option value="canonical_v1">Reproductible · essai</option>
            </select>
          </label>
          <p id="contour-order-help" className="helper">
            Le mode reproductible est expérimental : forme et dimensions conservées. Enregistrez puis recalculez ; les
            résultats précédents restent consultables. La convergence reste à vérifier.
          </p>
          <label className="field">
            <span>Résolution Code_Aster</span>
            <select
              aria-label="Résolution Code_Aster"
              value={mechanics.aster_postprocessing ?? 'auto'}
              onChange={(e) => mechanical('aster_postprocessing', e.target.value)}
            >
              <option value="auto">Standard</option>
              <option value="force">Directe renforcée · expérimental</option>
            </select>
          </label>
          <p className="helper">
            Le mode standard contrôle la solution plus sévèrement et accepte des motifs que la résolution directe
            refuse. La directe renforcée reste disponible pour comparer, avec le même maillage.
            {solver === 'calculix' && mechanics.aster_postprocessing === 'force'
              ? ' Sélectionnez Standard pour utiliser CalculiX.'
              : ''}
          </p>
        </details>
        <label className="check">
          <input type="checkbox" checked={reuse} onChange={(e) => setReuse(e.target.checked)} />
          Réutiliser les résultats ou le maillage compatibles
        </label>
        <button
          disabled={!native || busy || !usable || capabilities?.solvers?.[solver]?.available === false}
          onClick={() => calculate(reuse)}
          className="primary full"
        >
          Lancer sur le panneau {panel} →
        </button>
        {native && upright && (
          <>
            <button
              className="full"
              disabled={busy || !eligible || !onStability || capabilities?.solvers?.calculix?.available === false}
              onClick={onStability}
            >
              Étude de stabilité · modes de flambement
            </button>
            <p className="helper">
              {!eligible
                ? 'Sélectionnez un calcul linéaire équilibré de ce panneau dans Résultats, ou lancez le calcul courant.'
                : capabilities?.solvers?.calculix?.available === false
                  ? 'Le solveur CalculiX est indisponible sur cette machine.'
                  : 'CalculiX évalue les modes propres sur le maillage du calcul sélectionné.'}
            </p>
          </>
        )}
        {!usable && <p className="helper">Enregistrez puis analysez la configuration courante avant le calcul.</p>}
      </section>
    </>
  );
}
