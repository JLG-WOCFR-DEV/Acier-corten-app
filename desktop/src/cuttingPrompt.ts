import { findingMessage } from './journeyMessages.ts';
import type { Verdict } from './verdictDisplay';
import type { WorkshopProfile } from './workshopForm';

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
};
export type CuttingFinding = { code: string; severity: string; message: string; evidence: Record<string, unknown> };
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
    bridge_mm: settings?.ligament_alert_mm ?? 8,
    hole_mm: settings?.hole_alert_mm ?? 3,
    border_mm: Math.max(settings?.ligament_alert_mm ?? 8, 20),
    tolerance_mm: settings?.tolerance_mm ?? 0.15,
    process: 'laser',
    material: 'Acier Corten — nuance à confirmer',
    supplier: 'Oxymax (Bretagne)',
  };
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
};

export function buildCuttingPrompt(brief: string, spec: CuttingSpec, profile?: WorkshopProfile | null): string {
  const issue = cuttingSpecIssue(spec);
  if (issue) throw Error(issue);
  if (!brief.trim() || brief.length > 2000) throw Error('Décrivez le motif (2 000 caractères maximum).');
  const workshop = profile
    ? Object.entries(profile.rules)
        .filter(([, r]) => r.value.trim())
        .map(
          ([key, r]) =>
            `- ${ruleLabels[key] ?? key} : ${r.value} [${r.status === 'confirmed' ? 'confirmation déclarée' : 'provisoire'} ; source : ${r.source || 'à renseigner'} ; date : ${r.date || 'à renseigner'} ; confirmé par : ${r.confirmed_by || 'à renseigner'}]`,
        )
        .join('\n')
    : '';
  return `Conçois un motif vectoriel pour un panneau ajouré découpé au ${processNames[spec.process]}.
Motif souhaité : ${brief.trim()}

PARAMÈTRES DU BRIEF
- Atelier cible : ${spec.supplier.trim()}. Ses règles chiffrées restent à confirmer ; ne leur attribue pas de valeurs sans source.
- Un seul panneau, largeur ${spec.width_mm} mm, hauteur ${spec.height_mm} mm.
- Matière : ${spec.material.trim()}. Épaisseur : ${spec.thickness_mm} mm.
- Largeur minimale des ponts de métal : ${spec.bridge_mm} mm.
- Largeur minimale des ouvertures : ${spec.hole_mm} mm.
- Bordure extérieure pleine, continue sur les quatre côtés : ${spec.border_mm} mm minimum.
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
    .map((f) => `- ${f.code} : ${f.message} Mesures : ${JSON.stringify(f.evidence)}`)
    .join('\n');
  return `${prompt}\n\nCORRIGE LE SVG PRÉCÉDENT\nLe contrôle de l’application a relevé :\n${lines || '- Aucun défaut détecté dans le périmètre contrôlé.'}\nConserve le motif et les dimensions. Corrige chaque observation par une modification réelle des surfaces. Renvoie le SVG complet corrigé et non un patch. La largeur des ponts est en partie contrôlée par une heuristique d’érosion : vérifie également les cols internes.`;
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
  workshop_profile: 'profil atelier',
  cutting_brief: 'brief de découpe',
  default: 'valeur provisoire par défaut',
  thickness_factor: 'facteur d’épaisseur provisoire',
  cuttable_factor: 'facteur coupable provisoire',
  long_bridge_factor: 'facteur des ponts longs provisoire',
};

/** A workshop value is confirmed only when its rule says so (verdict.py, _rule_source). */
function sourceText(source: unknown, status: unknown): string {
  if (source === 'workshop_profile')
    return status === 'confirmed' ? 'profil atelier confirmé' : 'profil atelier, non confirmé';
  return ruleSources[String(source)] ?? String(source);
}

export function cuttingEvidence(evidence: Record<string, unknown>): string {
  const labels: Record<string, [string, string]> = {
    measured_gap_mm: ['Distance mesurée', 'mm'],
    threshold_mm: ['Seuil recommandé appliqué', 'mm'],
    cuttable_mm: ['Seuil coupable', 'mm'],
    rule_source: ['cuttable_mm' in evidence ? 'Source du seuil recommandé' : 'Source de la règle', ''],
    cuttable_source: ['Source du seuil coupable', ''],
    inscribed_width_mm: ['Largeur inscrite de l’ouverture', 'mm'],
    length_mm: ['Longueur de la zone', 'mm'],
    mean_width_mm: ['Largeur moyenne', 'mm'],
    thickness_mm: ['Épaisseur du projet', 'mm'],
    minimum_mm: ['Épaisseur minimale du profil', 'mm'],
    maximum_mm: ['Épaisseur maximale du profil', 'mm'],
    area_mm2: ['Surface détachée', 'mm²'],
    radius_mm: ['Rayon d’érosion', 'mm'],
    components_after: ['Pièces après érosion', ''],
    required_border_mm: ['Bordure demandée', 'mm'],
    missing_metal_mm2: ['Métal manquant dans la bordure', 'mm²'],
  };
  return Object.entries(evidence)
    .filter(([key]) => key in labels)
    .map(([key, value]) => {
      const [label, unit] = labels[key];
      const formatted =
        key === 'rule_source' || key === 'cuttable_source'
          ? sourceText(value, evidence[key === 'rule_source' ? 'rule_status' : 'cuttable_status'])
          : typeof value === 'number'
            ? new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 3 }).format(value)
            : String(value);
      return `${label} : ${formatted}${unit ? ' ' + unit : ''}`;
    })
    .join(' · ');
}
