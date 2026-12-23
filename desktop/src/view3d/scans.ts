import {
  cortenExposure,
  materialPreset,
  ZINC_DULL,
  zincDulling,
  type MaterialAppearance,
} from '../materialAppearance.ts';
import { cells, clamp01, hash, hexRgb, mix, smoothstep, type Rgb } from './procedural.ts';
import { MILL_DIFFUSE, rustClouds, rustCover, weatheringField } from './weathering.ts';

/** Photographic layers built by scripts/build_material_textures.py from CC0 scans (public/materials/SOURCES.md). */
export type LayerName = 'millscale' | 'flashrust' | 'rust' | 'patina' | 'brushed';
/** Decoded RGBA pixels: colour and normals at `size`, height/roughness/metalness at `dataSize`. */
export type RawLayer = {
  size: number;
  color: Uint8Array | Uint8ClampedArray;
  normal: Uint8Array | Uint8ClampedArray;
  dataSize: number;
  data: Uint8Array | Uint8ClampedArray;
};
/** A layer resampled to its colour size, with its height centred and scaled to unit spread. */
export type ScanLayer = RawLayer & {
  height: Float32Array;
  roughness: Uint8Array;
  metalness: Uint8Array;
  meanRgb: Rgb;
  meanRoughness: number;
};

/** Which scans a finish is built from; zinc takes its fine grain from the mill scale under computed crystals, and
 * finishes without scans stay procedural (paint, polish). */
export function scanLayersFor(presetId: string): LayerName[] {
  const preset = materialPreset(presetId);
  if (preset.finish === 'weathering') return ['millscale', 'flashrust', 'rust', 'patina'];
  if (preset.finish === 'raw' || preset.finish === 'zinc') return ['millscale'];
  if (preset.finish === 'brushed') return ['brushed'];
  return [];
}

/** Bilinear, periodic resampling of the data map to the colour size, and the height's statistics. */
export function prepareLayer(raw: RawLayer): ScanLayer {
  const { size, dataSize, data } = raw,
    count = size * size,
    height = new Float32Array(count),
    roughness = new Uint8Array(count),
    metalness = new Uint8Array(count),
    scale = dataSize / size;
  for (let y = 0; y < size; y++) {
    const fy = (y + 0.5) * scale - 0.5,
      y0 = Math.floor(fy),
      ty = fy - y0,
      r0 = ((y0 + dataSize) % dataSize) * dataSize,
      r1 = ((y0 + 1) % dataSize) * dataSize;
    for (let x = 0; x < size; x++) {
      const fx = (x + 0.5) * scale - 0.5,
        x0 = Math.floor(fx),
        tx = fx - x0,
        c0 = (x0 + dataSize) % dataSize,
        c1 = (x0 + 1) % dataSize,
        i = y * size + x;
      const at = (channel: number) =>
        (data[(r0 + c0) * 4 + channel] * (1 - tx) + data[(r0 + c1) * 4 + channel] * tx) * (1 - ty) +
        (data[(r1 + c0) * 4 + channel] * (1 - tx) + data[(r1 + c1) * 4 + channel] * tx) * ty;
      height[i] = at(0) / 255;
      roughness[i] = Math.round(at(1));
      metalness[i] = Math.round(at(2));
    }
  }
  let mean = 0,
    spread = 0,
    rough = 0;
  const rgb: Rgb = [0, 0, 0];
  for (let i = 0; i < count; i++) {
    mean += height[i];
    rough += roughness[i];
    for (let c = 0; c < 3; c++) rgb[c] += raw.color[i * 4 + c];
  }
  mean /= count;
  for (let i = 0; i < count; i++) spread += (height[i] - mean) ** 2;
  spread = Math.sqrt(spread / count) || 1;
  for (let i = 0; i < count; i++) height[i] = (height[i] - mean) / spread;
  return {
    ...raw,
    height,
    roughness,
    metalness,
    meanRgb: rgb.map((c) => c / count / 255) as Rgb,
    meanRoughness: rough / count / 255,
  };
}

