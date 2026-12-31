// Compte ce que la page garde en vie : contextes et objets WebGL, octets, abonnements, observateurs, workers, URL.
// `sonde` est injectée telle quelle dans la page, avant l’application (Chromium) ou avant le premier canevas (WebKitGTK).
export function sonde() {
  if (window.__sonde) return;
  // Références faibles : la sonde ne doit pas retenir ce qu’elle compte.
  const alive = (refs) => [...refs].map((ref) => ref.deref()).filter(Boolean);
  const refs = new WeakMap();
  const ref = (object) => {
    if (!refs.has(object)) refs.set(object, new WeakRef(object));
    return refs.get(object);
  };
  const live = {
    contexts: new Set(),
    sent: 0,
    draws: 0,
    observers: new Set(),
    listeners: new Map(),
    workers: 0,
    urls: new Set(),
    long: [],
  };
  const kinds = ['Texture', 'Buffer', 'Framebuffer', 'Renderbuffer', 'VertexArray', 'Program', 'Shader'];
  const P = WebGL2RenderingContext.prototype;
  const wrap = (object, name, make) => (object[name] = make(object[name]));
  wrap(
    HTMLCanvasElement.prototype,
    'getContext',
    (real) =>
      function (type, ...rest) {
        const gl = real.call(this, type, ...rest);
        if (gl && /webgl/.test(type) && !gl.__live) {
          gl.__live = Object.fromEntries(kinds.map((kind) => [kind, new Map()]));
          gl.__bound = new Map();
          live.contexts.add(ref(gl));
        }
        return gl;
      },
  );
  for (const kind of kinds) {
    wrap(
      P,
      'create' + kind,
      (real) =>
        function (...args) {
          const object = real.apply(this, args);
          if (object) this.__live[kind].set(object, 0);
          return object;
        },
    );
    wrap(
      P,
      'delete' + kind,
      (real) =>
        function (object) {
          this.__live[kind].delete(object);
          return real.call(this, object);
        },
    );
  }
  wrap(
    P,
    'bindBuffer',
    (real) =>
      function (target, buffer) {
        this.__bound.set(target, buffer);
        return real.call(this, target, buffer);
      },
  );
  wrap(
    P,
    'bufferData',
    (real) =>
      function (target, data, ...rest) {
        const bytes = typeof data === 'number' ? data : (data?.byteLength ?? 0);
        this.__live.Buffer.set(this.__bound.get(target), bytes);
        live.sent += bytes;
        return real.call(this, target, data, ...rest);
      },
  );
  wrap(
    P,
    'activeTexture',
    (real) =>
      function (unit) {
        this.__unit = unit;
        return real.call(this, unit);
      },
  );
  wrap(
    P,
    'bindTexture',
    (real) =>
      function (target, texture) {
        this.__bound.set(`${this.__unit}:${target}`, texture);
        return real.call(this, target, texture);
      },
  );
  const cube = (target) => (target >= 0x8515 && target <= 0x851a ? 0x8513 : target);
  const size = (width, height, depth = 1, levels = 1) => {
    // Quatre octets par point, huit pour les cartes d’environnement : un ordre de grandeur, comparable d’un cycle à l’autre.
    let total = 0;
    for (let i = 0; i < levels; i++) total += Math.max(1, width >> i) * Math.max(1, height >> i) * depth * 4;
    return total;
  };
  const allocate = (gl, target, bytes) => {
    const texture = gl.__bound.get(`${gl.__unit}:${cube(target)}`);
    if (texture && gl.__live.Texture.has(texture))
      gl.__live.Texture.set(texture, Math.max(gl.__live.Texture.get(texture), bytes));
  };
  wrap(
    P,
    'texStorage2D',
    (real) =>
      function (target, levels, format, width, height) {
        allocate(this, target, size(width, height, 1, levels));
        return real.call(this, target, levels, format, width, height);
      },
  );
  wrap(
    P,
    'texStorage3D',
    (real) =>
      function (target, levels, format, width, height, depth) {
        allocate(this, target, size(width, height, depth, levels));
        return real.call(this, target, levels, format, width, height, depth);
      },
  );
  for (const name of ['texImage2D', 'texSubImage2D', 'texImage3D', 'texSubImage3D'])
    wrap(
      P,
      name,
      (real) =>
        function (...args) {
          for (const arg of args) {
            if (ArrayBuffer.isView(arg)) live.sent += arg.byteLength;
            else if (arg instanceof HTMLCanvasElement || arg instanceof ImageBitmap)
              live.sent += arg.width * arg.height * 4;
          }
          if (name === 'texImage2D' && args.length === 9) allocate(this, args[0], size(args[3], args[4]));
          else if (name === 'texImage2D' && args.length === 6)
            allocate(this, args[0], size(args[5].width ?? 0, args[5].height ?? 0));
          return real.apply(this, args);
        },
    );
  for (const name of [
    'drawArrays',
    'drawElements',
    'drawArraysInstanced',
    'drawElementsInstanced',
    'drawRangeElements',
  ])
    wrap(
      P,
      name,
      (real) =>
        function (...args) {
          live.draws++;
          return real.apply(this, args);
        },
    );
  for (const name of ['ResizeObserver', 'MutationObserver', 'IntersectionObserver']) {
    const Real = window[name];
    window[name] = class extends Real {
      observe(...args) {
        live.observers.add(ref(this));
        return super.observe(...args);
      }
      disconnect() {
        live.observers.delete(ref(this));
        return super.disconnect();
      }
    };
  }
  // Seules les cibles qui survivent à un écran comptent : un abonnement oublié sur elles ne part jamais.
  const lasting = (target) =>
    target === window ||
    target === document ||
    target === document.documentElement ||
    target === document.body ||
    target instanceof MediaQueryList;
  const key = (target, type, options) =>
    `${target.constructor.name}:${type}:${typeof options === 'object' ? !!options?.capture : !!options}`;
  wrap(
    EventTarget.prototype,
    'addEventListener',
    (real) =>
      function (type, handler, options) {
        const target = this ?? window;
        if (handler && lasting(target)) {
          const id = key(target, type, options);
          if (!live.listeners.has(id)) live.listeners.set(id, new Map());
          const known = live.listeners.get(id);
          if (!known.has(handler)) known.set(handler, target);
          if (options?.once) known.delete(handler);
          options?.signal?.addEventListener('abort', () => known.delete(handler));
        }
        return real.call(target, type, handler, options);
      },
  );
  wrap(
    EventTarget.prototype,
    'removeEventListener',
    (real) =>
      function (type, handler, options) {
        const target = this ?? window;
        if (lasting(target)) live.listeners.get(key(target, type, options))?.delete(handler);
        return real.call(target, type, handler, options);
      },
  );
  const RealWorker = window.Worker;
  window.Worker = class extends RealWorker {
    constructor(...args) {
      super(...args);
      live.workers++;
    }
    terminate() {
      live.workers--;
      return super.terminate();
    }
  };
  wrap(URL, 'createObjectURL', (real) => (object) => {
    const url = real.call(URL, object);
    live.urls.add(url);
    return url;
  });
  wrap(URL, 'revokeObjectURL', (real) => (url) => {
    live.urls.delete(url);
    return real.call(URL, url);
  });
  try {
    new PerformanceObserver((list) => live.long.push(...list.getEntries().map((entry) => entry.duration))).observe({
      type: 'longtask',
    });
  } catch {
    // WebKit ne publie pas les tâches longues.
  }
  window.__sonde = {
    read() {
      const contexts = alive(live.contexts).filter((gl) => !gl.isContextLost());
      const count = (kind) => contexts.reduce((total, gl) => total + gl.__live[kind].size, 0);
      const bytes = (kind) =>
        contexts.reduce((total, gl) => total + [...gl.__live[kind].values()].reduce((a, b) => a + b, 0), 0);
      const out = {
        contextes: contexts.length,
        contextes_hors_page: contexts.filter((gl) => !gl.canvas.isConnected).length,
        textures: count('Texture'),
        textures_mo: +(bytes('Texture') / 1e6).toFixed(2),
        tampons: count('Buffer'),
        tampons_mo: +(bytes('Buffer') / 1e6).toFixed(2),
        framebuffers: count('Framebuffer'),
        renderbuffers: count('Renderbuffer'),
        programmes: count('Program'),
        shaders: count('Shader'),
        observateurs: alive(live.observers).length,
        abonnements: [...live.listeners.values()].reduce((total, known) => total + known.size, 0),
        workers: live.workers,
        urls: live.urls.size,
        envoye_mo: +(live.sent / 1e6).toFixed(2),
        traces: live.draws,
        taches_longues_ms: Math.round(live.long.reduce((a, b) => a + b, 0)),
        tache_la_plus_longue_ms: Math.round(Math.max(0, ...live.long)),
      };
      live.sent = live.draws = 0;
      live.long = [];
      return out;
    },
    listeners: () =>
      Object.fromEntries([...live.listeners].map(([id, known]) => [id, known.size]).filter(([, n]) => n)),
  };
}
