const { chromium } = require(process.env.ACIER_PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs');
(async () => {
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', headless: true, args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage({ viewport: { width: 3840, height: 2160 }, deviceScaleFactor: 1 });
    const checks = [], errors = [];
    page.on('pageerror', (error) => errors.push(String(error)));
    const check = (name, condition) => { if (!condition) throw Error(name); checks.push(name); };
    const choose = async (scale) => {
      await page.getByLabel('Taille de l’interface (HDPI)', { exact: true }).selectOption(String(scale));
      await page.waitForFunction((scale) => document.documentElement.dataset.displayScale === String(scale), scale);
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
    };
    const step = (name) => page.getByRole('button', { name, exact: true }).click();
    const rootFont = () => page.evaluate(() => parseFloat(getComputedStyle(document.documentElement).fontSize));
    const overflow = () => page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
    await page.goto('http://127.0.0.1:5173/');
    await page.getByText('Démonstrations et exemples techniques', { exact: true }).click();
    await step('Voir un projet de démonstration');
    await page.locator('.workspace').waitFor();
    const sceneKey = await page.locator('.app').getAttribute('data-scene-key');
    const thickness = await page.locator('.app').getAttribute('data-thickness');
    const baseline = await rootFont();
    check('standard typography uses the existing baseline', Math.abs(baseline - 13) < 0.1);
    const measurements = [];
    for (const scale of [1, 1.5, 2]) {
      await choose(scale);
      const font = await rootFont();
      check(`font at ${scale * 100}% follows the setting`, Math.abs(font - baseline * scale) < 0.1);
      check(`4K view at ${scale * 100}% has no horizontal overflow`, !(await overflow()));
      check(`scene identity at ${scale * 100}% stays unchanged`, await page.locator('.app').getAttribute('data-scene-key') === sceneKey && await page.locator('.app').getAttribute('data-thickness') === thickness);
      measurements.push({ scale, font, viewport: { width: 3840, height: 2160 } });
      await page.screenshot({ path: `docs/verification/implementation-hdpi-2026-10-11/motif-4k-${scale * 100}.png` });
    }
    await step('Découpe');
    check('cutting remains reachable at 200%', await page.locator('.app').getAttribute('data-journey-step') === 'cutting');
    await step('Avancé');
    const mechanics = page.getByRole('menuitem', { name: 'Mécanique', exact: true });
    await mechanics.waitFor({ state: 'visible' });
    check('advanced menu is readable and reachable at 200%', await mechanics.isVisible());
    await mechanics.click();
    check('advanced form remains usable at 200%', await page.locator('[data-form-group="appuis"]').isVisible());
    await step('Dossier atelier');
    check('dossier is readable at 200%', await page.getByLabel('Quantité par panneau', { exact: true }).isVisible() && !(await overflow()));
    await page.screenshot({ path: 'docs/verification/implementation-hdpi-2026-10-11/dossier-4k-200.png' });
    await page.setViewportSize({ width: 1280, height: 720 });
    await page.waitForFunction(() => document.querySelector('.app')?.classList.contains('layout-stacked'));
    check('compact window stacks the enlarged interface', await page.locator('.app').evaluate((node) => node.classList.contains('layout-stacked')));
    check('compact dossier at 200% has no horizontal overflow', !(await overflow()));
    check('compact project title keeps a readable line width', await page.locator('.project-title').evaluate(node => node.getBoundingClientRect().width >= 500));
    await page.screenshot({ path: 'docs/verification/implementation-hdpi-2026-10-11/dossier-compact-200.png' });
    for (const width of [900, 1024, 1920]) {
      await page.setViewportSize({ width, height: 720 });
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      check(`resized dossier at ${width}px and 200% has no horizontal overflow`, !(await overflow()));
    }
    await page.setViewportSize({ width: 1280, height: 720 });
    await page.waitForFunction(() => document.querySelector('.app')?.classList.contains('layout-stacked'));
    await step('Motif');
    await step('Paramètres');
    check('compact drawer keeps fields readable', await page.locator('[role="dialog"] input').first().isVisible());
    await page.keyboard.press('Escape');
    await page.locator('[role="dialog"]').waitFor({ state: 'hidden' });
    check('drawer closes with Escape at 200%', await page.locator('[role="dialog"]:visible').count() === 0);
    await page.reload();
    await page.getByLabel('Taille de l’interface (HDPI)', { exact: true }).waitFor();
    check('display setting survives a reload', await page.getByLabel('Taille de l’interface (HDPI)', { exact: true }).inputValue() === '2' && Math.abs(await rootFont() - 26) < 0.1);
    await choose(1);
    check('standard size is restored', Math.abs(await rootFont() - baseline) < 0.1);
    const denied = await browser.newPage({ viewport: { width: 1440, height: 940 } });
    await denied.addInitScript(() => Object.defineProperty(Storage.prototype, 'setItem', { value() { throw Error('denied test storage'); } }));
    await denied.goto('http://127.0.0.1:5173/');
    await denied.getByLabel('Taille de l’interface (HDPI)', { exact: true }).selectOption('2');
    await denied.getByText('Taille appliquée pour cette session. Le réglage n’a pas pu être enregistré.', { exact: true }).waitFor();
    check('storage refusal still applies the chosen size visibly', await denied.evaluate(() => Math.abs(parseFloat(getComputedStyle(document.documentElement).fontSize) - 26) < 0.1));
    check('no browser error in HDPI scenarios', errors.length === 0);
    const result = { passed: checks.length, checks, measurements, native: false, page_errors: errors, scope: 'actual App at 4K, scaling, compact drawer, advanced form, reload and denied preference write; read-only demonstration, no solver/export' };
    fs.writeFileSync('docs/verification/implementation-hdpi-2026-10-11/browser-checks.json', JSON.stringify(result, null, 2) + '\n');
    console.log(JSON.stringify(result));
  } finally { await browser.close(); }
})().catch((error) => { console.error(error); process.exit(1); });
