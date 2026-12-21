import { findingMessage } from './journeyMessages.ts';
import { publishedBriefLines } from './oxymaxPublic.ts';
import { maskImageSize } from './cutting/maskImages.ts';
import type { Verdict } from './verdictDisplay';
import type { WorkshopProfile } from './workshopForm';

export type LocalDesign = {
  selected: number;
  edited?: boolean;
  prompt?: string;
  target: number;
  tolerance: number;
  candidates: {
    variant: number;
    attempt: number;
    model: string;
    raw: string;
    model_output?: string;
    seconds: number;
  }[];
};
export type CuttingSpec = {
  width_mm: number;
  height_mm: number;
  thickness_mm: number;
  bridge_mm: number;
  hole_mm: number;
  border_mm: number;
  tolerance_mm: number;
  process: 'laser' | 'plasma' | 'to_confirm';
  material: string;
  supplier: string;
  stock_reference?: string;
  protected_zones?: [number, number, number, number][];
};
export function withoutStockReference(spec: CuttingSpec): CuttingSpec {
  const { stock_reference: _removed, ...rest } = spec;
  return rest;
}

/** B1: optional creative composition cues; a plain text brief stays valid without any of them. */
export type CompositionIntent = {
  rhythm?: 'regular' | 'organic' | 'clustered' | 'gradient';
  dense_zones?: 'none' | 'bottom' | 'center' | 'top' | 'left' | 'right';
  dominant_direction?: 'vertical' | 'horizontal' | 'diagonal' | 'radial';
  asymmetry?: 'low' | 'medium' | 'high';
  viewpoint?: 'seated_terrace' | 'standing_street' | 'upper_floor' | 'close_passage';
  preserve_detail?: string;
  forbidden_repetitions?: string;
};

const RHYTHM_LABELS: Record<NonNullable<CompositionIntent['rhythm']>, string> = {
  regular: 'régulier',
  organic: 'organique',
  clustered: 'en amas',
  gradient: 'progressif',
};
const DENSE_ZONE_LABELS: Record<NonNullable<CompositionIntent['dense_zones']>, string> = {
  none: 'aucune zone densifiée',
  bottom: 'bas du panneau plus dense',
  center: 'bande centrale plus dense',
  top: 'haut du panneau plus dense',
  left: 'côté gauche plus dense',
  right: 'côté droit plus dense',
};
const DIRECTION_LABELS: Record<NonNullable<CompositionIntent['dominant_direction']>, string> = {
  vertical: 'verticale',
  horizontal: 'horizontale',
  diagonal: 'diagonale',
  radial: 'rayonnante',
};
const ASYMMETRY_LABELS: Record<NonNullable<CompositionIntent['asymmetry']>, string> = {
  low: 'faible',
  medium: 'modérée',
  high: 'marquée',
};
const VIEWPOINT_LABELS: Record<NonNullable<CompositionIntent['viewpoint']>, string> = {
  seated_terrace: 'terrasse assise (occulter surtout le bas et le milieu)',
  standing_street: 'rue debout (occulter à hauteur des yeux)',
  upper_floor: 'vue depuis un étage (limiter les fuites plongeantes)',
  close_passage: 'passage proche (éviter les grandes trouées directes)',
};

export function compositionLines(intent?: CompositionIntent | null): string[] {
  if (!intent) return [];
  const lines: string[] = [];
  if (intent.rhythm) lines.push(`Rythme : ${RHYTHM_LABELS[intent.rhythm]}.`);
  if (intent.dense_zones) lines.push(`Zones denses : ${DENSE_ZONE_LABELS[intent.dense_zones]}.`);
  if (intent.dominant_direction) lines.push(`Direction dominante : ${DIRECTION_LABELS[intent.dominant_direction]}.`);
  if (intent.asymmetry) lines.push(`Asymétrie : ${ASYMMETRY_LABELS[intent.asymmetry]}.`);
  if (intent.viewpoint) lines.push(`Point de vue d’usage : ${VIEWPOINT_LABELS[intent.viewpoint]}.`);
  if (intent.preserve_detail?.trim()) lines.push(`Détail à préserver : ${intent.preserve_detail.trim()}.`);
  if (intent.forbidden_repetitions?.trim())
    lines.push(`Répétitions à éviter : ${intent.forbidden_repetitions.trim()}.`);
  return lines;
}

/** B1: explicitly separates parameters enforced by the deterministic engine from prompt/image guidance. */
export function explainCompositionDrivers(spec: CuttingSpec, intent?: CompositionIntent | null) {
  const driven_by_engine: string[] = [
    `Format ${spec.width_mm} × ${spec.height_mm} mm`,
    `Bordure continue ≥ ${spec.border_mm} mm`,
    `Attaches ≥ ${spec.bridge_mm} mm · ouvertures ≥ ${spec.hole_mm} mm`,
    ...(spec.protected_zones?.length
      ? [`${spec.protected_zones.length} réserve(s) de métal plein imposée(s) sur le gabarit`]
      : []),
  ];
  const prompt_and_image_guidance = compositionLines(intent);
  return { driven_by_engine, prompt_and_image_guidance };
}