/** Weathering fields on a coarse periodic grid: they are smooth, and sampling them per pixel is costly. */
function fieldGrid(appearance: MaterialAppearance, grid: number) {
  const values = {
    value: new Float32Array(grid * grid),
    age: new Float32Array(grid * grid),
    streak: new Float32Array(grid * grid),
    cloud: new Float32Array(grid * grid),
    deposit: new Float32Array(grid * grid),
    scar: new Float32Array(grid * grid),
  };
  for (let y = 0; y < grid; y++)
    for (let x = 0; x < grid; x++) {
      const f = weatheringField(appearance.exposure, x / grid, y / grid),
        clouds = rustClouds(x / grid, y / grid),
        i = y * grid + x;
      values.cloud[i] = clouds.cloud;
      values.deposit[i] = clouds.deposit;
      values.scar[i] = clouds.scar;
      values.value[i] = f.value;
      values.age[i] = f.age;
      values.streak[i] = f.streak;
    }
  const sample = (field: Float32Array, u: number, v: number) => {
    const fx = u * grid,
      fy = v * grid,
      x0 = Math.floor(fx),
      y0 = Math.floor(fy),
      tx = fx - x0,
      ty = fy - y0,
      x1 = (x0 + 1) % grid,
      y1 = (y0 + 1) % grid;
    return (
      (field[y0 * grid + x0] * (1 - tx) + field[y0 * grid + x1] * tx) * (1 - ty) +
      (field[y1 * grid + x0] * (1 - tx) + field[y1 * grid + x1] * tx) * ty
    );
  };
  return { ...values, sample };
}

/** What each stage adds to its layers: how far the clouds pull the age apart, the golden grains lying on the rust,
 * and the scars of mill scale left inside it. */
const RUST_DETAIL: Record<MaterialAppearance['exposure'], { spread: number; grains: number; scars: number }> = {
  delivery: { spread: 0, grains: 0, scars: 0 },
  '2w': { spread: 0.25, grains: 0.35, scars: 0 },
  '1m': { spread: 0.6, grains: 0.7, scars: 0 },
  '3m': { spread: 1.7, grains: 0.9, scars: 0 },
  '6m': { spread: 1.8, grains: 0.9, scars: 0.9 },
  '1y': { spread: 1.6, grains: 0.8, scars: 0.75 },
  '3y': { spread: 1.1, grains: 0.35, scars: 0.35 },
};
const GRAIN_RGB = [184, 119, 62],
  SCAR_RGB = [124, 113, 104],
  // The scanned orange is a little too vivid for a whole panel.
  RUST_TINT = [0.92, 0.97, 1.05],
  // The scanned patina is redder than a sheltered one: towards a dark brown.
  PATINA_TINT = [0.86, 1.02, 1.2],
  MILL_METALNESS = 0.55,
  MILL_TINT = [1.04, 1.1, 1.2],
  GRAIN_RELIEF = 0.55,
  // Crystals across the tile: about 11 mm each on the 450 mm zinc tile.
  SPANGLE_CELLS = 40;
export type ScannedMaps = {
  size: number;
  color: Uint8Array;
  orm: Uint8Array;
  normal: Uint8Array;
  /** Mean colour of the rusted area, for the edges; null without rust. */
  oxideRgb: Rgb | null;
};

/** Composes a finish from its scanned layers. Corten: mill scale, then rust that spreads over it with the
 * exposure's coverage and ages from fresh orange through a coarse brown to the violet-brown patina.
 * About a million pixels: the loops avoid per-pixel allocations, and the clamped arrays round and clamp. */
