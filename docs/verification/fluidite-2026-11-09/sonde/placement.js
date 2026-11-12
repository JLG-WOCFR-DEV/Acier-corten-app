// Frame-timing probe for the placement dialog, evaluated in the page by wk.mjs with the dialog open.
// One gesture step per frame: drag the motif, drag a corner, then arrow keys. Set window.__frames to shorten a pass.
(async () => {
  const raf = () => new Promise((r) => requestAnimationFrame(r));
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const pct = (a, p) => a[Math.min(a.length - 1, Math.floor(p * a.length))];
  function stats(intervals, work) {
    const i = [...intervals].sort((a, b) => a - b), w = [...work].sort((a, b) => a - b);
    const total = intervals.reduce((s, x) => s + x, 0);
    return { frames: intervals.length, fps: +((1000 * intervals.length) / total).toFixed(1), p50: +pct(i, 0.5).toFixed(1), p95: +pct(i, 0.95).toFixed(1), max: +i[i.length - 1].toFixed(1), long: intervals.filter((x) => x > 34).length, workP50: +pct(w, 0.5).toFixed(2), workP95: +pct(w, 0.95).toFixed(2) };
  }
  async function loop(n, step) {
    const intervals = [], work = [];
    await raf(); await raf();
    let last = performance.now();
    for (let k = 0; k < n; k++) {
      const t0 = performance.now(); step(k); work.push(performance.now() - t0);
      await raf(); const now = performance.now(); intervals.push(now - last); last = now;
    }
    return stats(intervals, work);
  }
  const svg = document.querySelector('.framing-preview svg');
  if (!svg) return { error: 'dialog closed' };
  const ev = (type, x, y, target = svg) => target.dispatchEvent(new PointerEvent(type, { clientX: x, clientY: y, pointerId: 1, pointerType: 'mouse', isPrimary: true, button: 0, buttons: 1, bubbles: true, cancelable: true }));
  const N = window.__frames || 120;
  const out = { w: innerWidth, h: innerHeight, dpr: devicePixelRatio, svg: [svg.clientWidth, svg.clientHeight], images: svg.querySelectorAll('image').length };
  out.idle = await loop(60, () => {});
  // Move: drag the motif along a circle around its starting point.
  let r = svg.getBoundingClientRect();
  const cx = r.x + r.width / 2, cy = r.y + r.height / 2;
  ev('pointerdown', cx, cy);
  out.move = await loop(N, (k) => ev('pointermove', cx + 40 * Math.sin(k / 10), cy + 40 * Math.sin(k / 7)));
  ev('pointerup', cx, cy);
  await wait(800);
  const handle = svg.querySelectorAll('.framing-handle')[3];
  if (handle) {
    const h = handle.getBoundingClientRect(), hx = h.x + h.width / 2, hy = h.y + h.height / 2;
    ev('pointerdown', hx, hy, handle);
    out.resize = await loop(N, (k) => ev('pointermove', hx + 30 * Math.sin(k / 10), hy + 30 * Math.sin(k / 10)));
    ev('pointerup', hx, hy);
    await wait(800);
  }
  svg.focus();
  out.keys = await loop(N, (k) => svg.dispatchEvent(new KeyboardEvent('keydown', { key: k % 40 < 20 ? 'ArrowRight' : 'ArrowLeft', bubbles: true, cancelable: true })));
  await wait(800);
  out.idleAfter = await loop(30, () => {});
  return out;
})()