export type ImageMaskImport = {
  spec: CuttingSpec;
  local_attachments?: boolean;
  prompt: string;
  description: string;
  target: number;
  tolerance: number;
  workshop?: WorkshopProfile;
  arbitration?: BriefArbitration;
};
export type CuttingFinding = {
  code: string;
  severity: string;
  message: string;
  position_mm?: number[] | null;
  cluster_bounds_mm?: number[];
  evidence: Record<string, unknown>;
};
export type CuttingCheck = {
  geometry_status: string;
  manufacturing_status: string;
  preview_svg: string;
  source_sha256: string;
  spec: CuttingSpec;
  findings: CuttingFinding[];
  metrics: { metal_components: number; holes: number; open_area_percent: number; mass_kg: number };
  // Absent from a check made before the per-criterion verdict.
  verdict?: Verdict;
};

/** Heading of a check: the verdict label (qualified while thresholds are provisional), never a bare « vérifié ». */
export function checkHeading(check: Pick<CuttingCheck, 'geometry_status' | 'findings' | 'verdict'>): string {
  if (check.verdict?.label) return check.verdict.label;
  if (check.geometry_status === 'rejected') return 'Motif à corriger';
  return check.findings.length ? 'Observations à examiner' : 'Aucune observation, seuils provisoires';
}

export function canRepairWithBridges(check: Pick<CuttingCheck, 'geometry_status' | 'findings'>): boolean {
  const errors = check.findings.filter((f) => f.severity === 'error');
  return (
    check.geometry_status === 'rejected' && errors.length > 0 && errors.every((f) => f.code === 'DISCONNECTED_METAL')
  );
}

export function initialCuttingSpec(settings?: Record<string, any>): CuttingSpec {
  return {
    width_mm: settings?.panel_width_mm ?? 900,
    height_mm: settings?.panel_height_mm ?? 1800,
    thickness_mm: settings?.thickness_mm ?? 3,
    bridge_mm: settings?.ligament_alert_mm ?? settings?.thickness_mm ?? 3,
    hole_mm: settings?.hole_alert_mm ?? 3,
    border_mm: Math.max(settings?.ligament_alert_mm ?? 8, 20),
    tolerance_mm: settings?.tolerance_mm ?? 0.15,
    process: 'laser',
    material: 'Acier Corten — nuance à confirmer',
    supplier: 'Oxymax (Bretagne)',
  };
}

/** Populate brief thresholds and workshop metadata from a loaded workshop profile without mutating it. */
export function applyWorkshopProfileToSpec(
  spec: CuttingSpec,
  profile: WorkshopProfile,
): { spec: CuttingSpec; applied: string[] } {
  const next: CuttingSpec = { ...spec };
  const applied: string[] = [];
  const supplier = profile.name?.trim();
  if (supplier) {
    if (supplierKey(supplier) !== supplierKey(next.supplier)) delete next.stock_reference;
    next.supplier = supplier.slice(0, 120);
    applied.push('atelier');
  }
  const mmValue = (rule?: { measurement?: unknown }) => {
    const m = rule?.measurement as { unit?: string; value?: unknown } | null | undefined;
    return m && m.unit === 'mm' && typeof m.value === 'number' && Number.isFinite(m.value) && m.value > 0
      ? m.value
      : null;
  };
  const bridges = mmValue(profile.rules?.bridges);
  if (bridges !== null) {
    next.bridge_mm = bridges;
    applied.push('ponts');
  }
  const holes = mmValue(profile.rules?.holes);
  if (holes !== null) {
    next.hole_mm = holes;
    applied.push('ouvertures');
  }
  const borders = mmValue(profile.rules?.borders);
  if (borders !== null) {
    next.border_mm = borders;
    applied.push('bordures');
  }
  const tolerance = mmValue(profile.rules?.tolerance);
  if (tolerance !== null) {
    next.tolerance_mm = tolerance;
    applied.push('tolérance');
  }
  const proc = profile.rules?.process?.measurement as { process?: string } | null | undefined;
  if (proc?.process) {
    const mapped =
      proc.process === 'laser_fibre'
        ? 'laser'
        : proc.process === 'plasma' || proc.process === 'to_confirm'
          ? proc.process
          : null;
    if (mapped) {
      if (mapped !== next.process) delete next.stock_reference;
      next.process = mapped;
      applied.push('procédé');
    }
  }
  const mat = profile.rules?.material?.value?.trim();
  if (mat) {
    if (mat.slice(0, 120) !== next.material) delete next.stock_reference;
    next.material = mat.slice(0, 120);
    applied.push('matière');
  }
  return { spec: next, applied };
}

