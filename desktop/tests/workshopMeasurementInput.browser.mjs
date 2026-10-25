import { assertions, button, click, enter, field, until, tick } from './browserHarness.mjs';
export async function exerciseWorkshopMeasurementInput() {
  const { fixtureControl: f } = await import('/tests/workshopMeasurementInput.fixture.tsx');
  const { check, result } = assertions();
  await click('Open measurements');
  await until(() => document.querySelector('.workshop-rule'));
  const rule = (label) =>
    [...document.querySelectorAll('.workshop-rule')].find((node) =>
      node.querySelector('summary').textContent.includes(label),
    );
  const radius = rule('Rayon intérieur minimal');
  radius.open = true;
  await tick();
  check(
    'an empty measurement cannot be declared confirmed',
    field('Statut', radius).querySelector('[value=confirmed]').disabled,
  );
  await enter(field('Rayon intérieur minimal (mm)', radius), 2.5);
  check('numeric entry remains provisional', radius.querySelector('summary').textContent.includes('Provisoire'));
  for (const [name, value] of [
    ['Valeur et domaine', 'Provisional fixture value, never an Oxymax confirmation'],
    ['Source —', 'Synthetic regression input'],
    ['Date de la source', '2026-10-22'],
    ['Confirmée par', 'Fixture operator'],
  ])
    await enter(field(name, radius), value);
  check(
    'a complete synthetic declaration enables confirmation',
    !field('Statut', radius).querySelector('[value=confirmed]').disabled,
  );
  await enter(field('Statut', radius), 'confirmed');
  check(
    'declared confirmation is explicit',
    radius.querySelector('summary').textContent.includes('Confirmation déclarée'),
  );
  await enter(field('Rayon intérieur minimal (mm)', radius), 3);
  check('changing a confirmed number restores provisional status', field('Statut', radius).value === 'provisional');
  await enter(field('Rayon intérieur minimal (mm)', radius), '');
  check(
    'clearing the number disables confirmation',
    field('Statut', radius).querySelector('[value=confirmed]').disabled,
  );
  const sheets = rule('Formats de tôle disponibles');
  sheets.open = true;
  await tick();
  await click('Ajouter un format', sheets);
  check('an incomplete sheet format blocks profile save', button('Enregistrer le profil').disabled);
  await enter(field('Largeur du format 1', sheets), 1250);
  await enter(field('Hauteur du format 1', sheets), 2500);
  await click('Ajouter un format', sheets);
  await enter(field('Largeur du format 2', sheets), 1500);
  await enter(field('Hauteur du format 2', sheets), 3000);
  await click('Retirer le format 1', sheets);
  check(
    'removing a format preserves and renumbers the remaining dimensions',
    field('Largeur du format 1', sheets).value === '1500' && field('Hauteur du format 1', sheets).value === '3000',
  );
  // Restore a valid radius before recording the profile.
  await enter(field('Rayon intérieur minimal (mm)', radius), 3);
  await click('Enregistrer le profil');
  await until(() => f.requests.some((row) => row.operation === 'save_workshop_profile'));
  const saved = f.requests.find((row) => row.operation === 'save_workshop_profile');
  check(
    'save retains typed units and list dimensions',
    saved.profile.rules.inner_radius.measurement.unit === 'mm' &&
      saved.profile.rules.sheet_formats.measurement.formats[0].width_mm === 1500,
  );
  check('saved measurement remains provisional', saved.profile.rules.inner_radius.status === 'provisional');
  // Closing is disabled while the save is in flight.
  await until(() => !button('Fermer')?.disabled, 'save did not finish');
  await click('Fermer');
  check('no browser or console errors', f.errors.length === 0);
  return result({
    scope:
      'real WorkshopProfile and WorkshopMeasurementInput; synthetic numeric and declared-status edits, no native save',
  });
}
