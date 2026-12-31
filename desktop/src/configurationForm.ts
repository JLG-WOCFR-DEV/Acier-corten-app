/** Display decisions for the configuration column. No unit conversion and no worker call. */

export const CONFIGURATION_GROUPS = ['Dimensions', 'Matière', 'Appuis', 'Charges', 'Calcul'] as const;
export const ADVANCED_CALCUL_LABEL = 'Réglages avancés';
export const INCOMPLETE_NUMBER = 'Saisie incomplète : complétez cette valeur.';
/** Keep the display warning aligned with the strict uniform scale of the reader. */
export const PROPORTION_MARK = 'Rapport largeur/hauteur';
const PROPORTION_TOLERANCE = 1e-9;

const SUPPORT_LABELS: Record<string, string> = {
  clamped_perimeter: 'Pourtour encastré',
  clamped_bottom: 'Bord inférieur encastré',
  simply_supported_perimeter: 'Pourtour simplement appuyé',
};

type MeshSettings = Record<string, any> & { size_mm: number };
export type MeshPreparation = 'historical' | 'perforated' | 'custom';

/** The two named mesh preparations; any other combination was set in the case JSON. */
export function meshPreparation(mesh: MeshSettings): MeshPreparation {
  const field = mesh.size_source_policy === 'background_field';
  const simplified = mesh.contour_detail === 'simplified_v1';
  if (field && simplified) return 'perforated';
  return !field && !simplified && mesh.local_size_mm == null ? 'historical' : 'custom';
}

/** Same values as perforated_mesh() in mechanical_case.py for a new project. */
export function prepareMesh(mesh: MeshSettings, preparation: 'historical' | 'perforated'): MeshSettings {
  const { size_source_policy: _policy, contour_detail: _detail, ...rest } = mesh;
  return preparation === 'historical'
    ? { ...rest, size_mm: mesh.size_mm, local_size_mm: null }
    : {
        ...rest,
        size_mm: mesh.size_mm,
        local_size_mm: mesh.size_mm / 4,
        size_source_policy: 'background_field',
        contour_detail: 'simplified_v1',
      };
}

/** A convergence study of the densest panels needs this much; a larger saved limit is kept. */
export function perforatedResources<T extends { memory_mb: number }>(resources: T): T {
  return { ...resources, memory_mb: Math.max(resources.memory_mb, 4096) };
}

/** The size along the cuts follows the general size: it may never exceed it. */
export function resizeMesh(mesh: MeshSettings, sizeMm: number): MeshSettings {
  return meshPreparation(mesh) === 'perforated'
    ? { ...mesh, size_mm: sizeMm, local_size_mm: sizeMm / 4 }
    : { ...mesh, size_mm: sizeMm };
}

export function formatQuantity(value: number): string {
  return new Intl.NumberFormat('fr-FR', { maximumSignificantDigits: 4 }).format(value);
}

/**
 * Same reading as the existing number input: valueAsNumber.
 * An empty field is NaN and stays empty. It is not stored as zero.
 * A typed or pasted decimal comma reaches the field as a point (decimalComma.ts): WebKitGTK
 * would otherwise drop it and join the digits. This function does not change the unit.
 */
export function readConfigurationNumber(valueAsNumber: number): number | null {
  return Number.isFinite(valueAsNumber) ? valueAsNumber : null;
}

export function dimensionMessage(value: number, required: boolean, minimum?: number, maximum?: number): string | null {
  if (!Number.isFinite(value)) return required ? INCOMPLETE_NUMBER : null;
  if (minimum !== undefined && value < minimum) return `Saisissez au moins ${formatQuantity(minimum)}.`;
  if (maximum !== undefined && value > maximum) return `Saisissez au plus ${formatQuantity(maximum)}.`;
  return null;
}

export type PanelSize = { widthMm: number; heightMm: number };
export type ProportionReference = PanelSize & { source: 'revision' | 'catalog' };

export function ratiosDisagree(
  widthMm: number,
  heightMm: number,
  acceptedWidthMm: number,
  acceptedHeightMm: number,
): boolean {
  if (!(widthMm > 0 && heightMm > 0 && acceptedWidthMm > 0 && acceptedHeightMm > 0)) return false;
  return Math.abs(widthMm / heightMm / (acceptedWidthMm / acceptedHeightMm) - 1) > PROPORTION_TOLERANCE;
}

export function acceptedPanelSize(
  revisions: readonly { settings?: { panel_width_mm?: unknown; panel_height_mm?: unknown } }[] | null | undefined,
): PanelSize | null {
  if (!revisions) return null;
  for (let index = revisions.length - 1; index >= 0; index -= 1) {
    const settings = revisions[index]?.settings;
    const widthMm = settings?.panel_width_mm;
    const heightMm = settings?.panel_height_mm;
    if (
      typeof widthMm === 'number' &&
      typeof heightMm === 'number' &&
      widthMm > 0 &&
      heightMm > 0 &&
      Number.isFinite(widthMm) &&
      Number.isFinite(heightMm)
    ) {
      return { widthMm, heightMm };
    }
  }
  return null;
}

export function referencePanelSize(
  revisions: readonly { settings?: { panel_width_mm?: unknown; panel_height_mm?: unknown } }[] | null | undefined,
  catalog: PanelSize | null,
): ProportionReference | null {
  const accepted = acceptedPanelSize(revisions);
  if (accepted) return { ...accepted, source: 'revision' };
  if (catalog && catalog.widthMm > 0 && catalog.heightMm > 0) return { ...catalog, source: 'catalog' };
  return null;
}