export function cuttingSpecIssue(spec: CuttingSpec): string {
  for (const key of [
    'width_mm',
    'height_mm',
    'thickness_mm',
    'bridge_mm',
    'hole_mm',
    'border_mm',
    'tolerance_mm',
  ] as const)
    if (!Number.isFinite(spec[key]) || spec[key] <= 0)
      return 'Toutes les dimensions doivent être des nombres strictement positifs.';
  const span = Math.min(spec.width_mm, spec.height_mm);
  if (Math.max(spec.border_mm, spec.bridge_mm, spec.hole_mm) * 2 >= span)
    return 'Les ponts, ouvertures et bordures doivent laisser de la place au motif.';
  if (spec.tolerance_mm > span / 100) return 'La tolérance doit rester inférieure ou égale à 1 % du plus petit côté.';
  if (!spec.material.trim() || spec.material.length > 120) return 'Renseignez la matière (120 caractères maximum).';
  if (
    spec.protected_zones?.some(
      ([x, y, w, h]) =>
        ![x, y, w, h].every(Number.isFinite) ||
        x < 0 ||
        y < 0 ||
        w <= 0 ||
        h <= 0 ||
        x + w > spec.width_mm ||
        y + h > spec.height_mm,
    )
  )
    return 'Chaque rectangle de métal réservé doit tenir dans le panneau.';
  if (!spec.supplier.trim() || spec.supplier.length > 120) return 'Renseignez l’atelier (120 caractères maximum).';
  return '';
}

const processNames = { laser: 'laser', plasma: 'plasma', to_confirm: 'à confirmer avec l’atelier' };
const ruleLabels: Record<string, string> = {
  material: 'Matière',
  thicknesses: 'Épaisseurs',
  bridges: 'Ponts',
  holes: 'Ouvertures',
  borders: 'Bordures',
  tolerance: 'Tolérances',
  dxf: 'DXF',
  finish: 'Finition',
  handling: 'Manutention',
  quantities: 'Quantités',
  long_bridges: 'Ponts longs',
  open_area: 'Ajour global',
};

const supplierKey = (name: string) =>
  name
    .trim()
    .toLowerCase()
    .replace(/\s+/g, ' ')
    .replace(/^oxymax \(bretagne\)$/, 'oxymax');

function matchesWorkshop(spec: CuttingSpec, profile?: WorkshopProfile | null) {
  const declaredProcess = profile?.rules.process?.measurement;
  return (
    !!profile &&
    supplierKey(profile.name) === supplierKey(spec.supplier) &&
    (!declaredProcess ||
      !('process' in declaredProcess) ||
      declaredProcess.process === 'to_confirm' ||
      spec.process === 'to_confirm' ||
      declaredProcess.process === (spec.process === 'laser' ? 'laser_fibre' : spec.process))
  );
}

// Integrate the union inside the frame so overlapping reserved rectangles count only once.
function requiredMetalPercent(spec: CuttingSpec, border: number) {
  const { width_mm: w, height_mm: h } = spec;
  const rects = (spec.protected_zones ?? [])
    .map(([x, y, width, height]) => [
      Math.max(x, border),
      Math.max(y, border),
      Math.min(x + width, w - border),
      Math.min(y + height, h - border),
    ])
    .filter(([left, top, right, bottom]) => right > left && bottom > top);
  const edges = [...new Set(rects.flatMap(([left, , right]) => [left, right]))].sort((a, b) => a - b);
  let area = w * h - (w - 2 * border) * (h - 2 * border);
  for (let i = 1; i < edges.length; i++) {
    const left = edges[i - 1],
      right = edges[i];
    let coveredTo = border;
    for (const [, top, , bottom] of rects
      .filter(([x, , end]) => x <= left && end >= right)
      .sort((a, b) => a[1] - b[1])) {
      area += (right - left) * Math.max(0, bottom - Math.max(top, coveredTo));
      coveredTo = Math.max(coveredTo, bottom);
    }
  }
  return (100 * area) / (w * h);
}

export type BriefContradiction = {
  code: 'open_area_conflict';
  title: string;
  detail: string;
  ruleStatus: 'provisional' | 'confirmed';
  ruleSource: string;
  maxOpenPercent: number;
  minPanelOpenPercent: number;
  recommendedTargetPercent: number;
};

export type BriefArbitrationValues = {
  target_percent: number;
  tolerance_points: number;
  min_open_percent: number;
};

/** D11: explicit author decision recorded in the brief when a target conflicts with the open-area rule. */
export type BriefArbitration = {
  schema_version: 1;
  code: 'open_area_conflict';
  choice: 'adjust_target' | 'explore_study';
  author: string;
  reason: string;
  decided_utc: string;
  before: BriefArbitrationValues;
  after: BriefArbitrationValues;
  unit: '%';
  rule_reference: {
    rule: 'open_area';
    status: 'provisional' | 'confirmed';
    max_open_percent: number;
    source: string;
  };
  scope_key: string;
};