export function composeScanned(
  appearance: MaterialAppearance,
  layers: Partial<Record<LayerName, ScanLayer>>,
): ScannedMaps {
  const preset = materialPreset(appearance.preset),
    names = scanLayersFor(preset.id),
    first = layers[names[0]];
  if (!first || names.some((name) => layers[name]?.size !== first.size))
    throw Error('Couches photographiques manquantes ou de tailles différentes.');
  const size = first.size,
    count = size * size,
    color = new Uint8ClampedArray(count * 4),
    orm = new Uint8ClampedArray(count * 4),
    normal = new Uint8ClampedArray(count * 4);
  const put = (
    i: number,
    r: number,
    g: number,
    b: number,
    roughness: number,
    metalness: number,
    nx: number,
    ny: number,
    nz: number,
    diffuse = 1,
  ) => {
    const o = i * 4,
      length = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1;
    color[o] = r;
    color[o + 1] = g;
    color[o + 2] = b;
    color[o + 3] = 255;
    orm[o] = diffuse * 255;
    orm[o + 1] = roughness * 255;
    orm[o + 2] = metalness * 255;
    orm[o + 3] = 255;
    normal[o] = (nx / length) * 127.5 + 127.5;
    normal[o + 1] = (ny / length) * 127.5 + 127.5;
    normal[o + 2] = (nz / length) * 127.5 + 127.5;
    normal[o + 3] = 255;
  };
  const bytes = (oxideRgb: Rgb | null): ScannedMaps => ({
    size,
    color: new Uint8Array(color.buffer),
    orm: new Uint8Array(orm.buffer),
    normal: new Uint8Array(normal.buffer),
    oxideRgb,
  });
  if (preset.finish === 'brushed') {
    // The scan's brushing runs along x; a vertical grain transposes it, and the normals' x and y with it.
    const layer = first,
      vertical = appearance.grain === 'vertical',
      target = [hexRgb(preset.colors[0]), hexRgb(preset.colors[1])],
      gain = [0, 1, 2].map((c) => (target[0][c] + target[1][c]) / 2 / layer.meanRgb[c]);
    for (let y = 0; y < size; y++)
      for (let x = 0; x < size; x++) {
        const i = y * size + x,
          s = vertical ? x * size + y : i,
          o = s * 4,
          nx = layer.normal[o] / 127.5 - 1,
          ny = layer.normal[o + 1] / 127.5 - 1;
        put(
          i,
          layer.color[o] * gain[0],
          layer.color[o + 1] * gain[1],
          layer.color[o + 2] * gain[2],
          clamp01(preset.roughness + (layer.roughness[s] / 255 - layer.meanRoughness) * 1.5),
          1,
          vertical ? ny : nx,
          vertical ? nx : ny,
          layer.normal[o + 2] / 127.5 - 1,
        );
      }
    return bytes(null);
  }
  if (preset.finish === 'zinc') {
    // Hot-dip spangle. A crystal is a flat facet: its own tilt decides how it catches the light, far more than its
    // colour; dendrites feather it along its own direction. Exposure fades all of it into a matt grey.
    const dulling = zincDulling(appearance.exposure),
      facet = 1 - dulling * 0.8,
      light = hexRgb(preset.colors[1]),
      dark = hexRgb(preset.colors[0]),
      dull = hexRgb(ZINC_DULL.color);
    for (let y = 0; y < size; y++)
      for (let x = 0; x < size; x++) {
        const i = y * size + x,
          o = i * 4,
          height = first.height[i],
          { d1, d2, id } = cells((x + height * 1.2) / size, (y - height * 1.2) / size, SPANGLE_CELLS),
          angle = id * Math.PI * 2,
          along = x * Math.cos(angle) + y * Math.sin(angle),
          feather = Math.sin(along * 1.7 + height * 1.5) * hash(id, 3.3),
          tone = 0.25 + 0.75 * hash(id, 1.1),
          edge = 1 - smoothstep(0, 0.05, d2 - d1),
          tilt = (0.035 + 0.07 * hash(id, 7.7)) * facet,
          shade = 255 * (1 + height * 0.025) * (1 - edge * 0.12 * facet);
        put(
          i,
          mix(mix(dark[0], light[0], tone), dull[0], dulling) * shade,
          mix(mix(dark[1], light[1], tone), dull[1], dulling) * shade,
          mix(mix(dark[2], light[2], tone), dull[2], dulling) * shade,
          clamp01(
            mix(preset.roughness + (hash(id, 5.3) - 0.5) * 0.16 + edge * 0.15, ZINC_DULL.roughness, dulling) +
              height * 0.02,
          ),
          mix(preset.metalness, ZINC_DULL.metalness, dulling),
          Math.cos(angle) * (tilt + feather * 0.03 * facet) + (first.normal[o] / 127.5 - 1) * 0.15,
          Math.sin(angle) * (tilt + feather * 0.03 * facet) + (first.normal[o + 1] / 127.5 - 1) * 0.15,
          1,
          dulling,
        );
      }
    return bytes(null);
  }
  if (preset.finish !== 'weathering') {
    // Raw steel: the mill scale scan as it is.
    for (let i = 0; i < count; i++) {
      const o = i * 4;
      put(
        i,
        first.color[o],
        first.color[o + 1],
        first.color[o + 2],
        first.roughness[i] / 255,
        first.metalness[i] / 255,
        first.normal[o] / 127.5 - 1,
        first.normal[o + 1] / 127.5 - 1,
        first.normal[o + 2] / 127.5 - 1,
      );
    }
    return bytes(null);
  }
  const mill = layers.millscale!,
    // Mill scale is an oxide, not bare metal: the scan's dark grey takes a slight blue cast and keeps part of
    // its metallic sheen.
    ramp = [layers.flashrust!, layers.rust!, layers.patina!],
    stage = cortenExposure(appearance.exposure),
    field = fieldGrid(appearance, 256),
    thicken = smoothstep(0.1, 0.45, stage.age),
    spreading = stage.rust > 0 && stage.rust < 1;
  const detail = RUST_DETAIL[appearance.exposure],
    relief = new Float32Array(count);
  let oxideR = 0,
    oxideG = 0,
    oxideB = 0,
    oxideWeight = 0;
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const i = y * size + x,
        o = i * 4,
        u = x / size,
        v = y / size,
        streak = field.sample(field.streak, u, v),
        // The photographed grain roughens every border: patches, deposits and scars.
        speck = hash(x * 0.37, y * 0.73) - 0.5,
        age = clamp01(
          field.sample(field.age, u, v) +
            (field.sample(field.cloud, u, v) - 0.5) * detail.spread +
            ramp[2].height[i] * 0.05 * Math.min(1, detail.spread),
        );
      // The threshold is applied per pixel on the coarse field plus the photographed grain: patch borders are
      // sharp and follow the scans instead of the grid. The grain is zero-mean, so the covered share holds.
      const grain = (ramp[0].height[i] * 0.6 + mill.height[i] * 0.4) * 0.022,
        value = field.sample(field.value, u, v) + grain,
        // Young rust is a thin bloom: translucent at the patch borders, opaque only in its core. It thickens
        // with age and is opaque from six months on.
        bloom = 0.45 + 0.55 * rustCover(stage.rust * 0.75, value, 0.06),
        patch = rustCover(stage.rust, value, 0.02) * mix(bloom, 1, thicken),
        // Scattered pits on the mill scale between patches: the photographed grain's highest points rust first,
        // more of them as the exposure goes on.
        pits = spreading
          ? smoothstep(2.1 - stage.rust * 1.8, 2.4 - stage.rust * 1.8, ramp[0].height[i] + mill.height[i] * 0.5) * 0.85
          : 0,
        scar =
          detail.scars *
          smoothstep(0.76, 0.86, field.sample(field.scar, u, v) + ramp[2].height[i] * 0.03 + speck * 0.34),
        rust = Math.max(patch, pits) * (1 - scar),
        bare = 1 - rust,
        // Loose oxide: grains of a pixel or two, gathered in the deposits and scattered elsewhere.
        deposit = smoothstep(0.5, 0.66, field.sample(field.deposit, u, v) + ramp[1].height[i] * 0.015),
        gold =
          detail.grains *
          rust *
          smoothstep(0.42 - deposit * 0.5, 0.5 - deposit * 0.12, speck + ramp[0].height[i] * 0.05 * deposit) *
          (0.3 + 0.5 * deposit);
      // Fresh orange → coarse brown → violet-brown patina; the higher grain changes first.
      const young = age < 0.5,
        a = ramp[young ? 0 : 1],
        b = ramp[young ? 1 : 2];
      let t = young ? age * 2 : (age - 0.5) * 2;
      t = smoothstep(0, 1, clamp01(t + (b.height[i] - a.height[i]) * 0.12 * Math.min(t, 1 - t) * 4));
      const s = 1 - t,
        // The orange itself browns with age, so a cloud fades into the patina instead of being cut out of it.
        brown = young ? 1 : 1 - 0.9 * (age - 0.5),
        // Run-off: lighter orange streaks on young rust, darker ones on the patina.
        runoff = (1 + streak * 0.5 * (age < 0.4 ? 0.18 : -0.3)) * rust * (1 - gold);
      const tone = (c: number) =>
        mix(mill.color[o + c] * MILL_TINT[c], SCAR_RGB[c] * (0.85 + speck * 0.5), scar) * bare +
        (a.color[o + c] * (young ? 1 : RUST_TINT[c]) * brown * s +
          b.color[o + c] * (young ? RUST_TINT : PATINA_TINT)[c] * t) *
          runoff +
        GRAIN_RGB[c] * (0.9 + speck * 0.5) * rust * gold;
      const r = tone(0),
        g = tone(1),
        bl = tone(2);
      const normalOf = (c: number) =>
        (mill.normal[o + c] / 127.5 - 1) * bare + ((a.normal[o + c] * s + b.normal[o + c] * t) / 127.5 - 1) * rust;
      relief[i] = rust * (0.35 * speck + 0.12 * ramp[1].height[i] + 0.5 * gold) - scar * 0.4;
      put(
        i,
        r,
        g,
        bl,
        (mill.roughness[i] * bare + mix(a.roughness[i] * s + b.roughness[i] * t, 215, gold) * rust) / 255,
        (mill.metalness[i] * MILL_METALNESS * bare + (a.metalness[i] * s + b.metalness[i] * t) * rust) / 255,
        normalOf(0),
        normalOf(1),
        normalOf(2),
        MILL_DIFFUSE * bare + rust,
      );
      if (rust > 0.5) {
        oxideR += r;
        oxideG += g;
        oxideB += bl;
        oxideWeight++;
      }
    }
  // The grains and scars stand on the photographed relief: their slopes bend its normals.
  if (oxideWeight)
    for (let y = 0; y < size; y++) {
      const up = ((y + size - 1) % size) * size,
        down = ((y + 1) % size) * size;
      for (let x = 0; x < size; x++) {
        const i = y * size + x,
          o = i * 4,
          dx = relief[y * size + ((x + 1) % size)] - relief[y * size + ((x + size - 1) % size)],
          dy = relief[down + x] - relief[up + x];
        if (!dx && !dy) continue;
        const nx = normal[o] / 127.5 - 1 - dx * GRAIN_RELIEF,
          ny = normal[o + 1] / 127.5 - 1 - dy * GRAIN_RELIEF,
          nz = normal[o + 2] / 127.5 - 1,
          length = Math.sqrt(nx * nx + ny * ny + nz * nz) || 1;
        normal[o] = (nx / length) * 127.5 + 127.5;
        normal[o + 1] = (ny / length) * 127.5 + 127.5;
        normal[o + 2] = (nz / length) * 127.5 + 127.5;
      }
    }
  return bytes(
    oxideWeight ? [oxideR / oxideWeight / 255, oxideG / oxideWeight / 255, oxideB / oxideWeight / 255] : null,
  );
}

