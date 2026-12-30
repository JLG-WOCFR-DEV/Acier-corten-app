import {
  isPreferencesStorageArea,
  readOptionalPreference,
  writeOptionalPreference,
} from '../services/preferencesStore.ts';

export type GraphicsQualityMode = 'auto' | 'leger' | 'standard';
export type ResolvedGraphicsQuality = 'leger' | 'standard';

export type GraphicsProfile = {
  quality: ResolvedGraphicsQuality;
  maxPixelRatio: number;
  antialias: boolean;
  shadows: boolean;
  shadowMapSize: number;
  noTile: boolean;
  maxAnisotropy: number;
};

export type HardwareProbe = {
  deviceMemory?: number;
  hardwareConcurrency?: number;
  gpuRenderer?: string | null;
};

export const GRAPHICS_QUALITY_KEY = 'oxypanel.graphicsQuality';

const LOW_POWER_GPU =
  /swiftshader|llvmpipe|software|microsoft basic render|mesa intel|mali-|adreno|powervr|videocore|\bintel\b(?!.*\barc\b).*(?:hd|uhd|iris|graphics)/i;

let cachedGpuRenderer: string | null = null;
const listeners = new Set<(mode: GraphicsQualityMode) => void>();
let listeningStorage = false;

export function parseGraphicsQuality(raw: string | null | undefined): GraphicsQualityMode {
  return raw === 'leger' || raw === 'standard' ? raw : 'auto';
}

export function serializeGraphicsQuality(mode: GraphicsQualityMode): GraphicsQualityMode {
  return parseGraphicsQuality(mode);
}

export function rememberGpuRenderer(renderer: string | null | undefined) {
  const next = renderer?.trim() || null;
  if (!next || next === cachedGpuRenderer) return;
  cachedGpuRenderer = next;
}

export function detectWebglRendererName(renderer: { getContext(): WebGLRenderingContext | WebGL2RenderingContext }) {
  try {
    const gl = renderer.getContext();
    const info = gl.getExtension('WEBGL_debug_renderer_info');
    if (!info) return null;
    const gpu = String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL));
    rememberGpuRenderer(gpu);
    return gpu;
  } catch {
    return null;
  }
}

export function knownGpuRenderer() {
  return cachedGpuRenderer;
}

export function detectLowPowerHardware(probe?: HardwareProbe): boolean {
  const nav = (globalThis as { navigator?: { deviceMemory?: number; hardwareConcurrency?: number } }).navigator;
  const memory = probe && 'deviceMemory' in probe ? probe.deviceMemory : nav?.deviceMemory;
  const cores = probe && 'hardwareConcurrency' in probe ? probe.hardwareConcurrency : nav?.hardwareConcurrency;
  const gpu = probe && 'gpuRenderer' in probe ? probe.gpuRenderer : cachedGpuRenderer;
  if (typeof memory === 'number' && memory > 0 && memory <= 4) return true;
  if (typeof cores === 'number' && cores > 0 && cores <= 4) return true;
  if (gpu && LOW_POWER_GPU.test(gpu)) return true;
  return false;
}

export function resolveGraphicsQuality(mode: GraphicsQualityMode, probe?: HardwareProbe): ResolvedGraphicsQuality {
  if (mode === 'leger' || mode === 'standard') return mode;
  return detectLowPowerHardware(probe) ? 'leger' : 'standard';
}

export function graphicsProfile(quality: ResolvedGraphicsQuality): GraphicsProfile {
  return quality === 'leger'
    ? {
        quality: 'leger',
        maxPixelRatio: 1,
        antialias: false,
        shadows: false,
        shadowMapSize: 512,
        noTile: false,
        maxAnisotropy: 1,
      }
    : {
        quality: 'standard',
        maxPixelRatio: 2,
        antialias: true,
        shadows: true,
        shadowMapSize: 2048,
        noTile: true,
        maxAnisotropy: 8,
      };
}

export function resolveGraphicsProfile(mode: GraphicsQualityMode, probe?: HardwareProbe): GraphicsProfile {
  return graphicsProfile(resolveGraphicsQuality(mode, probe));
}

export function readGraphicsQuality(): GraphicsQualityMode {
  return parseGraphicsQuality(readOptionalPreference(GRAPHICS_QUALITY_KEY));
}

export function writeGraphicsQuality(mode: GraphicsQualityMode): GraphicsQualityMode {
  const next = serializeGraphicsQuality(mode);
  writeOptionalPreference(GRAPHICS_QUALITY_KEY, next);
  for (const listener of listeners) listener(next);
  return next;
}

export function subscribeGraphicsQuality(listener: (mode: GraphicsQualityMode) => void) {
  listeners.add(listener);
  if (!listeningStorage && typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
    listeningStorage = true;
    window.addEventListener('storage', (event) => {
      if (event.key !== GRAPHICS_QUALITY_KEY || !isPreferencesStorageArea(event.storageArea)) return;
      const next = parseGraphicsQuality(event.newValue);
      for (const fn of listeners) fn(next);
    });
  }
  return () => {
    listeners.delete(listener);
  };
}
