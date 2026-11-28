import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { mkdtemp, readFile, writeFile, rm } from 'node:fs/promises';
import { spawn } from 'node:child_process';
import { tmpdir } from 'node:os';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createServer } from 'vite';

const chromium =
  process.env.CHROMIUM ?? ['/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/google-chrome'].find(existsSync);
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

test(
  'real framing dialog settles role races and retries failed reads without an automatic loop',
  {
    timeout: 90_000,
    skip: chromium ? false : 'Chromium absent; set CHROMIUM to run the browser regression',
  },
  async (t) => {
    const desktop = fileURLToPath(new URL('../', import.meta.url));
    const stem = `.framing-async-${process.pid}`;
    const html = resolve(desktop, `tests/${stem}.html`);
    const shortTmp = process.platform === 'linux' && tmpdir().length > 40 && existsSync('/tmp') ? '/tmp' : tmpdir();
    const profile = await mkdtemp(resolve(shortTmp, 'acier-framing-'));
    let browser, server, ws;
    try {
      await writeFile(
        html,
        '<!doctype html><html lang="fr"><meta charset="utf-8"><title>Framing test</title><div id="root"></div><script type="module" src="./importFramingAsync.fixture.tsx"></script></html>',
      );
      server = await createServer({
        root: desktop,
        configFile: resolve(desktop, 'vite.config.ts'),
        server: { port: 0, strictPort: false, host: '127.0.0.1' },
        logLevel: 'error',
      });
      await server.listen();
      const vitePort = server.httpServer.address().port;
      browser = spawn(
        chromium,
        [
          '--headless',
          '--no-sandbox',
          '--disable-gpu',
          '--disable-dev-shm-usage',
          '--remote-debugging-port=0',
          `--user-data-dir=${profile}`,
          'about:blank',
        ],
        { stdio: 'ignore', env: { ...process.env, TMPDIR: shortTmp } },
      );
      let launchError;
      browser.on('error', (error) => {
        launchError = error;
      });
      let port;
      for (let i = 0; i < 100; i++) {
        if (launchError) throw launchError;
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
      ws = new WebSocket(pages.find((page) => page.type === 'page').webSocketDebuggerUrl);
      await new Promise((resolve, reject) => {
        ws.onopen = resolve;
        ws.onerror = reject;
      });
      let id = 0;
      const pending = new Map();
      const errors = [];
      const rejectPending = (reason) => {
        for (const [, reject] of pending.values()) reject(reason);
        pending.clear();
      };
      ws.onclose = () => rejectPending(new Error('Chromium DevTools socket closed'));
      ws.onerror = () => rejectPending(new Error('Chromium DevTools socket error'));
      ws.onmessage = (event) => {
        const message = JSON.parse(event.data);
        if (message.method === 'Runtime.exceptionThrown') errors.push(message.params.exceptionDetails);
        if (pending.has(message.id)) {
          pending.get(message.id)[0](message);
          pending.delete(message.id);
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
      await call('Runtime.enable');
      await call('Page.navigate', { url: `http://127.0.0.1:${vitePort}/tests/${stem}.html` });
      let ready = false;
      for (let i = 0; i < 150; i++) {
        const result = await call('Runtime.evaluate', {
          expression: 'typeof window.framingAsync',
          returnByValue: true,
        });
        if (result.result?.result?.value === 'function') {
          ready = true;
          break;
        }
        await pause(100);
      }
      assert.ok(ready, `React fixture loads: ${JSON.stringify(errors)}`);
      const exercise = async (scenario) => {
        const result = await call('Runtime.evaluate', {
          expression: `window.framingAsync(${JSON.stringify(scenario)})`,
          returnByValue: true,
          awaitPromise: true,
        });
        assert.equal(result.result?.exceptionDetails, undefined, JSON.stringify(result.result?.exceptionDetails));
        return result.result.result.value;
      };
      for (const scenario of ['roles', 'late-cut']) {
        await t.test(`cut → metal → cut retains both tables (${scenario})`, async () => {
          const result = await exercise(scenario);
          assert.deepEqual(
            result.requests.map((request) => request.motif),
            ['cut', 'metal'],
          );
          assert.match(result.status, /Estimation :/);
          assert.doesNotMatch(result.status, /en cours|indisponible/);
        });
      }
      await t.test('failure of the first read can be retried once explicitly', async () => {
        const { failed, recovered } = await exercise('failed-first');
        assert.equal(failed.requests.length, 1);
        assert.match(failed.status, /indisponible.*Réessayer/);
        assert.equal(recovered.requests.length, 2);
        assert.match(recovered.status, /Estimation :/);
      });
      await t.test(
        'an offscreen role failure leaves the active table usable and can be retried on return',
        async () => {
          const { otherRole, failed, recovered } = await exercise('failed-other-role');
          assert.match(otherRole.status, /Estimation :/);
          assert.match(failed.status, /indisponible.*Réessayer/);
          assert.equal(failed.requests.length, 2);
          assert.deepEqual(
            recovered.requests.map((request) => request.motif),
            ['cut', 'metal', 'cut'],
          );
          assert.match(recovered.status, /Estimation :/);
        },
      );
      await t.test('failed extension preserves the small table and allows a successful explicit retry', async () => {
        const { failed, covered, beforeRetry, recovered } = await exercise('expansion');
        assert.deepEqual(
          failed.requests.map((request) => request.reach),
          [20, 80],
        );
        assert.match(failed.status, /indisponible.*Réessayer/);
        assert.doesNotMatch(failed.status, /en cours/);
        assert.match(covered.status, /Estimation :/);
        assert.equal(covered.requests.length, 2);
        assert.equal(beforeRetry.requests.length, 2, 'changing size does not retry a failed read indefinitely');
        assert.deepEqual(
          recovered.requests.map((request) => request.reach),
          [20, 80, 80],
        );
        assert.match(recovered.status, /Estimation :/);
      });
      await t.test('a complete table at scale 0.576 settles without another read', async () => {
        const result = await exercise('rounding');
        assert.equal(result.requests.length, 1);
        assert.match(result.status, /Estimation :/);
        assert.doesNotMatch(result.status, /en cours/);
      });
    } finally {
      ws?.close();
      if (browser?.pid && browser.exitCode === null) {
        const exited = new Promise((resolve) => browser.once('exit', resolve));
        browser.kill('SIGTERM');
        await exited;
      }
      await server?.close();
      await Promise.all([rm(html, { force: true }), rm(profile, { recursive: true, force: true })]);
    }
  },
);