function openAreaRuleContext(spec: CuttingSpec, profile?: WorkshopProfile | null) {
  const matching = matchesWorkshop(spec, profile);
  const openRule = matching ? (profile?.rules as Record<string, any> | undefined)?.open_area : undefined;
  const measured = openRule?.measurement;
  const hasProfileOpen =
    measured &&
    typeof measured === 'object' &&
    'value' in measured &&
    typeof measured.value === 'number' &&
    Number.isFinite(measured.value);
  const maxOpenPercent = hasProfileOpen ? measured.value : 50;
  const ruleStatus: 'provisional' | 'confirmed' =
    hasProfileOpen && openRule?.status === 'confirmed' ? 'confirmed' : 'provisional';
  const ruleSource =
    hasProfileOpen && typeof openRule?.source === 'string' && openRule.source.trim()
      ? openRule.source.trim().slice(0, 200)
      : hasProfileOpen
        ? `Profil atelier (${profile?.name || spec.supplier})`
        : 'Repère provisoire par défaut (50 % d’ajour max)';
  return { maxOpenPercent, ruleStatus, ruleSource };
}

/** Deterministic scope key: changing target, tolerance, rule, profile or format reopens D11 arbitration. */
export function arbitrationScopeKey(
  spec: CuttingSpec,
  target: number,
  tolerance: number,
  profile?: WorkshopProfile | null,
): string {
  const { maxOpenPercent, ruleStatus, ruleSource } = openAreaRuleContext(spec, profile);
  return JSON.stringify([
    spec.width_mm,
    spec.height_mm,
    spec.thickness_mm,
    spec.supplier,
    spec.process,
    target,
    tolerance,
    maxOpenPercent,
    ruleStatus,
    ruleSource,
  ]);
}

/** True only when the recorded arbitration still matches the current brief, target, tolerance, rule and format. */
export function arbitrationMatches(
  arbitration: BriefArbitration | null | undefined,
  spec: CuttingSpec,
  target: number,
  tolerance: number,
  profile?: WorkshopProfile | null,
): boolean {
  if (!arbitration) return false;
  return arbitration.scope_key === arbitrationScopeKey(spec, target, tolerance, profile);
}

/** When only part of the target±tolerance band exceeds the open-area limit, return the compatible metal band. */
export function compatibleOpenAreaBand(
  spec: CuttingSpec,
  target: number,
  tolerance: number,
  profile?: WorkshopProfile | null,
): {
  minMetalPercent: number;
  maxMetalPercent: number;
  maxOpenPercent: number;
  ruleStatus: 'provisional' | 'confirmed';
} | null {
  if (!(Number.isFinite(target) && Number.isFinite(tolerance) && target > 0 && target < 100 && tolerance > 0)) {
    return null;
  }
  const { maxOpenPercent, ruleStatus } = openAreaRuleContext(spec, profile);
  const minMetal = Math.max(0, target - tolerance);
  const maxMetal = Math.min(100, target + tolerance);
  const minOpen = Math.max(0, 100 - maxMetal);
  const maxOpen = Math.min(100, 100 - minMetal);
  if (minOpen <= maxOpenPercent + 1e-8 && maxOpen > maxOpenPercent + 1e-8) {
    return {
      minMetalPercent: Math.max(minMetal, 100 - maxOpenPercent),
      maxMetalPercent: maxMetal,
      maxOpenPercent,
      ruleStatus,
    };
  }
  return null;
}

/** Build a validated D11 arbitration record from an explicit author choice. */
export function buildArbitration(input: {
  choice: 'adjust_target' | 'explore_study';
  author: string;
  reason: string;
  contradiction: BriefContradiction;
  spec: CuttingSpec;
  target: number;
  tolerance: number;
  profile?: WorkshopProfile | null;
  now?: Date;
}): BriefArbitration {
  const author = input.author.trim();
  const reason = input.reason.trim();
  if (!author) throw new Error('Renseignez le nom de l’auteur de l’arbitrage.');
  if (!reason) throw new Error('Renseignez le motif de l’arbitrage.');
  const afterTarget = input.choice === 'adjust_target' ? input.contradiction.recommendedTargetPercent : input.target;
  const beforeMinOpen = Math.max(0, 100 - (input.target + input.tolerance));
  const afterMinOpen = Math.max(0, 100 - (afterTarget + input.tolerance));
  return {
    schema_version: 1,
    code: 'open_area_conflict',
    choice: input.choice,
    author,
    reason,
    decided_utc: (input.now ?? new Date()).toISOString(),
    before: {
      target_percent: input.target,
      tolerance_points: input.tolerance,
      min_open_percent: beforeMinOpen,
    },
    after: {
      target_percent: afterTarget,
      tolerance_points: input.tolerance,
      min_open_percent: afterMinOpen,
    },
    unit: '%',
    rule_reference: {
      rule: 'open_area',
      status: input.contradiction.ruleStatus,
      max_open_percent: input.contradiction.maxOpenPercent,
      source: input.contradiction.ruleSource,
    },
    scope_key: arbitrationScopeKey(input.spec, afterTarget, input.tolerance, input.profile),
  };
}