export function isProportionRefusal(message: string | null | undefined): boolean {
  return typeof message === 'string' && message.includes(PROPORTION_MARK);
}

export type ProportionNotice = {
  widthMm: number | null;
  heightMm: number | null;
  accepted: ProportionReference | null;
  restore: boolean;
  text: string;
};

export function proportionNotice(
  widthMm: number | null,
  heightMm: number | null,
  accepted: ProportionReference | null,
  workerMessage: string | null,
): ProportionNotice | null {
  const refused = isProportionRefusal(workerMessage);
  if (widthMm === null || heightMm === null || !(widthMm > 0) || !(heightMm > 0)) {
    if (!refused) return null;
    return { widthMm, heightMm, accepted, restore: false, text: 'Complétez les dimensions avant de cadrer le dessin.' };
  }
  const disagree = !!accepted && ratiosDisagree(widthMm, heightMm, accepted.widthMm, accepted.heightMm);
  if (!disagree && !refused) return null;
  const asked = `Largeur ${formatQuantity(widthMm)} mm et hauteur ${formatQuantity(heightMm)} mm`;
  if (accepted && disagree) {
    const origin =
      accepted.source === 'revision' ? 'la dernière analyse acceptée' : 'les dimensions d’origine du motif';
    return {
      widthMm,
      heightMm,
      accepted,
      restore: true,
      text: `${asked} : proportions différentes de ${origin} (${formatQuantity(accepted.widthMm)} mm × ${formatQuantity(accepted.heightMm)} mm). Vous pouvez rétablir ces dimensions, puis « Adapter à un autre format… », ou cadrer une image, sans déformation.`,
    };
  }
  return {
    widthMm,
    heightMm,
    accepted,
    restore: false,
    text: `${asked} : proportions différentes. Pour une image, utilisez « Cadrer l’image ». Pour un SVG, retrouvez les proportions du dessin, puis « Adapter à un autre format… ».`,
  };
}

/** Restores the reference width and height. Thickness is copied unchanged. */
export function restoredProportions(
  current: { widthMm: number; heightMm: number; thicknessMm: number },
  accepted: PanelSize,
): { widthMm: number; heightMm: number; thicknessMm: number } {
  return { widthMm: accepted.widthMm, heightMm: accepted.heightMm, thicknessMm: current.thicknessMm };
}

export function restoredDraft<T>(saved: T): { values: T; unsaved: false } {
  return { values: structuredClone(saved), unsaved: false };
}

export function formIssuePlace(operation: string | undefined): 'parameters' | 'banner' {
  if (
    operation === 'analyze' ||
    operation === 'configure' ||
    operation === 'set_import_framing' ||
    operation === 'straighten_photo' ||
    operation === 'calculate'
  )
    return 'parameters';
  return 'banner';
}

/** Whether a refusal shows in the parameters column rather than the banner: only while that column is on screen. */
export function issueInParametersColumn(place: { shown: boolean; operation: string | undefined }): boolean {
  return place.shown && formIssuePlace(place.operation) === 'parameters';
}

export function resourceLimitText(cpus: number, memoryMb: number, timeoutSeconds: number): string {
  return `${formatQuantity(cpus)} CPU · ${formatQuantity(memoryMb)} Mio · ${formatQuantity(timeoutSeconds)} s maximum par calcul. Aucun changement automatique de solveur.`;
}

export type LaunchSummaryInput = {
  panel: number;
  panels: number;
  widthMm: number;
  heightMm: number;
  thicknessMm: number;
  material: string;
  support: string;
  pressureMPa: number;
  gravity: readonly number[];
  solver: string;
  study: boolean;
  unsaved: boolean;
};

/** Quotes the recorded configuration. Pass the saved project, not the unsent draft. */
export function launchSummary(input: LaunchSummaryInput): string {
  const support = SUPPORT_LABELS[input.support] ?? input.support;
  const solver = input.solver === 'aster' ? 'Code_Aster' : input.solver === 'calculix' ? 'CalculiX' : input.solver;
  const study = input.study ? 'étude de convergence' : 'calcul isolé';
  const panel =
    input.panel >= 1 && input.panel <= input.panels
      ? `le panneau ${input.panel} sur ${input.panels}`
      : `le panneau ${input.panel}, hors des ${input.panels} panneaux enregistrés`;
  const gravity = input.gravity.map((value) => formatQuantity(value)).join(' ; ');
  const body = `Le calcul portera sur ${panel} : ${formatQuantity(input.widthMm)} × ${formatQuantity(input.heightMm)} mm, épaisseur ${formatQuantity(input.thicknessMm)} mm, ${input.material}, ${support}, pression ${formatQuantity(input.pressureMPa)} MPa, gravité ${gravity} m/s², ${solver}, ${study}. Unités : mm, MPa, m/s², kg/m³. Le poids de référence n’est pas une charge.`;
  if (input.unsaved) return `Valeurs affichées non enregistrées. Elles ne sont pas envoyées. ${body}`;
  return body;
}

/** Same prefix as DEFAULT_GRADE_NOTE in projects.py, written on the yield source of every new project. */
export const DEFAULT_GRADE_NOTE = 'Nuance proposée par défaut, à confirmer avec Oxymax';

/** Says that the material is the grade proposed at creation, while its cited source is still the default one. */
export function proposedGradeNotice(material: { yield_strength_source?: string | null }): string | null {
  if (!material.yield_strength_source?.startsWith(DEFAULT_GRADE_NOTE)) return null;
  return 'Nuance et limite élastique proposées par défaut à la création du projet (norme EN 10025-5) : à confirmer avec Oxymax et par le certificat matière de la tôle. Modifiables ici.';
}
