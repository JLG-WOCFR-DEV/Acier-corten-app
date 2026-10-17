/** Local browser regression: a detailed 3D view must keep the matching cut plan visible. */
export async function exercisePairedViews() {
  const checks = [];
  const check = (name, value) => {
    if (!value) throw Error(name);
    checks.push(name);
  };
  const tick = () => new Promise((resolve) => requestAnimationFrame(resolve));
  const until = async (read) => {
    for (const deadline = Date.now() + 10000; Date.now() < deadline;) {
      if (read()) return;
      await tick();
    }
    throw Error('Les vues ne sont pas prêtes.');
  };
  const click = async (name) => {
    const button = [...document.querySelectorAll('button')].find((node) => node.textContent.trim() === name);
    check('Commande disponible : ' + name, button && !button.disabled);
    button.click();
    await tick();
  };
  const images = new Set();
  for (const panel of [1, 2, 3]) {
    await click('Dessin 2D');
    await click('Panneau 0' + panel);
    const image = () => document.querySelector(`img[alt="Métal conservé du panneau ${panel}"]`);
    await until(() => image()?.complete && image().naturalWidth > 0);
    images.add(image().src);
    await click('3D · masse & contraintes');
    await until(() => document.querySelector('.view3d') || document.querySelector('.view3d-error'));
    const plan = image();
    const right = document.querySelector('[aria-label="Vue 3D détaillée"]');
    check(`Plan découpé ${panel} conservé en mode 3D`, plan && plan.getBoundingClientRect().height >= 300);
    const leftBox = document.querySelector('[aria-label="Plan 2D avec les découpes"]').getBoundingClientRect();
    const rightBox = right.getBoundingClientRect();
    const area = document.querySelector('.canvas-area').getBoundingClientRect();
    const wide = area.width > 44 * parseFloat(getComputedStyle(document.documentElement).fontSize);
    check(
      `Deux vues lisibles, panneau ${panel}`,
      wide
        ? Math.abs(leftBox.width - rightBox.width) < 2 && leftBox.right <= rightBox.left
        : leftBox.bottom <= rightBox.top,
    );
    const front = [...right.querySelectorAll('button')].find((node) => node.textContent.trim() === 'Face +Z');
    check(`Ouverture de face, panneau ${panel}`, front?.getAttribute('aria-pressed') === 'true');
  }
  check('Chaque panneau conserve sa propre découpe', images.size === 3);
  check('Aucun débordement horizontal', document.documentElement.scrollWidth <= innerWidth);
  return { passed: checks.length, checks, native: false, webgl_render_verified: false };
}
