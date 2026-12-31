import { lazy, Suspense } from 'react';
import { findingCodesText } from './journeyMessages';
import { decimals, number } from './workbench/display';
import type { Data } from './workbench/types';

const MechanicalSolutionsPanel = lazy(() => import('./MechanicalSolutionsPanel'));

const ROLES: Record<string, string> = {
  min_deflection: 'Flèche minimale',
  short_link: 'Liaison courte',
  min_mass: 'Masse ajoutée minimale',
};

/** « Liaison courte et masse ajoutée minimale », or a number when the option holds no record. */
export function solutionTitle(solution: Data, index: number) {
  const names = (solution.roles as string[]).map((role, i) => (i ? ROLES[role].toLowerCase() : ROLES[role]));
  if (!names.length) return `Solution ${index + 1}`;
  return names.length > 1 ? `${names.slice(0, -1).join(', ')} et ${names.at(-1)}` : names[0];
}

type State = 'kept' | 'beaten' | 'excluded';
const ORDER: State[] = ['kept', 'beaten', 'excluded'];
const stateOf = (item: Data): State => (item.excluded.length ? 'excluded' : item.beaten_by.length ? 'beaten' : 'kept');

/** The proposal behind a solution: the search's own for the first, one of its alternatives for the others. */
function proposalOf(proposal: Data, item: Data): Data | undefined {
  if (item.proposal_id) return (proposal.alternatives ?? []).find((other: Data) => other.id === item.proposal_id);
  return item === proposal.reinforcement_search.solutions[0] ? proposal : undefined;
}

/** What to draw first: a compromise no other one beats, rather than the stiffest at any price. */
export function firstShown(proposal: Data): Data {
  const kept = (proposal.reinforcement_search?.solutions ?? []).find((item: Data) => stateOf(item) === 'kept');
  return (kept && proposalOf(proposal, kept)) || proposal;
}

type Props = {
  /** The search's own proposal: the first solution, and the record of all of them. */
  proposal: Data;
  shown: string;
  busy: boolean;
  /** Absent once the drawing has changed since the search: the figures stay to be read, nothing can be applied. */
  onShow?: (proposal: Data) => void;
  comparator: { path: string; panel: number; native: boolean; perform: (payload: Data) => Promise<Data | undefined> };
};

/** Distinct reinforcements side by side: ruled out first, then the compromises no other one beats. */
export default function SolutionCards({ proposal, shown, busy, onShow, comparator }: Props) {
  const search = proposal.reinforcement_search;
  const solutions: Data[] = search.solutions ?? [];
  if (!solutions.length) return null;
  const titles = Object.fromEntries(solutions.map((item, index) => [item.name, solutionTitle(item, index)]));
  const ordered = [...solutions].sort((a, b) => ORDER.indexOf(stateOf(a)) - ORDER.indexOf(stateOf(b)));
  const reference = search.verification.at(-1)?.baseline_mm;
  return (
    <section className="solution-cards" aria-label="Solutions de renfort">
      <h4>{solutions.length > 1 ? `${solutions.length} solutions distinctes` : 'Une seule solution distincte'}</h4>
      {!onShow && (
        <p role="status">
          Le dessin a changé depuis cette recherche. Ces chiffres restent lisibles ; relancez la recherche pour choisir
          une autre solution.
        </p>
      )}
      <p className="helper">
        {onShow ? 'Dessin actuel' : 'Dessin de départ'} : flèche {number(reference)} mm.{' '}
        {solutions.length > 1
          ? `Les autres pistes retenues restent sous ${number(search.alternatives_admitted_mm)} mm au criblage.`
          : 'Aucune autre piste criblée n’apporte assez avec un dessin différent.'}
      </p>
      {ordered.map((item) => {
        const own = proposalOf(proposal, item);
        const state = stateOf(item);
        return (
          <article key={item.name} data-solution={item.name} data-state={state}>
            <h5>{titles[item.name]}</h5>
            <p>{item.descriptions.join(' · ')}</p>
            <dl>
              <dt>Flèche</dt>
              <dd>
                {item.deflection_mm == null
                  ? 'à calculer'
                  : `${number(item.deflection_mm)} mm (${item.improvement_percent >= 0 ? '−' : '+'}${decimals(Math.abs(item.improvement_percent), 1)} %)`}
              </dd>
              <dt>Masse ajoutée</dt>
              <dd>{decimals(item.added_mass_g, 1)} g</dd>
              <dt>Barres visibles</dt>
              <dd>{item.visible_length_mm > 0 ? `${decimals(item.visible_length_mm, 1)} mm` : 'aucune'}</dd>
              <dt>Coupe ajoutée</dt>
              <dd>
                {item.added_cut_mm < 0 ? '−' : ''}
                {decimals(Math.abs(item.added_cut_mm), 0)} mm
              </dd>
              <dt>Constats de découpe</dt>
              <dd>{findingCodesText(item.findings)}</dd>
              <dt>Preuve</dt>
              <dd>
                {item.status === 'calculated'
                  ? `éléments finis, maille ${number(item.mesh_mm)} mm${item.checked_meshes > 1 ? `, ${item.checked_meshes} mailles` : ', une seule maille'}`
                  : 'criblage seul, reste à calculer'}
              </dd>
            </dl>
            {item.excluded.length > 0 && (
              <p className="solution-excluded" role="note">
                Écartée du classement : {item.excluded.join(' ')}
              </p>
            )}
            {item.beaten_by.length > 0 && (
              <p role="note">
                « {titles[item.beaten_by[0]]} » fait aussi bien ou mieux sur chaque critère, la flèche à 1 % près.
              </p>
            )}
            {item.two_people && !item.excluded.length && (
              <p role="note">Tôle trop lourde pour une personne seule, comme le dessin actuel.</p>
            )}
            {own && onShow && (
              <button type="button" disabled={busy} aria-pressed={shown === own.id} onClick={() => onShow(own)}>
                {shown === own.id ? 'Affichée sur le dessin' : 'Voir cette solution'}
              </button>
            )}
          </article>
        );
      })}
      <p className="helper">
        Valeurs du calcul de comparaison, sur le cas enregistré du projet. Après application, relancez le calcul du
        panneau : le résultat sera celui de la géométrie retenue.
      </p>
      <p className="helper">
        Autre voie : une tôle plus épaisse ou un autre montage. Ce sont des estimations de poutre, à ne pas classer avec
        les calculs ci-dessus.
      </p>
      <Suspense fallback={null}>
        <MechanicalSolutionsPanel {...comparator} busy={busy} />
      </Suspense>
    </section>
  );
}
