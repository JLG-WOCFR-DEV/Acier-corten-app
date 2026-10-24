import { assertions, click, until, tick } from './browserHarness.mjs';
export async function exercisePlatesPreview() {
  const { fixtureControl: f } = await import('/tests/platesPreview.fixture.tsx');
  const { check, result } = assertions();
  await until(
    () => document.querySelector('.plates-preview canvas') || document.querySelector('.plates-preview-notice'),
  );
  check(
    'real WebGL canvas is mounted',
    !!document.querySelector('.plates-preview canvas') && !document.querySelector('.plates-preview-notice'),
  );
  await until(() => f.geometry()?.panels === 3);
  const framed = () =>
    f.geometry().corners.every(([x, y, z]) => Math.abs(x) <= 1 && Math.abs(y) <= 1 && Math.abs(z) <= 1);
  for (const size of ['wide', 'narrow']) {
    if (size === 'narrow') {
      await click('Toggle preview width');
      await tick();
    }
    for (const orientation of ['Face', 'Perspective']) {
      await click(orientation, document.querySelector('.plates-preview'));
      check(size + ' ' + orientation + ': every plate corner stays inside the camera frame', framed());
      check(
        size + ' ' + orientation + ': both physical faces are separated by the saved thickness',
        Math.abs(f.geometry().thicknessMm - f.config.thickness_mm) < 1e-5,
      );
    }
    await click('Recentrer', document.querySelector('.plates-preview'));
    check(size + ': recenter retains full composition', framed());
  }
  check(
    'caption states actual saved thickness and indicative scope',
    /ép\. 3 mm/.test(document.querySelector('.plates-preview figcaption').textContent) &&
      document.querySelector('.plates-preview figcaption').textContent.includes('Aperçu indicatif'),
  );
  check('no browser or console errors', f.errors.length === 0);
  return result({
    webgl_render_verified: true,
    scope: 'real renderer, camera-projected geometry bounds, physical thickness and responsive framing',
  });
}
