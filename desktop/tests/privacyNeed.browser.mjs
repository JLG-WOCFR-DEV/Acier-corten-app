import { found, incompatible, limited } from './densificationFixture.mjs';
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

  const variants = () => root.querySelector('.privacy-variants');
  check('the need not held offers to densify, and has changed nothing', variants() && !f.variants.length);
  f.answer = limited;
  await click('Chercher où densifier', variants());
  await until(() => variants().textContent.includes('l’implantation est en cause'));
  check('the limit is named, without a variant', !variants().querySelector('[data-variant]'));
  await click('Revoir l’implantation', variants());
  check('it leads to the post that closes the joint', document.activeElement === field('Largeur des poteaux', root));
  f.answer = incompatible;
  await click('Chercher de nouveau', variants());
  await until(() => variants().querySelector('[data-variant]'));
  check(
    'a rule broken by every way is said on each card, and leads back to the installation',
    variants().querySelectorAll('[data-variant] [data-blocking]').length === 2 &&
      variants().textContent.includes('les règles sont incompatibles') &&
      !!button('Revoir l’implantation', variants()),
  );
  f.answer = found;
  await click('Chercher de nouveau', variants());
  await until(() => !button('Revoir l’implantation', variants()));
  const cards = [...variants().querySelectorAll('[data-variant]')].map((card) => card.textContent.replace(/\s/g, ' '));
  check('mass, cut and view are given by variant', /\+0,92 kg.*−1,24 m.*25,0 % → 14,8 %/.test(cards[0]));
  check(
    'what the workshop must look at is said',
    cards[1].includes('Ouverture étroite') && !cards[0].includes('atelier'),
  );
  check('the way that does not suffice says why', variants().textContent.includes('ne suffisent pas'));
  await enter(field('% de la cible', rows()[1]), 35);
  check('a changed need is measured before', button('Appliquer « Ajouter des barres »', variants()).disabled);
  await enter(field('% de la cible', rows()[1]), 30);
  await click('Appliquer « Ajouter des barres »', variants());
  await until(() => !variants());
  const applied = f.variants.at(-1);
  check(
    'the chosen variant is applied to the drawing it was made for, with the protected zones',
    applied.kind === 'bars' && applied.expected_revision === 'rev-1' && applied.preserved_zones.length === 1,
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
