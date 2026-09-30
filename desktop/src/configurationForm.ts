/** Display decisions for the configuration column. No unit conversion and no worker call. */

export const CONFIGURATION_GROUPS = ['Dimensions', 'Matière', 'Appuis', 'Charges', 'Calcul'] as const;
export const ADVANCED_CALCUL_LABEL = 'Réglages avancés';
export const INCOMPLETE_NUMBER = 'Saisie incomplète. Cette valeur n’est pas envoyée et aucune conversion n’est appliquée.';
/** Same mark as the geometry reader. The threshold below is that reader’s existing 0,5 %. */
export const PROPORTION_MARK = 'Rapport largeur/hauteur';
const PROPORTION_TOLERANCE = 0.005;

const SUPPORT_LABELS: Record<string, string> = {
  clamped_perimeter: 'Pourtour encastré',
  clamped_bottom: 'Bord inférieur encastré',
  simply_supported_perimeter: 'Pourtour simplement appuyé',
};

export function formatQuantity(value: number): string {
  return new Intl.NumberFormat('fr-FR', {maximumSignificantDigits: 4}).format(value);
}

/**
 * Same reading as the existing number input: valueAsNumber.
 * An empty field or a rejected comma is NaN and stays empty. It is not stored as zero.
 * This function does not parse a decimal comma and does not change the unit.
 */
export function readConfigurationNumber(valueAsNumber: number): number | null {
  return Number.isFinite(valueAsNumber) ? valueAsNumber : null;
}

export function dimensionMessage(value: number, required: boolean, minimum?: number): string | null {
  if (!Number.isFinite(value)) return required ? INCOMPLETE_NUMBER : null;
  if (minimum !== undefined && value < minimum) return `Saisissez une valeur d’au moins ${formatQuantity(minimum)}. Aucune conversion d’unité n’est appliquée.`;
  return null;
}

export type PanelSize = {widthMm: number; heightMm: number};
export type ProportionReference = PanelSize & {source: 'revision' | 'catalog'};

export function ratiosDisagree(widthMm: number, heightMm: number, acceptedWidthMm: number, acceptedHeightMm: number): boolean {
  if (!(widthMm > 0 && heightMm > 0 && acceptedWidthMm > 0 && acceptedHeightMm > 0)) return false;
  return Math.abs((widthMm / heightMm) / (acceptedWidthMm / acceptedHeightMm) - 1) > PROPORTION_TOLERANCE;
}

export function acceptedPanelSize(revisions: readonly {settings?: {panel_width_mm?: unknown; panel_height_mm?: unknown}}[] | null | undefined): PanelSize | null {
  if (!revisions) return null;
  for (let index = revisions.length - 1; index >= 0; index -= 1) {
    const settings = revisions[index]?.settings;
    const widthMm = settings?.panel_width_mm;
    const heightMm = settings?.panel_height_mm;
    if (typeof widthMm === 'number' && typeof heightMm === 'number' && widthMm > 0 && heightMm > 0 && Number.isFinite(widthMm) && Number.isFinite(heightMm)) {
      return {widthMm, heightMm};
    }
  }
  return null;
}

export function referencePanelSize(revisions: readonly {settings?: {panel_width_mm?: unknown; panel_height_mm?: unknown}}[] | null | undefined, catalog: PanelSize | null): ProportionReference | null {
  const accepted = acceptedPanelSize(revisions);
  if (accepted) return {...accepted, source: 'revision'};
  if (catalog && catalog.widthMm > 0 && catalog.heightMm > 0) return {...catalog, source: 'catalog'};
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

export function proportionNotice(widthMm: number | null, heightMm: number | null, accepted: ProportionReference | null, workerMessage: string | null): ProportionNotice | null {
  const refused = isProportionRefusal(workerMessage);
  const cause = refused ? ` Cause : ${workerMessage}` : '';
  if (widthMm === null || heightMm === null || !(widthMm > 0) || !(heightMm > 0)) {
    if (!refused) return null;
    return {widthMm, heightMm, accepted, restore: false, text: `Le rapport largeur/hauteur est refusé. Les dimensions saisies sont incomplètes et ne sont pas envoyées.${cause}`};
  }
  const disagree = !!accepted && ratiosDisagree(widthMm, heightMm, accepted.widthMm, accepted.heightMm);
  if (!disagree && !refused) return null;
  const asked = `Largeur ${formatQuantity(widthMm)} mm et hauteur ${formatQuantity(heightMm)} mm`;
  if (accepted && disagree) {
    const origin = accepted.source === 'revision' ? 'la dernière analyse acceptée' : 'les dimensions d’origine du motif';
    return {
      widthMm, heightMm, accepted, restore: true,
      text: `${asked} ne reprennent pas le rapport de ${origin}, ${formatQuantity(accepted.widthMm)} mm × ${formatQuantity(accepted.heightMm)} mm. L’application ne déforme pas l’image. Correction disponible : rétablir ces dimensions, puis enregistrer.${cause}`,
    };
  }
  return {
    widthMm, heightMm, accepted, restore: false,
    text: `${asked} : le rapport largeur/hauteur est refusé. L’application ne déforme pas l’image et ne recadre pas le fichier. Aucune commande de recadrage n’existe ; modifiez une dimension pour retrouver le rapport du dessin, puis enregistrez.${cause}`,
  };
}

/** Restores the reference width and height. Thickness is copied unchanged. */
export function restoredProportions(current: {widthMm: number; heightMm: number; thicknessMm: number}, accepted: PanelSize): {widthMm: number; heightMm: number; thicknessMm: number} {
  return {widthMm: accepted.widthMm, heightMm: accepted.heightMm, thicknessMm: current.thicknessMm};
}

export function restoredDraft<T>(saved: T): {values: T; unsaved: false} {
  return {values: structuredClone(saved), unsaved: false};
}

export function formIssuePlace(operation: string | undefined): 'parameters' | 'banner' {
  if (operation === 'analyze' || operation === 'configure' || operation === 'calculate') return 'parameters';
  return 'banner';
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
  const panel = input.panel >= 1 && input.panel <= input.panels
    ? `le panneau ${input.panel} sur ${input.panels}`
    : `le panneau ${input.panel}, hors des ${input.panels} panneaux enregistrés`;
  const gravity = input.gravity.map(value => formatQuantity(value)).join(' ; ');
  const body = `Le calcul portera sur ${panel} : ${formatQuantity(input.widthMm)} × ${formatQuantity(input.heightMm)} mm, épaisseur ${formatQuantity(input.thicknessMm)} mm, ${input.material}, ${support}, pression ${formatQuantity(input.pressureMPa)} MPa, gravité ${gravity} m/s², ${solver}, ${study}. Unités : mm, MPa, m/s², kg/m³. Le poids de référence n’est pas une charge.`;
  if (input.unsaved) return `Valeurs affichées non enregistrées. Elles ne sont pas envoyées. ${body}`;
  return body;
}
