// Run from the repository: node docs/verification/bilan-claude-2026-11-12/reproduce_browser.mjs
// Uses the real React dialog, a delayed transport, a private Vite server and a temporary Chromium profile.
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises';
import { spawn } from 'node:child_process';
import { tmpdir } from 'node:os';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const evidence = dirname(fileURLToPath(import.meta.url));
const repo = resolve(evidence, '../../..');
const { createServer } = await import(resolve(repo, 'desktop/node_modules/vite/dist/node/index.js'));
const stem = `.review-framing-${process.pid}`;
const fixture = resolve(repo, `desktop/tests/${stem}.tsx`);
const html = resolve(repo, `desktop/tests/${stem}.html`);
const profile = await mkdtemp(resolve(tmpdir(), 'acier-review-chrome-'));
let browser, server, ws;
try {
  await writeFile(fixture, await readFile(resolve(evidence, 'framing-probe.tsx')));
  await writeFile(html, `<!doctype html><html lang="fr"><meta charset="utf-8"><title>Review probe</title><div id="root"></div><script type="module" src="./${stem}.tsx"></script></html>`);
  server = await createServer({ root: resolve(repo, 'desktop'), configFile: resolve(repo, 'desktop/vite.config.ts'), server: { port: 5189, strictPort: true, host: '127.0.0.1' }, logLevel: 'error' });
  await server.listen();
  browser = spawn(process.env.CHROMIUM || '/usr/bin/chromium', ['--headless', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' });
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  let port;
  for (let i = 0; i < 300; i++) {
    try { port = (await readFile(resolve(profile, 'DevToolsActivePort'), 'utf8')).split('\n')[0]; break; } catch { await wait(100); }
  }
  if (!port) throw Error('Chromium did not start');
  const pages = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
  ws = new WebSocket(pages.find(page => page.type === 'page').webSocketDebuggerUrl);
  await new Promise(resolve => ws.onopen = resolve);
  let id = 0;
  const pending = new Map();
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (pending.has(message.id)) { pending.get(message.id)(message); pending.delete(message.id); }
  };
  const call = (method, params = {}) => new Promise(resolve => {
    const mine = ++id;
    pending.set(mine, resolve);
    ws.send(JSON.stringify({ id: mine, method, params }));
  });
  await call('Page.navigate', { url: `http://127.0.0.1:5189/tests/${stem}.html` });
  let ready = false;
  for (let i = 0; i < 300; i++) {
    const result = await call('Runtime.evaluate', { expression: 'typeof window.review', returnByValue: true });
    if (result.result?.result?.value === 'function') { ready = true; break; }
    await wait(100);
  }
  if (!ready) throw Error('Review fixture did not mount');
  const result = await call('Runtime.evaluate', { expression: 'window.review()', returnByValue: true, awaitPromise: true });
  if (result.result?.exceptionDetails) throw Error(JSON.stringify(result.result.exceptionDetails));
  console.log(JSON.stringify(result.result.result.value, null, 2));
} finally {
  ws?.close();
  if (browser) {
    const exited = new Promise(resolve => browser.once('exit', resolve));
    browser.kill('SIGTERM');
    await exited;
  }
  await server?.close();
  await Promise.all([rm(fixture, { force: true }), rm(html, { force: true }), rm(profile, { recursive: true, force: true })]);
}
