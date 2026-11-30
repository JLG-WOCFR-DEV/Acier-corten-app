import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { mkdtemp, readFile, rm, mkdir, writeFile } from 'node:fs/promises';
import { spawn } from 'node:child_process';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createServer } from 'vite';

const chromium = process.env.CHROMIUM ?? ['/usr/bin/chromium', '/usr/bin/chromium-browser'].find(existsSync);
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const webgl = process.env.ACIER_WEIGHT_WEBGL === '1';
test(
  `catalogue opens a real motif, recalculates weight and supports, and renders ${webgl ? 'with' : 'without'} WebGL`,
  { timeout: 180000, skip: chromium ? false : 'Chromium absent' },
  async () => {
    const desktop = fileURLToPath(new URL('../', import.meta.url));
    const shortTmp = process.platform === 'linux' && tmpdir().length > 40 && existsSync('/tmp') ? '/tmp' : tmpdir();
    const profile = await mkdtemp(resolve(shortTmp, 'acier-weight-'));
    let server, browser, ws;
    try {
      server = await createServer({
        root: desktop,
        configFile: resolve(desktop, 'vite.config.ts'),
        server: { port: 0, host: '127.0.0.1' },
        logLevel: 'error',
      });
      await server.listen();
      const vitePort = server.httpServer.address().port;
      browser = spawn(
        chromium,
        [
          '--headless',
          '--no-sandbox',
          ...(webgl
            ? ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']
            : ['--disable-gpu', '--disable-software-rasterizer']),
          '--disable-dev-shm-usage',
          '--remote-debugging-port=0',
          `--user-data-dir=${profile}`,
          'about:blank',
        ],
        { stdio: 'ignore', env: { ...process.env, TMPDIR: shortTmp } },
      );
      let port;
      for (let i = 0; i < 100; i++) {
        if (browser.exitCode !== null) break;
        try {
          port = (await readFile(resolve(profile, 'DevToolsActivePort'), 'utf8')).split('\n')[0];
          break;
        } catch {
          await pause(100);
        }
      }
      assert.ok(port, `Chromium starts (exit=${browser.exitCode})`);
      const pages = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
      ws = new WebSocket(pages.find((p) => p.type === 'page').webSocketDebuggerUrl);
      await new Promise((resolve, reject) => {
        ws.onopen = resolve;
        ws.onerror = reject;
      });
      let id = 0;
      const pending = new Map(),
        errors = [];
      const rejectPending = (reason) => {
        for (const [, reject] of pending.values()) reject(reason);
        pending.clear();
      };
      ws.onclose = () => rejectPending(new Error('Chromium DevTools socket closed'));
      ws.onerror = () => rejectPending(new Error('Chromium DevTools socket error'));
      ws.onmessage = (e) => {
        const m = JSON.parse(e.data);
        if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails);
        if (pending.has(m.id)) {
          pending.get(m.id)[0](m);
          pending.delete(m.id);
        }
      };
      const call = (method, params = {}) =>
        new Promise((resolve, reject) => {
          if (ws.readyState !== WebSocket.OPEN) {
            reject(new Error('Chromium DevTools socket not open'));
            return;
          }
          const mine = ++id;
          pending.set(mine, [resolve, reject]);
          ws.send(JSON.stringify({ id: mine, method, params }));
        });
      const evaluate = async (expression) => {
        const r = await call('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
        assert.equal(r.error, undefined, JSON.stringify(r.error));
        assert.equal(r.result?.exceptionDetails, undefined, JSON.stringify(r.result?.exceptionDetails));
        return r.result.result?.value;
      };
      const until = async (expression, timeout = 20000) => {
        for (let i = 0; i < timeout / 100; i++) {
          if (await evaluate(`!!(${expression})`)) return;
          await pause(100);
        }
        assert.fail(`Timed out: ${expression}; ${JSON.stringify(errors)}`);
      };
      await call('Runtime.enable');
      await call('Emulation.setDeviceMetricsOverride', {
        width: 1360,
        height: 1000,
        deviceScaleFactor: 1,
        mobile: false,
      });
      await call('Page.navigate', { url: process.env.ACIER_WEIGHT_BASE_URL ?? `http://127.0.0.1:${vitePort}/` });
      await until(`document.querySelectorAll('.motif-card').length===23`);
      const catalog = JSON.parse(await readFile(resolve(desktop, '../src/oxypanel/data/motifs/catalog.json'), 'utf8'));
      const title = catalog.entries.find((r) => r.id === 'atelier-ramures').title;
      await evaluate(
        `Array.from(document.querySelectorAll('.motif-card')).find(c=>c.querySelector('h2').textContent===${JSON.stringify(title)}).querySelector('[data-action="use"]').click()`,
      );
      await until(
        `document.querySelector('[data-weight-displacement]')?.textContent !== undefined && document.querySelector('[data-weight-displacement]').textContent !== '— mm'`,
      );
      await until(`document.querySelector('[data-nonlinear-status="complete"]')`, 90000);
      assert.match(await evaluate('document.body.innerText'), /Cycle poids propre → décharge terminé/);
      assert.equal(await evaluate(`document.querySelector('[data-permanent-displacement]').textContent`), '0 mm');
      await evaluate(
        `Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='Après décharge · permanente').click()`,
      );
      await until(`document.querySelector('[data-weight-displacement]').textContent==='0 mm'`);
      await until(
        webgl
          ? `document.querySelector('.view3d-canvas canvas')`
          : `document.querySelector('canvas[aria-label*="sans WebGL"]')`,
      );
      if (webgl) {
        const scope = '.view3d-scope:popover-open';
        assert.equal(await evaluate(`document.querySelector('.view3d-advanced').open`), false);
        await evaluate(`document.querySelector('.view3d-header [popovertarget]').click()`);
        await until(`document.querySelector('${scope}')`);
        assert.match(await evaluate(`document.querySelector('${scope}').innerText`), /Calcul et déplacements/);
        await evaluate(`document.querySelector('${scope} [popovertargetaction="hide"]').click()`);
        await until(`!document.querySelector('${scope}')`);
        await evaluate(`document.querySelector('.view3d-advanced > summary').click()`);
        await until(`document.querySelector('.view3d-advanced').open`);
        for (const value of ['stress', 'metal']) {
          await evaluate(
            `(()=>{const el=document.querySelector('[aria-label="Champ 3D"]');el.value='${value}';el.dispatchEvent(new Event('change',{bubbles:true}));})()`,
          );
          await until(`document.querySelector('[aria-label="Champ 3D"]').value === '${value}'`);
        }
      }
      assert.equal(await evaluate(`document.querySelector('.study-preview-info h1').textContent`), title);
      const edit = async (label, value) =>
        evaluate(`(()=>{const el=document.querySelector('[aria-label="${label}"]');
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,${JSON.stringify(value)});el.dispatchEvent(new Event('input',{bubbles:true}));})()`);
      const recalc = () =>
        evaluate(
          `Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='Recalculer le poids propre').click()`,
        );
      const displacement = () =>
        evaluate(
          `Number(document.querySelector('[data-weight-displacement]').textContent.replace(/[^0-9,.-]/g,'').replace(',','.'))`,
        );
      await evaluate(
        `(()=>{const el=document.querySelector('[aria-label="Modèle de calcul"]');el.value='linear';el.dispatchEvent(new Event('change',{bubbles:true}));})()`,
      );
      await edit('Inclinaison du panneau', '90');
      await recalc();
      await until(`document.querySelector('[data-weight-revision="1"]') && document.querySelector('[data-weight-displacement]')`);
      const first = await displacement();
      assert.ok(first > 0);
      await edit('Épaisseur pour le poids propre', '6');
      assert.match(await evaluate('document.body.innerText'), /Réglages modifiés/);
      assert.equal(await displacement(), first, 'stale results stay identified until explicit recalculation');
      await recalc();
      await until(`document.querySelector('[data-weight-revision="2"]') && document.querySelector('[data-weight-displacement]')`);
      const thick = await displacement();
      assert.ok(Math.abs(thick * 4 - first) < 0.001 * Math.max(1, first));
      await evaluate(
        `(()=>{const el=document.querySelector('[aria-label="Appuis du poids propre"]');el.value='clamped_perimeter';el.dispatchEvent(new Event('change',{bubbles:true}));})()`,
      );
      await recalc();
      await until(`document.querySelector('[data-weight-revision="3"]') && document.querySelector('[data-weight-displacement]')`);
      assert.ok((await displacement()) < thick, 'perimeter clamping reduces normal displacement');
      if (process.env.ACIER_WEIGHT_BASE_URL) {
        const manifest = JSON.parse(
          await readFile(
            resolve(desktop, '../docs/verification/gpt-site-poids-propre-2026-11-16/catalogue.json'),
            'utf8',
          ),
        );
        const checks = [];
        for (const id of ['atelier-canopee-lattes', 'preset-island']) {
          const check = await evaluate(
            `(async()=>{const r=await fetch('/browser-mechanics/${id}.json.gz');let b=await r.arrayBuffer();const encodedBytes=b.byteLength;if(new Uint8Array(b)[0]===31){b=await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()}return {id:'${id}',status:r.status,encodedBytes,bytes:b.byteLength,sha256:Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),x=>x.toString(16).padStart(2,'0')).join('')}})()`,
          );
          assert.equal(check.status, 200);
          assert.equal(check.sha256, manifest.models.find((m) => m.id === id).sha256);
          checks.push(check);
        }
        if (process.env.ACIER_WEIGHT_QA_DIR) {
          await mkdir(process.env.ACIER_WEIGHT_QA_DIR, { recursive: true });
          await writeFile(
            resolve(process.env.ACIER_WEIGHT_QA_DIR, 'live-assets.json'),
            JSON.stringify(checks, null, 2),
          );
        }
      }
      if (webgl)
        assert.equal(
          await evaluate(
            `!!document.querySelector('.view3d-canvas canvas').getContext('webgl2') && !document.querySelector('.view3d-canvas canvas').getContext('webgl2').isContextLost()`,
          ),
          true,
        );
      else {
        const pixelCount = await evaluate(
          `(()=>{const c=document.querySelector('canvas[aria-label*="sans WebGL"]'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=0;i<d.length;i+=4)if(d[i]>60&&d[i]>d[i+2])n++;return n;})()`,
        );
        assert.ok(pixelCount > 1000, 'the real metal surface has been painted');
      }
      if (process.env.ACIER_WEIGHT_QA_DIR) {
        await mkdir(process.env.ACIER_WEIGHT_QA_DIR, { recursive: true });
        const shot = await call('Page.captureScreenshot', { format: 'png' });
        await writeFile(
          resolve(process.env.ACIER_WEIGHT_QA_DIR, webgl ? 'browser-self-weight-webgl.png' : 'browser-self-weight.png'),
          Buffer.from(shot.result.data, 'base64'),
        );
      }
      // Exercise real material inputs and the residual 3D field, not only an elastic zero.
      await evaluate(
        `(()=>{const el=document.querySelector('[aria-label="Modèle de calcul"]');el.value='nonlinear';el.dispatchEvent(new Event('change',{bubbles:true}));})()`,
      );
      await edit('Épaisseur pour le poids propre', '12');
      await edit('Limite élastique', '50');
      await evaluate(
        `(()=>{const el=document.querySelector('[aria-label="Appuis du poids propre"]');el.value='clamped_bottom';el.dispatchEvent(new Event('change',{bubbles:true}));})()`,
      );
      await recalc();
      await until(`Array.from(document.querySelectorAll('button')).some(b=>b.textContent==='Annuler le calcul')`);
      await evaluate(
        `Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='Annuler le calcul').click()`,
      );
      await until(`document.body.innerText.includes('Calcul annulé')`);
      await recalc();
      await until(`document.querySelector('[data-nonlinear-status="complete"]')`, 90000);
      const residual = await evaluate(
        `Number(document.querySelector('[data-permanent-displacement]').textContent.replace(/[^0-9,.-]/g,'').replace(',','.'))`,
      );
      assert.ok(
        residual > 10 && residual < 20,
        'plastic residual is computed under the deliberately low synthetic yield strength',
      );
      await evaluate(
        `Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='Après décharge · permanente').click()`,
      );
      await until(
        `document.querySelector('[data-weight-displacement]').textContent===document.querySelector('[data-permanent-displacement]').textContent`,
      );
      await edit('Amplification du poids propre', '5');
      if (process.env.ACIER_WEIGHT_QA_DIR) {
        await evaluate(`document.querySelector('.weight-nonlinear-result').scrollIntoView({block:'start'})`);
        const shot = await call('Page.captureScreenshot', { format: 'png' });
        await writeFile(
          resolve(process.env.ACIER_WEIGHT_QA_DIR, `browser-nonlinear-residual${webgl ? '-webgl' : ''}.png`),
          Buffer.from(shot.result.data, 'base64'),
        );
      }
      await call('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
      await evaluate(`document.querySelector('.weight-scene').scrollIntoView({block:'start'})`);
      await until(`document.querySelector('.weight-scene').getBoundingClientRect().top < 400`);
      assert.equal(
        await evaluate('document.documentElement.scrollWidth <= 390'),
        true,
        'mobile has no horizontal clipping',
      );
      if (process.env.ACIER_WEIGHT_QA_DIR) {
        const shot = await call('Page.captureScreenshot', { format: 'png' });
        await writeFile(
          resolve(
            process.env.ACIER_WEIGHT_QA_DIR,
            webgl ? 'browser-self-weight-webgl-mobile.png' : 'browser-self-weight-mobile.png',
          ),
          Buffer.from(shot.result.data, 'base64'),
        );
      }
      await edit('Épaisseur pour le poids propre', '0');
      assert.equal(
        await evaluate(
          `Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='Recalculer le poids propre').disabled`,
        ),
        true,
      );
      await evaluate(
        `Array.from(document.querySelectorAll('button')).find(b=>b.textContent==='Retour à la bibliothèque').click()`,
      );
      await until(`document.querySelectorAll('.motif-card').length===23`);
      assert.deepEqual(errors, []);
    } finally {
      ws?.close();
      if (browser?.pid && browser.exitCode === null) {
        const done = new Promise((resolve) => browser.once('exit', resolve));
        browser.kill('SIGTERM');
        await done;
      }
      await server?.close();
      await rm(profile, { recursive: true, force: true });
    }
  },
);
