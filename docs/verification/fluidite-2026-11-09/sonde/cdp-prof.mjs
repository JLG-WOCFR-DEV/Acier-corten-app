// Profile one finish change in Chromium: node cdp-prof.mjs <port> <origin>
// Opens the Ramures 3D demo, switches to the metal view, then records a CPU profile around steel → zinc.
const [port, origin] = process.argv.slice(2);
const pages = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
const page = pages.find((p) => p.type === 'page' && p.url.startsWith(origin));
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0;
const pending = new Map();
ws.onmessage = (ev) => {
  const m = JSON.parse(ev.data);
  if (pending.has(m.id)) pending.get(m.id)(m.result), pending.delete(m.id);
};
const call = (method, params = {}) => new Promise((r) => (pending.set(++id, r), ws.send(JSON.stringify({ id, method, params }))));
const evaluate = async (expression) =>
  (await call('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })).result?.value;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
await evaluate((await import('node:fs')).readFileSync(new URL('./probe.js', import.meta.url), 'utf8'));
await evaluate('__probe.click("Ramures · étude")');
await wait(4000);
await evaluate('__probe.choose("metal")');
await wait(6000);
await evaluate('__probe.choose("steel")');
await wait(4000);
await call('Profiler.enable');
await call('Profiler.setSamplingInterval', { interval: 200 });
await call('Profiler.start');
const t = await evaluate(`(async () => { const raf = () => new Promise((r) => requestAnimationFrame(r));
  await raf(); const t0 = performance.now(); __probe.choose('zinc'); await raf(); await raf(); return performance.now() - t0; })()`);
await wait(1500);
const { profile } = await call('Profiler.stop');
// Self time per function, then inclusive time for the app's own functions.
const byId = new Map(profile.nodes.map((n) => [n.id, n]));
const dt = new Map();
profile.samples.forEach((s, i) => dt.set(s, (dt.get(s) ?? 0) + (profile.timeDeltas[i] ?? 0) / 1000));
const self = new Map(), total = new Map();
const parent = new Map();
for (const n of profile.nodes) for (const c of n.children ?? []) parent.set(c, n.id);
const label = (n) => `${n.callFrame.functionName || '(anon)'} ${n.callFrame.url.split('/').pop()}:${n.callFrame.lineNumber + 1}`;
for (const [nid, ms] of dt) {
  const n = byId.get(nid);
  self.set(label(n), (self.get(label(n)) ?? 0) + ms);
  const seen = new Set();
  for (let cur = nid; cur !== undefined; cur = parent.get(cur)) {
    const l = label(byId.get(cur));
    if (!seen.has(l)) total.set(l, (total.get(l) ?? 0) + ms), seen.add(l);
  }
}
const top = (m, n, filter = () => true) =>
  [...m].filter(([l]) => filter(l)).sort((a, b) => b[1] - a[1]).slice(0, n).map(([l, ms]) => `${ms.toFixed(1).padStart(7)} ms  ${l}`);
console.log(`steel → zinc, click to second frame: ${t.toFixed(1)} ms`);
console.log('--- self time'), console.log(top(self, 15).join('\n'));
console.log('--- inclusive, app code'), console.log(top(total, 30, (l) => /\.js:/.test(l) && !/three|vendor/.test(l)).join('\n'));
ws.close();
