// Frame-timing probe, evaluated in the page by wk.mjs (WebKit) or cdp.mjs (Chromium).
// Same synthetic workload in every engine; nothing here ships with the app.
(() => {
  const raf = () => new Promise((r) => requestAnimationFrame(r));
  const pct = (a, p) => a[Math.min(a.length - 1, Math.floor(p * a.length))];
  function stats(intervals, work) {
    const i = [...intervals].sort((a, b) => a - b),
      w = [...work].sort((a, b) => a - b);
    const total = intervals.reduce((s, x) => s + x, 0);
    return {
      frames: intervals.length,
      fps: +((1000 * intervals.length) / total).toFixed(1),
      p50: +pct(i, 0.5).toFixed(1),
      p95: +pct(i, 0.95).toFixed(1),
      max: +i[i.length - 1].toFixed(1),
      long: intervals.filter((x) => x > 25).length,
      workP50: +pct(w, 0.5).toFixed(2),
      workP95: +pct(w, 0.95).toFixed(2),
    };
  }
  // Run `step(k)` once per frame for n frames; record frame intervals and the step's own main-thread time.
  async function loop(n, step) {
    const intervals = [],
      work = [];
    await raf();
    await raf();
    let last = performance.now();
    for (let k = 0; k < n; k++) {
      const t0 = performance.now();
      step(k);
      work.push(performance.now() - t0);
      await raf();
      const now = performance.now();
      intervals.push(now - last);
      last = now;
    }
    return stats(intervals, work);
  }
  const button = (re) => [...document.querySelectorAll('button')].find((b) => re.test((b.getAttribute('aria-label') || b.textContent).trim()));
  const canvas = () => [...document.querySelectorAll('canvas')].sort((a, b) => b.width * b.height - a.width * a.height)[0];
  window.__probe = {
    env: () => ({ ua: navigator.userAgent, w: innerWidth, h: innerHeight, dpr: devicePixelRatio, canvas: canvas() ? `${canvas().width}x${canvas().height}` : null }),
    idle: () => loop(120, () => {}),
    // 3D: one wheel dolly per frame, alternating in and out so the framing stays put.
    dolly: (n = 240) => {
      const c = canvas();
      const r = c.getBoundingClientRect();
      return loop(n, (k) =>
        c.dispatchEvent(new WheelEvent('wheel', { deltaY: k % 40 < 20 ? -12 : 12, deltaMode: 0, clientX: r.x + r.width / 2, clientY: r.y + r.height / 2, bubbles: true, cancelable: true })),
      );
    },
    // 3D: hover across the plate every frame (raycast + hover readout, as when the user moves the mouse).
    hover: (n = 240) => {
      const c = canvas();
      const r = c.getBoundingClientRect();
      return loop(n, (k) => {
        const x = r.x + r.width * (0.3 + 0.4 * ((k % 60) / 60)),
          y = r.y + r.height * 0.5;
        c.dispatchEvent(new PointerEvent('pointermove', { clientX: x, clientY: y, pointerId: 1, pointerType: 'mouse', bubbles: true }));
      });
    },
    // DOM: scroll the tallest scrollable container by 30 px per frame, down then up.
    scroll: (n = 240) => {
      const el = [...document.querySelectorAll('*')]
        .filter((e) => e.scrollHeight > e.clientHeight + 200 && /(auto|scroll)/.test(getComputedStyle(e).overflowY))
        .sort((a, b) => b.scrollHeight - a.scrollHeight)[0] || (document.scrollingElement.scrollHeight > innerHeight + 200 ? document.scrollingElement : null);
      if (!el) return { error: 'no scroller' };
      el.scrollTop = 0;
      return loop(n, (k) => (el.scrollTop += k < n / 2 ? 30 : -30));
    },
    // Click a button and time until the next painted frame (double rAF); repeated over a cycle of buttons.
    latency: async (labels, rounds = 4) => {
      const out = {};
      for (let r = 0; r < rounds; r++)
        for (const label of labels) {
          const b = button(new RegExp(label));
          if (!b) {
            out[label] = 'absent';
            continue;
          }
          await raf();
          const t0 = performance.now();
          b.click();
          await raf();
          await raf();
          (out[label] ||= []).push(+(performance.now() - t0).toFixed(1));
        }
      return out;
    },
    // Pick an option in the first <select> offering it (React listens to the native setter + change).
    choose: (value) => {
      const sel = [...document.querySelectorAll('select')].find((s) => [...s.options].some((o) => o.value === value));
      if (!sel) return false;
      Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(sel, value);
      sel.dispatchEvent(new Event('change', { bubbles: true }));
      return true;
    },
    click: (label) => {
      const b = button(new RegExp(label));
      if (b) b.click();
      return !!b;
    },
    // Library scroll and filters, then open the 3D view with `open3d` (a button label) and exercise it.
    suite: async (open3d) => {
      const wait = (ms) => new Promise((r) => setTimeout(r, ms));
      const p = window.__probe,
        out = { env: p.env() };
      out.libraryScroll = await p.scroll();
      out.filterLatency = await p.latency(['^Historiques$', '^Silhouettes$', '^En situation$', '^Atelier$']);
      p.click(open3d);
      for (let t = 0; t < 60 && !canvas(); t++) await wait(250);
      await wait(2500);
      out.env3d = p.env();
      out.idle3d = await p.idle();
      out.dolly3d = await p.dolly();
      out.hover3d = await p.hover();
      out.presetLatency = await p.latency(['^Face$', '^Dessus$', '^Côté$', '^3/4$']);
      // Metal appearance: scanned PBR maps, HDRI, shadows; the heaviest frame the app draws.
      if (p.choose('metal')) {
        const t0 = performance.now();
        await wait(6000);
        out.metalIdle = await p.idle();
        out.metalDolly = await p.dolly();
        out.metalHover = await p.hover();
        out.metalPresetLatency = await p.latency(['^Face$', '^Dessus$', '^Côté$', '^3/4$']);
        out.finishSwitch = [];
        for (const f of ['steel', 'zinc', 'corten']) {
          await new Promise((r) => requestAnimationFrame(r));
          const t1 = performance.now();
          p.choose(f);
          await new Promise((r) => requestAnimationFrame(r));
          await new Promise((r) => requestAnimationFrame(r));
          out.finishSwitch.push(+(performance.now() - t1).toFixed(1));
          await wait(3000);
        }
        out.finishIdle = await p.idle();
      }
      return out;
    },
    buttons: () => [...document.querySelectorAll('button')].map((b) => (b.getAttribute('aria-label') || b.textContent).trim()).filter(Boolean),
  };
  return 'probe ready';
})();