export type ScanRequest = {
  id: number;
  appearance: MaterialAppearance;
  /** Layers this composer has not received yet; it keeps the prepared ones. */
  raw: Partial<Record<LayerName, RawLayer>>;
};
export type ScanReply = { id: number; maps?: ScannedMaps; error?: string };
/** The composer that runs in the scan worker, or on the page when no worker can start: it prepares each layer
 * once and composes on request. */
export function createScanComposer() {
  const prepared = new Map<LayerName, ScanLayer>();
  return (request: ScanRequest): ScanReply => {
    try {
      for (const [name, raw] of Object.entries(request.raw) as [LayerName, RawLayer][])
        if (!prepared.has(name)) prepared.set(name, prepareLayer(raw));
      return { id: request.id, maps: composeScanned(request.appearance, Object.fromEntries(prepared)) };
    } catch (error) {
      return { id: request.id, error: error instanceof Error ? error.message : String(error) };
    }
  };
}

export type RawLayers = Partial<Record<LayerName, RawLayer>>;
/** What the queue needs from a worker: the subset of Worker it uses. */
export type ComposerWorker = {
  postMessage: (request: ScanRequest, transfer?: Transferable[]) => void;
  onmessage: ((event: { data: ScanReply }) => void) | null;
  onerror: ((event: { message?: string; preventDefault?: () => void }) => void) | null;
  terminate: () => void;
};
type Job = {
  appearance: MaterialAppearance;
  cancelled: () => boolean;
  resolve: (maps: ScannedMaps | null) => void;
  reject: (error: Error) => void;
};