/** Detect contradictory brief targets before invoking AI generation (e.g. 30 % metal ± 5 pts vs 50 % open-area limit). */
export function briefContradictions(
  spec: CuttingSpec,
  target: number,
  tolerance: number,
  profile?: WorkshopProfile | null,
): BriefContradiction[] {
  if (!(Number.isFinite(target) && Number.isFinite(tolerance) && target > 0 && target < 100 && tolerance > 0)) {
    return [];
  }
  const { maxOpenPercent, ruleStatus, ruleSource } = openAreaRuleContext(spec, profile);
  const minPanelOpenPercent = Math.max(0, 100 - (target + tolerance));
  if (minPanelOpenPercent <= maxOpenPercent + 1e-8) return [];
  const recommendedTargetPercent = Math.min(99, Math.max(1, Number((100 - maxOpenPercent + tolerance).toFixed(2))));
  const statusText =
    ruleStatus === 'confirmed'
      ? `seuil d’ajour confirmé par l’atelier (${maxOpenPercent} %)`
      : `repère d’ajour provisoire (${maxOpenPercent} %, à confirmer par l’atelier)`;
  return [
    {
      code: 'open_area_conflict',
      title: 'Cible d’occultation en conflit avec le repère d’ajour',
      detail: `Avec ${target} % de métal ± ${tolerance} points, le panneau restera ouvert à au moins ${minPanelOpenPercent.toFixed(1).replace('.', ',')} %, au-delà du ${statusText}. Ajustez la cible à ${recommendedTargetPercent} % ± ${tolerance} points ou enregistrez un arbitrage « Étude » avant de solliciter l’IA.`,
      ruleStatus,
      ruleSource,
      maxOpenPercent,
      minPanelOpenPercent,
      recommendedTargetPercent,
    },
  ];
}

/** A PNG mask for the image importer. The geometric check runs after vectorisation. */
export function imageMaskBrief(
  brief: string,
  spec: CuttingSpec,
  target: number,
  tolerance: number,
  profile?: WorkshopProfile | null,
  intent?: CompositionIntent | null,
): { prompt: string; issue: string; layout?: { border: number; minimum: number } } {
  const issue = cuttingSpecIssue(spec);
  if (issue) return { prompt: '', issue };
  if (!brief.trim() || brief.length > 2000)
    return { prompt: '', issue: 'Décrivez le motif (2 000 caractères maximum).' };
  if (!(target > 0 && target < 100 && tolerance > 0 && tolerance <= 25))
    return { prompt: '', issue: 'Choisissez une occultation entre 0 et 100 % et une tolérance entre 0 et 25 points.' };
  if (profile && !matchesWorkshop(spec, profile))
    return { prompt: '', issue: 'Accordez le fournisseur et le procédé du brief avec le profil atelier.' };

  const factors = profile?.rules.thickness_factors?.measurement;
  const process = profile?.rules.process?.measurement;
  const declared = process && 'process' in process ? process.process : 'to_confirm';
  const effective = declared === 'to_confirm' ? spec.process : declared;
  const conservative = effective === 'plasma' || effective === 'to_confirm';
  function minimum(key: 'bridges' | 'holes' | 'borders', value: number) {
    const measure = profile?.rules[key]?.measurement;
    const absolute = measure && 'unit' in measure && measure.unit === 'mm' && 'value' in measure ? measure.value : 0;
    const fallback = conservative ? (key === 'holes' ? 1.5 : 2) : 1;
    const factor = (factors && 'bridges' in factors ? factors[key] : null) ?? fallback;
    return Math.max(absolute, value, spec.thickness_mm * factor);
  }
  const bridge = minimum('bridges', spec.bridge_mm);
  const opening = minimum('holes', spec.hole_mm);
  const border = minimum('borders', Math.max(spec.bridge_mm, spec.border_mm));
  const { width_mm: w, height_mm: h } = spec;
  if (Math.min(w, h) - 2 * border < opening)
    return { prompt: '', issue: 'Le cadre laisse trop peu de place pour une ouverture de la largeur demandée.' };
  const requiredPercent = requiredMetalPercent(spec, border);
  if (requiredPercent > target + tolerance + 1e-8)
    return {
      prompt: '',
      issue: `Le métal imposé par le cadre et les zones réservées occupe déjà ${requiredPercent.toFixed(1)} % du panneau. Augmentez la cible ou adaptez le cadre.`,
    };
  const zones = spec.protected_zones?.map(
    ([x, y, width, height]) => `x ${x}, y ${y}, largeur ${width}, hauteur ${height} mm`,
  );
  const smallestFeature = Math.min(border, bridge, opening);
  const pixels = maskImageSize(spec, smallestFeature);
  const composition = compositionLines(intent);
  const prompt = [
    'Génère une seule image PNG opaque du masque de découpe, vue de face, à plat. Livre uniquement le dessin.',
    `Motif à représenter : ${brief.trim()}`,
    ...(composition.length ? [`Composition souhaitée : ${composition.join(' ')}`] : []),
    `Le panneau entier mesure ${w} × ${h} mm (largeur × hauteur). Respecte ces proportions. Si le format de sortie diffère, centre le panneau entier sur du blanc uni pour permettre un recadrage au contour extérieur du cadre noir. Au format demandé, le cadre touche les quatre bords.`,
    `Si un gabarit PNG est joint, conserve ses proportions, son cadre et ses zones noires. Dessine le motif dans le blanc intérieur. Les réserves intérieures doivent rejoindre le métal continu.`,
    `Le gabarit mesure ${pixels.width} × ${pixels.height} pixels. Garde cette résolution si possible. Vise au moins quatre pixels sur la plus petite largeur du dessin.`,
    `Noir pur = métal conservé. Blanc pur = ouvertures traversantes. Vise ${target} % de noir, cadre compris, à ±${tolerance} points.`,
    `Minimums de dessin : cadre noir continu de ${border} mm sur les quatre côtés, ponts noirs de ${bridge} mm, passages blancs de ${opening} mm. Applique la largeur des ponts aux attaches entre deux masses. Une pointe libre peut s’effiler.`,
    ...(zones?.length
      ? [`Garde ces rectangles entièrement noirs (origine en haut à gauche) : ${zones.join(' / ')}.`]
      : []),
    'Rattache chaque surface noire au cadre par du métal continu. Élargis les raccords et relie les longs éléments en deux endroits lorsque le motif le permet. Préserve les pointes libres et le blanc entre les feuilles. Espace les petites ouvertures répétées.',
    'Préserve la silhouette et le rythme du motif en simplifiant d’abord les nervures, encoches et autres détails fins. Aplats nets sur toute la surface. Exclus perspective, texture, ombres, texte et cotes.',
  ].join('\n');
  return { prompt, issue: '', layout: { border, minimum: smallestFeature } };
}

