// Minimal Chromium DevTools client with the same CLI as wk.mjs: node cdp.mjs <port> <file | -e expr>
const [port, ...rest] = process.argv.slice(2);
const expr = rest[0] === '-e' ? rest[1] : (await import('node:fs')).readFileSync(rest[0], 'utf8');
const pages = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
const page = pages.find((p) => p.type === 'page' && p.url.startsWith('http://127.0.0.1:4173'));
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
const result = await new Promise((r) => {
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id === 1) r(m.result);
  };
  ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { expression: expr, returnByValue: true, awaitPromise: true } }));
});
console.log(JSON.stringify(result.result?.value ?? result, null, 1));
ws.close();
