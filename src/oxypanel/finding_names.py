"""French names of the findings, the same as in desktop/src/journeyMessages.ts. No import: opening a project reads them."""

# Findings a repair can aim at.
TITLES = {
    "CLOSE_CUTS": "découpes trop proches",
    "CLOSE_CUTS_MORE": "autres découpes proches",
    "SMALL_CUTOUT": "ouverture étroite",
    "CUTOUT_NECK": "col d’ouverture étroit",
    "CUTOUT_TIP": "pointe d’ouverture fine",
    "THIN_METAL": "métal fin",
    "EROSION_DISCONNECTION": "pont à vérifier",
    "EROSION_COLLAPSE": "métal trop fin",
    "CUT_DENSITY": "découpes très denses",
    "LONG_BRIDGE": "pont long à élargir",
    "OPEN_AREA": "panneau très ajouré",
    "CANTILEVER": "porte-à-faux fragile",
    "DISCONNECTED_METAL": "métal détaché",
}
# Named in the dossier, but lifted by a new trace of the image rather than by a repair.
OTHER_TITLES = {"STEPPED_CONTOUR": "contour en marches d’escalier"}
# Findings a change of the drawing does not lift by itself. A dossier printed their bare code until its
# edition 4 (dossier_findings.EDITION).
CONTEXT_TITLES = {
    "BORDER_INTERRUPTED": "bordure incomplète",
    "BRIEF_SETTINGS_CHANGED": "brief à actualiser",
    "CORNER_PLACEMENT": "tenue au vent incertaine",
    "CUT_DENSITY_OUTSIDE_DOMAIN": "limite de densité sans valeur pour cette tôle",
    "EDGE_GAP": "métal absent au bord d’appui",
    "EMPTY": "aucun métal",
    "IMAGE_READING": "lecture de l’image incertaine",
    "INVALID": "contour invalide",
    "LASER_TABLE_EXCEEDED": "panneau plus grand que la table laser",
    "LEAD_IN_CLEARANCE": "ajour trop petit pour l’amorçage",
    "MASK_OCCLUSION": "occultation hors cible",
    "MATERIAL_THICKNESS_OUTSIDE_SOURCE": "épaisseur hors source matière",
    "NARROW_SLOT": "fente trop étroite",
    "NO_LOAD_PATH": "panneau non porté",
    "PROTECTED_ZONE_CUT": "zone réservée entamée",
    "SHEET_FORMAT": "panneau plus grand que la tôle",
    "STIFFENER_INSUFFICIENT": "traverse insuffisante",
    "STIFFENER_UNVERIFIED": "traverse non vérifiée",
    "STOCK_TO_CONFIRM": "disponibilité de tôle à confirmer",
    "THICKNESS_OUTSIDE_PROFILE": "épaisseur hors profil",
    "THICKNESS_OUTSIDE_PUBLISHED_RANGE": "épaisseur hors plage laser publiée",
    "WIND_YIELD": "pliage au vent",
    "WORKSHOP_CONFLICT": "atelier ou procédé incompatible",
}


def title(code):
    return TITLES.get(code) or OTHER_TITLES.get(code) or CONTEXT_TITLES.get(code, code)
