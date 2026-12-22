// Real desktop binary, invisible and offline: headless sway, isolated HOME, WebKit inspector.
// Run inside its own network namespace: unshare -rn sh -c "ip link set lo up; exec node <script> …"
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync, rmSync, existsSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
export async function launch(binary, { home, width = 1440, height = 940, python, port = 9333, args = [], extra = {} }) {
  rmSync(home, { recursive: true, force: true });
  const run = join(home, 'run');
  mkdirSync(run, { recursive: true, mode: 0o700 });
  mkdirSync(join(home, 'Documents'), { recursive: true });
  mkdirSync(join(home, '.config'), { recursive: true });
  writeFileSync(join(home, '.config/user-dirs.dirs'), 'XDG_DOCUMENTS_DIR="$HOME/Documents"\n');
  writeFileSync(
    join(home, 'sway.conf'),
    `output HEADLESS-1 resolution ${width}x${height}\ndefault_border none\nxwayland enable\n`,
  );
  const env = {
    PATH: process.env.PATH,
    LANG: 'fr_FR.UTF-8',
    HOME: home,
    XDG_RUNTIME_DIR: run,
    WLR_BACKENDS: 'headless',
    WLR_LIBINPUT_NO_DEVICES: '1',
    WLR_RENDERER: 'pixman',
    GSETTINGS_BACKEND: 'memory',
    XDG_CONFIG_HOME: join(home, '.config'),
    XDG_DATA_HOME: join(home, '.local/share'),
    XDG_CACHE_HOME: join(home, '.cache'),
  };
  const sway = spawn('dbus-run-session', ['sway', '-c', join(home, 'sway.conf')], {
    env,
    stdio: 'ignore',
    detached: true,
  });
  const wait = async (f, ms = 30000, step = 50) => {
    const e = performance.now() + ms;
    for (;;) {
      const v = await f();
      if (v) return v;
      if (performance.now() > e) throw Error('attente dépassée : ' + f);
      await new Promise((r) => setTimeout(r, step));
    }
  };
  const sock = await wait(() => readdirSync(run).find((n) => /^wayland-\d+$/.test(n)));
  const start = performance.now();
  const app = spawn(binary, args, {
    env: {
      ...env,
      ...extra,
      WAYLAND_DISPLAY: sock,
      GDK_BACKEND: 'wayland',
      WEBKIT_DISABLE_DMABUF_RENDERER: '1',
      ACIER_CORTEN_PYTHON: python,
      WEBKIT_INSPECTOR_HTTP_SERVER: `127.0.0.1:${port}`,
      LIBGL_ALWAYS_SOFTWARE: '1',
    },
    stdio: ['ignore', 'pipe', 'pipe'],
    detached: true,
  });
  let log = '';
  app.stdout.on('data', (d) => (log += d));
  app.stderr.on('data', (d) => (log += d));
  const stop = () => {
    for (const p of [app, sway])
      try {
        process.kill(-p.pid, 'SIGKILL');
      } catch {}
  };
  try {
    const path = await wait(
      async () => {
        try {
          const t = await (await fetch(`http://127.0.0.1:${port}/`)).text();
          return t.match(/(?:ws=)?[^"'?]*?(\/?socket\/\d+\/\d+\/\w+)/)?.[1];
        } catch {
          return null;
        }
      },
      30000,
      20,
    );
    const ws = new WebSocket(`ws://127.0.0.1:${port}/${path.replace(/^\//, '')}`);
    let target,
      id = 0;
    const pend = new Map();
    ws.onmessage = (e) => {
      const m = JSON.parse(e.data);
      if (m.method === 'Target.targetCreated' && m.params.targetInfo.type === 'page')
        target = m.params.targetInfo.targetId;
      if (m.method === 'Target.dispatchMessageFromTarget') {
        const i = JSON.parse(m.params.message);
        if (i.id && pend.has(i.id)) {
          pend.get(i.id)(i);
          pend.delete(i.id);
        }
      }
    };
    await wait(() => target);
    const evaluate = async (expression) => {
      const n = ++id;
      const r = await new Promise((done) => {
        pend.set(n, done);
        ws.send(
          JSON.stringify({
            id: n,
            method: 'Target.sendMessageToTarget',
            params: {
              targetId: target,
              message: JSON.stringify({
                id: n,
                method: 'Runtime.evaluate',
                params: { expression, returnByValue: true },
              }),
            },
          }),
        );
      });
      if (r.error || r.result?.wasThrown) throw Error(JSON.stringify(r).slice(0, 600));
      return r.result.result.value;
    };
    const until = (expression, ms = 60000) => wait(() => evaluate(`!!(${expression})`), ms, 60);
    let k = 0;
    const run_ = async (code, ms = 600000) => {
      const v = '__r' + ++k;
      await evaluate(
        `window.${v}=null;(async()=>{${code}})().then(x=>window.${v}={ok:x},e=>window.${v}={err:String(e)});1`,
      );
      await wait(() => evaluate(`!!window.${v}`), ms, 100);
      const r = JSON.parse(await evaluate(`JSON.stringify(window.${v})`));
      if (r.err) throw Error(r.err);
      return r.ok;
    };
    const shot = (file) =>
      new Promise((d) =>
        spawn('grim', [file], {
          env: { ...env, WAYLAND_DISPLAY: sock },
          stdio: 'ignore',
        }).on('exit', d),
      );
    return {
      evaluate,
      until,
      run: run_,
      shot,
      start,
      app,
      stop,
      log: () => log,
    };
  } catch (e) {
    console.error(log.slice(-1500));
    stop();
    throw e;
  }
}
