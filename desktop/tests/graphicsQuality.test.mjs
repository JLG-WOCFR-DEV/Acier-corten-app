import test from 'node:test';
import assert from 'node:assert/strict';
import {
  GRAPHICS_QUALITY_KEY,
  detectLowPowerHardware,
  graphicsProfile,
  parseGraphicsQuality,
  rememberGpuRenderer,
  resolveGraphicsProfile,
  resolveGraphicsQuality,
  serializeGraphicsQuality,
} from '../src/view3d/graphicsQuality.ts';

test('graphics quality preference parses safely and falls back to auto', () => {
  assert.equal(GRAPHICS_QUALITY_KEY, 'oxypanel.graphicsQuality');
  assert.equal(parseGraphicsQuality('auto'), 'auto');
  assert.equal(parseGraphicsQuality('leger'), 'leger');
  assert.equal(parseGraphicsQuality('standard'), 'standard');
  for (const invalid of [null, undefined, '', 'high', 'leger ', 'STANDARD']) {
    assert.equal(parseGraphicsQuality(invalid), 'auto');
  }
  assert.equal(serializeGraphicsQuality('leger'), 'leger');
  assert.equal(serializeGraphicsQuality('standard'), 'standard');
  assert.equal(serializeGraphicsQuality('auto'), 'auto');
});

test('lightweight hardware detection catches low RAM, low cores, software and iGPU renderers', () => {
  assert.equal(detectLowPowerHardware({ deviceMemory: 4, hardwareConcurrency: 8, gpuRenderer: 'Apple M4' }), true);
  assert.equal(detectLowPowerHardware({ deviceMemory: 16, hardwareConcurrency: 4, gpuRenderer: 'NVIDIA RTX 4080' }), true);
  assert.equal(detectLowPowerHardware({ deviceMemory: 16, hardwareConcurrency: 8, gpuRenderer: 'ANGLE (Google, SwiftShader)' }), true);
  assert.equal(detectLowPowerHardware({ deviceMemory: 16, hardwareConcurrency: 8, gpuRenderer: 'Intel(R) UHD Graphics 620' }), true);
  assert.equal(detectLowPowerHardware({ deviceMemory: 16, hardwareConcurrency: 8, gpuRenderer: 'Mesa Intel(R) HD Graphics 520' }), true);
  assert.equal(detectLowPowerHardware({ deviceMemory: 16, hardwareConcurrency: 8, gpuRenderer: 'Apple M4' }), false);
  assert.equal(detectLowPowerHardware({ deviceMemory: 16, hardwareConcurrency: 8, gpuRenderer: 'NVIDIA GeForce RTX 4080' }), false);
  assert.equal(detectLowPowerHardware({ deviceMemory: 16, hardwareConcurrency: 8, gpuRenderer: 'Intel(R) Arc(TM) A770 Graphics' }), false);
});

test('explicit quality overrides hardware detection and profiles cap light mode features', () => {
  const weak = { deviceMemory: 2, hardwareConcurrency: 2, gpuRenderer: 'SwiftShader' };
  const strong = { deviceMemory: 32, hardwareConcurrency: 12, gpuRenderer: 'Apple M4' };
  assert.equal(resolveGraphicsQuality('auto', weak), 'leger');
  assert.equal(resolveGraphicsQuality('auto', strong), 'standard');
  assert.equal(resolveGraphicsQuality('standard', weak), 'standard');
  assert.equal(resolveGraphicsQuality('leger', strong), 'leger');

  const light = graphicsProfile('leger');
  assert.equal(light.maxPixelRatio, 1);
  assert.equal(light.antialias, false);
  assert.equal(light.shadows, false);
  assert.equal(light.shadowMapSize, 512);
  assert.equal(light.noTile, false);
  assert.equal(light.maxAnisotropy, 1);

  const standard = resolveGraphicsProfile('standard', weak);
  assert.equal(standard.maxPixelRatio, 2);
  assert.equal(standard.antialias, true);
  assert.equal(standard.shadows, true);
  assert.equal(standard.shadowMapSize, 2048);
  assert.equal(standard.noTile, true);

  rememberGpuRenderer('ANGLE (Intel, Intel(R) UHD Graphics 630)');
  assert.equal(resolveGraphicsQuality('auto', { deviceMemory: 16, hardwareConcurrency: 8 }), 'leger');
});
