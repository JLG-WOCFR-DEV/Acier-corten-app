import { assertions, button, click, enter, until } from './browserHarness.mjs';
/** Runs on tests/screenBoundary.fixture.html: one part fails, then the whole window. */
export async function exerciseScreenBoundary() {
  const { check, result } = assertions();
  const alert = () => document.querySelector('[role="alert"]');
  const quantity = () => document.querySelector('label input');
  await enter(quantity(), '7');
  await click('Dossier');
  await until(alert);
  check('a failed part says so', alert().textContent.includes('Cette partie n’a pas pu être affichée'));
  check('and says what is safe', alert().textContent.includes('Vos projets enregistrés ne sont pas touchés'));
  check('the reason can be read', alert().querySelector('pre').textContent === 'TypeError : partie interrompue');
  check('what is typed beside it stays', quantity().value === '7');
  await click('Réessayer');
  await until(alert);
  check('trying again on the same failure keeps the message', !!alert());
  await click('Motif');
  await until(() => !alert());
  check('another step is displayed', document.querySelector('[role="status"]').textContent === 'Motif affiché');
  await click('Dossier');
  await until(alert);
  window.repaired = true;
  await click('Réessayer');
  await until(() => !alert());
  check('a passing failure recovers', document.body.textContent.includes('Partie rétablie'));

  window.repaired = false;
  await click('Tout interrompre');
  await until(alert);
  check('the window is never empty', alert().textContent.includes('L’affichage s’est interrompu'));
  check('it can be reloaded', !button('Recharger l’application').disabled);
  const box = alert().getBoundingClientRect();
  check('the message is in sight', box.top >= 0 && box.bottom <= innerHeight && box.width > 300);
  return result();
}