export function buildCuttingPrompt(
  brief: string,
  spec: CuttingSpec,
  profile?: WorkshopProfile | null,
  intent?: CompositionIntent | null,
): string {
  const issue = cuttingSpecIssue(spec);
  if (issue) throw Error(issue);
  if (!brief.trim() || brief.length > 2000) throw Error('Décrivez le motif (2 000 caractères maximum).');
  const matchingWorkshop = matchesWorkshop(spec, profile);
  const workshop =
    matchingWorkshop && profile
      ? Object.entries(profile.rules)
          .filter(([, r]) => r.value.trim())
          .map(
            ([key, r]) =>
              `- ${ruleLabels[key] ?? key} : ${r.value} [${r.status === 'confirmed' ? 'confirmation déclarée' : 'provisoire'} ; source : ${r.source || 'à renseigner'} ; date : ${r.date || 'à renseigner'} ; confirmé par : ${r.confirmed_by || 'à renseigner'}]`,
          )
          .join('\n')
      : '';
  const stockLabels = {
    capacity: 'capacité machine',
    quote: 'sur devis',
    confirmed: 'confirmée pour la commande source, à reconfirmer pour un nouveau dessin',
  };
  const stock = profile?.stock?.filter(
    (row) =>
      matchingWorkshop &&
      (!spec.stock_reference || row.reference === spec.stock_reference) &&
      row.grade === spec.material &&
      row.thickness_mm === spec.thickness_mm &&
      row.process === (spec.process === 'laser' ? 'laser_fibre' : spec.process) &&
      Math.min(row.width_mm ?? 0, row.height_mm ?? 0) >= Math.min(spec.width_mm, spec.height_mm) &&
      Math.max(row.width_mm ?? 0, row.height_mm ?? 0) >= Math.max(spec.width_mm, spec.height_mm),
  );
  const composition = compositionLines(intent);
  return `Conçois un motif vectoriel pour un panneau ajouré découpé au ${processNames[spec.process]}.
Motif souhaité : ${brief.trim()}${composition.length ? '\n' + composition.map((line) => `- ${line}`).join('\n') : ''}

PARAMÈTRES DU BRIEF
${profile && !matchingWorkshop ? 'Le profil chargé diffère du fournisseur ou du procédé demandé. Confirmer les règles auprès de cet atelier.' : ''}
${stock ? `Références déclarées · profil révision ${profile!.revision} : ${stock.map((row) => row.reference + ' (' + stockLabels[row.availability] + ', ' + row.source + ', ' + row.date + ')').join(', ') || 'disponibilité à confirmer'}` : ''}
- Atelier cible : ${spec.supplier.trim()}. Ses règles chiffrées restent à confirmer ; ne leur attribue pas de valeurs sans source.
${supplierKey(spec.supplier) === 'oxymax' ? '- ' + publishedBriefLines() : ''}
- Un seul panneau, largeur ${spec.width_mm} mm, hauteur ${spec.height_mm} mm.
- Matière : ${spec.material.trim()}. Épaisseur : ${spec.thickness_mm} mm.
- Largeur minimale des ponts de métal : ${spec.bridge_mm} mm.
- Largeur minimale des ouvertures : ${spec.hole_mm} mm.
- Bordure extérieure pleine, continue sur les quatre côtés : ${spec.border_mm} mm minimum.
${spec.protected_zones?.length ? 'Rectangles à conserver en métal plein (X, Y, largeur, hauteur en mm, origine en haut à gauche) : ' + JSON.stringify(spec.protected_zones) : ''}
- Tolérance de discrétisation des courbes pour le contrôle : ${spec.tolerance_mm} mm. Ce n’est pas une tolérance de fabrication.
Ces seuils sont des exigences du brief, à faire confirmer par l’atelier pour cette matière et cette épaisseur ; ne les présente pas comme une norme universelle.
${workshop ? `\nPROFIL ATELIER ENREGISTRÉ — ${profile!.name || 'atelier non renseigné'}, révision ${profile!.revision}\n${workshop}\nSi une déclaration contredit un paramètre chiffré du brief, signale le conflit avant de produire le SVG.\n` : ''}
CONCEPTION POUR LA DÉCOUPE
- Noir = métal conservé ; blanc ou vide = matière retirée. Un fond blanc ne conserve aucun métal.
- Conserve une seule pièce de métal connectée à la bordure : aucun îlot flottant, feuille isolée ou branche détachée. Pour un arbre, relie le tronc et toutes les branches et feuilles conservées entre eux et à la bordure par des ponts suffisamment larges.
- Arrondis les transitions et évite les pointes, fentes fines et étranglements. Respecte les seuils en tout point, y compris entre deux évidements et entre un évidement et le bord.
- Aucun contour ouvert, auto-intersection, doublon, contour tangent ou croisé. Pas de trait de coupe commun entre deux contours. Simplifie le motif si les détails empêchent de respecter ces contraintes.
- Dessine les dimensions nominales ; n’applique aucune compensation du trait de coupe (kerf), sauf consigne explicite de l’atelier.

FORMAT SVG ACCEPTÉ PAR L’APPLICATION
- Fournis du code SVG vectoriel, pas une image raster ni une illustration seulement visuelle.
- Racine : <svg xmlns="http://www.w3.org/2000/svg" width="${spec.width_mm}mm" height="${spec.height_mm}mm" viewBox="0 0 ${spec.width_mm} ${spec.height_mm}">. Une unité de coordonnées = un mm ; aucun dessin hors de ce format.
- Privilégie un chemin composé <path fill="black" fill-rule="evenodd" d="…"/> : contour extérieur fermé, puis évidements fermés. Chaque sous-chemin finit explicitement par Z. Aucun chevauchement ambigu.
- Les seuls autres éléments de dessin autorisés sont rect, circle, ellipse et polygon, remplis en noir ou blanc, ainsi que g. Les évidements blancs se placent après le métal noir.
- Aucun stroke, texte, image, dégradé, transparence, CSS, masque, filtre, clipPath, use, script, lien externe ou SVG imbriqué. Convertis les traits en surfaces fermées.
- Ne mets ni cote, légende, décor ni repère dans les surfaces du fichier.

VÉRIFICATION ET LIVRAISON
Avant de répondre, contrôle les dimensions, la connectivité du métal et les seuils du brief. Ne prétends pas avoir exécuté un contrôle géométrique ou obtenu une certification si tu ne l’as pas fait.
Renvoie uniquement un document SVG complet, éventuellement dans un unique bloc de code svg, sans explication autour. Le fichier sera vérifié dans Acier Corten avant revue atelier ; le prompt seul ne valide ni la fabrication ni la résistance mécanique.`;
}

