import * as THREE from 'three';
import { ratioStops, stressStops, type ViewData } from '../plateGeometry.ts';

/** How the face colours read the stress: against a legend maximum, or as a ratio to the declared yield strength. */
export type FieldSettings = { ratio: boolean; deflection: boolean; maximum: number; yield: number; sqrt?: boolean };
/** The ratio needs a supplied strength and ratio; otherwise the stress scale applies, as on the legend. */
export function fieldSettings(
  data: ViewData,
  field: string,
  colorMaximum?: number | null,
  deflectionMaximum?: number,
  stressSqrt = false,
): FieldSettings {
  const fy = data.model_assessment?.yield.strength_MPa ?? 0;
  const ratio = field === 'yield' && data.model_assessment?.yield.ratio != null && fy > 0;
  const deflection = field === 'deflection';
  return {
    ratio,
    deflection,
    maximum: deflection
      ? (deflectionMaximum ?? Math.abs(data.peak_normal?.signed_mm ?? 0))
      : colorMaximum == null
        ? (data.stress?.max_MPa ?? 0)
        : colorMaximum,
    yield: fy,
    ...(stressSqrt && !ratio && !deflection ? { sqrt: true } : {}),
  };
}

// Same ramps as stressColor and ratioColor, evaluated per vertex and interpolated in linear light.
const FIELD_GLSL = `attribute float stress;
attribute vec3 displacement;
uniform vec3 fieldStress[${stressStops.length}];
uniform vec3 fieldRatio[${ratioStops.length}];
uniform float fieldMaximum, fieldYield;
uniform bool fieldRatioMode, fieldDeflectionMode, fieldSqrtScale;
vec3 fieldColor(float value) {
  if (fieldRatioMode) {
    float x = clamp(value / fieldYield, 0.0, 2.0) * ${((ratioStops.length - 1) / 2).toFixed(1)};
    int i = min(${ratioStops.length - 2}, int(x));
    return mix(fieldRatio[i], fieldRatio[i + 1], x - float(i));
  }
  float norm = fieldMaximum > 0.0 ? clamp(value / fieldMaximum, 0.0, 1.0) : 0.0;
  if (fieldSqrtScale) norm = sqrt(norm);
  float x = norm * ${(stressStops.length - 1).toFixed(1)};
  int i = min(${stressStops.length - 2}, int(x));
  return mix(fieldStress[i], fieldStress[i + 1], x - float(i));
}`;

/** Unlit stress map whose colours come from uniforms: changing the field or its scale only sets `apply`. */
export function createFieldMaterial(clipPlane: THREE.Plane) {
  const uniforms = {
    fieldStress: { value: stressStops },
    fieldRatio: { value: ratioStops },
    fieldMaximum: { value: 0 },
    fieldYield: { value: 0 },
    fieldRatioMode: { value: false },
    fieldDeflectionMode: { value: false },
    fieldSqrtScale: { value: false },
  };
  const material = new THREE.MeshBasicMaterial({
    // Declares vColor; the colour comes from the stress attribute instead of a colour attribute.
    vertexColors: true,
    toneMapped: false,
    side: THREE.DoubleSide,
    clippingPlanes: [clipPlane],
  });
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>\n${FIELD_GLSL}`)
      .replace(
        '#include <color_vertex>',
        'vColor = vec4(fieldColor(fieldDeflectionMode ? abs(displacement.z) : stress), 1.0);',
      );
  };
  material.customProgramCacheKey = () => 'stress-field';
  return {
    material,
    uniforms,
    apply(settings: FieldSettings) {
      uniforms.fieldDeflectionMode.value = settings.deflection;
      uniforms.fieldRatioMode.value = settings.ratio;
      uniforms.fieldMaximum.value = settings.maximum;
      uniforms.fieldYield.value = settings.yield;
      uniforms.fieldSqrtScale.value = Boolean(settings.sqrt && !settings.ratio && !settings.deflection);
    },
  };
}
