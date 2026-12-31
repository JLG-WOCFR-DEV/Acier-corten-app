// 30 cycles ouvrir un projet, le voir en 3D, changer de matière et d’ambiance, fermer. Chromium sans fenêtre, carte graphique réelle.
// Usage : node c8-mesurer-cycles.mjs <dossier dist> [cycles] [non : sans forcer le ramasse-miettes]   (PLAYWRIGHT = chemin de playwright-core)
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { readFileSync, readdirSync } from 'node:fs';
import { createRequire } from 'node:module';
import { extname, join, normalize } from 'node:path';
import { sonde } from './c8-sonde.mjs';

const [dist, cycles = 30, collectArgument = 'oui'] = process.argv.slice(2);
const collect = collectArgument !== 'non';
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT ?? 'playwright-core');
const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml' };
const server = createServer(async (request, response) => {
  const path = normalize(decodeURIComponent(new URL(request.url, 'http://x').pathname));
  try {
    const body = await readFile(join(dist, path === '/' ? 'index.html' : path));
    response
      .writeHead(200, {
        'content-type': types[extname(path === '/' ? 'index.html' : path)] ?? 'application/octet-stream',
      })
      .end(body);
  } catch {
    response.writeHead(404).end();
  }
}).listen(0, '127.0.0.1');
await new Promise((done) => server.on('listening', done));
const browser = await chromium.launch({
  headless: true,
  args: [
    '--enable-unsafe-webgpu',
    '--ignore-gpu-blocklist',
    '--enable-features=Vulkan,VulkanFromANGLE,DefaultANGLEVulkan',
    '--use-angle=vulkan',
  ],
});
const page = await browser.newPage({ viewport: { width: 1440, height: 940 } });
const errors = [];
page.on('pageerror', (error) => errors.push(String(error)));
page.on('console', (message) => ['error', 'warning'].includes(message.type()) && errors.push(message.text()));
await page.addInitScript(sonde);
const cdp = await page.context().newCDPSession(page);
await cdp.send('Performance.enable');
const system = await (await browser.newBrowserCDPSession()).send('SystemInfo.getProcessInfo');
const rss = (type) => {
  const process = system.processInfo.find((info) => info.type === type);
  if (!process) return null;
  try {
    return Math.round(+readFileSync(`/proc/${process.id}/status`, 'utf8').match(/VmRSS:\s+(\d+)/)[1] / 1024);
  } catch {
    return null;
  }
};
async function sample() {
  await page.waitForTimeout(400);
  // Avant le ramasse-miettes : ce que la page garde vraiment pendant l’usage. Après : ce qui ne partirait jamais.
  const used = await page.evaluate(() => window.__sonde.read());
  if (collect) await cdp.send('HeapProfiler.collectGarbage');
  if (collect) await cdp.send('HeapProfiler.collectGarbage');
  const seen = { ...used, apres_ramassage: collect ? await page.evaluate(() => window.__sonde.read()) : undefined };
  const { metrics } = await cdp.send('Performance.getMetrics');
  const heap = await cdp.send('Runtime.getHeapUsage');
  const metric = (name) => metrics.find((item) => item.name === name)?.value;
  return {
    ...seen,
    memoire_js_mo: +(heap.usedSize / 1e6).toFixed(2),
    memoire_tableaux_mo: +((heap.backingStorageSize ?? 0) / 1e6).toFixed(2),
    noeuds: metric('Nodes'),
    abonnements_page: metric('JSEventListeners'),
    gpu_rss_mo: rss('GPU'),
  };
}
// `locator().waitFor()` et non `waitForSelector()`, qui garde une référence sur l’élément et fabrique une fuite.
const click = (name) => page.getByRole('button', { name, exact: false }).first().click();
await page.goto(`http://127.0.0.1:${server.address().port}/`);
await page.locator('.motif-card').first().waitFor();
const out = { rendu: '', cycles: [], matieres_ms: {} };
async function openPlate() {
  const demos = page.locator('summary', { hasText: 'Démonstrations et exemples techniques' });
  if (!(await page.getByRole('button', { name: 'Voir un projet de démonstration' }).isVisible())) await demos.click();
  await click('Voir un projet de démonstration');
  await page.locator('.workspace').first().waitFor();
  await page.locator('.plates-preview-canvas canvas').first().waitFor();
  await click('Motif');
  await click('3D · masse & contraintes');
  await page.locator('.view3d-canvas canvas').first().waitFor();
  await page.evaluate(() => document.querySelectorAll('.view3d details').forEach((item) => (item.open = true)));
  const family = page.getByLabel('Matière de l’aperçu');
  await family.waitFor();
  const field = page.getByLabel('Champ 3D');
  if (await field.count()) await field.selectOption('metal');
  return family;
}
for (let cycle = 1; cycle <= +cycles; cycle++) {
  const family = await openPlate();
  const options = await family.locator('option').evaluateAll((all) => all.map((option) => option.value));
  await page.waitForTimeout(600);
  await page.evaluate(() => window.__sonde.read());
  for (const value of [...options.slice(1), options[0]]) {
    const ms = await family.evaluate(async (select, value) => {
      const started = performance.now();
      Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(select, value);
      select.dispatchEvent(new Event('change', { bubbles: true }));
      // Le temps passé sur la page, jusqu’à la première image : la composition des scans suit, dans son worker.
      await new Promise((done) => requestAnimationFrame(() => setTimeout(done)));
      return performance.now() - started;
    }, value);
    (out.matieres_ms[value] ??= []).push(Math.round(ms));
    await page.waitForTimeout(500);
  }
  await page.getByLabel('Ambiance 3D').selectOption('garden');
  await page.waitForTimeout(700);
  await page.getByLabel('Ambiance 3D').selectOption('studio');
  await page.waitForTimeout(700);
  if (!out.rendu)
    out.rendu = await page.evaluate(() => {
      const gl = document.querySelector('.view3d-canvas canvas').getContext('webgl2');
      return gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL);
    });
  const open = await sample();
  await click('Bibliothèque');
  await page.locator('.motif-card').first().waitFor();
  const closed = await sample();
  out.cycles.push({ cycle, ouvert: open, ferme: closed });
  if (cycle === 1 || cycle % 5 === 0)
    for (const [name, x] of Object.entries({ open, closed }))
      console.error(
        cycle,
        name,
        x.contextes,
        'contextes',
        x.contextes_hors_page,
        'hors page',
        x.textures,
        'textures',
        x.tampons,
        'tampons',
        x.noeuds,
        'nœuds',
        x.abonnements_page,
        'abonnements',
        x.memoire_js_mo,
        '+',
        x.memoire_tableaux_mo,
        'Mo',
        x.gpu_rss_mo,
        'Mo GPU',
      );
}
// Une seule vue, laissée ouverte : ce que chaque changement de matière laisse derrière lui.
out.meme_vue = [];
const family = await openPlate();
const [project, ...others] = await family.locator('option').evaluateAll((all) => all.map((option) => option.value));
await page.waitForTimeout(1500);
for (let change = 0; change <= 40; change++) {
  if (change) {
    await family.selectOption(change % 2 ? others[((change - 1) / 2) % others.length] : project);
    await page.waitForTimeout(450);
  }
  if (change % 10 === 0) {
    const seen = await sample();
    out.meme_vue.push({ changements: change, ...seen });
    console.error(
      'même vue',
      change,
      seen.textures,
      'textures',
      seen.memoire_js_mo,
      '+',
      seen.memoire_tableaux_mo,
      'Mo',
    );
  }
}
out.abonnements = await page.evaluate(() => window.__sonde.listeners());
out.erreurs = [...new Set(errors)];
console.log(JSON.stringify(out, null, 1));
await browser.close();
server.close();
