import { assertions, button, click, enter, field, until } from './browserHarness.mjs';
/** Runs on tests/privacyNeed.fixture.html, with a simulated engine. */
export async function exercisePrivacyNeed() {
  const { fixtureControl: f } = await import('/tests/privacyNeed.fixture.tsx');
  const { check, result } = assertions();
  let root = document.querySelector('.privacy-sightlines');
  const rows = () => [...root.querySelectorAll('fieldset')],
    measured = () => root.querySelector('.privacy-measured'),
    note = () => root.querySelector('#privacy-need-note').textContent,
    run = () => button('Mesurer et enregistrer', root);
  check('one situation without a limit, ready to measure', rows().length === 1 && !run().disabled && !measured());
  await click('Mesurer et enregistrer', root);
  await until(measured);
  check('a measurement without a limit concludes nothing', measured().dataset.privacyVerdict === 'undefined');
  check('it says what is missing', measured().textContent.includes('Mesuré, objectif non défini'));

  await enter(field('Part visible acceptée', rows()[0]), 'at_most');
  check('a chosen limit waits for its value', run().disabled && note().includes('part visible limite'));
  await enter(field('% de la cible', rows()[0]), 30);
  check('an unmeasured change is said', !run().disabled && note().includes('mesurez à nouveau'));

  await enter(field('Ajouter une situation', root), 'passing_by');
  check('the keyboard goes on in the added situation', rows()[1]?.contains(document.activeElement));
  check('the list is ready for another one', field('Ajouter une situation', root).value === '');
  await enter(field('Part visible acceptée', rows()[1]), 'at_most');
  await enter(field('% de la cible', rows()[1]), 30);
  await enter(field('Tolérance', rows()[1]), 2);
  await click('Mesurer et enregistrer', root);
  await until(() => f.requests.length === 2);
  const sent = f.requests[1];
  check(
    'both situations and their limits are sent',
    sent.situations.map((row) => row.limit.visible_percent).join() === '30,30',
  );
  check('the post keeps its width', sent.post_width_mm === 40);
  await until(() => measured().dataset.privacyVerdict === 'missed');
  check('the measured list is the recorded one', note().includes('enregistrées avec la mesure'));
  const lines = [...measured().querySelectorAll('tbody tr')].map((row) => row.textContent);
  check('each situation has its own verdict', lines[0].includes('Besoin tenu') && lines[1].includes('Besoin non tenu'));
  check(
    'the least favourable one is named',
    !lines[0].includes('moins favorable') && lines[1].includes('moins favorable'),
  );
  check('where the passage shows most is said', lines[1].includes('1,2 m vers la droite'));
  check(
    'the leak of the joint is said',
    measured().textContent.includes('Les joints ouverts laissent voir la cible dans une situation'),
  );

  await enter(field('Situation', rows()[1]), rows()[0].querySelector('input').value);
  check('two situations of one name are refused', run().disabled && note().includes('portent le nom'));
  rows()[1].querySelector('button').click();
  await until(() => rows().length === 1);
  check('a single situation cannot be removed', !rows()[0].querySelector('button'));
  await enter(field('Situation', rows()[0]), 'Rue');
  await click('Toggle screen');
  await click('Toggle screen');
  root = document.querySelector('.privacy-sightlines');
  check('what was typed comes back with the screen', rows()[0].querySelector('input').value === 'Rue');
  await click('Toggle dirty');
  await until(() => run().disabled);
  check('a panel not analysed is not measured', note().includes('analysez le panneau'));
  await click('Toggle dirty');
  check('no browser or console errors', f.errors.length === 0);
  return result();
}