export function buildRepairPrompt(prompt: string, check: CuttingCheck): string {
  const lines = check.findings
    .map(
      (f) =>
        `- ${f.code} : ${f.message} Emplacement (mm) : ${JSON.stringify(f.position_mm ?? f.cluster_bounds_mm ?? null)}. Mesures : ${JSON.stringify(f.evidence)}`,
    )
    .join('\n');
  return `${prompt}\n\nCORRIGE LE SVG PRÉCÉDENT\nLe contrôle de l’application a relevé :\n${lines || '- Aucun défaut détecté dans le périmètre contrôlé.'}\nConserve le motif et les dimensions. Préserve les contours des feuilles et leurs pointes. Une alerte de densité provisoire ou une mesure signalée comme peu résolue sur photo appelle une vérification en atelier. Conserve ces zones. Limite les corrections aux défauts géométriques établis. Renvoie le SVG complet corrigé et non un patch. La largeur des ponts est en partie contrôlée par une heuristique d’érosion : vérifie également les cols internes.`;
}

export function buildRefusalRepairPrompt(prompt: string, reason: string): string {
  return `${prompt}\n\nCORRIGE LE SVG PRÉCÉDENT\nLe lecteur de l’application a refusé le fichier : ${reason}\nCorrige ce problème de format ou de contours avant toute interprétation des résultats. Aucune mesure géométrique exploitable n’a été obtenue pour ce fichier. Renvoie un document SVG complet conforme au format demandé.`;
}

