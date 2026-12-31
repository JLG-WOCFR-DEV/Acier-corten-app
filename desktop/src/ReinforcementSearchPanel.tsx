import { useState } from 'react';
import ProtectedZonesEditor from './ProtectedZonesEditor';
import SolutionCards, { firstShown, solutionTitle } from './SolutionCards';
import type { ProtectedZone } from './protectedZones';
import { findingCodesText } from './journeyMessages';
import { describeSearchCase } from './searchCase';
import './reinforcementSearch.css';
import { decimals, number } from './workbench/display';
import type { Data } from './workbench/types';

type Props = {
  path: string;
  panel: number;
  /** Drawing in force: a search made on another one can be read, not applied. */
  revision: string;
  widthMm: number;
  heightMm: number;
  previewSvg?: string;
  /** Saved project case (config.mechanical) and thickness: what the search calculates. */
  mechanics?: Data;
  thicknessMm: number;
  unsaved: boolean;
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

const STOP_REASONS: Record<string, string> = {
  target_reached: 'flèche visée atteinte au criblage',
  no_gain: 'plus aucun candidat ne gagne 2 %',
  no_candidate: 'plus aucun candidat ne passe les contrôles de découpe',
  max_rounds: 'nombre de tours atteint',
};

const REDUCED: Record<string, string> = {
  memory: 'mémoire libre insuffisante pour plus',
  processors: 'nombre de processeurs',
  unknown_memory: 'mémoire libre inconnue',
};

/** Fewer simultaneous runs only make the search longer: say so, since the wait is what the user notices. */
export function capacityNote(capacity?: Data): string {
  const reduced = (capacity?.batches ?? []).filter((batch: Data) => batch.reduced_by);
  const repeated = capacity?.repeated_alone?.length ?? 0;
  const lowest = reduced.sort((a: Data, b: Data) => a.slots - b.slots)[0];
  return [
    lowest &&
      `Recherche ralentie : ${lowest.slots} calcul${lowest.slots > 1 ? 's' : ''} à la fois au lieu de ${lowest.wanted} (${REDUCED[lowest.reduced_by]}).`,
    repeated > 0 &&
      `${repeated} calcul${repeated > 1 ? 's' : ''} interrompu${repeated > 1 ? 's' : ''} faute de ressources, repris seul${repeated > 1 ? 's' : ''}.`,
    (lowest || repeated > 0) && 'Le choix des renforts n’en dépend pas.',
  ]
    .filter(Boolean)
    .join(' ');
}

/** Screen local bridges, fillets and thickening with the mechanical solver, then verify on finer meshes. */
export default function ReinforcementSearchPanel({
  path,
  panel,
  revision,
  widthMm,
  heightMm,
  previewSvg,
  mechanics,
  thicknessMm,
  unsaved,
  native,
  busy,
  usable,
  perform,
  preserved,
  onPreservedChange,
  onSelectProposal,
  onKeepOriginal,
}: Props) {
  const [target, setTarget] = useState<number>(Number.NaN);
  const [rounds, setRounds] = useState(3);
  const [confirm, setConfirm] = useState(false);
  const [repair, setRepair] = useState(true);
  const [budget, setBudget] = useState<number>(Number.NaN);
  const [longest, setLongest] = useState<number>(Number.NaN);
  const [proposal, setProposal] = useState<Data | null>(null);
  const [shown, setShown] = useState('');
  const show = (value: Data) => {
    setShown(value.id);
    onSelectProposal(value);
  };
  // A result computed with other protected zones no longer describes what the drawing keeps.
  const setPreserved = (zones: ProtectedZone[]) => {
    onPreservedChange(zones);
    setProposal(null);
  };
  const [defaultAccepted, setDefaultAccepted] = useState(false);
  const searchCase = mechanics ? describeSearchCase(mechanics as never, thicknessMm) : null;
  const caseReady = !!searchCase && !unsaved && (!searchCase.isDefault || defaultAccepted);

  async function runSearch() {
    const response = await perform({
      operation: 'search_reinforcements',
      path,
      panel,
      max_rounds: rounds,
      ...(Number.isFinite(target) && target > 0 ? { target_mm: target } : {}),
      ...(Number.isFinite(budget) && budget > 0 ? { max_added_mass_g: budget } : {}),
      ...(Number.isFinite(longest) && longest > 0 ? { max_bridge_length_mm: longest } : {}),
      ...(confirm ? { confirm_mesh_mm: 2 } : {}),
      repair_findings: repair,
      ...(preserved.length ? { preserved_zones: preserved } : {}),
    });
    if (response) {
      setProposal(response);
      show(firstShown(response));
    }
  }

  const search = proposal?.reinforcement_search;
  // Applying a solution, undoing it or any other change makes a new drawing: the engine refuses the older proposals.
  const stale = !!proposal && proposal.base_revision !== revision;
  return (
    <div className="reinforcement-search-panel" data-reinforcement-search="auto">
      <p className="helper">
        Part du point le plus mobile sous le cas mécanique du projet. Chaque tour crible quelques ponts, congés et
        épaississements locaux sur maille de 6 mm et garde le meilleur, avec jusqu’à deux autres solutions au dessin
        différent. Les avertissements de découpe restants sont ensuite corrigés un à un sur chaque solution, sans
        dépasser la flèche admise. Chaque dessin obtenu est recalculé sur maille de 3 mm. Sur un grand panneau, les
        mailles sont élargies pour tenir dans le budget de triangles, et l’écran l’annonce avant le premier calcul.
        Comptez plusieurs minutes : la meilleure piste s’affiche sur le dessin au fil du calcul, et vous pouvez arrêter
        à tout moment. Rien n’est appliqué sans votre accord.
      </p>
      {searchCase && (
        <section className="reinforcement-search-case" aria-label="Cas calculé">
          <dl>
            <dt>Appuis</dt>
            <dd>{searchCase.support}</dd>
            <dt>Charge</dt>
            <dd>{searchCase.loads.join(' · ')}</dd>
            <dt>Épaisseur</dt>
            <dd>{searchCase.thickness}</dd>
          </dl>
          {unsaved ? (
            <p className="helper" role="alert">
              Enregistrez la configuration : la recherche calcule le cas enregistré du projet.
            </p>
          ) : searchCase.isDefault ? (
            <>
              <p className="helper" role="alert">
                Cas par défaut d’un projet neuf : il ne décrit aucune pose réelle. Déclarez les appuis et la charge dans
                la configuration mécanique, ou confirmez ce cas pour une simple comparaison de rigidité.
              </p>
              <label className="check">
                <input
                  type="checkbox"
                  checked={defaultAccepted}
                  onChange={(e) => setDefaultAccepted(e.target.checked)}
                />
                Chercher quand même sur le cas par défaut
              </label>
            </>
          ) : null}
        </section>
      )}
      <label className="field">
        <span>Flèche visée (facultatif)</span>
        <input
          type="number"
          step="any"
          min={0}
          placeholder="mm"
          value={Number.isFinite(target) ? target : ''}
          onChange={(e) => setTarget(e.target.valueAsNumber)}
        />
      </label>
      <label className="field">
        <span>Tours de recherche</span>
        <input
          type="number"
          min={1}
          max={6}
          step={1}
          value={rounds}
          onChange={(e) => setRounds(Math.min(6, Math.max(1, Math.round(e.target.valueAsNumber || 1))))}
        />
      </label>
      <label className="field">
        <span>Masse ajoutée maximale (facultatif)</span>
        <input
          type="number"
          step="any"
          min={0}
          placeholder="g"
          value={Number.isFinite(budget) ? budget : ''}
          onChange={(e) => setBudget(e.target.valueAsNumber)}
        />
      </label>
      <label className="field">
        <span>Longueur maximale d’un pont (facultatif)</span>
        <input
          type="number"
          step="any"
          min={4}
          placeholder="mm"
          value={Number.isFinite(longest) ? longest : ''}
          onChange={(e) => setLongest(e.target.valueAsNumber)}
        />
      </label>
      <label className="check">
        <input type="checkbox" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
        Confirmer aussi sur une maille plus fine (2 mm, ou plus large sur un grand panneau)
      </label>
      <label className="check">
        <input type="checkbox" checked={repair} onChange={(e) => setRepair(e.target.checked)} />
        Corriger aussi les avertissements de découpe (ajour, densité de coupe, cols étroits)
      </label>
      <ProtectedZonesEditor
        zones={preserved}
        widthMm={widthMm}
        heightMm={heightMm}
        previewSvg={previewSvg}
        disabled={busy}
        help="Le contour reste exact dans ces zones, métal et vides compris (par ex. les feuilles). Décalages, congés et épaississements les contournent ; un pont ou un comblement qui les toucherait est écarté."
        onChange={setPreserved}
      />
      <button
        type="button"
        className="full"
        disabled={!native || busy || !usable || !caseReady}
        onClick={() => void runSearch()}
      >
        Chercher des renforts
      </button>
      {search && (
        <section className="reinforcement-search-result" aria-label="Résultat de la recherche de renforts">
          {search.mesh_plan?.adjustments.map((item: Data) => (
            <p className="helper" key={item.stage}>
              {item.message}
            </p>
          ))}
          {search.reused_runs > 0 && (
            <p className="helper">
              {search.reused_runs} calcul{search.reused_runs > 1 ? 's repris' : ' repris'} de la recherche interrompue ;
              la vérification finale est toujours recalculée.
            </p>
          )}
          {capacityNote(search.capacity) && <p className="helper">{capacityNote(search.capacity)}</p>}
          {search.solutions?.length > 1 && (
            <p className="helper">Piste suivie par la recherche : « {solutionTitle(search.solutions[0], 0)} ».</p>
          )}
          {search.verification.map((item: Data) => (
            <p className="helper" key={item.mesh_mm}>
              Maille {number(item.mesh_mm)} mm : {number(item.baseline_mm, 4)} → {number(item.final_mm, 4)} mm (−
              {decimals(item.improvement_percent, 1)} %)
            </p>
          ))}
          <p className="helper">
            {proposal?.parameters.steps.length} renfort{proposal?.parameters.steps.length > 1 ? 's' : ''} · +
            {decimals(search.added_mass_g, 1)} g · arrêt : {STOP_REASONS[search.stop_reason] ?? search.stop_reason}
            {search.meets_target != null && (search.meets_target ? ' · cible tenue' : ' · cible non tenue')}
          </p>
          {search.repair && (
            <p className="helper">
              Constats de découpe : {findingCodesText(search.repair.findings_before)} →{' '}
              {findingCodesText(search.repair.findings_after)} (flèche tenue sous {number(search.repair.allowed_mm, 4)}{' '}
              mm)
            </p>
          )}
          {search.repair?.trimmed_rounds?.length > 0 && (
            <p className="helper">
              Corrections {search.repair.trimmed_rounds.join(', ')} annulées : elles réduisaient un dépassement sans
              lever de constat.
            </p>
          )}
          {proposal && (
            <SolutionCards
              proposal={proposal}
              shown={shown}
              busy={busy}
              onShow={stale ? undefined : show}
              comparator={{ path, panel, native, perform }}
            />
          )}
          <details>
            <summary>Candidats criblés</summary>
            {search.rounds.map((round: Data) => (
              <ol key={round.round} aria-label={`Tour ${round.round}`}>
                {round.candidates.map((item: Data) => (
                  <li key={item.label}>
                    {item.label === round.accepted ? '✔ ' : ''}
                    {item.description} —{' '}
                    {item.max_displacement_mm != null
                      ? `${number(item.max_displacement_mm, 4)} mm`
                      : (item.reason ?? item.status)}
                  </li>
                ))}
              </ol>
            ))}
            {search.repair?.rounds.map((round: Data) => (
              <ol key={`correction-${round.round}`} aria-label={`Correction ${round.round}`}>
                {round.candidates.map((item: Data) => (
                  <li key={item.label}>
                    {item.label === round.accepted ? '✔ ' : ''}
                    {item.description} —{' '}
                    {item.label === round.accepted
                      ? round.findings_after.length
                        ? findingCodesText(round.findings_after)
                        : 'aucun constat restant'
                      : (item.reason ?? item.status)}
                  </li>
                ))}
              </ol>
            ))}
          </details>
          <p className="helper">{search.notice}</p>
          {!stale && (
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
          )}
        </section>
      )}
    </div>
  );
}