/** One composition at a time, in request order. A job whose material was disposed while it waited is skipped:
 * dragging the exposure slider composes the stage in progress and the last one, not every stage passed. */
export function createScanQueue(start: () => ComposerWorker, loadRaw: (names: LayerName[]) => Promise<RawLayers>) {
  const jobs: Job[] = [];
  let worker: ComposerWorker | null = null,
    unavailable = false,
    sent = new Set<LayerName>(),
    running = false,
    nextId = 0,
    /** Decoded for a request that was cancelled before it was sent. */
    held: RawLayers = {},
    mode: 'none' | 'worker' | 'page' = 'none';
  // Fallback on the page: same composer, no worker.
  const local = createScanComposer();
  function onWorker(request: ScanRequest) {
    return new Promise<ScanReply>((resolve, reject) => {
      if (!worker && !unavailable) {
        try {
          worker = start();
        } catch (error) {
          unavailable = true;
          console.warn('Worker de textures indisponible : composition sur la page.', error);
        }
      }
      const target = worker;
      if (!target) {
        mode = 'page';
        return resolve(local(request));
      }
      mode = 'worker';
      target.onmessage = (event) => resolve(event.data);
      target.onerror = (event) => {
        event.preventDefault?.();
        target.terminate();
        worker = null;
        sent = new Set();
        reject(Error(event.message || 'Composition des textures interrompue.'));
      };
      // Moved, not copied: the worker keeps the prepared layers, the page no longer needs the raw ones.
      target.postMessage(
        request,
        Object.values(request.raw).flatMap((layer) => [layer.color, layer.normal, layer.data].map((x) => x.buffer)),
      );
    });
  }
  async function run(job: Job) {
    const names = scanLayersFor(job.appearance.preset),
      missing = names.filter((name) => !sent.has(name)),
      id = nextId++;
    Object.assign(held, await loadRaw(missing.filter((name) => !held[name])));
    if (job.cancelled()) return null;
    const raw = Object.fromEntries(missing.map((name) => [name, held[name]]));
    for (const name of missing) delete held[name];
    let reply: ScanReply;
    try {
      reply = await onWorker({ id, appearance: job.appearance, raw });
      for (const name of names) sent.add(name);
    } catch (error) {
      // The worker died with its layers: this page composes, and decodes them again.
      console.warn('Worker de textures interrompu : composition sur la page.', error);
      mode = 'page';
      reply = local({ id, appearance: job.appearance, raw: await loadRaw(names) });
    }
    if (reply.error || !reply.maps) throw Error(reply.error ?? 'Composition des textures interrompue.');
    return reply.maps;
  }
  function pump() {
    if (running) return;
    const job = jobs.shift();
    if (!job) return;
    if (job.cancelled()) {
      job.resolve(null);
      return pump();
    }
    running = true;
    run(job)
      .then(job.resolve, job.reject)
      .finally(() => {
        running = false;
        pump();
      });
  }
  const ask = (appearance: MaterialAppearance, cancelled: () => boolean) =>
    new Promise<ScannedMaps | null>((resolve, reject) => {
      // Finishes without scans keep their computed maps.
      if (!scanLayersFor(appearance.preset).length) return resolve(null);
      jobs.push({ appearance, cancelled, resolve, reject });
      pump();
    });
  /** Where the last composition ran, for diagnostics. */
  return Object.assign(ask, { mode: () => mode });
}
