// Octets lus par la page, sans fenêtre : bibliothèque, premier projet de démonstration, puis vues chargées à la demande.
// Usage : node c6-mesurer-chargement.mjs <dossier dist> [captures]   (PLAYWRIGHT = chemin de playwright-core)
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {extname, join, normalize} from 'node:path';

const [dist, shots] = process.argv.slice(2);
const {chromium} = createRequire(import.meta.url)(process.env.PLAYWRIGHT ?? 'playwright-core');
const types = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.json': 'application/json'};
const server = createServer(async (request, response) => {
  const path = normalize(decodeURIComponent(new URL(request.url, 'http://x').pathname));
  try {
    const body = await readFile(join(dist, path === '/' ? 'index.html' : path));
    response.writeHead(200, {'content-type': types[extname(path === '/' ? '.html' : path) || '.html'] ?? 'application/octet-stream'}).end(body);
  } catch {
    response.writeHead(404).end();
  }
}).listen(0, '127.0.0.1');
await new Promise((done) => server.on('listening', done));
const browser = await chromium.launch({headless: true});
const page = await browser.newPage({viewport: {width: 1440, height: 940}});
const errors = [];
page.on('pageerror', (error) => errors.push(String(error)));
let seen = [];
let last = 0;
page.on('response', (response) => (last = performance.now()) && seen.push(response.body().then((body) => ({url: new URL(response.url()).pathname, bytes: body.length, status: response.status()}), () => null)));
async function stage(name, action, ready) {
  seen = [];
  const start = performance.now();
  await action();
  await page.waitForFunction(ready, undefined, {timeout: 30000});
  const ms = Math.round(performance.now() - start);
  // `networkidle` ne vaut qu’une fois par page : attendre une seconde sans réponse.
  do await page.waitForTimeout(250);
  while (performance.now() - last < 1000);
  const files = (await Promise.all(seen)).filter(Boolean);
  const sum = (extension) => files.filter((file) => file.url.endsWith(extension)).reduce((total, file) => total + file.bytes, 0);
  if (shots) await page.screenshot({path: join(shots, name + '.png')});
  return {ms, requetes: files.length, js: sum('.js'), css: sum('.css'), svg: sum('.svg'), json: sum('.json'),
    total: files.reduce((total, file) => total + file.bytes, 0), scripts: files.filter((file) => file.url.endsWith('.js')).length,
    absents: files.filter((file) => file.status !== 200).map((file) => file.url)};
}
const click = (name) => page.getByRole('button', {name, exact: false}).first().click();
const result = {};
result.bibliotheque = await stage('bibliotheque', () => page.goto(`http://127.0.0.1:${server.address().port}/`), () => document.querySelector('.motif-card'));
await page.locator('summary', {hasText: 'Démonstrations et exemples techniques'}).click();
result.projet = await stage('projet', () => click('Voir un projet de démonstration'), () => document.querySelector('.workspace'));
result.dossier = await stage('dossier', () => click('Dossier atelier'), () => document.getElementById('dossier-title'));
result.vue3d = await stage('vue3d', async () => {
  await click('Motif');
  await click('3D · masse & contraintes');
}, () => document.querySelector('.view3d-canvas canvas'));
// Une autre page : la fin de la galerie doit se remplir au défilement, et l’étude enregistrée s’ouvrir.
await page.goto(page.url());
await page.waitForSelector('.motif-card');
result.fin_galerie = await stage('fin-galerie', () => page.locator('.motif-card').last().scrollIntoViewIfNeeded(),
  () => [...document.querySelectorAll('.motif-card img')].at(-1).naturalWidth > 0);
await page.locator('summary', {hasText: 'Démonstrations et exemples techniques'}).click();
result.etude = await stage('etude', () => click('Bambou renforcé · matière et debug 3D'), () => document.querySelector('.study-preview canvas'));
result.erreurs = errors;
console.log(JSON.stringify(result, null, 1));
await browser.close();
server.close();
