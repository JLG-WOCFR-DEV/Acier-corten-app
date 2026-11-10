// Minimal WebKit remote-inspector client: evaluate an expression in the page.
// usage: node wk.mjs <ws-url> <expression-file|-e expr>
const [url, ...rest] = process.argv.slice(2);
const expr = rest[0] === '-e' ? rest[1] : (await import('node:fs')).readFileSync(rest[0], 'utf8');
const ws = new WebSocket(url);
let id = 0, target = null; const pending = new Map();
const send = (msg) => ws.send(JSON.stringify(msg));
function call(method, params = {}) {
  return new Promise((res, rej) => { const i = ++id; pending.set(i, { res, rej });
    if (target) send({ id: ++id + 100000, method: 'Target.sendMessageToTarget', params: { targetId: target, message: JSON.stringify({ id: i, method, params }) } });
    else send({ id: i, method, params }); });
}
const ready = new Promise((r) => { ws.onmessage = (ev) => { const m = JSON.parse(ev.data);
  if (m.method === 'Target.targetCreated') { target = m.params.targetInfo.targetId; r(); }
  else if (m.method === 'Target.dispatchMessageFromTarget') { const inner = JSON.parse(m.params.message); const p = pending.get(inner.id); if (p) { pending.delete(inner.id); inner.error ? p.rej(inner.error) : p.res(inner.result); } }
  else if (m.id && pending.has(m.id)) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.rej(m.error) : p.res(m.result); } };
  setTimeout(r, 1500); });
await new Promise((r) => (ws.onopen = r));
await ready;
// WebKit's Runtime.evaluate does not await promises: park the result on window and poll it.
const key = '__wk' + Date.now();
await call('Runtime.evaluate', { expression: `window.${key}=undefined;Promise.resolve(eval(${JSON.stringify(expr)})).then(v=>window.${key}=JSON.stringify(v??null),e=>window.${key}=JSON.stringify({error:String(e)}));0` });
let value;
for (;;) {
  const out = await call('Runtime.evaluate', { expression: `window.${key}`, returnByValue: true });
  value = out.result?.value;
  if (value !== undefined) break;
  await new Promise((r) => setTimeout(r, 200));
}
console.log(JSON.stringify(JSON.parse(value), null, 1));
ws.close();
