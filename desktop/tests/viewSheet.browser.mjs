import { assertions, click, enter, until, tick } from './browserHarness.mjs';
export async function exerciseViewSheet() {
  const { fixtureControl: f } = await import('/tests/viewSheet.fixture.tsx');
  const { check, result } = assertions();
  await until(() => document.querySelector('#engine-sheet svg'));
  const root = document.querySelector('#engine-sheet');
  const svg = root.querySelector('svg');
  for (const title of ['Face', 'Dos', 'Dessus', 'Chant gauche', 'Coupe A-A'])
    check('view title: ' + title, svg.textContent.includes(title));
  check(
    'first angle projection symbol is drawn',
    svg.querySelectorAll('.sheet-symbol circle').length === 2 && !!svg.querySelector('.sheet-symbol polygon'),
  );
  check(
    'title block names the project, panel, dimensions, material and projection',
    ['paired-slots', 'Panneau 1 / 3', '900', '1 800', 'Matière', '1ᵉʳ dièdre'].every((text) =>
      svg
        .querySelector('.sheet-cartouche')
        .textContent.replace(/[\u202f\u00a0]/g, ' ')
        .includes(text),
    ),
  );
  const vertical = document.querySelector('#vertical-sheet');
  check(
    'a vertical finding adds section B-B automatically',
    vertical.textContent.includes('Coupe B-B') && vertical.querySelectorAll('input[type=range]').length === 2,
  );
  const slider = root.querySelector('input[type=range]'),
    before = root.querySelector('[role=status]').textContent;
  await enter(slider, Number(slider.max) / 3);
  check(
    'moving the section slider updates the sheet and caption',
    root.querySelector('[role=status]').textContent !== before,
  );
  // Capture the real download boundary, preserving the production SVG export path.
  const originalCreate = URL.createObjectURL,
    originalClick = HTMLAnchorElement.prototype.click;
  const downloads = [];
  URL.createObjectURL = (blob) => {
    downloads.push(blob);
    return originalCreate(blob);
  };
  HTMLAnchorElement.prototype.click = function () {};
  try {
    await click('Exporter la planche en SVG', root);
    await until(() => downloads.length === 1);
    const text = await downloads[0].text();
    const exported = new DOMParser().parseFromString(text, 'image/svg+xml');
    check('SVG export is valid standalone XML', !exported.querySelector('parsererror'));
    check(
      'SVG export has physical A3 dimensions',
      exported.documentElement.getAttribute('width') === '420mm' &&
        exported.documentElement.getAttribute('height')?.endsWith('mm'),
    );
    check(
      'SVG export embeds every used sheet class and has no external app colors',
      [...exported.querySelectorAll('[class]')].every((node) =>
        node
          .getAttribute('class')
          .split(/\s+/)
          .every(
            (name) => name.startsWith('sheet-') && exported.querySelector('style').textContent.includes('.' + name),
          ),
      ) &&
        !text.includes('var(--') &&
        text.length > 2000,
    );
  } finally {
    URL.createObjectURL = originalCreate;
    HTMLAnchorElement.prototype.click = originalClick;
  }
  const originalTheme = document.documentElement.dataset.theme;
  const originalDark = document.documentElement.classList.contains('dark');
  try {
    for (const theme of ['light', 'dark']) {
      document.documentElement.dataset.theme = theme;
      document.documentElement.classList.toggle('dark', theme === 'dark');
      await tick();
      const background = getComputedStyle(root.querySelector('.view-sheet')).backgroundColor;
      const { sheetTextContrast } = await import('./viewSheetContrast.browser.mjs');
      check(
        theme + ' sheet text has AA contrast on its drawing surface',
        [...svg.querySelectorAll('text')].every(
          (node) => sheetTextContrast(getComputedStyle(node).fill, background) >= 4.5,
        ),
      );
      const { auditTextContrast } = await import('./themeContrast.browser.mjs');
      const controls = auditTextContrast(root);
      check(theme + ' sheet controls have AA contrast', controls.checked > 0 && controls.failures.length === 0);
    }
  } finally {
    if (originalTheme === undefined) delete document.documentElement.dataset.theme;
    else document.documentElement.dataset.theme = originalTheme;
    document.documentElement.classList.toggle('dark', originalDark);
  }
  check('no browser or console errors', f.errors.length === 0);
  return result({ scope: 'real ViewSheet DOM, controls, download boundary and light/dark SVG text contrast' });
}