export function checkedInputKey(svg: string, spec: CuttingSpec): string {
  return JSON.stringify([svg, spec]);
}

export function cuttingFindingTitle(code: string): string {
  return findingMessage(code).title;
}

const ruleSources: Record<string, string> = {
  long_bridge_factor: 'facteur provisoire de pont long',
  project_material: 'matière du projet',
  workshop_profile: 'profil atelier',
  cutting_brief: 'brief de découpe',
  oxymax_public: 'capacités publiées d’Oxymax',
  default: 'valeur par défaut',
  workshop_conflict: 'seuil conservateur en attente de confirmation',
  thickness_factor: 'facteur d’épaisseur provisoire',
};

export function cuttingEvidence(evidence: Record<string, unknown>): string {
  const labels: Record<string, [string, string]> = {
    open_area_percent: ['Surface ajourée', '%'],
    threshold_percent: ['Seuil d’ajour', '%'],
    max_stress_MPa: ['Contrainte maximale estimée', 'MPa'],
    yield_MPa: ['Limite élastique', 'MPa'],
    stress_MPa: ['Contrainte estimée', 'MPa'],
    force_N: ['Force appliquée', 'N'],
    root_width_mm: ['Largeur à la base', 'mm'],
    cut_density_m_per_m2: ['Densité locale de coupe', 'm/m²'],
    threshold_m_per_m2: ['Limite de densité', 'm/m²'],
    window_width_mm: ['Largeur de la fenêtre', 'mm'],
    window_height_mm: ['Hauteur de la fenêtre', 'mm'],
    rule_date: ['Date de la règle', ''],
    rule_reference: ['Référence atelier', ''],
    rule_status: ['Statut du seuil', ''],
    measured_gap_mm: ['Distance mesurée', 'mm'],
    threshold_mm: ['Seuil appliqué', 'mm'],
    rule_source: ['Source de la règle', ''],
    inscribed_width_mm: ['Largeur inscrite de l’ouverture', 'mm'],
    length_mm: ['Longueur de la zone', 'mm'],
    measured_width_mm: ['Largeur de métal mesurée', 'mm'],
    source_mm_per_pixel: ['Échelle du tracé', 'mm/px'],
    measured_metal_px: ['Métal restant sur la photo', 'px'],
    bridge_threshold_px: ['Seuil de pont sur la photo', 'px'],
    mean_width_mm: ['Largeur moyenne', 'mm'],
    thickness_mm: ['Épaisseur du projet', 'mm'],
    minimum_mm: ['Épaisseur minimale du profil', 'mm'],
    maximum_mm: ['Épaisseur maximale du profil', 'mm'],
    area_mm2: ['Surface détachée', 'mm²'],
    radius_mm: ['Rayon d’érosion', 'mm'],
    components_after: ['Pièces après érosion', ''],
    required_border_mm: ['Bordure demandée', 'mm'],
    missing_metal_mm2: ['Métal manquant dans la bordure', 'mm²'],
    largest_table_mm: ['Plus grande table publiée', 'mm'],
    largest_sheet_mm: ['Plus grand format de tôle', 'mm'],
    margin_mm: ['Marge de bord', 'mm'],
    count: ['Nombre d’écarts', ''],
    min_gap_mm: ['Écart minimal', 'mm'],
    max_gap_mm: ['Écart maximal', 'mm'],
    profile_revision: ['Révision du profil', ''],
    verified: ['Relevé publié le', ''],
  };
  return Object.entries(evidence)
    .filter(([key]) => key in labels)
    .map(([key, value]) => {
      const [label, unit] = labels[key];
      const formatted =
        key === 'rule_status'
          ? value === 'confirmed'
            ? 'confirmé'
            : 'provisoire'
          : key === 'rule_source'
            ? (ruleSources[String(value)] ?? String(value))
            : typeof value === 'number'
              ? new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 3 }).format(value)
              : String(value);
      return `${label} : ${formatted}${unit ? ' ' + unit : ''}`;
    })
    .join(' · ');
}
